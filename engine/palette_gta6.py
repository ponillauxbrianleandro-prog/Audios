"""GTA VI poster palette, MEASURED from the pixels of the owner's poster (never eyeballed: the poster's pink/purple are optical effects).

Measurement: per row band, pixels in the margins outside the logo, split by luminance into the *air* cluster (the vertical sky
gradient: hot pink -> orchid -> violet -> periwinkle) and the *deep* cluster (palm / building silhouettes and shadows: the same hues,
darker and more saturated). Accents come from the logo: orange `#FE9450`, blue-violet `#4C46BE`. Run `python -m engine.palette_gta6`
to re-measure when `refs/gta6/poster.jpg` is present (the poster itself is never committed, only these numbers).

All ramps are interpolated in OKLab (clean gradients) and returned as LINEAR rgb float32 unless a function says "srgb".
"""
from __future__ import annotations

import numpy as np

from .strands import lin2oklab, lin_to_srgb, oklab2lin, ramp, srgb_to_lin


def hex2rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


# t = 0 top of the poster .. 1 bottom
AIR = [(0.00, "#E65694"), (0.10, "#E6599D"), (0.25, "#D860A5"), (0.35, "#D36DA6"), (0.45, "#C476A8"), (0.55, "#BB77B2"),
       (0.65, "#9D7AC4"), (0.75, "#8C73CC"), (0.85, "#8472D4"), (1.00, "#7A79D7")]
DEEP = [(0.00, "#DD4993"), (0.10, "#DD4184"), (0.25, "#CB458B"), (0.35, "#BC519B"), (0.45, "#AD59A8"), (0.55, "#935CAD"),
        (0.65, "#7C5EBF"), (0.75, "#7169CB"), (0.85, "#5C59C9"), (1.00, "#5A60D3")]
PALM_CORE = ("#4A1559", "#390B47")            # darkest part of the silhouettes
ACCENT_ORANGE = "#FE9450"
ACCENT_BLUE = "#4C46BE"
PALE_PINK = "#FFE4F0"                          # chest / ears / whiskers: very light pink, almost white


def _stops(lst):
    return [(p, hex2rgb(h)) for p, h in lst]


def air(t):
    """Sky / lit-surface gradient, linear rgb."""
    return ramp(_stops(AIR), t)


def deep(t):
    """Shadow / silhouette gradient (same hue path, darker, more saturated), linear rgb."""
    return ramp(_stops(DEEP), t)


def lin(h):
    return srgb_to_lin(np.array(hex2rgb(h), np.float32))


def palm_core():
    return ramp([(0, hex2rgb(PALM_CORE[0])), (1, hex2rgb(PALM_CORE[1]))], 0.5)


def haze_colour(depth01):
    """Atmospheric perspective: far things melt into the periwinkle end of the poster, near ones keep their colour. depth01: 0 near .. 1 far."""
    return air(0.55 + 0.45 * np.clip(depth01, 0, 1))


def shade_ramp(t, light):
    """Colour of a surface whose gradient position is t and which receives `light` in 0..1: shadows slide to the deep ramp and to the blue end
    (never to black), lights stay on the air ramp and warm toward the orange accent."""
    light = np.clip(np.asarray(light, np.float32), 0, 1)[..., None]
    a, d = air(t), deep(np.clip(np.asarray(t) + 0.18, 0, 1))
    base = d * (1 - light) + a * light
    warm = lin(ACCENT_ORANGE) * np.clip(light - 0.72, 0, 1) * 0.9
    return base + warm


# ----------------------------------------------------------------------------- palette gate
_CURVE = None


def _curve():
    global _CURVE
    if _CURVE is None:
        t = np.linspace(0, 1, 48, dtype=np.float32)
        pts = [air(t), deep(t), np.stack([lin(ACCENT_ORANGE), lin(ACCENT_BLUE), lin(PALE_PINK)]), palm_core()[None]]
        # darker / lighter variants of the path count as the same palette (lighting): sample a few lightness shifts in OKLab
        labs = [lin2oklab(p) for p in pts]
        base = np.concatenate(labs)
        extra = []
        for dl in (-0.18, -0.09, 0.07):
            b = base.copy(); b[:, 0] = np.clip(b[:, 0] + dl, 0, 1); extra.append(b)
        _CURVE = np.concatenate([base] + extra).astype(np.float32)
    return _CURVE


def palette_distance(img_srgb01: np.ndarray, step: int = 4) -> np.ndarray:
    """Per-pixel OKLab distance from the colour to the nearest colour of the poster palette (path + accents + lit/shaded variants)."""
    im = np.asarray(img_srgb01, np.float32)[::step, ::step]
    lab = lin2oklab(srgb_to_lin(im)).reshape(-1, 3).astype(np.float32)
    cur = _curve()
    out = np.empty(len(lab), np.float32)
    for i in range(0, len(lab), 20000):
        d = ((lab[i:i + 20000, None, :] - cur[None]) ** 2).sum(-1)
        out[i:i + 20000] = np.sqrt(d.min(1))
    return out.reshape(im.shape[:2])


def foreign_hue_fraction(img_srgb01: np.ndarray, step: int = 4) -> float:
    """Share of pixels that are clearly yellow / green / cyan (hue 95..235 deg in OKLab, chroma > 0.05): hues the poster does not have."""
    lab = lin2oklab(srgb_to_lin(np.asarray(img_srgb01, np.float32)[::step, ::step]))
    c = np.hypot(lab[..., 1], lab[..., 2]); h = np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % 360
    return float(((c > 0.05) & (h > 95) & (h < 235)).mean())


def palette_gate(img_srgb01: np.ndarray, tol: float = 0.06, need: float = 0.90, max_foreign: float = 0.01) -> dict:
    d = palette_distance(img_srgb01)
    frac = float((d <= tol).mean()); fh = foreign_hue_fraction(img_srgb01)
    return dict(fraction_in_palette=round(frac, 3), median_dE=round(float(np.median(d)), 4), foreign_hue=round(fh, 4), tol=tol, need=need,
                passed=bool(frac >= need and fh <= max_foreign))


# ----------------------------------------------------------------------------- re-measure
def measure(path="refs/gta6/poster.jpg", rows=20):
    import cv2
    p = cv2.imread(path)[:, :, ::-1].astype(np.float32)
    H, W, _ = p.shape
    cols = np.r_[0:70, 640:W] if W == 736 else np.r_[0:int(W * 0.1), int(W * 0.87):W]
    out = []
    for y in range(0, H - 1, H // rows):
        band = p[y:y + H // (rows * 2)][:, cols].reshape(-1, 3)
        l = band @ np.array([.299, .587, .114])
        hi, lo = band[l >= np.percentile(l, 50)], band[l < np.percentile(l, 50)]
        f = lambda c: "#%02X%02X%02X" % tuple(int(round(v)) for v in c)
        out.append((round(y / H, 2), f(np.median(hi, 0)), f(np.percentile(lo, 15, 0))))
    return out


if __name__ == "__main__":
    for r in measure():
        print(r)
