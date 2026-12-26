"""De un conjunto de celdas a polígonos exactos (escalones de la cuadrícula) y de vuelta. Solo NumPy."""
from __future__ import annotations

import numpy as np


def rings_of(mask: np.ndarray) -> list:
    """Anillos de vértices enteros [x, y] (solo esquinas) cuyo relleno PAR-IMPAR reproduce `mask` exactamente. El primero es el contorno exterior de la mayor pieza;
    los huecos y las piezas que se tocan por una esquina salen como anillos aparte (el relleno par-impar no depende de cómo se emparejen)."""
    m = np.pad(np.asarray(mask, bool), 1)
    H, W = m.shape
    edges = {}                                                         # vértice de salida -> lista de vértices de llegada (aristas dirigidas, interior a la derecha)
    ys, xs = np.nonzero(m[1:-1, 1:-1] & ~m[:-2, 1:-1])                  # arriba
    for y, x in zip(ys, xs):
        edges.setdefault((x, y), []).append((x + 1, y))
    ys, xs = np.nonzero(m[1:-1, 1:-1] & ~m[1:-1, 2:])                   # derecha
    for y, x in zip(ys, xs):
        edges.setdefault((x + 1, y), []).append((x + 1, y + 1))
    ys, xs = np.nonzero(m[1:-1, 1:-1] & ~m[2:, 1:-1])                   # abajo
    for y, x in zip(ys, xs):
        edges.setdefault((x + 1, y + 1), []).append((x, y + 1))
    ys, xs = np.nonzero(m[1:-1, 1:-1] & ~m[1:-1, :-2])                  # izquierda
    for y, x in zip(ys, xs):
        edges.setdefault((x, y + 1), []).append((x, y))
    rings = []
    for start in sorted(edges):
        while edges.get(start):
            ring = [start]
            cur = start
            while True:
                nxt = edges[cur].pop()
                if not edges[cur]:
                    del edges[cur]
                if nxt == start:
                    break
                ring.append(nxt)
                cur = nxt
            rings.append(_corners(ring))
    rings = [[[int(x), int(y)] for x, y in r] for r in rings if len(r) >= 4]
    rings.sort(key=lambda r: -abs(_area2(r)))
    return rings


def _corners(ring):
    out = []
    n = len(ring)
    for i in range(n):
        a, b, c = ring[i - 1], ring[i], ring[(i + 1) % n]
        if (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]) != 0:
            out.append(b)
    return out


def _area2(r):
    return sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))


def fill_rings(rings: list, gw: int, gh: int) -> np.ndarray:
    """Relleno par-impar de anillos (vértices en unidades de celda; el centro de cada celda decide) sobre una cuadrícula gh×gw. -> bool (gh, gw)."""
    out = np.zeros((gh, gw), bool)
    if not rings:
        return out
    pts = np.concatenate([np.asarray(r, np.float64) for r in rings])
    y0 = max(0, int(np.floor(pts[:, 1].min() - 0.5)))
    y1 = min(gh, int(np.ceil(pts[:, 1].max() + 0.5)) + 1)
    x0 = max(0, int(np.floor(pts[:, 0].min() - 0.5)))
    x1 = min(gw, int(np.ceil(pts[:, 0].max() + 0.5)) + 1)
    if y1 <= y0 or x1 <= x0:
        return out
    d = np.zeros((y1 - y0, x1 - x0 + 1), np.int8)
    for r in rings:
        P = np.asarray(r, np.float64)
        Q = np.roll(P, -1, axis=0)
        for (xa, ya), (xb, yb) in zip(P, Q):
            if ya == yb:
                continue
            lo, hi = (ya, yb) if ya < yb else (yb, ya)
            rows = np.arange(max(y0, int(np.ceil(lo - 0.5))), min(y1, int(np.ceil(hi - 0.5))))      # filas cuyo centro (y + 0.5) cae en [lo, hi)
            if rows.size == 0:
                continue
            xc = xa + (rows + 0.5 - ya) * (xb - xa) / (yb - ya)
            cols = np.clip(np.ceil(xc - 0.5).astype(int) - x0, 0, x1 - x0)                          # primera celda cuyo centro está a la derecha del cruce
            np.bitwise_xor.at(d, (rows - y0, cols), 1)
    par = (np.cumsum(d, axis=1) & 1).astype(bool)[:, : x1 - x0]
    out[y0:y1, x0:x1] = par
    return out
