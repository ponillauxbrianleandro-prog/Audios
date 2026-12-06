#!/usr/bin/env python3
"""Identidad visual del canal (v5): «marco de diario».

Todo sale del libro de verdad (fotos en assets/ref): tapa burdeos/púrpura-marrón con esquineros dorados, hojas crema,
contraportada gris-verdosa (de ahí el papel rasgado de las transiciones) y letra manuscrita.

Los cuadros son float32 RGB en [0,1], (H, W, 3). Todo escala con k = H/720.

  marco_diario(img, t)                  borde de tapa + viñeta de papel + esquineros dorados + grano (se pone sobre cada cuadro)
  papel_rasgado(a, b, p, seed)          transición: una tira de papel gris-verde se rasga y revela `b` (p: 0 → 1)
  pasar_pagina(a, b, p)                 transición: la hoja se pliega desde la derecha y deja ver `b`
  pestana_capitulo(img, t, dur, n, txt) pestaña de capítulo que baja del borde superior, se queda y se va
  rotulo_manuscrito(img, txt, ...)      texto a mano que «se escribe» de izquierda a derecha
"""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from util import fbm

AQUI = Path(__file__).resolve().parent
FUENTE = AQUI / "fuentes" / "Caveat.ttf"

# ------------------------------------------------------------------ paleta del libro (medida en las fotos de assets/ref)
def _c(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)


CREMA = _c("#e8dcc0")        # hojas
CREMA_OSC = _c("#c9b98f")    # hojas en sombra
BURDEOS = _c("#4b2123")      # tapa (oscuro): burdeos de la portada
PURPURA = _c("#6d3a35")      # tapa (claro) / púrpura-marrón
ORO = _c("#c0b45a")          # esquineros
ORO_OSC = _c("#806f4a")
OCRE = _c("#9d923e")
GRIS_VERDE = _c("#9ba6a2")   # contraportada
GRIS_VERDE_OSC = _c("#728a93")
OLIVA = _c("#8e8636")        # mano/tira de papel oliva-dorada del libro (sin grises)
OLIVA_OSC = _c("#5c5326")
TINTA = _c("#2b1f1c")

_CACHE = {}


def _k(H):
    return H / 720.0


def _fbm(shape, beta, seed):
    key = ("fbm", shape, beta, seed)
    if key not in _CACHE:
        _CACHE[key] = fbm(shape, beta=beta, seed=seed)
    return _CACHE[key]


def _fuente(px):
    return ImageFont.truetype(str(FUENTE), max(8, int(px)))


# =================================================================== marco de diario
def _esquinero(size):
    """Placa de latón triangular de esquina (arriba-izquierda) como las de la tapa: hipotenusa algo cóncava y un remache."""
    s = size * 4
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    u, v = xx / s, yy / s
    f = np.clip(u, 0, 1) ** 0.72 + np.clip(v, 0, 1) ** 0.72              # ≤ 1 dentro de la placa
    m = (f <= 1.0).astype(np.float32)
    prof = np.clip((1.0 - f) / 0.16, 0, 1)                                 # 0 en el canto → 1 adentro (bisel)
    luz = 0.5 + 0.5 * np.cos((u * 1.2 + v * 0.8) * 3.0 - 0.3)              # brillo metálico en diagonal
    rasp = _fbm((s, s), 1.6, 61)[..., None]
    claro, oscuro = np.array([0.74, 0.62, 0.27], np.float32), np.array([0.30, 0.21, 0.09], np.float32)
    col = oscuro * (1 - luz[..., None]) + claro * luz[..., None]
    col = col * (0.80 + 0.34 * rasp) * (0.40 + 0.60 * prof[..., None] ** 0.8)   # rayones y canto oscuro
    base = np.clip(col, 0, 1)
    img = np.dstack([base, m]).astype(np.float32)
    rgb8 = (img[..., :3] * 255).astype(np.uint8).copy()
    c = (int(s * 0.25), int(s * 0.25))
    rr = int(s * 0.070)
    cv2.circle(rgb8, (c[0] + 4, c[1] + 5), rr, (22, 16, 12), -1, cv2.LINE_AA)           # hueco/sombra del remache
    cv2.circle(rgb8, c, rr, (120, 82, 44), -1, cv2.LINE_AA)                              # remache (latón oscuro)
    cv2.circle(rgb8, (c[0] - 3, c[1] - 3), int(rr * 0.55), (232, 200, 120), -1, cv2.LINE_AA)
    out = np.dstack([rgb8.astype(np.float32) / 255, cv2.GaussianBlur(m, (0, 0), 1.2)])
    return cv2.resize(out, (size, size), interpolation=cv2.INTER_AREA)


