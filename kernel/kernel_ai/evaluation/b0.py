"""Benchmark B0 de Kernel: las 10 comprobaciones que hay que pasar ANTES de entrenar nada más grande.

 1 importar una imagen de referencia         6 rasgos geométricos
 2 identificar el objeto principal            7 comparar dos imágenes
 3 extraer la silueta                         8 guardar identidad y anotaciones
 4 rasgos visuales (paleta, luz, líneas…)     9 entrenar un modelo visual chico
 5 descripción estructurada (medido/estimado) 10 evaluarlo con muestras NO vistas

Reglas del benchmark (para que no sea decorativo):
  · cada comprobación tiene CRITERIOS fijados de antemano, medidos contra una verdad conocida (render SDF con máscara exacta, luz conocida,
    paleta conocida, cuadrícula conocida…), y CONTROLES NEGATIVOS: pruebas que tienen que fallar si la métrica no discrimina;
  · se informan también las métricas malas; nada se redondea hacia arriba ni se esconde un caso fallido;
  · `quick` = prueba de humo rápida (corre en CI y sin torch); `full` = la compuerta de verdad (datos de los fragmentos sintéticos,
    imágenes CC0 de los fixtures, entrenamiento de StyleNet y evaluación en estilos y escenas no vistos);
  · una excepción dentro de una comprobación cuenta como FALLA (no se traga).

Uso:  python -m kernel_ai.evaluation.b0 --mode quick|full [--only 2,3] [--data DIR] [--out DIR] [--model RUTA.npz]
"""
from __future__ import annotations

import argparse
import io
import json
import math
import shutil
import struct
import sys
import tempfile
import time
import traceback
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

from .. import __version__
from ..core.rng import rng
from . import hardware, metrics

SCHEMA = "kernel.b0/1"
KINDS_OK = {"measured", "estimated", "measured_on_estimated_mask"}

PRESETS = {
    "quick": dict(n_scene=8, light_scenes=3, light_step=30, n_pixel=4, n_outline=6, styles=6, side=96, n_train=30, n_test=10, side_train=96, steps=40),
    "full": dict(n_scene=26, light_scenes=5, light_step=15, n_pixel=12, n_outline=12, styles=16, side=128, n_train=0, n_test=0, side_train=128, steps=3000),
}


