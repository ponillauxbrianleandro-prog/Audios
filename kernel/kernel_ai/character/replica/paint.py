"""Repintado de la réplica. RECIBE SOLO EL MODELO (un diccionario de JSON): este archivo no importa lectores de imágenes, ni la biblioteca, ni el módulo que mira la imagen.
`verify` lo revisa con el árbol de sintaxis. Determinista: mismo modelo, mismos bytes."""
from __future__ import annotations

import numpy as np

from . import vector

ORDER = {"silueta": 0, "partes": 1, "volumen": 2, "detalle": 3}


def _hex(h: str):
    return (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16))


def lattice(layer: dict, size) -> tuple:
    """Celdas de la capa sobre la imagen: (gx0, gy0, gw, gh, cell, ox, oy). gx0/gy0 pueden ser negativos (celda parcial al borde)."""
    W, H = size
    c = int(layer["cell"])
    ox, oy = layer["offset"]
    gx0 = -((ox + c - 1) // c) if ox > 0 else 0
    gy0 = -((oy + c - 1) // c) if oy > 0 else 0
    gx1 = -(-(W - ox) // c)
    gy1 = -(-(H - oy) // c)
    return gx0, gy0, gx1 - gx0, gy1 - gy0, c, ox, oy


def paint_layers(model: dict, upto: int | None = None, stages=None, only_layers=None) -> dict:
    """-> {nombre_de_capa: matriz de índices (gh, gw) int16, -1 = transparente}. `upto`: solo los primeros `upto` trazos en orden de pintor; `stages`: solo esas etapas."""
    size = model["size"]
    pal_n = len(model["palette"])
    lat = {}
    out = {}
    for L in model["layers"]:
        if only_layers is not None and L["name"] not in only_layers:
            continue
        g = lattice(L, size)
        lat[L["name"]] = g
        out[L["name"]] = np.full((g[3], g[2]), -1, np.int16)
    strokes = [s for s in model["strokes"] if (stages is None or s["st"] in stages) and s["l"] in out]
    strokes.sort(key=lambda s: (s.get("z", 0), ORDER[s["st"]], s.get("o", 0)))
    if upto is not None:
        strokes = strokes[:upto]
    for s in strokes:
        gx0, gy0, gw, gh, *_ = lat[s["l"]]
        cv = out[s["l"]]
        c = int(s["c"])
        if not 0 <= c < pal_n:
            raise ValueError("color fuera de la paleta")
        if s["t"] == "dot":
            x, y = s["x"] - gx0, s["y"] - gy0
            if 0 <= x < gw and 0 <= y < gh:
                cv[y, x] = c
        else:
            rings = [[[p[0] - gx0, p[1] - gy0] for p in r] for r in s["r"]]
            cv[vector.fill_rings(rings, gw, gh)] = c
    return out


def to_pixels(model: dict, layers: dict, bg=None) -> np.ndarray:
    """Pasa las capas (de abajo hacia arriba) a una imagen uint8 H×W×3."""
    W, H = model["size"]
    pal = np.array([_hex(h) for h in model["palette"]] + [(0, 0, 0)], np.uint8)
    base = _hex(bg or model.get("bg", "#000000"))
    img = np.empty((H, W, 3), np.uint8)
    img[:] = base
    for L in sorted(model["layers"], key=lambda l: l.get("z", 0)):
        cv = layers.get(L["name"])
        if cv is None:
            continue
        gx0, gy0, gw, gh, c, ox, oy = lattice(L, model["size"])
        big = np.repeat(np.repeat(cv, c, axis=0), c, axis=1)
        x_start = ox + gx0 * c
        y_start = oy + gy0 * c
        ys, xs = max(0, y_start), max(0, x_start)
        sub = big[ys - y_start: ys - y_start + (H - ys), xs - x_start: xs - x_start + (W - xs)]
        h2, w2 = sub.shape
        region = img[ys: ys + h2, xs: xs + w2]
        m = sub >= 0
        region[m] = pal[sub[m]]
    return img


def repaint(model: dict, upto: int | None = None, stages=None, only_layers=None) -> np.ndarray:
    """El repintado completo: modelo → imagen uint8. No hay otra entrada."""
    return to_pixels(model, paint_layers(model, upto, stages, only_layers))