def _marco(W, H):
    """(rgb, alpha) del marco completo, premultiplicado para `img*(1-a)+rgb`."""
    key = ("marco", W, H)
    if key in _CACHE:
        return _CACHE[key]
    k = _k(H)
    b = int(round(0.030 * H))                                   # grosor de la tapa
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.minimum.reduce([xx, yy, W - 1 - xx, H - 1 - yy])      # distancia al borde
    tapa = np.clip((b - d) / 1.5 + 0.5, 0, 1)                    # 1 en la tapa
    # cuero: textura y gradiente burdeos → púrpura-marrón
    n = _fbm((H, W), 2.6, 11)
    n2 = _fbm((H, W), 1.0, 12)
    t = np.clip(d / max(b, 1), 0, 1)
    cuero = BURDEOS[None, None] * (0.75 + 0.5 * n[..., None] * 0.6) + PURPURA[None, None] * (0.35 * n2[..., None] ** 2 + 0.25 * (1 - t[..., None]))
    cuero = cuero * (0.82 + 0.28 * (1 - t)[..., None])           # más claro hacia el interior (bisel)
    # hilo dorado fino en el canto interior
    hilo = np.exp(-((d - (b - 2.2 * k)) / (0.9 * k)) ** 2)
    cuero = cuero * (1 - hilo[..., None] * 0.85) + ORO[None, None] * hilo[..., None] * 0.85
    # sombra proyectada hacia el interior (la tapa «cae» sobre la hoja)
    sombra = np.clip(1 - (d - b) / (0.045 * H), 0, 1) ** 2 * (d >= b) * 0.34
    # viñeta de hoja: crema envejecida en los bordes, translúcida
    vig = np.clip(1 - (d - b) / (0.10 * H), 0, 1) ** 2.2 * (d >= b) * 0.16
    rgb = np.zeros((H, W, 3), np.float32)
    a = np.zeros((H, W), np.float32)
    rgb += cuero * tapa[..., None]
    a = np.maximum(a, tapa)
    sh = sombra * (1 - tapa)
    rgb += (TINTA[None, None] * 0.55) * sh[..., None]
    a = np.maximum(a, sh)
    vg = vig * (1 - tapa)
    rgb += (CREMA_OSC[None, None] * 0.9) * vg[..., None]
    a = np.maximum(a, vg)
    # esquineros dorados
    es = int(round(0.135 * H))
    E = _esquinero(es)
    for (flipx, flipy, x0, y0) in ((False, False, 0, 0), (True, False, W - es, 0), (False, True, 0, H - es), (True, True, W - es, H - es)):
        e = E
        if flipx:
            e = e[:, ::-1]
        if flipy:
            e = e[::-1]
        ea = e[..., 3]
        sl = (slice(y0, y0 + es), slice(x0, x0 + es))
        sdx, sdy = (-1 if flipx else 1), (-1 if flipy else 1)
        sh_a = cv2.GaussianBlur(np.roll(np.roll(ea, int(4 * k) * sdy, 0), int(4 * k) * sdx, 1), (0, 0), 3 * k) * 0.5
        rgb[sl] = rgb[sl] * (1 - sh_a[..., None] * (1 - ea[..., None])) + (TINTA * 0.4) * sh_a[..., None] * (1 - ea[..., None])
        a[sl] = np.maximum(a[sl], sh_a * (1 - ea))
        rgb[sl] = rgb[sl] * (1 - ea[..., None]) + e[..., :3] * ea[..., None]
        a[sl] = np.maximum(a[sl] * (1 - ea), 0) + ea
    # parches de papel gris-verdoso rasgado sobre la tapa (como en la portada real): borde derecho y esquina inferior derecha
    for (cx, cy, rx, ry, sd) in ((W - b * 0.5, H * 0.34, b * 1.9, H * 0.075, 3), (W * 0.80, H - b * 0.5, W * 0.045, b * 1.9, 4)):
        ang = np.arctan2((yy - cy) / ry, (xx - cx) / rx)
        rad = np.hypot((xx - cx) / rx, (yy - cy) / ry)
        r = np.random.default_rng(sd)
        ruido = np.interp(ang, np.linspace(-np.pi, np.pi, 24), r.uniform(0.62, 1.0, 24))
        ruido = ruido * (0.92 + 0.16 * (_fbm((H, W), 2.0, 70 + sd) - 0.5))
        pm = np.clip((ruido - rad) / 0.05 + 0.5, 0, 1) * (d < b + 0.012 * H)
        fibra = np.exp(-(((ruido - rad) / 0.05) ** 2))
        n = _fbm((H, W), 2.0, 80 + sd)[..., None]
        pc = OLIVA[None, None] * (0.78 + 0.3 * n)
        pc = pc * (1 - fibra[..., None] * 0.5) + CREMA[None, None] * fibra[..., None] * 0.5
        rgb = rgb * (1 - pm[..., None]) + pc * pm[..., None]
        a = np.maximum(a, pm)
    a = np.clip(a, 0, 1)
    _CACHE[key] = (rgb.astype(np.float32), a.astype(np.float32))
    return _CACHE[key]


