"""El lienzo de la Academia: empieza en blanco y SOLO acepta instrucciones de dibujo (formas, reglas y pinceladas con números). No hay ninguna instrucción
que reciba píxeles: el alumno no puede pegar la referencia ni aunque quiera. Determinista: mismas instrucciones, mismos bytes.

Instrucciones (listas JSON):
  ["fondo", c]                              todo el lienzo del color c de la paleta
  ["forma", parte, anillos, c]              rellena (par-impar) los anillos de vértices enteros; los píxeles quedan marcados con la parte
  ["sombra", parte, c, lx, ly, n]           en esa parte, el borde de n píxeles del lado OPUESTO a la luz (lx, ly) en color c
  ["brillo", parte, c, lx, ly, n]           en esa parte, el borde de n píxeles del lado DE la luz en color c
  ["contorno", c, modo]                     línea de 1 px: modo "silueta" (figura contra fondo) o "partes" (además entre partes distintas)
(las partes de la figura tienen número ≥ 0; las del fondo, ≤ −2; −1 es el lienzo en blanco)
  ["detalle", anillos, c]                   la excepción anotada al detalle
  ["degradado", parte, anillos, k0, k1, x0, y0, x1, y1]   relleno con degradado lineal entre dos colores RGB empaquetados
  ["trazo", p0x, p0y, p1x, p1y, p2x, p2y, ancho10, k, k2, alfa, textura]   pincelada curva (coordenadas en cuartos de píxel)
"""
from __future__ import annotations

import hashlib

import numpy as np

from ..character.replica import paint, vector
from ..core.errors import UserError

MAX_INSTRUCCIONES = 2_000_000
OPERACIONES = ("fondo", "forma", "sombra", "brillo", "contorno", "detalle", "degradado", "trazo")
FONDO_PARTE = -1


def _rgb(k: int):
    return np.array([(k >> 16) & 255, (k >> 8) & 255, k & 255], np.float32)


def empaquetar(rgb) -> int:
    r, g, b = (int(v) for v in rgb)
    return (r << 16) | (g << 8) | b


def _desplazar(m: np.ndarray, dx: int, dy: int) -> np.ndarray:
    out = np.zeros_like(m)
    h, w = m.shape
    x0s, x1s = max(0, -dx), min(w, w - dx)
    y0s, y1s = max(0, -dy), min(h, h - dy)
    if x1s > x0s and y1s > y0s:
        out[y0s + dy:y1s + dy, x0s + dx:x1s + dx] = m[y0s:y1s, x0s:x1s]
    return out


def validar(size, paleta, ops) -> None:
    """Rechaza cualquier cosa que no sea una instrucción con números (un bitmap disfrazado no entra)."""
    w, h = size
    if not (0 < w <= 8192 and 0 < h <= 8192):
        raise UserError("tamaño de lienzo inválido")
    if not (1 <= len(paleta) <= 65536) or any(len(c) != 3 or not all(isinstance(v, int) and 0 <= v <= 255 for v in c) for c in paleta):
        raise UserError("paleta inválida")
    if len(ops) > MAX_INSTRUCCIONES:
        raise UserError("demasiadas instrucciones")
    n = len(paleta)
    for i, op in enumerate(ops):
        if not isinstance(op, (list, tuple)) or not op or op[0] not in OPERACIONES:
            raise UserError(f"instrucción {i} desconocida")
        t = op[0]
        if t == "fondo":
            ok = isinstance(op[1], int) and 0 <= op[1] < n
        elif t == "forma":
            ok = isinstance(op[1], int) and _anillos_ok(op[2], w, h) and isinstance(op[3], int) and 0 <= op[3] < n
        elif t in ("sombra", "brillo"):
            ok = len(op) == 6 and all(isinstance(v, int) for v in op[1:]) and 0 <= op[2] < n and op[3] in (-1, 0, 1) and op[4] in (-1, 0, 1) and 1 <= op[5] <= 32
        elif t == "contorno":
            ok = isinstance(op[1], int) and 0 <= op[1] < n and op[2] in ("silueta", "partes")
        elif t == "detalle":
            ok = _anillos_ok(op[1], w, h) and isinstance(op[2], int) and 0 <= op[2] < n
        elif t == "degradado":
            ok = isinstance(op[1], int) and _anillos_ok(op[2], w, h) and len(op) == 9 and all(isinstance(v, int) for v in op[3:9])
        else:
            ok = len(op) == 12 and all(isinstance(v, int) for v in op[1:])
        if not ok:
            raise UserError(f"instrucción {i} ({t}) con datos inválidos")


