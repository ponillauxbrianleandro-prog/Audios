"""Hand-painted overpaint with libmypaint (the real MyPaint brush engine, via the C shim in tools/mypaint_shim.c + ctypes).

`overpaint(img, ...)` lays deterministic brush strokes on top of a rendered frame: stroke seeds on a jittered screen grid, direction = along the
local luminance edges (structure-tensor flow, so strokes wrap volumes instead of crossing them), colour = the local rendered colour, ink only where the
image is smooth (facets / silhouettes stay crisp), blended lightly so the 3D read is kept and the surface gets a brushed, hand-painted grain.
"""
from __future__ import annotations

import ctypes
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "third_party" / "local" / "lib" / "libmypaint_shim.so"
BRUSHES = ROOT / "third_party" / "mypaint-brushes" / "brushes"


@lru_cache(maxsize=1)
def _lib():
    lib = ctypes.CDLL(str(LIB))
    f32p = ctypes.POINTER(ctypes.c_float)
    lib.mp_paint.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_int, f32p, f32p, f32p, f32p, ctypes.c_float, f32p]
    lib.mp_paint.restype = ctypes.c_int
    return lib


@lru_cache(maxsize=16)
def brush_json(name: str) -> bytes:
    return (BRUSHES / f"{name}.myb").read_bytes()


def paint_strokes(W, H, brush, pts, hsv, rad_log, opaque, dt=0.012) -> np.ndarray:
    """pts (n, k, 3) = x, y, pressure; hsv (n, 3) in 0..1; rad_log (n,) = ln(radius px); opaque (n,). Returns premultiplied float RGBA (H, W, 4)."""
    n, k, _ = pts.shape
    out = np.zeros((H, W, 4), np.float32)
    P = lambda a: np.ascontiguousarray(a, np.float32).ctypes.data_as(ctypes.POINTER(ctypes.c_float))
    keep = [np.ascontiguousarray(a, np.float32) for a in (pts, hsv, rad_log, opaque)]
    r = _lib().mp_paint(W, H, brush_json(brush), n, k, *[a.ctypes.data_as(ctypes.POINTER(ctypes.c_float)) for a in keep], ctypes.c_float(dt),
                        out.ctypes.data_as(ctypes.POINTER(ctypes.c_float)))
    if r != 0:
        raise RuntimeError(f"mp_paint failed ({r})")
    return out


def flow_field(img, sigma=2.0, block=9):
    """Unit vectors along the local edges (H, W, 2) and coherence (H, W)."""
    g = cv2.cvtColor(img.astype(np.float32), cv2.COLOR_RGB2GRAY)
    g = cv2.GaussianBlur(g, (0, 0), sigma)
    ev = cv2.cornerEigenValsAndVecs(g, block, 3)
    l1, l2 = ev[..., 0], ev[..., 1]
    d = ev[..., 4:6]                                             # eigenvector of the smaller eigenvalue = along the edge
    coh = (l1 - l2) / (l1 + l2 + 1e-8)
    return d, np.clip(coh, 0, 1)


def overpaint(img, q=1.0, brush="classic/impressionism", spacing=15.0, radius=9.0, blend=0.32, seed=1, npts=5, opaque=0.85, edge_keep=0.85, default_angle=-0.35):
    """img: float RGB 0..1 (H, W, 3, display-referred). Returns the painted frame."""
    H, W = img.shape[:2]
    rng = np.random.default_rng(seed)
    sp, rad = spacing * q, radius * q
    gx = np.arange(sp / 2, W, sp); gy = np.arange(sp / 2, H, sp)
    X, Y = np.meshgrid(gx, gy)
    X = (X + rng.uniform(-sp / 2, sp / 2, X.shape)).ravel(); Y = (Y + rng.uniform(-sp / 2, sp / 2, Y.shape)).ravel()
    order = rng.permutation(len(X)); X, Y = X[order], Y[order]
    xi = np.clip(X.astype(int), 0, W - 1); yi = np.clip(Y.astype(int), 0, H - 1)
    d, coh = flow_field(img, sigma=1.5 * q + 0.5, block=int(max(3, round(7 * q)) | 1))
    dflt = np.array([np.cos(default_angle), np.sin(default_angle)], np.float32)
    dv = d[yi, xi]
    c = coh[yi, xi][:, None]
    dv = dv * np.sign((dv * dflt).sum(1, keepdims=True) + 1e-9)    # consistent orientation
    dv = dv * c + dflt[None] * (1 - c) * 0.6
    dv /= np.linalg.norm(dv, axis=1, keepdims=True) + 1e-9
    ang = rng.normal(0, 0.18, len(X))
    ca, sa = np.cos(ang), np.sin(ang)
    dv = np.stack([dv[:, 0] * ca - dv[:, 1] * sa, dv[:, 0] * sa + dv[:, 1] * ca], 1)
    step = rad * 0.85
    t = (np.arange(npts) - (npts - 1) / 2.0)[None, :, None]
    pts = np.zeros((len(X), npts, 3), np.float32)
    pts[..., 0] = X[:, None] + dv[:, None, 0] * t[..., 0] * step
    pts[..., 1] = Y[:, None] + dv[:, None, 1] * t[..., 0] * step
    pts[..., 2] = (0.35 + 0.65 * np.sin(np.linspace(0.15, 1, npts) * np.pi))[None]
    soft = cv2.GaussianBlur(img.astype(np.float32), (0, 0), max(1.0, rad * 0.45))
    col = soft[yi, xi]
    hsv = cv2.cvtColor(col.reshape(-1, 1, 3).astype(np.float32), cv2.COLOR_RGB2HSV).reshape(-1, 3)
    hsv[:, 0] /= 360.0
    rl = np.log(np.maximum(rad * rng.uniform(0.8, 1.25, len(X)), 0.5))
    rgba = paint_strokes(W, H, brush, pts, hsv, rl, np.full(len(X), opaque))
    # keep crisp where the render has detail (facet edges, whiskers, eyes, silhouettes)
    g = cv2.cvtColor(img.astype(np.float32), cv2.COLOR_RGB2GRAY)
    gm = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3))
    e = cv2.GaussianBlur(gm, (0, 0), rad * 0.6)
    w = blend * (1 - edge_keep * np.clip(e / 0.22, 0, 1))
    a = rgba[..., 3:4] * w[..., None]
    return np.clip(img * (1 - a) + rgba[..., :3] * w[..., None], 0, 1)
