#!/usr/bin/env python3
"""Color script v3 (ronda 2) sobre la v2 — «composición»: 1 a 3 colores guía por escena, luz blanca teñida, cielo y aire del color guía, materia que conserva su color.

Pedido del autor (ronda 2): «¿Qué significa la composición? 1, 2 o hasta 3 colores que representan una escena. Dependiendo del ambiente, del clima y del momento del día esos colores
pueden cambiar: los verdes se notan mucho más porque el propio cielo se empieza a ver más verde, aunque la luz siga siendo blanca (luz blanca verdosa); los árboles siguen
manteniendo sus troncos y demás, pero ligeramente coloridos con el color verde.» Qué cambia en `grade` (para paisajes y gags; las láminas/libro siguen con el método v2):
  · FUERZA 0,90 → 0,52: la paleta ya no pisa el color propio de troncos, pelaje, suelo y plantas: lo tiñe (la luminancia sigue siendo la de la rampa: la forma la da el valor).
  · CIELO Y ATMÓSFERA (mapa suave: zona alta + poca textura + no follaje + brillante) toman la paleta con fuerza 1 y ×1,25 de croma: bosque ⇒ cielo verdoso, otoño ⇒ cielo ámbar.
  · VELO del color guía (matiz medio de la rampa dominante): una fracción `kv` (por hora del día/clima, tabla V3) de la distancia de cada píxel al color guía; mayor al amanecer, al
    atardecer y de noche, menor al mediodía.
  · ALTAS LUCES = BLANCO TEÑIDO: desde y = 0,78 el croma baja a `cw` (≈ 0,012–0,040) en el matiz de la luz (rampa B alta) y L sube hasta 0,985: luz blanca verdosa, cálida o azulada,
    nunca un blanco neutro. Sigue prohibido el gris muerto (croma ≥ 0,012 en todas partes) y el negro puro.

Color script v2 — reemplaza el tritono de un solo matiz de `gradiente.py`.

Lo que pidió el autor, hecho método:
  · «El color más abundante de la escena es el color más abundante de la imagen de referencia; el segundo es el color de las hojas / de la luz;
    el último es el amarillo (pelaje más claro, ojos). No existe gris, no existe blanco, no existe negro.»
  · Cada paleta (verde, ámbar, ocre, violeta, rojo, azul, ceniza, libro) son TRES RAMPAS de color (sombra → luz) medidas con K-means en OKLab sobre las
    imágenes de referencia del autor (assets/ref_local/*.jpg; ver `paleta_refs` en HERRAMIENTAS.md):
        A = dominante (suelo, troncos, sombras, cielo)           B = hojas / luz (follaje iluminado, rayos, bordes de luz)         C = amarillo (pelaje claro, ojos, destellos)
    El matiz CAMBIA con la luminancia, como en las referencias (el bosque verde va de verde-azulado en la sombra a verde-limón en la luz; el
    otoño, de rojo oscuro a naranja y amarillo; el bosque rojo, de burdeos a coral).
  · Qué píxel usa qué rampa lo decide el color de origen que dibuja el motor (follaje verde → B; cosas cálidas y claras → C; el resto → A),
    así aparece COMPOSICIÓN y no un solo matiz.
  · Pisos: la sombra nunca baja de L 0,14 con croma ≥ 0,04 (burdeos, ciruela o verde-noche saturados, jamás negro) y la luz nunca pasa de L 0,95
    con croma ≥ 0,035 (crema, rosa o amarillo pálido, jamás blanco). Croma mínimo global 0,03: ningún píxel es gris.
  · El «libro» (escenas 01-03, opening y final) usa los colores del libro de Gravity Falls: burdeos de la tapa, oliva-dorado de la mano, crema de las hojas.

  grade(img, paleta, luz, clima, t, fuerza, norm)   img float32 RGB [0,1] (H,W,3) → float32 RGB [0,1]
  norma(img)                                       (lo, hi) de L OKLab del cuadro (se fija una vez por plano)
  analizar(img)                                    estadísticas para el validador (fracción gris, matiz dominante, roles, mín/máx de luminancia)
"""
import cv2
import numpy as np

FUERZA = 0.52          # v3: cuánto manda la paleta frente al color propio en paisajes (v2: 0,90). Cielo y atmósfera siempre 1,0. Las láminas y el libro pasan fuerza ≥ 0,8 → método v2

# ---------------------------------------------------------------- OKLab
_M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]], np.float32)
_M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]], np.float32)
_M1I, _M2I = np.linalg.inv(_M1).astype(np.float32), np.linalg.inv(_M2).astype(np.float32)


