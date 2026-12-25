"""Rehace una imagen DESDE CERO con pinceladas, por etapas (boceto, colores base, volumen, detalles, corrección fina) y guarda el procedimiento.

La «referencia» solo se mira para decidir cada pincelada (como quien copia un cuadro): el resultado es exactamente la suma de sus pinceladas."""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage as ndi

from ..artistic import brush as B
from ..artistic.painter import PainterDNA, paint_image
from ..vision import color
from . import rig


class RecordingCanvas(B.Canvas):
    """Lienzo que anota cada pincelada y saca fotos intermedias para la línea de tiempo (se quedan ~`frames` repartidas)."""

    def __init__(self, *a, frames=72, **k):
        super().__init__(*a, **k)
        self.log: list = []                  # (etapa, Stroke)
        self.frames: list = []
        self.frame_at: list = []             # cuántas pinceladas había en cada foto
        self.every, self.max_frames, self.count, self.stage = 8, frames, 0, 0

    def paint(self, s, record=True):
        box = super().paint(s, record=False)
        self.note(s)
        return box

    def note(self, s):
        """Anota una pincelada ya pintada (y saca foto cada tanto)."""
        self.log.append((self.stage, s))
        self.count += 1
        if self.count % self.every == 0:
            self.snap()

    def snap(self):
        self.frames.append((np.clip(self.img, 0, 1) * 255 + 0.5).astype(np.uint8))
        self.frame_at.append(self.count)
        if len(self.frames) >= 2 * self.max_frames:
            self.frames, self.frame_at = self.frames[1::2], self.frame_at[1::2]
            self.every *= 2


@dataclass
class Step:
    title: str
    detail: str
    image: np.ndarray                        # uint8 HxWx3
    strokes: int


@dataclass
class Reconstruction:
    result: np.ndarray                       # float32 HxWx3
    steps: list
    strokes: list                            # (etapa, Stroke)
    frames: list
    metrics: dict
    seconds: float
    frame_at: list = field(default_factory=list)


# punta limpia: bordes apenas suaves (mejor SSIM que la punta dura en las pruebas)
CLEAN = {"name": "limpio", "hardness": 0.45, "taper_in": 0.08, "taper_out": 0.15, "taper_min": 0.5}

QUALITY = {"rapida": {"budget": 25.0, "target": 2.5, "rounds": 1}, "normal": {"budget": 75.0, "target": 1.0, "rounds": 4},
           "exhaustiva": {"budget": 240.0, "target": 0.6, "rounds": 9}}


def _ssim_map(a: np.ndarray, b: np.ndarray, sigma=1.5) -> np.ndarray:
    x, y = color.rgb_to_oklab(a)[..., 0], color.rgb_to_oklab(b)[..., 0]
    c1, c2 = 0.01 ** 2, 0.03 ** 2
    g = lambda z: ndi.gaussian_filter(z, sigma, truncate=3.5)  # noqa: E731
    mx, my = g(x), g(y)
    sxx, syy, sxy = g(x * x) - mx * mx, g(y * y) - my * my, g(x * y) - mx * my
    return ((2 * mx * my + c1) * (2 * sxy + c2)) / ((mx * mx + my * my + c1) * (sxx + syy + c2))


def similarity(a: np.ndarray, b: np.ndarray, region: np.ndarray | None = None) -> dict:
    """Parecido entre dos imágenes (en la zona `region` si se da): ΔE medio, % de píxeles casi iguales (ΔE<5) y SSIM."""
    d = 100 * np.linalg.norm(color.rgb_to_oklab(a) - color.rgb_to_oklab(b), axis=-1)
    ss = _ssim_map(a, b)
    if region is not None and region.any():
        d, ss = d[region], ss[region]
    return {"delta_e": round(float(d.mean()), 3), "pct_close": round(float((d < 5.0).mean() * 100), 2), "ssim": round(float(ss.mean()), 4)}


