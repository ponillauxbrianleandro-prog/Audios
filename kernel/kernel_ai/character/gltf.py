"""Exporta el modelo 3D a GLB (Blender, Godot, Unity, visores web): una malla por pieza con sus texturas, articulaciones en jerarquía y las
animaciones como clips. El mismo archivo es el que muestra el visor de la app."""
from __future__ import annotations

import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image

from . import mesh3d, poses
from .rig import BONES, PARENT

ACTIONS = ("natural", "caminar", "correr", "saltar", "saludar", "festejar", "atacar", "bailar")
FPS = 12
_F = np.diag([1.0, -1.0, 1.0])                 # imagen (y abajo) -> glTF (y arriba)


def _png(rgba: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(buf, "PNG", optimize=True)
    return buf.getvalue()


def _quat(R: np.ndarray) -> np.ndarray:
    m = R
    t = m[0, 0] + m[1, 1] + m[2, 2]
    if t > 0:
        s = np.sqrt(t + 1.0) * 2
        q = ((m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, 0.25 * s)
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = np.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        q = (0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s)
    elif m[1, 1] > m[2, 2]:
        s = np.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        q = ((m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s)
    else:
        s = np.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
        q = ((m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s, (m[1, 0] - m[0, 1]) / s)
    q = np.asarray(q, np.float64)
    return q / np.linalg.norm(q)


class _Bin:
    def __init__(self):
        self.data = bytearray()
        self.views: list = []
        self.accessors: list = []

    def view(self, blob: bytes, target: int | None = None) -> int:
        while len(self.data) % 4:
            self.data.append(0)
        v = {"buffer": 0, "byteOffset": len(self.data), "byteLength": len(blob)}
        if target:
            v["target"] = target
        self.data.extend(blob)
        self.views.append(v)
        return len(self.views) - 1

    def accessor(self, arr: np.ndarray, kind: str, target: int | None = None, minmax: bool = False) -> int:
        comp = {np.dtype("float32"): 5126, np.dtype("uint32"): 5125, np.dtype("uint16"): 5123}[arr.dtype]
        acc = {"bufferView": self.view(arr.tobytes(), target), "componentType": comp, "count": int(arr.shape[0]), "type": kind}
        if minmax:
            flat = arr.reshape(arr.shape[0], -1)
            acc["min"] = [float(v) for v in flat.min(0)]
            acc["max"] = [float(v) for v in flat.max(0)]
        self.accessors.append(acc)
        return len(self.accessors) - 1


def export(model: mesh3d.Model, path: Path, *, unlit: bool = False, actions=ACTIONS, frames: int = 24, height_m: float = 1.7,
           name: str = "personaje", check=None) -> dict:
    """Escribe el GLB y devuelve {"bytes", "parts", "actions", "triangles"}."""
    ys = np.concatenate([p.verts[:, 1] for p in model.parts])
    ground, top = float(ys.max()), float(ys.min())
    origin = np.array([model.center[0], ground, model.center[1]], np.float64)
    scale = height_m / max(1.0, ground - top)
    b = _Bin()
    images, textures, materials, meshes, nodes = [], [], [], [], []
    part_node: dict = {}
    pivots: dict = {}
    for part in model.parts:
        if check:
            check()
        bone = model.attach.get(part.name) or ("torso" if part.name == "back" else part.name)
        pivot_px = np.array([model.joints[BONES[bone][0]][0], model.joints[BONES[bone][0]][1], 0.0])
        pivot = scale * (_F @ (pivot_px - origin))
        g = scale * ((part.verts.astype(np.float64) - origin) @ _F.T) - pivot
        nrm = (part.normals.astype(np.float64) @ _F.T)
        attrs = {"POSITION": b.accessor(g.astype(np.float32), "VEC3", 34962, minmax=True),
                 "NORMAL": b.accessor(nrm.astype(np.float32), "VEC3", 34962),
                 "TEXCOORD_0": b.accessor(part.uvs.astype(np.float32), "VEC2", 34962)}
        prims = []
        for side, tris, tex in (("frente", part.tris_front, part.front), ("espalda", part.tris_back, part.back)):
            images.append({"bufferView": b.view(_png(tex)), "mimeType": "image/png", "name": f"{part.name}_{side}"})
            textures.append({"source": len(images) - 1, "sampler": 0})
            mat = {"name": f"{part.name}_{side}", "alphaMode": "MASK", "alphaCutoff": 0.5, "doubleSided": True,
                   "pbrMetallicRoughness": {"baseColorTexture": {"index": len(textures) - 1},
                                            "metallicFactor": 0.85 if part.metal else 0.0, "roughnessFactor": 0.35 if part.metal else 0.85}}
            if getattr(part, "relieve", None) is not None:                 # mapa de normales de la profundidad (frente y espalda comparten UV)
                rel = np.dstack([part.relieve, np.ones(part.relieve.shape[:2], np.float32)])
                images.append({"bufferView": b.view(_png(rel)), "mimeType": "image/png", "name": f"{part.name}_{side}_normal"})
                textures.append({"source": len(images) - 1, "sampler": 0})
                mat["normalTexture"] = {"index": len(textures) - 1, "scale": 1.0}
            if unlit and not part.metal:
                mat["extensions"] = {"KHR_materials_unlit": {}}
            materials.append(mat)
            prims.append({"attributes": attrs, "indices": b.accessor(tris.astype(np.uint32).reshape(-1), "SCALAR", 34963),
                          "material": len(materials) - 1})
        meshes.append({"name": part.name, "primitives": prims})
        nodes.append({"name": part.name, "mesh": len(meshes) - 1})
        part_node[part.name] = len(nodes) - 1
        pivots[part.name] = pivot

    def parent_of(part_name):
        if part_name in model.attach:                       # la ropa cuelga del nodo de su hueso (o de lo que tenga ese hueso por arriba)
            b = model.attach[part_name]
            return b if b in part_node else (parent_of(b) if b in PARENT else None)
        if part_name == "back":
            return "torso" if "torso" in part_node else None
        p = PARENT.get(part_name)
        while p is not None and p not in part_node:
            p = PARENT.get(p)
        return p

    roots = []
    for pname, idx in part_node.items():
        par = parent_of(pname)
        base = pivots[pname] - (pivots[par] if par else 0)
        nodes[idx]["translation"] = [float(v) for v in base]
        if par:
            nodes[part_node[par]].setdefault("children", []).append(idx)
        else:
            roots.append(idx)

    animations = []
    for action in actions:
        if check:
            check()
        times = np.arange(frames + 1, dtype=np.float32) / FPS
        worlds = []
        for i in range(frames + 1):
            T = mesh3d.matrices(model, poses.action_pose(action, (i % frames) / frames))
            world = {}
            for pname in part_node:
                R, t = T.get(model.attach.get(pname, pname), T["torso"])
                Rg = _F @ R @ _F
                tg = scale * (_F @ (R @ origin + t - origin))
                world[pname] = (Rg, Rg @ pivots[pname] + tg)
            worlds.append(world)
        channels, samplers = [], []
        t_acc = b.accessor(times, "SCALAR", minmax=True)
        for pname, idx in part_node.items():
            par = parent_of(pname)
            trans, rots = [], []
            previous = None
            for world in worlds:
                R, pos = world[pname]
                if par:
                    PR, ppos = world[par]
                    local_R, local_t = PR.T @ R, PR.T @ (pos - ppos)
                else:
                    local_R, local_t = R, pos
                q = _quat(local_R)
                if previous is not None and float(q @ previous) < 0:
                    q = -q
                previous = q
                trans.append(local_t)
                rots.append(q)
            for path_name, values, kind in (("translation", np.asarray(trans, np.float32), "VEC3"),
                                            ("rotation", np.asarray(rots, np.float32), "VEC4")):
                samplers.append({"input": t_acc, "output": b.accessor(values, kind), "interpolation": "LINEAR"})
                channels.append({"sampler": len(samplers) - 1, "target": {"node": idx, "path": path_name}})
        animations.append({"name": action, "channels": channels, "samplers": samplers})

    while len(b.data) % 4:
        b.data.append(0)
    doc = {"asset": {"version": "2.0", "generator": "Kernel"}, "scene": 0, "scenes": [{"name": name, "nodes": roots}], "nodes": nodes,
           "meshes": meshes, "materials": materials, "textures": textures, "images": images,
           "samplers": [{"magFilter": 9729, "minFilter": 9729, "wrapS": 33071, "wrapT": 33071}],
           "accessors": b.accessors, "bufferViews": b.views, "buffers": [{"byteLength": len(b.data)}], "animations": animations}
    if unlit:
        doc["extensionsUsed"] = ["KHR_materials_unlit"]
    js = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(b.data)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<4sII", b"glTF", 2, total))
        fh.write(struct.pack("<I4s", len(js), b"JSON"))
        fh.write(js)
        fh.write(struct.pack("<I4s", len(b.data), b"BIN\x00"))
        fh.write(bytes(b.data))
    tris = sum(len(p.tris_front) + len(p.tris_back) for p in model.parts)
    return {"bytes": total, "parts": len(meshes), "actions": list(actions), "triangles": int(tris)}
