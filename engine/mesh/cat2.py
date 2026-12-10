"""Cat v4 (round 4): SDF anatomy -> low-poly body/head meshes -> LBS skin on the existing skeleton -> wide layered fur plates -> painted vertex colours.

Drop-in for `cat.Cat`: `Cat2().soup(pose, P, world, vel, t, wind) -> (soup, meta)` with the same pose/params dicts and a compatible `meta`.
Build (cached in cache/cat2/): sdfcat fields -> marching cubes -> pymeshfix -> pymeshlab quadric decimation -> libigl crease-aware normals -> pyfastnoiselite warped
colour patches -> mitsuba baked ambient occlusion.  Fur is NOT hair: <= ~64 wide flat plates (roof tiles) with a jagged lower edge, hinged at the root so they sway.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import cat as CT, geom as G, paint as PT, sdfcat as S
from .raster import concat, make_soup
from ..strands import srgb_to_lin

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "cache" / "cat2"
VERSION = 7


def hexlin(h):
    return srgb_to_lin(np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255.0).astype(np.float32)


# ----------------------------------------------------------------------------- palette: the reference's calico structure, hue-pulled toward the poster
CREAM = hexlin("#F8C9B9")      # peach-pink (reference #F7B5A1 / #D18D7E family)
CREAM2 = hexlin("#D9998C")
GINGER = hexlin("#E5803F")     # orange accent of the poster = the calico ginger
GINGER2 = hexlin("#C8613A")
CHAR = hexlin("#4C3358")       # charcoal -> plum-indigo
CHAR2 = hexlin("#3F2A4A")
MAUVE = hexlin("#8577A9")      # grey plates -> periwinkle / mauve
MAUVE2 = hexlin("#64568A")
MAUVE3 = hexlin("#A99DC9")
NOSE = hexlin("#E27E9B")
INNER_EAR = hexlin("#8C3350")


def _mix(a, b, w):
    return a * (1 - w[..., None]) + b * w[..., None]


def _blob(p, c, r, sq=(1.0, 1.0, 1.0)):
    d = (p - np.asarray(c, np.float32)) / (r * np.asarray(sq, np.float32))
    return np.exp(-np.sum(d * d, -1) * 1.6)


def _warp(p, amp=2.2, freq=0.11, seed=3):
    """Domain warp with pyfastnoiselite so patch borders are organic."""
    from pyfastnoiselite.pyfastnoiselite import FastNoiseLite, NoiseType
    out = np.empty_like(p)
    for a in range(3):
        n = FastNoiseLite(seed + a * 17); n.noise_type = NoiseType.NoiseType_OpenSimplex2; n.frequency = freq
        out[:, a] = np.array([n.get_noise(float(x), float(y), float(z)) for x, y, z in p[:, [(a + 1) % 3, (a + 2) % 3, a]]], np.float32)
    return p + out * amp


# ----------------------------------------------------------------------------- painted colour fields (rest space)
def paint_body(p):
    """Linear rgb albedo of the body at rest-space points: cream base, ginger and plum-charcoal patches (asymmetric calico), cream paws/belly."""
    q = _warp(p.astype(np.float32), 2.4, 0.10, 3)
    x, y, z = q[:, 0], q[:, 1], q[:, 2]
    col = np.tile(CREAM, (len(p), 1))
    tailm = np.clip((-x - 21.0) / 3.0, 0, 1)
    upper = np.clip((y - 21.0) / 5.0, 0, 1) * np.clip((15.0 - np.abs(z)) / 4.0, 0, 1) + np.clip((y - 15.0) / 6.0, 0, 1) * np.clip((np.abs(z) - 6.0) / 5.0, 0, 1) * 0.6
    col = _mix(col, MAUVE2, np.clip(upper, 0, 1) * 0.80 * (1 - tailm))
    col = _mix(col, GINGER, tailm * 0.85)
    g = np.zeros(len(p), np.float32); c = np.zeros(len(p), np.float32)
    for ctr, r, sq in (((9, 16, 9), 10.5, (1, 1.6, 1)), ((9, 16, -9), 9.5, (1, 1.6, 1)), ((-13, 20, 9.5), 10, (1, 1.3, 1)), ((-13, 20, -9.5), 8.5, (1, 1.3, 1)), ((17, 34, -5), 9, (1, 1, 1)), ((-17, 30, 2), 8, (1, 1, 1)),
                       ((13, 24, -9), 7, (1, 1.3, 1)), ((-3, 31, 8), 6.5, (1, 1, 1)), ((-26, 33, -3), 9, (1.8, 1, 1))):
        g += _blob(q, ctr, r, sq)
    for ctr, r, sq in (((2, 25, -11), 9, (1.5, 1, 1)), ((-8, 30, 3), 7, (1.3, 1, 1)), ((14, 38, 4), 6.5, (1, 1, 1)), ((-14, 17, -9), 7, (1, 1.2, 1))):
        c += _blob(q, ctr, r, sq)
    chest = np.clip((x - 8.0) / 4.0, 0, 1) * np.clip((y - 11.0) / 4.0, 0, 1) * np.clip((31.0 - y) / 4.0, 0, 1) * np.clip((13.0 - np.abs(z)) / 4.0, 0, 1)
    col = _mix(col, GINGER, np.clip(g * 1.7, 0, 1))
    col = _mix(col, CHAR, np.clip(chest * (1.2 - np.clip(g, 0, 1) * 0.6), 0, 1) * 0.85)
    col = _mix(col, CHAR, np.clip(c * 1.25, 0, 1) * (1 - np.clip(g - 0.6, 0, 1)))
    col = _mix(col, GINGER2, np.clip((g - 0.55) * 1.4, 0, 0.5) * (y < 18))
    paws = np.clip((6.5 - y) / 3.0, 0, 1)                                       # paws and wrists stay cream, like the reference
    col = _mix(col, CREAM, paws)
    belly = np.clip((17.5 - y) / 4.0, 0, 1) * (np.abs(z) < 12)
    col = _mix(col, CREAM2, belly * 0.6)
    return np.clip(col, 0, None).astype(np.float32)


def paint_head(p):
    """Head-local colours: ginger face, cream muzzle/chin, plum crown and back of skull."""
    q = _warp(p.astype(np.float32), 1.0, 0.25, 11)
    x, y, z = q[:, 0], q[:, 1], q[:, 2]
    col = np.tile(GINGER, (len(p), 1))
    muz = np.clip((x - 4.0) / 3.0, 0, 1) * np.clip((0.4 - y) / 3.0, 0, 1)
    chin = np.clip((-3.0 - y) / 2.0, 0, 1) * np.clip((x - 1.0) / 3.0, 0, 1)
    col = _mix(col, CREAM, np.clip(muz + chin, 0, 1))
    crown = np.clip((y - 3.0) / 3.0, 0, 1) * np.clip((6.5 - x) / 4.0, 0, 1) + np.clip((-x - 2.5) / 3.0, 0, 1) * np.clip((y + 3) / 4, 0, 1)
    col = _mix(col, CHAR, np.clip(crown, 0, 1) * 0.9)
    cheek = np.clip((np.abs(z) - 5.2) / 2.0, 0, 1) * np.clip((-y + 1.0) / 3.5, 0, 1)
    col = _mix(col, CREAM, cheek * 0.55)
    return np.clip(col, 0, None).astype(np.float32)


# ----------------------------------------------------------------------------- mesh helpers
def _decimate(V, F, n, planar=True):
    import pymeshlab as ml
    ms = ml.MeshSet(); ms.add_mesh(ml.Mesh(np.asarray(V, np.float64), np.asarray(F, np.int32)))
    ms.meshing_decimation_quadric_edge_collapse(targetfacenum=int(n), qualitythr=0.55, preserveboundary=True, preservenormal=True, optimalplacement=True, planarquadric=planar)
    m = ms.current_mesh()
    return m.vertex_matrix().astype(np.float64), m.face_matrix().astype(np.int32)


def _repair(V, F):
    import pymeshfix
    v, f = pymeshfix.clean_from_arrays(np.ascontiguousarray(V, np.float64), np.ascontiguousarray(F, np.int32))
    return np.asarray(v, np.float64), np.asarray(f, np.int32)


def _smooth_field(F, nv, x, iters=2, lam=0.5):
    """Laplacian smooth of a per-vertex field over the mesh (soft patch borders inside each facet)."""
    import scipy.sparse as sp
    i = np.concatenate([F[:, 0], F[:, 1], F[:, 2], F[:, 1], F[:, 2], F[:, 0]]); j = np.concatenate([F[:, 1], F[:, 2], F[:, 0], F[:, 0], F[:, 1], F[:, 2]])
    A = sp.coo_matrix((np.ones(len(i)), (i, j)), shape=(nv, nv)).tocsr(); A.data[:] = 1.0
    deg = np.asarray(A.sum(1)).ravel()
    for _ in range(iters):
        x = (1 - lam) * x + lam * (A @ x) / np.maximum(deg, 1)[:, None]
    return x


def bake_ao(V, F, N, nray=48, maxd=40.0, seed=0):
    """Per-vertex ambient occlusion by casting cosine-weighted rays with mitsuba 3 (CPU/Embree)."""
    import mitsuba as mi
    mi.set_variant("scalar_rgb")
    mesh = mi.Mesh("m", vertex_count=len(V), face_count=len(F)); par = mi.traverse(mesh)
    par["vertex_positions"] = V.astype(np.float32).ravel(); par["faces"] = F.astype(np.uint32).ravel(); par.update()
    scene = mi.load_dict({"type": "scene", "m": mesh})
    rng = np.random.default_rng(seed)
    ao = np.zeros(len(V), np.float32)
    for i in range(len(V)):
        n = N[i] / (np.linalg.norm(N[i]) + 1e-9)
        t = np.cross(n, [0.0, 1.0, 0.0] if abs(n[1]) < 0.9 else [1.0, 0.0, 0.0]); t /= np.linalg.norm(t); b = np.cross(n, t)
        u1, u2 = rng.random(nray), rng.random(nray)
        r, ph = np.sqrt(u1), 2 * np.pi * u2
        d = (np.cos(ph)[:, None] * r[:, None] * t + np.sin(ph)[:, None] * r[:, None] * b + np.sqrt(1 - u1)[:, None] * n)
        o = V[i] + n * 0.15
        hit = 0
        for k in range(nray):
            ray = mi.Ray3f(mi.Point3f(*o), mi.Vector3f(*d[k]), maxd, 0.0, [])
            if scene.ray_intersect(ray).is_valid():
                hit += 1
        ao[i] = 1.0 - hit / nray
    return ao


def _vertex_normals(V, F):
    import igl
    return igl.per_vertex_normals(V, F)


def _corner(V, F, deg):
    """Smooth corner normals (area weighted) split where the neighbouring face normal differs by more than `deg`: big planes + hard creases."""
    P = V[F]
    fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); area = np.linalg.norm(fn, axis=1, keepdims=True); fnu = fn / np.maximum(area, 1e-12)
    nv = len(V)
    out = np.zeros((len(F), 3, 3))
    cth = np.cos(np.radians(deg))
    inc = [[] for _ in range(nv)]
    for fi, f in enumerate(F):
        for c in range(3):
            inc[f[c]].append(fi)
    for fi, f in enumerate(F):
        for c in range(3):
            acc = np.zeros(3)
            for fj in inc[f[c]]:
                if fnu[fj] @ fnu[fi] >= cth:
                    acc += fn[fj]
            out[fi, c] = acc / (np.linalg.norm(acc) + 1e-12)
    return out


# ----------------------------------------------------------------------------- the build (cached)
class _FatShim:
    fat = 1.20


def rest_geo():
    pose = CT.gait_pose(0.0, "idle"); P = dict(head=(0, 0, 0), look=(1, 0, 0), blink=0, mouth=0, ear=(0, 0))
    return CT.Cat._geometry(_FatShim(), pose, P)


def bones_of(geo):
    """Ordered bone list (segment endpoints) + group name of every bone, from a `_geometry` dict."""
    A, B, grp = [], [], []
    c = geo["torso"]["cen"]
    for i in range(len(c) - 1):
        A.append(c[i]); B.append(c[i + 1]); grp.append("torso")
    n = geo["neck"]["cen"]
    for i in range(len(n) - 1):
        A.append(n[i]); B.append(n[i + 1]); grp.append("neck")
    for k, L in geo["legs"].items():
        pts = np.vstack([L["cen"], np.asarray(L["paw"])[None]])
        for i in range(len(pts) - 1):
            A.append(pts[i]); B.append(pts[i + 1]); grp.append("leg" + k)
    t = geo["tail"]["cen"]
    for i in range(len(t) - 1):
        A.append(t[i]); B.append(t[i + 1]); grp.append("tail")
    return np.asarray(A, np.float64), np.asarray(B, np.float64), grp


def _rot_between(u, v):
    u = u / (np.linalg.norm(u) + 1e-12); v = v / (np.linalg.norm(v) + 1e-12)
    c = float(u @ v)
    if c < -0.9999:
        a = np.cross(u, [0, 0, 1.0]); a /= np.linalg.norm(a) + 1e-12
        return 2 * np.outer(a, a) - np.eye(3)
    w = np.cross(u, v); K = np.array([[0, -w[2], w[1]], [w[2], 0, -w[0]], [-w[1], w[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def seg_dist(p, a, b):
    ab = b - a; t = np.clip(((p - a) @ ab) / (ab @ ab + 1e-12), 0, 1)
    return np.linalg.norm(p - (a + t[:, None] * ab), axis=1)


def build_rest(force=False, body_faces=1100, head_faces=420, step=0.5):
    f = CACHE / f"rest_v{VERSION}.npz"
    if f.exists() and not force:
        z = np.load(f, allow_pickle=True)
        return {k: z[k] for k in z.files}
    CACHE.mkdir(parents=True, exist_ok=True)
    geo = rest_geo(); BG = S.body_groups(geo)
    fld, org = S.eval_grid(lambda p: S.union(BG, p, 2.0), (-68, -2, -22), (30, 52, 22), step)
    V, F = S.mesh_from_field(fld, org, step)
    V, F = _repair(V, F)
    V, F = _decimate(V, F, body_faces)
    Nv = _vertex_normals(V, F)
    # ---- skin weights: anatomy group first (softmax of group SDF), then inverse distance to that group's bones
    A, B, grp = bones_of(geo)
    groups = {}
    for k in BG:
        key = k
        if k.startswith("paw"):
            key = "leg" + k[3:]
        groups.setdefault(key, []).append(k)
    gnames = list(groups)
    gd = np.stack([np.minimum.reduce([BG[k](V.astype(np.float32)) for k in groups[g]]) for g in gnames], 1)
    gw = np.exp(-(gd - gd.min(1, keepdims=True)) / 1.6); gw /= gw.sum(1, keepdims=True)
    nb = len(A)
    W = np.zeros((len(V), nb), np.float32)
    for gi, g in enumerate(gnames):
        ids = [i for i in range(nb) if grp[i] == g]
        if not ids:
            continue
        d = np.stack([seg_dist(V, A[i], B[i]) for i in ids], 1)
        w = 1.0 / (d + 1.0) ** 3.5; w /= w.sum(1, keepdims=True)
        for j, i in enumerate(ids):
            W[:, i] += gw[:, gi] * w[:, j]
    top = np.argsort(-W, 1)[:, :4]; tw = np.take_along_axis(W, top, 1); tw /= tw.sum(1, keepdims=True)
    # ---- painted albedo + baked AO
    col = paint_body(V)
    col = _smooth_field(F, len(V), col, 2, 0.5)
    ao = bake_ao(V, F, Nv)
    ao = np.clip(_smooth_field(F, len(V), ao[:, None], 1, 0.5)[:, 0], 0, 1)
    # ---- head (own frame)
    HG = S.head_groups()
    hf, ho = S.eval_grid(lambda p: S.union(HG, p, 1.6), (-12, -12, -12), (13, 10, 12), 0.3)
    HV, HF = S.mesh_from_field(hf, ho, 0.3); HV, HF = _repair(HV, HF); HV, HF = _decimate(HV, HF, head_faces)
    hcol = _smooth_field(HF, len(HV), paint_head(HV), 1, 0.4)
    hao = bake_ao(HV, HF, _vertex_normals(HV, HF), nray=32, maxd=14.0)
    out = dict(V=V, F=F, top=top, tw=tw.astype(np.float32), col=col, ao=ao, HV=HV, HF=HF, hcol=hcol, hao=hao, A=A, B=B)
    np.savez_compressed(f, **out)
    return out


# ----------------------------------------------------------------------------- plates (wide layered fur)
def plate_specs(seed=11):
    """Where the fur plates sit. (group, anchor target (rest cm), flow dir, width, length, bend rad, tones). Rows of overlapping roof tiles, tips pointing back/down."""
    r = np.random.default_rng(seed)
    spec = []

    def add(group, pos, flow, w, L, bend, cols):
        spec.append(dict(group=group, pos=np.asarray(pos, float), flow=np.asarray(flow, float) / np.linalg.norm(flow), w=w, L=L, bend=bend, cols=cols))
    # chest bib: cream plates hanging down-back
    for (x, y, z) in [(19.5, 27.5, 0), (18.5, 22.5, 6.5), (18.5, 22.5, -6.5), (17.5, 17.5, 0.0), (15.5, 14.0, 7.5), (15.5, 14.0, -7.5)]:
        add("bib", (x, y, z), (-0.35, -1.0, 0.12 * np.sign(z)), 10.0, 12.5, 0.34, (CREAM, CREAM2, hexlin("#F7C9BA")))
    # neck ruff
    for (x, y, z) in [(16, 37, 9.0), (16, 37, -9.0), (14, 32, 11.5), (14, 32, -11.5)]:
        add("neck", (x, y, z), (-0.6, -0.8, 0.45 * np.sign(z)), 10.0, 12.0, 0.36, (MAUVE3, CREAM, MAUVE))
    # back: two rows of big mauve roof tiles from withers to rump (the reference's grey plate block)
    for row, (zz, yy) in enumerate(((3.6, 0.0), (9.5, -3.0))):
        for x in np.linspace(8, -14, 3):
            for s_ in (1, -1):
                add("back", (x - 2.5 * row, 36.5 + yy, s_ * zz), (-1.0, -0.35 - 0.3 * row, s_ * (0.25 + 0.45 * row)), 15.0, 17.0, 0.26, (MAUVE3, MAUVE, MAUVE2)[row:] + (MAUVE2,))
    # flanks, two staggered rows per side
    for s_ in (1, -1):
        for row, y in enumerate((28.0, 21.5)):
            for x in ((7.0, -2.0, -11.0) if row == 0 else (3.0, -7.0)):
                add("flank", (x, y, s_ * 11.0), (-0.95, -0.45, s_ * 0.15), 14.0, 16.0, 0.28, (MAUVE, MAUVE2, CHAR) if row == 0 else (CREAM2, MAUVE2, CREAM))
    # shoulder block right behind the head (the reference's big grey plates)
    for s_ in (1, -1):
        add("shoulder", (12, 36.5, s_ * 6.5), (-0.85, -0.45, s_ * 0.5), 13.0, 15.0, 0.30, (MAUVE, MAUVE3, MAUVE2))
        add("shoulder", (7.5, 33.5, s_ * 10.5), (-0.9, -0.55, s_ * 0.3), 13.0, 15.0, 0.30, (MAUVE2, MAUVE, CHAR))
    # haunch / thigh
    for s_ in (1, -1):
        for (x, y) in [(-13, 28), (-16, 21)]:
            add("haunch", (x, y, s_ * 9.8), (-0.55, -1.0, s_ * 0.2), 11.0, 13.0, 0.32, (GINGER, MAUVE2, CREAM))
    # tail plume
    for i, (x, y, z) in enumerate([(-24, 31, 0.6), (-30, 33, 1.0), (-36, 35.5, 2.4), (-42, 37.4, 4.2), (-48, 39.2, 5.5), (-53, 40.5, 6.7)]):
        add("tail", (x, y + 3.0, z), (-1.0, 0.35, 0.25), 7.0, 9.0, 0.30, (GINGER, GINGER2, CREAM))
        add("tail", (x, y - 1.0, z + 3.2 * (1 if i % 2 else -1)), (-1.0, 0.1, 0.3 * (1 if i % 2 else -1)), 6.0, 8.0, 0.30, (GINGER2, GINGER, CREAM)) if i in (1, 3) else None
    # leg feathers (back of forearm, hind shank)
    for s_ in (1, -1):
        add("leg", (12.5, 16, s_ * 8.5), (-0.1, -1.0, s_ * 0.1), 7.5, 9.5, 0.30, (GINGER, GINGER2, CREAM))
        add("leg", (14.5, 8.5, s_ * 7.6), (0.0, -1.0, 0.0), 7.0, 8.0, 0.30, (CREAM, CREAM2, hexlin("#F7C9BA")))
        add("leg", (9.0, 12, s_ * 8.0), (-0.3, -1.0, 0), 6.6, 8.0, 0.34, (CREAM, CREAM2, GINGER))
        add("leg", (-19, 9, s_ * 8.2), (-0.4, -1.0, 0), 6.6, 8.0, 0.34, (CREAM, GINGER, CREAM2))
    for sp in spec:
        sp["tone"] = int(r.integers(0, 3)); sp["jag"] = r.uniform(0.80, 1.25, 5); sp["phase"] = float(r.uniform(0, 6.283)); sp["amp"] = float(r.uniform(0.7, 1.2))
    return spec


def head_plate_specs():
    """Cheek ruff + brow plates, in the head frame."""
    spec = []

    def add(pos, flow, w, L, bend, cols, tone):
        spec.append(dict(group="head", pos=np.asarray(pos, float), flow=np.asarray(flow, float) / np.linalg.norm(flow), w=w, L=L, bend=bend, cols=cols, tone=tone,
                         jag=np.array([1, 0.9, 1.1, 1, 0.85]), phase=1.0, amp=0.6))
    for s_ in (1, -1):
        add((0.5, -3.8, s_ * 7.2), (-0.8, -0.55, s_ * 0.4), 6.0, 7.0, 0.30, (CREAM, CREAM2, hexlin("#F7C9BA")), 0)
        add((2.5, -1.6, s_ * 7.4), (-0.9, -0.25, s_ * 0.45), 5.0, 6.0, 0.30, (CREAM, GINGER, CREAM2), 1)
    return spec


_TPL_U = np.array([-1, 0, 1, -1.05, 0, 1.05, -0.95, -0.48, 0.02, 0.5, 0.97], np.float32)
_TPL_V = np.array([0, 0, 0, 0.5, 0.55, 0.5, 0.86, 1.0, 0.80, 1.06, 0.84], np.float32)
_TPL_T = np.array([(0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (3, 6, 7), (3, 7, 4), (4, 7, 8), (4, 8, 9), (4, 9, 5), (5, 9, 10)], np.int32)
NV = len(_TPL_U)


def build_plates(V, F, spec):
    """Drape every plate on the rest mesh: template points are projected to the nearest skin point (triangle id + barycentric) and lifted along the skin normal
    (root flat, tip raised), so plates follow the curvature and deform with the skin. Arrays are flat over plates x 13 vertices."""
    import trimesh
    mesh = trimesh.Trimesh(V, F, process=False)
    pts = np.stack([s["pos"] for s in spec])
    cp, _, tid0 = trimesh.proximity.closest_point_naive(mesh, pts)
    fn = mesh.face_normals[tid0]
    TID, BARY, H, VV, PL = [], [], [], [], []
    for i, s in enumerate(spec):
        n = fn[i]
        t = s["flow"] - n * (s["flow"] @ n)
        if np.linalg.norm(t) < 1e-3:
            t = np.cross(n, [0, 0, 1.0])
        t /= np.linalg.norm(t); b = np.cross(t, n)
        vlen = np.where(np.arange(NV) >= 6, _TPL_V * s["jag"][np.clip(np.arange(NV) - 6, 0, 4)], _TPL_V) * s["L"]
        q = cp[i] + b[None] * (_TPL_U * s["w"] * 0.5)[:, None] + t[None] * vlen[:, None]
        c2, _, t2 = trimesh.proximity.closest_point_naive(mesh, q)
        bar = trimesh.triangles.points_to_barycentric(V[F[t2]], c2)
        TID.append(t2); BARY.append(bar)
        H.append(0.10 + (_TPL_V ** 1.3) * s["L"] * np.sin(s["bend"]) * 0.38); VV.append(_TPL_V); PL.append(np.full(NV, i))
    return dict(tid=np.concatenate(TID), bary=np.concatenate(BARY).astype(np.float32), h=np.concatenate(H).astype(np.float32), v=np.concatenate(VV).astype(np.float32),
                plate=np.concatenate(PL), n=len(spec), spec=spec)


def plate_positions(PB, Vp, F, Nv, t, wind, vel):
    Pp = Vp[F[PB["tid"]]]; Np = Nv[F[PB["tid"]]]
    pos = np.einsum("nk,nkj->nj", PB["bary"], Pp); nn = np.einsum("nk,nkj->nj", PB["bary"], Np)
    nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-9
    ph = np.array([s["phase"] for s in PB["spec"]], np.float32)[PB["plate"]]; amp = np.array([s["amp"] for s in PB["spec"]], np.float32)[PB["plate"]]
    L = np.array([s["L"] for s in PB["spec"]], np.float32)[PB["plate"]]
    sway = 0.5 * np.sin(t * 2.3 + ph) + 0.25 * np.sin(t * 5.3 + ph * 1.7)
    lift = (PB["v"] ** 1.4) * L * (0.10 * amp * (wind + 0.45) * sway + 0.0006 * np.linalg.norm(vel))
    return pos + nn * (PB["h"] + lift)[:, None], nn


def plate_colours(PB):
    cols = np.zeros((len(PB["tid"]), 3), np.float32)
    for i, s in enumerate(PB["spec"]):
        c0 = np.asarray(s["cols"][s["tone"]], np.float32); sl = slice(i * NV, i * NV + NV)
        v = PB["v"][sl]
        cols[sl] = np.where((v < 0.2)[:, None], c0 * 0.42, np.where((v < 0.7)[:, None], c0 * 0.80, np.clip(c0 * 1.14 + 0.02, 0, None)))
    return cols


class Cat2:
    """Drop-in for cat.Cat (same soup() contract)."""

    def __init__(self, seed=7, fat=1.20, eye=1.0, cheek=1.0, preset="albion2", **_):
        self.fat, self.eye, self.cheek, self.preset = fat, eye, cheek, preset
        self.albion = True
        self.rest = build_rest()
        R_ = self.rest
        self.V0, self.F = R_["V"], R_["F"]
        self.top, self.tw = R_["top"], R_["tw"]
        self.A0, self.B0 = R_["A"], R_["B"]
        self.col = (R_["col"] * (0.40 + 0.60 * R_["ao"][:, None] ** 1.1)).astype(np.float32)
        self.HV, self.HF = R_["HV"], R_["HF"]
        self.hcol = (R_["hcol"] * (0.45 + 0.55 * R_["hao"][:, None] ** 1.1)).astype(np.float32)
        self.PB = build_plates(self.V0, self.F, plate_specs())
        self.PBc = plate_colours(self.PB)
        self.HPB = build_plates(self.HV, self.HF, head_plate_specs())
        self.HPBc = plate_colours(self.HPB)
        self.n_plates = self.PB["n"] + self.HPB["n"]
        self.rng = np.random.default_rng(seed)
        self._head_corner_n = _corner(self.HV, self.HF, 40.0).astype(np.float32)
        self._geo_rest = rest_geo()

    def n_tufts(self):
        return self.n_plates

    # ---------------------------------------------------------------- skinning
    def _pose_bones(self, geo):
        A1, B1, _ = bones_of(geo)
        Rm = np.stack([_rot_between(self.B0[i] - self.A0[i], B1[i] - A1[i]) for i in range(len(A1))])
        return A1, Rm

    def _skin(self, geo):
        A1, Rm = self._pose_bones(geo)
        idx, w = self.top, self.tw
        d = self.V0[:, None, :] - self.A0[idx]
        Pb = A1[idx] + np.einsum("nkij,nkj->nki", Rm[idx], d)
        return (Pb * w[..., None]).sum(1)

    # ---------------------------------------------------------------- main
    def soup(self, pose, P, world=(np.zeros(3), 0.0, 1.0), prev=None, vel=(0.0, 0.0, 0.0), dt=1 / 30, wind=0.0, t=0.0, detail=1.0):
        geo = CT.Cat._geometry(self, pose, P)
        Vp = self._skin(geo)
        F = self.F
        cn = _corner(Vp, F, 46.0)
        parts = []
        # ---- body
        body = make_soup(Vp[F].astype(np.float32), self.col[F].astype(np.float32), cn.astype(np.float32), None, PT.SKIN, 900001, 0.0, 0.0)
        parts.append(body)
        # ---- plates
        parts += self._plates_soup(Vp, F, cn, t, vel, wind)
        # ---- head
        Rh, hc = geo["head"]["R"], geo["head"]["c"]
        hv = self.HV @ Rh.T + hc
        hn = np.einsum("ij,nkj->nki", Rh, self._head_corner_n)
        head = make_soup(hv[self.HF].astype(np.float32), self.hcol[self.HF].astype(np.float32), hn.astype(np.float32), None, PT.SKIN, 900002, 0.0, 0.0)
        parts.append(head)
        parts += self._head_plates_soup(Rh, hc, t, wind)
        parts += self._face_parts(P, Rh, hc)
        S_ = concat(*parts)
        pos, yaw, sc = world
        Rw = CT.Ry(yaw) * sc
        S_["P"] = (S_["P"].reshape(-1, 3) @ Rw.T + np.asarray(pos)).reshape(-1, 3, 3).astype(np.float32)
        nz = np.abs(S_["N"]).sum(-1, keepdims=True) > 0
        S_["N"] = np.where(nz, (S_["N"].reshape(-1, 3) @ CT.Ry(yaw).T).reshape(-1, 3, 3), 0).astype(np.float32)
        S_["gid"] = S_["gid"].astype(np.int32)
        return S_, dict(head_c=hc, Rh=Rh, geo=geo)

    def _plates_soup(self, Vp, F, cn, t, vel, wind):
        Nv = _vertex_normals(Vp, F)
        pos, nn = plate_positions(self.PB, Vp, F, Nv, t, wind, np.asarray(vel, np.float64))
        n = self.PB["n"]
        tri = pos.reshape(n, NV, 3)[:, _TPL_T].reshape(-1, 3, 3)
        nrm = nn.reshape(n, NV, 3)[:, _TPL_T].reshape(-1, 3, 3)
        col = self.PBc.reshape(n, NV, 3)[:, _TPL_T].reshape(-1, 3, 3)
        gid = np.repeat(np.arange(n), len(_TPL_T)) + 910000
        return [make_soup(tri.astype(np.float32), col.astype(np.float32), nrm.astype(np.float32), None, PT.FUR, gid, 0.0, 0.0)]

    def _head_plates_soup(self, Rh, hc, t, wind):
        Nv = _vertex_normals(self.HV, self.HF)
        pos, nn = plate_positions(self.HPB, self.HV, self.HF, Nv, t, wind, np.zeros(3))
        pos = pos @ Rh.T + hc; nn = nn @ Rh.T
        n = self.HPB["n"]
        tri = pos.reshape(n, NV, 3)[:, _TPL_T].reshape(-1, 3, 3)
        nrm = nn.reshape(n, NV, 3)[:, _TPL_T].reshape(-1, 3, 3)
        col = self.HPBc.reshape(n, NV, 3)[:, _TPL_T].reshape(-1, 3, 3)
        gid = np.repeat(np.arange(n), len(_TPL_T)) + 920000
        return [make_soup(tri.astype(np.float32), col.astype(np.float32), nrm.astype(np.float32), None, PT.FUR, gid, 0.0, 0.0)]

    # ---------------------------------------------------------------- ears, eyes, nose, mouth, whiskers (head frame)
    def _face_parts(self, P, Rh, hc):
        parts = []
        ears = P.get("ear", (0, 0))
        for sz, ef in ((1, ears[0]), (-1, ears[1])):
            qa = np.array([2.4, 5.2, sz * 0.8]); qb = np.array([-4.6, 5.9, sz * 8.8]); mid = (qa + qb) / 2
            tip = mid + np.array([-1.5, 8.6, sz * 1.8])
            rr = Rx_(sz * ef)
            T = lambda pts: (np.asarray(pts, np.float64) @ rr.T) @ Rh.T + hc
            ctr = (qa + qb + tip) / 3
            ins = lambda q: q * 0.70 + ctr * 0.30 + np.array([0.7, 0.2, 0.0])
            outer = T([[qa, qb, tip]]); back = T([[qb, qa, tip + np.array([-0.4, 0, 0])]])
            inner = T([[ins(qa), ins(qb), tip * 0.82 + ctr * 0.18 + np.array([0.7, -0.4, 0])]])
            parts.append(make_soup(outer.astype(np.float32), np.stack([[GINGER2, GINGER2, CHAR2]]).astype(np.float32), None, None, PT.FUR, 900040 + sz))
            parts.append(make_soup(back.astype(np.float32), np.stack([[CHAR2, CHAR2, CHAR]]).astype(np.float32), None, None, PT.FUR, 900044 + sz))
            parts.append(make_soup(inner.astype(np.float32), np.stack([[INNER_EAR * 0.7, INNER_EAR * 0.7, INNER_EAR * 1.2]]).astype(np.float32), None, None, PT.SKIN, 900042 + sz))
        # eyes: small almond, aurora iris (EYE shader), upper lid darkened
        er = 2.15 * self.eye
        blink = float(P.get("blink", 0.0))
        look = CT._n(np.asarray(P.get("look", (1.0, 0.0, 0.0)), np.float64))
        for sz in (1, -1):
            ec = hc + Rh @ np.array([6.4, 1.5, sz * 3.9])
            gx = CT._n(Rh @ look)
            up = np.array([0, 1.0, 0]); gy = CT._n(up - gx * (up @ gx)); gz = np.cross(gx, gy)
            Re = np.stack([gx, gy, gz], 1)
            ax = np.array([er * 0.9, er * 0.78 * max(0.06, 1 - 0.94 * blink), er * 1.05])
            parts.append(G.ellipsoid(ec, ax, R=Re, subdiv=3, col=0.5, mat=PT.EYE, gid=900050 + sz, smooth=True, uvfn=lambda Lv, er=er: np.stack([Lv[:, 2] / (er * 1.05), Lv[:, 1] / (er * 0.78)], 1)))
        # nose + mouth
        nose_c = np.array([8.8, -1.5, 0.0])
        npts = np.array([[[0, 0.55, -1.35], [0, 0.55, 1.35], [0.45, -0.95, 0]], [[0, 0.55, -1.35], [0.45, -0.95, 0], [0.5, 0.15, -0.35]], [[0, 0.55, 1.35], [0.5, 0.15, 0.35], [0.45, -0.95, 0]]]) + nose_c
        mo = float(P.get("mouth", 0.0))
        mp = []
        for sz in (1, -1):
            a = np.array([[8.6, -2.6, 0], [8.4, -3.5 - 1.1 * mo, sz * 1.2], [7.6, -4.2 - 1.6 * mo, sz * 2.7], [6.4, -4.4 - 1.4 * mo, sz * 4.0]])
            for i in range(3):
                n = np.array([0, 0.22, 0]); wv = 0.14
                mp.append([a[i] + n, a[i + 1] + n, a[i] + np.array([0, -wv, 0])]); mp.append([a[i + 1] + n, a[i + 1] + np.array([0, -wv, 0]), a[i] + np.array([0, -wv, 0])])
        deco = (np.concatenate([npts, np.array(mp)]) @ Rh.T + hc).astype(np.float32)
        dc = np.concatenate([np.tile(NOSE, (3, 3, 1)), np.tile(CHAR2, (len(mp), 3, 1))]).astype(np.float32)
        parts.append(make_soup(deco, dc, None, None, PT.SKIN, 900031))
        # whiskers
        for sz in (1, -1):
            for j in range(4):
                a = np.array([8.0, -2.4 + 0.65 * j - 0.7, sz * 3.2]); dirv = CT._n(np.array([0.55, -0.05 - 0.10 * (j - 1.5) * 0.5, sz * (0.9 + 0.12 * j)]))
                base = hc + Rh @ a
                parts.append(G.blades(base[None], (Rh @ dirv)[None], (Rh @ np.array([0, 1.0, 0]))[None], np.array([11.0 - 0.8 * abs(j - 1.5)]), np.array([0.30]),
                                      (Rh @ np.array([0.0, -2.4, sz * 0.8]))[None], np.tile((hexlin("#F4D9D8") * 1.1)[None, None], (1, 4, 1)), segs=3, mat=PT.WHISKER, gid=[900060 + sz * 10 + j], ridge=0.2, taper=1.0))
        return parts


def Rx_(a):
    return CT.Rx(a)
