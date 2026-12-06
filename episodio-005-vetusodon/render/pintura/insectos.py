"""Insectos del Pérmico dibujados por código (para insertos macro): cucaracha/escarabajo con cuerpo segmentado, élitros con nervadura, pronoto,
cabeza con ojos y antenas que tantean, 6 patas de 3 tramos con marcha de trípode (3 apoyadas, 3 en el aire).

  cucaracha(fb, camv, luz, x, z, rumbo, t, tam, pal)   # x,z en el suelo (m); tam = semilargo del cuerpo (m); pal: 0 ámbar · 1 escarabajo oscuro · 2 verde-oliva
"""
import numpy as np

from . import raster as R
from .fauna import trazo3, esfera, _proy3

PALETAS = {
    0: dict(cuerpo=(0.46, 0.22, 0.08), borde=(0.20, 0.09, 0.04), ala=(0.58, 0.30, 0.10), ala2=(0.38, 0.17, 0.06), pron=(0.40, 0.19, 0.07), pata=(0.30, 0.14, 0.06), ojo=(0.04, 0.03, 0.03)),
    1: dict(cuerpo=(0.20, 0.17, 0.12), borde=(0.09, 0.08, 0.06), ala=(0.30, 0.34, 0.22), ala2=(0.12, 0.14, 0.10), pron=(0.24, 0.20, 0.13), pata=(0.15, 0.12, 0.08), ojo=(0.03, 0.03, 0.03)),
    2: dict(cuerpo=(0.40, 0.46, 0.14), borde=(0.18, 0.22, 0.07), ala=(0.52, 0.58, 0.20), ala2=(0.30, 0.36, 0.10), pron=(0.38, 0.40, 0.13), pata=(0.26, 0.30, 0.09), ojo=(0.04, 0.04, 0.03)),
}


def _p(v, a, b, k):
    return a + (b - a) * k


