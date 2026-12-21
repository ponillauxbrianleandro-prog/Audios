"""Inspección visual del motor: vistas múltiples de un GLB (belleza/arcilla/silueta/normales), siluetas, IoU, SSIM, bordes, ΔE.

Todo es medición numérica sobre píxeles reales, no una opinión: una métrica no sustituye mirar la imagen (el flujo del motor
obliga a abrir la hoja de vistas), y ninguna métrica sola decide (se devuelven varias).
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from . import godot, imaging
from .registry import VIEWER

# nombre -> (yaw°, pitch°). yaw 0 = frente (el personaje mira a +Z); 90 = su lado derecho hacia la cámara.
VIEWS = {"front": (0, 8), "right": (90, 8), "back": (180, 8), "left": (270, 8), "top": (0, 88), "three_quarter": (35, 18)}


# ----------------------------------------------------------------------------- render de vistas (Godot)
def render_view(glb, out_png, *, yaw: float = 0, pitch: float = 8, mode: str = "beauty", ortho: bool = False, size: str = "512x512",
                anim: str | None = None, t: float = 0.0, zoom: float = 1.0, extra=()) -> dict:
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    rep = out_png.with_suffix(".report.json")
    args = [f"--model={Path(glb).resolve()}", f"--yaw={yaw}", f"--pitch={pitch}", f"--mode={mode}", f"--ortho={1 if ortho else 0}",
            f"--zoom={zoom}", f"--report={rep}", *extra]
    if anim:
        args += [f"--anim={anim}", f"--t={t}"]
    info = godot.shot(VIEWER, out_png, size=size, frames=4, user_args=args)
    info["report"] = json.loads(rep.read_text()) if rep.exists() else {}
    info["ok"] = bool(info.get("ok")) and out_png.exists() and info["report"].get("ok", False)
    rep.unlink(missing_ok=True)
    return info


def multiview(glb, out_dir, *, views=("front", "right", "back", "left", "top", "three_quarter"), mode: str = "beauty", ortho: bool = False,
              size: int = 384, anim: str | None = None, t: float = 0.0, sheet_cols: int = 3) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pngs, infos = {}, {}
    for v in views:
        yaw, pitch = VIEWS[v]
        p = out_dir / f"{v}_{mode}.png"
        infos[v] = render_view(glb, p, yaw=yaw, pitch=pitch, mode=mode, ortho=ortho, size=f"{size}x{size}", anim=anim, t=t)
        pngs[v] = p
    ok = all(i["ok"] for i in infos.values())
    sheet = imaging.contact_sheet([pngs[v] for v in views], out_dir / f"sheet_{mode}.jpg", cols=sheet_cols, thumb=size, labels=list(views)) if ok else None
    first = next(iter(infos.values()))["report"] if infos else {}
    return {"ok": ok, "views": {k: str(v) for k, v in pngs.items()}, "sheet": str(sheet) if sheet else None,
            "model": {k: first.get(k) for k in ("aabb_size", "bones", "animations", "mesh_instances", "surfaces")}}


# ----------------------------------------------------------------------------- máscaras y métricas
def load_rgb(p) -> np.ndarray:
    """Ruta o arreglo -> RGB uint8 (H, W, 3)."""
    if isinstance(p, np.ndarray):
        return p[..., :3] if p.ndim == 3 else np.stack([p] * 3, axis=2)
    return np.asarray(Image.open(p).convert("RGB"))


def foreground_mask(img, *, thr: float = 12.0, keep_largest: bool = True) -> np.ndarray:
    """Máscara del sujeto: usa el alfa si existe; si no, la diferencia de color (CIE76) con el fondo estimado en el borde del cuadro.
    Límite: espera un fondo casi uniforme (un suelo + cielo cuenta como sujeto); para renders del motor usá el modo `silhouette`."""
    from scipy import ndimage as ndi
    from skimage import color
    if isinstance(img, (str, Path)):
        im = Image.open(img)
        if im.mode in ("RGBA", "LA") and np.asarray(im.getchannel("A")).min() < 250:
            m = np.asarray(im.getchannel("A")) > 127
            return _clean(m, keep_largest)
        arr = np.asarray(im.convert("RGB"))
    else:
        arr = np.asarray(img)
    lab = color.rgb2lab(arr / 255.0)
    border = np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])
    bg = np.median(border, axis=0)
    m = np.linalg.norm(lab - bg, axis=2) > thr
    return _clean(m, keep_largest)


def _clean(m: np.ndarray, keep_largest: bool) -> np.ndarray:
    from scipy import ndimage as ndi
    m = ndi.binary_opening(ndi.binary_closing(m, iterations=1), iterations=1)
    if keep_largest and m.any():
        lab, n = ndi.label(m)
        if n > 1:
            sizes = ndi.sum(m, lab, range(1, n + 1))
            m = lab == (1 + int(np.argmax(sizes)))
    return m


def mask_from_silhouette_render(png, thr: int = 127) -> np.ndarray:
    return np.asarray(Image.open(png).convert("L")) > thr


def iou(a: np.ndarray, b: np.ndarray) -> float:
    u = np.logical_or(a, b).sum()
    return float(np.logical_and(a, b).sum() / u) if u else 1.0


def ssim(a, b) -> float:
    from skimage.metrics import structural_similarity
    a, b = load_rgb(a) if isinstance(a, (str, Path)) else a, load_rgb(b) if isinstance(b, (str, Path)) else b
    h, w = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1])
    return float(structural_similarity(a[:h, :w], b[:h, :w], channel_axis=2, data_range=255))


def edge_f1(a, b, tol: int = 2, sigma: float = 1.5) -> dict:
    """Coincidencia de bordes (Canny) con tolerancia de `tol` píxeles: precisión, exhaustividad y F1."""
    from scipy import ndimage as ndi
    from skimage.feature import canny
    ga = np.asarray(Image.fromarray(a).convert("L"), float) / 255 if not isinstance(a, (str, Path)) else np.asarray(Image.open(a).convert("L"), float) / 255
    gb = np.asarray(Image.fromarray(b).convert("L"), float) / 255 if not isinstance(b, (str, Path)) else np.asarray(Image.open(b).convert("L"), float) / 255
    ea, eb = canny(ga, sigma=sigma), canny(gb, sigma=sigma)
    st = np.ones((2 * tol + 1, 2 * tol + 1), bool)
    prec = float((ea & ndi.binary_dilation(eb, st)).sum() / max(1, ea.sum()))
    rec = float((eb & ndi.binary_dilation(ea, st)).sum() / max(1, eb.sum()))
    f1 = 0.0 if prec + rec == 0 else 2 * prec * rec / (prec + rec)
    return {"precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4)}


def mean_delta_e(a, b) -> float:
    from skimage import color
    a, b = load_rgb(a) if isinstance(a, (str, Path)) else a, load_rgb(b) if isinstance(b, (str, Path)) else b
    h, w = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1])
    return float(color.deltaE_cie76(color.rgb2lab(a[:h, :w] / 255.0), color.rgb2lab(b[:h, :w] / 255.0)).mean())


def compare(a, b) -> dict:
    """Comparación de dos imágenes con varias métricas (ninguna decide sola)."""
    ia, ib = load_rgb(a), load_rgb(b)
    ma, mb = foreground_mask(ia), foreground_mask(ib)
    return {"ssim": round(ssim(ia, ib), 4), "silhouette_iou": round(iou(ma, mb), 4), "edge": edge_f1(ia, ib),
            "mean_delta_e": round(mean_delta_e(ia, ib), 3), "subject_area": [round(float(ma.mean()), 4), round(float(mb.mean()), 4)],
            "note": "Métricas numéricas; mirá la imagen antes de dar un resultado por bueno."}


def diff_sheet(a, b, out, labels=("A", "B", "|A-B|")) -> Path:
    """Hoja con A, B y el mapa de diferencias (magma) lado a lado."""
    ia, ib = load_rgb(a), load_rgb(b)
    h, w = min(ia.shape[0], ib.shape[0]), min(ia.shape[1], ib.shape[1])
    ia, ib = ia[:h, :w], ib[:h, :w]
    d = np.abs(ia.astype(float) - ib.astype(float)).mean(axis=2)
    d = np.clip(d / max(d.max(), 1e-6), 0, 1)
    heat = np.stack([np.clip(d * 3, 0, 1), np.clip(d * 3 - 1, 0, 1), np.clip(d * 3 - 2, 0, 1)], axis=2)
    canvas = Image.new("RGB", (w * 3, h + 18), (24, 24, 28))
    for i, (im, lb) in enumerate(((ia, labels[0]), (ib, labels[1]), ((heat * 255).astype(np.uint8), labels[2]))):
        canvas.paste(Image.fromarray(im), (i * w, 18))
        ImageDraw.Draw(canvas).text((i * w + 4, 3), lb, fill=(230, 230, 230))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out, quality=88) if out.suffix.lower() in (".jpg", ".jpeg") else canvas.save(out)
    return out
