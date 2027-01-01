"""El cuerpo: anatomía con esqueleto (CC0, MakeHuman) graduada según la ficha, en la pose de la hoja. Nunca se ve tal cual: es la base de todo."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..academia.tresde.construir import _grupo
from ..academia.tresde.raster import normales_de_vertice
from ..pro3d import anatomia as A
from ..pro3d.realista import cerrar_manos
from .malla import triangulos

POSE_HOJA = {"upperarm01.L": (0, 0, -0.50), "upperarm01.R": (0, 0, 0.50), "lowerarm01.L": (-0.10, 0, -0.05), "lowerarm01.R": (-0.10, 0, 0.05)}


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


def armar(ficha: dict) -> Cuerpo:
    a = A.cargar()
    madura = min(1.0, max(0.0, (ficha["edad"] - 25) / 40))
    a = A.morfar(a, {"cara_joven": -0.15 - 0.6 * madura, "cara_ovalada": 0.3, "labio_sup": 0.15, "labio_inf": 0.15, "ojo_grande": 0.22, "ojo_abierto": -0.18, "nariz_ancha": -0.2,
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
    relajadas = {k: (np.asarray(v) * 0.55).tolist() for k, v in cerrar_manos(a, {}).items()}
    M = A.matrices(a, {**relajadas, **POSE_HOJA})
    P = A.deformar(a, M)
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
