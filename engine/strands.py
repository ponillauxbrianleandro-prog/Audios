"""Strands: hair, eyebrows, stubble and fur as thousands of 3-D rooted, tapered, lit polylines (numba rasteriser).

Roots are sampled on the visible sculpted surface (`scatter`), strands grow in object space (`grow`: surface normal -> flow field ->
gravity / curl / wind), and are drawn with a Kajiya-Kay style shading (diffuse + two anisotropic highlights), root darkening, cast
shadow / AO taken from the field at the root, and per-strand (or per-clump) colour ramps built in OKLab so gradients stay clean.
Depth-tested against the sculpt field, so hair tucks behind ears and wraps the skull.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numba as nb
import numpy as np

from .forms.sculpt import Camera, Field


# ----------------------------------------------------------------------------- colour (OKLab)
def srgb_to_lin(c):
    c = np.asarray(c, np.float32)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c):
    c = np.clip(c, 0, None)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def lin2oklab(rgb):
    rgb = np.asarray(rgb, np.float64)
    l = 0.4122214708 * rgb[..., 0] + 0.5363325363 * rgb[..., 1] + 0.0514459929 * rgb[..., 2]
    m = 0.2119034982 * rgb[..., 0] + 0.6806995451 * rgb[..., 1] + 0.1073969566 * rgb[..., 2]
    s = 0.0883024619 * rgb[..., 0] + 0.2817188376 * rgb[..., 1] + 0.6299787005 * rgb[..., 2]
    l_, m_, s_ = np.cbrt(l), np.cbrt(m), np.cbrt(s)
    return np.stack([0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
                     1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
                     0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_], -1)


def oklab2lin(lab):
    lab = np.asarray(lab, np.float64)
    l_ = lab[..., 0] + 0.3963377774 * lab[..., 1] + 0.2158037573 * lab[..., 2]
    m_ = lab[..., 0] - 0.1055613458 * lab[..., 1] - 0.0638541728 * lab[..., 2]
    s_ = lab[..., 0] - 0.0894841775 * lab[..., 1] - 1.2914855480 * lab[..., 2]
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    return np.stack([4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
                     -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
                     -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s], -1)


def ramp(stops, t):
    """Colour ramp in OKLab. stops: [(pos, (r,g,b) sRGB 0..1), ...] sorted by pos; t: array in 0..1 -> linear rgb (…,3) float32."""
    pos = np.array([p for p, _ in stops], np.float32)
    lab = lin2oklab(srgb_to_lin(np.array([c for _, c in stops], np.float32)))
    t = np.clip(np.asarray(t, np.float32), 0, 1)
    out = np.stack([np.interp(t, pos, lab[:, i]) for i in range(3)], -1)
    return np.clip(oklab2lin(out), 0, None).astype(np.float32)


# ----------------------------------------------------------------------------- data
@dataclass
class Strands:
    pts: np.ndarray                    # (n, m, 3) object space
    width: np.ndarray                  # (n, m) object units (diameter)
    col: np.ndarray                    # (n, m, 3) linear base colour per vertex (before lighting)
    alpha: np.ndarray                  # (n,) 0..1
    root_n: np.ndarray | None = None   # (n,3) object-space surface normal at the root
    spec: float = 0.25
    spec_pow: float = 40.0
    spec_tint: tuple = (1.0, 0.92, 0.8)
    clump: np.ndarray | None = None    # (n,) clump id (for animation / diagnostics)
    tag: str = ""

    def __len__(self):
        return len(self.pts)


# ----------------------------------------------------------------------------- unprojection and root scattering
def unproject(cam: Camera, xs, ys, zs):
    """screen (x, y, z px) -> object coordinates."""
    s = cam.scale
    v = np.stack([(xs - cam.cx) / s, -(ys - cam.cy) / s, zs / s], -1).astype(np.float32)
    return v @ cam.R()


def view_to_obj_dir(cam: Camera, d):
    d = np.asarray(d, np.float32).copy()
    d[..., 1] *= -1
    return d @ cam.R()


def scatter(field: Field, region: np.ndarray, n: int, rng: np.random.Generator, min_nz: float = -0.2, soft: float = 0.0):
    """n root points on the visible surface inside `region` (bool or 0..1 weight mask). soft>0 blurs the region (px) so density fades out at
    its border instead of ending on a hard edge. Returns (P (n,3) object, Nobj (n,3), px (n,2))."""
    import cv2
    N = field.normals()
    wgt = region.astype(np.float32)
    if soft > 0:
        wgt = cv2.GaussianBlur(wgt, (0, 0), soft)
    ok = (wgt > 0.02) & field.mask & (N[..., 2] > min_nz)
    ys, xs = np.nonzero(ok)
    if len(xs) == 0:
        raise ValueError("empty region for scatter")
    ww = wgt[ys, xs].astype(np.float64)
    if soft > 0 or wgt.max() < 1.0 or wgt.min() > 0:
        idx = rng.choice(len(xs), size=n, p=ww / ww.sum())
    else:
        idx = rng.integers(0, len(xs), n)
    x = xs[idx].astype(np.float32) + rng.random(n).astype(np.float32) - 0.5
    y = ys[idx].astype(np.float32) + rng.random(n).astype(np.float32) - 0.5
    z = field.z[ys[idx], xs[idx]]
    P = unproject(field.cam, x, y, z)
    Nv = N[ys[idx], xs[idx]]
    return P, view_to_obj_dir(field.cam, Nv), np.stack([x, y], 1)


def _noise3(p, seed):
    """Cheap smooth vector noise (sum of sines) -> (n,3) in about [-1,1]."""
    r = np.random.default_rng(seed)
    out = np.zeros_like(p)
    for _ in range(3):
        k = r.normal(size=(3, 3)) * 0.9
        ph = r.random(3) * 6.28
        out += np.sin(p @ k + ph)
    return out / 3


def grow(roots, normals, length, flow=None, m=7, lift=0.5, gravity=(0, 0, 0), curl=0.0, wind=None, seed=0, width=0.08, taper=0.75,
         jitter=0.15, wobble=0.0):
    """Grow strands from roots. length: scalar or (n,). flow(p)->(n,3) preferred direction (object space). Returns pts (n,m,3), width (n,m)."""
    rng = np.random.default_rng(seed)
    n = len(roots)
    L = np.broadcast_to(np.asarray(length, np.float32), (n,)).copy() * (1 + jitter * (rng.random(n).astype(np.float32) - 0.5) * 2)
    p = roots.astype(np.float32).copy()
    d = normals.astype(np.float32).copy()
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
    pts = np.zeros((n, m, 3), np.float32)
    pts[:, 0] = p
    g = np.asarray(gravity, np.float32)
    seeds = rng.random((n, 3)).astype(np.float32) * 100
    for j in range(1, m):
        t = j / (m - 1)
        f = flow(p) if flow is not None else d
        f = f / np.maximum(np.linalg.norm(f, axis=1, keepdims=True), 1e-6)
        # first segment leaves the skin along the normal, later ones follow the flow; gravity grows toward the tip
        a = np.clip(lift * (1 - t) ** 1.5, 0, 1)[None, None] if np.isscalar(t) else 0
        nd = (1 - 0.5 * (1 - a)) * d + 0.5 * (1 - a) * f if False else (a * normals + (1 - a) * (0.55 * d + 0.45 * f))
        nd = nd + g * (t ** 1.6)
        if curl:
            nd = nd + curl * _noise3(p * 0.9 + seeds, seed + 1) * (0.4 + t)
        if wind is not None:
            nd = nd + wind(p, t)
        if wobble:
            nd = nd + wobble * _noise3(p * 2.7, seed + 5) * t
        nd /= np.maximum(np.linalg.norm(nd, axis=1, keepdims=True), 1e-6)
        d = nd
        p = p + d * (L / (m - 1))[:, None]
        pts[:, j] = p
    tt = np.linspace(0, 1, m, dtype=np.float32)[None]
    wd = np.broadcast_to(np.asarray(width, np.float32).reshape(-1, 1) if np.ndim(width) else np.float32(width), (n, 1)) * (1 - taper * tt ** 1.3)
    return pts, np.broadcast_to(wd, (n, m)).astype(np.float32).copy()


# ----------------------------------------------------------------------------- rasteriser
@nb.njit(cache=True, fastmath=True)
def _raster(vx, vy, vz, vw, vc, va, field_z, cbuf, abuf, zbuf, bias):
    n, m = vx.shape
    h, w = field_z.shape
    for s in range(n):
        a = va[s]
        for j in range(m - 1):
            x0, y0, z0, w0 = vx[s, j], vy[s, j], vz[s, j], vw[s, j]
            x1, y1, z1, w1 = vx[s, j + 1], vy[s, j + 1], vz[s, j + 1], vw[s, j + 1]
            dx, dy = x1 - x0, y1 - y0
            L2 = dx * dx + dy * dy
            wm = max(w0, w1) * 0.5 + 1.5
            xa = max(0, int(min(x0, x1) - wm))
            xb = min(w - 1, int(max(x0, x1) + wm) + 1)
            ya = max(0, int(min(y0, y1) - wm))
            yb = min(h - 1, int(max(y0, y1) + wm) + 1)
            for y in range(ya, yb + 1):
                for x in range(xa, xb + 1):
                    t = 0.0
                    if L2 > 1e-6:
                        t = ((x - x0) * dx + (y - y0) * dy) / L2
                        t = min(1.0, max(0.0, t))
                    px, py = x0 + t * dx, y0 + t * dy
                    d = np.sqrt((x - px) ** 2 + (y - py) ** 2)
                    hw = 0.5 * (w0 + t * (w1 - w0))
                    cov = hw - d + 0.5
                    if cov <= 0:
                        continue
                    if cov > 1:
                        cov = 1.0
                    z = z0 + t * (z1 - z0)
                    fz = field_z[y, x]
                    if fz > -1e8 and z < fz - bias:
                        continue                       # behind the sculpted surface (ear, jaw, cat's own flank)
                    ca = cov * a
                    cr = vc[s, j, 0] + t * (vc[s, j + 1, 0] - vc[s, j, 0])
                    cg = vc[s, j, 1] + t * (vc[s, j + 1, 1] - vc[s, j, 1])
                    cb = vc[s, j, 2] + t * (vc[s, j + 1, 2] - vc[s, j, 2])
                    if z >= zbuf[y, x]:
                        k = 1.0 - ca
                        cbuf[y, x, 0] = cr * ca + cbuf[y, x, 0] * k
                        cbuf[y, x, 1] = cg * ca + cbuf[y, x, 1] * k
                        cbuf[y, x, 2] = cb * ca + cbuf[y, x, 2] * k
                        abuf[y, x] = ca + abuf[y, x] * k
                        if ca > 0.5:
                            zbuf[y, x] = z
                    else:
                        k = ca * (1.0 - abuf[y, x])
                        cbuf[y, x, 0] += cr * k
                        cbuf[y, x, 1] += cg * k
                        cbuf[y, x, 2] += cb * k
                        abuf[y, x] += k


def render(st: Strands, field: Field, key_dir=(-0.55, -0.55, 0.65), key_color=(1.25, 1.02, 0.8), ambient=(0.2, 0.22, 0.28), rim_dir=(0.9, -0.3, -0.2),
           rim_color=(0.5, 0.58, 0.8), shadow=None, ao=None, root_dark=0.55, bias=2.0, buffers=None, shadow_strength=0.85, normal_mix=0.6):
    """Rasterise into premultiplied colour (h,w,3 linear), alpha (h,w) and depth buffers. Returns (cbuf, abuf, zbuf)."""
    cam = field.cam
    n, m, _ = st.pts.shape
    Q = cam.project(st.pts.reshape(-1, 3)).reshape(n, m, 3)
    vx, vy, vz = Q[..., 0].copy(), Q[..., 1].copy(), Q[..., 2].copy()
    vw = (st.width * cam.scale).astype(np.float32)
    # tangent in screen-view space
    T = np.gradient(Q, axis=1)
    T[..., 2] = T[..., 2]                                # already in px units like x,y
    T /= np.maximum(np.linalg.norm(T, axis=-1, keepdims=True), 1e-6)
    K = np.asarray(key_dir, np.float32); K /= np.linalg.norm(K)
    V = np.array([0, 0, 1], np.float32)
    H = K + V; H /= np.linalg.norm(H)
    TL = T @ K
    TH = T @ H
    TV = T @ V
    sinTL = np.sqrt(np.clip(1 - TL * TL, 0, 1))
    diff = 0.25 + 0.75 * sinTL
    if st.root_n is not None and normal_mix > 0:                  # thick tufts read as little surfaces: mix in the lighting of the body underneath
        nv = cam.project_dir(st.root_n)
        ndl = np.clip((nv @ K + 0.30) / 1.30, 0, 1)
        diff = (1 - normal_mix) * diff + normal_mix * (0.10 + 0.95 * ndl[:, None])
    kk = sinTL * np.sqrt(np.clip(1 - TV * TV, 0, 1)) - TL * TV
    sp1 = np.clip(kk, 0, 1) ** st.spec_pow * st.spec
    sp2 = np.clip(kk, 0, 1) ** (st.spec_pow * 0.25) * st.spec * 0.25
    # root-to-tip ambient occlusion and the cast shadow / AO of the surface at the root
    tt = np.linspace(0, 1, m, dtype=np.float32)[None, :]
    occl = root_dark + (1 - root_dark) * np.clip(tt * 1.6, 0, 1) ** 0.8
    rx = np.clip(vx[:, 0].astype(int), 0, field.w - 1)
    ry = np.clip(vy[:, 0].astype(int), 0, field.h - 1)
    sh = np.ones(n, np.float32) if shadow is None else (1 - shadow_strength * (1 - shadow[ry, rx]))
    aoR = np.ones(n, np.float32) if ao is None else ao[ry, rx]
    # self-facing: hairs whose tangent points away from the light are darker
    lit = (diff * (0.25 + 0.75 * sh[:, None])) * occl * (0.35 + 0.65 * aoR[:, None] ** 1.5)
    col = st.col * lit[..., None] * np.asarray(key_color, np.float32)
    col = col + st.col * np.asarray(ambient, np.float32) * occl[..., None] * aoR[:, None, None]
    col = col + (sp1 + sp2)[..., None] * np.asarray(st.spec_tint, np.float32) * np.asarray(key_color, np.float32) * sh[:, None, None]
    Rr = np.asarray(rim_dir, np.float32); Rr /= np.linalg.norm(Rr)
    rim = np.clip(np.sqrt(np.clip(1 - (T @ Rr) ** 2, 0, 1)) - 0.55, 0, 1) * (np.clip(-TV + 0.2, 0, 1))
    col = col + rim[..., None] * np.asarray(rim_color, np.float32) * st.col * 0.8
    if buffers is None:
        cbuf = np.zeros((field.h, field.w, 3), np.float32)
        abuf = np.zeros((field.h, field.w), np.float32)
        zbuf = np.full((field.h, field.w), -1e9, np.float32)
    else:
        cbuf, abuf, zbuf = buffers
    order = np.argsort(vz[:, 0])                      # far strands first so the soft edges composite plausibly
    _raster(vx[order], vy[order], vz[order], vw[order], np.ascontiguousarray(col[order], np.float32), st.alpha[order].astype(np.float32),
            field.z, cbuf, abuf, zbuf, np.float32(bias))
    return cbuf, abuf, zbuf


def composite(base_rgb_lin: np.ndarray, cbuf: np.ndarray, abuf: np.ndarray) -> np.ndarray:
    return cbuf + base_rgb_lin * (1 - abuf[..., None])
