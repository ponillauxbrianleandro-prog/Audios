"""Rasterizador por software (numba): lienzo float32 (H, W, 4) con color PREMULTIPLICADO (r, g, b, a) en 0..1.

Primitivas (todas con borde suavizado analítico y orden de pintor):
  capsula  – trazo cónico entre dos puntos (radio y color interpolados): tallos, ramas, hebras de pelo, bigotes
  tri      – triángulo con color por vértice (Gouraud) y suavizado opcional por arista: hojas, malla de rocas, piel
  disco    – elipse suave (ojos, hongos, polvo, polen, gotas)
Utilidades: niebla por capa, composición de capas, desenfoque de profundidad (con OpenCV).
"""
import numpy as np
from numba import njit


@njit(cache=True, fastmath=True, inline="always")
def _mezcla(fb, y, x, r, g, b, a):
    k = 1.0 - a
    fb[y, x, 0] = r * a + fb[y, x, 0] * k
    fb[y, x, 1] = g * a + fb[y, x, 1] * k
    fb[y, x, 2] = b * a + fb[y, x, 2] * k
    fb[y, x, 3] = a + fb[y, x, 3] * k


@njit(cache=True, fastmath=True)
def capsula(fb, x0, y0, r0, x1, y1, r1, ar, ag, ab, br, bg, bb, alfa):
    """Trazo cónico: radio r0→r1 (px), color a→b. Una hebra de 0,4 px de radio se atenúa en lugar de desaparecer."""
    H, W = fb.shape[0], fb.shape[1]
    rm = max(r0, r1, 0.5) + 1.0
    xa = int(max(0.0, np.floor(min(x0, x1) - rm)))
    xb = int(min(W - 1.0, np.ceil(max(x0, x1) + rm)))
    ya = int(max(0.0, np.floor(min(y0, y1) - rm)))
    yb = int(min(H - 1.0, np.ceil(max(y0, y1) + rm)))
    if xa > xb or ya > yb:
        return
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy + 1e-9
    for y in range(ya, yb + 1):
        py = y + 0.5 - y0
        for x in range(xa, xb + 1):
            px = x + 0.5 - x0
            t = (px * dx + py * dy) / L2
            if t < 0.0:
                t = 0.0
            elif t > 1.0:
                t = 1.0
            cx = t * dx - px
            cy = t * dy - py
            d = np.sqrt(cx * cx + cy * cy)
            r = r0 + (r1 - r0) * t
            re = r if r > 0.5 else 0.5
            cov = re - d + 0.5
            if cov <= 0.0:
                continue
            if cov > 1.0:
                cov = 1.0
            if r < 0.5:
                cov *= 2.0 * r
            a = cov * alfa
            if a <= 0.002:
                continue
            _mezcla(fb, y, x, ar + (br - ar) * t, ag + (bg - ag) * t, ab + (bb - ab) * t, a)


@njit(cache=True, fastmath=True)
def tri(fb, x0, y0, x1, y1, x2, y2, c0r, c0g, c0b, c1r, c1g, c1b, c2r, c2g, c2b, alfa, aa):
    """Triángulo Gouraud. aa: máscara de bits (1 = arista 0-1, 2 = arista 1-2, 4 = arista 2-0) con borde suavizado; las demás
    aristas son 'duras' (regla de pixel central) para que las mallas de tiras no dejen costuras."""
    H, W = fb.shape[0], fb.shape[1]
    area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    if abs(area) < 1e-7:
        return
    if area < 0.0:
        x1, y1, x2, y2 = x2, y2, x1, y1
        c1r, c1g, c1b, c2r, c2g, c2b = c2r, c2g, c2b, c1r, c1g, c1b
        a01, a12, a20 = (aa & 4) != 0, (aa & 2) != 0, (aa & 1) != 0      # tras intercambiar 1↔2: 0-1'=2-0, 1'-2'=1-2, 2'-0=0-1
        area = -area
    else:
        a01, a12, a20 = (aa & 1) != 0, (aa & 2) != 0, (aa & 4) != 0
    xa = int(max(0.0, np.floor(min(x0, min(x1, x2)) - 1.0)))
    xb = int(min(W - 1.0, np.ceil(max(x0, max(x1, x2)) + 1.0)))
    ya = int(max(0.0, np.floor(min(y0, min(y1, y2)) - 1.0)))
    yb = int(min(H - 1.0, np.ceil(max(y0, max(y1, y2)) + 1.0)))
    if xa > xb or ya > yb:
        return
    # funciones de arista e_i(p) = A_i x + B_i y + C_i (≥ 0 dentro)
    A0, B0 = (y1 - y2), (x2 - x1)           # opuesta a v0 (arista 1-2)
    C0 = x1 * y2 - x2 * y1
    A1, B1 = (y2 - y0), (x0 - x2)           # opuesta a v1 (arista 2-0)
    C1 = x2 * y0 - x0 * y2
    A2, B2 = (y0 - y1), (x1 - x0)           # opuesta a v2 (arista 0-1)
    C2 = x0 * y1 - x1 * y0
    n0 = np.sqrt(A0 * A0 + B0 * B0) + 1e-9
    n1 = np.sqrt(A1 * A1 + B1 * B1) + 1e-9
    n2 = np.sqrt(A2 * A2 + B2 * B2) + 1e-9
    inv = 1.0 / area
    for y in range(ya, yb + 1):
        py = y + 0.5
        for x in range(xa, xb + 1):
            px = x + 0.5
            e0 = A0 * px + B0 * py + C0
            e1 = A1 * px + B1 * py + C1
            e2 = A2 * px + B2 * py + C2
            # distancia con signo (px) a cada arista; AA solo en las marcadas
            d0 = e0 / n0
            d1 = e1 / n1
            d2 = e2 / n2
            cov = 1.0
            if a12:                       # arista 1-2 ↔ e0
                c = d0 + 0.5
                if c < cov:
                    cov = c
            elif e0 < 0.0:
                continue
            if a20:                       # arista 2-0 ↔ e1
                c = d1 + 0.5
                if c < cov:
                    cov = c
            elif e1 < 0.0:
                continue
            if a01:                       # arista 0-1 ↔ e2
                c = d2 + 0.5
                if c < cov:
                    cov = c
            elif e2 < 0.0:
                continue
            if cov <= 0.0:
                continue
            w0 = e0 * inv
            w1 = e1 * inv
            w2 = 1.0 - w0 - w1
            if w0 < 0.0:
                w0 = 0.0
            if w1 < 0.0:
                w1 = 0.0
            if w2 < 0.0:
                w2 = 0.0
            r = c0r * w0 + c1r * w1 + c2r * w2
            g = c0g * w0 + c1g * w1 + c2g * w2
            b = c0b * w0 + c1b * w1 + c2b * w2
            a = alfa * (cov if cov < 1.0 else 1.0)
            _mezcla(fb, y, x, r, g, b, a)


