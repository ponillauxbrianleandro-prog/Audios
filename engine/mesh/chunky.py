"""Chunky (Albion-style big-facet) rest-pose meshes, built by code once and cached.

Pipeline (round 3, every step is a different tool, see docs/pipeline_map.md):
  smooth blobs (icospheres from `geom._ico`)  ->  manifold3d  (watertight boolean union: skull + cheeks + muzzle + chin = ONE head, no intersecting shells)
  -> trimesh Taubin smoothing (blends the seams)  ->  fast-simplification AND pyfqmr (quadric decimation to a few hundred big planes)
  -> A/B by two-way Chamfer distance on dense surface samples (scipy cKDTree): the decimator with the lower error wins; numbers are stored in `chunky_ab.json`.

Local frame of the head: +x forward (muzzle), y up, z = cat's left; origin = head centre (same as `cat._head_local`).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import geom as G

CACHE = Path(__file__).resolve().parents[2] / "cache" / "chunky"
AB_PATH = Path(__file__).resolve().parents[2] / "docs" / "chunky_ab.json"


def _blob(centre, axes, subdiv=3):
    V, F = G._ico(subdiv)
    return np.asarray(V, np.float64) * np.asarray(axes, np.float64) + np.asarray(centre, np.float64), np.asarray(F, np.int64)


def _manifold(V, F):
    import manifold3d as m3d
    mesh = m3d.Mesh(vert_properties=np.asarray(V, np.float32), tri_verts=np.asarray(F, np.uint32))
    return m3d.Manifold(mesh)


def _chamfer(a_v, a_f, b_v, b_f, n=6000, seed=0):
    import trimesh
    from scipy.spatial import cKDTree
    A = trimesh.Trimesh(a_v, a_f, process=False); B = trimesh.Trimesh(b_v, b_f, process=False)
    pa, _ = trimesh.sample.sample_surface(A, n, seed=seed); pb, _ = trimesh.sample.sample_surface(B, n, seed=seed + 1)
    da = cKDTree(pb).query(pa)[0]; db = cKDTree(pa).query(pb)[0]
    return float(da.mean() + db.mean()) / 2, float(max(np.percentile(da, 99), np.percentile(db, 99)))


def decimate_ab(V, F, target_faces, name="mesh"):
    """Run both decimators to ~target_faces, return (best_V, best_F, report)."""
    import fast_simplification as fs
    import pyfqmr
    import trimesh
    rep = dict(name=name, input_faces=int(len(F)), target_faces=int(target_faces))
    cands = {}
    red = float(np.clip(1.0 - target_faces / len(F), 0.05, 0.99))
    v1, f1 = fs.simplify(np.asarray(V, np.float32), np.asarray(F, np.int32), target_reduction=red)
    cands["fast-simplification"] = (np.asarray(v1, np.float64), np.asarray(f1, np.int64))
    s = pyfqmr.Simplify(); s.setMesh(np.asarray(V, np.float64), np.asarray(F, np.int32))
    s.simplify_mesh(target_count=int(target_faces), aggressiveness=7, preserve_border=True, verbose=False)
    v2, f2, _ = s.getMesh()
    cands["pyfqmr"] = (np.asarray(v2, np.float64), np.asarray(f2, np.int64))
    best, be = None, 1e9
    for k, (v, f) in cands.items():
        e, h = _chamfer(V, F, v, f)
        rep[k] = dict(faces=int(len(f)), chamfer_cm=round(e, 4), p99_cm=round(h, 4))
        if e < be:
            best, be = k, e
    rep["winner"] = best
    v, f = cands[best]
    m = trimesh.Trimesh(v, f, process=True)
    m.fix_normals()
    return np.asarray(m.vertices, np.float64), np.asarray(m.faces, np.int64), rep


def build_head(cheek=1.18, face_target=300, force=False):
    """Returns (V (n,3), F (m,3)) of the chunky head in head-local cm."""
    key = f"head_c{cheek:.2f}_f{face_target}"
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / f"{key}.npz"
    if p.exists() and not force:
        z = np.load(p)
        return z["V"], z["F"]
    import trimesh
    blobs = [
        _blob((0, 0, 0), (9.8, 8.8, 10.4)),                               # skull
        _blob((2.4, -3.0, 6.6 * cheek), (5.6, 4.6, 5.0 * cheek)),         # left cheek
        _blob((2.4, -3.0, -6.6 * cheek), (5.6, 4.6, 5.0 * cheek)),        # right cheek
        _blob((8.2, -3.2, 0), (4.6, 3.8, 4.8)),                           # muzzle
        _blob((6.6, -6.4, 0), (3.6, 2.8, 3.8)),                           # chin
        _blob((5.0, 3.6, 4.2), (3.6, 2.4, 3.0)),                          # brow ridge L
        _blob((5.0, 3.6, -4.2), (3.6, 2.4, 3.0)),                         # brow ridge R
    ]
    M = _manifold(*blobs[0])
    for b in blobs[1:]:
        M = M + _manifold(*b)
    mesh = M.to_mesh()
    V = np.asarray(mesh.vert_properties, np.float64)[:, :3]; F = np.asarray(mesh.tri_verts, np.int64)
    tm = trimesh.Trimesh(V, F, process=True)
    trimesh.smoothing.filter_taubin(tm, lamb=0.55, nu=-0.58, iterations=14)
    V, F = np.asarray(tm.vertices, np.float64), np.asarray(tm.faces, np.int64)
    Vd, Fd, rep = decimate_ab(V, F, face_target, name="head")
    rep["union_faces"] = int(len(F)); rep["watertight"] = bool(trimesh.Trimesh(Vd, Fd).is_watertight)
    try:
        ab = json.loads(AB_PATH.read_text()) if AB_PATH.exists() else {}
    except Exception:
        ab = {}
    ab[key] = rep
    AB_PATH.write_text(json.dumps(ab, indent=1))
    np.savez_compressed(p, V=Vd, F=Fd)
    return Vd, Fd


def surface_x(V, F, y, z):
    """x of the front-most surface point of the mesh along the ray (any x, y, z) -> +x ... (head-local). Möller-Trumbore on a few hundred triangles."""
    o = np.array([-50.0, y, z]); d = np.array([1.0, 0.0, 0.0])
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    e1, e2 = b - a, c - a
    h = np.cross(d, e2)
    det = (e1 * h).sum(1)
    ok = np.abs(det) > 1e-9
    inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    s = o - a
    u = inv * (s * h).sum(1)
    q = np.cross(s, e1)
    v = inv * (q @ d)
    t = inv * (e2 * q).sum(1)
    hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1)
    return float(-50.0 + t[hit].max()) if hit.any() else 10.0
