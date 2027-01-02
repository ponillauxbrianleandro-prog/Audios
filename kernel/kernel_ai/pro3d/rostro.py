"""La cabeza paramétrica: 100 formas de identidad, 57 gestos con lados independientes, ojos, dientes, lengua, lagrimal y pestañas (datos de ICT-FaceKit Light, MIT).

Unidades: decímetros, Y arriba, Z al frente; «L» es la izquierda DE LA PERSONA (+x). Solo NumPy: corre igual en el teléfono."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parent / "data" / "rostro_mit.npz"
# tramos de vértices de cada parte (documentados por ICT-FaceKit)
PARTES = {"cara": (0, 9409), "cabeza": (9409, 11248), "boca": (11248, 13294), "cuenca_L": (13294, 13678), "cuenca_R": (13678, 14062), "encias": (14062, 17039),
          "dientes": (17039, 21451), "esclera_L": (21451, 22221), "iris_L": (22221, 23021), "esclera_R": (23021, 23791), "iris_R": (23791, 24591),
          "lagrimal_L": (24591, 24795), "lagrimal_R": (24795, 24999), "borde_ojo_L": (24999, 25023), "borde_ojo_R": (25023, 25047),
          "sombra_ojo_L": (25047, 25199), "sombra_ojo_R": (25199, 25351), "pestanas_L": (25351, 26035), "pestanas_R": (26035, 26719)}


@lru_cache(maxsize=1)
def cargar() -> dict:
    with np.load(DATA, allow_pickle=False) as z:
        d = {k: z[k] for k in z.files}
    d["mats"] = [str(x) for x in d["mats"]]
    nombres = [str(x) for x in d["g_nombres"]]
    cortes = np.cumsum(d["g_n"])[:-1]
    ids, des = np.split(d["g_i"].astype(np.int64), cortes), np.split(d["g_d"], cortes)
    d["gestos"] = {n: (i, v.astype(np.float32) * s) for n, i, v, s in zip(nombres, ids, des, d["g_e"])}
    F = d["F"]
    tri = F[:, 3] < 0
    d["tri"] = np.concatenate([F[:, [0, 1, 2]], F[~tri][:, [0, 2, 3]]])
    d["tri_mat"] = np.concatenate([d["mat"], d["mat"][~tri]])
    FT = d["FT"]
    d["tri_uv"] = np.concatenate([FT[:, [0, 1, 2]], FT[~tri][:, [0, 2, 3]]])
    return d


def cuantas_identidades() -> int:
    d = cargar()
    return len(d["id_ge"]) + len(d["id_ce"])


def delta_de_identidad(coef, ids=None) -> np.ndarray:
    """Σ coef·forma. `coef`: hasta 100 números (1 = una desviación típica de la población medida)."""
    d = cargar()
    c = np.asarray(coef, np.float32).ravel()
    ng = len(d["id_ge"])
    s = slice(None) if ids is None else ids
    out = np.zeros((len(d["V"]) if ids is None else len(ids), 3), np.float32)
    for bloque, escala, desde in ((d["id_g"], d["id_ge"], 0), (d["id_c"], d["id_ce"], ng)):
        k = c[desde:desde + len(escala)]
        for i in np.flatnonzero(k):
            out += bloque[i][s].astype(np.float32) * (escala[i] * k[i])
    return out


def delta_de_gesto(pesos: dict, ids=None) -> np.ndarray:
    d = cargar()
    out = np.zeros((len(d["V"]), 3), np.float32)
    for n, w in (pesos or {}).items():
        if w and n in d["gestos"]:
            i, v = d["gestos"][n]
            out[i] += v * float(w)
    return out if ids is None else out[ids]


def cabeza(coef=None, gestos: dict | None = None) -> np.ndarray:
    """Vértices de la cabeza con esa identidad y ese gesto, en su propio espacio (dm)."""
    V = cargar()["V"].copy()
    if coef is not None and np.any(coef):
        V += delta_de_identidad(coef)
    if gestos:
        V += delta_de_gesto(gestos)
    return V


def tramo(nombre: str) -> np.ndarray:
    return np.arange(*PARTES[nombre])


@lru_cache(maxsize=32)
def caras(parte: str) -> np.ndarray:
    """Cuádruples (n,4; -1 = triángulo) de una parte, con la numeración general."""
    d = cargar()
    a, b = PARTES[parte]
    F = d["F"]
    return F[(F[:, :3] >= a).all(1) & (F[:, :3] < b).all(1)]


def esfera(P: np.ndarray) -> tuple:
    """(centro, radio) de la esfera que mejor pasa por los puntos."""
    A = np.c_[2 * P, np.ones(len(P))]
    x = np.linalg.lstsq(A, (P ** 2).sum(1), rcond=None)[0]
    return x[:3], float(np.sqrt(x[3] + x[:3] @ x[:3]))


@lru_cache(maxsize=1)
def giros_de_mirada() -> dict:
    """Cuánto gira el globo (vector eje-ángulo, rad) con cada gesto de mirada a fuerza 1: medido en la propia malla."""
    d = cargar()
    out = {}
    for n in d["gestos"]:
        if not n.startswith("eyeLook"):
            continue
        lado = n[-1]
        ids = tramo("iris_" + lado)
        c, _ = esfera(d["V"][tramo("esclera_" + lado)].astype(float))
        A = d["V"][ids].astype(float) - c
        B = A + delta_de_gesto({n: 1.0}, ids)
        U, _, Vt = np.linalg.svd(A.T @ B)
        R = (U @ np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))]) @ Vt).T
        ang = np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))
        eje = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
        out[n] = eje / (np.linalg.norm(eje) + 1e-12) * ang
    return out


__all__ = ["DATA", "PARTES", "cabeza", "caras", "cargar", "cuantas_identidades", "delta_de_gesto", "delta_de_identidad", "esfera", "giros_de_mirada", "tramo"]
