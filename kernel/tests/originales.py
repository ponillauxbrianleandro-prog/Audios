"""Originales de prueba de Kernel, dibujados por código (sin modelos generativos): sirven para medir «idéntico» con verdad conocida.

No entran nunca al cerebro ni a los perfiles de la persona: las pruebas usan una carpeta de datos temporal.
    python -m tests.originales CARPETA     (escribe los PNG; son deterministas)"""
from __future__ import annotations

import io
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image


# ------------------------------------------------------------------------------------------------------------------ pincel de pixel art
class Lienzo:
    def __init__(self, w: int, h: int, fondo=(0, 0, 0)):
        self.w, self.h = w, h
        self.px = np.zeros((h, w, 3), np.uint8)
        self.px[:] = fondo
        self.capa = np.full((h, w), -1, np.int16)          # id de parte (para el contorno y la verdad de las partes)
        self.partes: list[str] = []

    def parte(self, nombre: str) -> int:
        if nombre not in self.partes:
            self.partes.append(nombre)
        return self.partes.index(nombre)


def poli(w, h, pts) -> np.ndarray:
    """Máscara de un polígono (vértices en píxeles; decide el centro de cada píxel)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    xx += 0.5
    yy += 0.5
    dentro = np.zeros((h, w), bool)
    P = np.asarray(pts, float)
    for (x0, y0), (x1, y1) in zip(P, np.roll(P, -1, axis=0)):
        if y0 == y1:
            continue
        cruza = (y0 <= yy) != (y1 <= yy)
        xc = x0 + (yy - y0) * (x1 - x0) / (y1 - y0)
        dentro ^= cruza & (xx < xc)
    return dentro


def elipse(w, h, cx, cy, rx, ry) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    return ((xx + 0.5 - cx) / rx) ** 2 + ((yy + 0.5 - cy) / ry) ** 2 <= 1.0


def linea(w, h, x0, y0, x1, y1) -> np.ndarray:
    m = np.zeros((h, w), bool)
    n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    for i in range(n):
        t = i / max(1, n - 1)
        x, y = int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t))
        if 0 <= x < w and 0 <= y < h:
            m[y, x] = True
    return m


def desplazar(m: np.ndarray, dx: int, dy: int) -> np.ndarray:
    out = np.zeros_like(m)
    h, w = m.shape
    ys, xs = np.nonzero(m)
    ys2, xs2 = ys + dy, xs + dx
    ok = (ys2 >= 0) & (ys2 < h) & (xs2 >= 0) & (xs2 < w)
    out[ys2[ok], xs2[ok]] = True
    return out


def sombreada(c: Lienzo, mask: np.ndarray, rampa: list, parte: str, luz=(-1, -1), sombra: int = 2, brillo: int = 1) -> None:
    """Pinta una parte con 3-4 tonos: brillo del lado de la luz y sombra del lado opuesto (bandas de píxeles, sin degradados)."""
    base = rampa[1] if len(rampa) > 2 else rampa[0]
    c.px[mask] = base
    if len(rampa) > 1:
        oscuro = mask & ~desplazar(mask, luz[0] * sombra, luz[1] * sombra)
        c.px[oscuro] = rampa[-1]
    if len(rampa) > 2 and brillo:
        claro = mask & ~desplazar(mask, -luz[0] * brillo, -luz[1] * brillo)
        c.px[claro] = rampa[0]
    c.capa[mask] = c.parte(parte)


def contorno(c: Lienzo, color) -> None:
    """Un píxel de línea oscura donde la silueta toca el fondo y entre partes distintas (lado de abajo-derecha)."""
    ocupado = c.capa >= 0
    borde = np.zeros_like(ocupado)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        vecino = desplazar(ocupado, dx, dy)
        borde |= ocupado & ~vecino
    for dx, dy in ((-1, 0), (0, -1)):
        vec = np.roll(c.capa, (dy, dx), axis=(0, 1))
        borde |= ocupado & (vec >= 0) & (vec != c.capa)
    c.px[borde] = color


def guardar(c: Lienzo, ruta: Path) -> None:
    Image.fromarray(c.px, "RGB").save(ruta)


# ------------------------------------------------------------------------------------------------------------------ original 1: exploradora (pixel art)
def pixel_exploradora() -> Lienzo:
    W, H = 112, 236
    C = Lienzo(W, H, (58, 52, 66))
    P = lambda pts: poli(W, H, pts)                                                     # noqa: E731
    E = lambda cx, cy, rx, ry: elipse(W, H, cx, cy, rx, ry)                              # noqa: E731
    L = lambda a, b, c_, d: linea(W, H, a, b, c_, d)                                      # noqa: E731
    fondo = np.zeros((H, W, 3), np.uint8)
    fondo[:] = (58, 52, 66)
    for y in range(0, H, 14):                                                           # tablas de la pared
        fondo[y, :] = (50, 45, 57)
    for x in range(9, W, 23):
        fondo[:196, x] = (52, 47, 60)
    fondo[196:] = (92, 72, 58)                                                          # piso
    fondo[196:199] = (116, 92, 70)
    for x in range(0, W, 17):
        fondo[199:, x] = (76, 60, 50)
    C.px[:] = fondo
    sombra_piso = E(58, 215, 34, 6)
    C.px[sombra_piso] = (66, 52, 44)

    piel = [(244, 196, 156), (224, 165, 128), (171, 110, 90)]
    pelo = [(170, 98, 52), (132, 70, 40), (86, 44, 30)]
    cuero = [(176, 122, 74), (140, 90, 54), (106, 66, 42), (72, 44, 32)]
    bufanda = [(212, 92, 66), (170, 58, 52), (116, 36, 42)]
    camisa = [(236, 222, 190), (206, 188, 156), (156, 136, 116)]
    chaleco = [(112, 140, 88), (84, 112, 70), (60, 84, 56), (42, 60, 44)]
    cinturon = [(124, 86, 56), (94, 62, 42), (62, 40, 30)]
    metal = [(226, 214, 150), (188, 164, 92), (122, 100, 58)]
    pantalon = [(116, 120, 148), (90, 94, 122), (68, 70, 96), (48, 48, 68)]
    bota = [(122, 84, 62), (94, 62, 48), (68, 44, 36), (46, 30, 26)]
    vidrio = [(255, 236, 164), (250, 196, 92), (204, 126, 52)]

    # pierna de atrás y bota
    sombreada(C, P([(56, 140), (70, 140), (73, 168), (72, 190), (63, 190), (60, 168)]), pantalon[1:], "pierna_d")
    sombreada(C, P([(62, 186), (73, 186), (74, 206), (84, 210), (84, 216), (63, 216)]), bota[1:], "bota_d")
    # pierna de adelante y bota
    sombreada(C, P([(40, 138), (56, 138), (55, 166), (50, 192), (40, 192), (40, 166)]), pantalon, "pierna_i")
    sombreada(C, P([(40, 188), (51, 188), (50, 208), (56, 212), (56, 219), (35, 219), (37, 206)]), bota, "bota_i")
    sombreada(C, E(46, 164, 5, 4), [pantalon[0], pantalon[1], pantalon[2]], "parche")
    for y in (196, 200, 204):                                                            # cordones
        C.px[L(42, y, 48, y + 1)] = cinturon[0]
    # trenza detrás
    for k, (cx, cy) in enumerate([(74, 66), (77, 75), (78, 84), (79, 93), (80, 102)]):
        sombreada(C, E(cx, cy, 4.6, 5.4), pelo, "trenza", sombra=2)
    C.px[E(80, 108, 3, 3)] = bufanda[1]
    C.capa[E(80, 108, 3, 3)] = C.parte("lazo")
    # torso: camisa, chaleco y cinturón
    sombreada(C, P([(38, 78), (74, 78), (73, 112), (70, 136), (42, 136), (40, 112)]), camisa, "camisa")
    sombreada(C, P([(38, 80), (50, 80), (53, 110), (52, 136), (41, 136), (39, 110)]), chaleco, "chaleco_i")
    sombreada(C, P([(64, 80), (74, 80), (73, 112), (70, 136), (60, 136), (60, 108)]), chaleco[1:], "chaleco_d")
    for y in (92, 102, 112):                                                             # botones
        C.px[y:y + 2, 56:58] = metal[1]
        C.px[y, 56] = metal[0]
    sombreada(C, P([(40, 133), (72, 133), (72, 142), (40, 142)]), cinturon, "cinturon")
    sombreada(C, P([(51, 133), (60, 133), (60, 142), (51, 142)]), metal, "hebilla", sombra=1)
    C.px[136:139, 54:57] = cinturon[2]
    sombreada(C, P([(62, 141), (73, 141), (74, 154), (61, 155)]), cuero, "bolsa")
    C.px[L(62, 145, 73, 145)] = cuero[3]
    C.px[147:150, 66:69] = metal[1]
    # correa cruzada
    correa = P([(41, 82), (46, 80), (71, 132), (66, 134)])
    sombreada(C, correa, cuero[1:], "correa", sombra=1, brillo=0)
    # brazo de atrás (baja por la derecha)
    sombreada(C, P([(72, 82), (80, 86), (84, 108), (82, 124), (75, 124), (74, 106)]), camisa[1:] + [camisa[2]], "brazo_d")
    sombreada(C, E(79, 129, 4.5, 6), piel[1:], "mano_d")
    # brazo de adelante con la linterna
    sombreada(C, P([(40, 80), (30, 88), (22, 104), (25, 112), (33, 106), (40, 96)]), camisa, "brazo_i")
    sombreada(C, P([(22, 104), (16, 116), (20, 121), (30, 111)]), camisa, "antebrazo_i")
    sombreada(C, E(18, 121, 5, 5), piel, "mano_i")
    C.px[L(18, 126, 18, 133)] = metal[2]                                                  # asa
    sombreada(C, P([(11, 133), (25, 133), (27, 138), (9, 138)]), metal, "linterna_tapa", sombra=1)
    sombreada(C, P([(10, 138), (26, 138), (26, 158), (10, 158)]), vidrio, "linterna_vidrio", sombra=3, brillo=2)
    C.px[138:158, 17] = metal[2]
    C.px[E(18, 149, 3, 5)] = (255, 250, 214)
    sombreada(C, P([(9, 158), (27, 158), (25, 163), (11, 163)]), metal[1:], "linterna_base", sombra=1)
    # cuello y bufanda
    sombreada(C, P([(50, 66), (62, 66), (62, 76), (50, 76)]), piel, "cuello")
    sombreada(C, P([(42, 72), (70, 72), (72, 80), (64, 86), (48, 86), (40, 80)]), bufanda, "bufanda")
    sombreada(C, P([(62, 82), (70, 82), (73, 102), (66, 104)]), bufanda, "bufanda_punta")
    C.px[L(46, 78, 66, 79)] = bufanda[2]
    # cara
    sombreada(C, E(55, 55, 15, 17), piel, "cara", sombra=3)
    ojo, blanco = (52, 40, 42), (250, 246, 240)
    for x in (47, 59):
        C.px[52:56, x:x + 3] = blanco
        C.px[52:56, x + 1:x + 3] = ojo
        C.px[52, x + 2] = (255, 255, 255)
        C.px[L(x - 1, 49, x + 3, 48)] = pelo[2]
    C.px[57:60, 55] = piel[2]
    C.px[L(51, 64, 58, 64)] = (158, 72, 68)
    C.px[62, 45:48] = (232, 140, 120)
    C.px[62, 63:66] = (232, 140, 120)
    # flequillo
    sombreada(C, P([(40, 42), (70, 40), (71, 50), (64, 46), (59, 50), (52, 45), (47, 51), (41, 58), (38, 52)]), pelo, "flequillo")
    sombreada(C, P([(37, 50), (42, 50), (43, 70), (37, 66)]), pelo, "mechon")
    # sombrero de ala ancha con banda
    sombreada(C, E(55, 41, 31, 6), cuero, "ala", sombra=2)
    sombreada(C, P([(40, 40), (42, 22), (49, 16), (62, 16), (69, 22), (71, 40)]), cuero, "copa", sombra=3)
    sombreada(C, P([(40, 33), (71, 33), (71, 39), (40, 39)]), [bufanda[1], bufanda[2]], "banda", sombra=2, brillo=0)
    sombreada(C, P([(64, 26), (70, 20), (72, 28), (67, 33)]), [(196, 210, 214), (150, 170, 182), (100, 120, 140)], "pluma")
    contorno(C, (32, 22, 28))
    return C


# ------------------------------------------------------------------------------------------------------------------ original 2: guardia (mismo estilo, otro personaje)
def pixel_guardia() -> Lienzo:
    W, H = 104, 216
    C = Lienzo(W, H, (40, 58, 62))
    P = lambda pts: poli(W, H, pts)                                                     # noqa: E731
    E = lambda cx, cy, rx, ry: elipse(W, H, cx, cy, rx, ry)                              # noqa: E731
    L = lambda a, b, c_, d: linea(W, H, a, b, c_, d)                                      # noqa: E731
    fondo = np.zeros((H, W, 3), np.uint8)
    fondo[:] = (40, 58, 62)
    for y in range(6, 180, 18):                                                          # hileras de ladrillos
        fondo[y, :] = (32, 48, 52)
        for x in range((y // 18 % 2) * 13, W, 26):
            fondo[y:y + 18, x] = (34, 50, 54)
    fondo[180:] = (86, 82, 74)
    fondo[180:183] = (112, 106, 94)
    C.px[:] = fondo
    C.px[E(52, 196, 30, 5)] = (62, 58, 52)

    piel = [(214, 160, 122), (188, 132, 98), (140, 90, 72)]
    hierro = [(186, 196, 206), (136, 148, 164), (92, 102, 120), (62, 68, 84)]
    tela = [(92, 112, 186), (66, 82, 150), (44, 54, 108), (30, 36, 76)]
    cuero = [(150, 104, 70), (118, 78, 50), (84, 54, 36), (58, 36, 26)]
    oro = [(240, 214, 122), (206, 170, 78), (146, 112, 50)]
    pluma = [(228, 92, 84), (184, 56, 60), (128, 34, 46)]

    for x0, nombre in ((38, "pierna_i"), (55, "pierna_d")):                              # piernas y botas
        sombreada(C, P([(x0, 130), (x0 + 12, 130), (x0 + 11, 172), (x0 + 1, 172)]), tela[1:], nombre)
        sombreada(C, P([(x0, 166), (x0 + 12, 166), (x0 + 13, 190), (x0 + 16, 194), (x0 + 16, 199), (x0 - 2, 199), (x0, 190)]), cuero, "bota" + nombre[-2:])
        sombreada(C, P([(x0, 166), (x0 + 12, 166), (x0 + 12, 171), (x0, 171)]), cuero[1:], "vuelta" + nombre[-2:], sombra=1)
    sombreada(C, P([(34, 70), (72, 70), (76, 110), (80, 138), (28, 138), (32, 110)]), tela, "tabardo", sombra=3, brillo=2)
    sombreada(C, E(53, 100, 9, 11), oro, "emblema")
    C.px[L(53, 91, 53, 110)] = oro[2]
    C.px[L(46, 100, 60, 100)] = oro[2]
    sombreada(C, P([(32, 116), (74, 116), (75, 124), (31, 124)]), cuero, "cinturon")
    sombreada(C, P([(48, 115), (58, 115), (58, 125), (48, 125)]), oro, "hebilla", sombra=1)
    sombreada(C, E(32, 76, 9, 8), hierro, "hombrera_i")
    sombreada(C, E(74, 76, 9, 8), hierro[1:], "hombrera_d")
    sombreada(C, P([(26, 80), (34, 82), (28, 112), (20, 110)]), tela, "brazo_i")
    sombreada(C, P([(73, 82), (81, 80), (86, 108), (79, 111)]), tela[1:], "brazo_d")
    sombreada(C, E(84, 115, 5, 6), cuero[1:], "guante_d")
    sombreada(C, P([(16, 34), (20, 34), (20, 196), (16, 196)]), cuero, "asta", sombra=1)       # lanza
    sombreada(C, P([(12, 30), (18, 10), (24, 30), (18, 36)]), hierro, "punta", sombra=1)
    sombreada(C, E(19, 116, 5, 6), cuero, "guante_i")
    sombreada(C, P([(46, 60), (60, 60), (60, 72), (46, 72)]), piel, "cuello")
    sombreada(C, E(53, 48, 13, 15), piel, "cara", sombra=3)
    for x in (46, 57):
        C.px[47:50, x:x + 3] = (248, 246, 240)
        C.px[47:50, x + 1:x + 3] = (46, 36, 44)
        C.px[L(x - 1, 44, x + 3, 44)] = (92, 60, 44)
    C.px[51:55, 52] = piel[2]
    C.px[L(49, 58, 57, 58)] = (150, 70, 66)
    sombreada(C, P([(38, 40), (40, 24), (48, 17), (59, 17), (67, 24), (69, 40), (64, 38), (42, 38)]), hierro, "casco", sombra=3, brillo=1)
    sombreada(C, P([(37, 37), (70, 37), (70, 43), (37, 43)]), hierro[1:], "visera", sombra=2)
    sombreada(C, P([(38, 43), (43, 43), (43, 60), (39, 56)]), hierro[1:], "carrillera_i", sombra=1)
    sombreada(C, P([(64, 43), (69, 43), (68, 56), (64, 60)]), hierro[1:], "carrillera_d", sombra=1)
    sombreada(C, P([(52, 17), (56, 4), (68, 6), (72, 14), (62, 12), (57, 18)]), pluma, "penacho")
    contorno(C, (32, 22, 28))
    return C


# ------------------------------------------------------------------------------------------------------------------ original 3: viajera (pintada, con volumen y grano; no es pixel art)
def _volumen(mask: np.ndarray, base, luz=(-0.6, -0.8), redondez: float = 0.34, direccion: float = 0.2, brillo: float = 0.0) -> np.ndarray:
    """Color de una parte con volumen: más oscuro hacia sus bordes, un degradado según la luz y, si se pide, un brillo."""
    from scipy import ndimage as ndi
    d = ndi.distance_transform_edt(mask)
    r = np.sqrt(np.clip(d / max(1.0, np.percentile(d[mask], 92)), 0, 1))
    ys, xs = np.nonzero(mask)
    cx, cy = xs.mean(), ys.mean()
    tam = max(xs.max() - xs.min(), ys.max() - ys.min(), 1)
    yy, xx = np.mgrid[0:mask.shape[0], 0:mask.shape[1]].astype(np.float32)
    lado = ((xx - cx) * luz[0] + (yy - cy) * luz[1]) / tam
    f = (1.0 - redondez) + redondez * r + direccion * lado * 2.0
    out = np.asarray(base, np.float32) * f[..., None]
    if brillo:
        hx, hy = cx + luz[0] * tam * 0.18, cy + luz[1] * tam * 0.18
        h = np.exp(-(((xx - hx) ** 2 + (yy - hy) ** 2) / (2 * (tam * 0.09) ** 2)))
        out += brillo * h[..., None] * 255.0
    return np.clip(out, 0, 255)


def pintado_viajera(w: int = 240, h: int = 420) -> Lienzo:
    E2 = 2                                                                              # se pinta al doble y se reduce (bordes suaves)
    W, H = w * E2, h * E2
    P = lambda pts: poli(W, H, [(x * E2, y * E2) for x, y in pts])                       # noqa: E731
    E = lambda cx, cy, rx, ry: elipse(W, H, cx * E2, cy * E2, rx * E2, ry * E2)           # noqa: E731
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img = np.zeros((H, W, 3), np.float32)
    t = (yy / H)[..., None]
    img[:] = np.array([120, 128, 146], np.float32) * (1 - t) + np.array([78, 74, 84], np.float32) * t
    piso = yy > 368 * E2
    img[piso] = (np.array([104, 86, 70], np.float32) * (1.15 - 0.35 * (yy[piso] / H))[..., None])
    sombra = np.exp(-(((xx / E2 - 128) / 52.0) ** 2 + ((yy / E2 - 384) / 9.0) ** 2))
    img *= (1 - 0.45 * sombra)[..., None]
    capa = np.full((H, W), -1, np.int16)
    partes: list = []

    def pintar(mask, base, nombre, **kw):
        col = _volumen(mask, base, **kw)
        img[mask] = col[mask]
        if nombre not in partes:
            partes.append(nombre)
        capa[mask] = partes.index(nombre)

    piel, pelo, abrigo, forro = (214, 164, 132), (86, 56, 40), (62, 104, 96), (150, 122, 92)
    pantalon, bota, cuero, bufanda, metal = (72, 68, 92), (96, 64, 46), (128, 84, 52), (168, 62, 58), (196, 168, 104)
    pintar(P([(104, 250), (126, 250), (124, 320), (121, 362), (106, 362), (104, 318)]), pantalon, "pierna_i")
    pintar(P([(132, 250), (154, 250), (152, 318), (150, 362), (135, 362), (133, 320)]), pantalon, "pierna_d", direccion=0.12)
    for x0, n in ((104, "bota_i"), (133, "bota_d")):
        pintar(P([(x0, 336), (x0 + 19, 336), (x0 + 19, 364), (x0 + 24, 374), (x0 + 24, 382), (x0 - 4, 382), (x0 - 2, 364)]), bota, n, brillo=0.10)
    pintar(P([(92, 120), (166, 120), (172, 176), (178, 262), (140, 268), (130, 200), (120, 268), (80, 262), (86, 176)]), abrigo, "abrigo", redondez=0.42)
    pintar(P([(118, 124), (140, 124), (134, 196), (124, 196)]), forro, "camisa", redondez=0.2)
    pintar(P([(90, 122), (100, 128), (86, 192), (76, 232), (63, 228), (72, 182), (78, 140)]), abrigo, "manga_i", redondez=0.45)
    pintar(P([(166, 122), (156, 128), (170, 192), (176, 230), (189, 226), (182, 178), (178, 140)]), abrigo, "manga_d", redondez=0.45)
    pintar(E(69, 238, 8, 11), piel, "mano_i")
    pintar(E(183, 236, 8, 11), piel, "mano_d", direccion=0.1)
    pintar(P([(86, 190), (170, 190), (171, 204), (85, 204)]), cuero, "cinturon", redondez=0.25)
    pintar(P([(121, 189), (137, 189), (137, 206), (121, 206)]), metal, "hebilla", brillo=0.35)
    for y in (140, 160, 178):
        pintar(E(142, y, 3.4, 3.4), metal, "botones", brillo=0.3)
    pintar(P([(150, 204), (172, 206), (174, 232), (150, 230)]), cuero, "bolso", brillo=0.08)
    pintar(P([(119, 96), (139, 96), (140, 122), (118, 122)]), piel, "cuello", redondez=0.2)
    pintar(P([(102, 112), (156, 112), (162, 124), (146, 136), (112, 136), (96, 124)]), bufanda, "bufanda", redondez=0.5)
    pintar(P([(146, 130), (158, 128), (164, 176), (152, 178)]), bufanda, "bufanda_punta")
    pintar(E(129, 76, 26, 30), piel, "cara", redondez=0.3, brillo=0.07)
    pintar(P([(103, 74), (102, 56), (114, 44), (138, 42), (156, 54), (158, 78), (160, 108), (149, 104), (150, 70), (136, 60), (118, 66), (108, 72), (108, 100), (98, 104)]),
           pelo, "pelo", redondez=0.45, brillo=0.06)
    for x in (119, 140):
        pintar(E(x, 78, 5.2, 3.2), (240, 236, 232), "ojos", redondez=0.1)
        pintar(E(x + 0.6, 78, 2.6, 2.8), (58, 44, 40), "iris", redondez=0.2)
        pintar(P([(x - 7, 70), (x + 6, 69), (x + 6, 72), (x - 7, 73)]), pelo, "cejas")
    pintar(P([(128, 80), (132, 92), (126, 92)]), (192, 140, 112), "nariz", redondez=0.2)
    pintar(P([(121, 98), (138, 98), (134, 102), (124, 102)]), (156, 74, 72), "boca", redondez=0.2)
    pintar(E(130, 46, 34, 13), (128, 52, 60), "boina", redondez=0.55, brillo=0.08)
    rng = np.random.default_rng(7)
    from scipy import ndimage as ndi
    grano = ndi.gaussian_filter(rng.standard_normal((H, W)), 1.1) * 11.0
    img = np.clip(img + grano[..., None], 0, 255)
    chica = np.asarray(Image.fromarray(img.astype(np.uint8)).resize((w, h), Image.LANCZOS))
    C = Lienzo(w, h)
    C.px = chica.copy()
    C.capa = capa[::E2, ::E2].copy()
    C.partes = partes
    return C


# ------------------------------------------------------------------------------------------------------------------ original 4: marinero (mismas proporciones que la viajera)
def pintado_marinero(w: int = 240, h: int = 420) -> Lienzo:
    """El mismo cuerpo que la viajera (ojos, hombros, cadera, piernas y manos en el mismo lugar) con otra ropa, otro pelo y otros ojos."""
    E2 = 2
    W, H = w * E2, h * E2
    P = lambda pts: poli(W, H, [(x * E2, y * E2) for x, y in pts])                       # noqa: E731
    E = lambda cx, cy, rx, ry: elipse(W, H, cx * E2, cy * E2, rx * E2, ry * E2)           # noqa: E731
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img = np.zeros((H, W, 3), np.float32)
    t = (yy / H)[..., None]
    img[:] = np.array([146, 150, 138], np.float32) * (1 - t) + np.array([96, 92, 84], np.float32) * t
    piso = yy > 368 * E2
    img[piso] = (np.array([120, 104, 78], np.float32) * (1.15 - 0.35 * (yy[piso] / H))[..., None])
    sombra = np.exp(-(((xx / E2 - 128) / 52.0) ** 2 + ((yy / E2 - 384) / 9.0) ** 2))
    img *= (1 - 0.45 * sombra)[..., None]
    capa = np.full((H, W), -1, np.int16)
    partes: list = []

    def pintar(mask, base, nombre, **kw):
        col = _volumen(mask, base, **kw)
        img[mask] = col[mask]
        if nombre not in partes:
            partes.append(nombre)
        capa[mask] = partes.index(nombre)

    piel, pelo = (222, 176, 142), (176, 132, 70)
    sueter, raya, pantalon, zapato = (44, 58, 104), (216, 214, 204), (60, 62, 74), (40, 36, 40)
    panuelo, gorra, cinta, metal = (182, 54, 46), (228, 226, 218), (40, 52, 96), (170, 176, 186)
    pintar(P([(104, 250), (126, 250), (125, 320), (123, 366), (105, 366), (103, 318)]), pantalon, "pierna_i")
    pintar(P([(132, 250), (154, 250), (153, 318), (152, 366), (134, 366), (132, 320)]), pantalon, "pierna_d", direccion=0.12)
    for x0, n in ((104, "zapato_i"), (133, "zapato_d")):
        pintar(P([(x0 - 1, 362), (x0 + 20, 362), (x0 + 24, 374), (x0 + 24, 382), (x0 - 4, 382), (x0 - 3, 372)]), zapato, n, brillo=0.18)
    pintar(P([(96, 120), (162, 120), (164, 200), (166, 256), (92, 256), (94, 200)]), sueter, "sueter", redondez=0.36)
    for y in (150, 168, 186, 204, 222):
        pintar(P([(95, y), (163, y), (164, y + 7), (94, y + 7)]), raya, "rayas", redondez=0.2)
    pintar(P([(92, 122), (102, 128), (86, 192), (76, 232), (63, 228), (72, 182), (78, 140)]), sueter, "manga_i", redondez=0.45)
    pintar(P([(164, 122), (154, 128), (170, 192), (176, 230), (189, 226), (182, 178), (178, 140)]), sueter, "manga_d", redondez=0.45)
    pintar(E(69, 238, 8, 11), piel, "mano_i")
    pintar(E(183, 236, 8, 11), piel, "mano_d", direccion=0.1)
    pintar(P([(92, 246), (166, 246), (166, 256), (92, 256)]), cinta, "faja", redondez=0.2)
    pintar(P([(119, 96), (139, 96), (140, 122), (118, 122)]), piel, "cuello", redondez=0.2)
    pintar(P([(112, 116), (146, 116), (130, 150)]), panuelo, "panuelo", redondez=0.4)
    pintar(E(129, 140, 4.0, 4.0), metal, "broche", brillo=0.3)
    pintar(E(129, 76, 26, 30), piel, "cara", redondez=0.3, brillo=0.07)
    pintar(P([(104, 70), (108, 52), (128, 46), (150, 52), (155, 70), (156, 88), (150, 84), (146, 64), (130, 58), (112, 64), (108, 86), (102, 88)]),
           pelo, "pelo", redondez=0.45, brillo=0.08)
    for x in (119, 140):
        pintar(E(x, 78, 5.2, 3.2), (240, 236, 232), "ojos", redondez=0.1)
        pintar(E(x + 0.6, 78, 2.6, 2.8), (50, 96, 130), "iris", redondez=0.2)
        pintar(P([(x - 7, 70), (x + 6, 70), (x + 6, 73), (x - 7, 73)]), (130, 96, 52), "cejas")
    pintar(P([(128, 80), (132, 92), (126, 92)]), (200, 150, 120), "nariz", redondez=0.2)
    pintar(P([(121, 99), (138, 99), (134, 102), (124, 102)]), (160, 82, 78), "boca", redondez=0.2)
    pintar(P([(104, 36), (152, 36), (156, 54), (100, 54)]), gorra, "gorra", redondez=0.4, brillo=0.05)
    pintar(P([(100, 50), (156, 50), (157, 58), (99, 58)]), cinta, "cinta", redondez=0.2)
    rng = np.random.default_rng(11)
    from scipy import ndimage as ndi
    grano = ndi.gaussian_filter(rng.standard_normal((H, W)), 1.1) * 11.0
    img = np.clip(img + grano[..., None], 0, 255)
    chica = np.asarray(Image.fromarray(img.astype(np.uint8)).resize((w, h), Image.LANCZOS))
    C = Lienzo(w, h)
    C.px = chica.copy()
    C.capa = capa[::E2, ::E2].copy()
    C.partes = partes
    return C


ORIGINALES = {"pixel_exploradora": pixel_exploradora, "pixel_guardia": pixel_guardia, "pintado_viajera": pintado_viajera,
              "pintado_marinero": pintado_marinero}


def generar(carpeta) -> list:
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    out = []
    for nombre, f in ORIGINALES.items():
        c = f()
        p = carpeta / f"{nombre}.png"
        guardar(c, p)
        out.append(p)
    return out


if __name__ == "__main__":
    for p in generar(sys.argv[1] if len(sys.argv) > 1 else "originales"):
        print(p)
