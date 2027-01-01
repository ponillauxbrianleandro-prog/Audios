"""La vegetación y las rocas del mundo: modelos CC0 preparados para el juego (raleados y simplificados) y árboles, matas y pasto propios.

Todo se escribe como GLB chico en `art/mundo/` con un catálogo; no usa Blender. Sin recursos bajados, quedan los propios: árboles con tronco, ramas y
hojas recortadas, rocas esculpidas y pasto de hoja fina (nunca esferas, conos ni cajas)."""
from __future__ import annotations

import hashlib
import io
import json
import shutil
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial.transform import Rotation

from ..character.gltf import _Bin
from ..dibujo import texturas as TX
from ..dibujo.malla import normales_de_vertice

TIPOS = {5120: "i1", 5121: "u1", 5122: "i2", 5123: "u2", 5125: "u4", 5126: "f4"}
ANCHO = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


# ------------------------------------------------------------------ leer glTF
def leer(ruta: Path) -> list:
    """[{"nombre", "partes": [{"V","N","UV","F","mat"}]}] con las transformaciones de cada nodo ya aplicadas, y los materiales con sus texturas."""
    ruta = Path(ruta)
    d = json.loads(ruta.read_text(encoding="utf-8"))
    bins = [(ruta.parent / b["uri"]).read_bytes() for b in d["buffers"]]

    def acc(i):
        a = d["accessors"][i]
        v = d["bufferViews"][a["bufferView"]]
        t, n = np.dtype("<" + TIPOS[a["componentType"]]), ANCHO[a["type"]]
        paso = v.get("byteStride") or t.itemsize * n
        ini = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        crudo = np.frombuffer(bins[v["buffer"]], np.uint8, paso * (a["count"] - 1) + t.itemsize * n, ini)
        if paso != t.itemsize * n:
            crudo = np.lib.stride_tricks.as_strided(crudo, (a["count"], t.itemsize * n), (paso, 1)).reshape(-1)
        return np.frombuffer(crudo.tobytes(), t).reshape(a["count"], n)

    def imagen(ref):
        if ref is None:
            return None
        src = d["textures"][ref["index"]]["source"]
        return ruta.parent / d["images"][src]["uri"]

    mats = []
    for m in d.get("materials", []):
        pbr = m.get("pbrMetallicRoughness", {})
        mats.append({"nombre": m.get("name", "m"), "color": imagen(pbr.get("baseColorTexture")), "normal": imagen(m.get("normalTexture"))})
    nodos = []
    for nodo in d.get("nodes", []):
        if "mesh" not in nodo:
            continue
        R = Rotation.from_quat(nodo.get("rotation", [0, 0, 0, 1])).as_matrix()
        s = np.array(nodo.get("scale", [1, 1, 1]), float)
        partes = []
        for p in d["meshes"][nodo["mesh"]]["primitives"]:
            V = acc(p["attributes"]["POSITION"]).astype(float) * s @ R.T
            N = acc(p["attributes"]["NORMAL"]).astype(float) @ R.T if "NORMAL" in p["attributes"] else None
            UV = acc(p["attributes"]["TEXCOORD_0"]).astype(float) if "TEXCOORD_0" in p["attributes"] else np.zeros((len(V), 2))
            F = acc(p["indices"]).astype(np.int64).reshape(-1, 3)
            partes.append({"V": V, "N": N, "UV": UV, "F": F, "mat": p.get("material", 0)})
        nodos.append({"nombre": nodo.get("name", ""), "partes": partes})
    return [nodos, mats]


# ------------------------------------------------------------------ simplificar
def _compactar(V, UV, F, N=None):
    usados, F = np.unique(F, return_inverse=True)
    F = F.reshape(-1, 3)
    return V[usados], UV[usados], F, None if N is None else N[usados]


