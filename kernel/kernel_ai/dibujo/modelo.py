"""El personaje dibujado, como modelo 3D con esqueleto y animaciones (GLB): lo que camina dentro del juego.

Es la misma construcción de la hoja (cuerpo, prendas, ojos, cejas y mechones). Cada vértice se ata a 18 huesos; la ropa hereda los
pesos del punto del cuerpo que tiene debajo. No usa Blender ni imágenes: el color va por vértice."""
from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from ..character.gltf import _Bin, _quat
from ..pro3d import anatomia as A
from . import hoja
from . import pelo as P
from . import render as R
from .malla import normales_de_vertice
from .pintor import rgb

HUESOS = ["cadera", "columna", "pecho", "cuello", "cabeza"] + [f"{n}_{l}" for l in "LR" for n in ("brazo", "antebrazo", "mano", "muslo", "pierna", "pie")]
PADRE = {"columna": "cadera", "pecho": "columna", "cuello": "pecho", "cabeza": "cuello",
         **{f"{n}_{l}": (f"{p}_{l}" if p not in ("pecho", "cadera") else p) for l in "LR"
            for n, p in (("brazo", "pecho"), ("antebrazo", "brazo"), ("mano", "antebrazo"), ("muslo", "cadera"), ("pierna", "muslo"), ("pie", "pierna"))}}
DE_ANATOMIA = {"root": "cadera", "spine04": "columna", "spine02": "pecho", "neck01": "cuello", "head": "cabeza",
               **{f"{de}.{l}": f"{a}_{l}" for l in "LR" for de, a in (("upperarm01", "brazo"), ("lowerarm01", "antebrazo"), ("wrist", "mano"), ("upperleg01", "muslo"),
                                                                     ("lowerleg01", "pierna"), ("foot", "pie"))}}
ESCALA = 0.1                                           # decímetros -> metros


def _mapa(a: dict) -> np.ndarray:
    """A qué hueso del juego va cada hueso de la anatomía: el propio o el del antepasado más cercano."""
    out = np.zeros(len(a["bones"]), int)
    for i, nombre in enumerate(a["bones"]):
        j = i
        while j >= 0 and a["bones"][j] not in DE_ANATOMIA:
            j = int(a["parent"][j])
        out[i] = HUESOS.index(DE_ANATOMIA[a["bones"][j]]) if j >= 0 else 0
    return out


def _juego_de_pesos(c) -> np.ndarray:
    """(vértices del cuerpo, huesos)."""
    mapa = _mapa(c.a)
    W = np.zeros((len(c.V), len(HUESOS)))
    for k in range(4):
        np.add.at(W, (np.arange(len(c.V)), mapa[c.a["bi"][:len(c.V), k]]), c.a["bw"][:len(c.V), k])
    return W / np.maximum(W.sum(1, keepdims=True), 1e-9)


def _cintas_de_curvas(d: dict, prefijo: str) -> tuple:
    """Curvas finas (cejas, pestañas) como tiras planas mirando al frente."""
    p, n, r, col = d[prefijo + "_p"], d[prefijo + "_n"], d[prefijo + "_r"], d[prefijo + "_c"]
    V, F, C, i = [], [], [], 0
    for largo in n:
        q = p[i:i + largo]
        t = np.gradient(q, axis=0)
        lado = np.cross(t, [0.0, 0.0, 1.0])
        lado /= np.maximum(np.linalg.norm(lado, axis=1, keepdims=True), 1e-9)
        lado *= (r[i:i + largo] * 1.6)[:, None]
        base = sum(len(x) for x in V)
        V.append(np.stack([q + lado, q - lado], 1).reshape(-1, 3))
        C.append(np.repeat(col[i:i + largo], 2, axis=0))
        for s in range(largo - 1):
            a = base + 2 * s
            F += [(a, a + 1, a + 2), (a + 1, a + 3, a + 2)]
        i += largo
    return np.concatenate(V), np.array(F), np.concatenate(C)


