"""Hitos del CUERPO de un personaje pixel medidos por FILAS (no por coordenadas escritas a mano).

El armario por filas (`armario_filas.py`) calcula cada prenda a partir de estos hitos —coronilla, mentón, cuello, hombro, cintura, entrepierna, rodilla, tobillo, suelo— y de los extremos
izquierdo/derecho que tiene cada parte del cuerpo en cada fila. Así la misma receta sirve para cualquier cuerpo cuyas partes se hayan visto (`head, torso, arm_*, hand_*, leg_*, foot_*`),
sea de 57 filas (el soldado) o de 190 (la vaquera). Todo sale del MODELO del personaje (máscara + partes), nunca de la imagen."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class Cuerpo:
    mask: np.ndarray                     # celdas del personaje (bool)
    parts: np.ndarray                    # índice de parte por celda (int8; -1 = nada)
    names: list
    y0: int
    y1: int
    x0: int
    x1: int
    hitos: dict = field(default_factory=dict)
    eje: float = 0.0                     # columna central del tronco
    mira: int = -1                       # -1: el personaje mira a la izquierda (brazo adelantado de ese lado); +1: a la derecha

    @property
    def alto(self) -> int:
        return self.y1 - self.y0 + 1

    @property
    def ancho(self) -> int:
        return self.x1 - self.x0 + 1

    def parte(self, *nombres) -> np.ndarray:
        """Máscara de las celdas que pertenecen a alguna de las partes nombradas (las que no existen se ignoran)."""
        m = np.zeros(self.mask.shape, bool)
        for n in nombres:
            if n in self.names:
                m |= (self.parts == self.names.index(n)) & self.mask
        return m

    def ext(self, y: int, *nombres):
        """(xmin, xmax) de las partes nombradas en la fila `y`, o None si no hay celdas."""
        if not 0 <= y < self.mask.shape[0]:
            return None
        xs = np.nonzero(self.parte(*nombres)[y])[0]
        return (int(xs.min()), int(xs.max())) if len(xs) else None

    def filas_de(self, *nombres):
        ys = np.nonzero(self.parte(*nombres).any(1))[0]
        return (int(ys.min()), int(ys.max())) if len(ys) else None

    def ancho_max(self, *nombres) -> int:
        m = self.parte(*nombres)
        xs = np.nonzero(m.any(0))[0]
        return int(xs.max() - xs.min() + 1) if len(xs) else 0


def medir(mask: np.ndarray, parts: np.ndarray, names: list) -> Cuerpo:
    """Hitos por filas de un cuerpo (máscara + partes). Los hitos son enteros de fila; `hombros` es la fila donde el medidor de proporciones mide el ancho de hombros."""
    ys, xs = np.nonzero(mask)
    c = Cuerpo(mask=mask.copy(), parts=parts.copy(), names=list(names), y0=int(ys.min()), y1=int(ys.max()), x0=int(xs.min()), x1=int(xs.max()))
    H = c.alto
    cab = c.filas_de("head")
    tor = c.filas_de("torso")
    h = {}
    h["corona"] = c.y0
    h["suelo"] = c.y1
    h["menton"] = cab[1] if cab else c.y0 + int(round(0.2 * H))
    span_cabeza = (cab[1] - cab[0] + 1) if cab else int(round(0.15 * H))
    h["hombros"] = min(c.y1, c.y0 + span_cabeza + max(1, int(0.03 * H)))                  # la fila donde `proporciones.vector` mide el ancho de hombros
    h["hombro"] = max(tor[0], h["menton"] + 1) if tor else h["menton"] + 1               # el pelo largo (la vaquera) baja sobre los hombros: el tronco empieza debajo del mentón
    piernas = c.parte("leg_l", "leg_r")
    both = c.parte("leg_l").any(1) & c.parte("leg_r").any(1)
    if both.any():
        h["entrepierna"] = int(np.nonzero(both)[0].min())
    else:
        pl = np.nonzero(piernas.any(1))[0]
        h["entrepierna"] = int(pl.min()) if len(pl) else h["hombro"] + int(0.4 * H)
    pies = c.filas_de("foot_l", "foot_r")
    h["tobillo"] = pies[0] if pies else h["suelo"] - max(2, int(0.07 * H))
    h["rodilla"] = h["entrepierna"] + (h["tobillo"] - h["entrepierna"]) // 2
    h["cintura"] = h["hombro"] + int(round(0.80 * (h["entrepierna"] - h["hombro"])))        # cinturón a ~80 % del tronco (los cuerpos de estos dibujos son de cabeza grande y tronco corto)
    c.hitos = h
    sel = c.parte("torso")[h["hombro"]:min(c.y1 + 1, h["hombro"] + 5)]
    xs_t = np.nonzero(sel.any(0))[0]
    c.eje = float((xs_t.min() + xs_t.max()) / 2.0) if len(xs_t) else (c.x0 + c.x1) / 2.0
    c.mira = -1 if (c.eje - c.x0) >= (c.x1 - c.eje) else 1                              # el extremo más lejano del eje es el brazo adelantado: hacia ahí mira
    return c


def medir_seen(seen) -> Cuerpo:
    from . import descriptores as D
    L = D._layer(seen)
    return medir(L.idx >= 0, np.asarray(seen.parts), list(seen.part_names))