def simplificar(V, UV, F, objetivo: int):
    """Agrupa vértices en una grilla cada vez más gruesa hasta quedar cerca de `objetivo` caras, sin mezclar costuras de textura."""
    if len(F) <= objetivo:
        return V, UV, F
    lado = float(np.ptp(V, 0).max())
    celda = lado / 220
    for _ in range(14):
        clave = np.concatenate([np.floor(V / celda), np.floor(UV * 24)], 1).astype(np.int64)
        _, inv = np.unique(clave, axis=0, return_inverse=True)
        inv = inv.ravel()
        G = inv[F]
        vivos = (G[:, 0] != G[:, 1]) & (G[:, 1] != G[:, 2]) & (G[:, 2] != G[:, 0])
        if vivos.sum() <= objetivo:
            break
        celda *= 1.25
    n = int(inv.max()) + 1
    cuantos = np.bincount(inv, minlength=n)[:, None]
    V2, U2 = np.zeros((n, 3)), np.zeros((n, 2))
    np.add.at(V2, inv, V)
    np.add.at(U2, inv, UV)
    V2, U2 = V2 / cuantos, U2 / cuantos
    G = G[vivos]
    _, unicas = np.unique(np.sort(G, 1), axis=0, return_index=True)
    V2, U2, G, _ = _compactar(V2, U2, G[np.sort(unicas)])
    return V2, U2, G


def ralear(V, UV, F, fraccion: float, agrandar: float, semilla: int = 1):
    """Para el follaje (miles de ramitas sueltas): se queda con una parte de las piezas y las agranda, así la copa conserva su silueta."""
    _, uno = np.unique(np.round(V, 4), axis=0, return_inverse=True)
    G = uno.ravel()[F]
    n = int(uno.max()) + 1
    union = coo_matrix((np.ones(2 * len(G)), (np.r_[G[:, 0], G[:, 1]], np.r_[G[:, 1], G[:, 2]])), shape=(n, n))
    isla_v = connected_components(union, directed=False)[1]
    isla = isla_v[G[:, 0]]
    islas = np.unique(isla)
    r = np.random.default_rng(semilla)
    quedan = r.choice(islas, max(1, int(len(islas) * fraccion)), replace=False)
    F = F[np.isin(isla, quedan)]
    iv = isla_v[uno.ravel()]
    centro = np.zeros((int(iv.max()) + 1, 3))
    np.add.at(centro, iv, V)
    centro /= np.maximum(np.bincount(iv, minlength=len(centro)), 1)[:, None]
    V = centro[iv] + (V - centro[iv]) * agrandar
    V, UV, F, _ = _compactar(V, UV, F)
    return V, UV, F


