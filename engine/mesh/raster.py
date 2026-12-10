"""Perspective triangle rasteriser (visibility buffer) in numba.

A *soup* is a dict of per-triangle arrays: P (T,3,3) world positions, C (T,3,3) linear rgb per corner, N (T,3,3) vertex normals (zeros = flat),
UV (T,3,2), mat (T,) int16, gid (T,) int32 (group / tuft id), em (T,) float32 (emissive strength), ex (T,) float32 (free parameter).
Everything is double sided; shading flips the normal toward the viewer.
"""
from __future__ import annotations

import numba as nb
import numpy as np

KEYS = ("P", "C", "N", "UV", "mat", "gid", "em", "ex")


def empty_soup() -> dict:
    return dict(P=np.zeros((0, 3, 3), np.float32), C=np.zeros((0, 3, 3), np.float32), N=np.zeros((0, 3, 3), np.float32), UV=np.zeros((0, 3, 2), np.float32),
                mat=np.zeros(0, np.int16), gid=np.zeros(0, np.int32), em=np.zeros(0, np.float32), ex=np.zeros(0, np.float32))


def make_soup(P, C=None, N=None, UV=None, mat=0, gid=0, em=0.0, ex=0.0) -> dict:
    P = np.asarray(P, np.float32).reshape(-1, 3, 3)
    T = len(P)
    C = np.full((T, 3, 3), 0.5, np.float32) if C is None else np.asarray(C, np.float32).reshape(T, 3, 3)
    N = np.zeros((T, 3, 3), np.float32) if N is None else np.asarray(N, np.float32).reshape(T, 3, 3)
    UV = np.zeros((T, 3, 2), np.float32) if UV is None else np.asarray(UV, np.float32).reshape(T, 3, 2)
    f = lambda v, dt: np.full(T, v, dt) if np.ndim(v) == 0 else np.asarray(v, dt)
    return dict(P=P, C=C, N=N, UV=UV, mat=f(mat, np.int16), gid=f(gid, np.int32), em=f(em, np.float32), ex=f(ex, np.float32))


def concat(*soups) -> dict:
    soups = [s for s in soups if s is not None and len(s["P"])]
    if not soups:
        return empty_soup()
    return {k: np.concatenate([s[k] for s in soups]) for k in KEYS}


def face_normals(P: np.ndarray) -> np.ndarray:
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    l = np.linalg.norm(n, axis=1, keepdims=True)
    return (n / np.maximum(l, 1e-9)).astype(np.float32)


class Cam:
    """Pinhole camera. fov = vertical field of view in degrees. Units are the scene's (centimetres)."""

    def __init__(self, pos, target, w, h, fov=40.0, up=(0, 1, 0), near=4.0, far=60000.0, roll=0.0, shift=(0.0, 0.0)):
        self.pos = np.asarray(pos, np.float64)
        f = np.asarray(target, np.float64) - self.pos
        f /= np.linalg.norm(f)
        r = np.cross(f, np.asarray(up, np.float64)); r /= np.linalg.norm(r)
        u = np.cross(r, f)
        if roll:
            c, s = np.cos(roll), np.sin(roll)
            r, u = c * r + s * u, -s * r + c * u
        self.f, self.r, self.u = f, r, u
        self.w, self.h, self.fov, self.near, self.far = w, h, fov, near, far
        self.fpx = (h / 2) / np.tan(np.radians(fov) / 2)
        self.cx, self.cy = w / 2 + shift[0], h / 2 + shift[1]

    def scaled(self, k: float) -> "Cam":
        c = Cam.__new__(Cam)
        c.__dict__.update(self.__dict__)
        c.w, c.h = int(round(self.w * k)), int(round(self.h * k))
        c.fpx, c.cx, c.cy = self.fpx * k, self.cx * k, self.cy * k
        return c

    def to_cam(self, P):
        d = np.asarray(P, np.float64) - self.pos
        return np.stack([d @ self.r, d @ self.u, d @ self.f], -1)

    def project(self, P):
        c = self.to_cam(P)
        z = np.maximum(c[..., 2], 1e-6)
        return np.stack([self.cx + self.fpx * c[..., 0] / z, self.cy - self.fpx * c[..., 1] / z, c[..., 2]], -1)


