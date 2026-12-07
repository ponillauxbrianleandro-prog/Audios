#!/usr/bin/env python3
"""Texturas del libro REAL del autor (sus fotos en assets/ref/) convertidas en mapas para la mascota de Blender.

Las fotos se usan como COLOR de las tapas (decisión del autor: «para darle mejores texturas y una forma más realista»). Cada tapa se endereza
(homografía desde las 4 esquinas de la cara, medidas a mano sobre la foto), se le quita el fondo (solo queda el cuadrilátero de la tapa) y la iluminación
de la foto (se estima el brillo de fondo SOLO sobre el cuero y se divide: así las sombras y reflejos de la cámara no quedan «pintados» en el modelo).
El relieve del cuero y del latón no sale de las fotos (son demasiado blandas): lo agrega el sombreador de Blender, con la máscara del latón de acá.

  python libro_fotos.py [carpeta_salida]        → portada_color.jpg, portada_metal.png, portada_alto.png, contra_color.jpg, contra_alto.png, canto_perfil.json
Entorno: .venv_render (numpy, opencv).
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[2]                              # raíz del repositorio
REF = RAIZ / "assets" / "ref"
SAL = RAIZ / "episodio-005-vetusodon" / "assets" / "mascota3d" / "tex"

# esquinas de la cara de cada tapa (TL, TR, BR, BL) en píxeles de la foto original; verificadas dibujando el polígono sobre la foto
QUAD_PORTADA = [[182, 362], [706, 337], [818, 1303], [96, 1312]]
QUAD_CONTRA = [[270, 522], [1805, 503], [1951, 3157], [311, 3168]]
W_TEX, H_TEX = 1100, 1700                           # relación 0,647 ≈ la del libro real (≈ 0,62 con el lomo)
# franja de papel de la foto lateral (canto largo del frente), medida sobre la foto
QUAD_CANTO = [[1867, 1345], [3150, 880], [3150, 975], [1867, 1441]]


def _endereza(im, quad, w, h):
    M = cv2.getPerspectiveTransform(np.array(quad, np.float32), np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32))
    return cv2.warpPerspective(im, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def _mascara_cuero(bgr):
    """Cuero rojo/burdeos o verde-musgo (no latón, no tinta negra): cualquier pixel de tinta de la tapa que NO sea el dorado brillante."""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h, s, v = [hsv[..., i].astype(np.float32) for i in range(3)]
    dorado = (h > 18) & (h < 45) & (s > 90) & (v > 120)
    negro = v < 45
    return (~dorado & ~negro).astype(np.float32)


def _gauss_norm(img, mask, sigma):
    """Convolución normalizada: promedio local de `img` solo donde mask = 1 (rellena huecos por difusión)."""
    num = cv2.GaussianBlur(img * mask[..., None], (0, 0), sigma)
    if num.ndim == 2:                                  # OpenCV quita el eje de canal cuando es uno solo
        num = num[..., None]
    den = cv2.GaussianBlur(mask, (0, 0), sigma)[..., None]
    return num / np.maximum(den, 1e-4)


def quitar_iluminacion(bgr, sigma=90):
    f = bgr.astype(np.float32) / 255.0
    m = _mascara_cuero(bgr)
    # solo se corrige el brillo (cociente de luminancia), no el color: así no se destiñe el burdeos
    lum = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)[..., None]
    L = _gauss_norm(lum, m, sigma)
    L = L / np.mean(L)
    out = f / np.clip(L, 0.55, 1.6)
    return np.clip(out, 0, 1), m


def mascara_laton(bgr):
    """0..1: dorado (esquineros y mano). Borde suave."""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h, s, v = [hsv[..., i].astype(np.float32) for i in range(3)]
    m = ((h > 15) & (h < 41) & (s > 70) & (v > 60)).astype(np.float32)          # umbrales laxos: el dorado de la mano tiene zonas en sombra
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((21, 21), np.uint8))        # cierra los huecos (la tinta del «3» y los rayones quedan DENTRO de la chapa)
    n, lab, st, _ = cv2.connectedComponentsWithStats((m > 0.5).astype(np.uint8), connectivity=8)
    grande = np.zeros_like(m)
    for k in range(1, n):
        if st[k, cv2.CC_STAT_AREA] > 1500:                                       # descarta motas sueltas del cuero
            grande[lab == k] = 1.0
    return cv2.GaussianBlur(grande, (0, 0), 1.2)


def altura(bgr):
    """Mapa de altura de relieve (0..1): paso alto de la luminancia = arrugas, rayones y bordes de chapa de la foto."""
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    alto = g - cv2.GaussianBlur(g, (0, 0), 6)
    return np.clip(0.5 + alto * 2.2, 0, 1)


def perfil_canto():
    """Color medio del canto de papel de arriba a abajo (RGB 0..255), de la foto lateral, para tintar las hojas."""
    banda = _endereza(cv2.imread(str(REF / "libro-hojas-lateral.jpg")), QUAD_CANTO, 1366, 96)
    p = banda.astype(np.float32).mean(axis=1)[:, ::-1]               # BGR→RGB
    p = cv2.GaussianBlur(p, (1, 9), 0).reshape(-1, 3)
    return [[int(round(c)) for c in v] for v in p[::6]]


def preparar(salida=SAL):
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    por = _endereza(cv2.imread(str(REF / "libro-portada.jpg")), QUAD_PORTADA, W_TEX, H_TEX)
    con = _endereza(cv2.imread(str(REF / "libro-contraportada.jpg")), QUAD_CONTRA, W_TEX, H_TEX)
    col_p, _ = quitar_iluminacion(por)
    col_c, _ = quitar_iluminacion(con)
    cv2.imwrite(str(salida / "portada_color.jpg"), (col_p * 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 93])
    cv2.imwrite(str(salida / "contra_color.jpg"), (col_c * 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 93])
    cv2.imwrite(str(salida / "portada_metal.png"), (mascara_laton(por) * 255).astype(np.uint8))
    cv2.imwrite(str(salida / "portada_alto.png"), (altura(por) * 255).astype(np.uint8))
    cv2.imwrite(str(salida / "contra_alto.png"), (altura(con) * 255).astype(np.uint8))
    (salida / "canto_perfil.json").write_text(json.dumps(perfil_canto()))
    print("texturas en", salida)
    return salida


if __name__ == "__main__":
    preparar(sys.argv[1] if len(sys.argv) > 1 else SAL)
