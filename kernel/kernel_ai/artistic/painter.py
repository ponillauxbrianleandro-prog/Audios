"""Pintor experto de Kernel: pinta una imagen objetivo con pinceladas explícitas, de grueso a fino, siguiendo el flujo de bordes.
Basado en la idea clásica de pintura por capas con trazos curvos (Hertzmann, 1998), reescrito con campo de orientación por
tensor de estructura, trazado bidireccional, ajuste a Bézier cúbica, recorte por máscara y paleta/pincel configurables.
El resultado no es una imagen generada: es una lista de pinceladas (`Painting.strokes`) que se puede guardar, editar y animar."""
from __future__ import annotations

import math
import time
from dataclasses import asdict, dataclass, field

import numpy as np
from scipy import ndimage as ndi

from ..core.rng import rng
from ..vision import color
from . import brush as B


# ------------------------------------------------------------------------------------------ ADN de pincelada
@dataclass
class PainterDNA:
    """Parámetros que definen cómo pinta el pintor. Una cápsula de estilo guarda uno de estos (más paleta, contorno, etc.)."""
    brush: object = "oil_bristle"            # nombre del pincel o dict de BrushSpec; o lista [(nombre, peso)] para mezclar
    n_layers: int = 5
    radius_max: float = 0.055                # radio del pincel más grueso, como fracción del lado menor
    radius_min: float = 0.0035               # radio del pincel más fino
    f_sigma: float = 0.5                     # desenfoque de la referencia por capa = f_sigma * radio
    f_grid: float = 1.0                      # separación de la rejilla = f_grid * radio
    threshold: float = 4.0                   # ΔE (OKLab x100): solo se pinta donde el error de la celda supera esto (capa gruesa)
    threshold_fine: float = 0.45             # factor del umbral en la capa más fina (las capas finas corrigen errores chicos)
    underpaint_brush: object = "gouache"     # pincel sólido para la primera capa (el «bloqueo» de color); None = igual que los demás
    min_len: float = 2.0                     # largo mínimo de pincelada, en radios
    max_len: float = 7.0                     # largo máximo, en radios
    step: float = 0.55                       # paso de trazado en radios
    curvature: float = 0.75                  # 1 = sigue exactamente el flujo, 0 = recta
    width_ratio: float = 1.0                 # ancho = 2 * radio * width_ratio
    alpha: float = 0.95
    alpha_fine: float = 0.9                  # opacidad de la última capa (interpolada)
    jitter_color: float = 0.012              # variación aleatoria de color en OKLab
    jitter_angle: float = 0.12               # variación aleatoria de dirección (rad)
    jitter_width: float = 0.12
    orientation: str = "flow"                # flow = sigue bordes; fixed = ángulo fijo (hatching)
    fixed_angle: float = 0.6                 # rad, para dirección por defecto / fija
    edge_tol: float = 14.0                   # ΔE: la pincelada se corta si el color de la referencia se aleja tanto del suyo
    order: str = "random"                    # random | dark_first | light_first
    palette: list | None = None              # lista de OKLab (L,a,b): los colores se acercan a ella
    palette_strength: float = 0.0
    canvas_init: str = "mean"                # mean | bg
    seed: int = 0

    def to_dict(self):
        d = asdict(self)
        if isinstance(d["brush"], list):
            d["brush"] = [[n, float(w)] for n, w in d["brush"]]
        return d

    @staticmethod
    def from_dict(d):
        d = dict(d)
        fields = PainterDNA.__dataclass_fields__
        return PainterDNA(**{k: v for k, v in d.items() if k in fields})

    def radii(self, side):
        n = max(1, self.n_layers)
        if n == 1:
            return [self.radius_max * side]
        return [float(side * self.radius_max * (self.radius_min / self.radius_max) ** (i / (n - 1))) for i in range(n)]


@dataclass
class Painting:
    canvas: B.Canvas
    strokes: list
    dna: PainterDNA
    layers: list = field(default_factory=list)   # [{"radius","n_strokes","err_before","err_after"}]
    seconds: float = 0.0
    # estado del lienzo ANTES de la primera pincelada: con esto la lista de pinceladas reproduce la pintura exacta (time-lapse, re-render)
    base: object = field(default=None, repr=False)
    base_cover: object = field(default=None, repr=False)
    clip: object = field(default=None, repr=False)

    def image(self):
        return self.canvas.image()

    def replay(self, upto=None, strokes=None):
        """Vuelve a pintar desde cero con las primeras `upto` pinceladas (todas si None). Idéntico a image() con upto=None."""
        c = B.Canvas(self.canvas.w, self.canvas.h, seed=self.canvas.seed, paper_scale=self.canvas._paper_scale)
        c.img = self.base.copy()
        c.cover = self.base_cover.copy()
        c.clip = self.clip
        c._paper = self.canvas._paper
        sts = self.strokes if strokes is None else strokes
        for st in (sts if upto is None else sts[:upto]):
            c.paint(st, record=False)
        return c.image()


