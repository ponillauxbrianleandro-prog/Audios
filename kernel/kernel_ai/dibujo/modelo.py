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
from . import texturas as TX
from .malla import normales_de_vertice
from .pintor import rgb

HUESOS = ["cadera", "columna", "pecho", "cuello", "cabeza"] + [f"{n}_{l}" for l in "LR" for n in ("brazo", "antebrazo", "mano", "muslo", "pierna", "pie")]
PADRE = {"columna": "cadera", "pecho": "columna", "cuello": "pecho", "cabeza": "cuello",
         **{f"{n}_{l}": (f"{p}_{l}" if p not in ("pecho", "cadera") else p) for l in "LR"
            for n, p in (("brazo", "pecho"), ("antebrazo", "brazo"), ("mano", "antebrazo"), ("muslo", "cadera"), ("pierna", "muslo"), ("pie", "pierna"))}}
# huesos con resorte (los mueve la física en el juego, no las animaciones): la melena y el vuelo de atrás del abrigo
SUELTOS = ["melena_a", "melena_b", "faldon_a", "faldon_b"]
HUESOS += SUELTOS
PADRE.update({"melena_a": "cabeza", "melena_b": "melena_a", "faldon_a": "cadera", "faldon_b": "faldon_a"})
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
    """-> (cuerpo, [(nombre, V, F, color lineal por vértice, rugosidad, pesos, clase de material, uv de mechas o None)])."""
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
            atras = np.clip(-V[:, 2] / 0.5, 0, 1)
            a = (atras * np.clip((c.y["cadera"] + 0.4 - V[:, 1]) / 1.0, 0, 1))[:, None]
            b = np.clip((c.y["cadera"] - 1.2 - V[:, 1]) / 1.0, 0, 1)[:, None]
            uno = np.eye(len(HUESOS))
            w = w * (1 - a) + (uno[HUESOS.index("faldon_a")] * (1 - b) + uno[HUESOS.index("faldon_b")] * b) * a
        return w

    # la piel que queda a la vista (cabeza, cuello, manos y antebrazos): lo demás lo tapa la ropa y al moverse la atravesaría
    visibles = [HUESOS.index(h) for h in ("cabeza", "cuello", "mano_L", "mano_R", "antebrazo_L", "antebrazo_R")]
    piel = W[:, visibles].sum(1) > 0.5
    F = c.F[piel[c.F].all(1)]
    out.append(("piel", c.V, F, R._lineal(np.clip(R.color_de_piel(c, f), 0, 1)), 0.48, W, "piel", None))
    for p in piezas:
        if p.material in ("piel", "ojo"):
            continue
        base = rgb(p.color).astype(float)
        ruido = azar.normal(1.0, 0.045, (len(p.V), 1))
        col = np.tile(base, (len(p.V), 1)) * ruido
        if "suela" in p.extra:
            col[p.V[:, 1] < p.extra["suela"]] *= 0.4
        out.append((p.nombre, p.V, p.F, R._lineal(np.clip(col, 0, 1)), 0.48 if p.material == "cuero" else 0.9, pesos(p.V, p.nombre, p.F), p.material, None))
    for lado in "LR":
        for clase in ("esclera", "iris"):
            V = ojos[f"{clase}_{lado}_V"]
            w = np.zeros((len(V), len(HUESOS)))
            w[:, HUESOS.index("cabeza")] = 1
            out.append((f"{clase}_{lado}", V, ojos[f"{clase}_{lado}_F"], np.clip(ojos[f"{clase}_{lado}_C"], 0, 1), 0.08, w, "ojo", None))
    raiz, punta = rgb(f["pelo"]["raiz"]).astype(float), rgb(f["pelo"]["puntas"]).astype(float)
    V0, F0 = P.casquete(c)

    def color_pelo(V):
        s = np.clip((c.y["ojo"] - V[:, 1]) / 2.2, 0, 1)[:, None]
        return R._lineal(np.clip((raiz + (punta - raiz) * s) * azar.uniform(0.85, 1.18, (len(V), 1)), 0, 1))

    def pesos_pelo(V):
        uno = np.eye(len(HUESOS))
        a = np.clip((c.y["menton"] + 0.7 - V[:, 1]) / 0.9, 0, 1)[:, None]            # de la sien para abajo el pelo se mueve solo
        b = np.clip((c.y["cuello"] - V[:, 1]) / 0.8, 0, 1)[:, None]
        w = uno[HUESOS.index("cabeza")] * (1 - a) + uno[HUESOS.index("melena_a")] * a
        return w * (1 - b) + uno[HUESOS.index("melena_b")] * b

    out.append(("cuero cabelludo", V0, F0, color_pelo(V0), 0.5, pesos_pelo(V0), "lana", None))
    mech = [_suave(x) for x in mech]                              # sin quiebres: una cinta quebrada se ve como placas
    tiras = [P.cintas(mech, g) for g in (0, 90, 45)]               # cruzadas: el pelo tiene cuerpo desde cualquier lado
    uv1 = np.concatenate([np.concatenate([np.stack([np.full(len(m["puntos"]), u), np.linspace(0, 1, len(m["puntos"]))], 1) for u in (0.0, 1.0)]) for m in mech])
    V = np.concatenate([t_[0] for t_ in tiras])
    centros = np.concatenate([np.tile(m["puntos"], (2, 1)) for m in mech])
    nace = np.concatenate([np.tile(np.clip(np.linspace(0, 1, len(m["puntos"])) / 0.22, 0, 1), 2) for m in mech])
    muere = np.concatenate([np.tile(np.clip((1.0 - np.linspace(0, 1, len(m["puntos"]))) / 0.4, 0.08, 1), 2) for m in mech])
    ancho = (0.25 + 0.95 * nace) * muere
    alto = (centros[:, 1] > c.y["ojo"]) & (centros[:, 2] > 0)                          # sobre la frente, más finas: ahí se ven de plano
    ancho = np.tile(ancho, 3)[:, None] * np.where(np.tile(alto, 3), 0.65, 1.0)[:, None]
    V = np.tile(centros, (3, 1)) + (V - np.tile(centros, (3, 1))) * ancho
    F = np.concatenate([t_[1] + i * len(tiras[0][0]) for i, t_ in enumerate(tiras)])
    out.append(("pelo", V, F, color_pelo(V), 0.55, pesos_pelo(V), "pelo", np.tile(uv1, (3, 1)).astype(np.float32)))
    finos = R.cejas_y_pestanas(c, f)
    for prefijo in ("cejas", "pestanas"):
        V, F, col = _cintas_de_curvas(finos, prefijo)
        w = np.zeros((len(V), len(HUESOS)))
        w[:, HUESOS.index("cabeza")] = 1
        out.append((prefijo, V, F, np.clip(col, 0, 1), 0.7, w, "fino", None))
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
    elif nombre in ("apuntar", "disparar"):
        patada = 0.22 * np.sin(np.pi * t) * (nombre == "disparar")
        # los dos brazos al frente, el izquierdo cruzado para sostener; la cabeza baja a la mira
        g = {"brazo_R": _rot(x=-1.28 - patada, z=0.18), "antebrazo_R": _rot(x=-0.20), "brazo_L": _rot(x=-1.22 - patada * 0.6, y=0.45, z=-0.40), "antebrazo_L": _rot(x=-0.45, y=0.35),
             "pecho": _rot(x=-0.6 * patada, y=0.16), "cabeza": _rot(x=0.05, y=-0.12), "muslo_L": _rot(x=-0.14), "pierna_L": _rot(x=0.18), "muslo_R": _rot(x=0.08), "pierna_R": _rot(x=0.10)}
        sube = -0.02
    elif nombre == "herida":
        k = np.sin(np.pi * t)
        g = {"columna": _rot(x=0.35 * k), "pecho": _rot(z=0.18 * k), "cabeza": _rot(x=0.25 * k), "brazo_L": _rot(x=-0.6 * k, z=-0.25 * k), "antebrazo_L": _rot(x=-1.2 * k),
             "muslo_R": _rot(x=-0.25 * k), "pierna_R": _rot(x=0.45 * k)}
        sube = -0.05 * k
    elif nombre == "morir":
        k = min(1.0, t * 1.35) ** 1.5
        g = {"cadera": _rot(x=-1.45 * k), "cabeza": _rot(x=-0.25 * k), "brazo_L": _rot(z=-0.9 * k), "brazo_R": _rot(z=0.9 * k), "muslo_L": _rot(x=-0.25 * k),
             "pierna_L": _rot(x=0.5 * k)}
        sube = -0.80 * k
    return g, sube