def clip_near(S: dict, cam: Cam) -> dict:
    """Drop triangles behind the near plane and split the ones that straddle it (attributes interpolated)."""
    zc = cam.to_cam(S["P"].reshape(-1, 3))[:, 2].reshape(-1, 3)
    inside = zc > cam.near
    n_in = inside.sum(1)
    keep = n_in == 3
    if (n_in == 3).all():
        return S
    out = {k: [S[k][keep]] for k in KEYS}
    for t in np.nonzero((n_in == 1) | (n_in == 2))[0]:
        ins = [i for i in range(3) if inside[t, i]]
        outs = [i for i in range(3) if not inside[t, i]]

        def cut(a, b):                                     # point on edge a(inside)->b(outside) at the near plane
            s = (zc[t, a] - cam.near) / (zc[t, a] - zc[t, b])
            return s
        poly = []                                          # list of (corner arrays dict) for the clipped polygon, in order
        order = [0, 1, 2]
        verts = []
        for i in range(3):
            j = (i + 1) % 3
            if inside[t, i]:
                verts.append((i, None))
            if inside[t, i] != inside[t, j]:
                a, b = (i, j) if inside[t, i] else (j, i)
                verts.append((a, (b, cut(a, b))))
        def corner(v, key):
            a, cb = v
            base = S[key][t, a]
            if cb is None:
                return base
            b, s = cb
            return base + (S[key][t, b] - base) * s
        tris = [(0, 1, 2)] if len(verts) == 3 else [(0, 1, 2), (0, 2, 3)]
        for tri in tris:
            for k in ("P", "C", "N", "UV"):
                out[k].append(np.stack([corner(verts[i], k) for i in tri])[None].astype(np.float32))
            for k in ("mat", "gid", "em", "ex"):
                out[k].append(S[k][t:t + 1])
    return {k: np.concatenate(v) for k, v in out.items()}


@nb.njit(parallel=True, fastmath=True, cache=True)
def _raster(sx, zc, W, H, ortho, depth, tid, b1, b2, nband):
    T = sx.shape[0]
    bh = (H + nband - 1) // nband
    for band in nb.prange(nband):
        y0, y1 = band * bh, min(H, (band + 1) * bh)
        for i in range(T):
            x0, ya, x1, yb, x2, yc = sx[i, 0, 0], sx[i, 0, 1], sx[i, 1, 0], sx[i, 1, 1], sx[i, 2, 0], sx[i, 2, 1]
            ymin = min(ya, yb, yc); ymax = max(ya, yb, yc)
            if ymax < y0 or ymin > y1:
                continue
            xmin = min(x0, x1, x2); xmax = max(x0, x1, x2)
            if xmax < 0 or xmin > W:
                continue
            den = (yb - yc) * (x0 - x2) + (x2 - x1) * (ya - yc)
            if abs(den) < 1e-9:
                continue
            inv = 1.0 / den
            xa = max(0, int(np.floor(xmin))); xe = min(W - 1, int(np.ceil(xmax)))
            ys = max(y0, int(np.floor(ymin))); ye = min(y1 - 1, int(np.ceil(ymax)))
            z0, z1, z2 = zc[i, 0], zc[i, 1], zc[i, 2]
            iz0, iz1, iz2 = 1.0 / z0, 1.0 / z1, 1.0 / z2
            for y in range(ys, ye + 1):
                py = y + 0.5
                for x in range(xa, xe + 1):
                    px = x + 0.5
                    l0 = ((yb - yc) * (px - x2) + (x2 - x1) * (py - yc)) * inv
                    l1 = ((yc - ya) * (px - x2) + (x0 - x2) * (py - yc)) * inv
                    l2 = 1.0 - l0 - l1
                    if l0 < -1e-5 or l1 < -1e-5 or l2 < -1e-5:
                        continue
                    if ortho:
                        z = l0 * z0 + l1 * z1 + l2 * z2
                        w1, w2 = l1, l2
                    else:
                        iz = l0 * iz0 + l1 * iz1 + l2 * iz2
                        z = 1.0 / iz
                        w1 = l1 * iz1 * z
                        w2 = l2 * iz2 * z
                    if z < depth[y, x]:
                        depth[y, x] = z
                        tid[y, x] = i
                        b1[y, x] = w1
                        b2[y, x] = w2


class VisBuf:
    def __init__(self, depth, tid, b1, b2):
        self.depth, self.tid, self.b1, self.b2 = depth, tid, b1, b2


