"""Lo que hace que una prenda se vea hecha: bolsillos con tapa, pespuntes, cierre de dientes y broches. Se corta sobre la prenda ya vestida (acabado 3D)."""
from __future__ import annotations

import numpy as np

from ..academia.tresde.raster import normales_de_vertice
from .cuerpo import Cuerpo
from .malla import Pieza, recortar
from .pintor import rgb
from .ropa import abertura_campera


def _tono(color: str, k: float) -> str:
    v = np.clip(rgb(color).astype(float) * k, 0, 1)
    return "#" + "".join(f"{int(x * 255):02x}" for x in v)


def _parche(p: Pieza, x0: float, x1: float, y0: float, y1: float, pico: float, alto: float) -> tuple:
    """El trozo de la prenda entre x0..x1 e y0..y1 (con el borde de abajo en pico), despegado `alto` de la tela."""
    V = p.V + normales_de_vertice(p.V, p.F) * alto
    x, y, z = p.V.T
    abajo = y0 - pico * np.clip(1 - np.abs(x - (x0 + x1) / 2) / ((x1 - x0) / 2), 0, 1)
    return recortar(V, p.F, np.minimum.reduce([x - x0, x1 - x, y - abajo, y1 - y, z - 0.2]))


def _frente(p: Pieza, x: float, y: float) -> float | None:
    d = (p.V[:, 0] - x) ** 2 + (p.V[:, 1] - y) ** 2
    cerca = np.flatnonzero((d < 0.09) & (p.V[:, 2] > 0))
    if not len(cerca):
        return None
    w = 1.0 / (d[cerca] + 0.004)
    return float((p.V[cerca, 2] * w).sum() / w.sum())


def _disco(centro: np.ndarray, radio: float, n: int = 16) -> tuple:
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    aro = centro + np.stack([np.cos(t) * radio, np.sin(t) * radio, np.zeros(n)], 1)
    V = np.concatenate([aro, aro * [1, 1, 0] + [0, 0, centro[2] + radio * 0.35], [centro + (0, 0, radio * 0.55)]])
    V[n:2 * n, :2] = centro[:2] + (aro[:, :2] - centro[:2]) * 0.62
    F = []
    for i in range(n):
        j = (i + 1) % n
        F += [[i, j, n + i], [j, n + j, n + i], [n + i, n + j, 2 * n]]
    return V, np.asarray(F)


def _puntadas(lazos: list, largo: float = 0.055, hueco: float = 0.035) -> list:
    """Cada contorno cortado en puntadas."""
    out = []
    for q in lazos:
        s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
        for a in np.arange(0.0, s[-1] - largo, largo + hueco):
            t = np.linspace(a, a + largo, 4)
            out.append(np.stack([np.interp(t, s, q[:, k]) for k in range(3)], 1))
    return out


def de_campera(c: Cuerpo, f: dict, piezas: list) -> tuple:
    """-> (piezas nuevas, puntadas [(puntos (4,3), color)])."""
    p = next((q for q in piezas if q.nombre == "campera"), None)
    if p is None:
        return [], []
    nuevas, hilo = [], []
    color = f["ropa"]["campera"]
    claro = np.clip(rgb(color).astype(float) * 1.45 + 0.08, 0, 1)
    y_p = c.y["pecho"] - 0.35
    botones_V, botones_F, n = [], [], 0
    for s, lado in ((-1.0, "derecho"), (1.0, "izquierdo")):
        a, b = sorted((s * (float(abertura_campera(c, y_p)) + 0.28), s * (float(abertura_campera(c, y_p)) + 0.98)))
        for nombre, y0, y1, pico, alto, tono in (("bolsillo", y_p - 0.80, y_p, 0.0, 0.055, 0.93), ("tapa de bolsillo", y_p - 0.10, y_p + 0.20, 0.14, 0.105, 1.04)):
            V, F = _parche(p, a - (0.02 if pico else 0), b + (0.02 if pico else 0), y0, y1, pico, alto)
            if not len(F):
                continue
            nuevas.append(Pieza(f"{nombre} {lado}", V, F, _tono(color, tono), "lona", {"puntada": True}))
        x, y = (a + b) / 2, y_p + 0.01
        z = _frente(p, x, y)
        if z is not None:
            V, F = _disco(np.array([x, y, z + 0.15]), 0.075)
            botones_V.append(V)
            botones_F.append(F + n)
            n += len(V)
    # cierre: cinta oscura y dientes de metal por los dos cantos abiertos
    dientes_V, dientes_F, m = [], [], 0
    cubo = np.array([(i, j, k) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)], float) * (0.022, 0.016, 0.012)
    caras = np.array([(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (1, 5, 7), (1, 7, 3), (0, 2, 6), (0, 6, 4)])
    for s in (-1.0, 1.0):
        for i, y in enumerate(np.arange(c.y["cadera"] + 0.5, c.y["pecho"] + 0.5, 0.045)):
            x = s * (float(abertura_campera(c, y)) + 0.07)
            z = _frente(p, x, y)
            if z is None:
                continue
            dientes_V.append(cubo + (x + (0.008 if i % 2 else -0.008), y, z + 0.035))
            dientes_F.append(caras + m)
            m += 8
    for nombre, Vs, Fs in (("broches", botones_V, botones_F), ("cierre", dientes_V, dientes_F)):
        if Vs:
            nuevas.append(Pieza(nombre, np.concatenate(Vs), np.concatenate(Fs), "#8d8577", "lona", {"metal": True}))
    return nuevas, [claro]