def _alisar(V: np.ndarray, F: np.ndarray, w: np.ndarray, vueltas: int) -> np.ndarray:
    """Promedia los pesos entre vecinos: sin saltos bruscos la tela se estira en vez de rasgarse (los vértices repetidos cuentan como uno)."""
    _, uno = np.unique(np.round(V, 3), axis=0, return_inverse=True)
    uno = uno.ravel()
    n = int(uno.max()) + 1
    junto = np.zeros((n, w.shape[1]))
    np.add.at(junto, uno, w)
    junto /= np.bincount(uno, minlength=n)[:, None]
    aristas = uno[np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])]
    aristas = np.concatenate([aristas, aristas[:, ::-1]])
    grado = np.maximum(np.bincount(aristas[:, 0], minlength=n), 1)[:, None]
    for _ in range(vueltas):
        suma = np.zeros_like(junto)
        np.add.at(suma, aristas[:, 0], junto[aristas[:, 1]])
        junto = 0.5 * junto + 0.5 * suma / grado
    return junto[uno]


def piezas_3d(f: dict) -> tuple:
    """-> (cuerpo, [(nombre, V, F, color lineal por vértice, rugosidad, pesos)])."""
    c, piezas, mech = hoja.armar(f)
    W = _juego_de_pesos(c)
    arbol = cKDTree(c.V)
    ojos = R.ojos(c, f, np.array([0.0, -0.04, 1.0]))            # mira al frente
    usados = np.unique(c.F)
    azar = np.random.default_rng(f["semilla"] + 77)
    out = []

    brazos = [i for i, h in enumerate(HUESOS) if h.split("_")[0] in ("brazo", "antebrazo", "mano")]

    def pesos(V, nombre, F=None):
        _, i = arbol.query(V, k=12)
        w = W[i].mean(1)
        if F is not None:
            w = _alisar(V, F, w, 40)
        if any(x in nombre for x in ("morral", "correa", "cinturón", "bolsillo")):       # cuelgan del tronco: el brazo no las arrastra
            w[:, brazos] = 0
            w[:, HUESOS.index("pecho")] += 1e-3
        if nombre == "faldón":                          # el vuelo del abrigo sigue a la cadera más que a las piernas
            w = w * 0.35
            w[:, HUESOS.index("cadera")] += 0.65
        return w

    # la piel que queda a la vista (cabeza, cuello, manos y antebrazos): lo demás lo tapa la ropa y al moverse la atravesaría
    visibles = [HUESOS.index(h) for h in ("cabeza", "cuello", "mano_L", "mano_R", "antebrazo_L", "antebrazo_R")]
    piel = W[:, visibles].sum(1) > 0.5
    F = c.F[piel[c.F].all(1)]
    out.append(("piel", c.V, F, R._lineal(np.clip(R.color_de_piel(c, f), 0, 1)), 0.6, W))
    for p in piezas:
        if p.material in ("piel", "ojo"):
            continue
        base = rgb(p.color).astype(float)
        ruido = azar.normal(1.0, 0.045, (len(p.V), 1))
        col = np.tile(base, (len(p.V), 1)) * ruido
        if "suela" in p.extra:
            col[p.V[:, 1] < p.extra["suela"]] *= 0.4
        out.append((p.nombre, p.V, p.F, R._lineal(np.clip(col, 0, 1)), 0.5 if p.material == "cuero" else 0.9, pesos(p.V, p.nombre, p.F)))
    for lado in "LR":
        for clase in ("esclera", "iris"):
            V = ojos[f"{clase}_{lado}_V"]
            w = np.zeros((len(V), len(HUESOS)))
            w[:, HUESOS.index("cabeza")] = 1
            out.append((f"{clase}_{lado}", V, ojos[f"{clase}_{lado}_F"], np.clip(ojos[f"{clase}_{lado}_C"], 0, 1), 0.25, w))
    raiz, punta = rgb(f["pelo"]["raiz"]).astype(float), rgb(f["pelo"]["puntas"]).astype(float)
    V0, F0 = P.casquete(c)
    tiras = [P.cintas(mech, g) for g in (0, 90)]                  # cruzadas: el pelo tiene cuerpo desde cualquier lado
    V = np.concatenate([V0] + [t[0] for t in tiras])
    F = np.concatenate([F0, tiras[0][1] + len(V0), tiras[1][1] + len(V0) + len(tiras[0][0])])
    s = np.clip((c.y["ojo"] - V[:, 1]) / 2.2, 0, 1)[:, None]
    col = (raiz + (punta - raiz) * s) * azar.uniform(0.8, 1.2, (len(V), 1))
    w = pesos(V, "pelo")
    w[V[:, 1] > c.y["cuello"]] = np.eye(len(HUESOS))[HUESOS.index("cabeza")]
    out.append(("pelo", V, F, R._lineal(np.clip(col, 0, 1)), 0.45, w))
    finos = R.cejas_y_pestanas(c, f)
    for prefijo in ("cejas", "pestanas"):
        V, F, col = _cintas_de_curvas(finos, prefijo)
        w = np.zeros((len(V), len(HUESOS)))
        w[:, HUESOS.index("cabeza")] = 1
        out.append((prefijo, V, F, np.clip(col, 0, 1), 0.7, w))
    return c, out


