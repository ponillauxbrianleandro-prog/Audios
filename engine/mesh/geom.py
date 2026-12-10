"""Faceted primitives built by code (non-shared vertices => flat facets): icosphere/ellipsoid, lofted tube, box, quad, shard blades.

Every builder returns a *soup* (see raster.py). Colours: pass a constant, an (n,3) per-corner array or a callable colfn(P_corners) -> (n,3).
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from .raster import make_soup


def _norm(v, axis=-1):
    return v / np.maximum(np.linalg.norm(v, axis=axis, keepdims=True), 1e-9)


@lru_cache(maxsize=8)
def _ico(subdiv: int):
    t = (1 + 5 ** 0.5) / 2
    V = np.array([(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)], np.float64)
    F = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2),
                  (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)], np.int64)
    V = _norm(V)
    for _ in range(subdiv):
        cache, nv, nf = {}, list(V), []

        def mid(a, b):
            k = (min(a, b), max(a, b))
            if k not in cache:
                nv.append(_norm((nv[a] + nv[b]) / 2)); cache[k] = len(nv) - 1
            return cache[k]
        for a, b, c in F:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nf += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        V, F = np.array(nv), np.array(nf)
    return V, F


def _colours(col, P):
    n = P.shape[0]
    if callable(col):
        return np.asarray(col(P.reshape(-1, 3)), np.float32).reshape(n, 3, 3)
    c = np.asarray(col, np.float32)
    if c.ndim == 0:
        c = np.full(3, c, np.float32)
    if c.ndim == 1:
        return np.broadcast_to(c, (n, 3, 3)).copy()
    if c.ndim == 2 and c.shape[0] == n:                                    # one colour per triangle
        return np.repeat(c[:, None, :], 3, 1)
    return c.reshape(n, 3, 3)


def ellipsoid(centre, axes=(1, 1, 1), R=None, subdiv=2, jitter=0.0, seed=0, warp=None, col=0.5, mat=0, gid=0, smooth=False, em=0.0, ex=0.0, uvfn=None):
    """Faceted ellipsoid. `axes` semi-axes in local x,y,z, `R` (3,3) local->world, `warp(unit_vertices)->local_vertices` sculpts the shape (head bumps).
    smooth=True stores vertex normals (eyes etc.)."""
    V, F = _ico(subdiv)
    V = V.copy()
    if jitter:
        rng = np.random.default_rng(seed)
        V = V * (1 + jitter * (rng.random(len(V)) - 0.5) * 2)[:, None]
    L = warp(V) if warp is not None else V * np.asarray(axes, np.float64)
    R = np.eye(3) if R is None else np.asarray(R, np.float64)
    W = L @ R.T + np.asarray(centre, np.float64)
    P = W[F].astype(np.float32)
    N = None
    if smooth:
        # smooth normals from the (warped) surface: gradient of the ellipsoid, falling back to radial for warped shapes
        Nl = _norm(V / (np.asarray(axes, np.float64) ** 2)) if warp is None else _norm(V)
        N = (Nl @ R.T)[F].astype(np.float32)
    uv = None
    if uvfn is not None:
        uv = uvfn(L[F].reshape(-1, 3)).reshape(len(F), 3, 2)
    return make_soup(P, _colours(col, P), N, uv, mat, gid, em, ex)


class LoftInfo:
    """Rings of a lofted tube, so other things (tufts, whiskers...) can be anchored on its surface: surface(s, phi) -> point, outward normal."""

    def __init__(self, c, X, Y, rx, ry, jit):
        self.c, self.X, self.Y, self.rx, self.ry, self.jit = c, X, Y, rx, ry, jit
        self.n = len(c)

    def surface(self, s, phi, off=0.0):
        s = np.clip(np.asarray(s, np.float64), 0, 1) * (self.n - 1)
        i = np.minimum(s.astype(int), self.n - 2); f = (s - i)[..., None]
        L = lambda a: a[i] * (1 - f) + a[i + 1] * f
        c, X, Y = L(self.c), L(self.X), L(self.Y)
        rx, ry = L(self.rx[:, None])[..., 0], L(self.ry[:, None])[..., 0]
        cp, sp = np.cos(phi), np.sin(phi)
        p = c + (rx * cp)[..., None] * X + (ry * sp)[..., None] * Y
        nrm = _norm((cp / np.maximum(rx, 1e-6))[..., None] * X + (sp / np.maximum(ry, 1e-6))[..., None] * Y)
        return (p + nrm * off).astype(np.float32), nrm.astype(np.float32)


def frames(c, hint=(0, 1, 0)):
    """Per-ring orthonormal frames around a polyline: tangent t, Y (closest to `hint`), X = t x Y."""
    c = np.asarray(c, np.float64)
    t = np.zeros_like(c)
    t[1:-1] = c[2:] - c[:-2]; t[0] = c[1] - c[0]; t[-1] = c[-1] - c[-2]
    t = _norm(t)
    h = np.asarray(hint, np.float64)
    h = np.broadcast_to(h, c.shape).copy()
    bad = np.abs((h * t).sum(1)) > 0.97
    h[bad] = np.array([0, 0, 1.0])
    Y = _norm(h - (h * t).sum(1, keepdims=True) * t)
    X = _norm(np.cross(t, Y))
    return t, X, Y


def loft(centres, rx, ry, hint=(0, 1, 0), sides=8, jitter=0.0, seed=0, col=0.5, mat=0, gid=0, cap0=True, cap1=True, phase=0.0, em=0.0, ex=0.0, X=None, Y=None):
    """Tube through `centres` (n,3) with elliptical rings of semi-axes rx (along X) and ry (along Y). Returns (soup, LoftInfo)."""
    c = np.asarray(centres, np.float64)
    n = len(c)
    rx = np.broadcast_to(np.asarray(rx, np.float64), (n,)).copy(); ry = np.broadcast_to(np.asarray(ry, np.float64), (n,)).copy()
    t, X0, Y0 = frames(c, hint)
    if X is not None:
        X0, Y0 = np.asarray(X, np.float64), np.asarray(Y, np.float64)
    rng = np.random.default_rng(seed)
    jit = 1 + jitter * (rng.random((n, sides)) - 0.5) * 2 if jitter else np.ones((n, sides))
    phi = np.linspace(0, 2 * np.pi, sides, endpoint=False) + phase
    ring = (c[:, None, :] + (rx[:, None] * np.cos(phi)[None] * jit)[..., None] * X0[:, None, :] + (ry[:, None] * np.sin(phi)[None] * jit)[..., None] * Y0[:, None, :])
    tris = []
    j1 = (np.arange(sides) + 1) % sides
    a = ring[:-1][:, :, None, :]                                       # (n-1, sides, 1, 3)
    for i in range(n - 1):
        A, B = ring[i], ring[i + 1]
        tris.append(np.stack([A, B, A[j1]], 1)); tris.append(np.stack([A[j1], B, B[j1]], 1))
    if cap0:
        tris.append(np.stack([np.repeat(c[:1] - t[0] * 0.2 * min(rx[0], ry[0]) * 0, sides, 0), ring[0][j1], ring[0]], 1))
    if cap1:
        tris.append(np.stack([np.repeat(c[-1:], sides, 0), ring[-1], ring[-1][j1]], 1))
    P = np.concatenate(tris).astype(np.float32)
    return make_soup(P, _colours(col, P), None, None, mat, gid, em, ex), LoftInfo(c, X0, Y0, rx, ry, jit)


def box(centre, size, R=None, col=0.5, mat=0, gid=0, em=0.0, ex=0.0, faces=(1, 1, 1, 1, 1, 1)):
    """Axis-aligned (or rotated by R) box; faces order: +x,-x,+y,-y,+z,-z."""
    hx, hy, hz = np.asarray(size, np.float64) / 2
    V = np.array([(sx * hx, sy * hy, sz * hz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], np.float64)
    idx = {(-1, -1, -1): 0, (-1, -1, 1): 1, (-1, 1, -1): 2, (-1, 1, 1): 3, (1, -1, -1): 4, (1, -1, 1): 5, (1, 1, -1): 6, (1, 1, 1): 7}
    quads = [((1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)), ((-1, -1, 1), (-1, 1, 1), (-1, 1, -1), (-1, -1, -1)),
             ((-1, 1, -1), (-1, 1, 1), (1, 1, 1), (1, 1, -1)), ((-1, -1, 1), (-1, -1, -1), (1, -1, -1), (1, -1, 1)),
             ((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)), ((1, -1, -1), (-1, -1, -1), (-1, 1, -1), (1, 1, -1))]
    R = np.eye(3) if R is None else np.asarray(R, np.float64)
    tris = []
    for q, on in zip(quads, faces):
        if not on:
            continue
        p = [V[idx[k]] @ R.T + np.asarray(centre) for k in q]
        tris += [np.stack([p[0], p[1], p[2]]), np.stack([p[0], p[2], p[3]])]
    P = np.array(tris, np.float32)
    return make_soup(P, _colours(col, P), None, None, mat, gid, em, ex)


def quad(p0, p1, p2, p3, col=0.5, mat=0, gid=0, em=0.0, ex=0.0, uv=None):
    P = np.array([[p0, p1, p2], [p0, p2, p3]], np.float32)
    U = None if uv is None else np.array([[uv[0], uv[1], uv[2]], [uv[0], uv[2], uv[3]]], np.float32)
    return make_soup(P, _colours(col, P), None, U, mat, gid, em, ex)


def quads(p0, p1, p2, p3, col=0.5, mat=0, gid=0, em=0.0, ex=0.0, uv=None):
    """Vectorised quads: p0..p3 are (n,3)."""
    p0, p1, p2, p3 = [np.asarray(p, np.float32).reshape(-1, 3) for p in (p0, p1, p2, p3)]
    n = len(p0)
    P = np.concatenate([np.stack([p0, p1, p2], 1), np.stack([p0, p2, p3], 1)])
    c = np.asarray(col, np.float32)
    C = None
    if c.ndim == 2 and c.shape[0] == n:
        C = np.concatenate([np.repeat(c[:, None], 3, 1)] * 2)
    elif callable(col):
        C = _colours(col, P)
    else:
        C = _colours(col, P)
    U = None
    if uv is not None:
        uv = np.asarray(uv, np.float32)
        if uv.ndim == 2:
            uv = np.broadcast_to(uv, (n, 4, 2))
        U = np.concatenate([uv[:, [0, 1, 2]], uv[:, [0, 2, 3]]])
    ids = lambda v, dt: np.tile(np.asarray(v, dt), 2) if np.ndim(v) else v
    return make_soup(P, C, None, U, mat, ids(gid, np.int32), em if np.ndim(em) == 0 else np.tile(em, 2), ex)


def blades(base, direction, nrm, length, width, bend, ring_cols, segs=3, ridge=0.35, mat=1, gid=None, em=0.0, taper=1.2):
    """Folded shard tufts. base,direction,nrm (n,3); length,width (n,); bend (n,3) displacement of the tip; ring_cols (n,segs+1,3) linear rgb per ring.
    Each blade is a strip with a raised centre ridge (two facets per side => crisp, hand-faceted tuft). Returns a soup."""
    base = np.asarray(base, np.float64); n = len(base)
    d = _norm(np.asarray(direction, np.float64)); nr = _norm(np.asarray(nrm, np.float64))
    side = _norm(np.cross(d, nr))
    length = np.asarray(length, np.float64)[:, None]; width = np.asarray(width, np.float64)[:, None]
    bend = np.asarray(bend, np.float64)
    s = np.linspace(0, 1, segs + 1)[None, :, None]                              # (1, K, 1)
    cl = base[:, None, :] + d[:, None, :] * length[:, :, None] * s + bend[:, None, :] * s ** 2
    w = width[:, :, None] * (1 - s ** taper) * 0.5
    w[:, -1] = 0
    # ridge direction: perpendicular to the blade plane, toward the surface normal
    up = _norm(np.cross(side, d))
    up = up * np.sign((up * nr).sum(1, keepdims=True) + 1e-9)
    Lk = cl - side[:, None, :] * w
    Rk = cl + side[:, None, :] * w
    Mk = cl + up[:, None, :] * (w * 2 * ridge)
    tris, cols, k = [], [], np.arange(segs)
    A = lambda X: X[:, k]; B = lambda X: X[:, k + 1]
    Lc, Mc, Rc = Lk, Mk, Rk
    for (a, b, c) in (((Lc, 0), (Mc, 0), (Lc, 1)), ((Mc, 0), (Mc, 1), (Lc, 1)), ((Mc, 0), (Rc, 0), (Mc, 1)), ((Rc, 0), (Rc, 1), (Mc, 1))):
        pts = [(X[:, k + o]) for (X, o) in (a, b, c)]                          # three (n, segs, 3)
        tris.append(np.stack(pts, 2).reshape(-1, 3, 3))
        rc = [ring_cols[:, k + o] for (X, o) in (a, b, c)]
        cols.append(np.stack(rc, 2).reshape(-1, 3, 3))
    # reorder so that blade index stays grouped: shapes are (n*segs) per face type; build gid accordingly
    P = np.concatenate(tris).astype(np.float32)
    C = np.concatenate(cols).astype(np.float32)
    g = np.tile(np.repeat(np.arange(n, dtype=np.int32) if gid is None else np.asarray(gid, np.int32), segs), 4)
    return make_soup(P, C, None, None, mat, g, em, 0.0)