def cucaracha(fb, camv, luz, x, z, rumbo, t, tam, pal=0, fase=0.0):
    C = PALETAS[pal]
    L = tam                                                  # semilargo
    f = np.array([np.cos(rumbo), 0.0, np.sin(rumbo)])
    s = np.array([-np.sin(rumbo), 0.0, np.cos(rumbo)])
    up = np.array([0.0, 1.0, 0.0])
    o = np.array([x, 0.0, z])
    alto = 0.55 * L                                           # altura del vientre sobre el suelo
    rb = 0.015 * 0.0 + 0.5 * L                                # radio base
    # -------- patas (detrás del cuerpo en profundidad: se dibujan primero las del lado lejano no se distingue; orden simple)
    ciclo = 8.0                                               # Hz de la marcha
    ang0 = 2 * np.pi * ciclo * t + fase
    pares = ((0.62, 0.0), (0.12, 0.5), (-0.38, 0.0))          # posición (a lo largo del cuerpo), desfase del trípode
    for lado in (-1.0, 1.0):
        for j, (a, df) in enumerate(pares):
            tri = 0.0 if ((j % 2 == 0) == (lado > 0)) else 0.5
            ph = (ang0 / (2 * np.pi) + tri) % 1.0
            cadera = o + f * (a * L) + s * (lado * 0.30 * L) + up * alto
            # pie: en apoyo se desliza hacia atrás; en vuelo avanza y se levanta
            alc = 0.55 * L
            base_pie = o + f * (a * L + 0.25 * L * (1 - j * 0.35)) + s * (lado * (0.95 + 0.25 * (j == 1)) * L)
            if ph < 0.5:                                      # apoyo
                u = ph / 0.5
                pie = base_pie + f * (alc * (0.5 - u)) + up * 0.0
            else:                                             # vuelo
                u = (ph - 0.5) / 0.5
                pie = base_pie + f * (alc * (-0.5 + u)) + up * (0.55 * L * np.sin(np.pi * u))
            # rodilla: hacia fuera y arriba (cadena de dos segmentos: fémur grueso, tibia fina con espinas)
            medio = 0.5 * (cadera + pie)
            rodilla = medio + s * (lado * 0.55 * L) + up * (0.70 * L)
            cp, cq = C["pata"], C["borde"]
            trazo3(fb, camv, luz, cadera[0], cadera[1], cadera[2], 0.070 * L, rodilla[0], rodilla[1], rodilla[2], 0.060 * L, cp[0], cp[1], cp[2], cp[0] * 1.15, cp[1] * 1.15, cp[2] * 1.15, 1.0, 1.0)
            trazo3(fb, camv, luz, rodilla[0], rodilla[1], rodilla[2], 0.052 * L, pie[0], pie[1], pie[2], 0.030 * L, cp[0] * 1.1, cp[1] * 1.1, cp[2] * 1.1, cq[0], cq[1], cq[2], 1.0, 1.0)
            # espinas de la tibia
            for q in (0.35, 0.65):
                pe = rodilla + (pie - rodilla) * q
                trazo3(fb, camv, luz, pe[0], pe[1], pe[2], 0.016 * L, pe[0] + s[0] * lado * 0.15 * L, pe[1] - 0.05 * L, pe[2] + s[2] * lado * 0.15 * L, 0.006 * L, cq[0], cq[1], cq[2], cq[0], cq[1], cq[2], 1.0, 1.0)
            # tarso
            tr = pie + f * (0.18 * L) + up * 0.0
            trazo3(fb, camv, luz, pie[0], pie[1] + 0.01 * L, pie[2], 0.026 * L, tr[0], tr[1] + 0.01 * L, tr[2], 0.016 * L, cq[0], cq[1], cq[2], cq[0], cq[1], cq[2], 1.0, 1.0)
    # -------- abdomen segmentado (esferas decrecientes con bandas)
    c0, c1 = C["cuerpo"], C["borde"]
    for i in range(7):
        a = -0.95 + i * 0.12
        r = L * (0.40 - 0.045 * abs(i - 2.0) * 0.8 - 0.012 * i)
        banda = 0.80 + 0.20 * (i % 2)
        p = o + f * (a * L) + up * (alto + 0.12 * L)
        esfera(fb, camv, luz, p[0], p[1], p[2], r, c0[0] * banda, c0[1] * banda, c0[2] * banda, 0.18, 1.0, 0.70, 0.52, 0.34)
    # cercos (dos apéndices finos en la cola)
    for sg in (-1.0, 1.0):
        pa = o + f * (-1.0 * L) + up * (alto + 0.05 * L) + s * (sg * 0.10 * L)
        pb = pa - f * (0.28 * L) + s * (sg * 0.12 * L) + up * (0.02 * L)
        trazo3(fb, camv, luz, pa[0], pa[1], pa[2], 0.030 * L, pb[0], pb[1], pb[2], 0.012 * L, c1[0], c1[1], c1[2], c1[0], c1[2], c1[2], 1.0, 1.0)
    # -------- élitros (tegmina): dos placas lanceoladas con nervadura, ligeramente abiertas
    ca, cb = C["ala"], C["ala2"]
    for sg in (-1.0, 1.0):
        raiz = o + f * (0.30 * L) + s * (sg * 0.05 * L) + up * (alto + 0.40 * L)
        punta = o + f * (-0.98 * L) + s * (sg * 0.20 * L) + up * (alto + 0.20 * L)
        medio = 0.5 * (raiz + punta) + s * (sg * 0.30 * L) + up * (0.07 * L)
        ancho = s * (sg * 0.32 * L)
        pts = [raiz, medio - ancho * 0.1 + ancho * 0.2, punta]
        r0 = raiz + s * (sg * 0.12 * L)
        r1 = punta + s * (sg * 0.02 * L) + up * (0.0)
        trazo3(fb, camv, luz, r0[0], r0[1] - 0.05 * L, r0[2], 0.27 * L, r1[0], r1[1] - 0.05 * L, r1[2], 0.13 * L, ca[0], ca[1], ca[2], cb[0] * 1.2, cb[1] * 1.2, cb[2] * 1.2, 1.0, 1.0)
        # nervaduras
        for q in (0.2, 0.5, 0.8):
            pa = raiz + (medio - raiz) * q + ancho * (0.25 + 0.5 * q) * 0.0
            pb = medio + (punta - medio) * q
            trazo3(fb, camv, luz, pa[0], pa[1] + 0.005 * L, pa[2], 0.008 * L, pb[0], pb[1] + 0.005 * L, pb[2], 0.005 * L, cb[0] * 0.8, cb[1] * 0.8, cb[2] * 0.8, cb[0] * 0.8, cb[1] * 0.8, cb[2] * 0.8, 1.0, 0.8)
    # -------- pronoto (escudo) y cabeza
    cp_ = C["pron"]
    for (a, w, r) in ((0.40, 0.00, 0.34), (0.50, 0.12, 0.26), (0.50, -0.12, 0.26), (0.58, 0.0, 0.28)):
        p = o + f * (a * L) + s * (w * L) + up * (alto + 0.34 * L)
        esfera(fb, camv, luz, p[0], p[1], p[2], r * L, cp_[0], cp_[1], cp_[2], 0.25, 1.0, 0.72, 0.55, 0.36)
    ch = o + f * (0.98 * L) + up * (alto + 0.10 * L)
    esfera(fb, camv, luz, ch[0], ch[1], ch[2], 0.20 * L, c1[0] * 1.5, c1[1] * 1.5, c1[2] * 1.5, 0.2, 1.0, 0.70, 0.52, 0.34)
    for sg in (-1.0, 1.0):
        oj = ch + f * (0.08 * L) + s * (sg * 0.13 * L) + up * (0.07 * L)
        esfera(fb, camv, luz, oj[0], oj[1], oj[2], 0.075 * L, C["ojo"][0], C["ojo"][1], C["ojo"][2], 1.0, 1.0, 1.0, 0.98, 0.95)
    # mandíbulas
    for sg in (-1.0, 1.0):
        m0 = ch + f * (0.14 * L) + s * (sg * 0.04 * L) - up * (0.08 * L)
        m1 = m0 + f * (0.10 * L) + s * (-sg * 0.03 * L)
        trazo3(fb, camv, luz, m0[0], m0[1], m0[2], 0.030 * L, m1[0], m1[1], m1[2], 0.012 * L, c1[0], c1[1], c1[2], c1[0], c1[1], c1[2], 1.0, 1.0)
    # -------- antenas largas que tantean (cada una con 6 segmentos y oscilación propia)
    for sg in (-1.0, 1.0):
        base = ch + f * (0.12 * L) + s * (sg * 0.06 * L) + up * (0.10 * L)
        pprev = base
        dirv = f * 1.0 + s * (sg * 0.9) + up * 0.55
        dirv = dirv / np.linalg.norm(dirv)
        for k in range(7):
            sw = 0.55 * np.sin(2 * np.pi * (1.3 * t + 0.20 * k) + sg)
            dirv = dirv + (s * sw + up * 0.15 * np.sin(2 * np.pi * 0.9 * t + k)) * 0.22
            dirv = dirv / np.linalg.norm(dirv)
            pn = pprev + dirv * (0.46 * L)
            if pn[1] < 0.002:
                pn[1] = 0.002
            trazo3(fb, camv, luz, pprev[0], pprev[1], pprev[2], 0.016 * L * (1 - 0.1 * k), pn[0], pn[1], pn[2], 0.016 * L * (1 - 0.1 * (k + 1)), c1[0] * 1.1, c1[1] * 1.1, c1[2] * 1.1, c1[0] * 1.2, c1[1] * 1.2, c1[2] * 1.2, 1.0, 1.0)
            pprev = pn