def _entre(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """La rotación más corta que lleva la dirección `a` a la dirección `b`."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    v, k = np.cross(a, b), float(a @ b)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / max(1.0 + k, 1e-6)


def _codo(hombro: np.ndarray, mano: np.ndarray, l1: float, l2: float, hacia: np.ndarray) -> tuple:
    """Dos huesos que llegan de `hombro` a `mano` -> (codo, mano alcanzada). `hacia` dice para dónde sale el codo."""
    d = mano - hombro
    r = float(np.clip(np.linalg.norm(d), abs(l1 - l2) + 1e-4, (l1 + l2) * 0.999))
    e = d / np.linalg.norm(d)
    x = (l1 * l1 - l2 * l2 + r * r) / (2 * r)
    lado = hacia - e * (hacia @ e)
    lado /= np.linalg.norm(lado)
    return hombro + e * x + lado * np.sqrt(max(l1 * l1 - x * x, 0.0)), hombro + e * r


def _empunar(g: dict, juntas: dict, patada: float) -> None:
    """Pone las dos manos donde va el arma, al frente y a la altura del pecho, con las medidas de este esqueleto: la derecha empuña y la
    izquierda la sostiene por debajo. El ángulo de cada hueso sale de las medidas, no está escrito a mano."""
    pecho = g.get("pecho", np.eye(3))
    centro = (juntas["brazo_L"] + juntas["brazo_R"]) / 2
    ancho = juntas["brazo_R"] - juntas["brazo_L"]
    largo = np.linalg.norm(juntas["antebrazo_R"] - juntas["brazo_R"]) + np.linalg.norm(juntas["mano_R"] - juntas["antebrazo_R"])
    for lado, mano in (("R", centro + ancho * 0.16 + np.array([0, -0.10 + 0.05 * patada, 0.80 * largo - 0.08 * patada])),
                       ("L", centro + ancho * 0.04 + np.array([0, -0.17 + 0.05 * patada, 0.82 * largo - 0.08 * patada]))):
        hombro, codo0, mano0 = juntas[f"brazo_{lado}"], juntas[f"antebrazo_{lado}"], juntas[f"mano_{lado}"]
        afuera = np.sign(hombro[0] - centro[0])
        codo, fin = _codo(hombro, mano, np.linalg.norm(codo0 - hombro), np.linalg.norm(mano0 - codo0), np.array([afuera * 0.6, -1.0, 0.0]))
        arriba = _entre(codo0 - hombro, codo - hombro)
        abajo = _entre(mano0 - codo0, fin - codo)
        g[f"brazo_{lado}"] = pecho.T @ arriba
        g[f"antebrazo_{lado}"] = arriba.T @ abajo


ANIMACIONES = {"reposo": (2.4, 24), "caminar": (1.0, 20), "correr": (0.66, 16), "saltar": (0.5, 2), "apuntar": (1.6, 8), "disparar": (0.22, 8), "herida": (0.5, 10),
               "morir": (1.4, 18)}


def _suave(m: dict, vueltas: int = 1) -> dict:
    """Redondea el recorrido de un mechón (Chaikin) sin mover su raíz ni su punta."""
    p, w = np.asarray(m["puntos"], float), np.broadcast_to(np.asarray(m["ancho"], float), len(m["puntos"]))
    datos = np.concatenate([p, w[:, None]], 1)
    for _ in range(vueltas):
        q = np.empty((2 * (len(datos) - 1), 4))
        q[0::2] = 0.75 * datos[:-1] + 0.25 * datos[1:]
        q[1::2] = 0.25 * datos[:-1] + 0.75 * datos[1:]
        datos = np.concatenate([datos[:1], q[1:-1], datos[-1:]])
    return {**m, "puntos": datos[:, :3], "ancho": datos[:, 3]}


def _pelo_hacia_afuera(V: np.ndarray, F: np.ndarray, centro: np.ndarray) -> tuple:
    """Las mechas se iluminan como un volumen: caras orientadas y normales hacia afuera de la cabeza (si no, cada cinta brilla suelta)."""
    N = V - centro
    N[:, 1] *= np.where(N[:, 1] < 0, 0.25, 1.0)                 # por debajo de los ojos la melena mira hacia los costados
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    cara = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    al_reves = (cara * N[F].sum(1)).sum(1) < 0
    F = F.copy()
    F[al_reves] = F[al_reves][:, [0, 2, 1]]
    return F, N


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
    for nombre, punto in (("melena_a", (0.0, c.y["ojo"] - 0.2, -0.7)), ("melena_b", (0.0, c.y["cuello"] - 0.1, -0.8)),
                          ("faldon_a", (0.0, c.y["cadera"] + 0.3, -0.9)), ("faldon_b", (0.0, c.y["cadera"] - 1.3, -1.1))):
        juntas[nombre] = m(np.array(punto))
    b = _Bin()
    materiales, prims, tris = [], [], 0
    imagenes, texturas, hechas = [], [], {}

    def textura(png: bytes) -> int:
        imagenes.append({"bufferView": b.view(png), "mimeType": "image/png"})
        texturas.append({"source": len(imagenes) - 1, "sampler": 0})
        return len(texturas) - 1

    def de_material(clase: str):
        if clase not in hechas:
            color, normal, baldosa = TX.material(clase, f["semilla"])
            hechas[clase] = (textura(color), textura(normal), baldosa)
        return hechas[clase]

    for nombre, V, F, col, rugoso, w, clase, uv in partes:
        usados, F = np.unique(F, return_inverse=True)
        F = F.reshape(-1, 3)
        V, col, w = V[usados], col[usados], w[usados]
        uv = None if uv is None else uv[usados]
        extra = {}
        if clase in ("piel", "punto", "sarga", "lona", "cuero"):
            color_t, normal_t, baldosa = de_material(clase)
            idx, F, uv = TX.caja(V, F, baldosa)
            V, col, w = V[idx], col[idx], w[idx]
            extra = {"base": color_t, "normal": normal_t}
        elif clase == "pelo":
            if "pelo" not in hechas:
                hechas["pelo"] = textura(TX.hebras(f["semilla"] + 11))
            extra = {"base": hechas["pelo"], "recorte": True}
        V = m(V)
        if clase == "pelo":
            F, N = _pelo_hacia_afuera(V, F, m(np.array([[0.0, c.y["ojo"], -0.2]]))[0])
        else:
            N = normales_de_vertice(V, F)
        orden = np.argsort(-w, axis=1)[:, :4]
        pw = np.take_along_axis(w, orden, 1)
        pw = (pw / pw.sum(1, keepdims=True)).astype(np.float32)
        orden = np.where(pw > 0, orden, 0)
        mat = {"name": nombre, "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0, "roughnessFactor": rugoso},
               "extras": {"clase": clase}}
        if "base" in extra:
            mat["pbrMetallicRoughness"]["baseColorTexture"] = {"index": extra["base"]}
        if "normal" in extra:
            mat["normalTexture"] = {"index": extra["normal"], "scale": 0.9}
        if extra.get("recorte"):
            mat.update(alphaMode="MASK", alphaCutoff=0.42)
        materiales.append(mat)
        prims.append({"attributes": {"POSITION": b.accessor(V.astype(np.float32), "VEC3", 34962, minmax=True),
                                     "NORMAL": b.accessor(N.astype(np.float32), "VEC3", 34962),
                                     "COLOR_0": b.accessor(col[:, :3].astype(np.float32), "VEC3", 34962),
                                     "JOINTS_0": b.accessor(orden.astype(np.uint16), "VEC4", 34962),
                                     "WEIGHTS_0": b.accessor(pw, "VEC4", 34962)},
                      "indices": b.accessor(F.astype(np.uint32).reshape(-1), "SCALAR", 34963), "material": len(materiales) - 1})
        if uv is not None:
            prims[-1]["attributes"]["TEXCOORD_0"] = b.accessor(uv.astype(np.float32), "VEC2", 34962)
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
        cuadros = [_pose(nombre, i / n if nombre in ("herida", "morir", "disparar") else (i / n) % 1.0) for i in range(n + 1)]
        if nombre in ("apuntar", "disparar"):
            for i, (g, _) in enumerate(cuadros):
                _empunar(g, juntas, 0.9 * float(np.sin(np.pi * i / n)) if nombre == "disparar" else 0.0)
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
           "buffers": [{"byteLength": len(b.data)}], "animations": animaciones,
           "images": imagenes, "textures": texturas, "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]}
    js = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    js += b" " * (-len(js) % 4)
    total = 28 + len(js) + len(b.data)
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(b.data), b"BIN\x00") + bytes(b.data))
    alto = float((c.y["tope"] - piso) * ESCALA)
    return {"bytes": total, "triangulos": tris, "huesos": len(HUESOS), "animaciones": list(ANIMACIONES), "alto_m": round(alto, 3)}
