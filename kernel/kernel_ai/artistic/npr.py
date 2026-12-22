"""Aplicación de un estilo (cápsula) a un sujeto: re-ilumina la escena con la luz del estilo, lleva los colores a su paleta,
ajusta valores/bandas/tono de sombra, pinta con su ADN de pincelada y delinea con tinta. Todo sale de pinceladas explícitas."""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage as ndi

from ..core.rng import rng
from ..render import sdf
from ..vision import color
from . import brush as B
from . import lineart, painter
from .capsule import StyleCapsule


@dataclass
class Stylized:
    canvas: B.Canvas
    strokes: list
    target: np.ndarray
    base: dict
    mask: np.ndarray
    report: dict = field(default_factory=dict)

    def image(self):
        return self.canvas.image()


def light_vector(az_deg, z=0.75):
    a = math.radians(az_deg)
    return (math.cos(a), -math.sin(a), z)


# ------------------------------------------------------------------------------------------ color
def _weighted_stats(vals, w):
    w = w / (w.sum() + 1e-9)
    mu = (vals * w[:, None]).sum(0)
    sd = np.sqrt(((vals - mu) ** 2 * w[:, None]).sum(0))
    return mu, sd


def map_palette(albedo, mask, cap: StyleCapsule, strength=0.55, transfer=0.6):
    """Lleva los colores del sujeto hacia la paleta del estilo: transferencia de media/desvío de L y croma + ajuste suave al color más cercano."""
    if strength <= 0 and transfer <= 0:
        return albedo
    h, w = albedo.shape[:2]
    u8 = (np.clip(albedo, 0, 1) * 255 + 0.5).astype(np.uint8).reshape(-1, 3)
    uniq, inv, cnt = np.unique(u8, axis=0, return_inverse=True, return_counts=True)
    inv = np.asarray(inv).reshape(-1)
    inside = (mask.reshape(-1) > 0.5)
    wt = np.bincount(inv, weights=inside.astype(np.float64), minlength=len(uniq))
    lab = color.rgb_to_oklab(uniq.astype(np.float32) / 255.0)
    lch = color.to_oklch(lab)
    pal_lab = cap.palette_lab()
    pw = np.array([p["weight"] for p in cap.palette], np.float64)
    pl = color.to_oklch(pal_lab)
    used = wt > 0
    if used.sum() >= 1 and transfer > 0:
        mu_s, sd_s = _weighted_stats(lch[used][:, :2].astype(np.float64), wt[used])
        mu_c, sd_c = _weighted_stats(pl[:, :2].astype(np.float64), pw)
        kL = np.clip(sd_c[0] / (sd_s[0] + 1e-3), 0.6, 1.6)
        kC = np.clip(mu_c[1] / (mu_s[1] + 1e-3), 0.4, 1.8)
        L2 = mu_c[0] + (lch[:, 0] - mu_s[0]) * kL
        C2 = lch[:, 1] * kC
        lch[:, 0] = (1 - transfer) * lch[:, 0] + transfer * np.clip(L2, 0.04, 0.99)
        lch[:, 1] = (1 - transfer) * lch[:, 1] + transfer * np.clip(C2, 0.0, 0.37)
        lab = color.from_oklch(lch)
    if strength > 0:
        d = ((lab[:, None, :] - pal_lab[None]) ** 2).sum(2)
        near = pal_lab[d.argmin(1)]
        lab = lab + strength * (near - lab)
    out = color.oklab_to_rgb(lab)
    return out[inv].reshape(h, w, 3).astype(np.float32)


def texture_richness(cap: StyleCapsule) -> float:
    """0 = estilo de superficies lisas (plano, cel, línea); 1 = estilo de superficie trabajada (impresionista, óleo con textura). Sale de la fracción de regiones planas que se MIDIÓ en las
    referencias, no de la etiqueta del modo: un óleo liso y un óleo rugoso no se pintan igual."""
    if cap.mode not in ("painterly", "smooth"):
        return 0.0
    flat = (cap.stroke.get("stats") or {}).get("flat_fraction")
    if flat is None:
        return 0.0
    return float(np.clip((0.55 - float(flat)) / 0.4, 0.0, 1.0))