# ------------------------------------------------------------------------------------------ utilidades geométricas
def fit_cubic(poly):
    """Ajusta una Bézier cúbica (mínimos cuadrados, parametrización por cuerda) a una polilínea. -> 4 puntos de control."""
    P = np.asarray(poly, np.float64)
    n = len(P)
    if n == 1:
        return [tuple(P[0])] * 2
    if n == 2:
        return [tuple(P[0]), tuple(P[1])]
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    if d[-1] < 1e-6:
        return [tuple(P[0]), tuple(P[-1])]
    u = d / d[-1]
    if n == 3:
        c = 2 * P[1] - 0.5 * (P[0] + P[2])
        return [tuple(P[0]), tuple(c), tuple(P[2])]
    b0, b1, b2, b3 = (1 - u) ** 3, 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u ** 2, u ** 3
    A = np.array([[(b1 * b1).sum(), (b1 * b2).sum()], [(b1 * b2).sum(), (b2 * b2).sum()]])
    rhs = np.stack([P[:, 0] - b0 * P[0, 0] - b3 * P[-1, 0], P[:, 1] - b0 * P[0, 1] - b3 * P[-1, 1]], 1)
    r = np.array([(b1[:, None] * rhs).sum(0), (b2[:, None] * rhs).sum(0)])
    try:
        sol = np.linalg.solve(A + 1e-9 * np.eye(2), r)
    except np.linalg.LinAlgError:
        sol = np.array([P[0] + (P[-1] - P[0]) / 3, P[0] + 2 * (P[-1] - P[0]) / 3])
    return [tuple(P[0]), tuple(sol[0]), tuple(sol[1]), tuple(P[-1])]


def _flow_field(Lref, radius, default_angle, mode):
    """Campo de dirección de pincelada (vector unitario por píxel) a partir de la luminancia de la referencia."""
    h, w = Lref.shape
    if mode == "fixed":
        return np.full((h, w), math.cos(default_angle), np.float32), np.full((h, w), math.sin(default_angle), np.float32), np.zeros((h, w), np.float32)
    gy, gx = np.gradient(Lref)
    jxx, jyy, jxy = gx * gx, gy * gy, gx * gy
    s_near = max(1.2, 1.1 * radius)
    s_far = max(3.0, 4.0 * radius)
    Jxx = ndi.gaussian_filter(jxx, s_near) + 0.6 * ndi.gaussian_filter(jxx, s_far)
    Jyy = ndi.gaussian_filter(jyy, s_near) + 0.6 * ndi.gaussian_filter(jyy, s_far)
    Jxy = ndi.gaussian_filter(jxy, s_near) + 0.6 * ndi.gaussian_filter(jxy, s_far)
    phi = 0.5 * np.arctan2(2 * Jxy, Jxx - Jyy)              # dirección del gradiente dominante
    fx, fy = -np.sin(phi), np.cos(phi)                       # perpendicular = a lo largo del borde
    tr = Jxx + Jyy
    strength = np.sqrt(np.maximum((Jxx - Jyy) ** 2 + 4 * Jxy ** 2, 0)) / (tr + 1e-9) * (tr > 1e-7)
    # donde no hay estructura, usar la dirección por defecto
    wgt = np.clip(strength * 3, 0, 1) * (tr > 1e-7)
    fx = wgt * fx + (1 - wgt) * math.cos(default_angle)
    fy = wgt * fy + (1 - wgt) * math.sin(default_angle)
    nrm = np.sqrt(fx * fx + fy * fy) + 1e-9
    return (fx / nrm).astype(np.float32), (fy / nrm).astype(np.float32), strength.astype(np.float32)


def _bilin(arr, x, y):
    h, w = arr.shape[:2]
    x = min(max(x, 0.0), w - 1.001); y = min(max(y, 0.0), h - 1.001)
    x0, y0 = int(x), int(y)
    fx, fy = x - x0, y - y0
    return (arr[y0, x0] * (1 - fx) * (1 - fy) + arr[y0, x0 + 1] * fx * (1 - fy) + arr[y0 + 1, x0] * (1 - fx) * fy + arr[y0 + 1, x0 + 1] * fx * fy)


