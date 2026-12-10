"""Round-3 PAINT LAYER: what turns the invisible code-built depth proxy into a hand-painted picture (clean, pastel, not glassy).

Every function works on display-referred float RGB (H, W, 3) in 0..1 and has a job + a proof still (docs/pipeline_map.md):

  flatten()        pykuwahara (generalised Kuwahara) + cv2.ximgproc joint-bilateral guided by the facet/object id map -> big clean painted planes, hard edges kept
  anchored_strokes()  libmypaint strokes whose seeds live ON the surfaces (triangle + barycentric) and are re-projected every frame, so brush marks stick to the
                      volumes instead of swimming on the screen (the ep003 limit); direction = projected facet edge, size = world size / depth
  shade_shapes()   PyMaxflow graph-cut of the cat's light/shade labelling -> large clean painted shadow shapes instead of per-pixel gradation
  rim()            skia-pathops union of the visible facet polygons -> ONE silhouette path -> soft inner pastel edge (skia) + painted contact shadow on the ground
  grade_cat()      static lightness curve on the cat (OKLab L), knots fitted once to the percentiles measured on the Albion reference (no per-frame statistics => no flicker)
  grain()          opensimplex paper/canvas grain, static in screen space (no per-frame noise)
"""
from __future__ import annotations

import cv2
import numpy as np

from . import brush as BR

# ----------------------------------------------------------------------------- 1. flatten
def nearest_fill(img, hole):
    """Replace the `hole` pixels (bool HxW) by the colour of the nearest valid pixel (Voronoi fill via distanceTransformWithLabels): used so a smoothing filter never mixes two layers."""
    hole = np.asarray(hole, bool)
    if not hole.any() or hole.all():
        return img
    src = hole.astype(np.uint8)
    _, lab = cv2.distanceTransformWithLabels(src, cv2.DIST_L2, 3, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(src == 0)                                      # labels of the zero pixels are 1..N in raster order
    out = img.copy()
    hy, hx = np.nonzero(hole)
    j = lab[hy, hx] - 1
    out[hy, hx] = img[ys[j], xs[j]]
    return out


def flatten(img, cat_cov, q, id_guide=None, r_env=5.0, r_cat=2.0):
    """Painted planes. img float RGB; cat_cov: 1 on the cat (0..1); id_guide: optional float32 (H,W) with a different value per object/facet group (edges kept).
    Environment and cat are smoothed on separately filled copies so colours never bleed across the silhouette (ghost halo)."""
    from pykuwahara import kuwahara
    cb = np.asarray(cat_cov) > 0.5
    env_src = np.ascontiguousarray(nearest_fill(np.ascontiguousarray(img, np.float32), cb), np.float32)
    cat_src = np.ascontiguousarray(nearest_fill(np.ascontiguousarray(img, np.float32), ~cb), np.float32)
    ke = kuwahara(env_src, method="gaussian", radius=max(2, int(round(r_env * q))), sigma=max(1.5, r_env * q * 0.6), grayconv=cv2.COLOR_RGB2GRAY)
    kc = kuwahara(cat_src, method="gaussian", radius=max(1, int(round(r_cat * q))), sigma=max(0.8, r_cat * q * 0.7), grayconv=cv2.COLOR_RGB2GRAY)
    m = cv2.GaussianBlur(np.asarray(cat_cov, np.float32), (0, 0), 0.6 * q + 0.2)[..., None]
    out = kc * m + ke * (1 - m)
    if id_guide is not None:                                   # joint bilateral: smooth inside each object, never across the id edges
        g = np.ascontiguousarray(id_guide, np.float32)
        jb = cv2.ximgproc.jointBilateralFilter(g, np.ascontiguousarray(out, np.float32), d=max(3, int(round(5 * q)) | 1), sigmaColor=0.08, sigmaSpace=max(2.0, 3.0 * q))
        out = jb
    return np.clip(out, 0, 1)


# ----------------------------------------------------------------------------- 2. surface-anchored strokes
class Seeds:
    """Seeds on triangle soups: (tri index, barycentric) fixed once; world position + edge direction recomputed from the soup of the current frame."""

    def __init__(self, tris_P, n, seed=5, weight_pow=0.6, max_tri=None):
        P = np.asarray(tris_P[:max_tri] if max_tri else tris_P, np.float64)
        a, b, c = P[:, 0], P[:, 1], P[:, 2]
        area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
        wgt = np.maximum(area, 1e-6) ** weight_pow
        rng = np.random.default_rng(seed)
        self.tri = rng.choice(len(P), n, p=wgt / wgt.sum())
        u, v = rng.random(n), rng.random(n)
        fold = u + v > 1
        self.u = np.where(fold, 1 - u, u); self.v = np.where(fold, 1 - v, v)
        self.jit = rng.uniform(-1, 1, (n, 3)).astype(np.float32)           # fixed per-seed colour jitter (value, hue, size)
        self.n = n

    def world(self, tris_P):
        P = np.asarray(tris_P, np.float64)[self.tri]
        a, b, c = P[:, 0], P[:, 1], P[:, 2]
        p = a + self.u[:, None] * (b - a) + self.v[:, None] * (c - a)
        e = np.stack([b - a, c - b, a - c], 1)
        le = np.linalg.norm(e, axis=2)
        d = e[np.arange(len(P)), le.argmax(1)]
        return p, d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)