@njit(cache=True, fastmath=True)
def disco(fb, cx, cy, rx, ry, rot, r, g, b, alfa, dureza):
    """Elipse con borde suave (dureza 0..1: 1 = borde nítido, 0 = difuminado hasta el centro)."""
    H, W = fb.shape[0], fb.shape[1]
    m = max(rx, ry) + 1.5
    xa, xb = int(max(0.0, np.floor(cx - m))), int(min(W - 1.0, np.ceil(cx + m)))
    ya, yb = int(max(0.0, np.floor(cy - m))), int(min(H - 1.0, np.ceil(cy + m)))
    if xa > xb or ya > yb:
        return
    cs, sn = np.cos(rot), np.sin(rot)
    rxx = max(rx, 0.3)
    ryy = max(ry, 0.3)
    for y in range(ya, yb + 1):
        for x in range(xa, xb + 1):
            u = x + 0.5 - cx
            v = y + 0.5 - cy
            p = (u * cs + v * sn) / rxx
            q = (-u * sn + v * cs) / ryy
            d = np.sqrt(p * p + q * q)
            if d >= 1.0 + 0.7 / min(rxx, ryy):
                continue
            borde = (1.0 - d) * min(rxx, ryy) + 0.5            # px hasta el borde (+0,5 de suavizado)
            cov = borde if borde < 1.0 else 1.0
            if cov <= 0.0:
                continue
            k = 1.0 - dureza * 0.0
            nucleo = 1.0 - d * (1.0 - dureza)
            if nucleo < 0.0:
                nucleo = 0.0
            a = alfa * cov * (dureza + (1.0 - dureza) * nucleo)
            if a > 0.002:
                _mezcla(fb, y, x, r, g, b, a)


@njit(cache=True, fastmath=True)
def niebla(fb, hr, hg, hb, cantidad):
    """Mezcla el lienzo OPACO (a=1) hacia el color de bruma."""
    H, W = fb.shape[0], fb.shape[1]
    k = 1.0 - cantidad
    for y in range(H):
        for x in range(W):
            fb[y, x, 0] = fb[y, x, 0] * k + hr * cantidad
            fb[y, x, 1] = fb[y, x, 1] * k + hg * cantidad
            fb[y, x, 2] = fb[y, x, 2] * k + hb * cantidad


@njit(cache=True, fastmath=True)
def componer(base, capa, y0, y1):
    """base = capa sobre base (ambos premultiplicados), solo las filas y0..y1."""
    W = base.shape[1]
    for y in range(y0, y1):
        for x in range(W):
            a = capa[y, x, 3]
            if a > 0.0:
                k = 1.0 - a
                base[y, x, 0] = capa[y, x, 0] + base[y, x, 0] * k
                base[y, x, 1] = capa[y, x, 1] + base[y, x, 1] * k
                base[y, x, 2] = capa[y, x, 2] + base[y, x, 2] * k
                base[y, x, 3] = a + base[y, x, 3] * k


def gauss(img, sigma):
    """Gaussiano rápido: si sigma es grande se desenfoca una versión reducida (el resultado es igual de suave y cuesta 10–60 veces menos)."""
    import cv2
    if sigma < 0.3:
        return img
    if sigma < 5.0:
        return cv2.GaussianBlur(img, (0, 0), float(sigma), borderType=cv2.BORDER_REPLICATE)
    f = 2 if sigma < 10.0 else (4 if sigma < 24.0 else 8)
    h, w = img.shape[:2]
    ch = cv2.resize(img, (max(1, w // f), max(1, h // f)), interpolation=cv2.INTER_AREA)
    ch = cv2.GaussianBlur(ch, (0, 0), float(sigma) / f, borderType=cv2.BORDER_REPLICATE)
    return cv2.resize(ch, (w, h), interpolation=cv2.INTER_LINEAR)


def desenfoque(capa, radio):
    """Desenfoque gaussiano de una capa premultiplicada (radio = sigma en px)."""
    if radio < 0.45:
        return capa
    return gauss(capa, radio)