def _snap_palette(lab, pal, strength):
    d = ((pal - lab[None]) ** 2).sum(1)
    near = pal[int(d.argmin())]
    return lab * (1 - strength) + near * strength


# ------------------------------------------------------------------------------------------ pintor
def paint_image(target, dna: PainterDNA | None = None, *, mask=None, bg=(1.0, 1.0, 1.0), canvas=None, progress=None,
                max_strokes=None, time_budget=None) -> Painting:
    """Pinta `target` (HxWx3 float sRGB). `mask`: si se da, las pinceladas se recortan a esa silueta y solo se pinta dentro.
    `canvas`: continuar sobre un lienzo existente. `max_strokes`/`time_budget`: tope de pinceladas / segundos (paran en limpio)."""
    dna = dna or PainterDNA()
    t0 = time.time()
    target = np.asarray(target, np.float32)
    h, w = target.shape[:2]
    side = min(h, w)
    r = rng(dna.seed, "painter")
    cv = canvas or B.Canvas(w, h, bg, seed=dna.seed)
    m = None if mask is None else (np.asarray(mask, np.float32) > 0.5).astype(np.float32)
    if m is not None:
        cv.clip = ndi.gaussian_filter(m, 0.6)
    tgt_lab = color.rgb_to_oklab(target)
    if canvas is None and dna.canvas_init == "mean":
        region = m > 0.5 if m is not None and (m > 0.5).any() else np.ones((h, w), bool)
        cv.img[:] = color.oklab_to_rgb(tgt_lab[region].mean(0)) if m is None else cv.img
        if m is not None:
            inside = target[region].mean(0)
            cv.img[region] = inside
    pal = None if not dna.palette else np.asarray(dna.palette, np.float32)
    brushes = _brush_choices(dna.brush)
    base_img, base_cover = cv.img.copy(), cv.cover.copy()
    base_clip = None if cv.clip is None else cv.clip.copy()
    layers_info = []
    all_strokes = []
    total = 0
    for li, R in enumerate(dna.radii(side)):
        R = max(R, 0.8)
        sigma = max(0.0, dna.f_sigma * R)
        ref_lab = np.stack([ndi.gaussian_filter(tgt_lab[..., i], sigma) for i in range(3)], -1) if sigma > 0.3 else tgt_lab
        ref_rgb = color.oklab_to_rgb(ref_lab)
        cvl = color.rgb_to_oklab(cv.img)
        diff = 100 * np.linalg.norm(cvl - ref_lab, axis=-1)
        if m is not None:
            diff = diff * (m > 0.5)
        fx, fy, _ = _flow_field(ref_lab[..., 0], R, dna.fixed_angle, dna.orientation)
        g = max(2.0, dna.f_grid * R)
        ys = np.arange(g / 2, h, g); xs = np.arange(g / 2, w, g)
        cells = [(float(x), float(y)) for y in ys for x in xs]
        if dna.order == "random":
            r.shuffle(cells)
        else:
            lum = ref_lab[..., 0]
            cells.sort(key=lambda c: lum[min(h - 1, int(c[1])), min(w - 1, int(c[0]))], reverse=(dna.order == "light_first"))
        a_layer = dna.alpha + (dna.alpha_fine - dna.alpha) * (li / max(1, dna.n_layers - 1))
        err_before = float(diff.mean())
        thr = dna.threshold * (1 + (dna.threshold_fine - 1) * (li / max(1, dna.n_layers - 1)))
        layer_brushes = _brush_choices(dna.underpaint_brush) if (li == 0 and dna.underpaint_brush) else brushes
        n_layer = 0
        half = int(g / 2) + 1
        for (cx, cy) in cells:
            x_lo, x_hi = int(max(0, cx - half)), int(min(w, cx + half + 1))
            y_lo, y_hi = int(max(0, cy - half)), int(min(h, cy + half + 1))
            blk = diff[y_lo:y_hi, x_lo:x_hi]
            if blk.size == 0 or blk.mean() <= thr:
                continue
            k = int(blk.argmax())
            sy, sx = divmod(k, blk.shape[1])
            x0, y0 = float(x_lo + sx + 0.5), float(y_lo + sy + 0.5)
            st = _make_stroke(x0, y0, R, ref_lab, ref_rgb, cvl, fx, fy, dna, r, a_layer, layer_brushes, pal, m)
            if st is None:
                continue
            cv.paint(st)
            all_strokes.append(st)
            n_layer += 1
            total += 1
            if (max_strokes and total >= max_strokes) or (time_budget and time.time() - t0 > time_budget):
                break
        cvl2 = color.rgb_to_oklab(cv.img)
        d2 = 100 * np.linalg.norm(cvl2 - tgt_lab, axis=-1)
        layers_info.append({"radius": round(R, 2), "n_strokes": n_layer, "err_before": round(err_before, 3),
                            "err_after_vs_target": round(float((d2 * (m > 0.5) if m is not None else d2).mean()), 3)})
        if progress:
            progress(li + 1, dna.n_layers, total)
        if (max_strokes and total >= max_strokes) or (time_budget and time.time() - t0 > time_budget):
            break
    return Painting(cv, all_strokes, dna, layers_info, time.time() - t0, base_img, base_cover, base_clip)


