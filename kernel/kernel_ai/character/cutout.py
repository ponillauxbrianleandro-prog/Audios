"""Recorte del protagonista. Si el archivo trae transparencia se usa tal cual; si no, se combinan U²-Netp (qué destaca) y el modelo de color del
fondo (bordes exactos en fondos lisos), y el borde se afina con un filtro guiado por la propia imagen. Siempre informa método y confianza."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage as ndi

from ..nn import models
from ..vision import color, segment


@dataclass
class Cut:
    mask: np.ndarray                    # float32 HxW en [0,1], borde suave
    method: str
    confidence: float
    kind: str = "character"             # «character» o «environment» (sugerencia; la persona puede cambiarlo)
    bg_uniformity: float = 0.0
    warnings: list = field(default_factory=list)


def guided_filter(guide: np.ndarray, p: np.ndarray, radius: int, eps: float = 1e-4) -> np.ndarray:
    """Filtro guiado en color (He, Sun y Tang): suaviza `p` respetando los bordes de `guide` (HxWx3)."""
    size = 2 * radius + 1
    box = lambda a: ndi.uniform_filter(a, size, mode="reflect")  # noqa: E731
    I = guide.astype(np.float32)
    mI = [box(I[..., c]) for c in range(3)]
    mp = box(p)
    cov_ip = [box(I[..., c] * p) - mI[c] * mp for c in range(3)]
    s = {}
    for i in range(3):
        for j in range(i, 3):
            s[i, j] = box(I[..., i] * I[..., j]) - mI[i] * mI[j] + (eps if i == j else 0.0)
    a, b, c, d, e, f = s[0, 0], s[0, 1], s[0, 2], s[1, 1], s[1, 2], s[2, 2]
    # inversa de la matriz simétrica 3x3 por adjunta
    A, B, C = d * f - e * e, c * e - b * f, b * e - c * d
    D, E, F = a * f - c * c, b * c - a * e, a * d - b * b
    det = a * A + b * B + c * C
    det = np.where(np.abs(det) < 1e-12, 1e-12, det)
    ax = (A * cov_ip[0] + B * cov_ip[1] + C * cov_ip[2]) / det
    ay = (B * cov_ip[0] + D * cov_ip[1] + E * cov_ip[2]) / det
    az = (C * cov_ip[0] + E * cov_ip[1] + F * cov_ip[2]) / det
    bb = mp - ax * mI[0] - ay * mI[1] - az * mI[2]
    return box(ax) * I[..., 0] + box(ay) * I[..., 1] + box(az) * I[..., 2] + box(bb)


def _refine(rgb, mask):
    side = max(rgb.shape[:2])
    r = max(2, int(round(side * 0.008)))
    q = np.clip(guided_filter(rgb, mask.astype(np.float32), r), 0, 1)
    # endurece: deja un borde de ~1 px con antialiasing en vez de un halo
    return np.clip((q - 0.5) * 2.2 + 0.5, 0, 1).astype(np.float32)


def _keep_main(m: np.ndarray, sal: np.ndarray | None) -> np.ndarray:
    """Componente principal + piezas cercanas (sombrero, mano suelta…); descarta lo lejano y las motas."""
    lbl, n = ndi.label(m)
    if n <= 1:
        return m
    h, w = m.shape
    idx = np.arange(1, n + 1)
    areas = ndi.sum(m, lbl, idx)
    weight = areas.astype(np.float64)
    if sal is not None:
        weight = weight * (0.15 + ndi.mean(sal, lbl, idx))
    best = int(idx[np.argmax(weight)])
    main = lbl == best
    gap = max(3.0, 0.05 * max(h, w))
    near = ndi.distance_transform_edt(~main) <= gap
    for i, a in zip(idx, areas):
        if i == best:
            continue
        comp = lbl == i
        if a >= 0.015 * main.sum() and (comp & near).any():
            main = main | comp
    return main


def _own_colours(rgb: np.ndarray, m: np.ndarray, solid: np.ndarray):
    """Para fondos con detalle (sin modelo de fondo): dice si un hueco es del personaje porque sus colores están en él y no en lo que lo rodea."""
    from scipy.spatial import cKDTree

    lab = color.rgb_to_oklab(rgb) * 100
    ring = ndi.distance_transform_edt(~solid)
    around = lab[(ring > 2) & (ring <= 0.10 * max(m.shape))]
    inside = lab[ndi.binary_erosion(m, iterations=2)]
    if len(around) < 50 or len(inside) < 50:
        return lambda comp: False
    rng = np.random.default_rng(0)

    def pick(a, k):
        return a if len(a) <= k else a[rng.choice(len(a), k, replace=False)]

    own, other = cKDTree(pick(inside, 6000)), cKDTree(pick(around, 6000))

    def is_own(comp):
        px = pick(lab[comp], 600)
        near, far = float(np.median(own.query(px)[0])), float(np.median(other.query(px)[0]))
        return near < 4.0 and near < 0.6 * far

    return is_own


def _fill_small_holes(m: np.ndarray, rgb: np.ndarray, bg_dist: np.ndarray | None) -> np.ndarray:
    """Rellena huecos internos que NO son fondo (brillos, ojos claros, una armadura clara que la red no vio); un hueco del color del fondo (entre brazo
    y torso) se respeta."""
    solid = ndi.binary_fill_holes(m)
    lbl, n = ndi.label(solid & ~m)
    if not n:
        return m
    out = m.copy()
    is_own = None
    for i in range(1, n + 1):
        comp = lbl == i
        area = comp.sum()
        if area < 0.0006 * m.size or (bg_dist is not None and area < 0.04 * m.size and float(bg_dist[comp].mean()) > 4.0):
            out |= comp
        elif bg_dist is None and area < 0.25 * m.sum():
            is_own = is_own or _own_colours(rgb, m, solid)
            if is_own(comp):
                out |= comp
    return out


def background_model(rgb):
    """Fondo como superficie suave (cuadrática) ajustada a los bordes de la imagen, en OKLab. Sirve para lisos y degradados.
    -> (predicción HxWx3 en OKLab, distancia ΔE×100 de cada píxel a ella, uniformidad 0..1)."""
    h, w = rgb.shape[:2]
    lab = color.rgb_to_oklab(rgb)
    r = max(2, int(round(min(h, w) * 0.03)))
    ring = np.zeros((h, w), bool)
    ring[:r] = ring[-r:] = True
    ring[:, :r] = ring[:, -r:] = True
    ys, xs = np.nonzero(ring)
    step = max(1, len(ys) // 6000)
    ys, xs = ys[::step], xs[::step]

    def basis(y, x):
        u, v = x / (w - 1) * 2 - 1, y / (h - 1) * 2 - 1
        return np.stack([np.ones_like(u), u, v, u * u, v * v, u * v], -1).astype(np.float32)

    A, target = basis(ys.astype(np.float32), xs.astype(np.float32)), lab[ys, xs]
    keep = np.ones(len(ys), bool)
    coef = None
    for _ in range(4):                                  # robusto: el personaje que toca el borde no tuerce el ajuste
        coef = np.linalg.lstsq(A[keep], target[keep], rcond=None)[0]
        res = np.linalg.norm(A @ coef - target, axis=1) * 100
        limit = max(2.0, 2.5 * float(np.median(res[keep])))
        keep = res <= limit
        if keep.sum() < 50:
            keep = np.ones(len(ys), bool)
            break
    res = np.linalg.norm(A @ coef - target, axis=1) * 100
    inliers = float(keep.mean())
    spread = float(res[keep].mean())
    uniformity = float(np.clip(1.0 - spread / 5.0, 0.0, 1.0) * np.clip((inliers - 0.45) / 0.35, 0.0, 1.0))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    pred = (basis(yy, xx) @ coef).astype(np.float32)
    dist = (np.linalg.norm(lab - pred, axis=-1) * 100).astype(np.float32)
    return pred, ndi.gaussian_filter(dist, 0.7), uniformity


def cutout(rgb: np.ndarray, alpha: np.ndarray | None = None, *, check=None) -> Cut:
    """rgb float32 HxWx3. `alpha`: canal de transparencia del archivo (si lo trae)."""
    if alpha is not None and alpha.min() < 0.98 and (alpha > 0.5).mean() > 0.002 and (alpha < 0.5).mean() > 0.01:
        m = _keep_main(alpha > 0.5, None)
        soft = alpha * ndi.binary_dilation(m, iterations=2)
        return _finish(soft.astype(np.float32), "transparencia", 0.99, 1.0, [])
    _pred, dist, uni = background_model(rgb)
    sal = models.saliency_u2net(rgb, check=check)
    warnings = []
    lab = color.rgb_to_oklab(rgb)
    if uni >= 0.5:
        thr = 3.2 + 4.0 * (1 - uni)
        m = dist > thr
        m = segment._enclosed_similar(m, lab, dist, min_diff=1.5)
        method, conf = "fondo liso", float(np.clip(0.55 + 0.45 * uni, 0, 0.97))
        if sal is not None and m.any():
            lbl, n = ndi.label(m)
            if n > 1:
                means = ndi.mean(sal, lbl, np.arange(1, n + 1))
                sizes = ndi.sum(m, lbl, np.arange(1, n + 1))
                biggest = int(np.argmax(sizes)) + 1
                m = m & np.isin(lbl, [i + 1 for i, v in enumerate(means) if v >= 0.2 or i + 1 == biggest])
            # partes del personaje de color parecido al fondo que la red sí ve (pelo blanco, guantes, metal claro)
            extra = (sal > 0.8) & (dist > 1.6)
            m = m | (extra & ndi.binary_dilation(m, iterations=8))
    elif sal is not None:
        m = sal > 0.5
        method, conf = "red U²-Netp", 0.75 if float((sal > 0.9).sum()) > 0.3 * max(1.0, float(m.sum())) else 0.5
    else:
        base = segment.main_object(rgb, None)
        m, method, conf = base["mask"] > 0.5, base["method"], float(base["confidence"])
    m = ndi.binary_opening(m, iterations=1)
    m = _keep_main(m, sal)
    m = _fill_small_holes(m, rgb, dist if uni >= 0.5 else None)
    soft = _refine(rgb, m)
    if uni < 0.5:
        warnings.append("El fondo es complejo: separé el personaje con más pasadas de análisis y marqué la confianza. Si algo quedó mal, un toque con el pincel lo corrige y lo aprendo.")
    return _finish(soft, method, conf, uni, warnings)


def _finish(soft, method, conf, uni, warnings) -> Cut:
    m = soft > 0.5
    area = float(m.mean())
    kind = "character"
    if area > 0.72 or area < 0.012:
        kind = "environment"
    else:
        ys, xs = np.nonzero(m)
        borders = int(ys.min() <= 1) + int(ys.max() >= m.shape[0] - 2) + int(xs.min() <= 1) + int(xs.max() >= m.shape[1] - 2)
        if borders >= 3 and area > 0.3:
            kind = "environment"
        elif borders >= 1 and method != "transparencia":
            warnings.append("El personaje toca el borde de la imagen: las partes que no se ven se completan por estimación.")
    return Cut(soft, method, float(conf), kind, float(uni), warnings)


def apply_corrections(mask: np.ndarray, add: np.ndarray | None, remove: np.ndarray | None) -> np.ndarray:
    """Pinceladas de corrección de la persona: `add` suma a la silueta, `remove` quita."""
    out = mask.astype(np.float32).copy()
    if add is not None:
        out = np.maximum(out, add.astype(np.float32))
    if remove is not None:
        out = out * (1 - np.clip(remove.astype(np.float32), 0, 1))
    return out
