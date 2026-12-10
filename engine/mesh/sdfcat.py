"""Cat v4 rest-pose anatomy as signed-distance fields (round 4).

Why: ep004's cat was lofts + a blob head: no shoulders, haunches, waist or paws, so it never read as the owner's Albion cat.  Here the body is a smooth union of
anatomical masses (rib cage, scapulae, barrel, haunches, belly, neck, forearm/shank round-cones, big paws with toes, tail) built around the SAME skeleton chains the
animation already drives (`Cat._geometry`).  Pipeline: SDF (own numpy + fogleman/sdf-style smooth min) -> marching cubes (scikit-image) -> repair (pymeshfix) ->
quadric decimation to big planes (pymeshlab) -> crease-split normals (libigl) -> painted vertex colours (pyfastnoiselite) -> baked AO (mitsuba).  See `cat2.py`.
Units = cm, +x forward, +y up, z lateral (left = +z), rest pose = idle (feet on y=0).
"""
from __future__ import annotations

import numpy as np

HEAD_C = np.array([31.0, 41.0, 0.0])        # same head anchor as cat.py (rest)


# ----------------------------------------------------------------------------- distance functions (p: (...,3))
def d_ell(p, c, r, R=None):
    """Bound-corrected ellipsoid distance (iq); R = rotation matrix local->world."""
    q = p - np.asarray(c, np.float32)
    if R is not None:
        q = q @ np.asarray(R, np.float32)
    r = np.asarray(r, np.float32)
    k0 = np.linalg.norm(q / r, axis=-1)
    k1 = np.linalg.norm(q / (r * r), axis=-1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)


def d_cone(p, a, b, ra, rb):
    """Round cone between a (radius ra) and b (radius rb) (iq sdRoundCone)."""
    a = np.asarray(a, np.float32); b = np.asarray(b, np.float32)
    ba = b - a; l2 = float(ba @ ba); rr = ra - rb; a2 = l2 - rr * rr; il2 = 1.0 / l2
    pa = p - a
    y = pa @ ba
    z = y - l2
    x2 = np.sum((pa * l2 - ba * y[..., None]) ** 2, -1)
    y2 = y * y * l2; z2 = z * z * l2
    k = np.sign(rr) * rr * rr * x2
    inner = np.where(np.sign(z) * a2 * z2 > k, np.sqrt(x2 + z2) * il2 - rb,
                     np.where(np.sign(y) * a2 * y2 < k, np.sqrt(x2 + y2) * il2 - ra, (np.sqrt(x2 * a2 * il2) + y * rr) * il2 - ra))
    return inner


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


# ----------------------------------------------------------------------------- body (everything but the head, ears, eyes)
def body_groups(geo):
    """Return a dict group -> function(points)->distance. `geo` = Cat._geometry output for the rest (idle) pose."""
    T = geo["torso"]["cen"]
    legs = geo["legs"]
    tail = geo["tail"]
    neck = geo["neck"]["cen"]
    g = {}

    def torso(p):
        d = d_ell(p, (11.5, 26.5, 0), (9.8, 12.8, 12.4))                                         # deep chest
        for s in (1, -1):
            d = smin(d, d_ell(p, (10.0, 31.0, s * 9.6), (7.8, 8.6, 4.6)), 2.2)                    # scapula / shoulder mass
        d = smin(d, d_ell(p, (5.0, 35.5, 0), (9.5, 4.2, 5.5)), 3.0)                               # withers / spine ridge
        d = smin(d, d_ell(p, (-1.5, 25.5, 0), (12.5, 11.2, 10.8)), 3.2)                           # barrel (waist = narrower than chest and haunch)
        d = smin(d, d_ell(p, (-1.0, 17.5, 0), (10.5, 5.4, 9.0)), 3.0)                             # belly sag
        for s in (1, -1):
            d = smin(d, d_ell(p, (-13.5, 24.5, s * 8.8), (8.8, 11.0, 6.4)), 2.6)                  # thigh / haunch
        d = smin(d, d_ell(p, (-18.5, 27.0, 0), (6.2, 8.4, 8.8)), 2.4)                             # rump
        return d
    g["torso"] = torso

    def neckf(p):
        d = d_cone(p, (14.0, 33.0, 0), (23.0, 39.5, 0), 9.4, 7.6)
        return smin(d, d_ell(p, (17.5, 28.0, 0), (6.5, 8.0, 9.2)), 3.0)                           # chest ruff base
    g["neck"] = neckf

    for k, L in legs.items():
        c = np.asarray(L["cen"], np.float32); pw = np.asarray(L["paw"], np.float32); front = k in ("LF", "RF")
        s = 1.0 if k[0] == "L" else -1.0
        r = np.asarray(L["r"], np.float32) * (1.42 if front else 1.28)                    # Albion legs are thick columns

        def leg(p, c=c, pw=pw, front=front, r=r, s=s):
            d = d_cone(p, c[0], c[1], r[0] * 1.05, r[1] * 1.02)                                   # upper arm / thigh
            d = smin(d, d_cone(p, c[1], c[2], r[1] * 1.02, r[2] * 1.06), 1.8)                     # forearm / shank
            d = smin(d, d_cone(p, c[2], pw + np.array([-0.5, 0.8, 0], np.float32), r[2] * 1.06, 5.2 if front else 4.6), 1.6)    # wrist / metatarsal into the paw
            if front:
                d = smin(d, d_ell(p, c[1] + np.array([-1.6, 1.5, s * 0.6], np.float32), (4.2, 4.8, 3.4)), 1.8)    # elbow point
            else:
                d = smin(d, d_ell(p, c[1] + np.array([-2.8, 0.2, 0], np.float32), (4.4, 5.0, 4.0)), 1.8)           # knee / stifle
                d = smin(d, d_cone(p, c[2], c[2] + np.array([-3.8, 3.6, 0], np.float32), 3.4, 3.0), 1.4)            # hock point
            return d
        g["leg" + k] = leg

        def paw(p, pw=pw, front=front, s=s):
            c0 = pw + np.array([1.2, 0.2, 0], np.float32)
            d = d_ell(p, c0, (7.0, 3.4, 5.4) if front else (6.8, 3.3, 5.0))                      # big paw (Albion paws are huge)
            for j, dz in enumerate((-3.3, -1.1, 1.1, 3.3)):                                       # four toes: notches between them
                d = smin(d, d_ell(p, c0 + np.array([4.9 - 0.5 * abs(j - 1.5), -0.35, dz], np.float32), (2.5, 2.0, 1.45)), 0.7)
            return d
        g["paw" + k] = paw

    def tailf(p):
        cen = np.asarray(tail["cen"], np.float32); r = np.asarray(tail["r"], np.float32)
        d = d_cone(p, cen[0], cen[1], r[0] * 1.4, r[1] * 1.4)
        for i in range(1, len(cen) - 1):
            d = smin(d, d_cone(p, cen[i], cen[i + 1], r[i] * 1.4, r[i + 1] * 1.4), 1.8)
        return d
    g["tail"] = tailf
    return g