def _brush_choices(b):
    if isinstance(b, list) and b and isinstance(b[0], (list, tuple)):
        names = [x[0] for x in b]
        w = np.array([float(x[1]) for x in b])
        return names, w / w.sum()
    return [b], np.array([1.0])


def _make_stroke(x0, y0, R, ref_lab, ref_rgb, cv_lab, fx, fy, dna, r, alpha, brushes, pal, mask):
    h, w = ref_lab.shape[:2]
    c_lab = ref_lab[int(y0), int(x0)].copy()
    if dna.jitter_color > 0:
        c_lab = c_lab + r.normal(0, dna.jitter_color, 3).astype(np.float32) * np.array([1.0, 0.6, 0.6], np.float32)
    if pal is not None and dna.palette_strength > 0:
        c_lab = _snap_palette(c_lab, pal, dna.palette_strength)
    c_rgb = color.oklab_to_rgb(c_lab)
    step = max(0.8, dna.step * R)
    max_steps = max(2, int(dna.max_len * R / step))
    min_steps = max(1, int(dna.min_len * R / step))
    ang_jit = r.normal(0, dna.jitter_angle) if dna.jitter_angle > 0 else 0.0

    def trace(sign0):
        pts = []
        x, y = x0, y0
        lx, ly = 0.0, 0.0
        for i in range(max_steps // 2 + 1):
            if not (0 <= x < w - 1 and 0 <= y < h - 1):
                break
            if mask is not None and mask[int(y), int(x)] < 0.5:
                break
            dx, dy = float(_bilin(fx, x, y)), float(_bilin(fy, x, y))
            if ang_jit:
                ca, sa = math.cos(ang_jit), math.sin(ang_jit)
                dx, dy = dx * ca - dy * sa, dx * sa + dy * ca
            if i == 0:
                dx, dy = dx * sign0, dy * sign0
            elif dx * lx + dy * ly < 0:
                dx, dy = -dx, -dy
            if i > 0:
                dx = dna.curvature * dx + (1 - dna.curvature) * lx
                dy = dna.curvature * dy + (1 - dna.curvature) * ly
            n = math.hypot(dx, dy) + 1e-9
            dx, dy = dx / n, dy / n
            x, y = x + step * dx, y + step * dy
            lx, ly = dx, dy
            if not (0 <= x < w - 1 and 0 <= y < h - 1):
                break
            rl = _bilin(ref_lab, x, y)
            # corte: el color de la referencia ya no se parece al de la pincelada, o el lienzo ya está mejor ahí
            if 100 * float(np.linalg.norm(rl - c_lab)) > dna.edge_tol:
                break
            if i >= 1 and 100 * float(np.linalg.norm(rl - _bilin(cv_lab, x, y))) < 0.6 * 100 * float(np.linalg.norm(rl - c_lab)) and i >= min_steps // 2:
                break
            pts.append((x, y))
        return pts

    fwd = trace(+1)
    bwd = trace(-1)
    poly = list(reversed(bwd)) + [(x0, y0)] + fwd
    if len(poly) < 2:
        poly = [(x0 - 0.5 * R, y0), (x0 + 0.5 * R, y0)] if dna.min_len > 0 else poly
    if len(poly) < 2:
        return None
    ctrl = fit_cubic(poly)
    wid = 2 * R * dna.width_ratio * (1 + r.normal(0, dna.jitter_width))
    wid = max(1.0, wid)
    bn = brushes[0][int(r.choice(len(brushes[0]), p=brushes[1]))]
    return B.Stroke(pts=ctrl, w0=wid, w1=wid * float(np.clip(1 - 0.15 * r.random(), 0.7, 1)), color=tuple(float(v) for v in c_rgb),
                    alpha=float(alpha), brush=bn, seed=int(r.integers(1 << 30)))
