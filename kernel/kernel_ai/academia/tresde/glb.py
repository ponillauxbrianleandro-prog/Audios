"""Exportar a GLB con esqueleto (skin) y animaciones: se abre en Godot, Blender, Unity y visores web. Unidades: metros."""
from __future__ import annotations

import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation

from . import raster as R

ESCALA = 0.1                                    # decímetros -> metros


class _Bin:
    def __init__(self):
        self.data, self.views, self.accessors = bytearray(), [], []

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
        acc = {"bufferView": self.view(np.ascontiguousarray(arr).tobytes(), target), "componentType": comp, "count": int(arr.shape[0]), "type": kind}
        if minmax:
            flat = arr.reshape(arr.shape[0], -1)
            acc["min"], acc["max"] = [float(v) for v in flat.min(0)], [float(v) for v in flat.max(0)]
        self.accessors.append(acc)
        return len(self.accessors) - 1


def _png(img: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(img, "RGBA" if img.shape[2] == 4 else "RGB").save(buf, "PNG", optimize=False, compress_level=6)
    return buf.getvalue()


def animacion_de(esc, escenas: list, nombre: str, fps: float, *, interpolacion: str = "LINEAR", aplastes: list | None = None) -> dict:
    """La animación de escenas ya posadas (`posar.aplicar` guarda sus matrices en `informe["M"]`): giros locales por hueso y desplazamiento de la raíz."""
    padre = np.asarray(esc.huesos["padre"])
    n = len(padre)
    r = int(np.nonzero(padre < 0)[0][0])
    h = np.asarray(esc.huesos["cabeza"], float)[r]
    giros, raiz = np.zeros((len(escenas), n, 4)), np.zeros((len(escenas), 3))
    for k, p in enumerate(escenas):
        M = np.asarray(p.informe["M"], float)
        G = M[:, :, :3]
        local = np.stack([G[i] if padre[i] < 0 else G[padre[i]].T @ G[i] for i in range(n)])
        q = Rotation.from_matrix(local).as_quat()
        if k:                                                               # mismo lado de la esfera: la interpolación va por el camino corto
            q *= np.where((q * giros[k - 1]).sum(1) < 0, -1.0, 1.0)[:, None]
        giros[k] = q
        raiz[k] = G[r] @ h + M[r, :, 3] - h
    an = {"nombre": nombre, "fps": float(fps), "giros": giros, "raiz": raiz, "interpolacion": interpolacion}
    if aplastes is not None:                                                 # aplastar y estirar desde los pies, conservando el volumen
        esc_, centro = np.ones((len(escenas), 3)), np.zeros((len(escenas), 3))
        for k, p in enumerate(escenas):
            cuerpo = np.concatenate([m.V for m in p.mallas if "bi" in m.extra])
            f = float(aplastes[k])
            esc_[k] = (1 / np.sqrt(f), f, 1 / np.sqrt(f))
            centro[k] = (cuerpo[:, 0].mean(), np.percentile(cuerpo[:, 1], 0.2), cuerpo[:, 2].mean())
        an["escala"], an["centro"] = esc_, centro
    return an


def exportar(escena, ruta, *, sin_luces: bool = True, animaciones: list | None = None, fondo: bool = True, enchufes: list | None = None,
             extras: dict | None = None) -> dict:
    """`sin_luces`: materiales «unlit» (3D+2D: el pincelado ya trae su luz); si no, PBR. `animaciones`: [{"nombre", "fps", "giros": (cuadros, huesos, 4),
    "raiz": (cuadros, 3)}] en cuaterniones (x, y, z, w) locales (ver `animacion_de`). `enchufes`: [{"nombre", "hueso", "posicion"}] como nodos hijos
    de su hueso. `extras`: datos del proyecto en la escena. -> {"bytes", "triangulos", "huesos", "piezas", "animaciones", "enchufes"}."""
    b = _Bin()
    n = len(escena.huesos["nombres"])
    cabeza = escena.huesos["cabeza"] * ESCALA
    padre = escena.huesos["padre"]
    nodes = []
    for i, nombre in enumerate(escena.huesos["nombres"]):
        p = padre[i]
        t = cabeza[i] - (cabeza[p] if p >= 0 else 0)
        nodes.append({"name": nombre, "translation": [float(v) for v in t]})
    for i, p in enumerate(padre):
        if p >= 0:
            nodes[p].setdefault("children", []).append(i)
    raices = [i for i, p in enumerate(padre) if p < 0]
    indice = {nombre: i for i, nombre in enumerate(escena.huesos["nombres"])}
    puestos = []
    for en in enchufes or []:
        i = indice.get(en["hueso"])
        if i is None:
            continue
        t = np.asarray(en["posicion"], float) * ESCALA - cabeza[i]
        nodes.append({"name": en["nombre"], "translation": [float(v) for v in t]})
        nodes[i].setdefault("children", []).append(len(nodes) - 1)
        puestos.append(en["nombre"])
    ibm = np.tile(np.eye(4, dtype=np.float32), (n, 1, 1))
    ibm[:, 3, :3] = -cabeza.astype(np.float32)                                    # por columnas: la traslación va en la última fila del arreglo
    skin = {"joints": list(range(n)), "inverseBindMatrices": b.accessor(ibm.reshape(n, 16), "MAT4")}
    images, textures, materials, meshes, hechas = [], [], [], [], {}
    triangulos = 0
    escena_nodos = list(raices)
    base_nodo = None
    if any("escala" in an for an in animaciones or []):                              # un nodo sobre la raíz para aplastar y estirar desde los pies
        nodes.append({"name": "base", "children": list(raices)})
        base_nodo = len(nodes) - 1
        escena_nodos = [base_nodo]
    for m in escena.mallas:
        es_fondo = m.extra.get("clase") == "fondo"
        if es_fondo and not fondo:
            continue
        clave = id(m.tex)
        if clave not in hechas:
            images.append({"bufferView": b.view(_png(m.tex)), "mimeType": "image/png", "name": m.nombre})
            textures.append({"source": len(images) - 1, "sampler": 0})
            hechas[clave] = len(textures) - 1
        mat = {"name": m.nombre, "doubleSided": True, "pbrMetallicRoughness": {"baseColorTexture": {"index": hechas[clave]}, "metallicFactor": 0.0, "roughnessFactor": 0.85}}
        if sin_luces or es_fondo:
            mat["extensions"] = {"KHR_materials_unlit": {}}
        if m.tex.shape[-1] == 4 and int(m.tex[..., 3].min()) < 128:           # el anillo prestado no se pinta
            mat["alphaMode"], mat["alphaCutoff"] = "MASK", 0.5
        materials.append(mat)
        V = (m.V * ESCALA).astype(np.float32)
        nrm = R.normales_de_vertice(m.V, m.F).astype(np.float32)
        attrs = {"POSITION": b.accessor(V, "VEC3", 34962, minmax=True), "NORMAL": b.accessor(nrm, "VEC3", 34962),
                 "TEXCOORD_0": b.accessor(m.UV.astype(np.float32), "VEC2", 34962)}
        nodo = {"name": m.nombre}
        if "bi" in m.extra and not es_fondo:
            bw = m.extra["bw"].astype(np.float32)
            bw = bw / np.maximum(bw.sum(1, keepdims=True), 1e-9)
            bi = np.where(bw > 0, m.extra["bi"], 0).astype(np.uint16)
            attrs["JOINTS_0"] = b.accessor(bi, "VEC4", 34962)
            attrs["WEIGHTS_0"] = b.accessor(bw, "VEC4", 34962)
            nodo["skin"] = 0
        meshes.append({"name": m.nombre, "primitives": [{"attributes": attrs, "indices": b.accessor(m.F.astype(np.uint32).reshape(-1), "SCALAR", 34963),
                                                          "material": len(materials) - 1}]})
        nodo["mesh"] = len(meshes) - 1
        nodes.append(nodo)
        escena_nodos.append(len(nodes) - 1)
        triangulos += len(m.F)
    anims = []
    for an in animaciones or []:
        giros, raiz = np.asarray(an["giros"], np.float32), np.asarray(an.get("raiz", np.zeros((len(an["giros"]), 3))), np.float32) * ESCALA
        tiempos = (np.arange(len(giros), dtype=np.float32) / float(an["fps"])).astype(np.float32)
        t_acc = b.accessor(tiempos, "SCALAR", minmax=True)
        canales, muestras = [], []
        movidos = [i for i in range(n) if np.abs(giros[:, i] - np.array([0, 0, 0, 1], np.float32)).max() > 1e-5]
        interp = an.get("interpolacion", "LINEAR")
        for i in movidos:
            muestras.append({"input": t_acc, "output": b.accessor(giros[:, i], "VEC4"), "interpolation": interp})
            canales.append({"sampler": len(muestras) - 1, "target": {"node": i, "path": "rotation"}})
        if np.abs(raiz).max() > 1e-7 and raices:
            r = raices[0]
            base = np.asarray(nodes[r]["translation"], np.float32)
            muestras.append({"input": t_acc, "output": b.accessor(raiz + base, "VEC3"), "interpolation": interp})
            canales.append({"sampler": len(muestras) - 1, "target": {"node": r, "path": "translation"}})
        if "escala" in an and base_nodo is not None:
            S_ = np.asarray(an["escala"], np.float32)
            c = np.asarray(an["centro"], np.float32) * ESCALA
            muestras.append({"input": t_acc, "output": b.accessor(S_, "VEC3"), "interpolation": interp})
            canales.append({"sampler": len(muestras) - 1, "target": {"node": base_nodo, "path": "scale"}})
            muestras.append({"input": t_acc, "output": b.accessor((c - S_ * c).astype(np.float32), "VEC3"), "interpolation": interp})
            canales.append({"sampler": len(muestras) - 1, "target": {"node": base_nodo, "path": "translation"}})
        if canales:
            anims.append({"name": an["nombre"], "channels": canales, "samplers": muestras})
    while len(b.data) % 4:
        b.data.append(0)
    doc = {"asset": {"version": "2.0", "generator": "Kernel Academia"}, "scene": 0, "scenes": [{"name": "personaje", "nodes": escena_nodos}], "nodes": nodes,
           "meshes": meshes, "materials": materials, "textures": textures, "images": images, "skins": [skin],
           "samplers": [{"magFilter": 9729, "minFilter": 9729, "wrapS": 33071, "wrapT": 33071}],
           "accessors": b.accessors, "bufferViews": b.views, "buffers": [{"byteLength": len(b.data)}]}
    if anims:
        doc["animations"] = anims
    if any("extensions" in m for m in materials):
        doc["extensionsUsed"] = ["KHR_materials_unlit"]
    if extras:
        doc["scenes"][0]["extras"] = extras
    js = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(b.data)
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "wb") as fh:
        fh.write(struct.pack("<4sII", b"glTF", 2, total))
        fh.write(struct.pack("<I4s", len(js), b"JSON"))
        fh.write(js)
        fh.write(struct.pack("<I4s", len(b.data), b"BIN\x00"))
        fh.write(bytes(b.data))
    return {"bytes": total, "triangulos": int(triangulos), "huesos": n, "piezas": len(meshes), "animaciones": [a["name"] for a in anims], "enchufes": puestos}
