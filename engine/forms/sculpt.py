"""2.5D sculpting core: a z-buffer of swept spheres (numba). Everything the characters are made of comes from here.

A *stroke* is a 3-D polyline with a radius per point (a tube / muscle spindle / fat pad / bone landmark). Strokes are splatted as
spheres into a depth field with a smooth union (so muscles melt into fat and skin instead of looking like separate blobs).
Carving strokes dig sockets/creases, bump strokes add fibres and wrinkles. The result is a field of depth, normals, material ids and
stroke parameters that the painter (materials / strands / facets / brush) turns into light and paint.

Conventions: object space x→right, y→up, z→toward the viewer. Screen space x→right, y→down, z→toward the viewer (bigger = closer).
No downloaded models anywhere: every shape is parameters in code.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numba as nb
import numpy as np

NEG = np.float32(-1e9)


# ----------------------------------------------------------------------------- camera
@dataclass
class Camera:
    yaw: float = 0.0        # radians, turn around the vertical axis (+ = subject turns to its left, toward screen-right)
    pitch: float = 0.0      # radians, + = looking from above
    roll: float = 0.0
    scale: float = 1.0      # pixels per object unit
    cx: float = 0.0         # screen position of the object origin (px)
    cy: float = 0.0

    def R(self) -> np.ndarray:
        cy_, sy_ = np.cos(self.yaw), np.sin(self.yaw)
        cp, sp = np.cos(self.pitch), np.sin(self.pitch)
        cr, sr = np.cos(self.roll), np.sin(self.roll)
        Ry = np.array([[cy_, 0, sy_], [0, 1, 0], [-sy_, 0, cy_]])
        Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
        Rz = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
        return (Rz @ Rx @ Ry).astype(np.float32)

    def project(self, P: np.ndarray) -> np.ndarray:
        """(n,3) object coordinates -> (n,3) screen x, y, z."""
        P = np.asarray(P, np.float32).reshape(-1, 3)
        Q = P @ self.R().T
        return np.stack([self.cx + Q[:, 0] * self.scale, self.cy - Q[:, 1] * self.scale, Q[:, 2] * self.scale], 1).astype(np.float32)

    def project_dir(self, D: np.ndarray) -> np.ndarray:
        D = np.asarray(D, np.float32).reshape(-1, 3)
        Q = D @ self.R().T
        return np.stack([Q[:, 0], -Q[:, 1], Q[:, 2]], 1).astype(np.float32)


# ----------------------------------------------------------------------------- stroke
def catmull(points: np.ndarray, per_seg: int = 8) -> np.ndarray:
    """Smooth a polyline through its control points (Catmull-Rom). points: (n,d) -> (m,d)."""
    P = np.asarray(points, np.float32)
    if len(P) < 3:
        return np.linspace(P[0], P[-1], per_seg + 1).astype(np.float32) if len(P) == 2 else P
    Pp = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    t = np.linspace(0, 1, per_seg, endpoint=False, dtype=np.float32)[:, None]
    for i in range(1, len(Pp) - 2):
        p0, p1, p2, p3 = Pp[i - 1], Pp[i], Pp[i + 1], Pp[i + 2]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-1:])
    return np.vstack(out).astype(np.float32)


@dataclass
class Stroke:
    pts: np.ndarray                  # (n,3) object-space control points
    rad: np.ndarray                  # (n,) radius at each control point (object units)
    mat: int = 0                     # material id
    k: float = 0.0                   # smooth-union softness in object units (0 = hard max)
    mode: str = "add"                # add | carve | bump
    amount: float = 1.0              # carve/bump strength (fraction of the sphere height)
    name: str = ""
    zs: float = 1.0                  # (legacy) z-flattening; prefer `shape`
    shape: tuple = (1.0, 1.0, 1.0)   # ellipsoid semi-axes relative to rad: (along the path, across it, thickness/normal)
    up: tuple = (0.0, 1.0, 0.0)      # reference "up" to build the local frame of the path (across = up x tangent)
    paint: bool = False              # bump/carve only: also writes material/stroke id where the relief is > 30 % of its peak (lips, brows...)
    rot: np.ndarray | None = None    # (3,3) orientation of `fixed` ellipsoids (object axes -> world)
    fixed: bool = False              # True: axes follow object x/y/z instead of the path tangent (anisotropic balls: skull, bellies)
    sid: int = -1                    # assigned by the sculpt
    tag: str = ""                    # free tag (e.g. "muscle", "fat", "bone", "skin") to query later
    tint: tuple | None = None        # (r,g,b[,amount]) multiplicative sRGB tint of this stroke's albedo (rosy cheek, dark socket...)
    extra: dict = field(default_factory=dict)   # free data (e.g. gaze direction for eyes)

    def dense(self, step: float = 0.35):
        """Resample along the tube so consecutive spheres overlap (spacing = step * radius)."""
        c = catmull(np.hstack([self.pts, np.asarray(self.rad, np.float32).reshape(-1, 1)]), 10)
        P, R = c[:, :3], c[:, 3]
        seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
        s = np.concatenate([[0], np.cumsum(seg)])
        if s[-1] < 1e-6:
            return P[:1], R[:1], np.zeros(1, np.float32)
        out_s, acc = [0.0], 0.0
        while acc < s[-1]:
            r = np.interp(acc, s, R)
            acc += max(step * r, 1e-3)
            out_s.append(min(acc, s[-1]))
        out_s = np.unique(np.array(out_s, np.float32))
        Pn = np.stack([np.interp(out_s, s, P[:, i]) for i in range(3)], 1)
        Rn = np.interp(out_s, s, R)
        return Pn.astype(np.float32), Rn.astype(np.float32), (out_s / s[-1]).astype(np.float32)

    def frames(self, P: np.ndarray):
        """Local orthonormal frames (n,3,3) with columns = (tangent, across, normal) along the dense path."""
        n = len(P)
        if self.fixed:
            R0 = np.eye(3, dtype=np.float32) if self.rot is None else np.asarray(self.rot, np.float32)
            return np.tile(R0, (n, 1, 1))
        if n == 1:
            return np.tile(np.eye(3, dtype=np.float32), (n, 1, 1))
        T = np.gradient(P, axis=0)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        up = np.broadcast_to(np.asarray(self.up, np.float32), T.shape).copy()
        B = np.cross(up, T)
        bad = np.linalg.norm(B, axis=1) < 1e-3
        if bad.any():
            B[bad] = np.cross(np.array([0, 0, 1], np.float32), T[bad])
        B /= np.maximum(np.linalg.norm(B, axis=1, keepdims=True), 1e-9)
        N = np.cross(T, B)
        return np.stack([T, B, N], axis=2).astype(np.float32)


# ----------------------------------------------------------------------------- kernels
@nb.njit(cache=True, fastmath=True)
def _ell_setup(M):
    """Pre-compute the projection of an ellipsoid p = c + M u (|u|=1) onto the screen: pinv(A), null vector n, z-row."""
    a0 = M[0]
    a1 = M[1]
    g00 = a0[0] * a0[0] + a0[1] * a0[1] + a0[2] * a0[2]
    g01 = a0[0] * a1[0] + a0[1] * a1[1] + a0[2] * a1[2]
    g11 = a1[0] * a1[0] + a1[1] * a1[1] + a1[2] * a1[2]
    det = g00 * g11 - g01 * g01
    if det < 1e-12:
        det = 1e-12
    i00, i01, i11 = g11 / det, -g01 / det, g00 / det
    P = np.empty((3, 2), np.float32)
    for k in range(3):
        P[k, 0] = a0[k] * i00 + a1[k] * i01
        P[k, 1] = a0[k] * i01 + a1[k] * i11
    n = np.array([a0[1] * a1[2] - a0[2] * a1[1], a0[2] * a1[0] - a0[0] * a1[2], a0[0] * a1[1] - a0[1] * a1[0]], np.float32)
    nn = n[0] * n[0] + n[1] * n[1] + n[2] * n[2]
    hx = np.sqrt(a0[0] * a0[0] + a0[1] * a0[1] + a0[2] * a0[2])
    hy = np.sqrt(a1[0] * a1[0] + a1[1] * a1[1] + a1[2] * a1[2])
    return P, n, nn, hx, hy


@nb.njit(cache=True, fastmath=True)
def _splat_add(z, mat, sid, sp, cx, cy, cz, M, spar, mat_id, sid_id, k):
    h, w = z.shape
    for i in range(cx.shape[0]):
        P, n, nn, hx, hy = _ell_setup(M[i])
        mz = M[i][2]
        zc = mz[0] * n[0] + mz[1] * n[1] + mz[2] * n[2]
        zt_scale = abs(zc) / max(nn, 1e-12) ** 0.5 / max(nn, 1e-12) ** 0.5     # |mz.n|/|n|^2 * sqrt(1-rho2)*|n|  -> handled below
        x0 = max(0, int(cx[i] - hx))
        x1 = min(w - 1, int(cx[i] + hx) + 1)
        y0 = max(0, int(cy[i] - hy))
        y1 = min(h - 1, int(cy[i] + hy) + 1)
        for y in range(y0, y1 + 1):
            dy = y - cy[i]
            for x in range(x0, x1 + 1):
                dx = x - cx[i]
                ux = P[0, 0] * dx + P[0, 1] * dy
                uy = P[1, 0] * dx + P[1, 1] * dy
                uz = P[2, 0] * dx + P[2, 1] * dy
                r2 = ux * ux + uy * uy + uz * uz
                if r2 >= 1.0:
                    continue
                t = np.sqrt((1.0 - r2) / nn)
                zz = cz[i] + (mz[0] * ux + mz[1] * uy + mz[2] * uz) + abs(t * zc)
                a = z[y, x]
                if a < -1e8:
                    z[y, x] = zz
                    mat[y, x] = mat_id
                    sid[y, x] = sid_id
                    sp[y, x] = spar[i]
                    continue
                diff = zz - a
                if diff >= k:
                    z[y, x] = zz
                    mat[y, x] = mat_id
                    sid[y, x] = sid_id
                    sp[y, x] = spar[i]
                elif diff > -k and k > 0:
                    tt = (k - abs(diff)) / k
                    z[y, x] = max(a, zz) + 0.25 * k * tt * tt
                    if diff > 0:
                        mat[y, x] = mat_id
                        sid[y, x] = sid_id
                        sp[y, x] = spar[i]


@nb.njit(cache=True, fastmath=True)
def _splat_relief(tmp, z, cx, cy, cz, M, amount):
    """Relief of one stroke: max over the path of amount * thickness * bell(rho) (written into the scratch buffer `tmp`, only where the surface exists)."""
    h, w = z.shape
    for i in range(cx.shape[0]):
        P, n, nn, hx, hy = _ell_setup(M[i])
        mz = M[i][2]
        zc = abs(mz[0] * n[0] + mz[1] * n[1] + mz[2] * n[2]) / max(nn, 1e-12) ** 0.5
        x0 = max(0, int(cx[i] - hx))
        x1 = min(w - 1, int(cx[i] + hx) + 1)
        y0 = max(0, int(cy[i] - hy))
        y1 = min(h - 1, int(cy[i] + hy) + 1)
        for y in range(y0, y1 + 1):
            dy = y - cy[i]
            for x in range(x0, x1 + 1):
                if z[y, x] < -1e8:
                    continue
                dx = x - cx[i]
                ux = P[0, 0] * dx + P[0, 1] * dy
                uy = P[1, 0] * dx + P[1, 1] * dy
                uz = P[2, 0] * dx + P[2, 1] * dy
                r2 = ux * ux + uy * uy + uz * uz
                if r2 >= 1.0:
                    continue
                t = 1.0 - r2
                v = amount * zc * t * t
                if v > tmp[y, x]:
                    tmp[y, x] = v


@nb.njit(cache=True, fastmath=True, parallel=True)
def _shadow(z, lx, ly, lz, steps, step_px):
    """Heightfield cast shadow. Light direction points TOWARD the light: (lx, ly) in screen px per step, lz = z-gain per step."""
    h, w = z.shape
    out = np.ones((h, w), np.float32)
    for y in nb.prange(h):
        for x in range(w):
            z0 = z[y, x]
            if z0 < -1e8:
                continue
            for s in range(1, steps):
                xx = x + lx * s * step_px
                yy = y + ly * s * step_px
                if xx < 0 or yy < 0 or xx >= w - 1 or yy >= h - 1:
                    break
                zz = z[int(yy), int(xx)]
                if zz > -1e8 and zz > z0 + lz * s * step_px + 1.0:
                    # soft: more occlusion the more the blocker pokes above the ray
                    over = (zz - (z0 + lz * s * step_px)) / (6.0 + 0.6 * s * step_px)
                    v = 1.0 - min(1.0, over)
                    if v < out[y, x]:
                        out[y, x] = v
    return out


# ----------------------------------------------------------------------------- field
class Field:
    """Depth/normal/material buffers for one camera view."""

    def __init__(self, h: int, w: int, cam: Camera):
        self.h, self.w, self.cam = h, w, cam
        self.z = np.full((h, w), NEG, np.float32)
        self.mat = np.zeros((h, w), np.int16)
        self.sid = np.full((h, w), -1, np.int32)
        self.sp = np.zeros((h, w), np.float32)
        self.strokes: list[Stroke] = []
        self._normal = None

    # ---- building
    accept = None            # optional predicate(Stroke)->bool: lets the painter build the same figure in stages (block-in, construction...)

    def add(self, st: Stroke) -> Stroke:
        if self.accept is not None and not self.accept(st):
            st.sid = -2
            return st
        st.sid = len(self.strokes)
        self.strokes.append(st)
        P, R, S = st.dense(0.10 if st.mode == "add" else 0.05)
        Fr = st.frames(P)                                              # (n,3,3) columns T, B, N
        sh = np.array([st.shape[0], st.shape[1], st.shape[2] * st.zs], np.float32)
        Mobj = Fr * (R[:, None, None] * sh[None, None, :])             # scale columns: semi-axes in object units
        flip = np.diag([1, -1, 1]).astype(np.float32)
        Msc = (flip @ self.cam.R())[None] @ Mobj * self.cam.scale      # to screen (px), (n,3,3)
        Q = self.cam.project(P)
        Msc = np.ascontiguousarray(Msc, np.float32)
        if st.mode == "add":
            _splat_add(self.z, self.mat, self.sid, self.sp, Q[:, 0].copy(), Q[:, 1].copy(), Q[:, 2].copy(), Msc, S,
                       np.int16(st.mat), np.int32(st.sid), np.float32(st.k * self.cam.scale))
        else:
            tmp = np.zeros_like(self.z)
            _splat_relief(tmp, self.z, Q[:, 0].copy(), Q[:, 1].copy(), Q[:, 2].copy(), Msc, np.float32(st.amount))
            m = tmp > 0
            self.z[m] += (-1.0 if st.mode == "carve" else 1.0) * tmp[m]
            if st.paint and m.any():
                pk = tmp.max()
                mm = tmp > 0.3 * pk
                self.mat[mm] = st.mat
                self.sid[mm] = st.sid
                self.sp[mm] = 0.5
        self._normal = None
        return st

    def tube(self, pts, rad, mat=0, k=0.0, name="", tag="", zs=1.0, **kw):
        pts = np.asarray(pts, np.float32)
        rad = np.broadcast_to(np.asarray(rad, np.float32), (len(pts),)).copy() if np.ndim(rad) == 0 else np.asarray(rad, np.float32)
        return self.add(Stroke(pts, rad, mat=mat, k=k, name=name, tag=tag, zs=zs, **kw))

    def ball(self, c, r, mat=0, k=0.0, name="", tag="", zs=1.0, mode="add", amount=1.0, **kw):
        c = np.asarray(c, np.float32).reshape(1, 3)
        return self.add(Stroke(np.vstack([c, c + np.array([[0, 0, 1e-3]], np.float32)]), np.array([r, r], np.float32), mat=mat, k=k, name=name, tag=tag, zs=zs, mode=mode, amount=amount, **kw))

    # ---- queries
    @property
    def alpha(self) -> np.ndarray:
        m = (self.z > -1e8).astype(np.float32)
        return cv2.GaussianBlur(m, (0, 0), 0.7)

    @property
    def mask(self) -> np.ndarray:
        return self.z > -1e8

    def zfill(self) -> np.ndarray:
        """Depth with the background filled just below the lowest surface (so gradients at the silhouette are finite)."""
        m = self.mask
        if not m.any():
            return np.zeros_like(self.z)
        lo = float(self.z[m].min()) - 30.0
        zz = np.where(m, self.z, lo).astype(np.float32)
        return zz

    def normals(self, smooth: float = 0.8) -> np.ndarray:
        if self._normal is not None:
            return self._normal
        zz = self.zfill()
        if smooth > 0:
            zz = cv2.GaussianBlur(zz, (0, 0), smooth)
        dzdx = cv2.Sobel(zz, cv2.CV_32F, 1, 0, ksize=3) / 8.0
        dzdy = cv2.Sobel(zz, cv2.CV_32F, 0, 1, ksize=3) / 8.0
        n = np.stack([-dzdx, -dzdy, np.ones_like(zz)], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        self._normal = n.astype(np.float32)
        return self._normal

    def depth01(self) -> np.ndarray:
        """0 = closest, 1 = farthest (what engine.light.GBuf expects)."""
        m = self.mask
        zmin, zmax = float(self.z[m].min()), float(self.z[m].max())
        d = 1 - (self.z - zmin) / max(zmax - zmin, 1e-3)
        return np.where(m, np.clip(d, 0, 1), 1.0).astype(np.float32)

    def ao(self, radii=(4, 12, 36), gain=(0.9, 0.7, 0.5)) -> np.ndarray:
        """Cavity occlusion: how far a point sits below the blurred surface around it, over several scales."""
        zz = self.zfill()
        occ = np.zeros_like(zz)
        for s, g in zip(radii, gain):
            occ += g * np.clip((cv2.GaussianBlur(zz, (0, 0), s) - zz) / (s * 0.9), 0, 1)
        return np.clip(1 - occ / sum(gain) * 1.35, 0, 1).astype(np.float32)

    def shadow(self, light_dir_view, steps=70, step_px=2.5) -> np.ndarray:
        """Cast shadow of the key light. light_dir_view = vector TOWARD the light in screen space (x right, y down, z to viewer)."""
        L = np.asarray(light_dir_view, np.float32)
        L = L / np.linalg.norm(L)
        # march in screen xy; z rises by lz/|lxy| per px
        lxy = np.hypot(L[0], L[1]) + 1e-6
        return _shadow(self.zfill(), float(L[0] / lxy), float(L[1] / lxy), float(L[2] / lxy), int(steps), float(step_px))

    def edge_distance(self) -> np.ndarray:
        """Distance (px) to the silhouette, inside the shape (0 at the edge)."""
        return cv2.distanceTransform(self.mask.astype(np.uint8), cv2.DIST_L2, 5)

    def silhouette(self) -> np.ndarray:
        return self.mask


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a + 1e-9), 0, 1)
    return t * t * (3 - 2 * t)