def _grano(W, H, t):
    """Grano de papel: fijo (fibras) + parpadeo muy leve de película (3 variantes que se alternan a 8 Hz)."""
    key = ("grano", W, H, int(t * 8) % 3)
    if key not in _CACHE:
        f = _fbm((H, W), 0.7, 21 + int(t * 8) % 3) - 0.5
        _CACHE[key] = f.astype(np.float32)
    return _CACHE[key]


def marco_diario(img, t=0.0, fuerza=1.0):
    H, W = img.shape[:2]
    rgb, a = _marco(W, H)
    a = a[..., None] * fuerza
    out = img * (1 - a) + rgb * a
    # fibras de papel muy suaves sobre todo el cuadro (identidad: se siente papel, no pantalla)
    g = _grano(W, H, t)
    out = out * (1 + g[..., None] * 0.035)
    return np.clip(out, 0, 1)


# =================================================================== papel rasgado (transición)
def _borde_rasgado(n, k, seed, amp=22.0):
    """Perfil dentado 1D de longitud n (px) con detalle fino y grueso."""
    r = np.random.default_rng(seed)
    p = np.zeros(n, np.float32)
    for esc, a in ((n / 5, 1.0), (n / 14, 0.55), (n / 40, 0.30), (n / 120, 0.14)):
        m = max(3, int(n / esc) + 2)
        v = r.normal(0, 1, m)
        p += a * np.interp(np.arange(n), np.linspace(0, n - 1, m), v).astype(np.float32)
    return p / np.abs(p).max() * amp * k


def papel_rasgado(a, b, p, seed=1, vertical=False):
    """Revela `b` sobre `a` rasgando una tira de papel oliva con fibra crema (colores del libro, sin gris). p en [0,1]."""
    H, W = a.shape[:2]
    if vertical:
        return np.ascontiguousarray(np.rot90(papel_rasgado(np.rot90(a, -1), np.rot90(b, -1), p, seed), 1))
    k = _k(H)
    p = float(np.clip(p, 0, 1))
    ease = p * p * (3 - 2 * p)
    ancho = 0.075 * W                                                    # ancho de la tira de papel
    x0 = -ancho * 1.6 + ease * (W + ancho * 3.2)                         # borde que avanza
    prof1 = _borde_rasgado(H, k, seed, 26)
    prof2 = _borde_rasgado(H, k, seed + 77, 20)
    xs = np.arange(W, dtype=np.float32)[None, :]
    e1 = (x0 + prof1)[:, None]                                          # borde de ataque (donde está `b`)
    e2 = (x0 - ancho + prof2)[:, None]                                  # borde de cola de la tira
    # a la izquierda de e2: ya se ve b; entre e2 y e1: tira de papel; a la derecha de e1: todavía a (invertimos sentido)
    mask_b = np.clip((e2 - xs) / 1.2 + 0.5, 0, 1)
    tira = np.clip((e1 - xs) / 1.2 + 0.5, 0, 1) * (1 - mask_b)
    out = a * (1 - mask_b[..., None]) + b * mask_b[..., None]
    # textura de la tira: papel oliva con fibras y manchas
    n = _fbm((H, W), 2.2, 31)[..., None]
    n2 = _fbm((H, W), 0.9, 32)[..., None]
    papel = OLIVA[None, None] * (0.80 + 0.35 * n) * (0.94 + 0.12 * n2)
    # borde blanco fibroso (el papel rasgado deja la fibra clara)
    dist1 = np.abs((e1 - xs))
    dist2 = np.abs((e2 - xs))
    fib = np.exp(-(np.minimum(dist1, dist2) / (2.8 * k + 1e-3 + 2.5 * k * n2[..., 0])) ** 2)[..., None]
    papel = papel * (1 - fib * 0.8) + CREMA[None, None] * fib * 0.8
    # sombra de la tira sobre lo que queda debajo
    sombra_a = np.exp(-np.clip(xs - e1, 0, None) / (14 * k)) * (xs > e1) * 0.45
    sombra_b = np.exp(-np.clip(e2 - xs, 0, None) / (12 * k)) * (xs < e2) * 0.35
    out = out * (1 - (sombra_a + sombra_b)[..., None] * 0.7)
    out = out * (1 - tira[..., None]) + papel * tira[..., None]
    return np.clip(out, 0, 1)


