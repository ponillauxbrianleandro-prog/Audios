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
             "one_cell_ratio": last["one_cell_ratio"] <= train.GATES["one_cell_ratio"], "cells_equal_pct": last["cells_equal_pct"] >= train.GATES["cells_equal_pct"], "verify_sin_imagen": ver["ok"]}
    rep = {"name": name, "ref": ref_path.name, "size": model["size"], "grid": seen.grid, "palette": len(model["palette"]), "cleaning": seen.cleaning, "notes": seen.notes,
           "history": history, "final": last, "verify": {k: ver[k] for k in ("ok", "scan", "runs", "same")}, "gates": gates, "all_gates": all(gates.values()),
           "model_sha256": M.digest(model), "strokes": last["strokes"], "model_bytes": len(M.dumps(model).encode("utf-8"))}
    (out_dir / f"{name}_medidas.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return rep
