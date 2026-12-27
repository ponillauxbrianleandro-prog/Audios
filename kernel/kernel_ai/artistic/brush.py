"""Motor de pinceles de Kernel. Una pincelada es un objeto explícito (curva Bézier + anchos + color + pincel + semilla) que se
rasteriza de forma determinista con antialiasing, textura de cerdas, grano de papel y pintura que se acaba (dry brush).
No hay ningún modelo generativo: la imagen final es exactamente la suma de sus pinceladas y se puede inspeccionar, editar y exportar."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

import numpy as np

from ..core.rng import rng
from ..vision.imageio import to_pil


# ------------------------------------------------------------------------------------------ pinceles
@dataclass
class BrushSpec:
    name: str = "round"
    hardness: float = 0.85          # 0 = borde difuso, 1 = borde duro
    flat: float = 0.0               # 0 = punta redonda; 1 = plana (bordes laterales rectos, extremos cuadrados)
    bristle: float = 0.0            # intensidad de las vetas de cerdas (0..1)
    bristle_count: int = 14
    grain: float = 0.0              # cuánto muerde el grano del papel (0..1)
    dry: float = 0.0                # la pintura se acaba hacia el final de la pincelada (0..1)
    taper_in: float = 0.15          # fracción del largo con entrada afinada
    taper_out: float = 0.25         # idem salida
    taper_min: float = 0.25         # ancho relativo mínimo en las puntas
    mix: float = 0.0                # cuánto arrastra el color de debajo (mezcla húmeda)
    edge_noise: float = 0.0         # irregularidad del borde (0..1)
    flow: float = 1.0               # opacidad máxima


LIBRARY = {
    "round_hard": BrushSpec("round_hard", hardness=0.95, taper_in=0.08, taper_out=0.12, taper_min=0.5),
    "round_soft": BrushSpec("round_soft", hardness=0.35, taper_in=0.2, taper_out=0.3, taper_min=0.2, flow=0.9),
    "flat_bristle": BrushSpec("flat_bristle", hardness=0.9, flat=1.0, bristle=0.55, bristle_count=18, grain=0.2, dry=0.15,
                              taper_in=0.04, taper_out=0.12, taper_min=0.7, edge_noise=0.25),
    "oil_bristle": BrushSpec("oil_bristle", hardness=0.8, flat=0.6, bristle=0.6, bristle_count=22, grain=0.1, dry=0.1, mix=0.25,
                             taper_in=0.06, taper_out=0.15, taper_min=0.6, edge_noise=0.3),
    "dry_brush": BrushSpec("dry_brush", hardness=0.7, flat=0.5, bristle=0.8, bristle_count=26, grain=0.55, dry=0.6,
                           taper_in=0.05, taper_out=0.3, taper_min=0.5, edge_noise=0.4, flow=0.85),
    "ink_pen": BrushSpec("ink_pen", hardness=1.0, taper_in=0.12, taper_out=0.3, taper_min=0.1),
    "ink_line": BrushSpec("ink_line", hardness=1.0, taper_in=0.0, taper_out=0.0, taper_min=1.0),
    "pencil": BrushSpec("pencil", hardness=0.7, bristle=0.25, bristle_count=10, grain=0.7, dry=0.25, taper_in=0.1, taper_out=0.2, taper_min=0.4, edge_noise=0.25, flow=0.85),
    "marker": BrushSpec("marker", hardness=0.92, flat=0.4, taper_in=0.0, taper_out=0.0, taper_min=1.0, flow=0.8),
    "charcoal": BrushSpec("charcoal", hardness=0.55, grain=0.85, bristle=0.2, dry=0.35, taper_in=0.1, taper_out=0.25, taper_min=0.3, edge_noise=0.35),
    "airbrush": BrushSpec("airbrush", hardness=0.05, taper_in=0.0, taper_out=0.0, taper_min=1.0, flow=0.5),
    "gouache": BrushSpec("gouache", hardness=0.9, flat=0.3, bristle=0.15, grain=0.05, taper_in=0.05, taper_out=0.1, taper_min=0.7, edge_noise=0.1),
}


def brush(name_or_spec):
    if isinstance(name_or_spec, BrushSpec):
        return name_or_spec
    if isinstance(name_or_spec, dict):
        return BrushSpec(**name_or_spec)
    return LIBRARY[name_or_spec]


# ------------------------------------------------------------------------------------------ pinceladas
@dataclass
class Stroke:
    pts: list                       # 3 (cuadrática) o 4 (cúbica) puntos de control [(x, y), ...] en píxeles
    w0: float = 8.0                 # ancho en el inicio (px)
    w1: float = 8.0                 # ancho al final (px)
    color: tuple = (0.5, 0.5, 0.5)  # sRGB [0,1]
    alpha: float = 1.0
    brush: str | dict = "round_hard"
    seed: int = 0

    def __post_init__(self):
        # La pincelada «nace cuantizada» (0,01 px, 4 decimales de color): así guardar y volver a leer el JSON reproduce la imagen
        # EXACTA. Sin esto, el grano de cerdas/carbón (muy sensible a la geometría) cambiaría píxel a píxel al recargar un proyecto.
        self.pts = [(round(float(x), 2), round(float(y), 2)) for x, y in self.pts]
        self.w0, self.w1 = round(float(self.w0), 2), round(float(self.w1), 2)
        self.color = tuple(round(float(c), 4) for c in self.color)
        self.alpha = round(float(self.alpha), 3)
        self.seed = int(self.seed)

    def to_dict(self):
        d = asdict(self)
        d["pts"] = [[round(float(x), 2), round(float(y), 2)] for x, y in self.pts]
        d["color"] = [round(float(c), 4) for c in self.color]
        d["w0"], d["w1"], d["alpha"] = round(float(self.w0), 2), round(float(self.w1), 2), round(float(self.alpha), 3)
        return d

    @staticmethod
    def from_dict(d):
        return Stroke(pts=[tuple(p) for p in d["pts"]], w0=d["w0"], w1=d["w1"], color=tuple(d["color"]), alpha=d.get("alpha", 1.0),
                      brush=d.get("brush", "round_hard"), seed=d.get("seed", 0))


def _bezier(pts, n):
    p = np.asarray(pts, np.float64)
    t = np.linspace(0, 1, n)[:, None]
    if len(p) == 2:
        return p[0] * (1 - t) + p[1] * t
    if len(p) == 3:
        return (1 - t) ** 2 * p[0] + 2 * (1 - t) * t * p[1] + t ** 2 * p[2]
    return (1 - t) ** 3 * p[0] + 3 * (1 - t) ** 2 * t * p[1] + 3 * (1 - t) * t ** 2 * p[2] + t ** 3 * p[3]


def _smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a + 1e-9), 0, 1)
    return t * t * (3 - 2 * t)


def paper_texture(h, w, seed=0, scale=1.5):
    """Grano de papel determinista: ruido de valor multioctava en [0,1] (media ~0.5)."""
    r = rng(seed, "paper")
    out = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(4):
        cell = max(1.0, scale * (2 ** o))
        gh, gw = int(h / cell) + 3, int(w / cell) + 3
        g = r.random((gh, gw)).astype(np.float32)
        ys = (np.arange(h) / cell).astype(np.float32); xs = (np.arange(w) / cell).astype(np.float32)
        y0, x0 = ys.astype(int), xs.astype(int)
        fy, fx = (ys - y0)[:, None], (xs - x0)[None]
        fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
        v = (g[y0][:, x0] * (1 - fy) * (1 - fx) + g[y0][:, x0 + 1] * (1 - fy) * fx
             + g[y0 + 1][:, x0] * fy * (1 - fx) + g[y0 + 1][:, x0 + 1] * fy * fx)
        out += amp * v
        tot += amp
        amp *= 0.55
    return out / tot


class Canvas:
    """Lienzo RGB (float32, sRGB) con grano de papel compartido por todas las pinceladas."""

    def __init__(self, w, h, bg=(1.0, 1.0, 1.0), seed=0, paper_scale=1.5):
        self.w, self.h = int(w), int(h)
        self.img = np.empty((self.h, self.w, 3), np.float32)
        self.img[:] = np.asarray(bg, np.float32)
        self.cover = np.zeros((self.h, self.w), np.float32)   # cuánta pintura hay en cada píxel (0 = papel limpio)
        self.clip = None                                       # máscara opcional HxW: la pintura solo cae donde vale > 0
        self.seed = seed
        self._paper_scale = paper_scale
        self._paper = None
        self.strokes: list[Stroke] = []

    @property
    def paper(self):
        if self._paper is None:
            self._paper = paper_texture(self.h, self.w, self.seed, self._paper_scale)
        return self._paper

    def copy(self):
        c = Canvas(self.w, self.h, seed=self.seed, paper_scale=self._paper_scale)
        c.img = self.img.copy()
        c.cover = self.cover.copy()
        c.clip = self.clip
        c._paper = self._paper
        c.strokes = list(self.strokes)
        return c

    def image(self):
        return np.clip(self.img, 0, 1)

    def to_pil(self):
        return to_pil(self.img)

    # ---- pintar
    def paint(self, s: Stroke, record=True):
        box, cov, col = rasterize(s, self)
        if box is None:
            return None
        y0, y1, x0, x1 = box
        crop = self.img[y0:y1, x0:x1]
        a = cov[..., None]
        crop *= (1 - a)
        crop += col * a if col.ndim == 3 else np.asarray(col, np.float32) * a
        cv = self.cover[y0:y1, x0:x1]
        cv += (1 - cv) * cov
        if record:
            self.strokes.append(s)
        return box

    def paint_all(self, strokes):
        for s in strokes:
            self.paint(s)
        return self

    def preview(self, s: Stroke):
        """Resultado de pintar `s` SIN tocar el lienzo: (box, nuevo_recorte). Sirve para evaluar candidatas."""
        box, cov, col = rasterize(s, self)
        if box is None:
            return None, None
        y0, y1, x0, x1 = box
        a = cov[..., None]
        return box, self.img[y0:y1, x0:x1] * (1 - a) + (col * a if col.ndim == 3 else np.asarray(col, np.float32) * a)


def stroke_length(s: Stroke):
    p = _bezier(s.pts, 24)
    return float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())


def rasterize(s: Stroke, canvas: Canvas, max_pixels=250_000):
    """-> (box (y0,y1,x0,x1), cobertura float32 (h,w) en [0,1], color (3,) o (h,w,3)). box=None si no toca el lienzo."""
    b = brush(s.brush)
    L0 = stroke_length(s)
    wmax = max(s.w0, s.w1, 0.5)
    step = max(0.75, 0.35 * min(wmax, max(s.w0, s.w1)))
    n = int(np.clip(L0 / step, 6, 160))
    pts = _bezier(s.pts, n + 1)
    seg = np.diff(pts, axis=0)
    seglen = np.linalg.norm(seg, axis=1)
    arclen = np.r_[0.0, np.cumsum(seglen)]
    total = float(arclen[-1])
    t = arclen / total if total > 1e-6 else np.linspace(0, 1, len(pts))
    # perfil de ancho: lineal w0->w1 con entradas/salidas afinadas
    prof = np.ones_like(t)
    if b.taper_in > 0:
        prof = np.minimum(prof, b.taper_min + (1 - b.taper_min) * _smoothstep(0, b.taper_in, t))
    if b.taper_out > 0:
        prof = np.minimum(prof, b.taper_min + (1 - b.taper_min) * _smoothstep(0, b.taper_out, 1 - t))
    widths = (s.w0 + (s.w1 - s.w0) * t) * prof
    pad = wmax / 2 * (1 + 0.35 * b.edge_noise) + 2.0
    x0 = int(max(0, math.floor(pts[:, 0].min() - pad))); x1 = int(min(canvas.w, math.ceil(pts[:, 0].max() + pad)))
    y0 = int(max(0, math.floor(pts[:, 1].min() - pad))); y1 = int(min(canvas.h, math.ceil(pts[:, 1].max() + pad)))
    if x1 <= x0 or y1 <= y0:
        return None, None, None
    hh, ww = y1 - y0, x1 - x0
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    px = (xx + 0.5).ravel(); py = (yy + 0.5).ravel()
    A = pts[:-1].astype(np.float32); AB = seg.astype(np.float32)
    L2 = (AB ** 2).sum(1) + 1e-9
    M = len(px)
    S = len(A)
    chunk = max(1, max_pixels // max(S, 1))
    dmin = np.empty(M, np.float32); kk = np.empty(M, np.int32); ss = np.empty(M, np.float32); sg = np.empty(M, np.float32)
    for i in range(0, M, chunk):
        qx, qy = px[i:i + chunk, None], py[i:i + chunk, None]
        apx, apy = qx - A[None, :, 0], qy - A[None, :, 1]
        sp = np.clip((apx * AB[None, :, 0] + apy * AB[None, :, 1]) / L2[None], 0, 1)
        dx, dy = apx - sp * AB[None, :, 0], apy - sp * AB[None, :, 1]
        d2 = dx * dx + dy * dy
        k = d2.argmin(1)
        ar = np.arange(len(k))
        dmin[i:i + chunk] = np.sqrt(d2[ar, k]); kk[i:i + chunk] = k; ss[i:i + chunk] = sp[ar, k]
        cr = AB[k, 0] * apy[ar, k] - AB[k, 1] * apx[ar, k]
        sg[i:i + chunk] = np.sign(cr)
    wk = widths[kk] + ss * (widths[kk + 1] - widths[kk])
    tk = t[kk] + ss * (t[kk + 1] - t[kk])
    uk = arclen[kk] + ss * seglen[kk]
    half = wk / 2
    # borde con antialiasing + difuminado por dureza
    soft = 0.5 + (1 - b.hardness) * np.maximum(half, 1.0) * 0.9
    r = np.random.default_rng((int(s.seed) * 2654435761) & 0xFFFFFFFF)
    vlat = np.where(half > 1e-6, sg * dmin / np.maximum(half, 1e-6), 0.0)             # -1..1 a lo ancho
    if b.edge_noise > 0:                                                              # borde irregular a lo largo
        ph = r.random(2) * 40
        wob = (np.sin(uk / max(wmax, 2) * 1.7 + ph[0]) + 0.6 * np.sin(uk / max(wmax, 2) * 4.3 + ph[1])) * 0.5
        half = half * (1 + b.edge_noise * 0.28 * wob)
    deff = dmin
    if b.flat > 0:
        # Punta plana: en las tapas, la distancia efectiva pasa de «redonda» a «cuadrada» (max(lateral, half + longitudinal))
        at_start = (kk == 0) & (ss <= 0.0)
        at_end = (kk == S - 1) & (ss >= 1.0)
        tx0, ty0 = seg[0] / (seglen[0] + 1e-9)
        tx1, ty1 = seg[-1] / (seglen[-1] + 1e-9)
        vx, vy = px - pts[0, 0], py - pts[0, 1]
        dlong_s = -(vx * tx0 + vy * ty0); dlat_s = np.abs(vx * ty0 - vy * tx0)
        wx, wy = px - pts[-1, 0], py - pts[-1, 1]
        dlong_e = (wx * tx1 + wy * ty1); dlat_e = np.abs(wx * ty1 - wy * tx1)
        d_sq = np.where(at_start, np.maximum(dlat_s, half + dlong_s), np.where(at_end, np.maximum(dlat_e, half + dlong_e), dmin))
        deff = (1 - b.flat) * dmin + b.flat * d_sq
    cov = np.clip((half - deff) / soft + 0.5, 0, 1)
    # cerdas: vetas a lo largo de la pincelada
    mod = np.ones(M, np.float32)
    if b.bristle > 0:
        nb = max(4, int(b.bristle_count))
        bn = r.random(nb + 2).astype(np.float32)
        bn = 0.5 * bn + 0.5 * np.roll(bn, 1)
        pos = np.clip((vlat * 0.5 + 0.5), 0, 1) * (nb - 1)
        i0 = np.minimum(pos.astype(int), nb - 1); fr = pos - i0
        streak = bn[i0] * (1 - fr) + bn[i0 + 1] * fr
        drift = 0.85 + 0.3 * np.sin(uk / (3.0 * max(wmax, 2)) + r.random() * 6.28)
        mod *= (1 - b.bristle) + b.bristle * np.clip(streak * 1.6 * drift, 0, 1.2)
    if b.dry > 0:                                                                     # se acaba la pintura
        thr = b.dry * _smoothstep(0.15, 1.0, tk)
        n2 = _hash_noise(uk, vlat, wmax, int(s.seed))
        mod *= _smoothstep(thr - 0.08, thr + 0.18, n2) * (1 - 0.25 * thr) + 0.25 * thr * (1 - thr)
    if b.grain > 0:
        pg = canvas.paper[y0:y1, x0:x1].ravel()
        mod *= np.clip(1 - b.grain + b.grain * 2.2 * pg ** 1.2, 0, 1)
    a = cov * np.clip(mod, 0, 1) * (b.flow * s.alpha)
    a = a.reshape(hh, ww).astype(np.float32)
    if canvas.clip is not None:
        a *= canvas.clip[y0:y1, x0:x1]
    col = np.asarray(s.color, np.float32)
    if b.mix > 0:                                                                     # arrastre húmedo: solo de pintura ya depositada
        under = canvas.img[y0:y1, x0:x1]
        pc = canvas.cover[y0:y1, x0:x1]
        wa = (a * pc)[..., None]
        if wa.sum() > 1e-3:
            mean_under = (under * wa).sum((0, 1)) / wa.sum()
            amount = b.mix * float(np.clip(wa.sum() / (a.sum() + 1e-6), 0, 1))
            col = (col * (1 - amount) + mean_under * amount).astype(np.float32)
    return (y0, y1, x0, x1), a, col


def _hash_noise(u, v, scale, seed):
    """Ruido barato y determinista en (u,v) -> [0,1]; no necesita texturas."""
    k = max(scale * 0.35, 1.5)
    a = np.sin(u / k * 12.9898 + v * 78.233 + seed * 0.37) * 43758.5453
    b = np.sin(u / (k * 2.3) * 7.13 + v * 31.7 + seed * 1.13) * 24634.6345
    return 0.6 * (a - np.floor(a)) + 0.4 * (b - np.floor(b))


# ------------------------------------------------------------------------------------------ utilidades
def render(strokes, w, h, bg=(1, 1, 1), seed=0, paper_scale=1.5):
    c = Canvas(w, h, bg, seed=seed, paper_scale=paper_scale)
    for s in strokes:
        c.paint(s, record=False)
    return c.image()


def strokes_to_json(strokes):
    return [s.to_dict() for s in strokes]


def strokes_from_json(lst):
    return [Stroke.from_dict(d) for d in lst]


def to_svg(strokes, w, h, bg="#ffffff"):
    """Exporta a SVG vectorial (sin texturas de cerdas/grano): cada pincelada es un polígono con su perfil de ancho."""
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
           f'<rect width="{w}" height="{h}" fill="{bg}"/>']
    for s in strokes:
        b = brush(s.brush)
        n = int(np.clip(stroke_length(s) / 3, 6, 60))
        p = _bezier(s.pts, n + 1)
        tg = np.gradient(p, axis=0)
        nrm = np.stack([-tg[:, 1], tg[:, 0]], 1)
        nrm /= (np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-9)
        t = np.linspace(0, 1, n + 1)
        prof = np.ones_like(t)
        if b.taper_in > 0:
            prof = np.minimum(prof, b.taper_min + (1 - b.taper_min) * _smoothstep(0, b.taper_in, t))
        if b.taper_out > 0:
            prof = np.minimum(prof, b.taper_min + (1 - b.taper_min) * _smoothstep(0, b.taper_out, 1 - t))
        hw = ((s.w0 + (s.w1 - s.w0) * t) * prof / 2)[:, None]
        left, right = p + nrm * hw, p - nrm * hw
        poly = np.vstack([left, right[::-1]])
        d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in poly) + "Z"
        c = "#%02x%02x%02x" % tuple(int(round(v * 255)) for v in np.clip(s.color, 0, 1))
        out.append(f'<path d="{d}" fill="{c}" fill-opacity="{s.alpha * b.flow:.2f}"/>')
    out.append("</svg>")
    return "\n".join(out)
