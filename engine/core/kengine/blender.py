"""Blender headless: ejecutar scripts bpy y validar modelos GLB (Trimesh + chequeo del JSON glTF)."""
from __future__ import annotations

import json
import struct
import time
from pathlib import Path

from . import env


def version() -> str:
    r = env.run([env.BLENDER, "--version"], timeout=60)
    return env.clean(r.stdout).splitlines()[0] if r.stdout else env.clean(r.stderr)[:200]


def run_script(script, args=(), blend=None, timeout: int = 900, ui: bool = False) -> dict:
    """blender -b [blend] --factory-startup --python script -- args. Falla de verdad si el script lanza una excepción.
    ui=True: Blender CON interfaz bajo Xvfb (para add-ons que necesitan editores reales, p. ej. el horneado de Ucupaint);
    el script debe terminar con bpy.ops.wm.quit_blender()."""
    cmd = [env.BLENDER] + ([] if ui else ["-b"])
    if blend:
        cmd.append(str(blend))
    cmd += ["--factory-startup", "--python-exit-code", "7", "--python", str(script)]
    if args:
        cmd += ["--", *[str(a) for a in args]]
    if ui:
        cmd = env.with_xvfb(cmd, "1280x800")
    t0 = time.time()
    r = env.run(cmd, timeout=timeout)
    log = env.clean(r.stdout + r.stderr)
    return {"ok": r.returncode == 0, "returncode": r.returncode, "log": log, "seconds": round(time.time() - t0, 2)}


def _glb_json(path) -> dict:
    raw = Path(path).read_bytes()
    magic, ver, length = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF":
        raise ValueError("no es un GLB")
    clen, ctype = struct.unpack_from("<I4s", raw, 12)
    return json.loads(raw[20:20 + clen])


def shell_stats(vertices, faces) -> dict:
    """Estanqueidad por cuerpo calculada con aristas dirigidas (independiente de las reparaciones automáticas de Trimesh:
    `Trimesh.split()` rellena agujeros y daba falsos positivos). Un cuerpo es estanco si cada arista dirigida (u,v) aparece
    una sola vez y existe su inversa (v,u). Volumen con signo < 0 = normales hacia dentro."""
    import numpy as np
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    v = np.asarray(vertices, dtype=np.float64)
    f = np.asarray(faces, dtype=np.int64)
    n = len(v)
    if len(f) == 0:
        return {"bodies": 0, "watertight_bodies": 0, "open_edges": 0, "bad_edges": 0, "inverted_bodies": 0, "degenerate_faces": 0}
    a = np.concatenate([f[:, 0], f[:, 1], f[:, 2]])
    b = np.concatenate([f[:, 1], f[:, 2], f[:, 0]])
    _, lab = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(n, n)), directed=False)
    flab_raw = lab[f[:, 0]]
    _, flab = np.unique(flab_raw, return_inverse=True)
    nb = int(flab.max()) + 1
    key = a * n + b
    rkey = b * n + a
    uniq, cnt = np.unique(key, return_counts=True)
    count_of = dict(zip(uniq.tolist(), cnt.tolist())) if len(uniq) < 200000 else None
    if count_of is not None:
        c = np.fromiter((count_of[k] for k in key.tolist()), dtype=np.int64, count=len(key))
    else:
        c = cnt[np.searchsorted(uniq, key)]
    has_rev = np.isin(rkey, uniq)
    edge_bad = (c != 1) | (~has_rev)
    face_of_edge = np.concatenate([np.arange(len(f))] * 3)
    bad_per_body = np.bincount(flab[face_of_edge], weights=edge_bad.astype(float), minlength=nb)
    tri = v[f]
    vol = np.bincount(flab, weights=np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])) / 6.0, minlength=nb)
    area = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1) / 2
    closed = bad_per_body == 0
    return {"bodies": nb, "watertight_bodies": int(closed.sum()), "open_edges": int((~has_rev).sum()),
            "bad_edges": int(edge_bad.sum()), "inverted_bodies": int((closed & (vol < 0)).sum()),
            "degenerate_faces": int((area < 1e-12).sum())}


def glb_report(path, *, max_tris: int | None = None, height_range=(0.1, 10.0), min_watertight: float = 0.9) -> dict:
    """Valida un GLB: estructura glTF (skins, animaciones) + geometría con Trimesh (estanqueidad, normales, UV, escala)."""
    import numpy as np
    import trimesh

    path = Path(path)
    g = _glb_json(path)
    acc = g.get("accessors", [])
    anims = []
    for a in g.get("animations", []):
        dur = 0.0
        for s in a.get("samplers", []):
            mx = acc[s["input"]].get("max")
            if mx:
                dur = max(dur, float(mx[0]))
        anims.append({"name": a.get("name"), "duration": round(dur, 4), "channels": len(a.get("channels", []))})
    skins = [{"joints": len(s.get("joints", []))} for s in g.get("skins", [])]

    scene = trimesh.load(str(path), force="scene")
    tris = verts = 0
    bodies = wt = degenerate = inverted = open_edges = 0
    uv_all = True
    for geom in scene.geometry.values():
        if not isinstance(geom, trimesh.Trimesh):
            continue
        uv = getattr(geom.visual, "uv", None)
        uv_all &= uv is not None and len(uv) == len(geom.vertices)
        solid = trimesh.Trimesh(vertices=geom.vertices, faces=geom.faces, process=True)  # fusiona costuras UV: geometría pura
        st = shell_stats(solid.vertices, solid.faces)
        tris += len(solid.faces)
        verts += len(solid.vertices)
        bodies += st["bodies"]; wt += st["watertight_bodies"]; degenerate += st["degenerate_faces"]
        inverted += st["inverted_bodies"]; open_edges += st["open_edges"]
    winding_ok = open_edges == 0
    flipped_suspect = inverted
    b = scene.bounds
    ext = (b[1] - b[0]).tolist() if b is not None else [0, 0, 0]
    height = ext[1]  # glTF: +Y arriba
    rep = {
        "file": path.name, "bytes": path.stat().st_size, "generator": g.get("asset", {}).get("generator"),
        "nodes": len(g.get("nodes", [])), "meshes": len(g.get("meshes", [])), "materials": [m.get("name") for m in g.get("materials", [])],
        "skins": skins, "animations": anims,
        "triangles": tris, "vertices": verts, "bodies": bodies, "watertight_bodies": wt,
        "watertight_fraction": round(wt / bodies, 4) if bodies else 0.0, "degenerate_faces": degenerate,
        "winding_consistent": bool(winding_ok), "inverted_bodies": flipped_suspect, "uv_all": bool(uv_all),
        "extents": [round(x, 4) for x in ext], "height_m": round(height, 4),
    }
    checks = {
        "carga": True, "tiene_malla": tris > 0,
        "escala_plausible": height_range[0] <= height <= height_range[1],
        "uv_en_todas_las_mallas": bool(uv_all),
        "sin_caras_degeneradas": degenerate == 0,
        "normales_consistentes": bool(winding_ok) and flipped_suspect == 0,  # sin aristas abiertas y volumen > 0
        "estanqueidad": rep["watertight_fraction"] >= min_watertight,
    }
    if max_tris is not None:
        checks["presupuesto_triangulos"] = tris <= max_tris
    rep["checks"] = checks
    rep["ok"] = all(checks.values())
    return rep
