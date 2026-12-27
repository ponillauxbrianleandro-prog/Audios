"""Utilidades de imagen para evidencia y comparación (Pillow + NumPy)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def load(path) -> Image.Image:
    return Image.open(path).convert("RGB")


def stats(path) -> dict:
    a = np.asarray(load(path))
    flat = a.reshape(-1, 3)
    uniq = np.unique(flat, axis=0).shape[0]
    return {"size": [a.shape[1], a.shape[0]], "unique_colors": int(uniq), "mean": [round(float(x), 1) for x in flat.mean(0)],
            "std": round(float(flat.std()), 2)}


def diff_score(a, b) -> float:
    """Diferencia media absoluta normalizada (0 = idénticas, 1 = opuestas)."""
    x = np.asarray(load(a), dtype=np.float32)
    y = np.asarray(load(b).resize(load(a).size), dtype=np.float32)
    return float(np.abs(x - y).mean() / 255.0)


def changed_fraction(a, b, thr: int = 12) -> float:
    """Fracción de píxeles cuyo canal máximo cambia más de `thr` (0..255): mide movimiento real, no promedios."""
    x = np.asarray(load(a), dtype=np.int16)
    y = np.asarray(load(b).resize(load(a).size), dtype=np.int16)
    return float((np.abs(x - y).max(axis=2) > thr).mean())


def color_fraction(path, predicate) -> float:
    """Fracción de píxeles que cumplen predicate(r, g, b) (arrays uint8 vectorizados)."""
    a = np.asarray(load(path))
    return float(predicate(a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)).mean())


def contact_sheet(paths, out, *, cols: int = 3, thumb: int = 320, labels=None, quality: int = 85) -> Path:
    ims = [load(p) for p in paths]
    labels = labels or [Path(p).stem for p in paths]
    h = int(thumb * ims[0].height / ims[0].width)
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * thumb, rows * (h + 18)), (24, 24, 28))
    d = ImageDraw.Draw(sheet)
    for i, (im, lb) in enumerate(zip(ims, labels)):
        x, y = (i % cols) * thumb, (i // cols) * (h + 18)
        sheet.paste(im.resize((thumb, h), Image.LANCZOS), (x, y + 18))
        d.text((x + 6, y + 3), str(lb)[:44], fill=(230, 230, 230))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=quality) if out.suffix.lower() in (".jpg", ".jpeg") else sheet.save(out)
    return out