# =================================================================== pasar la página
def pasar_pagina(a, b, p):
    """La hoja `a` se pliega desde el borde derecho hacia la izquierda y deja ver `b`. p en [0,1]."""
    H, W = a.shape[:2]
    k = _k(H)
    p = float(np.clip(p, 0, 1))
    ease = p * p * (3 - 2 * p)
    xf = W * (1 - ease)                                                   # línea del pliegue
    xs = np.arange(W, dtype=np.float32)[None, :] + np.zeros((H, 1), np.float32)
    # leve inclinación del pliegue para que no sea una vertical rígida
    xf_y = xf + (np.arange(H, dtype=np.float32)[:, None] - H / 2) * 0.06 * ease * (1 - ease) * 4
    x_ref = 2 * xf_y - xs                                                 # punto de `a` que cae en x al reflejar
    lado_a = xs < (2 * xf_y - W)                                          # izquierda: `a` sin tocar
    lado_rev = (xs >= (2 * xf_y - W)) & (xs < xf_y)                       # hoja doblada (se ve el reverso)
    out = b.copy()
    out = np.where(lado_a[..., None], a, out)
    # reverso del papel: crema con un fantasma tenue de la imagen de `a` reflejada
    mapx = np.clip(x_ref, 0, W - 1).astype(np.float32)
    mapy = (np.arange(H, dtype=np.float32)[:, None] + np.zeros((1, W), np.float32)).astype(np.float32)
    refl = cv2.remap(a, mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    n = _fbm((H, W), 2.2, 41)[..., None]
    reverso = CREMA[None, None] * (0.86 + 0.20 * n) * 0.82 + refl * 0.18
    # sombreado de cilindro: más oscuro cerca del pliegue, brillo suave junto al borde libre
    u = np.clip((xf_y - xs) / np.maximum(xf_y - (2 * xf_y - W), 1), 0, 1)[..., None]
    reverso = reverso * (0.70 + 0.30 * u ** 0.7) + 0.06 * np.exp(-((u - 0.92) / 0.06) ** 2)
    out = np.where(lado_rev[..., None], reverso, out)
    # sombra que la hoja proyecta sobre `b` y sobre `a`
    s1 = np.exp(-np.clip(xs - xf_y, 0, None) / (22 * k)) * (xs >= xf_y) * 0.40 * (ease > 0.01)
    s2 = np.exp(-np.clip((2 * xf_y - W) - xs, 0, None) / (10 * k)) * (xs < (2 * xf_y - W)) * 0.30
    out = out * (1 - (s1 + s2)[..., None])
    return np.clip(out, 0, 1)


# =================================================================== pestaña de capítulo y rótulos manuscritos
def _texto_alpha(txt, px, color, pad=0):
    f = _fuente(px)
    tmp = Image.new("L", (10, 10))
    l, t, r, b = ImageDraw.Draw(tmp).textbbox((0, 0), txt, font=f)
    im = Image.new("L", (r - l + 2 * pad + 4, b - t + 2 * pad + 4), 0)
    ImageDraw.Draw(im).text((pad + 2 - l, pad + 2 - t), txt, font=f, fill=255)
    return np.asarray(im, np.float32) / 255


def _pegar(img, rgb, alpha, x, y):
    H, W = img.shape[:2]
    h, w = alpha.shape
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0:
        return
    al = alpha[y0 - y:y1 - y, x0 - x:x1 - x][..., None]
    if rgb.ndim == 3:
        c = rgb[y0 - y:y1 - y, x0 - x:x1 - x]
    else:
        c = rgb[None, None]
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - al) + c * al


