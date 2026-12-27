"""Sonda de retopología: elipsoide denso -> Quadriflow (integrado en Blender) -> malla de cuadriláteros. Imprime RETOPO {json}."""
import json
import os
import sys

import bmesh
import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import kb

target = int(kb.args()[0]) if kb.args() else 400
kb.reset()
ob = kb.ellipsoid("Blob", (0.4, 0.3, 0.6), seg=(64, 48))
bpy.context.view_layer.objects.active = ob
ob.select_set(True)


def metrics(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    quads = sum(1 for f in bm.faces if len(f.verts) == 4)
    tris = sum(1 for f in bm.faces if len(f.verts) == 3)
    nonman = sum(1 for e in bm.edges if not e.is_manifold)
    vol = bm.calc_volume(signed=True)
    r = {"faces": len(bm.faces), "quads": quads, "tris": tris, "non_manifold_edges": nonman, "volume": round(vol, 5)}
    bm.free()
    return r


before = metrics(ob)
r = bpy.ops.object.quadriflow_remesh(target_faces=target, use_mesh_symmetry=False, use_preserve_sharp=False, seed=0)
after = metrics(bpy.context.view_layer.objects.active)
print("RETOPO", json.dumps({"result": list(r), "before": before, "after": after, "target": target}))