def _block_in(cv: "RecordingCanvas", target: np.ndarray, side: int):
    """Cubre todo el lienzo con pasadas anchas y cortas, cada una del color promedio de lo que tapa."""
    h, w = target.shape[:2]
    cell = max(6, int(side * 0.035))
    r = np.random.default_rng(9)
    smooth = np.stack([ndi.uniform_filter(target[..., c], cell) for c in range(3)], -1)
    for y in np.arange(cell * 0.4, h + cell * 0.5, cell * 0.7):
        for x in np.arange(-cell * 0.3, w + cell * 0.5, cell * 1.15):
            yy, xx = int(np.clip(y, 0, h - 1)), int(np.clip(x + cell * 0.6, 0, w - 1))
            tilt = float(r.normal(0, cell * 0.08))
            cv.paint(B.Stroke(pts=[(float(x) - cell * 0.2, float(y) - tilt), (float(x) + cell * 1.45, float(y) + tilt)], w0=cell * 1.15,
                              w1=cell * 1.15, color=tuple(float(v) for v in smooth[yy, xx]), alpha=1.0, brush="round_hard", seed=int(x + 7 * y)))


def _sketch(cv: B.Canvas, joints: dict | None, mask: np.ndarray, side: int):
    """Líneas de construcción en lápiz celeste: eje, huesos, círculos en las articulaciones y silueta."""
    pencil = (0.45, 0.62, 0.85)
    r = np.random.default_rng(5)

    def line(a, b, w):
        mid = ((a[0] + b[0]) / 2 + r.normal(0, side * 0.004), (a[1] + b[1]) / 2 + r.normal(0, side * 0.004))
        cv.paint(B.Stroke(pts=[tuple(a), mid, tuple(b)], w0=w, w1=w, color=pencil, alpha=0.8, brush="pencil", seed=int(r.integers(1 << 30))))

    def circle(c, rad, w):
        pts = [(c[0] + rad * math.cos(t), c[1] + rad * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 9)]
        for i in range(8):
            line(pts[i], pts[i + 1], w)

    w = max(1.2, side * 0.004)
    if joints:
        for a, b in rig.BONES.values():
            line(joints[a], joints[b], w)
        head_c = ((joints["head_top"][0] + joints["neck"][0]) / 2, (joints["head_top"][1] + joints["neck"][1]) / 2)
        circle(head_c, max(4.0, math.dist(joints["head_top"], joints["neck"]) / 2), w)
        for name, p in joints.items():
            if name not in ("head_top", "neck"):
                circle(p, side * 0.009, w * 0.8)
    from ..artistic.lineart import ink_strokes

    for st in ink_strokes(mask > 0.5, thickness_px=max(1.0, side * 0.003), color=pencil, seed=3):
        st.brush, st.alpha = "pencil", 0.75
        cv.paint(st)


def _dna(n_layers, rmax, rmin, *, brush=None, threshold=2.0, seed=0, max_len=6.0, alpha=1.0, under=None):
    return PainterDNA(brush=brush or CLEAN, n_layers=n_layers, radius_max=rmax, radius_min=rmin, threshold=threshold, threshold_fine=0.6,
                      underpaint_brush=under, jitter_color=0.0, jitter_angle=0.04, jitter_width=0.05, alpha=alpha, alpha_fine=alpha,
                      max_len=max_len, curvature=0.85, edge_tol=9.0, width_ratio=1.0, f_sigma=0.35, seed=seed)