def rasterize(S: dict, cam: Cam, nband: int = 32) -> VisBuf:
    """Visibility buffer for `S` seen by `cam` (clipping against the near plane is done here). Returns the soup it actually drew in `.soup`."""
    S = clip_near(S, cam)
    sp = cam.project(S["P"].reshape(-1, 3)).reshape(-1, 3, 3).astype(np.float32)
    H, W = cam.h, cam.w
    depth = np.full((H, W), np.inf, np.float32)
    tid = np.full((H, W), -1, np.int32)
    b1 = np.zeros((H, W), np.float32); b2 = np.zeros((H, W), np.float32)
    ok = (sp[..., 2].min(1) > 0) & (sp[..., 0].max(1) > -2) & (sp[..., 0].min(1) < W + 2) & (sp[..., 1].max(1) > -2) & (sp[..., 1].min(1) < H + 2)
    idx = np.nonzero(ok)[0].astype(np.int32)
    _raster(np.ascontiguousarray(sp[idx, :, :2]), np.ascontiguousarray(sp[idx, :, 2]), W, H, False, depth, tid, b1, b2, nband)
    tid[tid >= 0] = idx[tid[tid >= 0]]                     # back to indices of the clipped soup
    vb = VisBuf(depth, tid, b1, b2)
    vb.soup = S
    return vb


# ----------------------------------------------------------------------------- shadow map (orthographic, depth only)
class LightCam:
    """Orthographic light camera looking along -L (L = direction TO the light) centred on `centre`, covering a square of side 2*radius."""

    def __init__(self, L, centre, radius, res=2048, depth_range=None):
        L = np.asarray(L, np.float64); L /= np.linalg.norm(L)
        up = np.array([0, 1, 0.0]) if abs(L[1]) < 0.95 else np.array([1, 0, 0.0])
        r = np.cross(-L, up); r /= np.linalg.norm(r)
        u = np.cross(r, -L)
        self.L, self.r, self.u, self.f = L, r, u, -L
        self.c = np.asarray(centre, np.float64); self.radius = radius; self.res = res
        self.k = res / (2 * radius)

    def project(self, P):
        d = np.asarray(P, np.float64) - self.c
        return np.stack([self.res / 2 + self.k * (d @ self.r), self.res / 2 - self.k * (d @ self.u), d @ self.f], -1)


def shadow_depth(S: dict, lc: LightCam, nband: int = 16) -> np.ndarray:
    """Depth (distance along the light direction, larger = farther from the light) of the nearest occluder per texel."""
    sp = lc.project(S["P"].reshape(-1, 3)).reshape(-1, 3, 3).astype(np.float32)
    R = lc.res
    ok = (sp[..., 0].max(1) > 0) & (sp[..., 0].min(1) < R) & (sp[..., 1].max(1) > 0) & (sp[..., 1].min(1) < R)
    idx = np.nonzero(ok)[0]
    depth = np.full((R, R), np.inf, np.float32)
    tid = np.full((R, R), -1, np.int32); b1 = np.zeros((R, R), np.float32); b2 = np.zeros((R, R), np.float32)
    _raster(np.ascontiguousarray(sp[idx, :, :2]), np.ascontiguousarray(sp[idx, :, 2] + 1000.0), R, R, True, depth, tid, b1, b2, nband)
    return depth - 1000.0


# ----------------------------------------------------------------------------- SSAO
@nb.njit(parallel=True, fastmath=True, cache=True)
def ssao(depth, fpx, radius_world, strength, nsamp):
    H, W = depth.shape
    out = np.ones((H, W), np.float32)
    golden = 2.39996323
    for y in nb.prange(H):
        for x in range(W):
            z = depth[y, x]
            if not np.isfinite(z):
                continue
            rp = radius_world * fpx / z
            if rp < 1.5:
                continue
            occ = 0.0
            ang0 = ((x * 73856093) ^ (y * 19349663)) % 628 / 100.0
            for k in range(nsamp):
                a = ang0 + k * golden
                r = rp * np.sqrt((k + 0.5) / nsamp)
                xx = int(x + np.cos(a) * r); yy = int(y + np.sin(a) * r)
                if xx < 0 or yy < 0 or xx >= W or yy >= H:
                    continue
                dz = z - depth[yy, xx]
                if dz > 0.02 * z * 0.1 and dz < radius_world * 2.0:
                    occ += 1.0 - dz / (radius_world * 2.0)
            out[y, x] = max(0.0, 1.0 - strength * occ / nsamp)
    return out