def head_groups():
    """Head in its own frame (origin = HEAD_C, +x forward): wedge = broad skull + heavy brow, short slim muzzle, fat cheeks swept back."""
    g = {}

    def cranium(p):
        d = d_ell(p, (-0.4, 0.8, 0), (8.0, 6.6, 8.0))
        d = smin(d, d_ell(p, (-2.2, -1.8, 0), (7.2, 6.0, 8.6)), 2.0)                              # wide skull base
        d = smax(d, p[..., 1] - 6.4 + 0.18 * p[..., 0], 1.2)                                       # flatter, sloping crown
        return d
    g["cranium"] = cranium
    g["muzzle"] = lambda p: smin(d_cone(p, (3.0, 0.2, 0), (9.0, -2.6, 0), 3.7, 2.3), d_ell(p, (7.6, -3.1, 0), (3.5, 2.4, 3.3)), 1.2)
    g["chin"] = lambda p: d_ell(p, (6.4, -5.3, 0), (2.5, 1.6, 2.3))

    def cheeks(p):
        d = np.full(p.shape[:-1], 1e3, np.float32)
        for s in (1, -1):
            d = smin(d, d_ell(p, (0.2, -3.0, s * 7.0), (5.4, 4.2, 3.5)), 1.0)
        return d
    g["cheeks"] = cheeks

    def brow(p):
        d = np.full(p.shape[:-1], 1e3, np.float32)
        for s in (1, -1):
            d = smin(d, d_ell(p, (4.2, 3.4, s * 3.7), (3.4, 1.5, 2.4)), 1.0)
        return d
    g["brow"] = brow
    return g


def union(groups, p, k=2.0, skip=()):
    d = None
    for n, f in groups.items():
        if n in skip:
            continue
        v = f(p)
        d = v if d is None else smin(d, v, k)
    return d


def eval_grid(fn, lo, hi, step, chunk=250_000):
    """Evaluate fn on a regular grid, returns field (nx,ny,nz) float32 and the grid origin."""
    xs = np.arange(lo[0], hi[0] + step, step, dtype=np.float32)
    ys = np.arange(lo[1], hi[1] + step, step, dtype=np.float32)
    zs = np.arange(lo[2], hi[2] + step, step, dtype=np.float32)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
    P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    out = np.empty(len(P), np.float32)
    for i in range(0, len(P), chunk):
        out[i:i + chunk] = fn(P[i:i + chunk])
    return out.reshape(X.shape), np.asarray(lo, np.float32)


def mesh_from_field(field, origin, step, level=0.0):
    from skimage.measure import marching_cubes
    V, F, _, _ = marching_cubes(field, level=level, spacing=(step, step, step))
    return (V + origin).astype(np.float64), F.astype(np.int32)