def _fine_correction(cv: "RecordingCanvas", target: np.ndarray, region: np.ndarray, radius: float, thr: float, seed: int, limit: int, deadline: float):
    """Retoques chicos con el color exacto donde la diferencia supera `thr` (ΔE): trazos cortos siguiendo el borde, pintados en tandas
    de puntas que no se pisan (mucho más rápido que de a uno). Cada uno queda anotado como pincelada."""
    if time.time() > deadline:
        return 0
    tl = color.rgb_to_oklab(target)
    diff = 100 * np.linalg.norm(color.rgb_to_oklab(np.clip(cv.img, 0, 1)) - tl, axis=-1)
    diff = np.where(region, diff, 0).astype(np.float32)
    h, w = diff.shape
    b = max(1, int(round(radius * 1.3)))
    H, W = -(-h // b) * b, -(-w // b) * b
    pad = np.zeros((H, W), np.float32)
    pad[:h, :w] = diff
    blocks = pad.reshape(H // b, b, W // b, b).transpose(0, 2, 1, 3).reshape(H // b, W // b, b * b)
    best = blocks.argmax(-1)
    err = np.take_along_axis(blocks, best[..., None], -1)[..., 0]
    bi, bj = np.nonzero(err > thr)
    if not len(bi):
        return 0
    order = np.argsort(-err[bi, bj])[:limit]
    bi, bj = bi[order], bj[order]
    oy, ox = np.divmod(best[bi, bj], b)
    y = np.minimum(bi * b + oy, h - 1)
    x = np.minimum(bj * b + ox, w - 1)
    gy, gx = np.gradient(ndi.gaussian_filter(tl[..., 0], 0.8))
    ex, ey = -gy[y, x], gx[y, x]                                  # a lo largo del borde
    norm = np.hypot(ex, ey)
    r = np.random.default_rng(seed)
    ang = r.random(len(y)) * math.pi
    flat = norm < 1e-4
    ex = np.where(flat, np.cos(ang), ex / np.maximum(norm, 1e-9)).astype(np.float32)
    ey = np.where(flat, np.sin(ang), ey / np.maximum(norm, 1e-9)).astype(np.float32)
    half, length = radius * 0.85, radius * 0.8
    soft = 0.5 + 0.05 * max(half, 1.0) * 0.9
    k = int(math.ceil(half + length / 2 + 1))
    dy, dx = np.mgrid[-k:k + 1, -k:k + 1]
    dy, dx = dy.ravel(), dx.ravel()
    cx, cy = (x + 0.5).astype(np.float32), (y + 0.5).astype(np.float32)
    colors = target[y, x].astype(np.float32)
    clip = cv.clip
    reach = half + length / 2 + 0.6
    spacing = max(1, int(math.ceil((2 * reach) / b)))
    cls = (bi % spacing) * spacing + (bj % spacing)               # los de la misma tanda no se tocan
    done = 0
    for c in np.unique(cls):
        sel = np.nonzero(cls == c)[0]
        px = x[sel][:, None] + dx[None]
        py = y[sel][:, None] + dy[None]
        rx = px + 0.5 - cx[sel][:, None]
        ry = py + 0.5 - cy[sel][:, None]
        t = np.clip(rx * ex[sel][:, None] + ry * ey[sel][:, None], -length / 2, length / 2)
        d = np.hypot(rx - t * ex[sel][:, None], ry - t * ey[sel][:, None])
        cov = np.clip((half - d) / soft + 0.5, 0, 1)
        inside = (px >= 0) & (px < w) & (py >= 0) & (py < h) & (cov > 0.001)
        di, ki = np.nonzero(inside)
        yy, xx = py[di, ki], px[di, ki]
        a = cov[di, ki].astype(np.float32)
        if clip is not None:
            a = a * clip[yy, xx]
        a = a[:, None]
        cv.img[yy, xx] = cv.img[yy, xx] * (1 - a) + colors[sel][di] * a
        cv.cover[yy, xx] += (1 - cv.cover[yy, xx]) * a[:, 0]
        for n in sel.tolist():
            p0 = (float(cx[n] - ex[n] * length / 2), float(cy[n] - ey[n] * length / 2))
            p1 = (float(cx[n] + ex[n] * length / 2), float(cy[n] + ey[n] * length / 2))
            cv.note(B.Stroke(pts=[p0, p1], w0=radius * 1.7, w1=radius * 1.7, color=tuple(float(v) for v in colors[n]), alpha=1.0,
                             brush="round_hard", seed=n))
        done += len(sel)
        if time.time() > deadline:
            break
    return done


def _clean_background(cv: "RecordingCanvas", target: np.ndarray, fg: np.ndarray, side: int, thr: float = 0.6) -> None:
    """Limpia el fondo liso: donde quedó una mancha tenue (ΔE > thr) va una pasada del color exacto, sin tocar al personaje. Solo donde todo lo que la
    pasada puede cubrir es de un mismo color: sobre un degradado (una sombra, un cielo) una pasada pareja deja franjas."""
    h, w = target.shape[:2]
    cell = max(6, int(side * 0.018))
    lum = color.rgb_to_oklab(target)[..., 0]
    var = ndi.uniform_filter(lum * lum, 9) - ndi.uniform_filter(lum, 9) ** 2
    zone = ~ndi.binary_dilation(fg, iterations=max(2, int(side * 0.006))) & (var < 0.012 ** 2)
    diff = 100 * np.linalg.norm(color.rgb_to_oklab(np.clip(cv.img, 0, 1)) - color.rgb_to_oklab(target), axis=-1)
    dirty = zone & (diff > thr)
    if not dirty.any():
        return
    keep = cv.clip
    cv.clip = ndi.gaussian_filter(zone.astype(np.float32), 0.8) * zone
    for y0 in range(0, h, cell):
        for x0 in range(0, w, cell):
            if not dirty[y0:y0 + cell, x0:x0 + cell].any():
                continue
            reach = (slice(max(0, y0 - cell // 2), y0 + cell * 3 // 2), slice(max(0, x0 - cell), x0 + cell * 2))   # hasta donde llega la pasada
            here = target[reach][zone[reach]]
            if not len(here) or float((here.max(axis=0) - here.min(axis=0)).max()) > 2.5 / 255:
                continue                                        # degradado o borde: ahí mandan los retoques punto por punto
            col = tuple(float(v) for v in np.median(here, axis=0))
            y = y0 + cell / 2
            cv.paint(B.Stroke(pts=[(x0 - cell * 0.2, y), (x0 + cell * 1.2, y)], w0=cell * 1.6, w1=cell * 1.6, color=col, alpha=1.0,
                              brush="round_hard", seed=y0 * 7 + x0))
    cv.clip = keep


def reconstruct(target: np.ndarray, mask: np.ndarray | None = None, *, joints: dict | None = None, quality: str = "normal",
                budget: float | None = None, seed: int = 0, progress=None, check=None, frames: int = 72, layer: dict | None = None) -> Reconstruction:
    """target float32 HxWx3; mask: silueta del protagonista (si falta, se pinta todo como una sola zona).
    layer: {"rgb", "alpha", "title", "detail"} una capa ya hecha (p. ej. el render 3D) que se apoya sobre el fondo y después se retoca."""
    q = QUALITY[quality]
    budget = budget or q["budget"]
    t0 = time.time()
    target = np.clip(np.asarray(target, np.float32), 0, 1)
    h, w = target.shape[:2]
    side = max(h, w)
    fg = np.ones((h, w), bool) if mask is None else mask > 0.5
    soft = np.ones((h, w), np.float32) if mask is None else np.clip(mask, 0, 1).astype(np.float32)
    cv = RecordingCanvas(w, h, (1.0, 1.0, 1.0), seed=seed, frames=frames)
    cv.snap()
    steps: list[Step] = []
    weights = {"fondo": 0.08, "base": 0.1, "volumen": 0.22, "detalle": 0.25, "fino": 0.35}
    done = 0.0

    def tick(label, frac):
        if check:
            check()
        if progress:
            progress(min(0.99, frac), label)

    def add_step(title, detail, n0):
        cv.snap()
        steps.append(Step(title, detail, (np.clip(cv.img, 0, 1) * 255 + 0.5).astype(np.uint8), cv.count - n0))

    add_step("Papel en blanco", f"Lienzo de {w}×{h}: a partir de acá, solo pinceladas.", 0)
    has_bg = mask is not None and (~fg).mean() > 0.02
    bg_flat = has_bg and float(np.std(target[~fg], axis=0).mean()) < 0.015
    if has_bg:
        n0 = cv.count
        cv.stage = 1
        tick("fondo", 0.02)
        bgm = ndi.binary_dilation(~fg, iterations=1)
        # como un pintor: primero una aguada pareja del color del fondo (pasadas anchas) y recién encima los detalles
        outside = ~ndi.binary_dilation(fg, iterations=3)
        col = np.median(target[outside if outside.any() else ~fg], axis=0)
        for k, y in enumerate(np.arange(0, h + side * 0.04, side * 0.055)):
            cv.paint(B.Stroke(pts=[(-side * 0.12, y), (w + side * 0.12, y + side * 0.004)], w0=side * 0.085, w1=side * 0.085,
                              color=tuple(float(v) for v in col), alpha=1.0, brush="round_hard", seed=k))
        if not bg_flat:
            paint_image(target, _dna(4, 0.07, 0.006, threshold=2.0, seed=seed, under="round_hard"), mask=bgm, canvas=cv,
                        time_budget=budget * weights["fondo"] * 2)
            _fine_correction(cv, target, ~fg, max(1.2, side * 0.0022), 2.5, seed + 1, 40000, time.time() + budget * weights["fondo"])
        cv.clip = None
        add_step("Fondo", "Una aguada del color del fondo y encima sus detalles." if not bg_flat else "Fondo liso: pasadas anchas de un solo color.", n0)
    elif mask is None and not layer:
        n0 = cv.count
        cv.stage = 1
        tick("mancha inicial", 0.02)
        _block_in(cv, target, side)
        add_step("Mancha inicial", "Pasadas anchas con el color de cada zona, como se empieza un cuadro.", n0)
    done += weights["fondo"]
    if joints and not layer:
        n0 = cv.count
        cv.stage = 2
        cv.clip = None
        tick("boceto", done)
        _sketch(cv, joints, soft, side)
        add_step("Boceto de construcción", "Ejes, articulaciones, círculo de la cabeza y silueta, como hace un dibujante antes de pintar.", n0)
    if layer:
        a = np.clip(layer["alpha"], 0, 1)[..., None]
        cv.img[:] = cv.img * (1 - a) + layer["rgb"] * a
        cv.cover[:] = np.maximum(cv.cover, a[..., 0])
        add_step(layer["title"], layer["detail"], cv.count)
        done += weights["base"] + weights["volumen"]
    else:
        # colores base: bloques planos grandes
        n0 = cv.count
        cv.stage = 3
        tick("colores base", done)
        paint_image(target, _dna(2, 0.06, 0.022, brush="round_hard", threshold=1.0, seed=seed + 2, max_len=9.0, under="round_hard"),
                    mask=soft if mask is not None else None, canvas=cv, time_budget=budget * weights["base"])
        add_step("Colores base", "Manchas grandes que fijan cada zona de color.", n0)
        done += weights["base"]
        n0 = cv.count
        cv.stage = 4
        tick("volumen y sombras", done)
        paint_image(target, _dna(3, 0.018, 0.007, threshold=2.0, seed=seed + 3), mask=soft if mask is not None else None, canvas=cv,
                    time_budget=budget * weights["volumen"])
        add_step("Volumen y sombras", "Pinceles medianos: luces, sombras y transiciones.", n0)
        done += weights["volumen"]
    n0 = cv.count
    cv.stage = 5
    tick("detalles", done)
    paint_image(target, _dna(2, 0.0055, 0.0028, threshold=2.5, seed=seed + 4, max_len=5.0), mask=soft if mask is not None else None,
                canvas=cv, time_budget=budget * weights["detalle"])
    add_step("Detalles", "Ojos, bordes, costuras y brillos con pinceles finos.", n0)
    done += weights["detalle"]
    n0 = cv.count
    cv.stage = 6
    region = ndi.binary_dilation(fg, iterations=2 + int(side * 0.012)) if mask is not None else fg      # incluye los trazos del boceto
    deadline = t0 + budget * 1.15
    around = ~fg if (has_bg and not bg_flat) else (region & ~fg)
    passes = [(soft > 0.5, soft)] if mask is None else [(fg, soft), (around, 1.0 - soft)]
    if has_bg and not bg_flat:
        deadline = t0 + budget * 1.45
    sim = similarity(cv.img, target, region)
    for round_ in range(q["rounds"]):
        tick(f"corrección {round_ + 1}", done + weights["fino"] * round_ / q["rounds"])
        radius = max(0.55, side * 0.002 * (0.7 ** round_))
        thr = max(2.0, 6.0 * (0.75 ** round_))
        painted = 0
        for zone, clip in passes:
            cv.clip = None if mask is None else np.clip(clip, 0, 1)
            painted += _fine_correction(cv, target, zone, radius, thr, seed + 10 + round_, 60000, deadline)
        sim = similarity(cv.img, target, region)
        if painted == 0 or (sim["delta_e"] <= q["target"] and sim["pct_close"] >= 99.0) or time.time() > deadline:
            break
    cv.clip = None
    if has_bg:
        _clean_background(cv, target, fg, side)
        sim = similarity(cv.img, target, region)
    add_step("Corrección fina", f"Se compara con la referencia y se retoca punto por punto hasta {sim['pct_close']:.1f} % de píxeles casi idénticos.", n0)
    cv.snap()
    sim = similarity(cv.img, target, region)
    sim["pct"] = round(float(min(100.0, max(0.0, sim["ssim"] * 100))), 2)
    sim["region"] = "personaje" if mask is not None else "imagen"
    sim["full"] = similarity(cv.img, target)
    frames_out, at = cv.frames, cv.frame_at
    if len(frames_out) > frames:
        idx = np.linspace(0, len(frames_out) - 1, frames).round().astype(int)
        frames_out, at = [frames_out[i] for i in idx], [at[i] for i in idx]
    return Reconstruction(np.clip(cv.img, 0, 1).copy(), steps, cv.log, frames_out, sim, time.time() - t0, at)