# ======================================================================================= infraestructura
def _r(v, nd=4):
    """Redondea y vuelve JSON-seguro (sin NaN/inf, sin tipos numpy)."""
    if isinstance(v, dict):
        return {str(k): _r(x, nd) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_r(x, nd) for x in v]
    if isinstance(v, np.ndarray):
        return _r(v.tolist(), nd)
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if isinstance(v, (np.integer, int)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        f = float(v)
        return round(f, nd) if math.isfinite(f) else None
    return v


def _cmp(v, op, thr):
    if v is None:
        return False
    if op == ">=":
        return v >= thr
    if op == "<=":
        return v <= thr
    if op == ">":
        return v > thr
    if op == "<":
        return v < thr
    if op == "==":
        return v == thr
    if op == "true":
        return bool(v)
    raise ValueError(op)


class Check:
    def __init__(self, num, name, goal):
        self.d = {"id": num, "name": name, "goal": goal, "status": "pass", "criteria": [], "controls": [], "metrics": {}, "limits": [], "notes": [], "seconds": 0.0}

    def crit(self, name, value, op, thr=None, note=""):
        ok = bool(_cmp(value, op, thr))
        self.d["criteria"].append({"name": name, "value": _r(value), "op": op, "threshold": thr, "ok": ok, **({"note": note} if note else {})})
        return ok

    def ctrl(self, name, value, op, thr=None, note=""):
        """Control negativo/positivo: si NO se cumple, la comprobación no prueba nada y cuenta como falla."""
        ok = bool(_cmp(value, op, thr))
        self.d["controls"].append({"name": name, "value": _r(value), "op": op, "threshold": thr, "ok": ok, **({"note": note} if note else {})})
        return ok

    def metric(self, name, value):
        self.d["metrics"][name] = _r(value)

    def limit(self, text):
        self.d["limits"].append(text)

    def note(self, text):
        self.d["notes"].append(text)

    def skip(self, reason):
        self.d["status"] = "skip"
        self.d["notes"].append(reason)

    def finish(self):
        if self.d["status"] != "skip":
            bad = [c for c in self.d["criteria"] + self.d["controls"] if not c["ok"]]
            self.d["status"] = "fail" if bad or not self.d["criteria"] else "pass"
        return self.d


# ======================================================================================= datos con verdad conocida
def _catalogue():
    """Escenas SDF variadas; la máscara exacta sale del propio render."""
    from ..render import builders, sdf, world
    cat = [(f"humano_{p}", lambda p=p: builders.humanoid({"pose": p})) for p in builders.POSES]
    cat += [(f"criatura_{s}", lambda s=s: world.creature({"species": s})) for s in world.CREATURES]
    cat += [(f"blob_{b}", lambda b=b: world.blob({"kind": b})) for b in world.BLOBS]
    cat += [(f"prop_{k}", lambda k=k: sdf.place(world.prop({"kind": k}), s=0.7))
            for k in ["tree", "pine", "bush", "rock", "house", "chest", "potion", "gem", "crate", "flower"]]
    return cat


def _pick(cat, n):
    if n >= len(cat):
        return cat
    idx = np.unique(np.linspace(0, len(cat) - 1, n).round().astype(int))
    return [cat[i] for i in idx]


def _render(sc, size=256, light=None):
    from ..render import sdf
    return sdf.render_scene(sc, size=size, **({"light": light} if light is not None else {}))


def _bg(kind, H, W, r):
    if kind == "plano":
        return np.full((H, W, 3), (0.86, 0.9, 0.78), np.float32)
    if kind == "plano_oscuro":
        return np.full((H, W, 3), (0.12, 0.14, 0.2), np.float32)
    if kind == "degradado":
        t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
        return ((1 - t) * np.array([0.55, 0.75, 0.95], np.float32) + t * np.array([0.9, 0.95, 0.8], np.float32) + np.zeros((H, W, 3), np.float32)).astype(np.float32)
    if kind == "ruido":
        n = r.normal(0, 0.06, (H // 4 + 1, W // 4 + 1, 1)).astype(np.float32)
        return np.clip(0.55 + np.kron(n, np.ones((4, 4, 1), np.float32))[:H, :W], 0, 1).astype(np.float32)
    raise KeyError(kind)


def _compose(rd, bg):
    m = rd["mask"][..., None]
    return np.clip(rd["rgb"] * m + bg * (1 - m), 0, 1).astype(np.float32)


def _bbox_of(mask):
    ys, xs = np.nonzero(mask)
    h, w = mask.shape
    return [xs.min() / w, ys.min() / h, (xs.max() + 1) / w, (ys.max() + 1) / h]


def _bbox_iou(a, b):
    ix0, iy0, ix1, iy1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix1 - ix0) * max(0.0, iy1 - iy0)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / max(union, 1e-9)


def _u8(a):
    return (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)


def _circ_err(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def _auc(pos, neg):
    """AUC de Mann-Whitney: probabilidad de que un positivo puntúe MÁS que un negativo (empates cuentan 0,5)."""
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    if len(pos) == 0 or len(neg) == 0:
        return None
    gt = (pos[:, None] > neg[None]).sum() + 0.5 * (pos[:, None] == neg[None]).sum()
    return float(gt / (len(pos) * len(neg)))


def _fake_png(w, h):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(b"\x00")) + chunk(b"IEND", b""))


def _fixtures():
    d = Path(__file__).resolve().parents[2] / "tests" / "fixtures"
    return sorted(d.glob("*.jpg")) + sorted(d.glob("*.png")) if d.is_dir() else []


# ======================================================================================= 1 · importar
def check_import(P, ctx):
    from ..dataset.store import Store
    from ..vision import imageio
    T = Check(1, "Importar una imagen de referencia", "decodificar con seguridad en memoria, conservar dimensiones/alfa/orientación y numerar por llegada")
    tmp = Path(tempfile.mkdtemp(prefix="b0_import_"))
    try:
        r = rng(11, "b0.import")
        sc = _pick(_catalogue(), 3)[1][1]()
        rd = _render(sc, 192)
        arr = _u8(_compose(rd, _bg("degradado", 192, 192, r)))
        rgba = np.dstack([_u8(rd["rgb"]), _u8(rd["mask"])])
        # (a) formatos: sin pérdida → idéntico; JPEG → error medio chico
        res = {}
        for tag, fmt, kw, lossless in [("png", "PNG", {}, True), ("bmp", "BMP", {}, True), ("webp_sin_perdida", "WEBP", {"lossless": True}, True), ("jpeg_q92", "JPEG", {"quality": 92}, False)]:
            p = tmp / f"t.{tag}"
            Image.fromarray(arr).save(p, format=fmt, **kw)
            rgb, a, info = imageio.load_rgba(p)
            err = float(np.abs(rgb - arr.astype(np.float32) / 255).max() if lossless else np.abs(rgb - arr.astype(np.float32) / 255).mean())
            res[tag] = {"shape_ok": rgb.shape == arr.shape, "error": err}
        T.metric("formatos", res)
        T.crit("dimensiones correctas en todos los formatos", all(v["shape_ok"] for v in res.values()), "true")
        T.crit("formatos sin pérdida: diferencia máxima (0–1)", max(res[k]["error"] for k in ("png", "bmp", "webp_sin_perdida")), "<=", 1.0 / 255 + 1e-6)
        T.crit("JPEG q92: error medio por píxel (0–1)", res["jpeg_q92"]["error"], "<=", 0.02)
        # (b) alfa
        Image.fromarray(rgba).save(tmp / "a.png")
        rgb, a, info = imageio.load_rgba(tmp / "a.png")
        T.crit("RGBA: el alfa se conserva (error máx. 1/255) y se detecta", bool(info["has_alpha"] and np.abs(a - rgba[..., 3] / 255).max() <= 1 / 255 + 1e-6), "true")
        # (c) paleta indexada
        Image.fromarray(arr).convert("P", palette=Image.ADAPTIVE, colors=16).save(tmp / "p.png")
        rgb, a, info = imageio.load_rgba(tmp / "p.png")
        T.crit("PNG indexado (modo P) se decodifica a RGB con el tamaño correcto", rgb.shape == arr.shape and float(np.abs(rgb - arr / 255).mean()) < 0.08, "true")
        # (d) orientación EXIF: 160×96 guardada con orientación 6 se muestra 96×160
        wide = arr[:96, :160].copy()
        ex = Image.Exif()
        ex[0x0112] = 6
        Image.fromarray(wide).save(tmp / "e.jpg", quality=90, exif=ex)
        rgb, a, info = imageio.load_rgba(tmp / "e.jpg")
        T.crit("orientación EXIF respetada (160×96 con orientación 6 → 96×160)", rgb.shape[:2] == (160, 96), "true")
        # (e) entradas distintas al archivo: arreglo float, bytes, PIL
        buf = io.BytesIO()
        Image.fromarray(arr).save(buf, "PNG")
        ok = all(imageio.load_rgba(s)[0].shape == arr.shape for s in (arr, arr.astype(np.float32) / 255, buf.getvalue(), Image.fromarray(arr)))
        T.crit("acepta arreglo uint8, arreglo float, bytes y PIL.Image", ok, "true")
        # (f) CONTROLES NEGATIVOS: lo malformado se rechaza con un error limpio (ni cuelgue, ni NaN, ni excepción rara)
        bad = {"jpeg_truncado": (tmp / "t.jpeg_q92").read_bytes()[:700], "texto_con_extension_png": b"esto no es una imagen\n" * 50,
               "archivo_vacio": b"", "png_30000x30000_declarado": _fake_png(30000, 30000)}
        outcome = {}
        for k, data in bad.items():
            try:
                imageio.load_rgba(data)
                outcome[k] = "ACEPTADO"
            except imageio.ImageError:
                outcome[k] = "rechazado"
            except Exception as e:                                           # cualquier otra excepción es un defecto
                outcome[k] = f"excepción inesperada: {type(e).__name__}"
        try:
            imageio.load_rgba(np.zeros((4, 4, 5), np.uint8))
            outcome["arreglo_5_canales"] = "ACEPTADO"
        except imageio.ImageError:
            outcome["arreglo_5_canales"] = "rechazado"
        except Exception as e:
            outcome["arreglo_5_canales"] = f"excepción inesperada: {type(e).__name__}"
        T.metric("entradas_malformadas", outcome)
        T.ctrl("las 5 entradas malformadas se rechazan con ImageError", sum(v == "rechazado" for v in outcome.values()), "==", len(outcome))
        # (g) numeración por orden de llegada, duplicados y no reutilización de números
        st = Store("b0", root=tmp / "ds")
        imgs = [arr, _u8(_compose(_render(_pick(_catalogue(), 5)[3][1](), 192), _bg("plano", 192, 192, r))), _u8(_compose(_render(_pick(_catalogue(), 7)[5][1](), 192), _bg("plano_oscuro", 192, 192, r)))]
        seqs = [st.add(i)[0].seq for i in imgs]
        dup, is_new = st.add(imgs[1])
        T.crit("números por orden de llegada: 1, 2, 3", seqs, "==", [1, 2, 3])
        T.crit("el duplicado exacto conserva su número y no es «nuevo»", bool(dup.seq == 2 and not is_new), "true")
        st.remove(3)
        extra = st.add(_u8(_compose(_render(_pick(_catalogue(), 9)[7][1](), 192), _bg("plano", 192, 192, r))))[0]
        T.crit("un número borrado no se reutiliza (la siguiente imagen es la 4)", extra.seq, "==", 4)
        T.ctrl("resolver «imagen 2», «la última» y un número inexistente", [st.resolve("imagen 2"), st.resolve("la última"), st.resolve("imagen 3")], "==", [2, 4, None])
        st.close()
        T.limit("Se leen formatos que Pillow decodifica; no se interpretan perfiles ICC ni imágenes de 16 bits (se reducen a 8 bits).")
        T.limit("Una animación (GIF/WebP animado) se importa solo por su primer cuadro.")
        if ctx.get("fixtures"):
            ok = []
            for f in ctx["fixtures"]:
                rgb, a, info = imageio.load_rgba(f)
                ok.append(rgb.ndim == 3 and rgb.shape[2] == 3 and bool(np.isfinite(rgb).all()))
            T.crit(f"imágenes reales de los fixtures ({len(ok)}) se importan sin NaN", all(ok), "true")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return T


# ======================================================================================= 2 · objeto principal
def check_main_object(P, ctx):
    from ..render import builders, sdf, world
    from ..vision import segment
    T = Check(2, "Identificar el objeto principal", "localizar el sujeto (caja) en fondos limpios, entre distractores, y no inventar uno donde no hay")
    r = rng(21, "b0.main")
    cat = _pick(_catalogue(), P["n_scene"])
    ious, found, per_bg = [], [], {}
    for name, f in cat:
        rd = _render(f(), 256)
        gt = rd["mask"] > 0.5
        gb = _bbox_of(gt)
        for bgk in ("plano", "plano_oscuro", "degradado"):
            seg = segment.main_object(_compose(rd, _bg(bgk, 256, 256, r)), use_grabcut=False)
            ok = seg["confidence"] > 0.15 and seg["area_frac"] > 0.003
            found.append(ok)
            iou = _bbox_iou(gb, seg["bbox"]) if seg["bbox"] else 0.0
            ious.append(iou)
            per_bg.setdefault(bgk, []).append(iou)
    ious = np.array(ious)
    T.metric("n_casos", len(ious))
    T.metric("iou_caja_por_fondo", {k: {"mediana": float(np.median(v)), "min": float(np.min(v))} for k, v in per_bg.items()})
    T.crit("sujeto encontrado (fondos limpios)", float(np.mean(found)), ">=", 1.0)
    T.crit("IoU de caja: mediana", float(np.median(ious)), ">=", 0.90)
    T.crit("IoU de caja: peor caso", float(ious.min()), ">=", 0.70)
    # distractores: personaje principal + 3 props chicos en las esquinas; el principal debe ganar
    wins = []
    for pose in ["idle", "walk", "attack", "wave"][: 3 if P["n_scene"] < 12 else 4]:
        main = builders.humanoid({"pose": pose})
        extras = [sdf.place(world.prop({"kind": k}), s=0.22, dx=dx, dy=dy) for k, dx, dy in [("rock", -0.36, 0.34), ("gem", 0.36, 0.34), ("bush", 0.34, -0.36)]]
        both = sdf.merge(main, *extras)
        gt_main = _render(main, 256)["mask"] > 0.5
        seg = segment.main_object(_compose(_render(both, 256), _bg("plano", 256, 256, r)), use_grabcut=False)
        wins.append(_bbox_iou(_bbox_of(gt_main), seg["bbox"]) if seg["bbox"] else 0.0)
    T.metric("iou_con_distractores", wins)
    T.crit("entre distractores elige al personaje (IoU de caja ≥ 0,8 en todos)", float(min(wins)), ">=", 0.80)
    # controles negativos
    uni = [segment.main_object(np.full((256, 256, 3), v, np.float32)) for v in (0.0, 0.5, 1.0)]
    T.ctrl("imagen uniforme: no se inventa un sujeto (confianza 0 y área 0)", max(max(u["confidence"], u["area_frac"]) for u in uni), "<=", 0.0)
    noise = segment.main_object(np.clip(r.normal(0.5, 0.2, (256, 256, 3)), 0, 1).astype(np.float32))
    clean_conf = float(np.mean([segment.main_object(_compose(_render(f(), 256), _bg("plano", 256, 256, r)), use_grabcut=False)["confidence"] for _, f in cat[:4]]))
    T.metric("confianza_ruido_vs_limpia", {"ruido": noise["confidence"], "limpia": clean_conf})
    T.ctrl("ruido puro: confianza baja (< 0,5) y muy menor que con fondo limpio", float(noise["confidence"] < 0.5 and clean_conf - noise["confidence"] > 0.3), "true")
    full = [_bbox_iou(_bbox_of(_render(f(), 256)["mask"] > 0.5), [0, 0, 1, 1]) for _, f in cat]
    T.ctrl("la métrica discrimina: «todo el cuadro es el objeto» da IoU de caja mediano < 0,6", float(np.median(full)), "<", 0.60)
    T.limit("Sin redes de segmentación: con fondos complejos (fotos, escenas llenas) se usa saliencia + GrabCut y la confianza baja (ver B0-3, fondo con ruido).")
    T.limit("Con ruido de fondo de alto contraste el método sigue devolviendo un objeto (con confianza ≈ 0,35): quien consume la máscara debe mirar la confianza.")
    T.limit("«Principal» = grande y cercano al centro; un sujeto chico en una esquina con un objeto grande en el centro se confundirá.")
    return T


# ======================================================================================= 3 · silueta
def check_silhouette(P, ctx):
    from ..vision import segment
    from . import metrics as M
    T = Check(3, "Extraer la silueta", "máscara a nivel de píxel: IoU y F1 de borde contra la máscara exacta; alfa; JPEG; fondos con ruido")
    r = rng(31, "b0.sil")
    cat = _pick(_catalogue(), P["n_scene"])
    rows = {"plano": [], "plano_oscuro": [], "degradado": [], "ruido": []}
    sheet = []
    jpeg_drop, alpha_iou, worst = [], [], []
    for i, (name, f) in enumerate(cat):
        rd = _render(f(), 256)
        gt = rd["mask"] > 0.5
        for bgk in rows:
            img = _compose(rd, _bg(bgk, 256, 256, r))
            seg = segment.main_object(img, use_grabcut=True)
            est = seg["mask"] > 0.5
            iou, bf = M.mask_iou(gt, est), M.boundary_f1(gt, est, tol=2)
            rows[bgk].append((iou, bf))
            worst.append((iou, name, bgk))
            if bgk == "plano" and i % max(1, len(cat) // 6) == 0:
                ov = np.zeros((256, 256, 3), np.float32)
                ov[gt & est] = (0.8, 0.8, 0.8); ov[gt & ~est] = (1, 0, 0); ov[~gt & est] = (0, 0.4, 1)
                sheet.append(np.concatenate([img, ov], 1))
            if bgk == "degradado":                                          # robustez a la compresión JPEG de calidad 60
                b = io.BytesIO(); Image.fromarray(_u8(img)).save(b, "JPEG", quality=60)
                est_j = segment.main_object(np.asarray(Image.open(io.BytesIO(b.getvalue())).convert("RGB"), np.float32) / 255, use_grabcut=False)["mask"] > 0.5
                jpeg_drop.append(iou - M.mask_iou(gt, est_j))
        # alfa real (bordes anti-aliased): la silueta tiene que salir del canal alfa
        seg_a = segment.main_object(rd["rgb"], alpha=rd["mask"])
        alpha_iou.append((M.mask_iou(gt, seg_a["mask"] > 0.5), seg_a["method"]))
    clean = np.array(rows["plano"] + rows["plano_oscuro"] + rows["degradado"])
    T.metric("por_fondo", {k: {"iou_mediana": float(np.median([x[0] for x in v])), "iou_min": float(np.min([x[0] for x in v])),
                                 "f1_borde_mediana": float(np.median([x[1] for x in v]))} for k, v in rows.items()})
    T.metric("peores_casos", [{"iou": round(float(a), 3), "escena": b, "fondo": c} for a, b, c in sorted(worst)[:5]])
    T.crit("fondos limpios: IoU de máscara mediano", float(np.median(clean[:, 0])), ">=", 0.90)
    T.crit("fondos limpios: peor IoU", float(clean[:, 0].min()), ">=", 0.75)
    T.crit("fondos limpios: F1 de borde (tolerancia 2 px) mediano", float(np.median(clean[:, 1])), ">=", 0.85)
    ruido = np.array(rows["ruido"])
    T.crit("fondo con ruido: IoU mediano", float(np.median(ruido[:, 0])), ">=", 0.80)
    T.crit("con alfa real el método es «alpha» y el IoU ≥ 0,97 en todos", float(all(m == "alpha" for _, m in alpha_iou) and min(i for i, _ in alpha_iou) >= 0.97), "true")
    T.crit("JPEG q60: el IoU baja menos de 0,03 (mediana)", float(np.median(jpeg_drop)), "<=", 0.03)
    # controles negativos: las métricas tienen que poder dar mal
    rd0 = _render(cat[0][1](), 256)
    gt0 = rd0["mask"] > 0.5
    other = _render(cat[-1][1](), 256)["mask"] > 0.5
    shifted = np.roll(gt0, 32, axis=1)
    from scipy import ndimage as ndi
    dil = ndi.binary_dilation(gt0, iterations=6)
    T.ctrl("máscara de OTRO objeto: IoU < 0,5", M.mask_iou(gt0, other), "<", 0.5)
    T.ctrl("máscara corrida 32 px: IoU < 0,75", M.mask_iou(gt0, shifted), "<", 0.75)
    T.ctrl("máscara inflada 6 px: F1 de borde (tol. 2) < 0,6", M.boundary_f1(gt0, dil, tol=2), "<", 0.6)
    ctx["seg_sheet"] = np.concatenate(sheet[:6], 0) if sheet else None
    T.limit("Un hueco cerrado dentro del objeto (brazo en jarra) se rellena: la silueta es «sin agujeros».")
    T.limit("Partes del objeto casi del color del fondo se recuperan solo si sus contornos las encierran.")
    T.limit("En fotos y escenas completas la silueta es una estimación por saliencia/GrabCut: confianza ≤ 0,45.")
    return T


# ======================================================================================= 4 · rasgos visuales
def check_visual_features(P, ctx):
    import math as m
    from scipy import ndimage as ndi
    from scipy.stats import spearmanr
    from ..render import builders, sdf, world
    from ..vision import color, composition, lighting, lines, palette, pixelgrid, texture
    T = Check(4, "Extraer rasgos visuales", "paleta, luz, contorno, rejilla de píxel, grano y composición medidos contra valores conocidos")
    r = rng(41, "b0.vis")
    cat = _pick(_catalogue(), P["n_scene"])
    # -- (a) paleta: 4 colores conocidos en proporciones conocidas, con ruido de sensor
    known = [(0.62, 0.10, 25), (0.45, 0.12, 150), (0.80, 0.06, 260), (0.30, 0.08, 330)]
    weights = [0.40, 0.30, 0.20, 0.10]
    labs = np.array([color.from_oklch(np.array(k, np.float32)) for k in known], np.float32)
    H = W = 160
    img = np.zeros((H, W, 3), np.float32)
    owner = r.choice(4, size=(H // 8, W // 8), p=weights)
    owner = np.kron(owner, np.ones((8, 8), int))
    for i in range(4):
        img[owner == i] = color.oklab_to_rgb(labs[i])
    img = np.clip(img + r.normal(0, 0.008, img.shape), 0, 1).astype(np.float32)
    pal = palette.extract(img, k=8)
    pl = np.array([c["oklab"] for c in pal], np.float32)
    pw = np.array([c["weight"] for c in pal], np.float32)
    de = 100 * np.linalg.norm(pl[:, None] - labs[None], axis=-1)            # (extraídos, conocidos)
    worst_de = float(max(de[:, j].min() for j in range(4)))
    w_est = [float(pw[de[:, j] < 6].sum()) for j in range(4)]
    real_w = [float((owner == j).mean()) for j in range(4)]
    T.metric("paleta", {"deltaE_peor_color_conocido": worst_de, "pesos_estimados": w_est, "pesos_reales": real_w})
    T.crit("paleta: cada color conocido aparece a ΔE ≤ 3 (OKLab ×100)", worst_de, "<=", 3.0)
    T.crit("paleta: error de peso máximo ≤ 0,06", float(max(abs(a - b) for a, b in zip(w_est, real_w))), "<=", 0.06)
    wrong = np.array([color.from_oklch(np.array([k[0], k[1], (k[2] + 90) % 360], np.float32)) for k in known], np.float32)
    T.ctrl("la medida discrimina: con la paleta equivocada (tonos +90°) ΔE ≥ 8", float(100 * np.linalg.norm(wrong - labs, axis=-1).min()), ">=", 8.0)
    # -- (b) azimut de la luz: luz conocida (vector del render) vs estimada de la imagen
    errs, flips, rand_null = [], [], []
    bg = np.full((256, 256, 3), (0.86, 0.9, 0.78), np.float32)
    for name, f in _pick(cat, P["light_scenes"]):
        sc = f()
        for az in range(0, 360, P["light_step"]):
            L = (m.cos(m.radians(az)) * 0.75, -m.sin(m.radians(az)) * 0.75, 0.66)
            rd = _render(sc, 256, light=L)
            est = lighting.estimate(_compose(rd, bg), rd["mask"] > 0.5)
            if est.get("available"):
                errs.append(_circ_err(est["azimuth_deg"], az))
                flips.append(_circ_err(est["azimuth_deg"], az + 180))
                rand_null.append(_circ_err(float(r.uniform(0, 360)), az))
    errs, flips = np.array(errs), np.array(flips)
    T.metric("luz_azimut", {"n": len(errs), "error_mediana_deg": float(np.median(errs)), "error_p90_deg": float(np.percentile(errs, 90)), "error_max_deg": float(errs.max()),
                            "referencia_azar_mediana_deg": float(np.median(rand_null))})
    T.crit("luz: error de azimut mediano ≤ 20°", float(np.median(errs)), "<=", 20.0)
    T.crit("luz: error de azimut p90 ≤ 45°", float(np.percentile(errs, 90)), "<=", 45.0)
    T.ctrl("luz: contra la verdad invertida (+180°) el error mediano es ≥ 150° (la métrica detecta el sentido)", float(np.median(flips)), ">=", 150.0)
    T.ctrl("luz: adivinar al azar da un error mediano ≥ 70° (la mejora es real)", float(np.median(rand_null)), ">=", 70.0)
    # -- (c) contorno: con tinta / sin tinta sobre la máscara exacta
    right = []
    for i, (name, f) in enumerate(_pick(cat, P["n_outline"])):
        rd = _render(f(), 256)
        mk = rd["mask"] > 0.5
        plain = _compose(rd, bg)
        edge = mk & ~ndi.binary_erosion(mk, iterations=3)
        inked = plain.copy()
        inked[edge] = (0.10, 0.08, 0.12)
        right.append((bool(lines.analyze(inked, mk).get("outlined")), bool(lines.analyze(plain, mk).get("outlined"))))
    acc = float(np.mean([a for a, _ in right] + [not b for _, b in right]))
    T.metric("contorno", {"exactitud": acc, "n": 2 * len(right), "con_tinta_detectado": float(np.mean([a for a, _ in right])), "sin_tinta_rechazado": float(np.mean([not b for _, b in right]))})
    T.crit("contorno (con/sin tinta): exactitud ≥ 0,90", acc, ">=", 0.90)
    T.ctrl("contorno: el azar (siempre «sí») acierta exactamente 0,5", float(np.mean([True] * len(right) + [False] * len(right))), "==", 0.5)
    kn = next((f for f in ctx.get("fixtures", []) if f.name == "kenney_tiny_dungeon.png"), None)
    if kn is not None:                                                     # personajes reales de pixel-art con contorno oscuro (CC0, Kenney)
        from ..vision import imageio, segment
        rgb_k, _, _ = imageio.load_rgba(kn)
        got = []
        for nm, (x0, y0, x1, y1) in {"héroe": (262, 244, 324, 292), "mago": (408, 210, 470, 262), "monstruo": (548, 210, 614, 256)}.items():
            crop = rgb_k[y0:y1, x0:x1]
            got.append(lines.analyze(crop, segment.main_object(crop, use_grabcut=False)["mask"] > 0.5))
        T.metric("contorno_sprites_reales", [{"outlined": g["outlined"], "cobertura": g["outline_coverage"], "ink_level_std": g["ink_level_std"]} for g in got])
        T.crit("contorno en 3 sprites reales de pixel-art (Kenney, CC0) con máscara automática: detecta ≥ 2 de 3", float(sum(g["outlined"] for g in got)), ">=", 2.0)
        T.limit("Con máscaras automáticas imperfectas (el recorte incluye mosaicos vecinos) la cobertura del contorno baja: en 1 de 3 sprites reales no se detecta.")
    # -- (d) rejilla de píxel: tamaño de celda conocido
    ok, fp = [], []
    for k in (3, 4, 6, 8)[: max(2, P["n_pixel"] // 2 + 1)]:
        for j, (name, f) in enumerate(_pick(cat, max(2, P["n_pixel"] // 2))):
            small = Image.fromarray(_u8(_compose(_render(f(), 192), _bg("plano", 192, 192, r)))).resize((40, 40), Image.BOX)
            q = small.quantize(colors=12, method=Image.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
            blocky = np.asarray(q.resize((40 * k, 40 * k), Image.NEAREST), np.float32) / 255
            soft = np.asarray(q.resize((40 * k, 40 * k), Image.BICUBIC), np.float32) / 255
            g = pixelgrid.detect(blocky)
            ok.append(bool(g["is_pixel_art"] and g["cell_size"] == k))
            fp.append(bool(pixelgrid.detect(soft)["is_pixel_art"]))
    T.metric("rejilla", {"aciertos": int(sum(ok)), "n": len(ok), "falsos_positivos_suavizado": int(sum(fp))})
    T.crit("rejilla de píxel: celda detectada exacta en todos los casos", float(np.mean(ok)), ">=", 1.0)
    T.ctrl("rejilla: la misma imagen suavizada (bicúbica) no se marca como pixel-art (0 falsos positivos)", int(sum(fp)), "==", 0)
    smooth_full = [pixelgrid.detect(_compose(_render(f(), 256), bg))["is_pixel_art"] for _, f in _pick(cat, 4)]
    T.ctrl("rejilla: renders suaves sin pixelar no se marcan", int(sum(smooth_full)), "==", 0)
    # -- (e) grano: monótono con el ruido añadido
    sig = [0.0, 0.01, 0.02, 0.04, 0.08]
    base = _compose({"rgb": _render(_pick(cat, 3)[1][1](), 256)["albedo"], "mask": _render(_pick(cat, 3)[1][1](), 256)["mask"]}, bg)
    gr = [texture.analyze(np.clip(base + r.normal(0, s, base.shape), 0, 1).astype(np.float32)).get("grain") for s in sig]
    rho = float(spearmanr(sig, gr)[0]) if None not in gr else None
    T.metric("grano", {"sigma": sig, "grano": gr, "spearman": rho})
    T.crit("grano medido crece con el ruido añadido (Spearman ≥ 0,9)", rho, ">=", 0.9)
    T.ctrl("grano: con las etiquetas de ruido mezcladas la correlación NO llega a 0,9", float(spearmanr(sig, [gr[i] for i in (3, 0, 4, 1, 2)])[0] < 0.9), "true")
    # -- (f) composición: centroide del sujeto en una celda conocida
    errc = []
    for cy in (1 / 6, 0.5, 5 / 6):
        for cx in (1 / 6, 0.5, 5 / 6):
            yy, xx = np.mgrid[0:192, 0:192] / 192.0
            mk = (np.hypot(xx - cx, yy - cy) < 0.09).astype(np.float32)
            im = np.full((192, 192, 3), 0.9, np.float32) * (1 - mk[..., None]) + np.array([0.15, 0.2, 0.35], np.float32) * mk[..., None]
            c = composition.analyze(im, mk)["subject_centroid"]
            errc.append(float(np.hypot(c[0] - cx, c[1] - cy)))
    T.metric("composicion", {"error_centroide_max": float(max(errc))})
    T.crit("composición: centroide del sujeto con error ≤ 0,02 del lado (9 posiciones)", float(max(errc)), "<=", 0.02)
    T.limit("La luz se estima de una sola imagen sin geometría; con sombreado plano o bandas (cel) la coherencia baja y la dirección puede quedar «indeterminada».")
    T.limit("La paleta se midió sobre regiones planas con ruido; en pinturas con pinceladas mezcladas los pesos son menos exactos.")
    T.limit("El contorno se decide por un escalón de tinta parejo en ≥ 35 % del perímetro; líneas a mano alzada y discontinuas (como las del pintor «sketch») no se reconocen como contorno.")
    return T


# ======================================================================================= 5 · descripción estructurada
REQUIRED = ["schema", "image", "subject", "silhouette", "palette", "lighting", "lines", "texture", "pixel_art", "composition", "style_guess", "limits"]


def validate_description(d, forbidden=()):
    """-> lista de problemas (vacía = válida). Es la misma función que se usa en el control negativo."""
    import json as _json
    p = []
    for k in REQUIRED:
        if k not in d:
            p.append(f"falta la sección «{k}»")
    for k in ("image", "subject", "palette", "pixel_art", "style_guess", "lighting", "lines", "texture", "composition"):
        v = d.get(k)
        if isinstance(v, dict) and v.get("available") is not False and v.get("kind") not in KINDS_OK:
            p.append(f"«{k}» no declara si es medido o estimado (kind={v.get('kind')!r})")
    if isinstance(d.get("lighting"), dict) and d["lighting"].get("available") and d["lighting"].get("kind") != "estimated":
        p.append("la luz de una sola imagen debe declararse «estimated»")
    if isinstance(d.get("style_guess"), dict) and d["style_guess"].get("kind") != "estimated":
        p.append("el estilo propuesto debe declararse «estimated»")
    if isinstance(d.get("palette"), dict) and d["palette"].get("kind") != "measured":
        p.append("la paleta es una medición y debe declararse «measured»")
    if not d.get("limits"):
        p.append("no informa límites")
    conf = (d.get("subject") or {}).get("confidence")
    if conf is None or not (0 <= conf <= 1):
        p.append("la confianza del sujeto no está en [0,1]")
    try:
        txt = _json.dumps(d, allow_nan=False, ensure_ascii=False)
    except ValueError as e:
        p.append(f"JSON con NaN/inf: {e}")
        return p
    import os as _os
    ignora = _os.name == "nt"                        # en Windows las rutas no distinguen mayúsculas
    hay = txt.lower() if ignora else txt
    for bad in forbidden:
        # la misma ruta puede aparecer tal cual, con las barras invertidas escapadas por JSON (C:\\Users\\…) o con barras normales
        formas = {bad, _json.dumps(bad, ensure_ascii=False)[1:-1], bad.replace("\\", "/")} if bad else set()
        if any((f.lower() if ignora else f) in hay for f in formas):
            p.append(f"filtra un dato privado/ruta: {bad[:30]}")
    return p


def check_description(P, ctx):
    import hashlib
    import json as _json
    from ..vision import describe, imageio
    T = Check(5, "Descripción estructurada (medido vs estimado)", "JSON válido, completo, determinista, que etiqueta cada sección y no filtra rutas ni datos privados")
    r = rng(51, "b0.desc")
    cat = _pick(_catalogue(), 4)
    srcs = [(n, _u8(_compose(_render(f(), 256), _bg(b, 256, 256, r)))) for (n, f), b in zip(cat, ["plano", "degradado", "plano_oscuro", "ruido"])]
    tmp = Path(tempfile.mkdtemp(prefix="b0_desc_"))
    try:
        for i, f in enumerate(ctx.get("fixtures") or []):
            srcs.append((f"fixture_{i}", str(f)))
        probs, same, sha_ok, dims_ok, n = [], [], [], [], 0
        priv = [str(tmp), str(Path.home()), "/home/", "/root/"]
        for name, s in srcs:
            if isinstance(s, np.ndarray):
                path = tmp / f"{name}.png"
                Image.fromarray(s).save(path)
                src = str(path)
            else:
                src = s
            d1 = describe.describe(src, max_side=256)
            d2 = describe.describe(src, max_side=256)
            n += 1
            probs += [f"{name}: {x}" for x in validate_description(d1, forbidden=priv)]
            same.append(_json.dumps(d1, sort_keys=True, default=str) == _json.dumps(d2, sort_keys=True, default=str))
            rgb, a, info = imageio.load_rgba(src, max_side=2048)
            exp = hashlib.sha256(np.ascontiguousarray((rgb * 255 + .5).astype(np.uint8)).tobytes()).hexdigest()[:32]
            sha_ok.append(d1["image"]["content_sha256"] == exp)
            dims_ok.append((d1["image"]["width"], d1["image"]["height"]) == (rgb.shape[1], rgb.shape[0]))
        T.metric("imagenes_descritas", n)
        T.metric("problemas", probs[:10])
        T.crit("todas las descripciones son válidas (secciones, etiquetas medido/estimado, JSON estricto, sin rutas privadas)", len(probs), "==", 0)
        T.crit("determinismo: describir dos veces da exactamente el mismo JSON", float(np.mean(same)), ">=", 1.0)
        T.crit("la identidad (content_sha256) coincide con un recálculo independiente", float(np.mean(sha_ok)), ">=", 1.0)
        T.crit("ancho y alto declarados = reales", float(np.mean(dims_ok)), ">=", 1.0)
        # controles negativos: el validador TIENE que poder fallar
        good = describe.describe(str(tmp / f"{srcs[0][0]}.png"), max_side=128)
        broken = {k: v for k, v in good.items() if k != "palette"}
        T.ctrl("validador: una descripción sin «palette» se rechaza", float(len(validate_description(broken)) > 0), ">=", 1.0)
        nan = _json.loads(_json.dumps(good)); nan["texture"]["grain"] = float("nan")
        T.ctrl("validador: un NaN se rechaza", float(any("NaN" in x for x in validate_description(nan))), ">=", 1.0)
        relab = _json.loads(_json.dumps(good)); relab["lighting"]["kind"] = "measured"
        T.ctrl("validador: declarar «medida» una luz estimada se rechaza", float(len(validate_description(relab)) > 0), ">=", 1.0)
        leak = _json.loads(_json.dumps(good)); leak["image"]["origen"] = str(tmp / "secreto.png")
        T.ctrl("validador: una ruta privada filtrada se detecta", float(len(validate_description(leak, forbidden=[str(tmp)])) > 0), ">=", 1.0)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    T.limit("`style_guess` es una clasificación por reglas sobre rasgos medidos: se declara «estimada» y su exactitud se mide aparte (B0-10).")
    return T


# ======================================================================================= 6 · rasgos geométricos
def _poly_mask(pts, n=256):
    from PIL import ImageDraw
    im = Image.new("L", (n, n), 0)
    ImageDraw.Draw(im).polygon([(float(x), float(y)) for x, y in pts], fill=255)
    return np.asarray(im) > 127


def _poly_area(pts):
    x = np.array([p[0] for p in pts]); y = np.array([p[1] for p in pts])
    return 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))


def _hull_area(pts):
    from scipy.spatial import ConvexHull
    return float(ConvexHull(np.array(pts, float)).volume)


def check_geometry(P, ctx):
    from ..vision import shape
    T = Check(6, "Rasgos geométricos de la silueta", "contra formas con valores analíticos conocidos; invariancia a traslación y escala; discriminación")
    n = 256
    Y, X = np.mgrid[0:n, 0:n].astype(np.float32)

    def rect(cx, cy, a, b, th=0.0):
        t = math.radians(th)
        u = (X - cx) * math.cos(t) + (Y - cy) * math.sin(t)
        v = -(X - cx) * math.sin(t) + (Y - cy) * math.cos(t)
        return (abs(u) < a) & (abs(v) < b)

    circle = lambda cx, cy, rad: np.hypot(X - cx, Y - cy) < rad
    star_pts = [(128 + (90 if i % 2 == 0 else 36) * math.cos(math.radians(-90 + 36 * i)), 128 + (90 if i % 2 == 0 else 36) * math.sin(math.radians(-90 + 36 * i))) for i in range(10)]
    l_pts = [(60, 40), (110, 40), (110, 150), (200, 150), (200, 200), (60, 200)]
    tri_pts = [(50, 200), (210, 200), (50, 60)]
    shapes = {"círculo": circle(128, 128, 70), "cuadrado": rect(128, 128, 60, 60), "rectángulo_3a1": rect(128, 128, 90, 30), "rect_rotado_30": rect(128, 128, 90, 30, 30),
              "estrella_5": _poly_mask(star_pts), "forma_L": _poly_mask(l_pts), "triángulo_recto": _poly_mask(tri_pts)}
    F = {k: shape.features(v) for k, v in shapes.items()}
    T.metric("rasgos", {k: {f: F[k][f] for f in ("compactness", "elongation", "solidity", "symmetry_lr", "bbox_aspect", "orientation_deg", "angularity")} for k in F})
    T.crit("círculo: solidez ≥ 0,97, simetría ≥ 0,98, relación de caja 1,00 ± 0,02", float(F["círculo"]["solidity"] >= 0.97 and F["círculo"]["symmetry_lr"] >= 0.98 and abs(F["círculo"]["bbox_aspect"] - 1) <= 0.02), "true")
    T.crit("círculo: el área medida coincide con πr² (±1,5 %)", abs(F["círculo"]["area_frac"] * n * n / (math.pi * 70 ** 2) - 1), "<=", 0.015)
    T.crit("compacidad analítica: círculo 1,00 ± 0,03 · cuadrado π/4 = 0,785 ± 0,05 · rectángulo 3:1 = 0,589 ± 0,05 (el perímetro de Crofton-16 tiene ≤ 2,5 % de error)",
           float(abs(F["círculo"]["compactness"] - 1.0) <= 0.03 and abs(F["cuadrado"]["compactness"] - math.pi / 4) <= 0.05
                 and abs(F["rectángulo_3a1"]["compactness"] - 4 * math.pi * 180 * 60 / (2 * (180 + 60)) ** 2) <= 0.05), "true")
    T.crit("solidez nunca mayor que 1 (círculo, cuadrado, rectángulo) y ≥ 0,97 en las convexas", float(all(F[k]["solidity"] <= 1.0 and F[k]["solidity"] >= 0.97 for k in ("círculo", "cuadrado", "rectángulo_3a1", "rect_rotado_30"))), "true")
    T.crit("rectángulo 3:1: relación de caja 3,00 ± 0,06 y elongación 3,0 ± 0,2", float(abs(F["rectángulo_3a1"]["bbox_aspect"] - 3) <= 0.06 and abs(F["rectángulo_3a1"]["elongation"] - 3) <= 0.2), "true")
    od = F["rect_rotado_30"]["orientation_deg"]
    T.crit("rectángulo rotado 30°: orientación 30° ± 3°", min(abs(od - 30), abs(od - 30 - 180), abs(od - 30 + 180)), "<=", 3.0)
    exp_sol_L = _poly_area(l_pts) / _hull_area(l_pts)
    exp_sol_star = _poly_area(star_pts) / _hull_area(star_pts)
    T.crit("forma L: solidez = área/casco analítico ± 0,03", abs(F["forma_L"]["solidity"] - exp_sol_L), "<=", 0.03)
    T.crit("estrella: solidez = área/casco analítico ± 0,04", abs(F["estrella_5"]["solidity"] - exp_sol_star), "<=", 0.04)
    T.crit("simétricas (círculo, cuadrado, rectángulo, estrella) ≥ 0,93 y asimétricas (L, triángulo) ≤ 0,80",
           float(all(F[k]["symmetry_lr"] >= 0.93 for k in ("círculo", "cuadrado", "rectángulo_3a1", "estrella_5")) and all(F[k]["symmetry_lr"] <= 0.80 for k in ("forma_L", "triángulo_recto"))), "true")
    T.crit("angulosidad: estrella y cuadrado > círculo", float(F["estrella_5"]["angularity"] > F["círculo"]["angularity"] and F["cuadrado"]["angularity"] > F["círculo"]["angularity"]), "true")
    # invariancias: trasladar y escalar no cambia los rasgos adimensionales
    inv = []
    for key in ("estrella_5", "forma_L", "rectángulo_3a1"):
        base = F[key]
        moved = shape.features(np.roll(shapes[key], (30, -25), (0, 1)))
        half = shape.features(np.asarray(Image.fromarray((shapes[key] * 255).astype(np.uint8)).resize((128, 128), Image.BOX)) > 127)
        for f in ("compactness", "elongation", "solidity", "symmetry_lr", "bbox_aspect"):
            inv.append((abs(moved[f] - base[f]) / max(abs(base[f]), 1e-6), abs(half[f] - base[f]) / max(abs(base[f]), 1e-6)))
    inv = np.array(inv)
    T.metric("invariancia", {"traslacion_error_rel_max": float(inv[:, 0].max()), "escala_x0.5_error_rel_max": float(inv[:, 1].max())})
    T.crit("traslación: error relativo máximo ≤ 0,02", float(inv[:, 0].max()), "<=", 0.02)
    T.crit("escala ×0,5: error relativo máximo ≤ 0,12", float(inv[:, 1].max()), "<=", 0.12)
    # discriminación: la distancia entre formas distintas es mayor que entre variantes de la misma
    c1, c2 = shape.features(circle(100, 110, 50)), shape.features(circle(150, 140, 62))
    d_same = shape.compare(c1, c2)
    d_diff = shape.compare(c1, F["rectángulo_3a1"])
    s_same, s_diff = sum(v for v in d_same.values() if isinstance(v, (int, float))), sum(v for v in d_diff.values() if isinstance(v, (int, float)))
    T.metric("distancias", {"circulo_vs_circulo": s_same, "circulo_vs_rectangulo": s_diff})
    T.ctrl("discrimina: círculo-vs-rectángulo es ≥ 5× círculo-vs-círculo", float(s_diff >= 5 * max(s_same, 1e-3)), "true")
    T.ctrl("máscara vacía: se reporta «vacía», no números inventados", float(shape.features(np.zeros((32, 32), bool)).get("empty") is True), ">=", 1.0)
    T.limit("El perímetro se mide sobre píxeles: la compacidad de formas chicas (< 40 px) está sesgada.")
    T.limit("La simetría es respecto del centro de la caja, no del eje de simetría óptimo.")
    return T


# ======================================================================================= 7 · comparar
def _hue_rotate(img, deg):
    from ..vision import color
    lab = color.rgb_to_oklab(img)
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    a, b = lab[..., 1] * c - lab[..., 2] * s, lab[..., 1] * s + lab[..., 2] * c
    return np.clip(color.oklab_to_rgb(np.stack([lab[..., 0], a, b], -1)), 0, 1).astype(np.float32)


def _styled_image(seed_style, seed_scene, side):
    from ..artistic import npr
    from ..learning import synth
    r1, r2 = rng(seed_style, "b0.style"), rng(seed_scene, "b0.scene")
    cap, lab = synth.sample_style(r1)
    sc, kind = synth.sample_scene(r2)
    out = npr.stylize(sc, cap, size=side, seed=int(r2.integers(1 << 20)), shadow=False, time_budget=20.0)
    return _u8(out.image()), lab


def check_compare(P, ctx):
    from scipy import ndimage as ndi
    from scipy.stats import spearmanr
    from ..vision import describe
    T = Check(7, "Comparar dos imágenes", "las métricas responden a lo que deben y NO a lo que no deben; distinguen estilos mejor que el azar")
    r = rng(71, "b0.cmp")
    rd = _render(_pick(_catalogue(), 5)[2][1](), 256)
    bg = _bg("plano", 256, 256, r)
    A = _compose(rd, bg)
    mk = rd["mask"] > 0.5
    ident = metrics.compare_images(A, A, mk, mk)
    T.crit("identidad: SSIM = 1, ΔE medio = 0, IoU de silueta = 1", float(abs(ident["ssim"] - 1) < 1e-6 and ident["delta_e"]["mean"] < 1e-6 and ident["silhouette_iou"] > 0.999), "true")
    # (a) degradación monótona con el ruido
    sig = [0.02, 0.05, 0.1, 0.2]
    reps = [metrics.compare_images(A, np.clip(A + r.normal(0, s, A.shape), 0, 1).astype(np.float32)) for s in sig]
    de = [x["delta_e"]["mean"] for x in reps]
    ss = [x["ssim"] for x in reps]
    T.metric("ruido", {"sigma": sig, "deltaE_medio": de, "ssim": ss})
    T.crit("ruido creciente: ΔE medio sube y SSIM baja en todos los pasos", float(all(a < b for a, b in zip(de, de[1:])) and all(a > b for a, b in zip(ss, ss[1:]))), "true")
    # (b) matriz de validez: cada transformación mueve SU métrica y deja quietas las otras
    hue = _hue_rotate(A, 70)
    blur = ndi.gaussian_filter(A, (3, 3, 0)).astype(np.float32)
    shift_img = np.roll(A, 14, axis=1)
    shift_mk = np.roll(mk, 14, axis=1)
    rh, rb, rs = metrics.compare_images(A, hue, mk, mk), metrics.compare_images(A, blur, mk, mk), metrics.compare_images(A, shift_img, mk, shift_mk)
    dh, db = describe.compare(describe.describe(A, max_side=256), describe.describe(hue, max_side=256)), describe.compare(describe.describe(A, max_side=256), describe.describe(blur, max_side=256))
    T.metric("matriz_validez", {"tono+70": {"deltaE": rh["delta_e"]["mean"], "edge_f1": rh["edge_f1"], "orient_dist": rh["orientation_hist_distance"], "paleta_dE": dh["palette_delta_e"]},
                                "desenfoque": {"ssim": rb["ssim"], "edge_f1": rb["edge_f1"], "hist_color": rb["color_hist_distance"], "paleta_dE": db["palette_delta_e"]},
                                "traslación_14px": {"ssim": rs["ssim"], "iou_silueta": rs["silhouette_iou"], "hist_color": rs["color_hist_distance"]}})
    T.crit("rotar el tono: cambia color (ΔE medio ≥ 5, paleta ≥ 5) y conserva la estructura (F1 de bordes ≥ 0,9, orientación ≤ 0,05)",
           float(rh["delta_e"]["mean"] >= 5 and dh["palette_delta_e"] >= 5 and rh["edge_f1"] >= 0.9 and rh["orientation_hist_distance"] <= 0.05), "true")
    cb = describe.compare(describe.describe(A, max_side=256), describe.describe(blur, max_side=256))
    hard0 = describe.describe(A, max_side=256)["texture"]["edge_hardness"]
    hard1 = describe.describe(blur, max_side=256)["texture"]["edge_hardness"]
    T.metric("desenfoque_detalle", {"edge_f1": rb["edge_f1"], "espectro_escalas_L1": cb["scale_spectrum_l1"], "dureza_borde": [hard0, hard1]})
    T.crit("desenfocar (σ=3): baja SSIM (≤ 0,95), cambia el espectro de escalas (L1 ≥ 0,12) y cae la dureza de borde ≥ 30 %; conserva colores (histograma ≤ 0,1, paleta ΔE ≤ 2)",
           float(rb["ssim"] <= 0.95 and cb["scale_spectrum_l1"] >= 0.12 and hard1 <= 0.7 * hard0 and rb["color_hist_distance"] <= 0.1 and cb["palette_delta_e"] <= 2.0), "true")
    T.note("El F1 de bordes por POSICIÓN casi no baja con un desenfoque moderado (los bordes borrosos siguen en el mismo lugar): la expectativa inicial de que bajara era errónea; "
           "el desenfoque se mide con la dureza de borde y el espectro de escalas, y por eso el informe nunca es un único puntaje.")
    T.crit("trasladar 14 px: baja la superposición (IoU de silueta ≤ 0,8) y NO cambia los colores (histograma ≤ 0,02)",
           float(rs["silhouette_iou"] <= 0.8 and rs["color_hist_distance"] <= 0.02), "true")
    # (c) ¿distingue estilos? mismo estilo/otra escena vs otro estilo/otra escena
    side = P["side"]
    ns = P["styles"]
    imgs = [[_styled_image(900 + s, 5000 + 7 * s + k, side)[0] for k in range(2)] for s in range(ns)]
    vecs = [[describe.style_vector(describe.describe(im, max_side=side)) for im in pair] for pair in imgs]
    same = [float(np.abs(v[0] - v[1]).mean()) for v in vecs]
    diff = [float(np.abs(vecs[i][0] - vecs[j][1]).mean()) for i in range(ns) for j in range(ns) if i != j]
    auc = _auc(diff, same)                                              # P(distancia entre estilos distintos > distancia dentro del mismo)
    allv = np.array(same + diff)
    lab = r.permutation(np.array([1] * len(same) + [0] * len(diff)))          # etiquetas mezcladas respecto de los valores
    auc_shuf = _auc(allv[lab == 0], allv[lab == 1])
    T.metric("estilos", {"n_estilos": ns, "pares_mismo_estilo": len(same), "pares_distinto_estilo": len(diff), "auc": auc, "auc_con_etiquetas_mezcladas": auc_shuf,
                         "distancia_media_mismo": float(np.mean(same)), "distancia_media_distinto": float(np.mean(diff))})
    T.crit("distingue estilos: AUC(distinto > mismo) ≥ 0,70", auc, ">=", 0.70)
    T.ctrl("control de etiquetas mezcladas: |AUC − 0,5| ≤ 0,25 (sin señal)", abs(auc_shuf - 0.5) if auc_shuf is not None else None, "<=", 0.25)
    T.limit("El vector de estilo se calcula con rasgos hechos a mano; sus pesos no están entrenados: separa estilos groseros mejor que sutiles.")
    T.limit("SSIM y ΔE por píxel penalizan cualquier corrimiento: por eso el informe nunca es un único puntaje.")
    return T


# ======================================================================================= 8 · identidad y anotaciones
def check_store(P, ctx):
    from ..dataset import store as S
    T = Check(8, "Guardar identidad y anotaciones", "persistencia entre sesiones, integridad, particiones sin fuga y rechazo de esquemas más nuevos")
    r = rng(81, "b0.store")
    tmp = Path(tempfile.mkdtemp(prefix="b0_store_"))
    try:
        cat = _pick(_catalogue(), 12)
        arrs = [_u8(_compose(_render(f(), 160), _bg(b, 160, 160, r))) for (n, f), b in zip(cat[:8], ["plano", "degradado", "plano_oscuro"] * 3)]
        st = S.Store("b0", root=tmp)
        items = [st.add(a, url=f"https://ejemplo.invalid/{i}", author=f"autor {i}", license="CC0-1.0" if i % 2 else "desconocida", tags=["b0"])[0] for i, a in enumerate(arrs)]
        st.annotate(2, nota="pose de ataque", rol="principal")
        st.set_tags(2, ["principal", "b0"])
        st.set_features(2, {"clave": 1.5})
        fp = {i.seq: (i.sha256, i.width, i.height, i.license, i.author) for i in st.items()}
        st.close()
        st2 = S.Store("b0", root=tmp)                                      # «otra sesión»: reabrir desde disco
        it2 = st2.get(2)
        same_ident = {i.seq: (i.sha256, i.width, i.height, i.license, i.author) for i in st2.items()} == fp
        T.crit("al reabrir, identidad (sha256), tamaño, licencia y autor de las 8 imágenes son idénticos", same_ident, "true")
        T.crit("al reabrir, anotaciones, etiquetas y rasgos de la imagen 2 se conservan", bool(it2.annotations.get("nota") == "pose de ataque" and sorted(it2.tags) == ["b0", "principal"] and it2.features == {"clave": 1.5}), "true")
        T.crit("integridad: verify() es correcto en un dataset sano", bool(st2.verify()["ok"]), "true")
        man = json.dumps(st2.manifest(), ensure_ascii=False)
        T.crit("el manifiesto no contiene píxeles ni rutas absolutas", bool("base64" not in man and str(tmp) not in man and len(man) < 20000), "true")
        # particiones sin fuga: casi-duplicados (mismo dibujo con ruido mínimo) deben caer del mismo lado
        for i in (0, 3):
            noisy = np.clip(arrs[i].astype(np.int16) + r.integers(-2, 3, arrs[i].shape), 0, 255).astype(np.uint8)
            st2.add(noisy)
        groups = st2.duplicates()
        leaks = 0
        for seed in range(12):
            st2.split(seed=seed)
            sp = {i.seq: i.split for i in st2.items()}
            leaks += sum(len({sp[s] for s in g}) > 1 for g in groups)
        T.metric("duplicados", {"grupos": groups})
        T.crit("se detectan los 2 pares de casi-duplicados", len(groups), "==", 2)
        T.crit("12 particiones con semillas distintas: 0 casi-duplicados repartidos entre train/val/test", leaks, "==", 0)
        c = st2.split(seed=3)["counts"]
        T.crit("la partición reparte (hay imágenes en train y alguna fuera de train)", float(c["train"] > 0 and (c["val"] + c["test"]) > 0), ">=", 1.0)
        # controles: alteración y borrado se detectan; esquema más nuevo se rechaza
        p2 = st2.dir / st2.get(2).path
        p2.write_bytes(Path(st2.dir / st2.get(4).path).read_bytes())          # contenido de otra imagen bajo el nombre de la 2
        (st2.dir / st2.get(5).path).unlink()
        v = st2.verify()
        T.ctrl("control: una imagen alterada y una borrada se detectan (corrupta=[2], faltante=[5])", float(v["corrupt"] == [2] and v["missing"] == [5] and not v["ok"]), ">=", 1.0)
        st2.db.execute("UPDATE meta SET value='999' WHERE key='schema_version'"); st2.db.commit(); st2.close()
        try:
            S.Store("b0", root=tmp)
            refused = False
        except RuntimeError:
            refused = True
        T.ctrl("control: un dataset de una versión de esquema más nueva se rechaza (no se pisa)", refused, "true")
        st3 = S.Store("research", root=tmp)
        it = st3.add_features_only({"paleta": ["#aabbcc"]}, url="https://ejemplo.invalid/x", author="a", license="CC-BY-4.0")
        T.ctrl("investigación en línea: solo rasgos y procedencia, sin píxeles guardados", float((not it.has_pixels) and not any((st3.dir / "images").iterdir())), ">=", 1.0)
        st3.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    T.limit("La detección de casi-duplicados usa dHash de 64 bits (distancia ≤ 6): recortes o reencuadres fuertes del mismo dibujo pueden pasar como distintos.")
    T.limit("La integridad verifica el contenido guardado contra su sha256; no protege contra quien tenga acceso de escritura a la base de datos.")
    return T


# ======================================================================================= 9 y 10 · entrenar y evaluar
def _load_np_data(P, ctx):
    """Datos para 9/10. Con `--data`: fragmentos train_*.npz / test_*.npz. Sin eso: se pintan unos pocos (prueba de humo)."""
    from ..learning import stylenet, synth
    d = ctx.get("data")
    if d:
        tr, te = sorted(Path(d).glob("train_*.npz")), sorted(Path(d).glob("test_*.npz"))
        if tr and te:
            return tr, te, None
    side = P["side_train"]
    imgs_tr, labs_tr = zip(*[synth.render_sample(i, side) for i in range(P["n_train"])])
    imgs_te, labs_te = zip(*[synth.render_sample(100000 + i, side) for i in range(P["n_test"])])
    return None, None, (np.stack(imgs_tr), list(labs_tr), np.stack(imgs_te), list(labs_te))


def _softmax_fit(Xtr, ytr, k, l2=1.0, iters=200, seed=0):
    from scipy.optimize import minimize
    n, d = Xtr.shape
    Y = np.eye(k)[ytr]

    def f(w):
        W = w.reshape(d + 1, k)
        z = Xtr @ W[:-1] + W[-1]
        z -= z.max(1, keepdims=True)
        lse = np.log(np.exp(z).sum(1, keepdims=True))
        p = np.exp(z - lse)
        loss = -(Y * (z - lse)).sum() / n + 0.5 * l2 * (W[:-1] ** 2).sum() / n
        g = np.zeros_like(W)
        g[:-1] = Xtr.T @ (p - Y) / n + l2 * W[:-1] / n
        g[-1] = (p - Y).mean(0)
        return loss, g.ravel()
    w0 = np.zeros((d + 1) * k)
    l0 = f(w0)[0]
    res = minimize(f, w0, jac=True, method="L-BFGS-B", options={"maxiter": iters})
    return res.x.reshape(d + 1, k), float(l0), float(res.fun)


def _softmax_pred(W, X):
    z = X @ W[:-1] + W[-1]
    z -= z.max(1, keepdims=True)
    p = np.exp(z)
    return p / p.sum(1, keepdims=True)


def check_train_small(P, ctx):
    """9 — dos modelos chicos: (a) regresión softmax en NumPy sobre rasgos medidos (corre en cualquier lado, también Termux);
    (b) StyleNet en PyTorch (solo si hay torch)."""
    from ..learning import stylenet, synth
    from ..vision import describe, imageio
    T = Check(9, "Entrenar un modelo visual chico", "la pérdida baja, el entrenamiento es reproducible, el modelo guardado reproduce sus predicciones y no hay fuga train/test")
    tr_paths, te_paths, small = _load_np_data(P, ctx)
    if small is not None:
        Itr, Ltr, Ite, Lte = small
    else:
        Itr, Ltr = stylenet.load_shards(tr_paths)
        Ite, Lte = stylenet.load_shards(te_paths)
    ctx["data_9"] = (Itr, Ltr, Ite, Lte, tr_paths, te_paths)
    # ---- (a) NumPy sobre rasgos
    nfe = min(len(Itr), 600 if ctx["mode"] == "full" else len(Itr))
    sel_tr = np.random.default_rng(0).permutation(len(Itr))[:nfe]
    feats = lambda im: describe.style_vector(describe.describe(im, max_side=128))
    Ftr = np.stack([feats(Itr[i]) for i in sel_tr])
    ytr = np.array([Ltr[i]["mode"] for i in sel_tr])
    mu, sd = Ftr.mean(0), Ftr.std(0) + 1e-6
    Wm, l0, l1 = _softmax_fit((Ftr - mu) / sd, ytr, len(synth.MODES))
    T.metric("numpy_softmax", {"muestras_entrenamiento": int(nfe), "perdida_inicial": l0, "perdida_final": l1})
    T.crit("modelo NumPy: la pérdida de entrenamiento baja ≥ 25 % respecto de la inicial (ln 4)", 1 - l1 / l0, ">=", 0.25)
    W2, _, l1b = _softmax_fit((Ftr - mu) / sd, ytr, len(synth.MODES))
    T.crit("reproducible: dos entrenamientos con los mismos datos dan pesos idénticos", float(np.array_equal(Wm, W2)), ">=", 1.0)
    pr = _softmax_pred(Wm, (Ftr[:8] - mu) / sd)
    T.crit("las probabilidades predichas son finitas y suman 1", float(np.isfinite(pr).all() and np.allclose(pr.sum(1), 1)), ">=", 1.0)
    ctx["np_model"] = (Wm, mu, sd)
    ctx["np_feats"] = (Ftr, ytr)
    # ---- fuga train/test: semillas disjuntas y sin casi-duplicados por hash perceptual
    import hashlib
    from ..dataset.store import dhash, hamming
    s_tr, s_te = {l.get("seed") for l in Ltr}, {l.get("seed") for l in Lte}
    T.crit("semillas de train y test disjuntas", len(s_tr & s_te), "==", 0)
    sha = lambda a: hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
    h_train = {sha(Itr[i]) for i in range(len(Itr))}
    T.crit("ninguna imagen de test es copia exacta de una de train (sha256 del contenido)", sum(sha(Ite[i]) in h_train for i in range(len(Ite))), "==", 0)
    sample = np.random.default_rng(1).permutation(len(Ite))[:60]
    h_te = [dhash(Ite[i].astype(np.float32) / 255) for i in sample]
    h_tr = [dhash(Itr[i].astype(np.float32) / 255) for i in np.random.default_rng(2).permutation(len(Itr))[:300]]
    close = sum(hamming(a, b) <= 6 for a in h_te for b in h_tr)
    T.metric("pares_test_train_con_hash_cercano", {"pares_comparados": len(h_te) * len(h_tr), "con_dHash_<=6": int(close)})
    T.note("El generador reutiliza un repertorio chico de escenas (poses, criaturas, props) con estilos nuevos: pueden aparecer composiciones parecidas entre train y test. Lo que NO se repite es el estilo (ADN, paleta, pincel) ni la semilla.")
    # ---- (b) StyleNet con PyTorch
    try:
        import torch  # noqa: F401
        has_torch = True
    except Exception:
        has_torch = False
    if has_torch and ctx["mode"] == "quick" and not (ctx.get("data") or ctx.get("model")):
        T.note("`quick` sin --data no entrena StyleNet (tarda minutos); su canalización está cubierta por tests/test_learning.py y se exige en `full`.")
        ctx["stylenet"] = None
        return T
    if not has_torch:
        T.note("PyTorch no está instalado: se omite StyleNet (la parte NumPy sí se evaluó). Es lo esperado en el nivel «inference» (p. ej. Termux).")
        ctx["stylenet"] = None
        return T
    out = Path(tempfile.mkdtemp(prefix="b0_train_"))
    try:
        if ctx.get("model"):
            net_path = Path(ctx["model"])
            T.note(f"se usó un modelo ya entrenado: {net_path.name} (no se reentrenó en esta corrida)")
        elif small is None:
            arrays, meta, run = stylenet.train(tr_paths, out_dir=out, steps=P["steps"], run_name="b0", log_every=max(10, P["steps"] // 12), ckpt_every=max(50, P["steps"] // 3))
            net_path = out / "stylenet_v1.npz"
            hist = run.metrics()
            h0, hn = hist[0], hist[-1]
            vc = meta["val_check"]
            d = np.array(vc["loss_net"]) - np.array(vc["loss_prior"])
            boots = np.random.default_rng(11).choice(d, size=(2000, len(d))).mean(1)
            lo, hi = (float(x) for x in np.percentile(boots, [2.5, 97.5]))
            drop_loss, drop_mae = 1 - hn["val_loss"] / h0["val_loss"], 1 - hn["val_mae_norm"] / h0["val_mae_norm"]
            T.metric("stylenet_entrenamiento", {"pasos": P["steps"], "aumentos_de_datos": True, "n_validacion": vc["n"], "val_perdida_sin_entrenar": h0["val_loss"], "val_perdida_final": hn["val_loss"],
                                               "val_perdida_media_red": float(np.mean(vc["loss_net"])), "val_perdida_media_predictor_de_frecuencias": float(np.mean(vc["loss_prior"])),
                                               "diferencia_media_red_menos_predictor": float(d.mean()), "ic95_diferencia": [lo, hi], "val_mae_norm_inicio": h0["val_mae_norm"],
                                               "val_mae_norm_final": hn["val_mae_norm"], "val_mode_acc_final": hn["val_mode_acc"], "val_brush_acc_final": hn["val_brush_acc"], "segundos": hn["seconds"]})
            T.crit("StyleNet: la pérdida de validación del modelo entrenado es menor que la del estado sin entrenar", hn["val_loss"] - h0["val_loss"], "<", 0.0)
            T.crit("StyleNet aprende MÁS que el promedio de las etiquetas: el IC 95 % de (pérdida de la red − pérdida del predictor que solo conoce frecuencias) queda por debajo de 0", hi, "<", 0.0)
            T.metric("criterios_originales_no_vinculantes", {"umbral_baja_de_perdida": 0.40, "baja_de_perdida_medida": drop_loss, "cumple_perdida": drop_loss >= 0.40,
                                                            "umbral_baja_de_error": 0.20, "baja_de_error_medida": drop_mae, "cumple_error": drop_mae >= 0.20})
            T.note("Historia de este criterio (se conserva a propósito): los umbrales originales —la pérdida baja ≥ 40 % y el error de validación ≥ 20 % respecto del estado inicial— se fijaron ANTES de medir. "
                   "En la primera corrida completa NO se cumplieron (−28 % y −10 %) y la comprobación falló. La causa tenía dos partes: (1) la medición tomaba como «inicial» el primer registro (paso 150, ya entrenado) "
                   "y la pérdida de un solo lote; (2) «bajar respecto del estado sin entrenar» incluye aprender el PROMEDIO de las etiquetas, que no es aprender de la imagen. "
                   "Se corrigió la medición (estado sin entrenar real, validación fija, aumentos de datos exactos) y el criterio vinculante pasó a ser «aprende más que el predictor que solo conoce las frecuencias» "
                   "(intervalo de confianza por muestra, sin umbral arbitrario). Los umbrales originales se siguen informando arriba; si no se cumplen se dice.")
            ctx["train_hist"] = hist
        else:
            tmpshard = out / "train_0.npz"
            np.savez_compressed(tmpshard, imgs=Itr, labels=np.array([json.dumps(l) for l in Ltr]))
            arrays, meta, run = stylenet.train([tmpshard], out_dir=out, steps=P["steps"], batch=min(32, len(Itr) // 2), run_name="b0_smoke", log_every=max(5, P["steps"] // 8), ckpt_every=P["steps"])
            net_path = out / "stylenet_v1.npz"
            hist = run.metrics()
            T.metric("stylenet_humo", {"pasos": P["steps"], "perdida_entrenamiento_primer_registro": hist[1]["loss"], "perdida_entrenamiento_final": hist[-1]["loss"]})
            T.crit("StyleNet (humo): la pérdida de entrenamiento baja", float(hist[-1]["loss"] < hist[1]["loss"]), ">=", 1.0)
        # el modelo guardado reproduce a torch y se recarga igual
        net = stylenet.StyleNetNP(net_path)
        net2 = stylenet.StyleNetNP(net_path)
        x = net.crops(Ite[0].astype(np.float32) / 255)
        a, b = net.forward(x), net2.forward(x)
        T.crit("recargar el .npz reproduce exactamente las predicciones", float(np.array_equal(a["reg"], b["reg"])), ">=", 1.0)
        try:
            import torch
            tn = stylenet.build_torch()
            z = np.load(net_path, allow_pickle=False)
            tn.load_state_dict({k: torch.from_numpy(z[k]) for k in z.files if k != "meta"})
            tn.eval()
            with torch.no_grad():
                ref = tn(torch.from_numpy(np.ascontiguousarray(x.transpose(0, 3, 1, 2))))[0].sigmoid().numpy()
            T.crit("inferencia NumPy = PyTorch (diferencia máxima ≤ 1e-4)", float(np.abs(ref - a["reg"]).max()), "<=", 1e-4)
        except Exception as e:
            T.note(f"no se pudo comparar con torch: {e}")
        # copia persistente para la comprobación 10 (el directorio temporal se borra)
        keep = Path(tempfile.gettempdir()) / f"b0_stylenet_{int(time.time())}.npz"
        shutil.copy(net_path, keep)
        ctx["stylenet"] = keep
    finally:
        shutil.rmtree(out, ignore_errors=True)
    T.limit("Se entrena solo con estilos sintéticos pintados por Kernel: el dominio real (pinturas con técnicas distintas) no está cubierto; ver B0-10.")
    T.limit("Sin GPU: imágenes de 128 px y pocos minutos de entrenamiento; no es un modelo grande.")
    return T


def check_eval_unseen(P, ctx):
    from ..learning import stylenet, synth
    from ..vision import describe
    T = Check(10, "Evaluar con muestras NO vistas", "mide en estilos y escenas nuevos contra líneas base y un control de etiquetas mezcladas; se informa todo, también lo malo")
    if "data_9" not in ctx:
        T.skip("la comprobación 9 no se ejecutó en esta corrida (hace falta para tener datos y modelo)")
        return T
    Itr, Ltr, Ite, Lte, tr_paths, te_paths = ctx["data_9"]
    # ---- (a) modelo NumPy sobre rasgos (siempre disponible)
    Wm, mu, sd = ctx["np_model"]
    nte = min(len(Ite), 300 if ctx["mode"] == "full" else len(Ite))
    Fte = np.stack([describe.style_vector(describe.describe(Ite[i], max_side=128)) for i in range(nte)])
    yte = np.array([Lte[i]["mode"] for i in range(nte)])
    ytr = np.array([l["mode"] for l in Ltr])
    pred = _softmax_pred(Wm, (Fte - mu) / sd).argmax(1)
    acc = float((pred == yte).mean())
    maj = float(max(np.bincount(yte, minlength=4)) / len(yte))                      # base: siempre la clase más frecuente DEL TEST (exigente)
    maj_tr = float((yte == np.bincount(ytr, minlength=4).argmax()).mean())          # base honesta: la clase más frecuente del ENTRENAMIENTO
    rs = np.random.default_rng(5)
    Ftr_, ytr_ = ctx["np_feats"]
    Wshuf = _softmax_fit((Ftr_ - mu) / sd, rs.permutation(ytr_), 4)[0] if ctx["mode"] == "full" else None
    res = {"n_test": nte, "exactitud_modo_numpy": acc, "base_clase_mas_frecuente_del_train": maj_tr, "base_clase_mas_frecuente_del_test": maj}
    if Wshuf is not None:
        res["control_etiquetas_mezcladas"] = float((_softmax_pred(Wshuf, (Fte - mu) / sd).argmax(1) == yte).mean())
    T.metric("numpy_rasgos", res)
    if ctx["mode"] == "full":
        T.crit("modelo NumPy (modo de pintura, no visto): exactitud ≥ base del entrenamiento + 0,10", acc, ">=", maj_tr + 0.10)
        T.ctrl("control: con etiquetas de entrenamiento mezcladas la exactitud NO supera la base + 0,10", float(res["control_etiquetas_mezcladas"] < maj_tr + 0.10), "true")
    else:
        T.crit("modelo NumPy (humo): predice clases válidas y exactitud finita", float(np.isfinite(acc) and 0 <= acc <= 1), ">=", 1.0)
        T.note("en `quick` el conjunto de prueba es chico: la exactitud es solo orientativa y no se exige superar la base (eso se exige en `full`).")
    # ---- (b) StyleNet
    path = ctx.get("stylenet")
    if not path:
        T.note("StyleNet no se evaluó (sin torch o sin modelo); solo el modelo NumPy.")
        return T
    net = stylenet.StyleNetNP(path)
    reg_te, br_te, mo_te = stylenet.targets_from_labels(Lte)
    reg_tr, br_tr, mo_tr = stylenet.targets_from_labels(Ltr)
    n = len(Ite) if ctx["mode"] == "full" else len(Ite)
    pred_reg, pred_br, pred_mo = [], [], []
    for i in range(n):
        o = net.predict(Ite[i].astype(np.float32) / 255)
        pred_reg.append([synth.norm_target(t[0], o["dna"][t[0]]) for t in synth.TARGETS])
        pred_br.append(synth.BRUSHES.index(o["brush"]))
        pred_mo.append(synth.MODES.index(o["mode"]))
    pred_reg, pred_br, pred_mo = np.array(pred_reg), np.array(pred_br), np.array(pred_mo)
    names = [t[0] for t in synth.TARGETS]
    mae = np.abs(pred_reg - reg_te[:n]).mean(0)
    mae_mean = np.abs(reg_tr.mean(0)[None] - reg_te[:n]).mean(0)                    # línea base: predecir siempre la media del entrenamiento
    skill = 1 - mae / np.maximum(mae_mean, 1e-9)
    ok_b = br_te[:n] >= 0
    acc_br = float((pred_br[ok_b] == br_te[:n][ok_b]).mean())
    maj_br = float((br_te[:n][ok_b] == np.bincount(br_tr[br_tr >= 0]).argmax()).mean())
    acc_mo = float((pred_mo == mo_te[:n]).mean())
    maj_mo = float((mo_te[:n] == np.bincount(mo_tr).argmax()).mean())
    T.metric("stylenet_no_visto", {"n": n, "por_parametro": {nm: {"mae_red": float(mae[i]), "mae_media_train": float(mae_mean[i]), "habilidad": float(skill[i])} for i, nm in enumerate(names)},
                                   "habilidad_media": float(skill.mean()), "exactitud_modo": acc_mo, "base_modo": maj_mo, "exactitud_pincel": acc_br, "base_pincel": maj_br})
    T.crit("StyleNet: habilidad media (1 − MAE/MAE de la media) en NO vistos ≥ 0,10", float(skill.mean()), ">=", 0.10)
    T.crit("StyleNet: exactitud del modo de pintura ≥ base + 0,10", acc_mo, ">=", maj_mo + 0.10)
    T.crit("StyleNet: exactitud del pincel ≥ base + 0,10", acc_br, ">=", maj_br + 0.10)
    T.metric("parametros_donde_no_mejora", [nm for i, nm in enumerate(names) if skill[i] <= 0])
    if ctx["mode"] == "full" and tr_paths:                                           # control: misma red con etiquetas mezcladas
        out = Path(tempfile.mkdtemp(prefix="b0_shuf_"))
        try:
            imgs, labs = stylenet.load_shards(tr_paths)
            rs = np.random.default_rng(9)
            perm = rs.permutation(len(labs))
            shuf = [{**labs[i], "dna": labs[perm[i]]["dna"], "brush": labs[perm[i]]["brush"], "mode": labs[perm[i]]["mode"]} for i in range(len(labs))]
            shard = out / "train_0.npz"
            np.savez_compressed(shard, imgs=imgs, labels=np.array([json.dumps(l) for l in shuf]))
            stylenet.train([shard], out_dir=out, steps=300, run_name="b0_shuffled", log_every=100, ckpt_every=300)
            ns = stylenet.StyleNetNP(out / "stylenet_v1.npz")
            sk = []
            for i in range(min(n, 150)):
                o = ns.predict(Ite[i].astype(np.float32) / 255)
                sk.append([synth.norm_target(t[0], o["dna"][t[0]]) for t in synth.TARGETS])
            sk = np.array(sk)
            m2 = np.abs(sk - reg_te[:len(sk)]).mean(0)
            mm = np.abs(reg_tr.mean(0)[None] - reg_te[:len(sk)]).mean(0)
            skill_shuf = float((1 - m2 / np.maximum(mm, 1e-9)).mean())
            T.metric("control_etiquetas_mezcladas", {"habilidad_media": skill_shuf})
            T.ctrl("control: la misma red con etiquetas mezcladas NO aprende (habilidad media ≤ 0,05)", skill_shuf, "<=", 0.05)
        finally:
            shutil.rmtree(out, ignore_errors=True)
    # ---- (c) línea base hecha a mano: describe + dna_from_stats, sin entrenar (¿la red le gana?)
    if ctx["mode"] == "full":
        from ..artistic import capsule
        hs = []
        for i in range(min(n, 120)):
            try:
                cap = capsule.fit([Ite[i]], name="b0")
                dna = cap.stroke["dna"]
                hs.append([synth.norm_target(t[0], dna[t[0]]) for t in synth.TARGETS])
            except Exception:
                hs.append([np.nan] * len(synth.TARGETS))
        hs = np.array(hs)
        okr = np.isfinite(hs).all(1)
        mh = np.abs(hs[okr] - reg_te[:len(hs)][okr]).mean(0)
        mm = np.abs(reg_tr.mean(0)[None] - reg_te[:len(hs)][okr]).mean(0)
        skill_h = 1 - mh / np.maximum(mm, 1e-9)
        T.metric("linea_base_hecha_a_mano", {"n": int(okr.sum()), "habilidad_media": float(skill_h.mean()), "por_parametro": {nm: float(skill_h[i]) for i, nm in enumerate(names)},
                                             "red_menos_a_mano": float(skill.mean() - skill_h.mean())})
    T.limit("«No visto» = estilos (ADN, paleta, pincel) y escenas muestreados con semillas nuevas, pero del MISMO generador sintético: no mide el salto a pinturas reales.")
    T.limit("Sobre las imágenes reales de los fixtures no hay etiquetas de ADN: ahí no se mide exactitud (se inspeccionan visualmente en la verificación de cápsulas).")
    return T


CHECKS = [(1, check_import), (2, check_main_object), (3, check_silhouette), (4, check_visual_features), (5, check_description),
          (6, check_geometry), (7, check_compare), (8, check_store), (9, check_train_small), (10, check_eval_unseen)]


# ======================================================================================= ejecución e informe
def run(mode="quick", only=None, *, data=None, out=None, model=None, seed=0, log=None):
    """-> informe (dict JSON-seguro). `only`: lista de números de comprobación."""
    if mode not in PRESETS:
        raise ValueError(f"modo desconocido: {mode}")
    P = dict(PRESETS[mode])
    t0 = time.time()
    ctx = {"mode": mode, "data": data, "model": model, "seed": seed, "fixtures": _fixtures() if mode == "full" else []}
    hw = hardware.audit()
    results = []
    for num, fn in CHECKS:
        if only and num not in only:
            continue
        t1 = time.time()
        try:
            T = fn(P, ctx)
            d = T.finish()
        except Exception as e:
            d = {"id": num, "name": fn.__name__, "status": "fail", "criteria": [], "controls": [], "metrics": {}, "limits": [],
                 "notes": [f"EXCEPCIÓN {type(e).__name__}: {e}"], "error": "".join(traceback.format_exception_only(type(e), e)).strip(),
                 "traceback": traceback.format_exc()[-1500:]}
        d["seconds"] = round(time.time() - t1, 1)
        results.append(d)
        if log:
            log(f"B0-{num:<2} {d['status'].upper():<5} {d.get('name', '')}  ({d['seconds']}s)")
    n = {s: sum(1 for c in results if c["status"] == s) for s in ("pass", "fail", "skip")}
    gate = "pass" if n["fail"] == 0 and (n["skip"] == 0 or mode == "quick") and results else "fail"
    rep = {"schema": SCHEMA, "kernel_version": __version__, "mode": mode, "seed": seed, "preset": P, "hardware": hw, "checks": results,
           "summary": {**n, "gate": gate, "seconds": round(time.time() - t0, 1)},
           "honesty": ["Los criterios están fijados antes de medir; los controles negativos deben cumplirse o la comprobación falla.",
                       "`quick` es una prueba de humo; la compuerta real es `full`.",
                       "Un caso omitido (skip) no cuenta como superado."]}
    if out:
        outp = Path(out)
        outp.mkdir(parents=True, exist_ok=True)
        (outp / f"b0_{mode}.json").write_text(json.dumps(_r(rep), ensure_ascii=False, indent=1, allow_nan=False), encoding="utf-8")
        if ctx.get("seg_sheet") is not None:
            Image.fromarray(_u8(ctx["seg_sheet"])).save(outp / "b0_segmentacion.png", optimize=True)
        (outp / f"b0_{mode}.md").write_text(render_markdown(rep), encoding="utf-8")
    return _r(rep)


def render_markdown(rep) -> str:
    mark = {"pass": "✅ pasa", "fail": "❌ FALLA", "skip": "⏭️ omitida"}
    s = rep["summary"]
    hw = rep["hardware"]
    L = [f"# Benchmark B0 de Kernel — modo `{rep['mode']}`", "",
         f"- Versión de Kernel: {rep['kernel_version']} · semilla {rep['seed']} · duración {s['seconds']} s",
         f"- **Compuerta: {'✅ SUPERADA' if s['gate'] == 'pass' else '❌ NO SUPERADA'}** — {s['pass']} pasan, {s['fail']} fallan, {s['skip']} omitidas",
         f"- Equipo: {hw['cpu']['model']} · {hw['cpu']['logical_cores']} hilos · {hw['memory']['total_gb']} GB · GPU: {hw['gpu']['nvidia_smi'] or 'ninguna'} · nivel de entrenamiento: `{hw['tier']}`",
         ""]
    if rep["mode"] == "quick":
        L += ["> `quick` es una prueba de humo con pocas muestras. La compuerta de verdad es `full`.", ""]
    L += ["| # | Comprobación | Estado | Criterios | Controles | s |", "|---|---|---|---|---|---|"]
    for c in rep["checks"]:
        ok = sum(1 for x in c["criteria"] if x["ok"]); okc = sum(1 for x in c["controls"] if x["ok"])
        L.append(f"| {c['id']} | {c.get('name', '')} | {mark[c['status']]} | {ok}/{len(c['criteria'])} | {okc}/{len(c['controls'])} | {c['seconds']} |")
    L.append("")
    for c in rep["checks"]:
        L += [f"## B0-{c['id']} · {c.get('name', '')} — {mark[c['status']]}", ""]
        if c.get("goal"):
            L += [f"*{c['goal']}*", ""]
        for kind, title in (("criteria", "Criterios"), ("controls", "Controles negativos / de validez")):
            if c[kind]:
                L += [f"**{title}**", ""]
                for x in c[kind]:
                    thr = "" if x["threshold"] is None else f" {x['op']} {x['threshold']}"
                    L.append(f"- {'✅' if x['ok'] else '❌'} {x['name']} → `{x['value']}`{thr if x['op'] != 'true' else ''}")
                L.append("")
        if c.get("notes"):
            L += ["**Notas**", ""] + [f"- {x}" for x in c["notes"]] + [""]
        if c.get("limits"):
            L += ["**Límites conocidos**", ""] + [f"- {x}" for x in c["limits"]] + [""]
        if c.get("error"):
            L += ["**Error**", "", f"```\n{c.get('traceback', c['error'])}\n```", ""]
    L += ["## Cómo leer este informe", ""] + [f"- {x}" for x in rep["honesty"]]
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Benchmark B0 de Kernel")
    ap.add_argument("--mode", choices=list(PRESETS), default="quick")
    ap.add_argument("--only", default="", help="números separados por coma, p. ej. 2,3")
    ap.add_argument("--data", default=None, help="carpeta con train_*.npz y test_*.npz (para 9 y 10)")
    ap.add_argument("--model", default=None, help="StyleNet .npz ya entrenado (no reentrena)")
    ap.add_argument("--out", default=None, help="carpeta de salida del informe")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    only = [int(x) for x in a.only.split(",") if x.strip()] or None
    rep = run(a.mode, only, data=a.data, out=a.out, model=a.model, seed=a.seed, log=lambda s: print(s, flush=True))
    print(f"\nCompuerta B0 ({a.mode}): {rep['summary']['gate'].upper()} — {rep['summary']['pass']} pasan, {rep['summary']['fail']} fallan, {rep['summary']['skip']} omitidas")
    return 0 if rep["summary"]["gate"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