def broken_color(img, cap: StyleCapsule, *, amount=0.5, scale=14.0, seed=0, mask=None):
    """Color roto: cada zona se quiebra en toques que se desvían, de forma continua, hacia los colores VECINOS de la paleta del estilo (los 3 más cercanos al color de la zona) y varían un poco
    de valor. Es lo que hace que un cielo, un pasto o una pared pintados en un estilo impresionista no salgan lisos: le da al pintor detalle fino que seguir.
    El desvío está acotado (≈ 24·amount de ΔE como máximo): un cielo sigue siendo cielo. Determinista en `seed`; no inventa colores (todo queda entre el original y la paleta).
    amount 0 = no toca nada; `mask`: solo adentro."""
    if amount <= 0 or not cap.palette:
        return img
    h, w = img.shape[:2]
    r = rng(seed, "broken")

    def field(sigma):
        f = ndi.gaussian_filter(r.standard_normal((h, w)).astype(np.float32), max(1.0, sigma), mode="reflect")
        return ((f - f.mean()) / (f.std() + 1e-6)).reshape(-1)

    pick, amt, val = field(scale), field(scale * 0.7), field(scale * 1.7)
    u8 = (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8).reshape(-1, 3)
    uniq, inv = np.unique(u8, axis=0, return_inverse=True)
    inv = np.asarray(inv).reshape(-1)
    ulab = color.rgb_to_oklab(uniq.astype(np.float32) / 255.0)
    pal = cap.palette_lab()
    k = min(3, len(pal))
    nn = np.argsort(((ulab[:, None, :] - pal[None]) ** 2).sum(2), axis=1)[:, :k]                              # los más cercanos de cada color distinto
    lab = ulab[inv]
    t = np.clip(0.5 + 0.5 * pick, 0.0, 1.0) * (k - 1)                                                          # posición continua sobre la poligonal n0 → n1 → n2
    i0 = np.minimum(np.floor(t).astype(int), k - 1)
    i1 = np.minimum(i0 + 1, k - 1)
    f = (t - i0)[:, None]
    target = (1 - f) * pal[nn[inv, i0]] + f * pal[nn[inv, i1]]
    dev = np.clip(0.5 + 0.5 * amt, 0.0, 1.0)[:, None] * (target - lab)
    n_de = 100.0 * np.linalg.norm(dev, axis=1, keepdims=True)
    dev *= np.minimum(1.0, (24.0 * amount) / np.maximum(n_de, 1e-6))                                           # tope del desvío (ΔE)
    out = lab + dev
    out[:, 0] += amount * 0.05 * np.clip(val, -2, 2) / 2
    res = color.oklab_to_rgb(out).reshape(h, w, 3).astype(np.float32)
    if mask is not None:
        m = (np.asarray(mask, np.float32) > 0.5)[..., None]
        res = np.where(m, res, img)
    return res


def shade_target(albedo, light, mask, cap: StyleCapsule):
    """Construye el objetivo a pintar: albedo + luz según las reglas de valores del estilo (continuo, bandas o plano)."""
    tone = cap.tone
    m = mask > 0.5
    f = light.copy()
    if m.sum() > 16:
        lo, hi = np.percentile(f[m], [4, 96])
        f = np.clip((f - lo) / max(hi - lo, 1e-3), 0, 1)
    bands = int(tone.get("bands", 0) or 0)
    if cap.mode == "flat":
        bands = 1
    elif cap.mode == "cel":
        bands = int(np.clip(bands or 3, 2, 4))
    if bands >= 2:
        edges = np.linspace(0, 1, bands + 1)[1:-1]
        lvl = np.digitize(f, edges)
        f = ndi.gaussian_filter((lvl / (bands - 1)).astype(np.float32), 0.7)
    elif bands == 1:
        f = np.ones_like(f)
    soft = float(tone.get("softness", 0.5) or 0.5)
    contrast = float(np.clip(tone.get("contrast", 0.4) or 0.4, 0.1, 0.9))
    k_l = float(np.clip(0.18 + 0.55 * contrast, 0.15, 0.55)) * (1.0 - 0.25 * soft if cap.mode in ("painterly", "smooth") else 1.0)
    shadow = 1.0 - f
    lch = color.to_oklch(color.rgb_to_oklab(albedo))
    lch[..., 0] *= (1 - k_l * shadow)
    shift = float(tone.get("shadow_hue_shift_deg", 0.0) or 0.0)
    if abs(shift) > 1:
        lch[..., 2] = (lch[..., 2] + shift * shadow) % 360
    lch[..., 1] *= (1 + 0.18 * shadow)
    rim = float(tone.get("rim", 0.0) or 0.0)
    if rim > 0.03 and m.sum() > 16:
        dt = ndi.distance_transform_edt(m)
        rw = max(2.0, 0.035 * math.sqrt(m.sum()))
        band = np.clip(1 - dt / rw, 0, 1) * (shadow > 0.4) * m
        lch[..., 0] += np.clip(rim * 2.5, 0, 0.2) * band
    return color.oklab_to_rgb(color.from_oklch(lch))


def _ground_shadow(shape, mask, strength=0.18):
    h, w = shape
    if mask.sum() < 20:
        return np.zeros(shape, np.float32)
    ys, xs = np.nonzero(mask > 0.5)
    cx, base, wid = xs.mean(), ys.max(), (xs.max() - xs.min()) * 0.5
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    e = (((xx - cx) / (wid * 0.95 + 1)) ** 2 + ((yy - base) / (wid * 0.13 + 1)) ** 2)
    return (np.clip(1 - e, 0, 1) ** 0.8 * strength).astype(np.float32)