def anchored_strokes(img, cam, depth, seeds: Seeds, tris_P, q, world_radius, k_max=6000, brush="deevad/basic_digital_brush", blend=0.30, opaque=0.9,
                     edge_keep=0.8, seed=3, rmin=3.0, rmax=24.0, mask=None, clip=None):
    """Lay surface-anchored libmypaint strokes. cam: the render camera at the frame resolution; depth: camera-space z buffer (same size as img)."""
    H, W = img.shape[:2]
    p, d3 = seeds.world(tris_P)
    sp = cam.project(p)
    z = sp[:, 2]
    x, y = sp[:, 0], sp[:, 1]
    ok = (z > 5) & (x >= 0) & (x < W - 1) & (y >= 0) & (y < H - 1)
    xi = np.clip(x.astype(int), 0, W - 1); yi = np.clip(y.astype(int), 0, H - 1)
    zb = depth[yi, xi]
    ok &= np.abs(z - zb) < (0.02 * z + 2.5)                                  # seed is on the visible surface (not occluded)
    if mask is not None:
        ok &= mask[yi, xi] > 0.5
    idx = np.nonzero(ok)[0][:k_max]                                         # fixed seed order => the same marks persist from frame to frame
    if len(idx) == 0:
        return img
    p1 = cam.project(p[idx] + d3[idx] * 3.0)
    dv = p1[:, :2] - sp[idx, :2]
    dv /= np.maximum(np.linalg.norm(dv, axis=1, keepdims=True), 1e-6)
    dv = dv * np.sign(dv[:, :1] + 1e-9)                                     # consistent orientation (left to right)
    rad = np.clip(world_radius * cam.fpx / np.maximum(z[idx], 1.0) * (1.0 + 0.25 * seeds.jit[idx, 2]), rmin * q, rmax * q)
    npts = 5
    t = (np.arange(npts) - (npts - 1) / 2.0)[None, :]
    pts = np.zeros((len(idx), npts, 3), np.float32)
    pts[..., 0] = x[idx, None] + dv[:, 0:1] * t * rad[:, None] * 0.9
    pts[..., 1] = y[idx, None] + dv[:, 1:2] * t * rad[:, None] * 0.9
    pts[..., 2] = (0.35 + 0.65 * np.sin(np.linspace(0.15, 1, npts) * np.pi))[None]
    soft = cv2.GaussianBlur(img.astype(np.float32), (0, 0), 1.5 * q + 0.5)
    col = soft[yi[idx], xi[idx]].copy()
    col = np.clip(col * (1 + 0.035 * seeds.jit[idx, 0:1]), 0, 1)
    hsv = cv2.cvtColor(col.reshape(-1, 1, 3).astype(np.float32), cv2.COLOR_RGB2HSV).reshape(-1, 3)
    hsv[:, 0] /= 360.0
    rgba = BR.paint_strokes(W, H, brush, pts, hsv, np.log(np.maximum(rad, 0.5)).astype(np.float32), np.full(len(idx), opaque, np.float32))
    g = cv2.cvtColor(img.astype(np.float32), cv2.COLOR_RGB2GRAY)
    gm = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3))
    e = cv2.GaussianBlur(gm, (0, 0), 3.0 * q + 0.5)
    w = blend * (1 - edge_keep * np.clip(e / 0.18, 0, 1))
    wc = w[..., None] * (clip[..., None] if clip is not None else 1.0)         # clip: strokes of one layer never spill over the other (cat vs environment) -> no ghost ring
    a = rgba[..., 3:4] * wc                                                    # rgba is premultiplied
    return np.clip(img * (1 - a) + rgba[..., :3] * wc, 0, 1)


