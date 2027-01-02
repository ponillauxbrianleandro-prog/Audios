"""El cuerpo: anatomía con esqueleto (CC0, MakeHuman) graduada según la ficha, en la pose de la hoja. Nunca se ve tal cual: es la base de todo."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..academia.tresde.construir import _grupo
from ..academia.tresde.raster import normales_de_vertice
from ..pro3d import anatomia as A
from ..pro3d.realista import cerrar_manos
from . import facs
from .malla import triangulos

POSE_HOJA = {"upperarm01.L": (0, 0, -0.50), "upperarm01.R": (0, 0, 0.50), "lowerarm01.L": (-0.10, 0, -0.05), "lowerarm01.R": (-0.10, 0, 0.05)}

# poses que se piden por texto: giros por hueso (eje-ángulo, ejes del mundo) que se suman a la de la hoja
POSES = {
    "cabeza inclinada": {"neck01": (0.13, 0, 0), "head": (0.07, 0, -0.03)},
    "contraposto": {"spine05": (0, 0, 0.07), "spine02": (0, 0, -0.10), "neck01": (0, 0, 0.04), "upperleg01.L": (0, 0, -0.07), "upperleg01.R": (-0.16, 0, -0.10), "lowerleg01.R": (0.22, 0, 0)},
    "caminando": {"upperleg01.L": (-0.38, 0, 0), "lowerleg01.L": (0.14, 0, 0), "upperleg01.R": (0.24, 0, 0), "lowerleg01.R": (0.42, 0, 0),
                  "upperarm01.L": (0.28, 0, -0.62), "upperarm01.R": (-0.28, 0, 0.62), "spine02": (0.05, 0, 0)},
}


@dataclass
class Cuerpo:
    a: dict
    V: np.ndarray
    F: np.ndarray
    N: np.ndarray
    grupo: np.ndarray                # región de cada vértice
    M: np.ndarray
    ojo: np.ndarray                  # centro entre los dos ojos
    y: dict                          # alturas de referencia

    def punto(self, nombre: str) -> np.ndarray:
        return A.mundo(self.a, self.M, A.puntos_de_referencia(self.a)[nombre])


def _perfil(y, pares):
    ys, ks = zip(*pares)
    return np.interp(y, ys, ks)


# gestos: cuánto se mueven (dm) las comisuras (arriba, afuera), la ceja junto al entrecejo y la ceja entera
EXPRESIONES = {"serena": (0.026, 0.012, -0.012, 0.0), "sonrisa": (0.075, 0.045, 0.0, 0.015), "seria": (-0.004, 0.0, -0.03, -0.012),
               "enojada": (-0.03, 0.0, -0.085, -0.02), "triste": (-0.05, -0.008, 0.06, 0.0), "sorprendida": (0.0, -0.015, 0.06, 0.07), "neutra": (0.0, 0.0, 0.0, 0.0)}


def gesticular(a: dict, P: np.ndarray, M: np.ndarray, nombre: str) -> np.ndarray:
    """La expresión: se estira la piel alrededor de las comisuras y las cejas, con caída suave."""
    arriba, afuera, entrecejo, ceja = EXPRESIONES.get(nombre, EXPRESIONES["serena"])
    P = P.copy()
    cara = A.puntos_de_la_cara(a)
    ojo = (A.punta(a, M, "eye.L") + A.punta(a, M, "eye.R")) / 2
    frente = P[:, 2] > ojo[2] - 0.5
    for s, sg in (("L", 1.0), ("R", -1.0)):
        c = P[cara["comisura_" + s]].copy()
        w = np.exp(-(((P - c) ** 2) / np.array([0.12, 0.10, 0.22]) ** 2).sum(1)) * frente
        P += w[:, None] * np.array([sg * afuera, arriba, 0.0])
        mejilla = c + np.array([sg * 0.18, 0.22, -0.05])
        w = np.exp(-(((P - mejilla) ** 2) / np.array([0.22, 0.2, 0.3]) ** 2).sum(1)) * frente
        P += w[:, None] * np.array([0.0, max(arriba, 0.0) * 0.4, max(arriba, 0.0) * 0.25])
        for x, dy in ((0.14, entrecejo), (0.36, ceja)):
            w = np.exp(-(((P - (ojo + np.array([sg * x, 0.23, 0.2]))) ** 2) / np.array([0.14, 0.09, 0.35]) ** 2).sum(1)) * frente
            P[:, 1] += w * dy
    return P


def posar(ficha: dict, a: dict | None = None) -> tuple:
    """La anatomía graduada y en pose -> (anatomía, vértices, matrices). Lo usan `armar` y el ajuste de rasgos (que la llama cientos de veces)."""
    a = a or A.cargar()
    madura = min(1.0, max(0.0, (ficha["edad"] - 25) / 40))
    a = A.morfar(a, {"cara_joven": -0.15 - 0.6 * madura, "cara_ovalada": 0.3, "labio_sup": 0.15, "labio_inf": 0.15, "ojo_grande": 0.22, "ojo_abierto": -0.04, "nariz_ancha": -0.2,
                     "menton_ancho": -0.25, **ficha.get("rasgos", {})})
    # proporciones de mujer adulta: ancho y fondo según la altura (hombros, cintura, cadera)
    V = a["V"].astype(np.float64)
    h = {b: a["head"][i] for b, i in a["index"].items()}
    cadera, cintura, pecho, cuello = h["upperleg01.L"][1], h["spine04"][1], h["spine01"][1], h["neck01"][1]
    c = ficha["cuerpo"]
    kx = _perfil(V[:, 1], [(cadera - 4.0, 1.0), (cadera, c["cadera"]), (cintura, c["cintura"]), (pecho + 0.8, c["hombros"]), (cuello + 0.3, 1.0)])
    tronco = np.abs(V[:, 0]) < 2.4
    V[:, 0] = np.where(tronco, V[:, 0] * kx, V[:, 0] + np.sign(V[:, 0]) * 2.4 * (kx - 1))
    a = {**a, "V": V}
    relajadas = {k: (np.asarray(v) * 0.4).tolist() for k, v in cerrar_manos(a, {}).items()}
    M = A.matrices(a, {**relajadas, **POSE_HOJA, **POSES.get(ficha.get("pose") or "", {}), **ficha.get("huesos", {})})
    P = gesticular(a, A.deformar(a, M), M, ficha.get("expresion", "serena"))
    P = facs.aplicar(a, P, M, ficha.get("au") or {})
    return a, P, M


def armar(ficha: dict) -> Cuerpo:
    a, P, M = posar(ficha)
    h = {b: a["head"][i] for b, i in a["index"].items()}
    cadera, cintura, pecho, cuello = h["upperleg01.L"][1], h["spine04"][1], h["spine01"][1], h["neck01"][1]
    F = triangulos(a["f_body"])
    dom = a["bi"][np.arange(len(P)), a["bw"].argmax(1)]
    grupo = np.array([_grupo(a["bones"][i]) for i in dom])
    ojo = (A.punta(a, M, "eye.L") + A.punta(a, M, "eye.R")) / 2
    cuerpo = Cuerpo(a, P, F, normales_de_vertice(P, F), grupo, M, ojo, {})
    body = np.unique(F)
    cuerpo.y = {"piso": float(P[body, 1].min()), "tope": float(P[body, 1].max()), "cadera": float(cadera), "cintura": float(cintura), "pecho": float(pecho),
                "cuello": float(cuello), "menton": float(cuerpo.punto("menton")[1]), "rodilla": float(h["lowerleg01.L"][1]),
                "tobillo": float(h["foot.L"][1]), "hombro": float(h["upperarm01.L"][1]), "ojo": float(ojo[1])}
    return cuerpo


def cabeza_derecha(c: Cuerpo, ficha: dict) -> tuple:
    """-> (el mismo cuerpo con la cabeza sin girar, R, t) tales que `p0 @ R.T + t` lleva un punto de esa cabeza a la posada.

    El pelo, las cejas y las pestañas se arman sobre la cabeza derecha (ahí valen «arriba» y «al costado») y después giran con ella."""
    if not ficha.get("huesos"):
        return c, np.eye(3), np.zeros(3)
    c0 = armar({k: v for k, v in ficha.items() if k != "huesos"})
    i = c.a["index"]["head"]
    A1, A0 = c.M[i], c0.M[i]
    R = A1[:, :3] @ A0[:, :3].T
    return c0, R, A1[:, 3] - R @ A0[:, 3]


def centro_del_ojo(c: Cuerpo, lado: str) -> tuple:
    """(centro, radio) del globo, ajustando una esfera a su malla: los rasgos del ojo mueven la malla, no el hueso."""
    P = c.V[np.unique(c.a[f"f_eye_{lado.lower()}"])]
    A_ = np.c_[2 * P, np.ones(len(P))]
    x = np.linalg.lstsq(A_, (P ** 2).sum(1), rcond=None)[0]
    centro = x[:3]
    return centro, float(np.median(np.linalg.norm(P - centro, axis=1)))