def pestana_capitulo(img, t, dur, numero, titulo, entrada=0.35, salida=0.30):
    """Pestaña de papel que cuelga del canto superior con «Capítulo n» y el título a mano. t desde 0 a dur."""
    H, W = img.shape[:2]
    k = _k(H)
    if t < 0 or t > dur:
        return img
    ent = np.clip(t / entrada, 0, 1)
    sal = np.clip((dur - t) / salida, 0, 1)
    pos = (1 - (1 - ent) ** 3) * (sal * sal * (3 - 2 * sal))              # 0 oculta → 1 visible
    f1, f2 = int(30 * k), int(46 * k)
    a1 = _texto_alpha(f"Capítulo {numero}", f1, TINTA)
    a2 = _texto_alpha(titulo, f2, TINTA)
    w = int(max(a1.shape[1], a2.shape[1]) + 70 * k)
    h = int(a1.shape[0] + a2.shape[0] + 40 * k)
    x = (W - w) // 2
    ytop = int(-h + (h + 0.030 * H + 2 * k) * pos)
    # hoja con borde irregular abajo (recortada con tijera) y sombra
    n = _fbm((h, w), 2.0, 51)[..., None]
    papel = CREMA[None, None] * (0.88 + 0.18 * n)
    al = np.ones((h, w), np.float32)
    perfil = _borde_rasgado(w, k, 5, 3.0)
    yy = np.arange(h, dtype=np.float32)[:, None]
    al = np.clip((h - 4 * k + perfil[None, :] - yy) / 1.2 + 0.5, 0, 1)
    sombra = cv2.GaussianBlur(al, (0, 0), 6 * k)
    _pegar(img, TINTA * 0.5, sombra * 0.55, x + int(3 * k), ytop + int(5 * k))
    _pegar(img, papel, al, x, ytop)
    # filetes dorados
    fil = np.zeros((h, w), np.float32)
    fil[int(h - 14 * k):int(h - 12 * k), int(18 * k):int(w - 18 * k)] = 1
    _pegar(img, ORO_OSC, fil * al, x, ytop)
    _pegar(img, PURPURA * 0.8, a1 * 0.9, x + (w - a1.shape[1]) // 2, ytop + int(0.030 * H + 8 * k))
    _pegar(img, TINTA, a2, x + (w - a2.shape[1]) // 2, ytop + int(0.030 * H + 8 * k) + a1.shape[0])
    return img


def rotulo_manuscrito(img, txt, x, y, px, t, dur_escritura=0.8, color=None, sombra=True, ancla="izq"):
    """Texto a mano que aparece de izquierda a derecha en `dur_escritura` s. (x, y) = esquina superior izquierda en px."""
    if t < 0:
        return img
    H, W = img.shape[:2]
    a = _texto_alpha(txt, px, TINTA)
    prog = np.clip(t / max(dur_escritura, 1e-3), 0, 1)
    cols = int(a.shape[1] * prog)
    if cols < 1:
        return img
    # borde de escritura suave (la «pluma» deja un frente tenue)
    rampa = np.clip((cols - np.arange(a.shape[1], dtype=np.float32)) / (0.04 * a.shape[1] + 2), 0, 1)
    a = a * rampa[None, :]
    if ancla == "centro":
        x = x - a.shape[1] // 2
    col = TINTA if color is None else np.asarray(color, np.float32)
    if sombra:
        _pegar(img, np.array([0, 0, 0], np.float32), cv2.GaussianBlur(a, (0, 0), 2.0) * 0.35, x + 2, y + 3)
    _pegar(img, col, a, x, y)
    return img


if __name__ == "__main__":                       # hoja de contacto para revisar a ojo
    import sys
    W, H = 1280, 720
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    A = np.dstack([0.2 + 0.5 * xx / W, 0.35 + 0.3 * yy / H, 0.25 + 0.2 * np.sin(xx / 90)]).astype(np.float32)
    B = np.dstack([0.55 + 0.2 * yy / H, 0.30 + 0.2 * xx / W, 0.15 + 0 * xx]).astype(np.float32)
    cuadros = [marco_diario(A, 0), marco_diario(papel_rasgado(A, B, 0.45), 0), marco_diario(pasar_pagina(A, B, 0.5), 0)]
    c = marco_diario(A.copy(), 0)
    c = pestana_capitulo(c, 1.0, 3.0, 2, "El Karoo, hace 252 millones de años")
    c = rotulo_manuscrito(c, "Vetusodon elikhulu", 110, 560, 54, 0.6, 0.9)
    cuadros.append(c)
    fila = np.vstack([np.hstack(cuadros[:2]), np.hstack(cuadros[2:])])
    out = sys.argv[1] if len(sys.argv) > 1 else "identidad_test.png"
    cv2.imwrite(out, cv2.cvtColor((np.clip(fila, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2BGR))
    print("ok", out)
