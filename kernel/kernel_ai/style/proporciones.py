"""Vector de proporciones de un personaje, medido sobre su silueta y sus partes (en fracciones de la altura total)."""
from __future__ import annotations

import numpy as np

KEYS = ("ancho_sobre_alto", "cabeza_sobre_alto", "torso_sobre_alto", "piernas_sobre_alto", "hombros_sobre_alto")


def vector(mask: np.ndarray, parts: np.ndarray | None = None, part_names=None) -> dict:
    """`mask`: bool (celdas del personaje). `parts`: int8 por celda con el nombre en `part_names`."""
    ys, xs = np.nonzero(mask)
    H = ys.max() - ys.min() + 1
    W = xs.max() - xs.min() + 1
    out = {"ancho_sobre_alto": W / H}

    def span(name, axis):
        if parts is None or name not in part_names:
            return None
        sel = (parts == part_names.index(name)) & mask
        if not sel.any():
            return None
        r = np.nonzero(sel)[axis]
        return r.max() - r.min() + 1

    hd = span("head", 0)
    tr = span("torso", 0)
    out["cabeza_sobre_alto"] = (hd or 0) / H
    out["torso_sobre_alto"] = (tr or 0) / H
    lg = [span(n, 0) for n in ("leg_l", "leg_r")]
    out["piernas_sobre_alto"] = float(max([v for v in lg if v] or [0])) / H
    # hombros: ancho de la silueta en la fila del cuello (justo debajo de la cabeza)
    top = ys.min() + int(round((hd or 0.15 * H)))
    row = np.nonzero(mask[min(mask.shape[0] - 1, top + max(1, int(0.03 * H)))])[0]
    out["hombros_sobre_alto"] = (row.max() - row.min() + 1) / H if len(row) else 0.0
    return out


def diferencia(a: dict, b: dict) -> float:
    """Mayor diferencia relativa entre dos vectores (las que valen < 0,02 en ambos se ignoran: ruido de medida)."""
    d = [abs(a[k] - b[k]) / max(abs(a[k]), abs(b[k])) for k in a if k in b and max(abs(a[k]), abs(b[k])) >= 0.02]
    return float(max(d)) if d else 0.0
