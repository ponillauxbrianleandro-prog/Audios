"""The naked FAT body of the 2D cat (round 6): volume painted in 2D, no fur.

Each lobe (head, barrel, belly pouch, haunch, shoulder, legs, paws, tail) is a smooth 2D shape. Its volume is *painted*: the shape is inflated into a dome from the
distance to its border (a 2D height field), normals come from that field, they are pooled into hard-edged facets (Voronoi cells fixed in the lobe's own frame,
so they travel with it and never flicker), and a poster-palette ramp is looked up from warm key light + cool bounce + pink rim. A soft contact shadow is cast on
what lies below. Result: a chubby cat that reads as a body on its own - the coat (coat.py) goes on top of it, it does not replace it.
"""
from __future__ import annotations

import math

import cv2
import numpy as np
import skia
from scipy.spatial import cKDTree
from shapely import affinity
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from . import draw2d as D

KEY = np.array([-0.46, -0.58, 0.67])
KEY = KEY / np.linalg.norm(KEY)
BANDS = 6


def ellipse(cx, cy, rx, ry, rot=0.0, n=48):
    e = affinity.scale(Point(cx, cy).buffer(1.0, n // 4), rx, ry)
    return affinity.rotate(e, rot, origin=(cx, cy)) if rot else e


def blob(shapes, close=18.0):
    """Union of lobes with the concave joints filled and softened (morphological closing)."""
    u = unary_union(shapes)
    return u.buffer(close, 12).buffer(-close, 12) if close else u


def smooth(shape, r=6.0):
    return shape.buffer(-r, 12).buffer(r, 12)


def _ramp_lut(c_shadow, c_mid, c_light, c_hi, n=96):
    """OKLab multi-stop colour ramp: deep shadow -> shadow -> mid -> light -> highlight."""
    stops = [c_shadow, D.mix(c_shadow, c_mid, 0.55), c_mid, D.mix(c_mid, c_light, 0.55), c_light, c_hi]
    xs = np.linspace(0, 1, len(stops))
    lut = np.zeros((n, 3), np.float32)
    for i, t in enumerate(np.linspace(0, 1, n)):
        k = min(int(np.searchsorted(xs, t, side="right") - 1), len(stops) - 2)
        f = (t - xs[k]) / (xs[k + 1] - xs[k])
        lut[i] = D.mix(stops[k], stops[k + 1], float(f))
    return lut


_LUTS = {}


def ramp(top, bot):
    key = (tuple(np.round(top, 3)), tuple(np.round(bot, 3)))
    if key not in _LUTS:
        mid = D.mix(top, bot, 0.5)
        _LUTS[key] = _ramp_lut(D.shade_of(bot, 2.1), D.mix(mid, bot, 0.35), D.mix(top, mid, 0.25), D.light_of(top, 1.1))
    return _LUTS[key]


def volume_tile(shape, top, bot, bulge=1.0, facets=36, seed=1, softness=0.10, rim=0.30, sites_frame=None, bounce=0.18):
    """Paint the volume of `shape` (shapely Polygon, canvas px). Returns (RGBA uint8 array, x0, y0).
    top/bot: lit and shadow-side colours of the lobe (sRGB 0..1). `sites_frame` = (cx, cy, angle_deg): facet sites are generated in the lobe's own frame."""
    x0, y0, x1, y1 = shape.bounds
    pad = 6
    X0, Y0 = int(math.floor(x0)) - pad, int(math.floor(y0)) - pad
    w, h = int(math.ceil(x1)) + pad - X0, int(math.ceil(y1)) + pad - Y0
    mask = np.zeros((h, w), np.uint8)
    for poly in ([shape] if shape.geom_type == "Polygon" else list(shape.geoms)):
        pts = (np.array(poly.exterior.coords) - [X0, Y0]) * 16
        cv2.fillPoly(mask, [pts.astype(np.int32)], 255, lineType=cv2.LINE_AA, shift=4)
    inside = mask > 127
    dist = cv2.distanceTransform(inside.astype(np.uint8), cv2.DIST_L2, 5)
    R = max(float(dist.max()), 2.0)
    Rl = R * bulge
    u = np.clip(dist / Rl, 0, 1)
    height = Rl * np.sqrt(np.clip(1 - (1 - u) ** 2, 0, 1))
    height = cv2.GaussianBlur(height, (0, 0), 3.5)
    gy, gx = np.gradient(height)
    nz = np.ones_like(gx)
    nrm = np.stack([-gx, -gy, nz], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    # facets: Voronoi cells with sites generated in the lobe's own frame (stable under motion)
    cx, cy, ang = sites_frame if sites_frame else (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.0)
    rng = np.random.default_rng(seed)
    ext = max(x1 - x0, y1 - y0)
    k = max(int(facets), 4)
    sl = rng.uniform(-0.5, 0.5, (k * 3, 2)) * np.array([x1 - x0, y1 - y0]) * 1.0
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    sites = np.stack([cx + sl[:, 0] * ca - sl[:, 1] * sa, cy + sl[:, 0] * sa + sl[:, 1] * ca], 1)
    # Lloyd-ish thinning: keep sites inside the shape's bbox, spaced >= ext/ (sqrt(k)*1.6)
    keep, mind = [], ext / (math.sqrt(k) * 1.5)
    for p in sites:
        if X0 - 8 <= p[0] <= X0 + w + 8 and Y0 - 8 <= p[1] <= Y0 + h + 8 and all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > mind * mind for q in keep):
            keep.append(p)
    sites = np.array(keep) if len(keep) >= 3 else sites[:3]
    yy, xx = np.nonzero(inside)
    lab = cKDTree(sites - [X0, Y0]).query(np.stack([xx, yy], 1), k=1)[1]
    nl = np.zeros((len(sites), 3))
    cnt = np.bincount(lab, minlength=len(sites)).astype(np.float64) + 1e-6
    for c in range(3):
        nl[:, c] = np.bincount(lab, weights=nrm[yy, xx, c], minlength=len(sites)) / cnt
    nl /= np.linalg.norm(nl, axis=1, keepdims=True) + 1e-9
    fn = nrm.copy()
    fn[yy, xx] = 0.80 * nl[lab] + 0.20 * nrm[yy, xx]
    fn /= np.linalg.norm(fn, axis=-1, keepdims=True)
    lam = np.clip(fn @ KEY, 0, 1)
    lam = 0.10 + 0.90 * np.clip((lam - 0.12) / 0.88, 0, 1) ** 1.05
    q = lam * BANDS
    fl = np.floor(q)
    fr = np.clip((q - fl) / max(softness, 1e-3), 0, 1)
    fr = fr * fr * (3 - 2 * fr)
    t = np.clip((fl + fr) / BANDS, 0, 1)
    lut = ramp(top, bot)
    col = lut[np.clip((t * (len(lut) - 1)).astype(int), 0, len(lut) - 1)]
    # cool/pink bounce from the lower right + rim on the lit edge
    b = np.clip(fn[..., 0] * 0.6 + fn[..., 1] * 0.8, 0, 1) * (1 - fn[..., 2])
    col = col + (np.array(D.mix(bot, D.air(0.35), 0.5), np.float32) - col) * (bounce * b[..., None])
    rm = np.clip(1 - fn[..., 2], 0, 1) ** 2.2 * np.clip(-(fn[..., 0] * KEY[0] + fn[..., 1] * KEY[1]) * 1.6, 0, 1)
    col = col + (np.array(D.light_of(D.PALE, 0.4), np.float32) - col) * (rim * rm[..., None])
    out = np.zeros((h, w, 4), np.uint8)
    out[..., :3] = (np.clip(col, 0, 1) * 255).astype(np.uint8)
    out[..., 3] = mask
    return out, X0, Y0


def tile_to_image(tile):
    arr, x0, y0 = tile
    rgb = arr[..., :3].astype(np.float32) * (arr[..., 3:4].astype(np.float32) / 255.0)       # premultiply
    pm = np.concatenate([rgb, arr[..., 3:4].astype(np.float32)], -1).astype(np.uint8)
    return skia.Image.fromarray(np.ascontiguousarray(pm), colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType), x0, y0


def draw_lobe(cv, shape, top, bot, shadow=True, shadow_off=(9.0, 15.0), shadow_alpha=0.46, **kw):
    """Cast a soft contact shadow of the lobe on what lies under it, then paint the lobe's volume."""
    if shadow:
        pth = skia.Path()
        for poly in ([shape] if shape.geom_type == "Polygon" else list(shape.geoms)):
            r = np.array(poly.exterior.coords)
            pth.moveTo(float(r[0][0] + shadow_off[0]), float(r[0][1] + shadow_off[1]))
            for q in r[1:]:
                pth.lineTo(float(q[0] + shadow_off[0]), float(q[1] + shadow_off[1]))
            pth.close()
        pt = skia.Paint(AntiAlias=True)
        pt.setColor4f(skia.Color4f(*D.DARKEST, shadow_alpha))
        pt.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 7.0))
        cv.cv.drawPath(pth, pt)
    img, x0, y0 = tile_to_image(volume_tile(shape, top, bot, **kw))
    cv.cv.drawImage(img, x0, y0)