def _s2l(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _l2s(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055)


def a_oklab(rgb):
    lin = _s2l(np.clip(rgb, 0, 1).astype(np.float32))
    return np.cbrt(lin @ _M1.T) @ _M2.T


def de_oklab(lab, mapear_gama=True):
    """OKLab → sRGB; si algo queda fuera de gama se baja el croma (no se recorta el color: se desatura apenas)."""
    lab = lab.astype(np.float32)
    for _ in range(5 if mapear_gama else 1):
        rgb = (lab @ _M2I.T) ** 3 @ _M1I.T
        if not mapear_gama:
            break
        fuera = ((rgb < -0.002) | (rgb > 1.002)).any(-1)
        if not fuera.any():
            break
        lab = np.where(fuera[..., None], np.concatenate([lab[..., :1], lab[..., 1:] * 0.88], -1), lab)
    return np.clip(_l2s(np.clip(rgb, 0, 1)), 0, 1).astype(np.float32)


def lch(L, C, h):
    h = np.radians(h)
    return (L, C * np.cos(h), C * np.sin(h))


# ---------------------------------------------------------------- paletas: 3 rampas (L, C, h°) de sombra a luz
# Medidas con K-means (7 grupos, OKLab) sobre las referencias del autor y afinadas a mano; ver docstring.
PALETAS = {
    # bosque verde con arco: verde-azulado profundo → verde medio → verde-limón en la luz
    "verde": dict(
        A=[(0.17, 0.045, 190), (0.27, 0.050, 178), (0.40, 0.060, 160), (0.54, 0.072, 148), (0.68, 0.090, 138), (0.80, 0.108, 128)],
        B=[(0.30, 0.070, 160), (0.52, 0.110, 140), (0.72, 0.135, 126), (0.88, 0.125, 114)],
        C=[(0.50, 0.110, 92), (0.72, 0.150, 94), (0.88, 0.150, 97), (0.95, 0.080, 100)]),
    # bosque otoñal con bote: rojo oscuro → naranja → ámbar → amarillo-crema
    "ambar": dict(
        A=[(0.20, 0.060, 24), (0.30, 0.075, 26), (0.42, 0.105, 36), (0.54, 0.138, 44), (0.66, 0.126, 62), (0.76, 0.140, 74)],
        B=[(0.46, 0.120, 58), (0.62, 0.140, 68), (0.76, 0.150, 78), (0.88, 0.150, 92)],
        C=[(0.60, 0.140, 86), (0.80, 0.160, 92), (0.94, 0.085, 99)]),
    # entre otoño y bosque: tierra ocre, oliva y dorado
    "ocre": dict(
        A=[(0.20, 0.050, 30), (0.34, 0.075, 40), (0.48, 0.100, 52), (0.62, 0.115, 64), (0.76, 0.115, 76)],
        B=[(0.34, 0.060, 112), (0.52, 0.088, 104), (0.72, 0.118, 96), (0.86, 0.120, 92)],
        C=[(0.56, 0.130, 86), (0.78, 0.155, 91), (0.94, 0.085, 98)]),
    # cerezos junto al agua: ciruela → rosa → rosa pálido y verde-menta pálido en la luz
    "violeta": dict(
        A=[(0.19, 0.064, 357), (0.32, 0.103, 358), (0.47, 0.117, 352), (0.62, 0.100, 353), (0.74, 0.070, 350), (0.84, 0.045, 355)],
        B=[(0.62, 0.060, 330), (0.80, 0.050, 150), (0.92, 0.055, 138)],
        C=[(0.60, 0.120, 80), (0.82, 0.140, 92), (0.94, 0.085, 98)]),
    # bosque rojo: burdeos profundo → rojo → coral
    "rojo": dict(
        A=[(0.17, 0.045, 22), (0.25, 0.062, 21), (0.32, 0.081, 20), (0.38, 0.104, 21), (0.45, 0.131, 23), (0.54, 0.142, 21), (0.66, 0.126, 19)],
        B=[(0.44, 0.120, 30), (0.62, 0.135, 36), (0.76, 0.130, 48)],
        C=[(0.58, 0.140, 70), (0.80, 0.150, 86), (0.94, 0.085, 96)]),
    # noche azul con meteoros: azul marino → cobalto → azur; los meteoros y la luna son el amarillo
    "azul": dict(
        A=[(0.18, 0.050, 278), (0.24, 0.065, 274), (0.31, 0.088, 268), (0.39, 0.115, 266), (0.47, 0.135, 263), (0.56, 0.150, 258), (0.68, 0.140, 252)],
        B=[(0.46, 0.110, 238), (0.64, 0.140, 252), (0.80, 0.100, 228)],
        C=[(0.68, 0.140, 92), (0.86, 0.160, 98), (0.95, 0.085, 100)]),
    # ceniza/extinción: nada de gris; burdeos y rojo-brasa con luz ámbar
    "ceniza": dict(
        A=[(0.15, 0.050, 14), (0.23, 0.070, 16), (0.32, 0.092, 18), (0.42, 0.118, 22), (0.52, 0.130, 24)],
        B=[(0.40, 0.120, 30), (0.58, 0.150, 40), (0.72, 0.150, 58)],
        C=[(0.60, 0.140, 70), (0.82, 0.150, 85), (0.94, 0.085, 96)]),
    # libro de Gravity Falls: burdeos de la tapa · oliva-dorado de la mano · crema de las hojas
    "libro": dict(
        # A: burdeos de la tapa en la sombra y el medio tono; hacia la luz pasa a terracota y a la crema de las hojas (antes terminaba en rosa: cielo «chicle»)
        A=[(0.16, 0.060, 8), (0.24, 0.085, 10), (0.33, 0.115, 12), (0.42, 0.135, 14), (0.54, 0.125, 24), (0.68, 0.100, 52), (0.80, 0.085, 80), (0.90, 0.070, 90)],
        B=[(0.38, 0.080, 102), (0.56, 0.108, 98), (0.72, 0.125, 95), (0.82, 0.120, 93)],
        C=[(0.62, 0.075, 92), (0.78, 0.082, 90), (0.88, 0.078, 88), (0.95, 0.050, 90)]),
}

# luz → (L mín de salida, L máx de salida, contraste, exponente de la curva, desplazamiento de matiz hacia el cálido, factor de croma)
LUCES = {
    "blanca":      (0.17, 0.95, 1.00, 1.00, 0.0, 1.00),
    "dorada":      (0.16, 0.95, 1.05, 0.96, 6.0, 1.05),      # el libro iluminado
    "mañana":      (0.16, 0.95, 1.00, 0.98, 4.0, 1.00),
    "amanecer":    (0.15, 0.94, 1.03, 0.95, 8.0, 1.04),
    "mediodía":    (0.20, 0.96, 0.96, 0.92, -2.0, 0.95),
    "tarde":       (0.15, 0.94, 1.06, 0.98, 6.0, 1.06),
    "atardecer":   (0.14, 0.92, 1.12, 1.00, 10.0, 1.10),
    "contraluz":   (0.22, 0.96, 1.06, 0.94, 6.0, 1.02),      # sombras levantadas: a contraluz el suelo quedaba en ~31/255, una mancha muerta
    "sombra fría": (0.14, 0.84, 1.05, 1.05, -6.0, 0.95),
    "nublado":     (0.16, 0.86, 0.92, 1.00, 0.0, 0.85),
    "tormenta":    (0.13, 0.82, 1.25, 1.10, 0.0, 0.92),
    "noche":       (0.13, 0.78, 1.10, 1.10, -4.0, 0.98),
    "fuego":       (0.14, 0.92, 1.30, 1.00, 14.0, 1.15),
    "gris":        (0.14, 0.68, 0.95, 1.05, 0.0, 0.92),      # nombre heredado: ahora es «humo»: burdeos apagado, nunca gris
    "pálida":      (0.22, 0.96, 0.90, 0.92, 0.0, 0.80),
}
CROMA_MIN = 0.055
L_SOMBRA, L_LUZ = 0.24, 0.95
GANANCIA_CROMA = 1.15      # las rampas medidas salen apagadas en pantalla; esto las acerca al aspecto de las referencias


def _norm(s):
    return s.strip().lower().replace("→", ">")


def luz_clave(luz):
    l = _norm(luz).split(">")[0].strip()
    return l if l in LUCES else "blanca"


_RAMP = {}


def _rampa(paleta, luz, clima):
    """LUT (3 roles, 1024, 3) en OKLab para (paleta, luz, clima)."""
    key = (paleta, luz, clima)
    if key in _RAMP:
        return _RAMP[key]
    P = PALETAS.get(paleta, PALETAS["libro"])
    lmin, lmax, _c, _g, dh, ksat = LUCES[luz]
    k_clima = {"ceniza": 0.90, "nieve": 0.80, "lluvia": 0.90, "calor": 1.08}.get(clima, 1.0)
    x = np.linspace(0, 1, 1024, dtype=np.float32)
    out = np.zeros((3, 1024, 3), np.float32)
    for r, nombre in enumerate("ABC"):
        stops = np.array(P[nombre], np.float32)
        Ls, Cs, Hs = stops[:, 0], stops[:, 1], np.unwrap(np.radians(stops[:, 2]))
        # posición de cada parada = su luminancia normalizada (A y B recorren todo el rango; C solo la mitad clara)
        pos = (Ls - Ls[0]) / max(Ls[-1] - Ls[0], 1e-3)
        C = np.interp(x, pos, Cs) * ksat * k_clima * GANANCIA_CROMA
        H = np.interp(x, pos, Hs) + np.radians(dh)
        # la luminancia de salida es la misma para los tres roles (la forma la da el valor; la composición, el color de cada rol)
        Lout = np.clip(lmin + (lmax - lmin) * x, L_SOMBRA, L_LUZ)
        Lc = np.clip(lmin + (lmax - lmin) * x, L_SOMBRA, L_LUZ)
        C = C * (1 - 0.50 * _suave(Lc, 0.70, 0.95))                                      # las luces son pálidas (crema, rosa, menta), no neón
        C = np.maximum(C, CROMA_MIN + 0.030 * np.clip((0.34 - Lout) / 0.12, 0, 1))      # sombras y luces: croma mínimo (nada de negro/blanco/gris)
        out[r] = np.stack([Lout, C * np.cos(H), C * np.sin(H)], -1)
    _RAMP[key] = out
    return out


def _suave(x, a, b):
    u = np.clip((x - a) / max(b - a, 1e-6), 0, 1)
    return u * u * (3 - 2 * u)


def norma(img):
    """(lo, hi): percentiles 1 y 99 de L OKLab del cuadro; se fijan una vez por plano para que el degradé no parpadee."""
    L = a_oklab(img[::4, ::4])[..., 0]
    lo, hi = np.percentile(L, [1.0, 95.0])
    return float(lo), float(hi)


def roles(lab_src, y):
    """Pesos (wA, wB, wC) por píxel a partir del color de ORIGEN que dibuja el motor.
    B: follaje (matices verdes del motor) · C: cosas cálidas y claras (pelaje claro, destellos) · A: todo lo demás."""
    a, b = lab_src[..., 1], lab_src[..., 2]
    c = np.hypot(a, b)
    h = (np.degrees(np.arctan2(b, a)) + 360) % 360
    verde = _suave(h, 85, 115) * (1 - _suave(h, 175, 205)) * _suave(c, 0.018, 0.05)
    calido = (1 - _suave(h, 108, 130)) * _suave(h, 2, 22) * _suave(c, 0.008, 0.03)      # incluye el crema del papel (matiz ~90°, croma bajo)
    wC = calido * _suave(y, 0.52, 0.78) * (1 - verde)
    wB = verde * (1 - wC)
    wA = np.clip(1 - wB - wC, 0, 1)
    return wA, wB, wC


def _grade_numpy(img, paleta, luz="blanca", clima="ninguno", t=0.0, fuerza=FUERZA, norm=None):
    """Versión de referencia (numpy puro, ~1 s por cuadro 1080p). `grade` hace lo mismo con núcleo numba (~0,15 s)."""
    paleta, clima = _norm(paleta), _norm(clima)
    luz = luz_clave(luz)
    img = np.clip(img.astype(np.float32), 0, 1)
    lab = a_oklab(img)
    lo, hi = norm if norm is not None else norma(img)
    y = np.clip((lab[..., 0] - lo) / max(hi - lo, 0.30), 0, 1.6)
    # codo suave en los brillos: la norma se fija con el primer cuadro del plano, así que la bruma, el polvo o un tronco claro que aparecen después
    # superan `hi`; sin codo se pegan al techo (crema casi blanco, un resplandor quemado). Con el codo, nada pasa de ~0,94 de la rampa.
    y = np.where(y > 0.78, 0.78 + 0.16 * np.tanh((y - 0.78) / 0.16), y).astype(np.float32)
    lmin, lmax, contraste, gam, _dh, _k = LUCES[luz]
    y = np.clip(0.5 + (y - 0.5) * contraste, 0, 0.96)            # techo: ni con luces de mucho contraste se llega al blanco
    y = y * y * (3 - 2 * y) * 0.30 + y * 0.70
    y = y ** gam
    idx = np.clip((y * 1023).astype(np.int32), 0, 1023)
    R = _rampa(paleta, luz, clima)
    wA, wB, wC = roles(lab, y)
    sg = max(img.shape[1] / 128.0, 1.0)                  # los roles cambian por manchas (hojas, pelaje), no por píxel: sin «sal y pimienta»
    wA, wB, wC = (cv2.GaussianBlur(w, (0, 0), sg) for w in (wA, wB, wC))
    # mezcla suave de roles (el borde entre hojas y suelo no tiene escalones)
    q = np.stack([wA, wB, wC], 0)
    q = q / np.maximum(q.sum(0, keepdims=True), 1e-4)
    out = q[0, ..., None] * R[0][idx] + q[1, ..., None] * R[1][idx] + q[2, ..., None] * R[2][idx]
    # un poco del color de origen (materia: pelo, hojas) sin que reaparezca el matiz equivocado ni el gris
    mix = fuerza * out + (1 - fuerza) * np.concatenate([out[..., :1], lab[..., 1:]], -1)
    # piso de croma: ningún píxel puede ser gris
    cm = np.hypot(mix[..., 1], mix[..., 2])
    ref = out[..., 1:]
    ref_c = np.hypot(ref[..., 0], ref[..., 1]) + 1e-6
    escala = np.where(cm < CROMA_MIN, (CROMA_MIN / (cm + 1e-6)), 1.0)
    rescate = cm < 1e-4
    mix[..., 1:] = np.where(rescate[..., None], ref / ref_c[..., None] * CROMA_MIN, mix[..., 1:] * escala[..., None])
    mix[..., 0] = np.clip(mix[..., 0], L_SOMBRA, L_LUZ)
    return de_oklab(mix)


# ---------------------------------------------------------------- versión rápida (numba): mismo algoritmo, un solo paso por píxel
import math  # noqa: E402
import os  # noqa: E402
from numba import njit  # noqa: E402

_xs = np.linspace(0, 1, 4097, dtype=np.float64)
_LUT_S2L = _s2l(_xs).astype(np.float32)
_xl = np.linspace(0, 1, 16385, dtype=np.float64)
_LUT_L2S = _l2s(_xl).astype(np.float32)


@njit(cache=True, fastmath=True, inline="always")
def _lut(tab, x):
    n = tab.shape[0] - 1
    u = x * n
    if u < 0.0:
        u = 0.0
    if u > n - 1e-4:
        u = n - 1e-4
    i = int(u)
    f = u - i
    return tab[i] * (1.0 - f) + tab[i + 1] * f


@njit(cache=True, fastmath=True)
def _grade_k(img, q, R, s2l, l2s, m1, m2, m1i, m2i, lo, den, contraste, gam, fuerza, croma_min, l_sombra, l_luz):
    H, W, _ = img.shape
    out = np.empty((H, W, 3), np.float32)
    for yy in range(H):
        for xx in range(W):
            r = img[yy, xx, 0]
            g = img[yy, xx, 1]
            b = img[yy, xx, 2]
            r = min(max(r, 0.0), 1.0)
            g = min(max(g, 0.0), 1.0)
            b = min(max(b, 0.0), 1.0)
            r = _lut(s2l, r)
            g = _lut(s2l, g)
            b = _lut(s2l, b)
            l_ = (m1[0, 0] * r + m1[0, 1] * g + m1[0, 2] * b) ** (1.0 / 3.0)
            m_ = (m1[1, 0] * r + m1[1, 1] * g + m1[1, 2] * b) ** (1.0 / 3.0)
            s_ = (m1[2, 0] * r + m1[2, 1] * g + m1[2, 2] * b) ** (1.0 / 3.0)
            L = m2[0, 0] * l_ + m2[0, 1] * m_ + m2[0, 2] * s_
            A = m2[1, 0] * l_ + m2[1, 1] * m_ + m2[1, 2] * s_
            B = m2[2, 0] * l_ + m2[2, 1] * m_ + m2[2, 2] * s_
            y = (L - lo) / den
            y = min(max(y, 0.0), 1.6)
            if y > 0.78:
                y = 0.78 + 0.16 * math.tanh((y - 0.78) / 0.16)
            y = min(max(0.5 + (y - 0.5) * contraste, 0.0), 0.96)
            y = y * y * (3.0 - 2.0 * y) * 0.30 + y * 0.70
            y = y ** gam
            idx = int(y * 1023.0)
            idx = min(max(idx, 0), 1023)
            wa = q[yy, xx, 0]
            wb = q[yy, xx, 1]
            wc = q[yy, xx, 2]
            sw = wa + wb + wc
            if sw < 1e-4:
                sw = 1e-4
            wa /= sw
            wb /= sw
            wc /= sw
            oL = wa * R[0, idx, 0] + wb * R[1, idx, 0] + wc * R[2, idx, 0]
            oA = wa * R[0, idx, 1] + wb * R[1, idx, 1] + wc * R[2, idx, 1]
            oB = wa * R[0, idx, 2] + wb * R[1, idx, 2] + wc * R[2, idx, 2]
            mL = fuerza * oL + (1.0 - fuerza) * oL
            mA = fuerza * oA + (1.0 - fuerza) * A
            mB = fuerza * oB + (1.0 - fuerza) * B
            cm = math.sqrt(mA * mA + mB * mB)
            if cm < 1e-4:
                rc = math.sqrt(oA * oA + oB * oB) + 1e-6
                mA = oA / rc * croma_min
                mB = oB / rc * croma_min
            elif cm < croma_min:
                e = croma_min / (cm + 1e-6)
                mA *= e
                mB *= e
            mL = min(max(mL, l_sombra), l_luz)
            # OKLab → sRGB con mapeo de gama (baja el croma ×0,88 hasta 4 veces)
            rr = 0.0
            gg = 0.0
            bb = 0.0
            for k in range(5):
                l2 = mL + m2i[0, 1] * mA + m2i[0, 2] * mB
                m2_ = mL + m2i[1, 1] * mA + m2i[1, 2] * mB
                s2 = mL + m2i[2, 1] * mA + m2i[2, 2] * mB
                l3 = l2 * l2 * l2
                m3 = m2_ * m2_ * m2_
                s3 = s2 * s2 * s2
                rr = m1i[0, 0] * l3 + m1i[0, 1] * m3 + m1i[0, 2] * s3
                gg = m1i[1, 0] * l3 + m1i[1, 1] * m3 + m1i[1, 2] * s3
                bb = m1i[2, 0] * l3 + m1i[2, 1] * m3 + m1i[2, 2] * s3
                if (rr < -0.002 or rr > 1.002 or gg < -0.002 or gg > 1.002 or bb < -0.002 or bb > 1.002) and k < 4:
                    mA *= 0.88
                    mB *= 0.88
                else:
                    break
            out[yy, xx, 0] = _lut(l2s, min(max(rr, 0.0), 1.0))
            out[yy, xx, 1] = _lut(l2s, min(max(gg, 0.0), 1.0))
            out[yy, xx, 2] = _lut(l2s, min(max(bb, 0.0), 1.0))
    return out


# ---------------------------------------------------------------- v3: composición (colores guía, cielo, velo, blanco teñido)
# luz → (kv: velo del color guía, cw: croma del blanco teñido de las altas luces)
V3 = {
    "blanca": (0.12, 0.016), "dorada": (0.16, 0.026), "mañana": (0.14, 0.022), "amanecer": (0.22, 0.030), "mediodía": (0.10, 0.014), "tarde": (0.18, 0.026),
    "atardecer": (0.26, 0.034), "contraluz": (0.20, 0.026), "sombra fría": (0.20, 0.018), "nublado": (0.20, 0.016), "tormenta": (0.22, 0.018), "noche": (0.22, 0.020),
    "fuego": (0.28, 0.040), "gris": (0.20, 0.020), "pálida": (0.10, 0.012),
}
GANANCIA_CIELO = 1.25
CROMA_MIN_LUZ = 0.012      # en las altas luces el piso de croma baja a este valor (blanco teñido, nunca neutro)
L_LUZ_V3 = 0.985


def _guia(R, cw):
    """Color guía de la escena a partir de la rampa: (velo ab de croma 0,075 con el matiz medio de A) y (blanco teñido ab de croma cw con el matiz de la luz de B)."""
    a, b = float(R[0, 560, 1]), float(R[0, 560, 2])
    c = math.hypot(a, b) + 1e-6
    va, vb = a / c * 0.075, b / c * 0.075
    a2, b2 = float(R[1, 940, 1]), float(R[1, 940, 2])
    c2 = math.hypot(a2, b2) + 1e-6
    return va, vb, a2 / c2 * cw, b2 / c2 * cw


def mapa_cielo(chico, lab, lo, den, wB):
    """Cielo y atmósfera 0..1 (1/4 de resolución): zona alta del cuadro, poca textura local, no follaje y algo brillante; el aire liso (niebla, agua) del resto del cuadro cuenta menos."""
    H, W = lab.shape[:2]
    L = lab[..., 0].astype(np.float32)
    mu = cv2.GaussianBlur(L, (0, 0), 2.0)
    var = np.maximum(cv2.GaussianBlur(L * L, (0, 0), 2.0) - mu * mu, 0)
    tex = np.sqrt(var)
    liso = 1.0 - _suave(tex, 0.010, 0.045)
    v = np.clip(1.0 - (np.arange(H, dtype=np.float32)[:, None] / H) / 0.62, 0, 1) ** 0.7
    brillo = 0.5 + 0.5 * _suave(L, lo + 0.30 * den, lo + 0.75 * den)
    cielo = v * liso * brillo * (1 - wB)
    aire = 0.30 * liso * (1 - wB) * (1 - v)
    m = np.clip(np.maximum(cielo, aire), 0, 1)
    return cv2.GaussianBlur(m.astype(np.float32), (0, 0), max(W / 96.0, 1.0))


@njit(cache=True, fastmath=True)
def _grade_k3(img, q, fmap, smap, R, s2l, l2s, m1, m2, m1i, m2i, lo, den, contraste, gam, croma_min, l_sombra, va, vb, kv, ta, tb, g_cielo, cmin_luz, l_luz_v3):
    H, W, _ = img.shape
    out = np.empty((H, W, 3), np.float32)
    for yy in range(H):
        for xx in range(W):
            r = _lut(s2l, min(max(img[yy, xx, 0], 0.0), 1.0))
            g = _lut(s2l, min(max(img[yy, xx, 1], 0.0), 1.0))
            b = _lut(s2l, min(max(img[yy, xx, 2], 0.0), 1.0))
            l_ = (m1[0, 0] * r + m1[0, 1] * g + m1[0, 2] * b) ** (1.0 / 3.0)
            m_ = (m1[1, 0] * r + m1[1, 1] * g + m1[1, 2] * b) ** (1.0 / 3.0)
            s_ = (m1[2, 0] * r + m1[2, 1] * g + m1[2, 2] * b) ** (1.0 / 3.0)
            L = m2[0, 0] * l_ + m2[0, 1] * m_ + m2[0, 2] * s_
            A = m2[1, 0] * l_ + m2[1, 1] * m_ + m2[1, 2] * s_
            B = m2[2, 0] * l_ + m2[2, 1] * m_ + m2[2, 2] * s_
            y = (L - lo) / den
            y = min(max(y, 0.0), 1.6)
            if y > 0.78:
                y = 0.78 + 0.16 * math.tanh((y - 0.78) / 0.16)
            y = min(max(0.5 + (y - 0.5) * contraste, 0.0), 0.96)
            y = y * y * (3.0 - 2.0 * y) * 0.30 + y * 0.70
            y = y ** gam
            idx = min(max(int(y * 1023.0), 0), 1023)
            wa = q[yy, xx, 0]
            wb = q[yy, xx, 1]
            wc = q[yy, xx, 2]
            sw = max(wa + wb + wc, 1e-4)
            wa /= sw
            wb /= sw
            wc /= sw
            oL = wa * R[0, idx, 0] + wb * R[1, idx, 0] + wc * R[2, idx, 0]
            oA = wa * R[0, idx, 1] + wb * R[1, idx, 1] + wc * R[2, idx, 1]
            oB = wa * R[0, idx, 2] + wb * R[1, idx, 2] + wc * R[2, idx, 2]
            s = smap[yy, xx]
            f = fmap[yy, xx]
            oA *= 1.0 + (g_cielo - 1.0) * s                    # cielo y atmósfera: la paleta con algo más de croma
            oB *= 1.0 + (g_cielo - 1.0) * s
            mL = oL
            mA = f * oA + (1.0 - f) * A                         # la materia conserva su color (troncos, pelaje, suelo, plantas), solo teñido
            mB = f * oB + (1.0 - f) * B
            u = min(max((y - 0.78) / 0.17, 0.0), 1.0)
            hh = u * u * (3.0 - 2.0 * u)                        # 0 → 1 en las altas luces
            k = kv * (1.0 - hh)
            mA += k * (va - mA)                                 # velo del color guía (aire y luz teñidos)
            mB += k * (vb - mB)
            mA = mA * (1.0 - hh) + ta * hh                      # altas luces: blanco teñido
            mB = mB * (1.0 - hh) + tb * hh
            mL = mL + 0.035 * hh
            cmin = croma_min * (1.0 - hh) + cmin_luz * hh
            cm = math.sqrt(mA * mA + mB * mB)
            if cm < 1e-4:
                rc = math.sqrt(oA * oA + oB * oB) + 1e-6
                mA = oA / rc * cmin
                mB = oB / rc * cmin
            elif cm < cmin:
                e = cmin / (cm + 1e-6)
                mA *= e
                mB *= e
            mL = min(max(mL, l_sombra), l_luz_v3)
            rr = 0.0
            gg = 0.0
            bb = 0.0
            for kk in range(5):
                l2 = mL + m2i[0, 1] * mA + m2i[0, 2] * mB
                m2_ = mL + m2i[1, 1] * mA + m2i[1, 2] * mB
                s2 = mL + m2i[2, 1] * mA + m2i[2, 2] * mB
                l3 = l2 * l2 * l2
                m3 = m2_ * m2_ * m2_
                s3 = s2 * s2 * s2
                rr = m1i[0, 0] * l3 + m1i[0, 1] * m3 + m1i[0, 2] * s3
                gg = m1i[1, 0] * l3 + m1i[1, 1] * m3 + m1i[1, 2] * s3
                bb = m1i[2, 0] * l3 + m1i[2, 1] * m3 + m1i[2, 2] * s3
                if (rr < -0.002 or rr > 1.002 or gg < -0.002 or gg > 1.002 or bb < -0.002 or bb > 1.002) and kk < 4:
                    mA *= 0.88
                    mB *= 0.88
                else:
                    break
            out[yy, xx, 0] = _lut(l2s, min(max(rr, 0.0), 1.0))
            out[yy, xx, 1] = _lut(l2s, min(max(gg, 0.0), 1.0))
            out[yy, xx, 2] = _lut(l2s, min(max(bb, 0.0), 1.0))
    return out


def grade_v3(img, paleta, luz="blanca", clima="ninguno", t=0.0, fuerza=FUERZA, norm=None):
    paleta, clima = _norm(paleta), _norm(clima)
    luz = luz_clave(luz)
    img = np.ascontiguousarray(np.clip(img.astype(np.float32), 0, 1))
    H, W = img.shape[:2]
    lo, hi = norm if norm is not None else norma(img)
    den = max(hi - lo, 0.30)
    _lmin, _lmax, contraste, gam, _dh, _k = LUCES[luz]
    R = _rampa(paleta, luz, clima)
    f = max(1, W // 480)
    chico = cv2.resize(img, (W // f, H // f), interpolation=cv2.INTER_AREA)
    lab = a_oklab(chico)
    y = np.clip((lab[..., 0] - lo) / den, 0, 1.6)
    y = np.where(y > 0.78, 0.78 + 0.16 * np.tanh((y - 0.78) / 0.16), y).astype(np.float32)
    y = np.clip(0.5 + (y - 0.5) * contraste, 0, 0.96)
    y = y * y * (3 - 2 * y) * 0.30 + y * 0.70
    wA, wB, wC = roles(lab, y.astype(np.float32))
    sg = max(W / 128.0, 1.0) / f
    q = np.stack([cv2.GaussianBlur(w.astype(np.float32), (0, 0), sg) for w in (wA, wB, wC)], -1)
    # cielo/atmósfera: sobre el follaje CRUDO (sin desenfocar demasiado: aquí no hay que mezclar roles)
    s_chico = mapa_cielo(chico, lab, lo, den, np.clip(cv2.GaussianBlur(wB.astype(np.float32), (0, 0), 1.5), 0, 1))
    q = cv2.resize(q, (W, H), interpolation=cv2.INTER_LINEAR)
    smap = np.ascontiguousarray(cv2.resize(s_chico, (W, H), interpolation=cv2.INTER_LINEAR))
    fmap = np.ascontiguousarray((fuerza * (1 - smap) + 1.0 * smap).astype(np.float32))
    kv, cw = V3.get(luz, V3["blanca"])
    va, vb, ta, tb = _guia(R, cw)
    return _grade_k3(img, np.ascontiguousarray(q), fmap, smap, R, _LUT_S2L, _LUT_L2S, _M1, _M2, _M1I, _M2I, float(lo), float(den), float(contraste), float(gam),
                     float(CROMA_MIN), float(L_SOMBRA), float(va), float(vb), float(kv), float(ta), float(tb), float(GANANCIA_CIELO), float(CROMA_MIN_LUZ), float(L_LUZ_V3))


def grade_v2(img, paleta, luz="blanca", clima="ninguno", t=0.0, fuerza=0.90, norm=None):
    """Igual que `_grade_numpy` (diferencias < 1/255 salvo manchas de rol): los roles (follaje / cálido / resto) se calculan en 1/4 de resolución, porque de todos modos se
    desenfocan con σ = ancho/128 px, y la parte por píxel va en un solo núcleo numba. `GRADE_LENTO=1` fuerza la versión de referencia."""
    if os.environ.get("GRADE_LENTO"):
        return _grade_numpy(img, paleta, luz, clima, t, fuerza, norm)
    paleta, clima = _norm(paleta), _norm(clima)
    luz = luz_clave(luz)
    img = np.ascontiguousarray(np.clip(img.astype(np.float32), 0, 1))
    H, W = img.shape[:2]
    lo, hi = norm if norm is not None else norma(img)
    den = max(hi - lo, 0.30)
    _lmin, _lmax, contraste, gam, _dh, _k = LUCES[luz]
    R = _rampa(paleta, luz, clima)
    f = max(1, W // 480)
    chico = cv2.resize(img, (W // f, H // f), interpolation=cv2.INTER_AREA)
    lab = a_oklab(chico)
    y = np.clip((lab[..., 0] - lo) / den, 0, 1.6)
    y = np.where(y > 0.78, 0.78 + 0.16 * np.tanh((y - 0.78) / 0.16), y).astype(np.float32)
    y = np.clip(0.5 + (y - 0.5) * contraste, 0, 0.96)
    y = y * y * (3 - 2 * y) * 0.30 + y * 0.70
    wA, wB, wC = roles(lab, y.astype(np.float32))
    sg = max(W / 128.0, 1.0) / f
    q = np.stack([cv2.GaussianBlur(w.astype(np.float32), (0, 0), sg) for w in (wA, wB, wC)], -1)
    q = cv2.resize(q, (W, H), interpolation=cv2.INTER_LINEAR)
    return _grade_k(img, np.ascontiguousarray(q), R, _LUT_S2L, _LUT_L2S, _M1, _M2, _M1I, _M2I, float(lo), float(den), float(contraste), float(gam), float(fuerza),
                    float(CROMA_MIN), float(L_SOMBRA), float(L_LUZ))


def grade(img, paleta, luz="blanca", clima="ninguno", t=0.0, fuerza=FUERZA, norm=None, v3=None):
    """Despachador: paisajes y gags (fuerza < 0,75) → v3 (composición: cielo/velo/blanco teñido, materia con su color); láminas, libro e intro (fuerza ≥ 0,75) → v2.
    `GRADE_V2=1` fuerza el método anterior con fuerza 0,90 en todo (para comparar antes/después)."""
    if os.environ.get("GRADE_V2"):
        return grade_v2(img, paleta, luz, clima, t, 0.90 if fuerza < 0.75 else fuerza, norm)
    usar = (fuerza < 0.75) if v3 is None else v3
    if usar:
        return grade_v3(img, paleta, luz, clima, t, fuerza, norm)
    return grade_v2(img, paleta, luz, clima, t, fuerza, norm)


def analizar(img):
    """Estadísticas para `validar_color.py` (img float32/uint8 RGB). v3: además de gris/blanco/negro, mide la COMPOSICIÓN (masa de croma en los 3 matices principales),
    el blanco teñido (fracción de las altas luces con croma ≥ 0,010) y los grises muertos (croma < 0,012)."""
    if img.dtype == np.uint8:
        img = img.astype(np.float32) / 255
    lab = a_oklab(img[::2, ::2])
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    c = np.hypot(a, b)
    h = (np.degrees(np.arctan2(b, a)) + 360) % 360
    rgb = np.clip(img[::2, ::2], 0, 1)
    mx, mn = rgb.max(-1), rgb.min(-1)
    gris = c < 0.018
    hist = np.bincount((h[~gris] // 10).astype(np.int32) % 36, minlength=36).astype(np.float64)
    hist = np.convolve(np.r_[hist[-3:], hist, hist[:3]], np.ones(7), mode="same")[3:-3]
    dom = (int(np.argmax(hist)) * 10 + 5) % 360
    d = np.abs(((h - dom + 180) % 360) - 180)
    frac_dom = float(((d < 30) & ~gris).sum() / max((~gris).sum(), 1))
    # composición: histograma de matiz ponderado por croma (10°), se toman 3 ventanas de ±30° alrededor de los 3 picos (sin solaparse) → fracción de la masa de croma que cubren
    hc = np.bincount((h.ravel() // 10).astype(np.int32) % 36, weights=c.ravel(), minlength=36).astype(np.float64)
    tot = max(hc.sum(), 1e-9)
    hs = np.convolve(np.r_[hc[-2:], hc, hc[:2]], np.ones(5) / 5.0, mode="same")[2:-2]
    cub = np.zeros(36, bool)
    masa = 0.0
    picos = []
    for _ in range(3):
        m = np.where(cub, -1.0, hs)
        k = int(np.argmax(m))
        if m[k] <= 0:
            break
        ventana = [(k + j) % 36 for j in range(-3, 4)]
        masa += float(sum(hc[i] for i in ventana if not cub[i]))
        for i in ventana:
            cub[i] = True
        picos.append(k * 10 + 5)
    brillo = L > 0.88
    return dict(gris=float(gris.mean()), blanco=float(((mn > 0.93)).mean()), negro=float(((mx < 0.06)).mean()),
                matiz_dominante=dom, fraccion_dominante=frac_dom, L_p1=float(np.percentile(L, 1)), L_p99=float(np.percentile(L, 99)),
                croma_medio=float(c.mean()), gris_muerto=float((c < 0.012).mean()), blanco_neutro=float(((L > 0.93) & (c < 0.008)).mean()),
                luz_tenida=float(((c >= 0.010) & brillo).sum() / max(brillo.sum(), 1)), fraccion_brillo=float(brillo.mean()),
                masa_3_matices=float(masa / tot), matices_guia=picos)


if __name__ == "__main__":
    import sys
    import cv2
    if len(sys.argv) < 3:
        sys.exit("uso: color_script.py entrada.png salida.png [paleta] [luz] [clima]")
    im = cv2.cvtColor(cv2.imread(sys.argv[1]), cv2.COLOR_BGR2RGB).astype(np.float32) / 255
    r = grade(im, sys.argv[3] if len(sys.argv) > 3 else "verde", sys.argv[4] if len(sys.argv) > 4 else "mañana", sys.argv[5] if len(sys.argv) > 5 else "ninguno")
    cv2.imwrite(sys.argv[2], cv2.cvtColor((r * 255 + .5).astype(np.uint8), cv2.COLOR_RGB2BGR))
    print(analizar(r))