def _anillos_ok(anillos, w, h) -> bool:
    if not isinstance(anillos, (list, tuple)) or not anillos:
        return False
    for r in anillos:
        if len(r) < 3:
            return False
        for p in r:
            if len(p) != 2 or not isinstance(p[0], int) or not isinstance(p[1], int) or not (-w <= p[0] <= 2 * w) or not (-h <= p[1] <= 2 * h):
                return False
    return True


class Lienzo:
    def __init__(self, size, paleta):
        self.w, self.h = int(size[0]), int(size[1])
        self.paleta = [tuple(int(v) for v in c) for c in paleta]
        self.rgb = np.zeros((self.h, self.w, 3), np.float32)
        self.partes = np.full((self.h, self.w), FONDO_PARTE, np.int32)
        self._mascaras: dict = {}

    def aplicar(self, op) -> None:
        t = op[0]
        if t == "fondo":
            self.rgb[:] = self.paleta[op[1]]
        elif t == "forma":
            m = vector.fill_rings(op[2], self.w, self.h)
            self.rgb[m] = self.paleta[op[3]]
            self.partes[m] = op[1]
            self._mascaras[op[1]] = m if op[1] not in self._mascaras else (self._mascaras[op[1]] | m)
        elif t in ("sombra", "brillo"):
            _, parte, c, lx, ly, n = op[:6]
            base = self._mascaras.get(parte)
            if base is None:
                return
            signo = 1 if t == "sombra" else -1
            borde = base & ~_desplazar(base, signo * lx * n, signo * ly * n) & (self.partes == parte)
            self.rgb[borde] = self.paleta[c]
        elif t == "contorno":
            _, c, modo = op
            figura = self.partes >= 0
            borde = np.zeros_like(figura)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                borde |= figura & ~_desplazar(figura, dx, dy)
            if modo == "partes":
                for dx, dy in ((-1, 0), (0, -1)):
                    vec = np.roll(self.partes, (dy, dx), axis=(0, 1))
                    borde |= figura & (vec >= 0) & (vec != self.partes)
            self.rgb[borde] = self.paleta[c]
        elif t == "detalle":
            self.rgb[vector.fill_rings(op[1], self.w, self.h)] = self.paleta[op[2]]
        elif t == "degradado":
            _, parte, anillos, k0, k1, x0, y0, x1, y1 = op
            m = vector.fill_rings(anillos, self.w, self.h)
            ys, xs = np.nonzero(m)
            vx, vy = (x1 - x0) / 4.0, (y1 - y0) / 4.0
            L2 = max(vx * vx + vy * vy, 1e-6)
            u = np.clip(((xs + 0.5 - x0 / 4.0) * vx + (ys + 0.5 - y0 / 4.0) * vy) / L2, 0, 1)[:, None]
            self.rgb[ys, xs] = _rgb(k0) * (1 - u) + _rgb(k1) * u
            self.partes[m] = parte
        elif t == "trazo":
            st = {"p": list(op[1:7]), "w": op[7], "k": op[8], "al": op[10], "tx": op[11]}
            if op[9] >= 0:
                st["k2"] = op[9]
            paint.stamp(self.rgb, st)

    def imagen(self) -> np.ndarray:
        return np.clip(np.rint(self.rgb), 0, 255).astype(np.uint8)


def pintar(size, paleta, ops, *, comprobar: bool = True) -> np.ndarray:
    """Pinta de cero. -> uint8 H×W×3."""
    if comprobar:
        validar(size, paleta, ops)
    lz = Lienzo(size, paleta)
    for op in ops:
        lz.aplicar(op)
    return lz.imagen()


def pintar_con_partes(size, paleta, ops):
    lz = Lienzo(size, paleta)
    for op in ops:
        lz.aplicar(op)
    return lz.imagen(), lz.partes


def firma(img: np.ndarray) -> str:
    return hashlib.sha256(img.tobytes() + repr(img.shape).encode()).hexdigest()