# ----------------------------------------------------------------------------- 3. graph-cut shadow shapes (PyMaxflow)
def shade_shapes(img, cat_cov, q, lam=0.9, tint=(0.90, 0.87, 0.97), lit_gain=1.035, strength=0.8):
    """Binary lit/shade labelling of the cat with a Potts smoothness term solved by max-flow: the result is a few large clean shapes. Returns (img, shade_mask)."""
    import maxflow
    m = cat_cov > 0.5
    if m.sum() < 400:
        return img, np.zeros(img.shape[:2], np.float32)
    ys, xs = np.nonzero(m)
    y0, y1, x0, x1 = max(ys.min() - 2, 0), min(ys.max() + 3, img.shape[0]), max(xs.min() - 2, 0), min(xs.max() + 3, img.shape[1])
    crop = img[y0:y1, x0:x1]; mk = m[y0:y1, x0:x1]
    f = 0.5 if (y1 - y0) * (x1 - x0) > 250000 else 1.0                           # solve at half resolution on big crops
    cs = cv2.resize(crop, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f != 1 else crop
    ms = cv2.resize(mk.astype(np.uint8), (cs.shape[1], cs.shape[0]), interpolation=cv2.INTER_NEAREST).astype(bool)
    Y = cv2.GaussianBlur((cs * np.array([0.30, 0.59, 0.11], np.float32)).sum(-1), (0, 0), 1.2)
    thr = float(np.median(Y[ms]))
    s = max(float(Y[ms].std()), 1e-3)
    z = np.clip((Y - thr) / (2 * s), -1, 1)
    g = maxflow.Graph[float]()
    ids = g.add_grid_nodes(Y.shape)
    g.add_grid_edges(ids, weights=lam * 0.35, symmetric=True)
    cs_ = np.where(ms, np.maximum(z, 0) * 1.0, 0.0) * 1.0                      # cost of labelling a bright pixel 'shade'
    ct_ = np.where(ms, np.maximum(-z, 0) * 1.0, 0.0)                           # cost of labelling a dark pixel 'lit'
    g.add_grid_tedges(ids, cs_, ct_)
    g.maxflow()
    shade = g.get_grid_segments(ids)                                           # True = sink side = shade
    sh = cv2.resize(shade.astype(np.float32), (crop.shape[1], crop.shape[0]), interpolation=cv2.INTER_LINEAR)
    sh = cv2.GaussianBlur(sh, (0, 0), 1.3 * q + 0.4) * mk
    full = np.zeros(img.shape[:2], np.float32); full[y0:y1, x0:x1] = sh
    t = np.array(tint, np.float32)
    out = img.copy()
    k = (full * strength)[..., None]
    out = out * (1 - k) + (out * t) * k
    kl = ((1 - full) * (cat_cov > 0.5) * strength)[..., None]
    out = out * (1 - kl) + np.clip(out * lit_gain, 0, 1) * kl
    return out, full


# ----------------------------------------------------------------------------- 4. silhouette (skia-pathops) + contact shadow
def _tri_path(pts):
    import pathops
    p = pathops.Path()
    p.moveTo(*pts[0]); p.lineTo(*pts[1]); p.lineTo(*pts[2]); p.close()
    return p


def silhouette_path(tri_xy):
    """Union of screen-space triangles (n,3,2) -> pathops.Path (one outline, holes kept)."""
    import pathops
    b = pathops.OpBuilder(fix_winding=True)
    for t in tri_xy:
        d1, d2 = t[1] - t[0], t[2] - t[0]
        if abs(d1[0] * d2[1] - d1[1] * d2[0]) < 0.05:
            continue
        b.add(_tri_path(t), pathops.PathOp.UNION)
    return b.resolve()


def _to_skia(pp):
    import skia
    sp = skia.Path()
    for verb, pts in pp.segments:
        if verb == "moveTo":
            sp.moveTo(*pts[0])
        elif verb == "lineTo":
            sp.lineTo(*pts[0])
        elif verb == "qCurveTo":
            sp.quadTo(*pts[0], *pts[1])
        elif verb == "curveTo":
            sp.cubicTo(*pts[0], *pts[1], *pts[2])
        elif verb in ("closePath", "endPath"):
            sp.close()
    return sp


def rim(img, cam, cat_tri_P, q, rim_col=(0.52, 0.38, 0.66), rim_alpha=0.55, rim_w=2.6, floor_pos=None, floor_psi=0.0, floor_len=30.0, floor_wid=17.0, floor_alpha=0.30):
    """Soft pastel inner edge along the union silhouette of the cat + painted contact shadow on the ground. cat_tri_P: world triangles (n,3,3) of the visible cat facets."""
    import skia
    H, W = img.shape[:2]
    surf = skia.Surface(W, H)
    cv = surf.getCanvas(); cv.clear(skia.ColorTRANSPARENT)
    if floor_pos is not None:                                                  # ground contact shadow: an ellipse on the floor plane, blurred
        a = np.linspace(0, 2 * np.pi, 28, endpoint=False)
        loc = np.stack([np.cos(a) * floor_len, np.zeros_like(a), np.sin(a) * floor_wid], 1)
        c, s = np.cos(floor_psi), np.sin(floor_psi)
        R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        wp = loc @ R.T + np.asarray(floor_pos) + np.array([0, 0.6, 0])
        xy = cam.project(wp)
        path = skia.Path(); path.moveTo(float(xy[0, 0]), float(xy[0, 1]))
        for p in xy[1:]:
            path.lineTo(float(p[0]), float(p[1]))
        path.close()
        paint = skia.Paint(AntiAlias=True, Color4f=skia.Color4f(0.30, 0.22, 0.48, floor_alpha))
        paint.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 7.0 * q))
        cv.drawPath(path, paint)
    sh = np.frombuffer(surf.makeImageSnapshot().tobytes(), np.uint8).reshape(H, W, 4).astype(np.float32) / 255.0
    sh_a = sh[..., 3:4]
    out = img * (1 - sh_a * 0.0) + 0
    # multiply-darken by the shadow alpha (premultiplied rgba from skia -> use alpha only)
    out = img * (1 - sh_a * 0.55) + (img * np.array([0.78, 0.72, 0.92], np.float32)) * (sh_a * 0.55)
    # inner rim from the pathops union
    xy = cam.project(np.asarray(cat_tri_P, np.float64).reshape(-1, 3)).reshape(-1, 3, 3)[..., :2]
    ok = (np.asarray(cat_tri_P).reshape(-1, 3, 3).shape[0] > 0)
    if ok:
        up = silhouette_path(xy.astype(np.float64))
        spath = _to_skia(up)
        surf2 = skia.Surface(W, H)
        c2 = surf2.getCanvas(); c2.clear(skia.ColorTRANSPARENT)
        c2.clipPath(spath, skia.ClipOp.kIntersect, True)
        pr = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=float(rim_w * q * 2.0), Color4f=skia.Color4f(rim_col[0], rim_col[1], rim_col[2], 1.0))
        pr.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 0.9 * q))
        c2.drawPath(spath, pr)
        e = np.frombuffer(surf2.makeImageSnapshot().tobytes(), np.uint8).reshape(H, W, 4).astype(np.float32) / 255.0
        ea = e[..., 3:4] * rim_alpha
        out = out * (1 - ea) + np.array(rim_col, np.float32) * ea
    return np.clip(out, 0, 1)


