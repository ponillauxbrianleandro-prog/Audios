"""Escenarios: cuando el protagonista es el lugar. Se rehace desde cero con pinceladas y se arma como una escena 3D de planos (cielo, lejanía,
suelo y cada cosa parada sobre él, con lo tapado completado), exportable a GLB; se muestra desde otra posición de cámara, a otra hora y con otro
clima (también pintado trazo por trazo), puede entrar tu personaje, y se anima. Todo con reglas propias: nada de IA generativa."""
from __future__ import annotations

import io
import json
import math
import struct
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, features
from scipy import ndimage as ndi

from ..core import jsonio
from ..nn import models
from ..vision import color
from . import animate, gltf, poses, reconstruct as recon_mod, rig, style as style_mod
from .library import ENGINE, CharacterError, Library

TIMES = {"amanecer": "al amanecer", "dia": "de día", "atardecer": "al atardecer", "noche": "de noche"}
WEATHERS = {"despejado": "despejado", "lluvia": "con lluvia", "nieve": "con nieve", "niebla": "con niebla", "tormenta": "con tormenta",
            "viento": "con viento"}
NEXT_TIMES = ("noche", "atardecer", "amanecer")
NEXT_WEATHERS = ("despejado", "lluvia", "niebla", "nieve")
FAR = 8.0                                        # distancia del cielo (lo más cercano del suelo está a 1)
FOCAL = 1.05                                     # distancia focal en anchos de imagen (lente normal)
UNITS = 4.0                                      # metros por unidad de distancia en el GLB


def _u8(a):
    return (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)


def _img(a) -> Image.Image:
    return Image.fromarray(a if a.dtype == np.uint8 else _u8(a))


def _save(im: Image.Image, folder: Path, name: str, max_side: int | None = None) -> str:
    if max_side and max(im.size) > max_side:
        im = im.copy()
        im.thumbnail((max_side, max_side), Image.LANCZOS)
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if name.endswith(".jpg"):
        im.convert("RGB").save(path, quality=88)
    else:
        im.save(path)
    return name