# ------------------------------------------------------------------ animaciones (radianes, ejes del mundo; x negativa lleva la pierna adelante)
def _rot(x=0.0, y=0.0, z=0.0) -> np.ndarray:
    return A.rotacion((x, y, z))


def _pose(nombre: str, t: float) -> tuple:
    """t en [0,1) -> ({hueso: rotación}, subida de la cadera en metros)."""
    s, c = np.sin(2 * np.pi * t), np.cos(2 * np.pi * t)
    g: dict = {}
    sube = 0.0
    if nombre == "reposo":
        g = {"pecho": _rot(x=-0.018 * s), "cabeza": _rot(x=0.012 * s), "brazo_L": _rot(z=-0.012 * s), "brazo_R": _rot(z=0.012 * s)}
        sube = 0.004 * s
    elif nombre in ("caminar", "correr"):
        corre = nombre == "correr"
        pierna, rodilla, brazo, codo = (0.85, 1.35, 0.75, 1.15) if corre else (0.45, 0.65, 0.32, 0.25)
        for lado, fase in (("L", 1.0), ("R", -1.0)):
            g[f"muslo_{lado}"] = _rot(x=-pierna * s * fase)
            g[f"pierna_{lado}"] = _rot(x=rodilla * max(0.0, c * fase) + 0.05)
            g[f"pie_{lado}"] = _rot(x=-0.18 * s * fase)
            g[f"brazo_{lado}"] = _rot(x=brazo * s * fase, z=-0.10 if lado == "L" else 0.10)
            g[f"antebrazo_{lado}"] = _rot(x=-codo - 0.12 * max(0.0, -s * fase))
        g["columna"] = _rot(x=0.16 if corre else 0.04, y=0.06 * s)
        g["pecho"] = _rot(y=-0.10 * s)
        sube = (0.05 if corre else 0.022) * (abs(c) - 0.6)
    elif nombre == "saltar":
        for lado, k in (("L", 1.0), ("R", 0.55)):
            g[f"muslo_{lado}"] = _rot(x=-0.9 * k)
            g[f"pierna_{lado}"] = _rot(x=1.3 * k)
        g["brazo_L"], g["brazo_R"] = _rot(x=-0.5, z=0.25), _rot(x=-0.5, z=-0.25)
        g["antebrazo_L"] = g["antebrazo_R"] = _rot(x=-0.6)
    return g, sube


ANIMACIONES = {"reposo": (2.4, 24), "caminar": (1.0, 20), "correr": (0.66, 16), "saltar": (0.5, 2)}


