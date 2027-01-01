"""Contornos y polígonos sin OpenCV: el ejecutable de PC y la app de Android no lo traen, y dibujar tiene que andar igual en todos lados.
Los puntos van como (x, y), en píxeles."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

_VECINOS = ((-1, 0), (-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1))          # (dx, dy) en sentido horario, desde el oeste


def rellenar(forma: tuple, puntos) -> np.ndarray:
    """-> máscara (bool) del polígono, borde incluido."""
    img = Image.new("L", (int(forma[1]), int(forma[0])), 0)
    xy = [(int(x), int(y)) for x, y in np.asarray(puntos).reshape(-1, 2)]
    if len(xy) > 1:
        ImageDraw.Draw(img).polygon(xy, fill=1, outline=1)
    return np.asarray(img, bool)


def _seguir(m: np.ndarray) -> np.ndarray:
    """El borde exterior de UNA mancha (8 vecinos), recorrido en orden (vecindad de Moore)."""
    p = np.pad(m, 1)
    y0 = int(np.argmax(p.any(1)))
    x0 = int(np.argmax(p[y0]))
    borde, x, y, desde = [(x0, y0)], x0, y0, 0
    primero = None
    for _ in range(8 * int(p.sum()) + 8):
        for i in range(8):
            d = (desde + i) % 8
            nx, ny = x + _VECINOS[d][0], y + _VECINOS[d][1]
            if p[ny, nx]:
                break
        else:
            break                                                       # un píxel suelto
        if primero is None:
            primero = (nx, ny)
        elif (x, y) == (x0, y0) and (nx, ny) == primero:
            borde.pop()                                                 # volvió al principio: el último repite el primero
            break
        x, y, desde = nx, ny, (d + 5) % 8                               # se sigue buscando desde el último vacío visto
        borde.append((x, y))
    return np.asarray(borde, np.int32) - 1


def contornos(m: np.ndarray, agujeros: bool = True) -> list:
    """-> [(n, 2)] el contorno de cada mancha y, con `agujeros`, el de cada hueco cerrado."""
    m = np.asarray(m) > 0
    salida = []

    def de(manchas: np.ndarray, crecer: bool) -> None:
        marcas, n = ndi.label(manchas, structure=None if crecer else np.ones((3, 3)))
        for i, caja in enumerate(ndi.find_objects(marcas), 1):
            ys, xs = caja
            if crecer and (ys.start == 0 or xs.start == 0 or ys.stop == m.shape[0] or xs.stop == m.shape[1]):
                continue                                                # toca el borde de la imagen: no es un hueco
            trozo = np.pad(marcas[caja] == i, 1)
            if crecer:
                trozo = ndi.binary_dilation(trozo)                      # el borde de un hueco son los píxeles llenos que lo rodean
            salida.append(_seguir(trozo) + (xs.start - 1, ys.start - 1))

    de(m, False)
    if agujeros:
        de(~m, True)
    return salida


def area(p: np.ndarray) -> float:
    x, y = p[:, 0].astype(float), p[:, 1].astype(float)
    return abs(float(x @ np.roll(y, -1) - y @ np.roll(x, -1))) / 2


def perimetro(p: np.ndarray) -> float:
    return float(np.linalg.norm(np.diff(np.concatenate([p, p[:1]]).astype(float), axis=0), axis=1).sum())


def simplificar(p: np.ndarray, error: float) -> np.ndarray:
    """Douglas-Peucker sobre un contorno cerrado: se parte en los dos puntos más alejados y se simplifica cada mitad."""
    if len(p) < 3:
        return p
    q = p.astype(float)
    b = int(np.argmax(np.linalg.norm(q - q[0], axis=1)))
    a = int(np.argmax(np.linalg.norm(q - q[b], axis=1)))
    i, j = sorted((a, b))

    def rama(indices: np.ndarray) -> list:
        quedan, pila = {0, len(indices) - 1}, [(0, len(indices) - 1)]
        s = q[indices]
        while pila:
            u, v = pila.pop()
            if v - u < 2:
                continue
            d, rel = s[v] - s[u], s[u + 1:v] - s[u]
            largo = np.hypot(*d)
            lejos = np.abs(d[0] * rel[:, 1] - d[1] * rel[:, 0]) / largo if largo else np.linalg.norm(rel, axis=1)
            k = int(np.argmax(lejos))
            if lejos[k] > error:
                quedan.add(u + 1 + k)
                pila += [(u, u + 1 + k), (u + 1 + k, v)]
        return [int(indices[k]) for k in sorted(quedan)]

    ida = rama(np.arange(i, j + 1))
    vuelta = rama(np.concatenate([np.arange(j, len(p)), np.arange(0, i + 1)]))
    return p[ida[:-1] + vuelta[:-1]]
