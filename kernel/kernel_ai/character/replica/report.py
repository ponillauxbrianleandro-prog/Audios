"""Réplica de punta a punta sobre una imagen: ver → construir → entrenar → verificar sin la imagen → dejar las pruebas (modelo, repintado, comparación, avance por etapas, medidas)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

from . import model as M
from . import paint, seer, train, verify


def _up(a: np.ndarray, k: int) -> np.ndarray:
    return np.repeat(np.repeat(a, k, 0), k, 1)


def replicate(ref_path, out_dir, *, name: str | None = None, character_mask=None) -> dict:
    ref_path, out_dir = Path(ref_path), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = name or ref_path.stem
    u8 = np.asarray(Image.open(ref_path).convert("RGB"))
    seen = seer.see(u8, character_mask=character_mask)
    model, history, fixed = train.fit(u8, seen)
    ver = verify.verify(model, ref_path)
    vis = M.visible_stats(model)
    vis_bad = M.visible_ok(vis)
    img = paint.repaint(model)
    k = max(1, 480 // max(u8.shape[:2]))
    d = np.linalg.norm(seer.to_lab100(img) - seer.to_lab100(u8), axis=2)
    heat = np.clip(d / 20.0, 0, 1)
    diff = np.stack([heat * 255, (1 - heat) * 40, (1 - heat) * 40], -1).astype(np.uint8)
    Image.fromarray(np.concatenate([_up(u8, k), _up(img, k), _up(diff, k)], 1)).save(out_dir / f"{name}_comparacion.png")
    Image.fromarray(img).save(out_dir / f"{name}_replica.png")
    steps = [paint.repaint(model, stages=STG) for STG in (("silueta",), ("silueta", "partes"), ("silueta", "partes", "volumen"), ("silueta", "partes", "volumen", "detalle"))]
    Image.fromarray(np.concatenate([_up(s_, k) for s_ in steps], 1)).save(out_dir / f"{name}_etapas.png")
    (out_dir / f"{name}.replica.json").write_text(M.dumps(model), encoding="utf-8")
    last = history[-1]
    gates = {"raw_de5_pct": last["raw_de5_pct"] >= train.GATES["raw_de5_pct"], "silhouette_iou": last.get("silhouette_iou", 1.0) >= train.GATES["silhouette_iou"],
             "one_cell_ratio": last["one_cell_ratio"] <= train.GATES["one_cell_ratio"], "cells_equal_pct": last["cells_equal_pct"] >= train.GATES["cells_equal_pct"], "verify_sin_imagen": ver["ok"], "visible_por_tamano_de_trazo": not vis_bad}
    rep = {"name": name, "ref": ref_path.name, "size": model["size"], "grid": seen.grid, "palette": len(model["palette"]), "cleaning": seen.cleaning, "notes": seen.notes,
           "history": history, "final": last, "verify": {k: ver[k] for k in ("ok", "scan", "runs", "same")}, "gates": gates, "all_gates": all(gates.values()),
           "visible": vis, "visible_problemas": vis_bad, "model_sha256": M.digest(model), "strokes": last["strokes"], "model_bytes": len(M.dumps(model).encode("utf-8"))}
    (out_dir / f"{name}_medidas.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return rep


def replicate_painted(ref_path, sketch_path, out_dir, *, name: str | None = None, fit_kwargs=None, do_verify: bool = True, mask=None, regions=None, progress=None) -> dict:
    """Réplica pintada de punta a punta. `sketch_path`: boceto geométrico de la silueta (+ recuadros de medición). Deja el modelo (gz), las imágenes y las medidas."""
    import gzip
    import time

    from . import pintado, silueta
    ref_path, out_dir = Path(ref_path), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = name or ref_path.stem
    u8 = np.asarray(Image.open(ref_path).convert("RGB"))
    sketch = json.loads(Path(sketch_path).read_text(encoding="utf-8")) if sketch_path else {}
    if mask is None:
        mask, sil_info = silueta.refine(u8, sketch)
    else:
        mask = np.asarray(mask, bool)
        sil_info = {"area": int(mask.sum()), "fuente": "máscara del personaje (la de la persona si la corrigió)"}
    regions = regions or sketch.get("regiones")
    t0 = time.time()
    model, history = pintado.fit(u8, mask, regions=regions, progress=progress, **(fit_kwargs or {}))
    secs = time.time() - t0
    img = paint.repaint(model)
    final = pintado.measure(img, u8, mask, regions)
    goals = pintado.goals_met(final)
    sil = paint.paint_layers_painted(model, stages=("silueta",), only_layers={"personaje"})["personaje"][1] > 0.5
    iou = float((sil & mask).sum() / max(1, (sil | mask).sum()))
    goals["silueta_iou"] = iou >= pintado.GOALS["silueta_iou"]
    val = M.validate(model, pixel_art=False)
    ver = verify.verify(model, ref_path) if do_verify else None
    # imágenes
    d = np.linalg.norm(seer.to_lab100(img) - seer.to_lab100(u8), axis=2)
    heat = np.clip(d / 8.0, 0, 1)
    diff = np.stack([heat * 255, (1 - heat) * 40, (1 - heat) * 40], -1).astype(np.uint8)
    Image.fromarray(np.concatenate([u8, img, diff], 1)).save(out_dir / f"{name}_comparacion.png")
    Image.fromarray(img).save(out_dir / f"{name}_replica.png")
    steps = [paint.repaint(model, stages=s_) for s_ in (("silueta",), ("silueta", "partes"), ("silueta", "partes", "volumen"), ("silueta", "partes", "volumen", "detalle"))]
    Image.fromarray(np.concatenate(steps, 1)).save(out_dir / f"{name}_etapas.png")
    lay = paint.paint_layers_painted(model)
    esc = np.clip(np.rint(lay["escenario"][0]), 0, 255).astype(np.uint8)
    per = np.concatenate([np.clip(np.rint(lay["personaje"][0]), 0, 255).astype(np.uint8), (lay["personaje"][1][..., None] * 255).astype(np.uint8)], -1)
    Image.fromarray(esc).save(out_dir / f"{name}_capa_escenario.png")
    Image.fromarray(per, "RGBA").save(out_dir / f"{name}_capa_personaje.png")
    with gzip.open(out_dir / f"{name}.replica.json.gz", "wt", encoding="utf-8", compresslevel=9) as f:
        f.write(M.dumps(model))
    brush = [s for s in model["strokes"] if s["t"] == "brush"]
    rep = {"name": name, "ref": ref_path.name, "size": model["size"], "segundos_de_entrenamiento": round(secs), "silueta": {**sil_info, "iou_replica_vs_medida": round(iou, 5)},
           "final": final, "metas": pintado.GOALS, "metas_cumplidas": goals, "todas": all(goals.values()), "pinceladas": len(brush), "visible": M.visible_stats(model), "estilo": __import__("kernel_ai.style.descriptores", fromlist=["x"]).pintado(model, img, mask),
           "pinceladas_por_etapa": {st: sum(1 for s in brush if s["st"] == st) for st in M.STAGES}, "toques_de_3px_o_menos": val["stats"]["tiny_brush_ratio"],
           "validacion": {k: val[k] for k in ("ok", "problems")}, "verify": None if ver is None else {k: ver[k] for k in ("ok", "scan", "runs", "same")},
           "historial": [{k: h[k] for k in ("pasada", "pinceladas", "nuevas")} | {"ssim_personaje": h["personaje"]["ssim"], "de_personaje": h["personaje"]["de_mean"], "textura_personaje": h["personaje"]["textura"],
                                                                                     "ssim_escenario": h["escenario"]["ssim"]} for h in history],
           "model_sha256": M.digest(model), "model_bytes_gz": (out_dir / f"{name}.replica.json.gz").stat().st_size}
    (out_dir / f"{name}_medidas.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    return rep