# ------------------------------------------------------------------ escribir
def escribir(ruta: Path, partes: list) -> int:
    """`partes`: [{"nombre","V","UV","F","color": bytes png/jpg|None,"normal": bytes|None,"tono": (r,g,b)|None,"recorte": bool}] -> triángulos."""
    b = _Bin()
    mats, prims, imgs, texs, tris = [], [], [], [], 0
    ruta.parent.mkdir(parents=True, exist_ok=True)

    def textura(datos: bytes) -> dict:                     # las texturas quedan aparte y se comparten entre piezas
        nombre = hashlib.sha1(datos).hexdigest()[:16] + (".png" if datos[:4] == b"\x89PNG" else ".jpg")
        destino = ruta.parent / "tex" / nombre
        if not destino.is_file():
            destino.parent.mkdir(exist_ok=True)
            destino.write_bytes(datos)
        imgs.append({"uri": "tex/" + nombre})
        texs.append({"source": len(imgs) - 1, "sampler": 0})
        return {"index": len(texs) - 1}

    for p in partes:
        V, F = p["V"].astype(np.float32), p["F"]
        N = p.get("N")
        N = normales_de_vertice(p["V"], F) if N is None else N
        pbr = {"metallicFactor": 0.0, "roughnessFactor": 0.85, "baseColorFactor": [*p.get("tono", (1.0, 1.0, 1.0)), 1.0]}
        if p.get("color"):
            pbr["baseColorTexture"] = textura(p["color"])
        m = {"name": p["nombre"], "doubleSided": True, "pbrMetallicRoughness": pbr}
        if p.get("normal"):
            m["normalTexture"] = textura(p["normal"])
        if p.get("recorte"):
            m.update(alphaMode="MASK", alphaCutoff=0.35)
        mats.append(m)
        prims.append({"attributes": {"POSITION": b.accessor(V, "VEC3", 34962, minmax=True), "NORMAL": b.accessor(np.asarray(N, np.float32), "VEC3", 34962),
                                     "TEXCOORD_0": b.accessor(p["UV"].astype(np.float32), "VEC2", 34962)},
                      "indices": b.accessor(F.astype(np.uint32).reshape(-1), "SCALAR", 34963), "material": len(mats) - 1})
        tris += len(F)
    while len(b.data) % 4:
        b.data.append(0)
    doc = {"asset": {"version": "2.0", "generator": "Kernel"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": "pieza", "mesh": 0}],
           "meshes": [{"primitives": prims}], "materials": mats, "accessors": b.accessors, "bufferViews": b.views, "buffers": [{"byteLength": len(b.data)}]}
    if imgs:
        doc.update(images=imgs, textures=texs, samplers=[{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}])
    js = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    js += b" " * (-len(js) % 4)
    ruta.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(b.data)) + struct.pack("<I4s", len(js), b"JSON") + js
                     + struct.pack("<I4s", len(b.data), b"BIN\x00") + bytes(b.data))
    return tris


# ------------------------------------------------------------------ propios
def _png(a: np.ndarray) -> bytes:
    out = io.BytesIO()
    Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(out, "PNG", optimize=True)
    return out.getvalue()