# ------------------------------------------------------------------------------------------ pipeline
def stylize(scene: sdf.Scene, cap: StyleCapsule, *, size=512, bg=None, palette_strength=None, palette_transfer=0.6,
            outline=None, seed=0, progress=None, shadow=True, painted_bg=None, time_budget=None, broken=None, broken_bg=None) -> Stylized:
    """Pinta `scene` con el estilo `cap`. bg: None = papel del estilo; tupla/arreglo RGB; o un objetivo ya pintable.
    broken / broken_bg: cuánto color roto (0–0,6) en el sujeto y en el fondo por pintar; None = según qué tan trabajada es la superficie del estilo (`texture_richness`)."""
    t0 = time.time()
    lv = light_vector(cap.tone.get("light_azimuth_deg", 135.0))
    base = sdf.render_scene(scene, size, light=lv)
    mask = base["mask"]
    if palette_strength is None:
        palette_strength = {"flat": 0.8, "cel": 0.7, "line": 0.5, "pixel": 1.0}.get(cap.mode, 0.5)
    albedo = map_palette(base["albedo"], mask, cap, palette_strength, palette_transfer)
    shaded = shade_target(albedo, base["light"], mask, cap)
    h, w = mask.shape
    rich = texture_richness(cap)
    amount = float(np.clip(0.18 * rich if broken is None else broken, 0.0, 0.6))
    amount_bg = float(np.clip(0.35 * rich if broken_bg is None else broken_bg, 0.0, 0.6))
    dna = cap.dna()
    mid = max(2.0, 0.8 * math.sqrt(dna.radius_max * dna.radius_min) * min(h, w))                           # tamaño de la mancha ≈ el de las pinceladas medias
    if amount > 0:
        shaded = broken_color(shaded, cap, amount=amount, scale=mid * 0.6, seed=seed, mask=mask)
    paper = np.asarray(color.hex_to_rgb(cap.paper), np.float32)
    if bg is None:
        bgimg = np.broadcast_to(paper, (h, w, 3)).copy()
    elif isinstance(bg, np.ndarray) and bg.ndim == 3:
        bgimg = bg.astype(np.float32)
    else:
        bgimg = np.broadcast_to(np.asarray(bg, np.float32), (h, w, 3)).copy()
    if shadow:
        sh = _ground_shadow((h, w), mask)
        bgimg = bgimg * (1 - sh[..., None]) + (bgimg * 0.55) * sh[..., None]
    dna.seed = seed
    canvas = B.Canvas(w, h, tuple(float(x) for x in bgimg.mean((0, 1))), seed=seed)
    strokes = []
    rep = {"mode": cap.mode}
    # fondo: llano o pintado con pocas capas gruesas
    do_bg = (cap.mode in ("painterly", "smooth") if painted_bg is None else painted_bg)
    if do_bg and amount_bg > 0 and isinstance(bg, np.ndarray) and bg.ndim == 3:     # solo si el fondo todavía es un objetivo por pintar (no uno ya pintado)
        bgimg = broken_color(bgimg, cap, amount=amount_bg, scale=mid * 0.6, seed=seed + 101)
        canvas = B.Canvas(w, h, tuple(float(x) for x in bgimg.mean((0, 1))), seed=seed)
    if do_bg:
        fine = rich > 0.3 and isinstance(bg, np.ndarray)         # fondo de un estilo trabajado: tres capas y pinceladas más chicas, para que el color roto se vea
        dbg = painter.PainterDNA.from_dict({**dna.to_dict(), "n_layers": 3 if fine else 2, "radius_min": dna.radius_max * (0.3 if fine else 0.5), "underpaint_brush": None,
                                            "threshold": 2.0, "threshold_fine": 1.0})
        pbg = painter.paint_image(bgimg, dbg, canvas=canvas, time_budget=time_budget)
        strokes += pbg.strokes
        rep["bg_strokes"] = len(pbg.strokes)
    else:
        canvas.img[:] = bgimg
    # sujeto
    painting = painter.paint_image(shaded, dna, mask=mask, canvas=canvas, progress=progress, time_budget=time_budget)
    strokes += painting.strokes
    rep["subject_strokes"] = len(painting.strokes)
    rep["layers"] = painting.layers
    canvas.clip = None
    # tinta
    line = cap.line
    outlined = line.get("outlined", False) if outline is None else outline
    if outlined:
        sz = math.sqrt(float((mask > 0.5).sum()))
        th = max(1.5, float(line.get("thickness_rel", 0.02)) * sz)
        inkc = color.hex_to_rgb(line.get("color", "#1f1a24"))
        if not line.get("colored"):
            inkc = inkc * 0.6
        inks = lineart.ink_strokes(mask, thickness_px=th, color=tuple(inkc), light=base["light"], variation=float(line.get("variation", 0.3)),
                                   part_id=base["part_id"], inner_ratio=0.5, seed=seed)
        for s in inks:
            canvas.paint(s, record=False)
        strokes += inks
        rep["ink_strokes"] = len(inks)
    rep["seconds"] = round(time.time() - t0, 2)
    rep["n_strokes"] = len(strokes)
    canvas.strokes = strokes
    return Stylized(canvas, strokes, shaded, base, mask, rep)