# ================================================================================================ qué hay en el lugar
def sky_mask(rgb: np.ndarray) -> np.ndarray:
    """Cielo: lo liso o nublado que arranca en el borde de arriba (con las nubes que encierra)."""
    h, w = rgb.shape[:2]
    lab = color.rgb_to_oklab(rgb)
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    grad = np.hypot(ndi.sobel(L, 0), ndi.sobel(L, 1)) + 1.5 * (np.hypot(ndi.sobel(a, 0), ndi.sobel(a, 1)) + np.hypot(ndi.sobel(b, 0), ndi.sobel(b, 1)))
    smooth = ndi.uniform_filter(grad, 5) < 0.16
    band = max(2, h // 40)
    med = np.median(lab[:band].reshape(-1, 3), axis=0)
    rows = np.arange(h, dtype=np.float32)[:, None]
    near_top = np.linalg.norm(lab - med, axis=-1) < (0.09 + 0.22 * rows / h)      # deriva suave de arriba hacia abajo
    cloud = (L > 0.72) & (np.hypot(a, b) < 0.07)
    cand = smooth & (near_top | cloud)
    cand[int(h * 0.8):] = False
    cand = ndi.binary_opening(cand, iterations=1)
    lbl, n = ndi.label(cand)
    if not n:
        return np.zeros((h, w), bool)
    touching = np.unique(lbl[:2])
    sky = np.isin(lbl, touching[touching > 0])
    sky = ndi.binary_closing(sky, iterations=max(2, w // 200), border_value=0) | sky
    padded = np.pad(sky, 1)
    padded[0] = True                                                             # las nubes encerradas entre cielo y borde son cielo
    padded[1:int(h * 0.3), [0, -1]] = True
    sky = ndi.binary_fill_holes(padded)[1:-1, 1:-1] & (rows < h * 0.8)
    # la franja junto a montañas y techos (con gradiente fuerte) también es cielo si tiene el color del cielo de su fila
    row_lab = np.full((h, 3), np.nan, np.float32)
    for y in np.nonzero(sky.sum(axis=1) > max(3, w // 100))[0]:
        row_lab[y] = np.median(lab[y, sky[y]], axis=0)
    good = np.nonzero(~np.isnan(row_lab[:, 0]))[0]
    if len(good):
        for c in range(3):
            row_lab[:, c] = np.interp(np.arange(h), good, row_lab[good, c])
        close = np.linalg.norm(lab - row_lab[:, None], axis=-1) < 0.05
        sky = ndi.binary_dilation(sky, iterations=max(4, w // 120), mask=sky | (close & (rows < h * 0.8)))
    if sky.mean() < 0.04:
        return np.zeros((h, w), bool)
    return sky


def ground_mask(rgb: np.ndarray, sky: np.ndarray, objects_hint: np.ndarray | None = None) -> np.ndarray:
    """Suelo: lo que se parece (color y textura) a las filas de abajo y está unido a ellas."""
    h, w = sky.shape
    lab = color.rgb_to_oklab(rgb)
    L = lab[..., 0]
    mean = ndi.uniform_filter(L, 9)
    texture = np.sqrt(np.maximum(ndi.uniform_filter(L * L, 9) - mean * mean, 0))
    feats = np.dstack([lab, texture * 1.6]).astype(np.float32)
    bottom = feats[int(h * 0.86):].reshape(-1, 4)
    rng = np.random.default_rng(1)
    bottom = bottom[rng.choice(len(bottom), min(6000, len(bottom)), replace=False)]
    centers = bottom[rng.choice(len(bottom), 4, replace=False)]
    for _ in range(10):
        lbl = np.argmin(np.linalg.norm(bottom[:, None] - centers[None], axis=-1), axis=1)
        centers = np.array([bottom[lbl == k].mean(0) if (lbl == k).any() else centers[k] for k in range(4)])
    dist = np.full((h, w), np.inf, np.float32)
    for c in centers:
        dist = np.minimum(dist, np.linalg.norm(feats - c, axis=-1))
    ground = (dist < 0.085) & ~sky & (np.arange(h)[:, None] > h * 0.22)
    if objects_hint is not None:
        ground &= ~objects_hint
    ground = ndi.binary_opening(ground, iterations=max(1, w // 300))
    lbl, n = ndi.label(ground)
    if not n:
        return ground
    touching = np.unique(lbl[-max(2, h // 60):])
    ground = np.isin(lbl, touching[touching > 0])
    return ndi.binary_closing(ground, iterations=2) & ~sky


def horizon_row(rgb: np.ndarray, sky: np.ndarray, ground: np.ndarray, valid: np.ndarray | None = None) -> float:
    """Dónde empieza el suelo: el borde horizontal más largo que tiene suelo debajo; si no hay uno claro, lo más alto que llega el suelo.
    `valid`: los píxeles que se ven de verdad (no los completados donde estaba un personaje)."""
    h, w = sky.shape
    lab = color.rgb_to_oklab(rgb)
    d = max(2, h // 150)
    step = np.linalg.norm(np.roll(lab, -d, axis=0) - np.roll(lab, d, axis=0), axis=-1)
    below = np.roll(ground, -2 * d, axis=0)
    edge = ((step > 0.055) & below) | ((step > 0.09) & np.roll(sky, 2 * d, axis=0))
    seen = np.ones((h, w), bool) if valid is None else valid
    score = ndi.uniform_filter1d((edge & seen).sum(axis=1) / np.maximum(seen.sum(axis=1), 0.2 * w), max(3, h // 120))
    lo, hi = int(h * 0.25), int(h * 0.8)
    best = lo + int(np.argmax(score[lo:hi]))
    if score[best] > 0.3:
        return float(best)
    cols = ground.any(axis=0)
    if cols.mean() > 0.25:
        top = np.array([np.argmax(ground[:, x]) for x in np.nonzero(cols)[0]])
        return float(np.clip(np.percentile(top, 30), h * 0.25, h * 0.8))
    cols = sky.any(axis=0)
    if cols.mean() < 0.15:
        return h * 0.45
    lowest = np.array([np.nonzero(sky[:, x])[0].max() for x in np.nonzero(cols)[0]])
    return float(np.clip(np.percentile(lowest, 80), h * 0.25, h * 0.75))


def ramp_q(y, horizon: float, h: int):
    """Cercanía del suelo en la fila y: 0 en el horizonte, 1 abajo de todo (lineal en y = plano en 3D)."""
    return (np.asarray(y, np.float32) - horizon) / max(1.0, h - horizon)


def depth_of(q):
    """Distancia a partir de la cercanía q (0 = lejísimos, 1 = al alcance de la mano)."""
    return 1.0 / (1.0 / FAR + np.clip(q, 0.0, None) * (1.0 - 1.0 / FAR))


def inpaint(img: np.ndarray, hole: np.ndarray) -> np.ndarray:
    """Rellena lo tapado continuando cada fila desde los dos lados (espejo): respeta horizontes y texturas horizontales. img HxWxC."""
    h, w = hole.shape
    out = img.astype(np.float32).copy()
    known = ~hole
    fallback = np.median(out[known], axis=0) if known.any() else np.full(out.shape[2], 0.5, np.float32)
    previous = None
    for y in range(h):
        row = hole[y]
        if not row.any():
            previous = out[y]
            continue
        if row.all():
            out[y] = previous if previous is not None else fallback
            continue
        lbl, n = ndi.label(row)
        for k in range(1, n + 1):
            xs = np.nonzero(lbl == k)[0]
            a, b = xs[0], xs[-1]
            t = (xs - a + 0.5) / len(xs)
            left = a - 1 - (xs - a)
            right = b + 1 + (b - xs)
            lv = out[y, np.clip(left, 0, w - 1)]
            rv = out[y, np.clip(right, 0, w - 1)]
            wl = np.where((left >= 0) & ~row[np.clip(left, 0, w - 1)], 1 - t, 0.0)
            wr = np.where((right <= w - 1) & ~row[np.clip(right, 0, w - 1)], t, 0.0)
            if a > 0:
                lv = np.where((wl > 0)[:, None], lv, out[y, a - 1])
                wl = np.where(wl > 0, wl, 0.05)
            if b < w - 1:
                rv = np.where((wr > 0)[:, None], rv, out[y, b + 1])
                wr = np.where(wr > 0, wr, 0.05)
            total = wl + wr
            fill = (lv * wl[:, None] + rv * wr[:, None]) / np.maximum(total, 1e-6)[:, None]
            fill[total <= 0] = fallback
            out[y, xs] = fill
        previous = out[y]
    soft = ndi.gaussian_filter(out, (1.0, 1.0, 0))
    out[hole] = soft[hole]
    if out.shape[2] >= 3:
        around = ndi.binary_dilation(hole, iterations=max(3, w // 60)) & known
        if around.any():
            detail = (img[..., :3] - ndi.gaussian_filter(img[..., :3].astype(np.float32), (2, 2, 0)))[around]
            grain = min(0.035, float(detail.std()) * 0.6)
            noise = np.random.default_rng(3).normal(0, grain, (h, w)).astype(np.float32)
            out[..., :3] = np.clip(out[..., :3] + (noise * hole)[..., None], 0, 1)
    return out


def sky_behind(rgb: np.ndarray, sky: np.ndarray) -> np.ndarray:
    """El cielo entero: lo tapado toma el color de su fila (así no quedan fantasmas de los bordes)."""
    h, w = sky.shape
    hole = ndi.binary_dilation(~sky, iterations=max(2, w // 300))
    out = rgb.astype(np.float32).copy()
    rows = np.full((h, 3), np.nan, np.float32)
    for y in range(h):
        keep = ~hole[y]
        if keep.sum() > max(4, w // 100):
            rows[y] = np.median(rgb[y, keep], axis=0)
    good = np.nonzero(~np.isnan(rows[:, 0]))[0]
    if not len(good):
        return inpaint(rgb, ~sky)
    for c in range(3):
        rows[:, c] = np.interp(np.arange(h), good, rows[good, c])
    rows = ndi.gaussian_filter1d(rows, max(2.0, h / 150), axis=0)
    fill = np.repeat(rows[:, None], w, axis=1)
    blend = ndi.gaussian_filter(hole.astype(np.float32), 2.0)[..., None]
    return np.clip(out * (1 - blend) + fill * blend, 0, 1).astype(np.float32)


@dataclass
class Layer:
    name: str                  # «cielo», «lejos», «suelo», «objeto 1»…
    role: str                  # sky | far | ground | object | char
    rgb: np.ndarray            # float32 H'xW'x3
    a: np.ndarray              # float32 H'xW'
    offset: tuple              # esquina de arriba a la izquierda, en píxeles de la imagen (negativa si tiene margen)
    q: float = 0.0             # cercanía (para el suelo no se usa: cambia fila por fila)


def _pad(arr: np.ndarray, mx: int, top: int, bottom: int) -> np.ndarray:
    width = [(top, bottom), (mx, mx)] + [(0, 0)] * (arr.ndim - 2)
    return np.pad(arr, width, mode="reflect")


def _skyline_fill(far: np.ndarray, covered: np.ndarray, base: int) -> np.ndarray:
    """La lejanía completa: donde algo la tapa, la línea de las cimas se continúa entre las partes visibles, y de ahí hacia abajo es maciza."""
    h, w = far.shape
    has = far.any(axis=0)
    top = np.where(has, np.argmax(far, axis=0), h).astype(np.float32)
    cols = np.arange(w)
    occluded = np.zeros(w, bool)
    for x in range(w):
        t = int(top[x])
        above = covered[max(0, t - 6):t, x] if has[x] else covered[:base + 1, x]
        occluded[x] = bool(above.any())
    visible = has & ~occluded
    if visible.sum() >= 2:
        top[occluded] = np.interp(cols[occluded], cols[visible], top[visible])
    rows = np.arange(h)[:, None]
    return (rows >= top[None, :]) & (rows <= base) & (has | occluded)[None, :]


def _ground_ahead(ground: np.ndarray, rows: int, horizon: float, center: float) -> np.ndarray:
    """El suelo que sigue hacia la cámara, por debajo del cuadro: las líneas siguen yendo al punto de fuga (no un espejo)."""
    gh, gw = ground.shape[:2]
    band = max(4, min(gh // 3, 48))
    y = gh + np.arange(rows, dtype=np.float32)
    src_y = gh - 1 - np.abs((np.arange(rows) % (2 * band)) - band)
    scale = np.maximum(1.0, src_y - horizon) / np.maximum(1.0, y - horizon)      # cada fila copiada se abre como corresponde a la suya
    xx = np.arange(gw, dtype=np.float32)
    sx = center + (xx[None, :] - center) * scale[:, None]
    sy = np.repeat(src_y[:, None].astype(np.float32), gw, axis=1)
    return np.stack([ndi.map_coordinates(ground[..., c], [sy, sx], order=1, mode="reflect") for c in range(3)], -1).astype(np.float32)


def analyze_layers(rgb: np.ndarray, *, texture: np.ndarray | None = None, unknown: np.ndarray | None = None, check=None) -> dict:
    """Separa la imagen en planos con su cercanía y completa lo que cada uno tapa. Las formas se leen de `rgb` (tu imagen) y los colores de
    las capas salen de `texture` (la pintada desde cero). `unknown` marca lo que tapaba un personaje: no es parte de ningún plano.
    -> {layers, sky, ground, horizon, far, objects, size}."""
    h, w = rgb.shape[:2]
    hidden = np.zeros((h, w), bool) if unknown is None else unknown
    sky = sky_mask(rgb)
    sal = models.saliency_u2net(rgb, check=check)
    hint = None if sal is None else ndi.binary_opening(sal > 0.6, iterations=2)
    ground = ground_mask(rgb, sky, hint)
    horizon = horizon_row(rgb, sky, ground, ~ndi.binary_dilation(hidden, iterations=3) if hidden.any() else None)
    ground &= np.arange(h)[:, None] >= horizon - 2
    lab = color.rgb_to_oklab(rgb)
    things = ~sky & ~ground & ~hidden
    # lejanía: tiene el tinte del cielo y se une a él (montañas, ciudad a lo lejos)
    far = np.zeros_like(sky)
    if sky.any():
        sky_ab = np.median(lab[sky][:, 1:], axis=0)
        sky_c = float(np.linalg.norm(sky_ab))
        ab = lab[..., 1:]
        chroma = np.linalg.norm(ab, axis=-1)
        if sky_c < 0.02:                                                     # cielo gris: la lejanía es lo grisáceo y claro
            hazy = (chroma < 0.03) & (lab[..., 0] > float(np.median(lab[..., 0][sky])) - 0.3)
        else:                                                                # con el mismo tinte que el cielo, más apagado
            same_hue = (ab @ sky_ab) / np.maximum(chroma * sky_c, 1e-6)
            hazy = (same_hue > 0.75) & (chroma > 0.012) & (chroma < sky_c + 0.02)
        hazy = things & hazy & (np.arange(h)[:, None] < horizon + h * 0.06)
        # las líneas finas (píxeles mezclados en los bordes contra el cielo) no son lejanía
        core = ndi.binary_opening(hazy, iterations=max(2, w // 220))
        lbl, n = ndi.label(core)
        if n:
            touching = np.unique(lbl[ndi.binary_dilation(sky, iterations=max(4, w // 120)) & core])
            far = np.isin(lbl, touching[touching > 0])
            far = ndi.binary_dilation(far, iterations=max(2, w // 220), mask=hazy)
            far = ndi.binary_closing(far, iterations=max(2, w // 250)) & things
    else:
        far = things.copy()
    far &= ~hidden
    things = ndi.binary_opening(things & ~far, iterations=1) & ~hidden
    lbl, n = ndi.label(things)
    objects = []
    if n:
        sizes = ndi.sum(things, lbl, np.arange(1, n + 1))
        order = np.argsort(-sizes)
        for k in order[:14]:
            if sizes[k] < 0.0012 * h * w:
                break
            comp = lbl == k + 1
            if hidden.any():                                      # lo partido por el personaje sigue por detrás
                comp = comp | (_between(comp) & hidden)
            ys = np.nonzero(comp)[0]
            base = float(np.percentile(ys, 98))
            q = float(np.clip(ramp_q(base, horizon, h), 0.04, 1.15))
            objects.append((q, comp))
    merged = True
    while merged and len(objects) > 1:
        merged = False
        for i in range(len(objects)):
            qa, a = objects[i]
            near = ndi.binary_dilation(a, iterations=max(3, w // 30))
            for j in range(len(objects)):
                qb, b = objects[j]
                if i == j or qb <= qa or not (near & b).any():
                    continue
                xa, xb = np.nonzero(a.any(axis=0))[0], np.nonzero(b.any(axis=0))[0]
                overlap = min(xa.max(), xb.max()) - max(xa.min(), xb.min())
                above = np.mean(np.nonzero(a)[0]) < np.mean(np.nonzero(b)[0])
                if above and overlap > 0.5 * min(np.ptp(xa), np.ptp(xb)):          # «a» está encima de «b» y se apoya en ella
                    bridge = near & ndi.binary_dilation(b, iterations=max(3, w // 30)) & ~sky
                    objects[j] = (qb, a | b | ndi.binary_closing(bridge, iterations=2))
                    objects.pop(i)
                    merged = True
                    break
            if merged:
                break
    if texture is not None:
        rgb = texture                                             # a partir de acá, los colores son los de tu cuadro
        lab = color.rgb_to_oklab(rgb)
    taken = np.zeros_like(sky)
    for _q, comp in objects:
        taken |= comp
    grow = max(1, w // 500)
    fill = ndi.binary_dilation(taken, iterations=grow + 1)
    mx, pt, pb = int(w * 0.35), int(h * 0.2), int(h * 0.3)
    layers: list[Layer] = []
    # fondo de todo: el cielo completo (o la pared, si no hay cielo)
    back = sky_behind(rgb, sky & ~hidden) if sky.any() else inpaint(rgb, ndi.binary_dilation(fill | ground | hidden, iterations=grow + 1))
    if sky.any() and hidden.any():                              # las nubes siguen por detrás de donde estaba el personaje
        back = np.where(hidden[..., None], inpaint(back, hidden), back)
    layers.append(Layer("cielo" if sky.any() else "fondo", "sky" if sky.any() else "far", _pad(back, mx, pt, pb),
                        np.ones((h + pt + pb, w + 2 * mx), np.float32), (-mx, -pt), 0.0))
    if sky.any() and far.any():
        ys = np.nonzero(far)[0]
        base = int(min(h - 1, horizon + h * 0.04))
        a = _skyline_fill(far, fill | hidden, base)
        a = ndi.binary_erosion(a, iterations=max(1, w // 500), border_value=1)
        # los colores salen solo de píxeles seguros (lejos del borde contra el cielo): así no queda un halo claro
        sure = ndi.binary_erosion(far, iterations=max(2, w // 180))
        sure = sure if sure.any() else far
        _d, idx = ndi.distance_transform_edt(~sure, return_indices=True)
        col = np.where(sure[..., None], rgb, ndi.gaussian_filter(rgb[idx[0], idx[1]], (1.0, 1.0, 0)))
        layers.append(Layer("lejos", "far", _pad(np.ascontiguousarray(col, np.float32), mx, 0, 0), _pad(a.astype(np.float32), mx, 0, 0), (-mx, 0), 0.04))
    top = int(max(0, math.floor(horizon) - 1))
    hole = (~ground | hidden) & (np.arange(h)[:, None] >= top)
    ground_rgb = inpaint(rgb, ndi.binary_dilation(hole, iterations=grow) & (np.arange(h)[:, None] >= top))[top:]
    wide = _pad(ground_rgb.astype(np.float32), mx, 0, 0)
    wide = np.concatenate([wide, _ground_ahead(wide, pb, horizon - top, (w - 1) / 2 + mx)], axis=0)
    ga = np.ones(wide.shape[:2], np.float32)
    layers.append(Layer("suelo", "ground", wide, ga, (-mx, top), 0.0))
    for i, (q, comp) in enumerate(sorted(objects, key=lambda o: o[0])):
        core = ndi.binary_erosion(comp, iterations=max(1, w // 600))              # sin el borde mezclado con lo de atrás
        soft = np.clip(ndi.gaussian_filter((core if core.sum() > 0.5 * comp.sum() else comp).astype(np.float32), 0.7) * 1.3 - 0.1, 0, 1)
        ys, xs = np.nonzero(soft > 0.02)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        col = rgb[y0:y1, x0:x1]
        solid = comp[y0:y1, x0:x1]
        behind = solid & hidden[y0:y1, x0:x1]
        if behind.any() and (solid & ~behind).any():              # la parte escondida toma colores de lo que se ve de la misma cosa
            col = np.where(behind[..., None], inpaint(col, ~(solid & ~behind)), col)
        if (~solid).any() and solid.any():                        # el borde no arrastra color del fondo
            _d, idx = ndi.distance_transform_edt(~ndi.binary_erosion(solid) if ndi.binary_erosion(solid).any() else ~solid, return_indices=True)
            col = np.where(ndi.binary_erosion(solid)[..., None], col, col[idx[0], idx[1]])
        layers.append(Layer(f"cosa {i + 1}", "object", np.ascontiguousarray(col, np.float32), soft[y0:y1, x0:x1].astype(np.float32),
                            (int(x0), int(y0)), q))
    return {"layers": layers, "sky": sky, "ground": ground, "horizon": float(horizon), "far": far, "objects": taken, "size": (w, h)}


def _between(mask: np.ndarray) -> np.ndarray:
    """Píxeles con parte de `mask` a ambos lados (en la fila) o arriba y abajo (en la columna)."""
    row = np.maximum.accumulate(mask, axis=1) & np.maximum.accumulate(mask[:, ::-1], axis=1)[:, ::-1]
    col = np.maximum.accumulate(mask, axis=0) & np.maximum.accumulate(mask[::-1], axis=0)[::-1]
    return row | col


def without_character(rgb: np.ndarray, unknown: np.ndarray, *, check=None) -> np.ndarray:
    """La imagen sin el personaje: lo que tapaba se completa plano por plano (cielo con cielo, suelo con suelo, cada cosa con lo suyo)."""
    rough = np.clip(inpaint(rgb, unknown), 0, 1).astype(np.float32)          # solo para leer las formas
    scene = analyze_layers(rough, unknown=unknown, check=check)
    if check:
        check()
    filled = render(scene, Camera(zoom=1.0), resample=Image.BICUBIC)[0]
    soft = np.clip(ndi.gaussian_filter(unknown.astype(np.float32), 1.2) * 1.6, 0, 1)[..., None]
    return np.clip(rough * (1 - soft) + filled * soft, 0, 1).astype(np.float32)


# ================================================================================================ cámara 3D
@dataclass
class Camera:
    tx: float = 0.0            # corrida a la derecha (unidades de distancia)
    ty: float = 0.0            # hacia arriba
    tz: float = 0.0            # hacia adelante
    yaw: float = 0.0           # órbita alrededor de la escena (grados)
    pitch: float = 0.0
    zoom: float = 1.06         # el marco recorta un poco para que no se vean los bordes
    pivot: float = 2.6


def _project(cam: Camera, pts: np.ndarray, w: int, h: int) -> np.ndarray:
    """pts (N, 3): X derecha, Y arriba, Z adentro -> píxeles (N, 2)."""
    f = FOCAL * w
    cy_, sy_ = math.cos(math.radians(cam.yaw)), math.sin(math.radians(cam.yaw))
    cp_, sp_ = math.cos(math.radians(cam.pitch)), math.sin(math.radians(cam.pitch))
    pivot = np.array([0.0, 0.0, cam.pivot])
    p = pts - pivot
    p = p @ np.array([[cy_, 0, -sy_], [0, 1, 0], [sy_, 0, cy_]]).T
    p = p @ np.array([[1, 0, 0], [0, cp_, -sp_], [0, sp_, cp_]]).T
    p = p + pivot - np.array([cam.tx, cam.ty, cam.tz])
    z = np.maximum(p[:, 2], 0.05)
    return np.stack([(w - 1) / 2 + f * cam.zoom * p[:, 0] / z, (h - 1) / 2 - f * cam.zoom * p[:, 1] / z], -1)


def _unproject(x, y, z, w: int, h: int) -> np.ndarray:
    f = FOCAL * w
    return np.array([(x - (w - 1) / 2) * z / f, ((h - 1) / 2 - y) * z / f, z])


def layer_corners(layer: Layer, horizon: float, w: int, h: int) -> np.ndarray:
    """Las 4 esquinas 3D del plano de la capa (arriba-izq, arriba-der, abajo-der, abajo-izq)."""
    lh, lw = layer.a.shape
    x0, y0 = layer.offset
    x1, y1 = x0 + lw - 1, y0 + lh - 1
    if layer.role == "ground":
        top = max(y0, horizon + 1.0)
        zt, zb = depth_of(ramp_q(top, horizon, h)), depth_of(ramp_q(y1, horizon, h))
        return np.stack([_unproject(x0, top, zt, w, h), _unproject(x1, top, zt, w, h), _unproject(x1, y1, zb, w, h), _unproject(x0, y1, zb, w, h)])
    z = FAR if layer.role == "sky" else float(depth_of(layer.q))
    return np.stack([_unproject(x0, y0, z, w, h), _unproject(x1, y0, z, w, h), _unproject(x1, y1, z, w, h), _unproject(x0, y1, z, w, h)])


def _coeffs(dst: np.ndarray, src: np.ndarray) -> list:
    """Homografía que lleva los puntos de la salida a los de la textura (lo que pide PIL)."""
    A, b = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        b += [u, v]
    return np.linalg.lstsq(np.asarray(A, np.float64), np.asarray(b, np.float64), rcond=None)[0].tolist()


def render(scene: dict, cam: Camera, *, layers: list | None = None, size: tuple | None = None, outline: bool = False, background=(0.1, 0.11, 0.14),
           resample=Image.BILINEAR) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """La escena vista desde la cámara. -> (rgb, q, cielo) del tamaño pedido (por defecto, el de la imagen)."""
    w, h = scene["size"]
    W, H = size or (w, h)
    horizon = scene["horizon"]
    out = np.ones((H, W, 3), np.float32) * np.asarray(background, np.float32)
    qmap = np.zeros((H, W), np.float32)
    skym = np.zeros((H, W), np.float32)
    outlines = []
    for layer in (layers if layers is not None else scene["layers"]):
        corners = layer_corners(layer, horizon, w, h)
        dst = _project(cam, corners, w, h) * np.array([W / w, H / h])
        lh, lw = layer.a.shape
        x0, y0 = layer.offset
        if layer.role == "ground":
            top = max(y0, horizon + 1.0) - y0
            src = np.array([[0, top], [lw - 1, top], [lw - 1, lh - 1], [0, lh - 1]], np.float64)
        else:
            src = np.array([[0, 0], [lw - 1, 0], [lw - 1, lh - 1], [0, lh - 1]], np.float64)
        co = _coeffs(dst, src)
        rgba = _u8(np.dstack([layer.rgb, layer.a]))            # Pillow interpola premultiplicado por su cuenta: la textura va sin premultiplicar
        warped = np.asarray(Image.fromarray(rgba, "RGBA").transform((W, H), Image.PERSPECTIVE, co, resample=resample), np.float32) / 255.0
        a = warped[..., 3]
        if layer.role == "ground":                                   # nada por encima de la línea del horizonte proyectada
            line = _project(cam, corners[:2], w, h) * np.array([W / w, H / h])
            (ax, ay), (bx, by) = line
            yy = np.arange(H, dtype=np.float32)[:, None]
            xx = np.arange(W, dtype=np.float32)[None, :]
            a = a * (yy >= ay + (by - ay) * (xx - ax) / max(1e-6, bx - ax) - 0.5)
        out = out * (1 - a[..., None]) + warped[..., :3] * a[..., None]
        cover = a > 0.5
        if layer.role == "ground":
            rows = y0 + np.arange(lh, dtype=np.float32)
            qimg = np.repeat(np.clip(ramp_q(rows, horizon, h), 0, 1)[:, None], lw, 1).astype(np.float32)
            qw = np.asarray(Image.fromarray(qimg, "F").transform((W, H), Image.PERSPECTIVE, co, resample=Image.BILINEAR), np.float32)
            qmap = np.where(cover, qw, qmap)
        else:
            qmap = np.where(cover, layer.q, qmap)
        skym = np.where(cover, 1.0 if layer.role == "sky" else 0.0, skym)
        outlines.append((layer.role, dst))
    if outline:
        im = _img(out)
        d = ImageDraw.Draw(im)
        for role, dst in outlines:
            pts = [tuple(map(float, p)) for p in dst]
            d.line(pts + [pts[0]], fill=(255, 255, 255), width=max(1, W // 500))
        out = np.asarray(im, np.float32) / 255.0
    return np.clip(out, 0, 1).astype(np.float32), np.clip(qmap, 0, 1.2), skym > 0.5


# ================================================================================================ hora, clima y luces
def light_stats(rgb: np.ndarray) -> dict:
    lab = color.rgb_to_oklab(rgb).reshape(-1, 3)
    return {"mean": [round(float(v), 4) for v in lab.mean(0)], "std": [round(float(v), 4) for v in lab.std(0)]}


def transfer_light(rgb: np.ndarray, target: dict, source: dict, strength: float = 0.85) -> np.ndarray:
    """Pone en la escena la luz (color y contraste) de otra de tus imágenes: la misma corrección para todas las capas."""
    lab = color.rgb_to_oklab(rgb)
    mean, std = np.asarray(source["mean"]), np.asarray(source["std"]) + 1e-4
    moved = (lab - mean) * np.clip(np.asarray(target["std"]) / std, 0.6, 1.6) + np.asarray(target["mean"])
    return color.oklab_to_rgb(lab * (1 - strength) + moved * strength).astype(np.float32)


def current_moment(rgb: np.ndarray, sky: np.ndarray) -> str:
    lab = color.rgb_to_oklab(rgb)
    if float(np.median(lab[..., 0])) < 0.4:
        return "noche"
    if sky.any() and float(lab[..., 1][sky].mean()) > 0.03 and float(lab[..., 2][sky].mean()) > 0.04:
        return "atardecer"
    return "dia"


def grade_layer(layer: Layer, moment: str, scene: dict, *, dark_source: bool, seed: int = 5) -> np.ndarray:
    """La capa a otra hora del día: cielo nuevo (estrellas y luna de noche), luz, sombras y luces que se encienden."""
    img = layer.rgb
    lh, lw = layer.a.shape
    w, h = scene["size"]
    horizon = scene["horizon"]
    y = layer.offset[1] + np.arange(lh, dtype=np.float32)[:, None]
    down = np.broadcast_to(np.clip(y / max(horizon, 1.0), 0, 1), (lh, lw))
    is_sky = layer.role == "sky"
    lab = color.rgb_to_oklab(img)
    L = lab[..., 0].copy()
    lights = np.zeros((lh, lw), np.float32) if is_sky else (np.clip((L - 0.8) * 8, 0, 1) * np.clip((lab[..., 2] - 0.05) * 30, 0, 1)).astype(np.float32)
    if moment == "noche":
        lab[..., 0] = L * (0.42 if is_sky else 0.48)
        lab[..., 1] *= 0.55
        lab[..., 2] = lab[..., 2] * 0.45 - 0.05
        out = color.oklab_to_rgb(lab).astype(np.float32)
        if is_sky:
            night = np.float32([0.02, 0.03, 0.10]) + down[..., None] * np.float32([0.09, 0.11, 0.18])
            out = night * 0.75 + out * 0.25
            rng = np.random.default_rng(seed)
            stars = np.zeros((lh, lw), np.float32)
            n = lh * lw // 900
            ys, xs = rng.integers(0, lh, n), rng.integers(0, lw, n)
            stars[ys, xs] = rng.uniform(0.3, 1.0, n) * np.clip(1 - (ys + layer.offset[1]) / max(horizon, 1.0), 0.0, 1.0)
            out = np.clip(out + ndi.gaussian_filter(stars, 0.6)[..., None] * 2.2, 0, 1)
            mx_, my_ = w * 0.78 - layer.offset[0], horizon * 0.3 - layer.offset[1]
            r = max(6.0, min(h, w) * 0.045)
            d = np.hypot(np.arange(lh)[:, None] - my_, np.arange(lw)[None, :] - mx_)
            halo = (np.exp(-np.maximum(d - r, 0) / (r * 1.6)) * 0.35).astype(np.float32)[..., None]
            out = out * (1 - halo) + np.float32([0.75, 0.8, 0.95]) * halo
            disk = np.clip(r - d + 0.5, 0, 1).astype(np.float32)[..., None]
            out = out * (1 - disk) + np.float32([0.96, 0.96, 0.9]) * disk
        else:
            if layer.role == "far":                                        # la distancia las funde con la noche
                out = out * 0.65 + np.float32([0.07, 0.09, 0.2]) * 0.35
            glow = ndi.gaussian_filter(lights, max(2.0, w / 120))
            out = np.clip(out + glow[..., None] * np.float32([0.5, 0.32, 0.1]), 0, 1)
            out = out * (1 - lights[..., None]) + img * lights[..., None]
    elif moment in ("atardecer", "amanecer"):
        warm = moment == "atardecer"
        if is_sky:
            top = np.float32([0.25, 0.17, 0.42] if warm else [0.45, 0.55, 0.82])
            low = np.float32([0.98, 0.55, 0.28] if warm else [0.99, 0.76, 0.68])
            col = top + (down ** 1.6)[..., None] * (low - top)
            lum = L[..., None]
            out = np.clip(col * (0.55 + 0.6 * lum), 0, 1)
            cloud = np.clip((L - 0.85) * 10, 0, 1)[..., None]
            out = out * (1 - cloud * 0.55) + np.float32([1.0, 0.86, 0.72]) * cloud * 0.55
        else:
            tint = np.float32([1.14, 0.9, 0.72] if warm else [1.05, 0.95, 0.96])
            out = np.clip(img * tint, 0, 1)
            shade = np.clip(0.6 - L, 0, 1)[..., None] * 0.55
            out = out * (1 - shade) + np.float32([0.22, 0.14, 0.32] if warm else [0.3, 0.32, 0.5]) * shade
    else:                                                            # día
        if dark_source:
            lab[..., 0] = np.clip(L, 0, 1) ** 0.55
            lab[..., 2] += 0.025
            out = color.oklab_to_rgb(lab).astype(np.float32)
            if is_sky:
                blue = np.float32([0.36, 0.6, 0.92]) + down[..., None] * np.float32([0.44, 0.3, 0.06])
                out = out * 0.25 + blue * 0.75
        else:
            lab[..., 1:] *= 1.08
            lab[..., 0] = np.clip(L * 1.03, 0, 1)
            out = color.oklab_to_rgb(lab).astype(np.float32)
    return np.clip(out, 0, 1).astype(np.float32)


def weather_fx(img: np.ndarray, q: np.ndarray, sky: np.ndarray, kind: str, horizon: float, t: float = 0.0, *, night: bool = False,
               seed: int = 7) -> np.ndarray:
    """Aplica el clima en la fase `t` (0..1) de la animación: partículas, niebla según la distancia, suelo mojado, etc."""
    h, w = q.shape
    out = img.astype(np.float32).copy()
    rng = np.random.default_rng(seed)
    scale = w / 900.0
    if kind == "niebla":
        noise = ndi.gaussian_filter(rng.normal(0, 1, (h, w * 2)).astype(np.float32), 24 * scale)
        noise = noise / max(1e-6, float(np.abs(noise).max()))
        shift = int(t * w) % w
        amount = np.clip(0.72 * (1 - np.clip(q, 0, 1)) ** 1.4 + 0.1 + 0.14 * noise[:, shift:shift + w], 0, 0.9).astype(np.float32)[..., None]
        fog = np.float32([0.22, 0.25, 0.34] if night else [0.8, 0.82, 0.85])
        return out * (1 - amount) + fog * amount
    if kind in ("lluvia", "tormenta"):
        heavy = kind == "tormenta"
        gray = out @ np.float32([0.3, 0.55, 0.15])
        k = 0.45 if heavy else 0.3
        out = out * (1 - k) + np.repeat(gray[..., None], 3, -1) * np.float32([0.9, 0.95, 1.05]) * k
        out *= 0.72 if heavy else 0.85
        cloud = np.float32([0.16, 0.18, 0.24] if heavy or night else [0.52, 0.55, 0.62])
        out = np.where(sky[..., None], out * 0.45 + cloud * 0.55, out)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        below = (yy > horizon) & ~sky
        src_y = np.clip(2 * horizon - yy, 0, h - 1)
        ripple = np.sin(yy * 0.9 / max(scale, 0.3) + t * 2 * math.pi) * 3 * scale
        refl = np.stack([ndi.map_coordinates(out[..., c], [src_y, np.clip(xx + ripple, 0, w - 1)], order=1) for c in range(3)], -1)
        puddle = ndi.gaussian_filter(rng.normal(0, 1, (h, w)).astype(np.float32), (4 * scale, 16 * scale))
        puddle = np.clip(puddle / max(1e-6, float(puddle.std())) - 0.2, 0, 1)
        k = (below * (0.12 + 0.4 * puddle)).astype(np.float32)[..., None]
        out = out * (1 - k) + refl.astype(np.float32) * k
        layer = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(layer)
        n = int(w * h / (650 if heavy else 1100))
        x0, y0, near = rng.uniform(0, w * 1.2, n), rng.uniform(0, 1, n), rng.uniform(0, 1, n)
        for i in range(n):
            length = (10 + 34 * near[i]) * scale
            y = ((y0[i] + t * (1 + int(near[i] * 2))) % 1.0) * (h + length) - length
            x = x0[i] - (y / h) * w * (0.2 if heavy else 0.1)
            d.line([(x, y), (x - length * (0.22 if heavy else 0.12), y + length)], fill=int(60 + 150 * near[i]),
                   width=max(1, int(round((0.8 + near[i]) * scale))))
        streaks = (np.asarray(layer, np.float32) / 255.0 * 0.65)[..., None]
        out = out * (1 - streaks) + np.float32([0.82, 0.86, 0.95]) * streaks
        if heavy and 0.55 < t < 0.63:
            flash = 0.55 if t < 0.59 else 0.25
            out = np.clip(out + (flash * np.where(sky, 1.0, 0.45))[..., None], 0, 1)
        return out.astype(np.float32)
    if kind == "nieve":
        gray = out @ np.float32([0.3, 0.55, 0.15])
        out = out * 0.65 + np.repeat(gray[..., None], 3, -1) * np.float32([0.96, 0.98, 1.06]) * 0.35
        lum = ndi.gaussian_filter(out @ np.float32([0.3, 0.55, 0.15]), 1.0)
        tops = np.clip(ndi.sobel(lum, axis=0) * 2.2, 0, 1) * ~sky                 # cantos que juntan nieve
        floor = (np.arange(h)[:, None] > horizon) * ~sky * np.clip((lum - 0.2) * 1.2, 0, 1) * 0.4
        cover = np.clip(ndi.gaussian_filter((tops + floor).astype(np.float32), 0.8), 0, 0.85)[..., None]
        out = out * (1 - cover) + np.float32([0.5, 0.56, 0.72] if night else [0.94, 0.95, 0.98]) * cover
        layer = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(layer)
        n = int(w * h / 900)
        x0, y0, near = rng.uniform(0, w, n), rng.uniform(0, 1, n), rng.uniform(0, 1, n)
        for i in range(n):
            y = ((y0[i] + t * (1 if near[i] < 0.66 else 2)) % 1.0) * h
            x = (x0[i] + math.sin(2 * math.pi * (t + y0[i] * 3)) * 9 * scale * near[i]) % w
            r = (0.8 + 2.6 * near[i] ** 2) * scale
            d.ellipse([x - r, y - r, x + r, y + r], fill=int(130 + 120 * near[i]))
        flakes = (np.asarray(layer.filter(ImageFilter.GaussianBlur(0.6)), np.float32) / 255.0)[..., None]
        return (out * (1 - flakes) + np.float32([0.97, 0.98, 1.0]) * flakes).astype(np.float32)
    if kind == "viento":
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        above = np.clip((horizon + (h - horizon) * q - yy) / (h * 0.25), 0, 1) * np.clip(q * 1.6, 0, 1) * ~sky      # la parte alta se hamaca
        dx = (np.sin(2 * math.pi * (2 * t + yy / h * 1.7 + xx / w)) * 5 * scale * above).astype(np.float32)
        out = np.stack([ndi.map_coordinates(out[..., c], [yy, xx + dx], order=1, mode="mirror") for c in range(3)], -1).astype(np.float32)
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        n = max(8, int(w * h / 12000))
        x0, y0 = rng.uniform(0, w, n), rng.uniform(h * 0.15, h * 0.9, n)
        for i in range(n):
            x = (x0[i] + t * w) % w
            y = y0[i] + math.sin(2 * math.pi * (2 * t + i / n)) * 14 * scale
            r = (2.5 + 2 * rng.random()) * scale
            ang = 2 * math.pi * (3 * t + i / 7)
            d.line([(x - r * math.cos(ang), y - r * math.sin(ang)), (x + r * math.cos(ang), y + r * math.sin(ang))], fill=(120, 96, 40, 230),
                   width=max(1, int(2 * scale)))
        leaves = np.asarray(layer, np.float32) / 255.0
        return (out * (1 - leaves[..., 3:]) + leaves[..., :3] * leaves[..., 3:]).astype(np.float32)
    return out


def flicker(img: np.ndarray, sky: np.ndarray, t: float) -> np.ndarray:
    """Las luces y los fuegos chicos titilan."""
    lab = color.rgb_to_oklab(img)
    spot = (lab[..., 0] > 0.75) & (lab[..., 2] > 0.07) & ~sky
    lbl, n = ndi.label(spot)
    if not n:
        return img
    sizes = ndi.sum(spot, lbl, np.arange(1, n + 1))
    keep = np.nonzero((sizes >= 4) & (sizes < 0.004 * spot.size))[0] + 1
    lbl = np.where(np.isin(lbl, keep), lbl, 0)
    if not lbl.any():
        return img
    cm = ndi.center_of_mass(spot, lbl, keep)
    phase = np.zeros(n + 1, np.float32)
    for k, (cy_, cx_) in zip(keep, cm):
        phase[k] = ((cy_ * 7 + cx_ * 13) % 97) / 97
    wave = np.sin(2 * math.pi * (3 * t + phase[lbl])) * (lbl > 0)
    glow = ndi.gaussian_filter(np.clip(wave, 0, 1).astype(np.float32), 3)
    return np.clip(img * (1 + 0.2 * wave)[..., None] + glow[..., None] * np.float32([0.25, 0.15, 0.04]), 0, 1).astype(np.float32)


# ================================================================================================ tu personaje adentro
def screen_x(scene: dict, cam: "Camera", target: float, depth: float) -> float:
    """Dónde pararlo (fracción del ancho de la imagen) para que la cámara lo muestre en `target`."""
    w, h = scene["size"]
    z = float(depth_of(depth))
    wanted = w * target
    for x in np.linspace(0.0, 1.0, 101):
        foot = _unproject(w * x, scene["horizon"] + depth * (h - scene["horizon"]), z, w, h)
        if _project(cam, foot[None], w, h)[0, 0] >= wanted:
            return float(x)
    return 1.0


def character_layer(scene: dict, body, pose_deg: dict, expr: str, *, x: float, depth: float = 0.45, light: np.ndarray) -> tuple:
    """Tu personaje parado en el piso de la escena: -> (capa del personaje, capa del suelo con su sombra)."""
    w, h = scene["size"]
    horizon = scene["horizon"]
    foot_y = min(h * 0.95, horizon + depth * (h - horizon))
    foot_x = w * x
    height = float(np.clip((foot_y - horizon) * 1.7, h * 0.22, h * 0.55))
    layer, joints = body.layer(pose_deg, expr)
    body_h = rig.body_height(joints)
    k = height / max(1.0, body_h)
    layer = layer.resize((max(1, round(layer.width * k)), max(1, round(layer.height * k))), Image.LANCZOS)
    ankle = max(joints["ankle_L"][1], joints["ankle_R"][1]) + body_h * 0.045
    cx = (joints["ankle_L"][0] + joints["ankle_R"][0]) / 2
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    canvas.paste(layer, (round(foot_x - cx * k), round(foot_y - ankle * k)))
    char = np.asarray(canvas, np.float32) / 255.0
    ys, xs = np.nonzero(char[..., 3] > 0.01)
    if not len(ys):
        return None, None
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    tint = np.clip(light / max(1e-3, float(light.mean())), 0.7, 1.35)
    bright = float(np.clip(0.55 + float(light.mean()), 0.7, 1.1))
    rgb = np.clip(char[y0:y1, x0:x1, :3] * (0.72 + 0.28 * tint) * bright, 0, 1).astype(np.float32)
    q = float(np.clip(ramp_q(foot_y, horizon, h), 0.02, 1.0))
    who = Layer("tu personaje", "char", rgb, char[y0:y1, x0:x1, 3].astype(np.float32), (int(x0), int(y0)), q)
    ground = next(l for l in scene["layers"] if l.role == "ground")
    gx, gy = ground.offset
    shadow = animate._shadow((ground.a.shape[1], ground.a.shape[0]), foot_x - gx, foot_y - gy,
                             abs(joints["ankle_R"][0] - joints["ankle_L"][0]) * k + height * 0.3, 0.0, height)
    s = np.asarray(shadow, np.float32) / 255.0
    shaded = Layer(ground.name, ground.role, ground.rgb * (1 - s[..., 3:]) + s[..., :3] * s[..., 3:], ground.a, ground.offset, ground.q)
    return who, shaded


def with_character(scene: dict, layers: list, who: Layer, ground: Layer) -> list:
    """La lista de capas con el personaje en su lugar según la distancia."""
    out = [ground if l.role == "ground" else l for l in layers]
    i = next((k for k, l in enumerate(out) if l.role == "object" and l.q > who.q), len(out))
    out.insert(i, who)
    return out


# ================================================================================================ modelo (GLB)
def export_scene(scene: dict, layers: list, path: Path) -> dict:
    """Escribe la escena como GLB: un plano por capa (el suelo como malla) con su textura. -> {bytes, triangles, layers}."""
    w, h = scene["size"]
    horizon = scene["horizon"]
    bn = gltf._Bin()
    images, textures, materials, meshes, nodes = [], [], [], [], []
    triangles = 0
    for layer in layers:
        if layer.role == "ground":
            y0 = max(layer.offset[1], horizon + 1.0)
            y1 = layer.offset[1] + layer.a.shape[0] - 1
            xs = np.linspace(layer.offset[0], layer.offset[0] + layer.a.shape[1] - 1, 49)
            ys = np.linspace(y0, y1, 33)
            gx, gy = np.meshgrid(xs, ys)
            z = depth_of(ramp_q(gy, horizon, h))
            pos = np.stack([(gx - (w - 1) / 2) * z / (FOCAL * w), ((h - 1) / 2 - gy) * z / (FOCAL * w), -z], -1) * UNITS
            uv = np.stack([(gx - layer.offset[0]) / (layer.a.shape[1] - 1), (gy - layer.offset[1]) / (layer.a.shape[0] - 1)], -1)
            normal = np.float32([0.0, 1.0, 0.0])
        else:
            c = layer_corners(layer, horizon, w, h)
            pos = np.stack([np.stack([c[0], c[1]]), np.stack([c[3], c[2]])]) * np.float64([UNITS, UNITS, -UNITS])
            uv = np.array([[[0, 0], [1, 0]], [[0, 1], [1, 1]]], np.float64)
            normal = np.float32([0.0, 0.0, 1.0])
        rows, cols = pos.shape[0] - 1, pos.shape[1] - 1
        idx = np.arange((rows + 1) * (cols + 1)).reshape(rows + 1, cols + 1)
        a, b, c_, d = idx[:-1, :-1], idx[:-1, 1:], idx[1:, :-1], idx[1:, 1:]
        tris = np.concatenate([np.stack([a, c_, b], -1).reshape(-1, 3), np.stack([b, c_, d], -1).reshape(-1, 3)])
        triangles += len(tris)
        P = pos.reshape(-1, 3).astype(np.float32)
        opaque = bool(layer.a.min() > 0.999)
        rgba = _u8(np.dstack([layer.rgb, layer.a]))
        tex = Image.fromarray(rgba, "RGBA")
        if max(tex.size) > 2048:
            tex.thumbnail((2048, 2048), Image.LANCZOS)
        buf = io.BytesIO()
        if opaque:
            tex.convert("RGB").save(buf, "JPEG", quality=90)
        else:
            tex.save(buf, "PNG", optimize=True)
        images.append({"bufferView": bn.view(buf.getvalue()), "mimeType": "image/jpeg" if opaque else "image/png", "name": layer.name})
        textures.append({"source": len(images) - 1, "sampler": 0})
        mat = {"name": layer.name, "doubleSided": True, "extensions": {"KHR_materials_unlit": {}},
               "pbrMetallicRoughness": {"baseColorTexture": {"index": len(textures) - 1}, "metallicFactor": 0.0, "roughnessFactor": 1.0}}
        if not opaque:
            mat.update(alphaMode="MASK", alphaCutoff=0.5)
        materials.append(mat)
        attrs = {"POSITION": bn.accessor(P, "VEC3", 34962, minmax=True),
                 "NORMAL": bn.accessor(np.tile(normal, (len(P), 1)), "VEC3", 34962),
                 "TEXCOORD_0": bn.accessor(uv.reshape(-1, 2).astype(np.float32), "VEC2", 34962)}
        meshes.append({"name": layer.name, "primitives": [{"attributes": attrs, "material": len(materials) - 1,
                                                          "indices": bn.accessor(tris.astype(np.uint32).reshape(-1), "SCALAR", 34963)}]})
        nodes.append({"name": layer.name, "mesh": len(meshes) - 1})
    while len(bn.data) % 4:
        bn.data.append(0)
    doc = {"asset": {"version": "2.0", "generator": "Kernel", "extras": {"kind": "scene", "pivot": [0, 0, -2.6 * UNITS], "focal": FOCAL, "aspect": w / h}},
           "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes, "materials": materials,
           "textures": textures, "images": images, "samplers": [{"magFilter": 9729, "minFilter": 9729, "wrapS": 33071, "wrapT": 33071}],
           "accessors": bn.accessors, "bufferViews": bn.views, "buffers": [{"byteLength": len(bn.data)}], "extensionsUsed": ["KHR_materials_unlit"]}
    js = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(bn.data)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<4sII", b"glTF", 2, total))
        fh.write(struct.pack("<I4s", len(js), b"JSON"))
        fh.write(js)
        fh.write(struct.pack("<I4s", len(bn.data), b"BIN\x00"))
        fh.write(bytes(bn.data))
    return {"bytes": total, "triangles": int(triangles), "layers": len(nodes)}


# ================================================================================================ dibujos del procedimiento
def marks_image(rgb: np.ndarray, scene: dict) -> Image.Image:
    out = rgb.copy()
    for mask, col in ((scene["sky"], (0.3, 0.55, 1.0)), (scene["ground"], (0.95, 0.65, 0.2)), (scene["far"], (0.65, 0.4, 0.95)),
                      (scene["objects"], (0.95, 0.25, 0.45))):
        out[mask] = out[mask] * 0.5 + np.float32(col) * 0.5
    im = _img(out)
    d = ImageDraw.Draw(im)
    d.line([(0, scene["horizon"]), (im.width, scene["horizon"])], fill=(20, 20, 30), width=max(2, im.width // 300))
    return im


def depth_image(q: np.ndarray) -> Image.Image:
    return _img(np.clip(q, 0, 1) ** 0.7).convert("RGB")


def layers_sheet(scene: dict) -> Image.Image:
    w, h = scene["size"]
    layers = scene["layers"]
    cols = 3 if len(layers) > 4 else 2
    rows = math.ceil(len(layers) / cols)
    tw = 360
    th = max(1, round(h * tw / w))
    sheet = Image.new("RGB", (cols * (tw + 8), rows * (th + 8)), (40, 40, 48))
    cell = 12
    yy, xx = np.mgrid[0:th, 0:tw]
    checker = np.where((((yy // cell) + (xx // cell)) % 2)[..., None] == 0, 0.8, 0.92).astype(np.float32)
    for k, layer in enumerate(layers):
        canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        tex = _img(np.dstack([layer.rgb, layer.a]))
        canvas.paste(tex, (int(layer.offset[0]), int(layer.offset[1])))
        small = np.asarray(canvas.resize((tw, th), Image.BILINEAR), np.float32) / 255.0
        panel = _img(checker * (1 - small[..., 3:]) + small[..., :3] * small[..., 3:])
        label = layer.name if layer.role != "object" else f"{layer.name} (cercanía {layer.q:.2f})"
        ImageDraw.Draw(panel).text((8, 6), label, fill=(10, 10, 20))
        sheet.paste(panel, ((k % cols) * (tw + 8), (k // cols) * (th + 8)))
    return sheet


# ================================================================================================ entrenamiento
def choose_variation(order: dict, rgb, sky, turn: int, others: list) -> dict:
    """Qué cambia en la imagen nueva: lo que pediste o, si no, algo claramente distinto a lo que hay."""
    moment, weather = order.get("time"), order.get("weather")
    light = None
    if not moment and not weather and others and turn % 2 == 0:
        here = np.asarray(light_stats(rgb)["mean"])
        best = max(others, key=lambda o: float(np.linalg.norm(np.asarray(o["light"]["mean"]) - here)))
        if float(np.linalg.norm(np.asarray(best["light"]["mean"]) - here)) > 0.08:
            light = best
    if not light:
        if not moment:
            now = current_moment(rgb, sky)
            opts = [t for t in ("dia",) + NEXT_TIMES if t != now]
            moment = opts[turn % len(opts)]
        if not weather:
            weather = NEXT_WEATHERS[turn % len(NEXT_WEATHERS)]
    label = f"con la luz de tu imagen {light['seq']}" if light else " ".join(
        x for x in (TIMES.get(moment), WEATHERS.get(weather) if weather and weather != "despejado" else None) if x)
    return {"time": None if light else moment, "weather": weather or "despejado", "light": light, "label": label or "otra vista"}


def load_images(lib: Library, cid: str, seqs: list, side: int, *, remove_character: bool = False, check=None) -> dict:
    out = {}
    for seq in seqs:
        if check:
            check()
        rgb, alpha = lib.work_image(cid, seq, side)
        rgb = (rgb * alpha[..., None] + (1 - alpha[..., None])).astype(np.float32)
        removed = False
        if remove_character:
            try:
                a = lib.analysis(cid, seq, side, check=check)
                m = ndi.binary_dilation(a.mask > 0.35, iterations=max(2, side // 250))
                if 0.01 < m.mean() < 0.6:
                    rgb, removed = without_character(rgb, m, check=check), True
            except CharacterError:
                pass
        out[seq] = {"rgb": rgb, "removed": removed}
    return out


def build(lib: Library, cid: str, folder: Path, settings: dict, *, turn: int = 0, progress=None, check=None, span=(0.0, 1.0),
          remove_character: bool = False, body=None, prefix: str = "") -> tuple[list, dict, list]:
    """Las secciones del escenario (rehecho, modelo, otra vista y animación) dentro de `folder`. -> (secciones, aprendido, avisos)."""
    from .trainer import _save_gif, _save_reconstruction

    quality = settings.get("quality") or "exhaustiva"
    order = dict(settings.get("order") or {})
    budget = settings.get("budget")
    seed = int(settings.get("seed") or 0)
    meta = lib.get(cid)

    def tick(frac, message):
        if check:
            check()
        if progress:
            progress(span[0] + (span[1] - span[0]) * frac, message)

    def prog(lo, hi, label):
        return lambda f, what: tick(lo + (hi - lo) * f, f"{label}: {what}…")

    store = lib.refs(cid)
    seqs = [it.seq for it in store.items() if it.has_pixels]
    if not seqs:
        raise CharacterError("agregá al menos una imagen antes de entrenar")
    side = {"rapida": 640, "normal": 896, "exhaustiva": 1024}[quality]
    tick(0.02, "Mirando el lugar…")
    images = load_images(lib, cid, seqs, side, remove_character=remove_character, check=check)
    main_seq = meta.get("main") if meta.get("main") in images else max(images, key=lambda s: (images[s]["rgb"].shape[0] * images[s]["rgb"].shape[1], -s))
    rgb = images[main_seq]["rgb"]
    h, w = rgb.shape[:2]
    others = [{"seq": s, "light": light_stats(v["rgb"])} for s, v in images.items() if s != main_seq]
    warnings = []
    if images[main_seq]["removed"]:
        warnings.append("saqué al personaje de la imagen: lo que tapaba se completó continuando el fondo (es una estimación)")
    _save(_img(rgb), folder, f"{prefix}original.png")

    # ---------------- rehecho desde cero
    tick(0.04, "Pintando el lugar desde cero…")
    rec = recon_mod.reconstruct(rgb, None, quality=quality, budget=budget, seed=seed, progress=prog(0.04, 0.38, "Pintando desde cero"), check=check)
    painted = rec.result.astype(np.float32)
    data = _save_reconstruction(rec, folder, f"{prefix}recon")

    tick(0.4, "Separando cielo, suelo, lejanía y cosas…")
    scene = analyze_layers(rgb, texture=painted, check=check)
    sky, horizon = scene["sky"], scene["horizon"]
    intro = [{"title": "Lectura del lugar", "detail": "Cielo (azul), suelo (naranja), lejanía (violeta), cosas (rosa) y la línea del horizonte.",
              "image": _save(marks_image(painted, scene), folder, f"steps/{prefix}read.jpg", 1024), "strokes": 0}]
    if images[main_seq]["removed"]:
        intro.insert(0, {"title": "Fondo sin el personaje", "detail": "Saqué al protagonista y continué el fondo por detrás.",
                         "image": _save(_img(rgb), folder, f"steps/{prefix}clean.jpg", 1024), "strokes": 0})
    data["steps"] = intro + data["steps"]
    sections = [{"key": f"{prefix}recon", "title": "Tu escenario, rehecho desde cero",
                 "image": _save(_img(painted), folder, f"{prefix}recon.png"), "compare": f"{prefix}original.png", "metrics": rec.metrics, **data}]

    # ---------------- modelo 3D por planos
    tick(0.43, "Armando la escena en 3D…")
    glb = f"{prefix}scene.glb"
    info = export_scene(scene, scene["layers"], folder / glb)
    loop_w = min(640, w)
    loop_size = (loop_w, max(2, round(h * loop_w / w)))
    turn_frames = []
    for i in range(24):
        t = i / 24
        cam = Camera(yaw=9 * math.sin(2 * math.pi * t), pitch=-2.5 * math.cos(2 * math.pi * t), zoom=1.08)
        turn_frames.append(_img(render(scene, cam, size=loop_size)[0]))
        tick(0.43 + 0.07 * t, "Girando alrededor de la escena…")
    moving = animate.save(turn_frames, folder, f"{prefix}parallax") if features.check("webp") else _save_gif(turn_frames, folder, f"{prefix}parallax")
    q_view = render(scene, Camera(zoom=1.0))[1]
    side_view = render(scene, Camera(yaw=34, pitch=-18, zoom=0.62), outline=True, resample=Image.BICUBIC)[0]
    steps = [
        {"title": "Mapa de profundidad", "detail": "Blanco es cerca y negro es lejos: el suelo se acerca hacia abajo y cada cosa queda a la distancia de su base.",
         "image": _save(depth_image(q_view), folder, f"steps/{prefix}depth.jpg", 1024), "strokes": 0},
        {"title": "Planos", "detail": "La escena separada: lo que cada cosa tapaba se completó.",
         "image": _save(layers_sheet(scene), folder, f"steps/{prefix}layers.jpg", 1400), "strokes": 0},
        {"title": "La escena 3D vista de costado", "detail": f"{info['layers']} planos y {info['triangles']} triángulos: es el archivo GLB para Blender o Godot.",
         "image": _save(_img(side_view), folder, f"steps/{prefix}side.jpg", 1024), "strokes": 0},
    ]
    sections.append({"key": f"{prefix}model", "title": "El escenario en 3D", "image": moving.get("webp") or moving.get("gif"), "model": glb,
                     "kind": "scene", "triangles": info["triangles"], "steps": steps})

    # ---------------- otra vista, otra hora, otro clima
    tick(0.52, "Cambiando la cámara, la hora y el clima…")
    var = choose_variation(order, rgb, sky, turn, others)
    night = var["time"] == "noche"
    direction = 1 if turn % 2 == 0 else -1
    dark_source = current_moment(rgb, sky) == "noche"
    pose_steps = []
    layers = scene["layers"]
    if var["light"]:
        source = light_stats(painted)
        layers = [Layer(l.name, l.role, transfer_light(l.rgb, var["light"]["light"], source), l.a, l.offset, l.q) for l in layers]
    elif var["time"]:
        layers = [Layer(l.name, l.role, grade_layer(l, var["time"], scene, dark_source=dark_source), l.a, l.offset, l.q) for l in layers]
    flat = render(scene, Camera(), layers=layers)[0]
    if var["light"]:
        pose_steps.append({"title": f"Luz de tu imagen {var['light']['seq']}", "detail": "Le puse a la escena los colores y el contraste de esa imagen.",
                           "image": _save(_img(flat), folder, f"steps/{prefix}light.jpg", 1024), "strokes": 0})
    elif var["time"]:
        pose_steps.append({"title": f"Hora: {TIMES[var['time']]}", "detail": "Cambio de cielo, luz, sombras y brillos, capa por capa.",
                           "image": _save(_img(flat), folder, f"steps/{prefix}time.jpg", 1024), "strokes": 0})
    light = flat[int(min(h - 1, horizon)):].reshape(-1, 3).mean(0) if horizon < h - 1 else flat.reshape(-1, 3).mean(0)
    moved_scene = dict(scene, layers=layers)
    cam = Camera(tx=0.2 * direction, ty=0.04, tz=0.32, yaw=-5.0 * direction, zoom=1.1)
    place_x = screen_x(scene, cam, 0.45 if direction > 0 else 0.58, 0.45)
    if body is not None:
        action = order.get("pose") if order.get("pose") in poses.POSES else "saludar"
        pose_deg = poses.POSES.get(action) or poses.action_pose(action, 0.2)
        who, ground = character_layer(moved_scene, body, pose_deg, order.get("expression") or "feliz", x=place_x, light=light)
        if who is not None:
            layers = with_character(moved_scene, layers, who, ground)
            pose_steps.append({"title": "Tu personaje entra en la escena", "detail": "Parado en el piso, con su sombra y la luz del lugar.",
                               "image": _save(_img(render(scene, Camera(), layers=layers)[0]), folder, f"steps/{prefix}char.jpg", 1024), "strokes": 0})
    final, q_moved, sky_moved = render(scene, cam, layers=layers, resample=Image.BICUBIC)
    pose_steps.append({"title": "Otra posición de cámara", "detail": "La cámara se corre, se acerca y gira: lo cercano se mueve más que lo lejano.",
                       "image": _save(_img(final), folder, f"steps/{prefix}camera.jpg", 1024), "strokes": 0})
    if var["weather"] != "despejado":
        hz = float(_project(cam, np.stack([_unproject((w - 1) / 2, horizon + 1, depth_of(0.0), w, h)]), w, h)[0, 1])
        final = weather_fx(final, q_moved, sky_moved, var["weather"], hz, 0.2, night=night)
        pose_steps.append({"title": f"Clima: {var['weather']}", "detail": "Partículas, reflejos o niebla según la distancia de cada cosa.",
                           "image": _save(_img(final), folder, f"steps/{prefix}weather.jpg", 1024), "strokes": 0})
    lower = {"exhaustiva": "normal", "normal": "rapida", "rapida": "rapida"}[quality]
    rec2 = recon_mod.reconstruct(final, None, quality=lower, budget=(budget * 0.6 if budget else None), seed=seed + 11,
                                 progress=prog(0.56, 0.8, "Pintando la vista nueva"), check=check)
    data2 = _save_reconstruction(rec2, folder, f"{prefix}pose")
    data2["steps"] = pose_steps + data2["steps"]
    sections.append({"key": f"{prefix}pose", "title": f"Otra vista ({var['label']})", "image": _save(_img(rec2.result), folder, f"{prefix}pose.png"),
                     "metrics": rec2.metrics, "variation": {"time": var["time"], "weather": var["weather"], "label": var["label"]}, **data2})

    # ---------------- animación
    weather_name = var["weather"]
    moment = var["time"]
    base = scene["layers"]
    if var["light"]:
        source = light_stats(painted)
        base = [Layer(l.name, l.role, transfer_light(l.rgb, var["light"]["light"], source), l.a, l.offset, l.q) for l in base]
    elif moment:
        base = [Layer(l.name, l.role, grade_layer(l, moment, scene, dark_source=dark_source), l.a, l.offset, l.q) for l in base]
    action = order.get("action") if order.get("action") in ("saltar", "saludar", "festejar", "atacar", "bailar", "caminar", "correr") else "saludar"
    anim_scene = dict(scene, layers=base)
    frames = []
    n_frames = 30
    drift = w * 0.02
    for i in range(n_frames):
        t = i / n_frames
        layers_t = [Layer(l.name, l.role, l.rgb, l.a, (l.offset[0] + drift * math.sin(2 * math.pi * t), l.offset[1]), l.q) if l.role == "sky" else l
                    for l in base]
        if body is not None:
            who, ground = character_layer(anim_scene, body, poses.action_pose(action, (t * 2) % 1.0), "feliz",
                                          x=screen_x(scene, Camera(zoom=1.09), 0.45 if direction > 0 else 0.58, 0.45), light=light)
            if who is not None:
                layers_t = with_character(anim_scene, layers_t, who, ground)
        cam = Camera(tx=0.16 * math.sin(2 * math.pi * t) * direction, tz=0.12 * (1 - math.cos(2 * math.pi * t)),
                     yaw=-2.5 * math.sin(2 * math.pi * t) * direction, zoom=1.09)
        img, q_f, sky_f = render(scene, cam, layers=layers_t, size=loop_size)
        img = flicker(img, sky_f, t)
        if weather_name != "despejado":
            hz = float(_project(cam, np.stack([_unproject((w - 1) / 2, horizon + 1, depth_of(0.0), w, h)]), w, h)[0, 1]) * loop_size[1] / h
            img = weather_fx(img, q_f, sky_f, weather_name, hz, t, night=moment == "noche")
        frames.append(_img(img))
        tick(0.81 + 0.17 * t, "Animando el escenario…")
    anim = animate.save(frames, folder, f"{prefix}anim") if features.check("webp") else _save_gif(frames, folder, f"{prefix}anim")
    what = "cámara en movimiento" + (f", {WEATHERS.get(weather_name, weather_name)}" if weather_name != "despejado" else "") + \
        (", tu personaje" if body is not None else "")
    keys = [{"title": "Qué se mueve", "detail": "La cámara (con paralaje real), las nubes, las luces que titilan, el clima y, si está, tu personaje.",
             "image": _save(animate.filmstrip(frames), folder, f"{prefix}anim_strip.jpg", 1600), "strokes": 0}]
    sections.append({"key": f"{prefix}anim", "title": f"Animación: {what}", "image": anim.get("webp") or anim.get("gif"), "gif": anim.get("gif"),
                     "frames_count": len(frames), "fps": anim["fps"], "steps": keys})

    style = style_mod.analyze([(v["rgb"], np.ones(v["rgb"].shape[:2], np.float32), None) for k, v in sorted(images.items(), key=lambda kv: kv[0] != main_seq)],
                              name=meta["name"], source=meta.get("source", ""))
    jsonio.write_json(folder / f"{prefix}style_capsule.json", style["capsule"])
    learned = {"refs": sorted(images), "main": main_seq, "lights": [{"seq": o["seq"], "light": o["light"]} for o in others],
               "style": {k: style[k] for k in ("mode", "components", "summary", "title", "tags", "palette", "proportions")}}
    return sections, learned, warnings


def train(lib: Library, cid: str, settings: dict | None = None, *, progress=None, check=None) -> dict:
    """Entrenamiento completo de un escenario (mismo formato de resultado que el de un personaje)."""
    s = dict(settings or {})
    quality = s.get("quality") or "exhaustiva"
    if quality not in recon_mod.QUALITY:
        raise CharacterError("la calidad es rapida, normal o exhaustiva")
    meta = lib.get(cid)
    order = dict(s.get("order") or {})
    t0 = time.time()
    rid, folder = lib.new_run(cid)
    turn = len(meta.get("runs", []))
    body = None
    who = s.get("character")
    if who:
        from .trainer import load_body

        body = load_body(lib, who, order, check=check)[0]
    sections, learned, warnings = build(lib, cid, folder, s, turn=turn, progress=progress, check=check, span=(0.0, 0.98), body=body)
    known = set(meta.get("learned", {}).get("refs", []))
    run = {"schema": 1, "engine": ENGINE, "id": rid, "character": cid, "name": meta["name"], "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "type": "environment", "quality": quality, "main": learned["main"], "refs": learned["refs"],
           "new_refs": sorted(set(learned["refs"]) - known), "learned_poses": 0, "views": {}, "style": learned["style"],
           "understood": order.get("understood", []), "warnings": warnings, "seconds": round(time.time() - t0, 1), "timings": {},
           "sections": sections}
    jsonio.write_json(folder / "run.json", run)

    def apply(m):
        m["learned"] = learned
        m["runs"].append({"id": rid, "engine": ENGINE, "created": run["created"], "quality": quality, "type": "environment",
                          "pct": sections[0].get("metrics", {}).get("pct")})
        del m["runs"][:-30]

    lib.modify(cid, apply)
    if progress:
        progress(1.0, "Listo")
    return run
