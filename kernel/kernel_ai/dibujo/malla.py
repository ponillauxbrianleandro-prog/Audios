"""Mallas del dibujante y su paso a la pantalla: qué pieza se ve en cada píxel, hacia dónde mira y a qué distancia. Es construcción interna."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..academia.tresde.raster import _fragmentos, normales_de_vertice


@dataclass
class Pieza:
    nombre: str
    V: np.ndarray
    F: np.ndarray                    # (m,3)
    color: str
    material: str = "tela"
    extra: dict = field(default_factory=dict)


def triangulos(f: np.ndarray) -> np.ndarray:
    f = np.asarray(f, int)
    return f if f.shape[1] == 3 else np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]])


def recortar(V: np.ndarray, F: np.ndarray, s: np.ndarray) -> tuple:
    """Se queda con la parte de la malla donde `s` (un valor por vértice) es positivo, cortando los triángulos justo por el borde."""
    V, s = list(V), np.asarray(s, float)
    cortes, out = {}, []

    def corte(i, j):
        k = (min(i, j), max(i, j))
        if k not in cortes:
            t = s[i] / (s[i] - s[j])
            cortes[k] = len(V)
            V.append(V[i] + (V[j] - V[i]) * t)
        return cortes[k]

    adentro = s[F] > 0
    out.extend(F[adentro.all(1)].tolist())
    for f, d in zip(F[adentro.any(1) & ~adentro.all(1)], adentro[adentro.any(1) & ~adentro.all(1)]):
        pol = []
        for a in range(3):
            i, j = int(f[a]), int(f[(a + 1) % 3])
            if d[a]:
                pol.append(i)
            if d[a] != d[(a + 1) % 3]:
                pol.append(corte(i, j))
        out.extend([pol[0], pol[b], pol[b + 1]] for b in range(1, len(pol) - 1))
    V = np.asarray(V)
    F = np.asarray(out, int).reshape(-1, 3)
    usados, F = np.unique(F, return_inverse=True)
    return V[usados], F.reshape(-1, 3)


@dataclass
class Vista:
    """Cámara de hoja de modelo (sin perspectiva): gira alrededor del eje vertical."""
    giro: float
    k: float                         # píxeles por decímetro
    size: tuple                      # (ancho, alto)
    y_arriba: float

    def proyectar(self, P: np.ndarray) -> tuple:
        c, s = np.cos(self.giro), np.sin(self.giro)
        x = P[:, 0] * c - P[:, 2] * s
        z = P[:, 0] * s + P[:, 2] * c
        return np.stack([self.size[0] / 2 + self.k * x, self.k * (self.y_arriba - P[:, 1])], 1), z

    def normales(self, N: np.ndarray) -> np.ndarray:
        c, s = np.cos(self.giro), np.sin(self.giro)
        return np.stack([N[:, 0] * c - N[:, 2] * s, N[:, 1], N[:, 0] * s + N[:, 2] * c], 1)


def mirar(piezas: list, v: Vista) -> dict:
    """-> {"id" (H,W; -1 = fondo), "z", "normal" (en ejes de la vista), "pos" (mundo), "enteras": {nombre: silueta completa}}."""
    W, H = v.size
    ids = np.full(W * H, -1, np.int32)
    zb = np.full(W * H, -np.inf)
    normal = np.zeros((W * H, 3), np.float32)
    pos = np.zeros((W * H, 3), np.float32)
    enteras = {}
    for n, p in enumerate(piezas):
        if not len(p.F):
            continue
        P, z = v.proyectar(p.V)
        pix, t, bar = _fragmentos(P[p.F], W, H)
        entera = np.zeros(W * H, bool)
        entera[pix] = True
        enteras[p.nombre] = enteras.get(p.nombre, False) | entera.reshape(H, W)
        if not len(pix):
            continue
        zf = (z[p.F][t] * bar).sum(1) + p.extra.get("adelante", 0.0)
        orden = np.lexsort((-zf, pix))
        primeros = orden[np.r_[True, pix[orden][1:] != pix[orden][:-1]]]
        gana = primeros[zf[primeros] > zb[pix[primeros]]]
        d = pix[gana]
        zb[d], ids[d] = zf[gana], n
        Nv = v.normales(normales_de_vertice(p.V, p.F))
        nn = (Nv[p.F][t[gana]] * bar[gana][..., None]).sum(1)
        nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
        normal[d] = np.where(nn[:, 2:3] < 0, -nn, nn)
        pos[d] = (p.V[p.F][t[gana]] * bar[gana][..., None]).sum(1)
    return {"id": ids.reshape(H, W), "z": zb.reshape(H, W), "normal": normal.reshape(H, W, 3), "pos": pos.reshape(H, W, 3), "enteras": enteras}
