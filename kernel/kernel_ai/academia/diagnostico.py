"""Reconocer errores y decidir de qué nivel vienen."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from ..character.replica import paint
from .visor import error_mask


def cajas_de(mal: np.ndarray, *, junta: int = 1) -> list:
    """Cajas [x0, y0, x1, y1] que cubren todas las zonas equivocadas."""
    if not mal.any():
        return []
    m = ndi.binary_dilation(mal, iterations=junta) if junta else mal
    lab, _ = ndi.label(m, structure=np.ones((3, 3), bool))
    return [[int(s[1].start), int(s[0].start), int(s[1].stop), int(s[0].stop)] for s in ndi.find_objects(lab)]


def nivel_por_pixel(cu) -> np.ndarray:
    """Para cada píxel, en qué nivel se escribió la última instrucción que lo pintó (0 = ninguna)."""
    lz = cu.lienzo_nuevo()
    h, w = lz.h, lz.w
    de_nivel = np.zeros((h, w), np.int16)
    for n in cu.ordenadas():
        op = n["op"]
        if op[0] == "trazo":
            st = {"p": list(op[1:7]), "w": op[7]}
            caja = paint.stroke_box(st, w, h)
            if caja is None:
                continue
            y0, y1, x0, x1 = caja
            antes = lz.rgb[y0:y1, x0:x1].copy()
            lz.aplicar(op)
            de_nivel[y0:y1, x0:x1][(lz.rgb[y0:y1, x0:x1] != antes).any(-1)] = n["nivel"]
        else:
            antes = lz.rgb.copy()
            lz.aplicar(op)
            de_nivel[(lz.rgb != antes).any(-1)] = n["nivel"]
    return de_nivel


def origen(cu, mal: np.ndarray, nivel_actual: int) -> int:
    """El nivel en que cree que nació el error: el que escribió la mayoría de los píxeles equivocados; si nadie los pintó, el 1 (no los observó)."""
    if not mal.any():
        return nivel_actual
    vals = nivel_por_pixel(cu)[mal]
    cuenta = np.bincount(vals, minlength=9)
    n = int(cuenta.argmax())
    n = 1 if n == 0 else n
    return min(n, nivel_actual)


__all__ = ["cajas_de", "error_mask", "nivel_por_pixel", "origen"]