def ramillete(semilla: int, verde=(0.27, 0.43, 0.14), lado: int = 256) -> bytes:
    """La textura de una ramita con hojas (RGBA): cada hoja con su silueta, nervadura y tono."""
    r = np.random.default_rng(semilla)
    S = lado * 3
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.line([(S * 0.5, S), (S * 0.5, S * 0.25)], fill=(78, 60, 38, 255), width=S // 60)
    for i in range(46):
        t = r.uniform(0.05, 1.0)
        base = np.array([S * 0.5 + r.normal(0, S * 0.05), S * (0.95 - 0.72 * t)])
        ang = r.uniform(-1.9, 1.9) + (r.random() < 0.5) * 0.0
        dire = np.array([np.sin(ang), -np.cos(ang) * 0.9 - 0.25])
        dire /= np.linalg.norm(dire)
        largo = S * r.uniform(0.17, 0.30) * (1 - 0.25 * t)
        lado_v = np.array([-dire[1], dire[0]])
        u = np.linspace(0, 1, 14)
        borde = (np.sin(np.pi * u ** 0.8) * (1 - 0.15 * u))[:, None] * lado_v * largo * 0.26
        eje = base + dire * (u * largo)[:, None]
        pts = [tuple(p) for p in np.concatenate([eje + borde, (eje - borde)[::-1]])]
        k = r.uniform(0.72, 1.32)
        col = tuple(int(255 * np.clip(c * k + (r.uniform(-0.03, 0.06) if n == 0 else 0), 0, 1)) for n, c in enumerate(verde))
        d.polygon(pts, fill=(*col, 255))
        d.line([tuple(base), tuple(base + dire * largo * 0.85)], fill=(*(min(255, int(c * 1.3)) for c in col), 255), width=max(1, S // 300))
    a = np.asarray(im.resize((lado, lado), Image.LANCZOS), np.float32) / 255.0
    a[..., :3] = np.where(a[..., 3:] > 0.02, a[..., :3], np.array(verde, np.float32))          # sin halo oscuro al reducir
    return _png(a)


def corteza(semilla: int) -> tuple:
    r = np.random.default_rng(semilla)
    surcos = np.clip(1 - np.abs(TX._ruido(r, 9, estira=(1.0, 5.0))) * 5, 0, 1)
    h = -1.4 * surcos + 0.9 * TX._ruido(r, 30, estira=(1.0, 3.0)) + 0.3 * TX._ruido(r, 3)
    v = 0.78 + 0.16 * TX._ruido(r, 45) - 0.3 * surcos + 0.08 * TX._ruido(r, 5)
    color = v[..., None] * np.array([0.44, 0.34, 0.25], np.float32)
    return _png(color), TX._png(TX._normales(h, 3.0))


def _tubo(camino: np.ndarray, radios: np.ndarray, lados: int = 9):
    t = np.gradient(camino, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    ref = np.where(np.abs(t[:, 1:2]) > 0.9, np.array([1.0, 0, 0]), np.array([0, 1.0, 0]))
    a = np.cross(t, ref)
    a /= np.linalg.norm(a, axis=1, keepdims=True)
    b = np.cross(t, a)
    ang = np.linspace(0, 2 * np.pi, lados + 1)
    V = camino[:, None] + (a[:, None] * np.cos(ang)[None, :, None] + b[:, None] * np.sin(ang)[None, :, None]) * radios[:, None, None]
    largo = np.r_[0, np.cumsum(np.linalg.norm(np.diff(camino, axis=0), axis=1))]
    UV = np.stack(np.broadcast_arrays(ang[None, :] / (2 * np.pi) * 2, largo[:, None] * 0.6), 2)
    F, n = [], lados + 1
    for j in range(len(camino) - 1):
        for i in range(lados):
            p = j * n + i
            F += [[p, p + 1, p + n], [p + 1, p + n + 1, p + n]]
    return V.reshape(-1, 3), UV.reshape(-1, 2), np.array(F)


def _juntar(trozos: list):
    V, UV, F, n = [], [], [], 0
    for v, u, f in trozos:
        V.append(v)
        UV.append(u)
        F.append(f + n)
        n += len(v)
    return np.concatenate(V), np.concatenate(UV), np.concatenate(F)


def _tarjetas(centros: np.ndarray, tam: np.ndarray, r: np.random.Generator, medio: np.ndarray):
    """Tarjetas de hojas: dos triángulos curvados por ramita, con la normal hacia afuera de la copa (así la luz la modela como un volumen)."""
    V, UV, F, N = [], [], [], []
    for i, (c, s) in enumerate(zip(centros, tam)):
        R = Rotation.from_euler("yxz", [r.uniform(0, 6.28), r.uniform(-1.0, 0.7), r.uniform(-0.6, 0.6)]).as_matrix()
        base = np.array([[-0.5, -0.5, 0], [0.5, -0.5, 0], [0.5, 0.5, 0.0], [-0.5, 0.5, 0.0], [0.0, -0.5, 0.16], [0.0, 0.5, 0.16]]) * s
        q = base @ R.T + c
        afuera = q - medio
        afuera /= np.maximum(np.linalg.norm(afuera, axis=1, keepdims=True), 1e-9)
        V.append(q)
        N.append(afuera)
        UV.append(np.array([[0, 1], [1, 1], [1, 0], [0, 0], [0.5, 1], [0.5, 0]], float))
        F.append(np.array([[0, 4, 5], [0, 5, 3], [4, 1, 2], [4, 2, 5]]) + 6 * i)
    return np.concatenate(V), np.concatenate(UV), np.concatenate(F), np.concatenate(N)


def frondoso(semilla: int, lejos: bool = False) -> list:
    """Un árbol de hoja ancha de 6 m: tronco torcido, ramas que se abren y cientos de ramitas."""
    r = np.random.default_rng(semilla)
    alto = 6.0
    s = np.linspace(0, 1, 9)[:, None]
    tronco = np.array([0, 1.0, 0]) * s * alto * 0.55 + np.sin(s * r.uniform(2, 4)) * r.normal(0, 0.18, 3) * np.array([1, 0, 1])
    rad = 0.24 * (1 - 0.6 * s[:, 0]) + 0.16 * np.exp(-s[:, 0] * 14)
    maderas = [_tubo(tronco, rad, 10 if not lejos else 6)]
    puntas = []
    for k in range(7):
        i = int(r.integers(4, 9))
        ang = k * 2.4 + r.uniform(-0.4, 0.4)
        dire = np.array([np.cos(ang), r.uniform(0.45, 1.3), np.sin(ang)])
        dire /= np.linalg.norm(dire)
        largo = r.uniform(1.4, 2.4)
        u = np.linspace(0, 1, 6)[:, None]
        rama = tronco[min(i, 8)] + dire * u * largo + np.array([0, 0.5, 0]) * u ** 2 + r.normal(0, 0.07, (6, 3)) * u
        if not lejos:
            maderas.append(_tubo(rama, 0.09 * (1 - 0.8 * u[:, 0]) + 0.012, 6))
        puntas += [rama[-1], rama[-2], rama[3]]
    puntas.append(tronco[-1] + (0, 0.9, 0))
    puntas = np.array(puntas)
    por = 16 if not lejos else 4
    centros = np.repeat(puntas, por, 0) + r.normal(0, 0.38, (len(puntas) * por, 3)) * np.array([1.15, 0.8, 1.15])
    tam = r.uniform(0.42, 0.72, len(centros)) * (1.0 if not lejos else 1.9)
    medio = puntas.mean(0) - (0, 0.6, 0)
    V, UV, F, N = _tarjetas(centros, tam, r, medio)
    color, normal = corteza(semilla)
    mv, mu, mf = _juntar(maderas)
    return [{"nombre": "corteza", "V": mv, "UV": mu, "F": mf, "color": color, "normal": normal},
            {"nombre": "hoja", "V": V, "UV": UV, "F": F, "N": N, "color": ramillete(semilla), "recorte": True}]


def penacho(semilla: int, hojas: int = 60, alto: float = 0.36, radio: float = 0.28) -> list:
    """Una mata de pasto: hojas finas que nacen juntas, se curvan y terminan en punta. El color va en la textura (base oscura, punta clara)."""
    r = np.random.default_rng(semilla)
    trozos = []
    for _ in range(hojas):
        a, d = r.uniform(0, 6.28), radio * np.sqrt(r.random())
        base = np.array([np.cos(a) * d, 0.0, np.sin(a) * d])
        cae = r.uniform(0, 6.28)
        inclina = r.uniform(0.15, 0.7)
        h = alto * r.uniform(0.55, 1.25)
        s = np.linspace(0, 1, 5)[:, None]
        eje = base + np.array([0, 1.0, 0]) * s * h + np.array([np.cos(cae), -0.35, np.sin(cae)]) * s ** 2 * h * inclina
        ancho = np.array([np.sin(cae), 0, -np.cos(cae)]) * (0.017 * (1 - s ** 2) + 0.0015)
        V = np.concatenate([eje - ancho, eje + ancho])
        u = r.uniform(0, 0.75)
        UV = np.concatenate([np.stack([np.full(5, x), 1 - s[:, 0]], 1) for x in (u, u + 0.25)])
        F = np.array([[i, i + 5, i + 1] for i in range(4)] + [[i + 1, i + 5, i + 6] for i in range(4)])
        trozos.append((V, UV, F))
    V, UV, F = _juntar(trozos)
    v = np.linspace(1, 0, 128)[:, None]
    u = np.random.default_rng(semilla + 1).uniform(0.82, 1.15, 24).repeat(6)[None, :144]
    base, punta = np.array([0.17, 0.27, 0.07]), np.array([0.55, 0.68, 0.26])
    tex = (base + (punta - base) * (v ** 1.2)[..., None]) * u[..., None]
    N = np.tile([0.0, 1.0, 0.0], (len(V), 1))                                    # la luz las trata como el suelo: sin parpadeo
    return [{"nombre": "pasto", "V": V, "UV": UV, "F": F, "N": N, "color": _png(tex)}]


def penasco(semilla: int, lejos: bool = False) -> list:
    """Una roca esculpida: una esfera subdividida y deformada con ruido, aplastada y partida en facetas."""
    r = np.random.default_rng(semilla)
    n = 40 if not lejos else 14
    t = np.linspace(0, np.pi, n)
    p = np.linspace(0, 2 * np.pi, 2 * n)
    T, P = np.meshgrid(t, p, indexing="ij")
    D = np.stack([np.sin(T) * np.cos(P), np.cos(T), np.sin(T) * np.sin(P)], -1).reshape(-1, 3)
    rad = np.ones(len(D))
    for frec, fuerza in ((1.6, 0.28), (3.5, 0.13), (8.0, 0.055), (19.0, 0.02)):
        q = r.standard_normal((9, 3))
        q /= np.linalg.norm(q, axis=1, keepdims=True)
        rad += fuerza * np.sin(D @ q.T * frec + r.uniform(0, 6.28, 9)).sum(1) / 2.6
    for _ in range(11):                                                          # planos de fractura
        eje = r.standard_normal(3)
        eje /= np.linalg.norm(eje)
        corte = r.uniform(0.72, 0.98)
        proy = (D * rad[:, None]) @ eje
        rad = np.where(proy > corte, rad * corte / np.maximum(proy, 1e-6), rad)
    V = D * rad[:, None] * np.array([1.0, 0.68, 0.85])
    UV = np.stack([P.ravel() / (2 * np.pi) * 3, T.ravel() / np.pi * 1.5], 1)
    m = 2 * n
    F = []
    for j in range(n - 1):
        for i in range(m - 1):
            a = j * m + i
            F += [[a, a + 1, a + m], [a + 1, a + m + 1, a + m]]
    ruido = TX._ruido(r, 20)
    grano = TX._ruido(r, 3)
    musgo = np.clip(TX._ruido(r, 35) * 3 - 0.6, 0, 1)[..., None]
    base = (0.46 + 0.14 * ruido + 0.07 * grano)[..., None] * np.array([1.0, 0.97, 0.92])
    color = base * (1 - musgo) + np.array([0.18, 0.26, 0.09]) * (0.9 + 0.5 * grano[..., None]) * musgo
    h = 1.4 * ruido + 0.5 * grano - 0.8 * np.clip(1 - np.abs(TX._ruido(r, 14)) * 7, 0, 1)
    return [{"nombre": "roca", "V": V, "UV": UV, "F": np.array(F), "color": _png(color), "normal": TX._png(TX._normales(h, 3.0))}]


# ------------------------------------------------------------------ el cielo
def leer_hdr(ruta: Path) -> np.ndarray:
    """Radiance RGBE (con o sin RLE nuevo) -> float32 (alto, ancho, 3)."""
    datos = Path(ruta).read_bytes()
    fin = datos.index(b"\n\n") + 2
    corte = datos.index(b"\n", fin)
    _, h, _, w = datos[fin:corte].split()
    h, w = int(h), int(w)
    a = np.frombuffer(datos, np.uint8, offset=corte + 1)
    out = np.zeros((h, w, 4), np.uint8)
    i = 0
    for y in range(h):
        if a[i] != 2 or a[i + 1] != 2:
            raise ValueError("formato HDR sin RLE: no se lee")
        i += 4
        for c in range(4):
            x = 0
            while x < w:
                n = int(a[i])
                if n > 128:
                    n -= 128
                    out[y, x:x + n, c] = a[i + 1]
                    i += 2
                else:
                    out[y, x:x + n, c] = a[i + 1:i + 1 + n]
                    i += 1 + n
                x += n
    return out[..., :3].astype(np.float32) * np.ldexp(1.0, out[..., 3:].astype(np.int32) - 136).astype(np.float32)


def sol_del_cielo(ruta: Path) -> dict:
    """Dónde está el sol en el cielo panorámico (para que las sombras caigan del lado correcto)."""
    img = leer_hdr(ruta)
    l = img @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    h, w = l.shape
    mascara = l >= np.percentile(l, 99.97)
    ys, xs = np.nonzero(mascara)
    color = img[mascara].mean(0)
    u, v = (xs.mean() + 0.5) / w, (ys.mean() + 0.5) / h
    # convención de PanoramaSkyMaterial: u=0,5 mira a -Z
    az, el = (u - 0.5) * 2 * np.pi, (0.5 - v) * np.pi
    return {"direccion": [float(np.sin(az) * np.cos(el)), float(np.sin(el)), float(-np.cos(az) * np.cos(el))],
            "color": [float(x) for x in color / max(float(color.max()), 1e-6)]}


def suelo_propio(clase: str, semilla: int) -> dict:
    r = np.random.default_rng(semilla + len(clase))
    grande, medio, fino = TX._ruido(r, 45), TX._ruido(r, 12), TX._ruido(r, 2.5)
    tono = {"pasto": (0.24, 0.33, 0.11), "bosque": (0.25, 0.19, 0.11), "arena": (0.66, 0.56, 0.40), "roca": (0.40, 0.39, 0.37)}[clase]
    h = 1.2 * grande + 0.8 * medio + 0.6 * fino
    color = (np.array(tono, np.float32) * (1.0 + 0.22 * grande + 0.18 * medio + 0.22 * fino)[..., None])
    return {"color": _png(color), "normal": TX._png(TX._normales(h, 2.0)), "rugosidad": _png(np.repeat((0.88 + 0.1 * fino)[..., None], 3, 2))}


# ------------------------------------------------------------------ modelos libres preparados
def _bytes(ruta) -> bytes | None:
    return Path(ruta).read_bytes() if ruta and Path(ruta).is_file() else None


def _con_recorte(color: Path, alfa: Path) -> bytes:
    a = np.asarray(Image.open(color).convert("RGB"))
    m = np.asarray(Image.open(alfa).convert("L").resize(a.shape[1::-1]))
    out = io.BytesIO()
    Image.fromarray(np.dstack([a, m])).save(out, "PNG", optimize=True)
    return out.getvalue()


def _asentar(partes: list) -> tuple:
    """Lleva la pieza al origen (apoyada en el piso, centrada) -> (alto, radio)."""
    todo = np.concatenate([p["V"] for p in partes])
    base = np.array([np.median(todo[:, 0]), np.percentile(todo[:, 1], 0.5), np.median(todo[:, 2])])
    for p in partes:
        p["V"] = p["V"] - base
    todo = todo - base
    return float(np.percentile(todo[:, 1], 99.8)), float(np.percentile(np.linalg.norm(todo[:, [0, 2]], axis=1), 97))


def preparar_modelo(gltf: Path, papel: str) -> list:
    """-> [(variante, partes cerca, partes lejos | None)]"""
    nodos, mats = leer(gltf)
    alfa = next((p for p in (gltf.parent / "textures").glob("*alpha*")), None)
    topes = {"pino": 3, "piedras": 6, "flor": 4, "diente": 3, "pasto": 5, "mata": 4, "helecho": 4, "roca": 1, "tocon": 1}
    salida = []
    orden = sorted(nodos, key=lambda n: -sum(len(p["F"]) for p in n["partes"]))
    for n, nodo in enumerate(orden[:topes.get(papel, 4)]):
        def armar(lejos: bool) -> list:
            partes = []
            for p in nodo["partes"]:
                mat = mats[p["mat"]]
                V, UV, F = p["V"], p["UV"], p["F"]
                hojas = papel == "pino" and "twig" in mat["nombre"]
                if hojas:
                    V, UV, F = ralear(V, UV, F, 0.035 if lejos else 0.16, 2.9 if lejos else 1.75, n)
                elif papel in ("roca", "tocon", "piedras"):
                    V, UV, F = simplificar(V, UV, F, 600 if lejos else 4500)
                elif papel == "pino":
                    V, UV, F = simplificar(V, UV, F, 150 if lejos else 700)
                elif lejos:
                    V, UV, F = ralear(V, UV, F, 0.4, 1.35, n)
                color = _con_recorte(mat["color"], alfa) if hojas and alfa and mat["color"] else _bytes(mat["color"])
                nombre = "hoja" if hojas or papel in ("mata", "helecho", "flor", "diente", "pasto") else ("roca" if papel in ("roca", "piedras") else "corteza")
                partes.append({"nombre": nombre, "V": V, "UV": UV, "F": F, "color": color, "normal": _bytes(mat["normal"]), "recorte": hojas})
            return partes
        cerca = armar(False)
        lejos = armar(True) if papel in ("pino", "roca", "piedras") else None
        salida.append((f"{papel}_{n}", cerca, lejos))
    return salida


def preparar(destino: Path, modelos: dict, *, suelos: dict | None = None, cielo: Path | None = None, semilla: int = 7, progress=None) -> dict:
    """Escribe `destino` con los GLB y `catalogo.json`. `modelos`: {papel: ruta .gltf} de los recursos libres (puede venir vacío)."""
    P = progress or (lambda *_: None)
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    cat: dict = {}

    def sumar(clase: str, nombre: str, cerca: list, lejos: list | None = None, *, propio: bool):
        alto, radio = _asentar(cerca)
        tris = escribir(destino / f"{nombre}.glb", cerca)
        d = {"glb": f"{nombre}.glb", "alto": round(alto, 3), "radio": round(radio, 3), "triangulos": tris, "propio": propio}
        if lejos:
            _asentar(lejos)
            escribir(destino / f"{nombre}_lejos.glb", lejos)
            d["lejos"] = f"{nombre}_lejos.glb"
        cat.setdefault(clase, []).append(d)

    P(0.05, "Árboles de hoja ancha…")
    for i in range(3):
        sumar("frondoso", f"frondoso_{i}", frondoso(semilla + i), frondoso(semilla + i, lejos=True), propio=True)
    P(0.25, "Pasto…")
    for i in range(3):
        sumar("cesped", f"cesped_{i}", penacho(semilla + 10 + i), propio=True)
    clases = {"pino": "pino", "roca": "roca", "piedras": "roca", "helecho": "mata", "mata": "mata", "flor": "flor", "diente": "flor", "pasto": "pastizal", "tocon": "tocon"}
    for i, (papel, ruta) in enumerate(modelos.items()):
        P(0.3 + 0.65 * i / max(1, len(modelos)), f"Preparando {papel}…")
        for nombre, cerca, lejos in preparar_modelo(Path(ruta), papel):
            sumar(clases[papel], nombre, cerca, lejos, propio=False)
    for clase, n in (("roca", 3), ("pino", 0)):
        if clase not in cat:
            for i in range(n):
                sumar("roca", f"penasco_{i}", penasco(semilla + 20 + i), penasco(semilla + 20 + i, lejos=True), propio=True)
    (destino / "suelos").mkdir(exist_ok=True)
    for k in ("pasto", "bosque", "arena", "roca"):                    # lo que no se pudo bajar se pinta acá
        maps = (suelos or {}).get(k)
        if maps:
            for m_, ruta in maps.items():
                shutil.copyfile(ruta, destino / "suelos" / f"{k}_{m_}.jpg")
        else:
            for m_, datos in suelo_propio(k, semilla).items():
                Image.open(io.BytesIO(datos)).convert("RGB").save(destino / "suelos" / f"{k}_{m_}.jpg", quality=92)
    extra = {}
    if cielo and Path(cielo).is_file():
        shutil.copyfile(cielo, destino / "cielo.hdr")
        extra["cielo"] = {"archivo": "cielo.hdr", **sol_del_cielo(cielo)}
    cat["_"] = extra
    (destino / "catalogo.json").write_text(json.dumps(cat, indent=1), encoding="utf-8")
    P(1.0, "Vegetación lista.")
    return cat