# ----------------------------------------------------------------------------- 4b. static grade towards the measured Albion lightness band
CAT_L_SRC = (0.40, 0.44, 0.52, 0.62, 0.75, 0.87, 0.91)         # our cat L percentiles 5/10/25/50/75/90/95 (round-3 cat, measured over 4 frames)
CAT_L_DST = (0.43, 0.448, 0.486, 0.544, 0.659, 0.754, 0.819)    # Albion reference (engine/albion_stats.json)


def grade_cat(img, cat_cov, amount=0.62, src=CAT_L_SRC, dst=CAT_L_DST):
    """Monotone, fixed L-curve (src -> dst percentiles) on the cat only; chroma and hue preserved (a,b scaled with L). Same curve every frame."""
    from .palette_albion import lin_to_lch, gamut_clip
    m = np.asarray(cat_cov, np.float32)
    sel = m > 0.01
    if not sel.any():
        return img
    lin = np.where(img[sel] <= 0.04045, img[sel] / 12.92, ((img[sel] + 0.055) / 1.055) ** 2.4).astype(np.float32)
    L, C, h = lin_to_lch(lin)
    xs = np.concatenate([[0.0], src, [1.0]]); ys = np.concatenate([[0.0], dst, [1.0]])
    L2 = L + (np.interp(L, xs, ys).astype(np.float32) - L) * amount
    C2 = C * np.clip(1.0 + 0.5 * (L2 / np.maximum(L, 1e-3) - 1.0), 0.8, 1.15)
    h2 = h + 2.8 * np.minimum(L2 - L, 0.0)                                   # darker => cooler: shadows rotate toward orchid/violet (pink stays pink, never brick-brown)
    lin2 = gamut_clip(L2, C2, h2)
    srgb = np.where(lin2 <= 0.0031308, lin2 * 12.92, 1.055 * np.maximum(lin2, 0) ** (1 / 2.4) - 0.055).astype(np.float32)
    out = img.copy()
    k = m[sel][:, None]
    out[sel] = img[sel] * (1 - k) + srgb * k
    return np.clip(out, 0, 1)