def exportar(f: dict, ruta) -> dict:
    """Escribe el GLB. -> {"bytes", "triangulos", "huesos", "animaciones", "alto_m"}."""
    c, partes = piezas_3d(f)
    piso = c.y["piso"]

    def m(V):
        return (np.asarray(V, float) - [0.0, piso, 0.0]) * ESCALA

    juntas = {}
    for de, a in DE_ANATOMIA.items():
        i = c.a["index"][de]
        juntas[a] = m(c.M[i][:, :3] @ c.a["head"][i] + c.M[i][:, 3])
    b = _Bin()
    materiales, prims, tris = [], [], 0
    for nombre, V, F, col, rugoso, w in partes:
        usados, F = np.unique(F, return_inverse=True)
        F = F.reshape(-1, 3)
        V, col, w = m(V[usados]), col[usados], w[usados]
        orden = np.argsort(-w, axis=1)[:, :4]
        pw = np.take_along_axis(w, orden, 1)
        pw = (pw / pw.sum(1, keepdims=True)).astype(np.float32)
        orden = np.where(pw > 0, orden, 0)
        materiales.append({"name": nombre, "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0, "roughnessFactor": rugoso}})
        prims.append({"attributes": {"POSITION": b.accessor(V.astype(np.float32), "VEC3", 34962, minmax=True),
                                     "NORMAL": b.accessor(normales_de_vertice(V, F).astype(np.float32), "VEC3", 34962),
                                     "COLOR_0": b.accessor(col[:, :3].astype(np.float32), "VEC3", 34962),
                                     "JOINTS_0": b.accessor(orden.astype(np.uint16), "VEC4", 34962),
                                     "WEIGHTS_0": b.accessor(pw, "VEC4", 34962)},
                      "indices": b.accessor(F.astype(np.uint32).reshape(-1), "SCALAR", 34963), "material": len(materiales) - 1})
        tris += len(F)
    # nodos: 0 = malla; 1.. = huesos
    nodos = [{"name": f.get("nombre", "personaje"), "mesh": 0, "skin": 0}]
    idx = {h: i + 1 for i, h in enumerate(HUESOS)}
    for h in HUESOS:
        base = juntas[PADRE[h]] if h in PADRE else np.zeros(3)
        nodo = {"name": h, "translation": [float(v) for v in juntas[h] - base]}
        hijos = [idx[x] for x in HUESOS if PADRE.get(x) == h]
        if hijos:
            nodo["children"] = hijos
        nodos.append(nodo)
    inversas = np.tile(np.eye(4, dtype=np.float32), (len(HUESOS), 1, 1))
    for i, h in enumerate(HUESOS):
        inversas[i, 3, :3] = -juntas[h]                       # glTF guarda por columnas
    piel = {"joints": [idx[h] for h in HUESOS], "skeleton": idx["cadera"], "inverseBindMatrices": b.accessor(inversas, "MAT4")}
    animaciones = []
    for nombre, (dura, n) in ANIMACIONES.items():
        tiempos = np.linspace(0, dura, n + 1, dtype=np.float32)
        t_acc = b.accessor(tiempos, "SCALAR", minmax=True)
        cuadros = [_pose(nombre, (i / n) % 1.0) for i in range(n + 1)]
        canales, muestras = [], []
        for h in HUESOS:
            q = np.array([_quat(g.get(h, np.eye(3))) for g, _ in cuadros], np.float32)
            muestras.append({"input": t_acc, "output": b.accessor(q, "VEC4"), "interpolation": "LINEAR"})
            canales.append({"sampler": len(muestras) - 1, "target": {"node": idx[h], "path": "rotation"}})
        y = np.array([juntas["cadera"] + [0, s, 0] for _, s in cuadros], np.float32)
        muestras.append({"input": t_acc, "output": b.accessor(y, "VEC3"), "interpolation": "LINEAR"})
        canales.append({"sampler": len(muestras) - 1, "target": {"node": idx["cadera"], "path": "translation"}})
        animaciones.append({"name": nombre, "channels": canales, "samplers": muestras})
    while len(b.data) % 4:
        b.data.append(0)
    doc = {"asset": {"version": "2.0", "generator": "Kernel"}, "scene": 0, "scenes": [{"nodes": [0, idx["cadera"]]}], "nodes": nodos, "skins": [piel],
           "meshes": [{"name": "personaje", "primitives": prims}], "materials": materiales, "accessors": b.accessors, "bufferViews": b.views,
           "buffers": [{"byteLength": len(b.data)}], "animations": animaciones}
    js = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    js += b" " * (-len(js) % 4)
    total = 28 + len(js) + len(b.data)
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(b.data), b"BIN\x00") + bytes(b.data))
    alto = float((c.y["tope"] - piso) * ESCALA)
    return {"bytes": total, "triangulos": tris, "huesos": len(HUESOS), "animaciones": list(ANIMACIONES), "alto_m": round(alto, 3)}