def env_knee(img, depth, knee=0.80, slope=0.40):
    """Soft highlight knee on the environment (geometry pixels only, not the sky): OKLab L above `knee` is compressed, so a sunlit/lit plane never reads as a white hole."""
    from .palette_albion import lin_to_lch, gamut_clip
    sel = (depth < 1e5)
    L0 = None
    lin = np.where(img <= 0.04045, img / 12.92, ((img + 0.055) / 1.055) ** 2.4).astype(np.float32)
    sub = sel & (lin.mean(-1) > 0.45)                         # cheap pre-selection: only candidate bright pixels go through OKLab
    if not sub.any():
        return img
    L, C, h = lin_to_lch(lin[sub])
    hot = L > knee
    if not hot.any():
        return img
    L2 = np.where(hot, knee + (L - knee) * slope, L)
    lin2 = gamut_clip(L2, C, h)
    srgb = np.where(lin2 <= 0.0031308, lin2 * 12.92, 1.055 * np.maximum(lin2, 0) ** (1 / 2.4) - 0.055).astype(np.float32)
    out = img.copy()
    out[sub] = np.where(hot[:, None], srgb, img[sub])
    return out


# ----------------------------------------------------------------------------- 5. grain
_GRAIN = {}


def grain(img, q, amp=0.016, seed=11):
    """Static paper / canvas grain (opensimplex, fixed in screen space: no per-frame shimmer)."""
    import opensimplex
    h, w = img.shape[:2]
    key = (h, w)
    if key not in _GRAIN:
        opensimplex.seed(seed)
        gh, gw = max(8, h // 6), max(8, w // 6)
        n = opensimplex.noise2array(np.arange(gw) * 0.35, np.arange(gh) * 0.35).astype(np.float32)
        big = cv2.resize(n, (w, h), interpolation=cv2.INTER_CUBIC)
        rng = np.random.default_rng(seed)
        fine = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 0.8 * q + 0.2)
        _GRAIN[key] = (0.6 * big + 0.4 * fine / max(fine.std(), 1e-6) * 0.5).astype(np.float32)
    return np.clip(img * (1 + amp * _GRAIN[key][..., None]), 0, 1)
