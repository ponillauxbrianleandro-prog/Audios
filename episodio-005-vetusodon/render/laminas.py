#!/usr/bin/env python3
"""Láminas de libreta e infografías de cada escena (contenido). Cada función recibe la escena de `tiempos_v4` (tiempos reales de la voz)
y devuelve una `hoja.Lamina` con los ítems sincronizados a las líneas.

  lamina(esc) → Lamina | None        esc = dict de tiempos_v4.cargar() (usa e['esc'], e['lineas'])
"""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hoja as H
from hoja import (T, S, P, R, E, RC, FL, SU, CR, CK, LL, GL, AN, F, craneo, craneo_partes, spline, _elipse_pts, PW, PH,
                  INK, ROJO, AZUL, VERDE, AMAR, GRIS, OCRE, Lamina)

_CACHE = {}


def _t(e, i, off=0.0):
    ls = e["lineas"]
    i = min(i, len(ls) - 1)
    return ls[i]["t"] + off


def _f(e, i, frac=1.0):
    ls = e["lineas"]
    i = min(i, len(ls) - 1)
    return ls[i]["t"] + ls[i]["dur"] * frac


def titulo(txt, e, x=200, y=230, size=118, col=INK):
    return [T(txt, x, y, size, 0.2, 1.4, col=col, rot=-1.5), SU(x, x + len(txt) * size * 0.40, y + 34, 1.4, 2.0, w=7, col=ROJO)]


# ------------------------------------------------------------------ 04b · el año de la Tierra
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def _reloj(cx, cy, r, t0, t1, hora_fin=(23, 59, 30)):
    def fn(capa, t, f):
        capa.tinta(_elipse_pts(cx, cy, r, r, 60), min(1.0, f * 3), 8, INK)
        for k in range(12):
            a = k * np.pi / 6 - np.pi / 2
            capa.tinta([(cx + np.cos(a) * r * 0.86, cy + np.sin(a) * r * 0.86), (cx + np.cos(a) * r * 0.97, cy + np.sin(a) * r * 0.97)], 1.0, 6, INK)
        h, m, s = hora_fin
        e_ = f * f * (3 - 2 * f)
        mm = (m + s / 60.0) * (0.25 + 0.75 * e_) + (1 - e_) * 12
        am = mm / 60 * 2 * np.pi - np.pi / 2
        ah = (h % 12 + mm / 60) / 12 * 2 * np.pi - np.pi / 2
        capa.tinta([(cx, cy), (cx + np.cos(am) * r * 0.82, cy + np.sin(am) * r * 0.82)], 1.0, 7, ROJO)
        capa.tinta([(cx, cy), (cx + np.cos(ah) * r * 0.50, cy + np.sin(ah) * r * 0.50)], 1.0, 11, INK)
    return F(fn, (cx - r, cy - r, cx + r, cy + r), t0, t1)


def lam_calendario(e):
    it = titulo("El año de la Tierra", e)
    it.append(T("4.500 millones de años  =  1 año", 1250, 215, 80, 1.5, 3.2, col=GRIS, rot=-1))
    cx0, cy0, cw, ch, gx, gy = 220, 330, 560, 285, 40, 34
    pos = {}
    for k, m in enumerate(MESES):
        c, r = k % 4, k // 4
        x, y = cx0 + c * (cw + gx), cy0 + r * (ch + gy)
        pos[k] = (x, y)
        ta = 0.8 + k * 0.28
        it.append(RC(x, y, x + cw, y + ch, ta, ta + 0.4, w=5, col=INK, jit=2))
        it.append(T(m, x + 22, y + 78, 70, ta + 0.25, ta + 0.6, col=OCRE, rot=-2))
        for d in range(4):                                            # renglones de días
            it.append(S([(x + 24, y + 140 + d * 36), (x + cw - 24, y + 140 + d * 36)], ta + 0.3, ta + 0.5, w=2, col=GRIS, alpha=0.5, jit=1))
    def punto(k, dx, dy, t0, txt, col=ROJO, r=26, tx=None, ty=None, size=62):
        x, y = pos[k]
        cxx, cyy = x + dx, y + dy
        o = [E(cxx, cyy, r, r, t0, t0 + 0.4, w=7, col=col, jit=0)]
        o.append(H.R(_elipse_pts(cxx, cyy, r * 0.8, r * 0.8, 24), t0 + 0.2, t0 + 0.5, col=col, alpha=0.8))
        o.append(T(txt, cxx + (tx if tx is not None else 40), cyy + (ty if ty is not None else -34), size, t0 + 0.3, t0 + 1.4, col=col, rot=-2))
        return o
    it += punto(0, 60, 200, _t(e, 1, 0.2), "nace la Tierra", INK)
    it += punto(10, 300, 220, _t(e, 1, 2.0), "primeros animales", AZUL, tx=-300, ty=-50, size=56)
    it += punto(11, 330, 190, _t(e, 1, 5.0), "11 dic: Vetusodon", ROJO, r=38, tx=-440, ty=118, size=66)
    it += punto(11, 440, 260, _t(e, 2, 0.2), "dinosaurios", VERDE, r=18, tx=-250, ty=82, size=54)
    it.append(T("nosotros: los últimos 35 minutos del 31 de diciembre", 220, 1370, 70, _t(e, 2, 3.0), _t(e, 2, 7.5), col=INK, rot=-1))
    it.append(R(_elipse_pts(2150, 700, 215, 215, 48), _t(e, 3, 0.2), _t(e, 3, 0.6), col=(0.93, 0.89, 0.79), alpha=0.98))
    it.append(_reloj(2150, 700, 190, _t(e, 3, 0.3), _f(e, 3, 0.9)))
    it.append(R([(1740, 850), (2480, 850), (2480, 945), (1740, 945)], _t(e, 3, 2.3), _t(e, 3, 2.6), col=(0.93, 0.89, 0.79), alpha=0.98))
    it.append(T("historia escrita: 30 segundos", 1760, 920, 64, _t(e, 3, 2.5), _t(e, 3, 6.0), col=ROJO, rot=-1))
    return it


# ------------------------------------------------------------------ cajones y fósiles
def _caja(x, y, w, h, t0, t1):
    o = [RC(x, y, x + w, y + h, t0, t1, w=8, col=OCRE, pasadas=2)]
    for k in range(1, 4):
        o.append(S([(x, y + h * k / 4), (x + w, y + h * k / 4)], t0 + 0.2, t1, w=4, col=OCRE, alpha=0.6))
    o.append(S([(x, y), (x + 40, y - 40), (x + w + 40, y - 40), (x + w, y)], t0 + 0.3, t1, w=6, col=OCRE))
    o.append(S([(x + w, y), (x + w + 40, y - 40), (x + w + 40, y + h - 40), (x + w, y + h)], t0 + 0.4, t1, w=6, col=OCRE))
    return o


def _carta(x, y, w, h, t0, titulo_, dibujo, num):
    it = [RC(x, y, x + w, y + h, t0, t0 + 0.5, w=5, col=GRIS, jit=2)]
    it.append(T(titulo_, x + 24, y + h - 30, 58, t0 + 0.4, t0 + 1.3, col=INK, rot=-1))
    it += dibujo
    it.append(T(f"{num}", x + w - 70, y + 80, 80, t0 + 0.2, t0 + 0.6, col=ROJO, rot=3))
    return it


def lam_cajon(e):
    it = titulo("Cuatro fósiles en un cajón", e, size=104)
    it += _caja(240, 1010, 560, 230, 0.8, 1.8)
    it.append(T("CAJÓN 4", 300, 1160, 70, 1.8, 2.4, col=OCRE, rot=-3))
    cw, chh = 480, 420
    ys = 330
    P_ = [craneo_partes(0, 0, 100)]
    cartas = []
    # 1: hocico (solo la parte de adelante del cráneo)
    def cr(x, y, w, partes, filtro=None):
        out = []
        pp = craneo_partes(x, y, w)
        return pp
    xs = [260, 780, 1300, 1820]
    t1 = _t(e, 0, 0.2)
    pp = craneo_partes(xs[0] + 20, ys + 80, 560)
    snout = [(p[0], p[1]) for p in pp["craneo"] if p[0] > xs[0] + 20 + 560 * 0.55]
    c1 = [S(snout, t1 + 0.5, t1 + 2.0, w=7, col=INK), S(pp["inc"][0] + [], t1 + 1.5, t1 + 2.0, w=5), S(pp["canino"], t1 + 1.6, t1 + 2.2, w=5)]
    pp2 = craneo_partes(xs[1] - 190, ys + 80, 560)
    back = [(p[0], p[1]) for p in pp2["craneo"] if p[0] < xs[1] - 190 + 560 * 0.50]
    c2 = [S(back, t1 + 2.2, t1 + 3.6, w=7, col=INK), S(pp2["ventana"], t1 + 3.0, t1 + 3.6, w=6, col=INK, cerrado=True)]
    pp3 = craneo_partes(xs[2] - 20, ys + 140, 520)
    c3 = [S(pp3["mandibula"], _t(e, 1, 0.3), _t(e, 1, 1.8), w=7, col=INK, cerrado=True), S(pp3["inc"][0], _t(e, 1, 1.2), _t(e, 1, 1.6), w=5)]
    pal = []
    for k in range(5):
        pal.append(S([(xs[3] + 40, ys + 130 + k * 60), (xs[3] + 120, ys + 100 + k * 60), (xs[3] + 220, ys + 150 + k * 60), (xs[3] + 320, ys + 110 + k * 60), (xs[3] + 420, ys + 140 + k * 60)],
                     _t(e, 1, 2.0 + 0.3 * k), _t(e, 1, 2.6 + 0.3 * k), w=6, col=INK))
    for (x, cc, tx, nom, n_) in [(xs[0], c1, t1, "solo el hocico", 1), (xs[1], c2, t1 + 2.0, "la parte de atrás", 2), (xs[2], c3, _t(e, 1, 0.1), "mandíbula entera", 3), (xs[3], pal, _t(e, 1, 1.9), "paladar", 4)]:
        it += _carta(x, ys, cw + 20, 560, tx, nom, cc, n_)
    it.append(T("+", 1560 - 10, 1000, 140, _t(e, 1, 3.5), _t(e, 1, 4.0), col=ROJO))
    it.append(T("sin paladar", 1270, 960, 56, _t(e, 1, 3.6), _t(e, 1, 4.6), col=ROJO, rot=-3))
    it.append(T("sin mandíbula", 1790, 960, 56, _t(e, 1, 4.4), _t(e, 1, 5.4), col=ROJO, rot=-3))
    it.append(T("Fernando Abdala (CONICET)", 900, 1130, 88, _t(e, 2, 3.0), _t(e, 2, 5.5), col=INK, rot=-1))
    it.append(T("14 años en Sudáfrica, entre cajones de huesos", 900, 1235, 64, _t(e, 2, 5.6), _t(e, 2, 8.5), col=GRIS, rot=-1))
    return it


# ------------------------------------------------------------------ 05b · datación por circones
def _atomos(cx, cy, w, h, t0, t1):
    rng = np.random.default_rng(5)
    n = 28
    pts = np.stack([rng.uniform(cx - w / 2 + 30, cx + w / 2 - 30, n), rng.uniform(cy - h / 2 + 30, cy + h / 2 - 30, n)], 1)
    umbral = np.sort(rng.uniform(0.15, 0.95, n))

    def fn(capa, t, f):
        capa.tinta([(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)], min(1, f * 4), 6, INK, cerrado=True)
        for (px, py), u in zip(pts, umbral):
            col = ROJO if f < u else GRIS
            r = 20 if f < u else 15
            capa.blit(_disco(r), col, 0.9, px - r, py - r)
    return F(fn, (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), t0, t1)


_DISCO = {}


def _disco(r):
    if r not in _DISCO:
        t = np.zeros((2 * r + 4, 2 * r + 4), np.float32)
        cv2.circle(t, ((r + 2) * 16, (r + 2) * 16), r * 16, 1.0, -1, cv2.LINE_AA, 4)
        _DISCO[r] = t
    return _DISCO[r]


def lam_datacion(e):
    it = titulo("¿Cómo sabemos que son 252 millones?", e, size=96)
    # estratos con capa de ceniza
    x0, x1, y0 = 220, 1000, 440
    cols = [OCRE, GRIS, OCRE, GRIS, OCRE]
    for k in range(6):
        y = y0 + k * 120
        it.append(S([(x0, y), (x1, y + 10 * np.sin(k))], 0.8 + 0.3 * k, 1.3 + 0.3 * k, w=6, col=INK, jit=4))
    it.append(R([(x0, y0 + 240), (x1, y0 + 250), (x1, y0 + 360), (x0, y0 + 350)], _t(e, 1, 0.2), _t(e, 1, 1.4), col=GRIS, alpha=0.75))
    it.append(T("capa de ceniza volcánica", 260, y0 + 320, 64, _t(e, 1, 0.5), _t(e, 1, 2.0), col=AMAR if False else INK, rot=-1))
    for k, nm in enumerate(["arenisca", "limo", "", "arcilla", "arenisca"]):
        if nm:
            it.append(T(nm, 270, y0 + 100 + k * 120 - 25 if k < 2 else y0 + 100 + k * 120 + 20, 50, 1.5 + 0.2 * k, 2.2 + 0.2 * k, col=OCRE, rot=-2))
    # circón: prisma hexagonal
    zc = (1420, 560)
    zp = [(zc[0] - 60, zc[1] - 150), (zc[0] + 60, zc[1] - 150), (zc[0] + 100, zc[1] - 80), (zc[0] + 100, zc[1] + 140), (zc[0], zc[1] + 210), (zc[0] - 100, zc[1] + 140), (zc[0] - 100, zc[1] - 80)]
    it.append(S(zp, _t(e, 1, 1.5), _t(e, 1, 3.5), w=8, col=AZUL, cerrado=True))
    it.append(R(zp, _t(e, 1, 3.0), _t(e, 1, 4.2), col=AMAR, alpha=0.55, marcador=True))
    for k in range(5):
        a = k * 1.2 + 0.4
        it.append(S([(zc[0] + np.cos(a) * 160, zc[1] + np.sin(a) * 160 - 20), (zc[0] + np.cos(a) * 230, zc[1] + np.sin(a) * 230 - 20)], _t(e, 1, 3.6 + 0.12 * k), _t(e, 1, 4.0 + 0.12 * k), w=7, col=AMAR if False else OCRE))
    it.append(T("circón", zc[0] - 70, zc[1] + 300, 76, _t(e, 1, 3.8), _t(e, 1, 4.6), col=AZUL, rot=-2))
    it.append(T("atrapa uranio (U)", 1180, 330, 68, _t(e, 1, 5.0), _t(e, 1, 6.5), col=ROJO, rot=-2))
    it.append(FL((1520, 370), (1450, 440), _t(e, 1, 6.2), _t(e, 1, 6.8), col=ROJO))
    # átomos: U (rojo) → Pb (gris)
    it.append(_atomos(2000, 640, 520, 520, _t(e, 2, 0.3), _f(e, 2, 0.95)))
    it.append(T("U", 1810, 410, 90, _t(e, 2, 0.5), _t(e, 2, 1.0), col=ROJO))
    it.append(FL((1880, 385), (2060, 385), _t(e, 2, 0.8), _t(e, 2, 1.4), col=INK))
    it.append(T("Pb", 2110, 410, 90, _t(e, 2, 1.2), _t(e, 2, 1.8), col=GRIS))
    it.append(T("ritmo constante", 1790, 960, 72, _t(e, 2, 2.0), _t(e, 2, 3.4), col=INK, rot=-2))
    it.append(T("más plomo = más tiempo", 1700, 1060, 68, _t(e, 2, 5.5), _t(e, 2, 7.0), col=ROJO, rot=-2))
    it.append(T("252 millones de años ± unos cientos de miles", 330, 1250, 82, _t(e, 3, 0.4), _t(e, 3, 3.5), col=INK, rot=-1))
    it.append(SU(330, 1560, 1280, _t(e, 3, 3.5), _t(e, 3, 4.5), w=8, col=ROJO))
    return it


# ------------------------------------------------------------------ 05c · del hueso al animal
def lam_boceto(e):
    it = titulo("Del hueso al animal", e)
    pp = craneo_partes(200, 360, 700)
    it.append(S(pp["craneo"], _t(e, 0, 0.3), _t(e, 0, 2.0), w=7, col=INK, cerrado=True))
    it.append(S(pp["mandibula"], _t(e, 0, 1.5), _t(e, 0, 3.0), w=7, col=INK, cerrado=True))
    it.append(T("lo que hay: un cráneo y pedazos", 200, 780, 70, _t(e, 0, 3.0), _t(e, 0, 5.0), col=ROJO, rot=-1))
    it.append(AN("vetusodon", 1750, 800, 1100, _t(e, 1, 0.6), _f(e, 1, 0.95), frame=5, w=5))
    it.append(T("se estiran las proporciones", 1220, 1230, 70, _t(e, 1, 3.0), _t(e, 1, 5.5), col=INK, rot=-1))
    it.append(FL((1100, 1130), (1300, 1010), _t(e, 1, 5.0), _t(e, 1, 5.6), col=ROJO))
    it.append(T("parientes con esqueleto casi completo", 1030, 320, 62, _t(e, 1, 1.0), _t(e, 1, 3.2), col=GRIS, rot=-1))
    it.append(T("cocinar con la mitad de los ingredientes", 220, 1050, 80, _t(e, 2, 1.0), _t(e, 2, 4.2), col=INK, rot=-1))
    it.append(T("el plato se parece, pero nunca es idéntico", 220, 1150, 62, _t(e, 2, 4.4), _t(e, 2, 7.0), col=GRIS, rot=-1))
    it.append(T("si aparece un fósil nuevo: otro dibujo", 220, 1250, 62, _t(e, 2, 8.0), _t(e, 2, 10.0), col=ROJO, rot=-1))
    return it


# ------------------------------------------------------------------ 06 · escala
def lam_escala(e):
    it = titulo("El grande, para su época", e)
    y_base, x0, k = 1060, 300, 15.0                                  # 1 cm = 15 px (100 cm = 1500 px)
    xr = lambda cm: x0 + cm * k
    it.append(S([(x0, y_base + 40), (xr(130), y_base + 40)], 0.7, 1.8, w=7, col=INK))
    for cm in range(0, 131, 20):
        it.append(S([(xr(cm), y_base + 28), (xr(cm), y_base + 62)], 0.8 + cm * 0.004, 1.2 + cm * 0.004, w=5, col=INK, jit=0))
        it.append(T(f"{cm}", xr(cm) - 24, y_base + 110, 50, 1.0, 1.6, col=GRIS))
    it.append(T("cm", xr(130) + 20, y_base + 105, 54, 1.0, 1.4, col=GRIS))
    it.append(T("cráneo: 18 cm", xr(72), 300, 78, _t(e, 0, 0.5), _t(e, 0, 2.5), col=INK, rot=-2))
    it.append(AN("vetusodon", xr(50), y_base - 330, 1500, _t(e, 1, 0.5), _f(e, 1, 0.9), frame=3, w=6))
    it.append(T("Vetusodon: hasta 1 metro", xr(4), 385, 92, _t(e, 1, 2.0), _t(e, 1, 4.0), col=ROJO, rot=-2))
    it.append(GL("🐈", xr(62), y_base - 70, 190, _t(e, 1, 4.5), _t(e, 1, 5.3), alpha=0.55))
    it.append(T("más que un gato", xr(34), y_base + 190, 56, _t(e, 1, 4.8), _t(e, 1, 6.2), col=GRIS, rot=-2))
    it.append(GL("🐺", xr(118), y_base - 105, 300, _t(e, 1, 6.0), _t(e, 1, 6.8), alpha=0.55))
    it.append(T("menos que un lobo", xr(84), y_base + 190, 56, _t(e, 1, 6.4), _t(e, 1, 7.6), col=GRIS, rot=-2))
    it.append(GL("🐁", xr(8), y_base - 45, 110, _t(e, 2, 0.5), _t(e, 2, 1.4)))
    it.append(GL("🐇", xr(26), y_base - 80, 170, _t(e, 2, 0.9), _t(e, 2, 1.8)))
    it.append(T("casi todos sus parientes: rata o conejo", xr(0), y_base + 270, 62, _t(e, 2, 1.2), _t(e, 2, 3.8), col=GRIS, rot=-1))
    it.append(T("el vecino grandote del barrio", xr(60), y_base + 345, 66, _t(e, 2, 4.5), _t(e, 2, 7.0), col=ROJO, rot=-2))
    return it


# ------------------------------------------------------------------ 07 · dentadura
def lam_dientes(e):
    it = titulo("Una dentadura rara", e)
    pp = craneo_partes(260, 300, 1500)
    it += craneo(260, 300, 1500, _t(e, 0, 0.2), _t(e, 0, 3.0), partes=("craneo", "ventana", "orbita", "narina", "mandibula"), wl=8)
    it += [S(g, _t(e, 0, 1.2 + 0.4 * i), _t(e, 0, 1.6 + 0.4 * i), w=7, col=INK) for i, g in enumerate(pp["inc"])]
    it.append(T("incisivos grandes", 1500, 255, 70, _t(e, 0, 1.2), _t(e, 0, 3.0), col=ROJO, rot=-2))
    it.append(FL((1850, 300), (1800, 520), _t(e, 0, 2.6), _t(e, 0, 3.2), col=ROJO))
    it.append(S(pp["canino"], _t(e, 0, 3.0), _t(e, 0, 3.6), w=9, col=INK))
    it.append(T("caninos largos", 1520, 1200, 70, _t(e, 0, 3.4), _t(e, 0, 5.0), col=ROJO, rot=-2))
    it.append(FL((1650, 1130), (1560, 840), _t(e, 0, 4.5), _t(e, 0, 5.1), col=ROJO))
    for i, g in enumerate(pp["post"]):
        it.append(S(g, _t(e, 0, 5.0 + 0.2 * i), _t(e, 0, 5.4 + 0.2 * i), w=7, col=INK))
    it.append(T("atrás: conitos simples", 700, 1260, 70, _t(e, 1, 0.3), _t(e, 1, 2.0), col=AZUL, rot=-2))
    it.append(FL((1000, 1200), (1180, 880), _t(e, 1, 1.6), _t(e, 1, 2.2), col=AZUL))
    # molar complejo de otros cinodontes
    mx = 230
    zig = [(mx, 1100), (mx + 40, 1000), (mx + 80, 1090), (mx + 120, 990), (mx + 160, 1090), (mx + 200, 1000), (mx + 240, 1100)]
    it.append(S(zig, _t(e, 1, 4.0), _t(e, 1, 5.5), w=8, col=GRIS, cerrado=True))
    it.append(T("otros cinodontes: molares trabajados", 200, 1180, 56, _t(e, 1, 5.0), _t(e, 1, 7.5), col=GRIS, rot=-1))
    it.append(T("¿para qué servía? Pregunta abierta", 420, 1370, 70, _t(e, 2, 2.0), _t(e, 2, 5.0), col=INK, rot=-1))
    return it


# ------------------------------------------------------------------ 08b · sinápsidos
def _craneo_ventanas(x, y, w, n_vent, col, t0, t1, rotulo, col_r):
    u = w / 100.0
    o = craneo(x, y, w, t0, t1 - 1.0, partes=("craneo", "orbita", "narina", "mandibula"), wl=7, col=col)
    el = lambda cx, cy, rx, ry: [(x + a * u, y + b * u) for a, b in _elipse_pts(cx, cy, rx, ry, 28)]
    if n_vent == 1:
        v = el(21, 22, 14, 9)
        o.append(S(v, t1 - 1.0, t1, w=8, col=col_r, cerrado=True))
        o.append(R(v, t1 - 0.6, t1 + 0.4, col=AMAR, alpha=0.8, marcador=True))
    else:
        v1, v2 = el(21, 15.5, 11, 3.4), el(21, 26.5, 11, 4.8)
        o.append(S(v1, t1 - 1.0, t1 - 0.4, w=8, col=col_r, cerrado=True))
        o.append(S(v2, t1 - 0.6, t1, w=8, col=col_r, cerrado=True))
        o.append(R(v1, t1 - 0.3, t1 + 0.5, col=AMAR, alpha=0.8, marcador=True))
        o.append(R(v2, t1 - 0.2, t1 + 0.6, col=AMAR, alpha=0.8, marcador=True))
    o.append(T(rotulo, x, y + w * 0.62, 66, t1, t1 + 1.4, col=col_r, rot=-2))
    return o


def lam_sinapsido(e):
    it = titulo("¿Qué es un sinápsido?", e)
    it += _craneo_ventanas(200, 300, 1000, 1, INK, _t(e, 0, 0.5), _t(e, 0, 5.0), "sinápsido: 1 ventana", ROJO)
    it += _craneo_ventanas(1380, 300, 1000, 2, GRIS, _t(e, 1, 0.5), _t(e, 1, 5.5), "diápsido: 2 ventanas", AZUL)
    it.append(T("mamíferos y parientes", 200, 1000, 62, _t(e, 1, 5.0), _t(e, 1, 6.5), col=ROJO, rot=-1))
    it.append(T("reptiles, dinosaurios, aves", 1380, 1000, 62, _t(e, 1, 6.5), _t(e, 1, 8.0), col=AZUL, rot=-1))
    it.append(T("nuestra firma hace más de 300 millones de años", 200, 1085, 72, _t(e, 1, 9.0), _t(e, 1, 12.0), col=INK, rot=-1))
    # Dimetrodon: SOLO en la libreta, nunca vivo en el paisaje (es del Pérmico temprano)
    ds, dx, dy = 0.70, 220, 1375
    P_ = lambda pts: [(dx + a * ds, dy + b * ds) for a, b in pts]
    top = [(0, -45), (40, -80), (100, -100), (170, -95), (230, -115), (260, -130), (300, -290), (350, -330), (420, -345), (490, -320), (540, -260), (575, -170),
           (600, -125), (700, -105), (850, -70), (980, -30), (1060, 10)]
    bot = [(1060, 10), (900, -20), (750, -30), (690, -10), (675, 40), (640, 40), (630, -5), (380, -5), (350, 40), (315, 40), (305, -5), (240, -10), (180, -5), (120, -20),
           (40, -20), (0, -45)]
    it.append(S(P_(spline(top, False, 6)), _t(e, 2, 0.4), _t(e, 2, 3.0), w=6, col=OCRE))
    it.append(S(P_(spline(bot, False, 6)), _t(e, 2, 3.0), _t(e, 2, 4.4), w=6, col=OCRE))
    for k, xs in enumerate((300, 350, 400, 450, 500)):
        it.append(S(P_([(xs, -140 + 6 * abs(k - 2)), (xs + 8, -250 - 20 * (2 - abs(k - 2)))]), _t(e, 2, 4.4 + 0.15 * k), _t(e, 2, 4.8 + 0.15 * k), w=4, col=OCRE, jit=0.5, alpha=0.7))
    it.append(T("Dimetrodon · ~290 millones de años atrás", 1060, 1230, 62, _t(e, 2, 3.0), _t(e, 2, 6.0), col=OCRE, rot=-1))
    it.append(T("sinápsido, no dinosaurio", 1060, 1310, 62, _t(e, 2, 6.0), _t(e, 2, 8.0), col=ROJO, rot=-1))
    it.append(T("20 a 40 millones de años antes que Vetusodon", 1060, 1385, 54, _t(e, 2, 9.0), _t(e, 2, 12.0), col=GRIS, rot=-1))
    return it


# ------------------------------------------------------------------ 09 · pelaje
def lam_pelaje(e):
    it = titulo("¿Con pelo o sin pelo?", e)
    it.append(AN("vetusodon", 1300, 780, 1500, _t(e, 0, 0.5), _t(e, 0, 3.0), frame=5, rellenar=False, w=6))
    rng = np.random.default_rng(4)
    pelos = []
    for k in range(70):
        x, y = rng.uniform(750, 1800), rng.uniform(560, 960)
        pelos.append(S([(x, y), (x + rng.uniform(-14, 14), y - rng.uniform(26, 46))], _t(e, 1, 0.5 + k * 0.08), _t(e, 1, 0.7 + k * 0.08), w=4, col=OCRE, jit=0, alpha=0.8))
    it += pelos
    it.append(T("nadie lo sabe: no hay piel fósil", 260, 1180, 80, _t(e, 1, 0.3), _t(e, 1, 3.0), col=INK, rot=-1))
    sello = [(1640, 330), (2380, 300), (2400, 470), (1660, 500)]
    it.append(S(sello, _t(e, 3, 0.5), _t(e, 3, 1.2), w=12, col=ROJO, cerrado=True, jit=2))
    it.append(T("PELO: HIPÓTESIS", 1710, 430, 88, _t(e, 3, 0.8), _t(e, 3, 1.8), col=ROJO, rot=-3))
    it.append(T("el pelo más antiguo que se ve claro: Jurásico", 260, 1290, 62, _t(e, 1, 4.0), _t(e, 1, 6.8), col=GRIS, rot=-1))
    it.append(T("una suposición con buena cara", 1500, 1200, 66, _t(e, 3, 3.5), _t(e, 3, 6.0), col=ROJO, rot=-2))
    return it


# ------------------------------------------------------------------ 10 · paladar
def _casa(x, y, w, t0, t1, techo_hecho=0.5):
    o = [RC(x, y, x + w, y + w * 0.6, t0, t0 + 0.8, w=7, col=INK)]
    o.append(S([(x - 30, y), (x + w / 2, y - w * 0.35), (x + w + 30, y)], t0 + 0.6, t1, w=7, col=INK))
    o.append(RC(x + w * 0.4, y + w * 0.25, x + w * 0.6, y + w * 0.6, t0 + 0.9, t0 + 1.4, w=6, col=INK))
    return o


def lam_paladar(e):
    it = titulo("El paladar que no cerraba", e)
    it += craneo(200, 360, 1300, _t(e, 0, 0.3), _t(e, 0, 2.5), partes=("craneo", "orbita", "narina", "mandibula"), wl=8)
    ya = 360 + 1300 * 0.32
    it.append(S([(200 + 1300 * 0.30, ya), (200 + 1300 * 0.95, ya - 12)], _t(e, 1, 0.5), _t(e, 1, 2.5), w=10, col=AZUL))
    it.append(T("paladar secundario: techo de hueso", 260, 1170, 66, _t(e, 1, 1.0), _t(e, 1, 3.5), col=AZUL, rot=-1))
    it.append(S([(200 + 1300 * 0.30, ya), (200 + 1300 * 0.62, ya - 6)], _t(e, 2, 0.3), _t(e, 2, 1.2), w=14, col=ROJO))
    it.append(T("atrás: casi cerrado", 560, 1070, 62, _t(e, 2, 0.8), _t(e, 2, 2.5), col=ROJO, rot=-2))
    for k in range(6):                                                # adelante: abierto (línea de puntos)
        a = 200 + 1300 * (0.64 + 0.05 * k)
        it.append(S([(a, ya - 8), (a + 24, ya - 10)], _t(e, 2, 1.8 + 0.1 * k), _t(e, 2, 2.0 + 0.1 * k), w=8, col=GRIS, jit=0))
    it.append(T("adelante: abierto", 1180, 1070, 62, _t(e, 2, 2.4), _t(e, 2, 4.0), col=GRIS, rot=-2))
    for k in range(3):
        it.append(S(spline([(1520, 520 + 20 * k), (1440, 560 + 25 * k), (1360, 600 + 12 * k), (1220, 640 + 10 * k)]), _t(e, 0, 3.0 + 0.5 * k), _t(e, 0, 4.0 + 0.5 * k), w=5, col=AZUL, alpha=0.6))
    it.append(T("se guiaba más por la nariz que por los ojos", 220, 1300, 64, _t(e, 0, 5.0), _t(e, 0, 8.0), col=INK, rot=-1))
    it += _casa(1800, 640, 560, _t(e, 3, 0.3), _t(e, 3, 3.5))
    it.append(T("techo hecho atrás, frente sin hacer", 1640, 1310, 58, _t(e, 3, 3.0), _t(e, 3, 6.0), col=ROJO, rot=-2))
    return it


# ------------------------------------------------------------------ 14b · Pangea
MUNDO = {
    "NA": [(-168, 66), (-141, 70), (-110, 73), (-80, 72), (-62, 60), (-56, 50), (-67, 44), (-75, 38), (-81, 31), (-80, 26), (-85, 30), (-91, 29), (-97, 26), (-97, 20),
           (-90, 16), (-83, 9), (-78, 8), (-86, 13), (-92, 15), (-105, 20), (-110, 24), (-112, 29), (-117, 33), (-122, 37), (-124, 43), (-124, 48), (-135, 58), (-148, 61),
           (-158, 57), (-165, 60)],
    "GR": [(-55, 60), (-45, 60), (-20, 70), (-20, 82), (-60, 82), (-72, 78)],
    "SA": [(-77, 8), (-72, 12), (-62, 11), (-52, 5), (-50, 0), (-44, -2), (-35, -6), (-39, -14), (-41, -22), (-48, -26), (-54, -34), (-58, -38), (-62, -40), (-65, -45),
           (-68, -50), (-69, -55), (-74, -50), (-73, -40), (-71, -30), (-70, -18), (-76, -14), (-81, -5), (-80, 0)],
    "AF": [(-17, 21), (-13, 28), (-6, 35), (10, 37), (20, 32), (32, 31), (34, 28), (43, 12), (51, 12), (40, -3), (40, -15), (35, -24), (32, -29), (27, -34), (20, -35),
           (17, -30), (12, -17), (13, -8), (9, -1), (9, 4), (0, 5), (-8, 4), (-15, 10), (-17, 15)],
    "EU": [(-9, 37), (-9, 43), (-1, 46), (-4, 48), (5, 52), (10, 58), (5, 62), (15, 69), (30, 71), (60, 69), (70, 73), (100, 77), (140, 73), (170, 70), (180, 66), (160, 60),
           (155, 50), (140, 45), (135, 35), (122, 30), (121, 22), (108, 18), (106, 10), (100, 13), (98, 8), (103, 1), (98, 16), (92, 22), (88, 27), (75, 32), (70, 28),
           (67, 25), (57, 25), (56, 26), (50, 30), (48, 29), (52, 24), (58, 20), (45, 13), (43, 15), (35, 28), (34, 31), (27, 37), (20, 40), (15, 45), (12, 44), (18, 40),
           (8, 44), (3, 43), (-3, 37)],
    "IN": [(68, 24), (73, 21), (77, 8), (80, 15), (87, 21), (90, 22), (88, 27), (75, 32), (70, 28)],
    "AU": [(114, -22), (122, -18), (130, -12), (137, -12), (142, -11), (146, -19), (153, -26), (150, -37), (141, -38), (135, -35), (130, -32), (115, -34)],
    "AN": [(-60, -68), (-20, -64), (30, -66), (70, -67), (110, -65), (150, -67), (160, -75), (90, -82), (0, -85), (-90, -82)],
}
# Pangea: (dlon, dlat, giro°, escala) aplicado alrededor del centroide de cada pieza (maqueta ilustrativa, no reconstrucción exacta)
PANGEA_T = {"NA": (61.5, -12.9, 17.8, 1.0), "GR": (40, 2, 26, 1.0), "SA": (51.8, -5.2, 12.5, 1.0), "AF": (0, 2, 0, 1.0), "EU": (-6, -2, 0, 1.0),
            "IN": (-35.8, -53.1, 17.5, 1.0), "AU": (-67.9, -19.1, -16.9, 1.0), "AN": (23.8, 7.8, -0.2, 0.81)}
SITIOS_F = [("Sudáfrica", "AF", (24, -32)), ("India", "IN", (79, 19)), ("Antártida", "AN", (60, -74)), ("Sudamérica", "SA", (-52, -24))]
MX0, MKX, MY0, MKY = 640, 5.1, 300, 5.6


def _centroide(pts):
    p = np.asarray(pts, np.float32)
    return p.mean(0)


def _a_pangea(clave, pts):
    dlon, dlat, rot, esc = PANGEA_T[clave]
    p = np.asarray(pts, np.float32)
    c = _centroide(MUNDO[clave])
    a = np.deg2rad(rot)
    R_ = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]], np.float32)
    return (p - c) @ R_.T * esc + c + np.array([dlon, dlat], np.float32)


def _px(ll):
    ll = np.asarray(ll, np.float32)
    return np.stack([MX0 + (ll[:, 0] + 180) * MKX, MY0 + (85 - ll[:, 1]) * MKY], 1)


def _mapa(t0, t1, t_pan, t_sep, d_sep=12.0, sitios=None):
    """Mapa que dibuja los continentes de hoy, los junta en Pangea (en t_pan) y los separa lentamente (desde t_sep)."""
    mod = {k: np.asarray(v, np.float32) for k, v in MUNDO.items()}
    pan = {k: _a_pangea(k.replace("GR", "GR"), v) for k, v in mod.items()}
    orden = list(mod)

    def m_de(t):
        a = float(np.clip((t - t_pan) / 4.0, 0, 1))
        b = float(np.clip((t - t_sep) / d_sep, 0, 1))
        a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
        return a * (1 - b)

    def fn(capa, t, f):
        m = m_de(t)
        for i, k in enumerate(orden):
            ff = float(np.clip((t - t0 - 0.25 * i) / 1.0, 0, 1))
            if ff <= 0:
                continue
            pts = _px(mod[k] * (1 - m) + pan[k] * m)
            capa.tinta(pts, ff, 5, INK, 0.9, True)
            if ff >= 1:
                capa.relleno(pts, OCRE, 0.28)
        if sitios:
            for j, (nom, ck, ll) in enumerate(SITIOS_F):
                if t < sitios[j]:
                    continue
                q0 = np.asarray([ll], np.float32)
                qm = q0
                if True:
                    dlon, dlat, rot, esc = PANGEA_T[ck]
                    c = _centroide(MUNDO[ck])
                    a = np.deg2rad(rot)
                    R_ = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]], np.float32)
                    qp = (q0 - c) @ R_.T * esc + c + np.array([dlon, dlat], np.float32)
                    qm = q0 * (1 - m) + qp * m
                x, y = _px(qm)[0]
                capa.relleno(_elipse_pts(x, y, 16, 16, 18), ROJO, 0.9)
                capa.tinta(_elipse_pts(x, y, 24, 24, 24), 1.0, 5, ROJO, 0.9)
    return F(fn, (MX0 - 20, MY0 - 20, MX0 + 360 * MKX + 20, MY0 + 170 * MKY + 20), t0, t1)


def lam_pangea(e):
    it = titulo("Un mundo unido", e)
    t_pan = _t(e, 0, 3.6)
    t_sep = _t(e, 1, 5.0)
    sit = [_t(e, 1, 0.6 + 1.7 * j) for j in range(4)]
    it.append(_mapa(_t(e, 0, 0.3), _f(e, 2, 1.0), t_pan, t_sep, 13.0, sit))
    it.append(T("hoy: barco y abrigo", 200, 1340, 64, _t(e, 0, 0.5), _t(e, 0, 3.0), col=GRIS, rot=-1))
    it.append(T("antes: caminando", 200, 1410, 64, _t(e, 0, 5.2), _t(e, 0, 7.0), col=INK, rot=-1))
    for j, (nom, ck, ll) in enumerate(SITIOS_F):
        it.append(T(nom, 1000 + 330 * j - (60 if j == 3 else 0), 1290, 52, sit[j], sit[j] + 1.0, col=ROJO, rot=-2))
    it.append(T("los mismos fósiles en cuatro continentes", 1000, 1360, 62, _t(e, 1, 7.0), _t(e, 1, 10.0), col=INK, rot=-1))
    it.append(T("prueba de que los continentes se mueven", 1000, 1425, 58, _t(e, 2, 3.0), _t(e, 2, 6.5), col=ROJO, rot=-1))
    return it


# ------------------------------------------------------------------ 17 · mandíbula
def lam_mandibula(e):
    it = titulo("Un secreto en la mandíbula", e)
    X, Y, W = 330, 340, 1700
    pp = craneo_partes(X, Y, W)
    it += craneo(X, Y, W, _t(e, 0, 0.3), _t(e, 0, 2.5), partes=("craneo", "orbita", "narina", "dientes"), col=GRIS, wl=6)
    it.append(S(pp["mandibula"], _t(e, 0, 2.5), _t(e, 0, 4.2), w=10, col=INK, cerrado=True))
    it.append(R(pp["dentario"], _t(e, 0, 4.2), _t(e, 0, 5.2), col=AMAR, alpha=0.5, marcador=True))
    it.append(T("dentario: enorme", X + W * 0.52, 1250, 76, _t(e, 0, 4.4), _t(e, 0, 6.2), col=OCRE, rot=-2))
    it.append(T("más grande que en los cinodontes más viejos", X, 1390, 60, _t(e, 0, 6.5), _t(e, 0, 9.0), col=GRIS, rot=-1))
    for g in pp["atras"]:
        it.append(S(g, _t(e, 1, 0.5), _t(e, 1, 2.0), w=10, col=ROJO))
    it.append(R(pp["atras"][0], _t(e, 1, 1.5), _t(e, 1, 2.5), col=ROJO, alpha=0.45))
    px, py = X + W * 0.35, Y + W * 0.44
    it.append(FL((X + 90, 1230), (px - 10, py + 40), _t(e, 1, 4.5), _t(e, 1, 5.3), col=ROJO))
    it.append(T("huesos de atrás: más chicos", X - 120, 1295, 76, _t(e, 1, 2.5), _t(e, 1, 5.0), col=ROJO, rot=-2))
    it.append(T("?", px - 80, py - 250, 280, _t(e, 2, 0.5), _t(e, 2, 1.4), col=ROJO, rot=6))
    it.append(T("Gaetano (CONICET)", 1750, 1390, 66, _t(e, 1, 6.0), _t(e, 1, 8.0), col=AZUL, rot=-1))
    return it


# ------------------------------------------------------------------ 19 · libreta de Owen / 20 · Owen y Huxley
def _barco(cx, cy, s, t, col=INK):
    return None


def lam_owen(e):
    it = titulo("La libreta de Owen", e)
    cabo, londres = (480, 1020), (2000, 480)
    ruta = spline([cabo, (850, 1120), (1250, 1010), (1600, 760), londres])
    it.append(E(cabo[0], cabo[1], 34, 34, _t(e, 0, 0.3), _t(e, 0, 0.8), w=8, col=ROJO, jit=0))
    it.append(T("El Cabo", cabo[0] - 40, cabo[1] + 110, 70, _t(e, 0, 0.5), _t(e, 0, 1.4), col=ROJO, rot=-2))
    it.append(E(londres[0], londres[1], 34, 34, _t(e, 0, 1.2), _t(e, 0, 1.7), w=8, col=ROJO, jit=0))
    it.append(T("Londres", londres[0] - 80, londres[1] - 80, 70, _t(e, 0, 1.4), _t(e, 0, 2.2), col=ROJO, rot=-2))

    def barco(capa, t, f):
        capa.tinta(ruta, min(1, f * 1.4), 6, GRIS, 0.7)
        k = np.clip(f, 0, 1)
        i = int(k * (len(ruta) - 1))
        x, y = ruta[i]
        capa.tinta([(x - 50, y), (x + 50, y), (x + 36, y + 30), (x - 36, y + 30)], 1.0, 7, INK, cerrado=True)
        capa.tinta([(x, y), (x, y - 70), (x + 40, y - 20), (x, y - 20)], 1.0, 6, INK)
    it.append(F(barco, (400, 400, 2100, 1200), _t(e, 0, 2.0), _f(e, 0, 1.0)))
    it.append(T("nunca pisó el Karoo", 780, 1260, 80, _t(e, 0, 5.0), _t(e, 0, 7.0), col=INK, rot=-1))
    it.append(T("1845", 220, 400, 120, _t(e, 0, 7.5), _t(e, 0, 8.5), col=OCRE, rot=-2))
    it.append(T("Dicynodon", 480, 400, 90, _t(e, 0, 8.2), _t(e, 0, 9.3), col=INK, rot=-2))
    it.append(T("1861  Cynodontia: «dientes de perro»", 220, 540, 90, _t(e, 1, 0.5), _t(e, 1, 3.5), col=INK, rot=-2))
    it.append(T("1876  catálogo de reptiles fósiles", 220, 680, 90, _t(e, 1, 4.0), _t(e, 1, 7.0), col=INK, rot=-2))
    it.append(T("del Museo Británico", 400, 780, 70, _t(e, 1, 6.0), _t(e, 1, 8.0), col=GRIS, rot=-2))
    it.append(T("«todos reptiles»", 1350, 1300, 100, _t(e, 2, 0.5), _t(e, 2, 2.5), col=ROJO, rot=-3))
    it.append(T("nadie sabía aún que era otra rama", 1000, 1390, 56, _t(e, 2, 3.0), _t(e, 2, 6.0), col=GRIS, rot=-1))
    return it


def _busto(cx, cy, s, t0, t1, col=INK, sombrero=False):
    o = [E(cx, cy, 90 * s, 110 * s, t0, t1, w=7, col=col), S(spline([(cx - 230 * s, cy + 480 * s), (cx - 200 * s, cy + 250 * s), (cx - 70 * s, cy + 160 * s), (cx + 70 * s, cy + 160 * s), (cx + 200 * s, cy + 250 * s), (cx + 230 * s, cy + 480 * s)]), t0 + 0.3, t1 + 0.4, w=7, col=col)]
    if sombrero:
        o.append(S([(cx - 150 * s, cy - 90 * s), (cx + 150 * s, cy - 90 * s)], t0 + 0.4, t1, w=8, col=col))
        o.append(RC(cx - 90 * s, cy - 260 * s, cx + 90 * s, cy - 90 * s, t0 + 0.5, t1 + 0.3, w=7, col=col))
    return o


def lam_owen_huxley(e):
    it = titulo("El Owen real", e)
    it += _busto(520, 700, 1.4, _t(e, 0, 0.5), _t(e, 0, 1.8))
    it += _busto(2040, 700, 1.4, _t(e, 1, 0.3), _t(e, 1, 1.6), col=AZUL)
    it.append(T("Owen", 420, 1130, 90, _t(e, 0, 1.0), _t(e, 0, 2.0), col=INK, rot=-2))
    it.append(T("Huxley", 1930, 1130, 90, _t(e, 1, 1.0), _t(e, 1, 2.0), col=AZUL, rot=-2))
    it.append(T("«Dinosauria»", 900, 480, 100, _t(e, 0, 3.0), _t(e, 0, 5.0), col=ROJO, rot=-2))
    it.append(T("Museo de Historia Natural de Londres", 760, 590, 60, _t(e, 0, 5.5), _t(e, 0, 8.5), col=GRIS, rot=-1))
    # lámina central: cerebro
    cb = spline([(1050, 900), (1150, 780), (1330, 750), (1500, 790), (1560, 900), (1480, 1010), (1320, 1030), (1150, 1010)], True)
    it.append(S(cb, _t(e, 1, 2.5), _t(e, 1, 5.0), w=7, col=INK, cerrado=True))
    for k in range(5):
        it.append(S(spline([(1130 + 70 * k, 860 + 12 * k), (1190 + 70 * k, 930), (1160 + 70 * k, 990)]), _t(e, 1, 4.0 + 0.2 * k), _t(e, 1, 4.6 + 0.2 * k), w=4, col=GRIS))
    it.append(T("hipocampo menor", 1010, 1120, 70, _t(e, 1, 5.0), _t(e, 1, 7.0), col=ROJO, rot=-2))
    it.append(T("Owen perdió esa pelea", 960, 1260, 70, _t(e, 1, 7.0), _t(e, 1, 9.0), col=INK, rot=-2))
    it.append(T("Darwin nunca habló de estos bichos", 740, 1370, 60, _t(e, 2, 0.5), _t(e, 2, 3.5), col=GRIS, rot=-1))
    return it


# ------------------------------------------------------------------ 21 · boca y ventanas
def _termometro(cx, y0, y1, t0, t1, interrogacion=True):
    def fn(capa, t, f):
        capa.tinta(spline([(cx - 36, y0), (cx - 36, y1 - 60), (cx - 80, y1 - 20), (cx - 40, y1 + 50), (cx + 40, y1 + 50), (cx + 80, y1 - 20), (cx + 36, y1 - 60), (cx + 36, y0), (cx - 36, y0)]), min(1, f * 2), 8, INK)
        h = (y1 - y0) * (0.35 + 0.15 * np.sin(t * 2))
        capa.relleno([(cx - 18, y1 - h), (cx + 18, y1 - h), (cx + 18, y1 + 10), (cx - 18, y1 + 10)], ROJO, 0.7 * min(1, f * 3))
    return F(fn, (cx - 100, y0, cx + 100, y1 + 60), t0, t1)


def lam_boca(e):
    it = titulo("Tres cosas que sabemos y una que no", e, size=100)
    pp = craneo_partes(200, 360, 1100)
    it += craneo(200, 360, 1100, _t(e, 0, 0.5), _t(e, 0, 3.0), partes=("craneo", "orbita", "narina", "dientes", "mandibula"), wl=8)
    it.append(T("1  dientes diferenciados", 1400, 420, 76, _t(e, 0, 3.5), _t(e, 0, 5.5), col=INK, rot=-1))
    it.append(CK(1350, 400, 34, _t(e, 0, 5.0), _t(e, 0, 5.6)))
    it.append(S(pp["ventana"], _t(e, 1, 0.5), _t(e, 1, 1.5), w=9, col=ROJO, cerrado=True))
    it.append(R(pp["ventana"], _t(e, 1, 1.2), _t(e, 1, 2.2), col=AMAR, alpha=0.85, marcador=True))
    it.append(FL((560, 700), (440, 640), _t(e, 1, 2.0), _t(e, 1, 2.6), col=ROJO))
    it.append(T("2  ventanas enormes", 1400, 620, 76, _t(e, 1, 2.2), _t(e, 1, 4.2), col=INK, rot=-1))
    it.append(CK(1350, 600, 34, _t(e, 1, 4.0), _t(e, 1, 4.6)))
    it.append(T("más ventana, más mordisco", 1400, 720, 58, _t(e, 1, 5.0), _t(e, 1, 7.0), col=GRIS, rot=-1))
    it.append(T("3  parientes camino al calor propio", 1400, 860, 70, _t(e, 2, 0.3), _t(e, 2, 3.0), col=INK, rot=-1))
    it.append(CK(1350, 840, 34, _t(e, 2, 2.8), _t(e, 2, 3.4)))
    it.append(_termometro(2290, 940, 1190, _t(e, 2, 3.5), _f(e, 2, 1.0)))
    it.append(T("¿y Vetusodon? ni un estudio", 1330, 1150, 76, _t(e, 2, 4.5), _t(e, 2, 7.5), col=ROJO, rot=-2))
    it.append(T("?", 2395, 1090, 190, _t(e, 2, 5.5), _t(e, 2, 6.5), col=ROJO, rot=5))
    return it


# ------------------------------------------------------------------ 28b · el peor día en números
def _fila_celdas(y, n_muertas, medio, t0, t1, x0=1290, cw=96, gap=12, alto=92):
    """10 celdas = 10 de cada 10; las primeras `n_muertas` se tachan en rojo; `medio` = celda parcial (hasta 9/10)."""
    o = []
    for k in range(10):
        xa = x0 + k * (cw + gap)
        o.append(RC(xa, y - alto / 2, xa + cw, y + alto / 2, t0 + (t1 - t0) * k / 10.0 * 0.5, t0 + (t1 - t0) * (k + 1) / 10.0 * 0.5 + 0.1, w=6, col=INK, jit=1.5))
    for k in range(n_muertas):
        xa = x0 + k * (cw + gap)
        ta = t0 + (t1 - t0) * (0.5 + 0.5 * k / max(n_muertas, 1))
        o.append(R([(xa, y - alto / 2), (xa + cw, y - alto / 2), (xa + cw, y + alto / 2), (xa, y + alto / 2)], ta, ta + 0.35, col=ROJO, alpha=0.7))
    if medio:
        xa = x0 + n_muertas * (cw + gap)
        ta = t1 - 0.2
        o.append(R([(xa, y - alto / 2), (xa + cw * 0.5, y - alto / 2), (xa + cw * 0.5, y + alto / 2), (xa, y + alto / 2)], ta, ta + 0.4, col=ROJO, alpha=0.7))
    return o


def lam_barras(e):
    it = titulo("El peor día en números", e)
    it.append(T("la peor extinción de la historia", 1180, 215, 76, _t(e, 0, 2.2), _t(e, 0, 5.0), col=ROJO, rot=-1))
    filas = [(470, "especies del mar", 8, True, "8 a 9 de cada 10", 0.3),
             (650, "vertebrados terrestres (familias)", 7, False, "7 de cada 10", 4.6),
             (830, "insectos (géneros)", 8, False, "más de 8 de cada 10", 8.8)]
    for y, nom, nm, med, lab, off in filas:
        t0 = _t(e, 1, off)
        it.append(T(nom, 200, y + 14, 62, t0, t0 + 1.6, col=INK, rot=-1))
        it += _fila_celdas(y, nm, med, t0 + 0.2, t0 + 3.4)
        it.append(T(lab, 1290, y + 104, 54, t0 + 2.6, t0 + 4.0, col=ROJO, rot=-1))
    # colectivo con 10 familias, bajan 7
    bx, by, bw, bh = 520, 1000, 1500, 200
    t0 = _t(e, 2, 0.2)
    it.append(RC(bx, by, bx + bw, by + bh, t0, t0 + 1.4, w=8, col=INK))
    it.append(S([(bx, by + 40), (bx + bw, by + 40)], t0 + 0.6, t0 + 1.4, w=6, col=INK))
    for ex in (bx + 220, bx + bw - 220):
        it.append(E(ex, by + bh, 46, 46, t0 + 0.8, t0 + 1.4, w=8, col=INK, jit=1.0))
    it.append(T("colectivo", bx + 20, by - 30, 62, t0, t0 + 1.0, col=GRIS, rot=-1))
    ventanas = []
    for k in range(10):
        vx = bx + 60 + k * 140
        ventanas.append(vx)
        it.append(RC(vx, by + 60, vx + 100, by + 160, t0 + 1.0 + 0.08 * k, t0 + 1.4 + 0.08 * k, w=5, col=GRIS, jit=1.0))
        it.append(E(vx + 50, by + 110, 22, 22, t0 + 1.8 + 0.08 * k, t0 + 2.2 + 0.08 * k, w=6, col=INK, jit=1.0))
    it.append(T("10 familias", bx + bw - 330, by - 30, 62, t0 + 2.6, t0 + 3.6, col=INK, rot=-1))
    for k in range(7):
        vx = ventanas[k]
        ta = _t(e, 2, 3.0 + 0.45 * k)
        it.append(FL((vx + 50, by + bh + 90), (vx + 50, by + bh + 170), ta, ta + 0.4, w=6, col=ROJO, cabeza=26))
        it.append(S([(vx + 20, by + 80), (vx + 80, by + 140)], ta, ta + 0.2, w=7, col=ROJO, jit=0))
    it.append(T("bajan 7", bx + bw + 40, by + 120, 90, _t(e, 2, 6.2), _t(e, 2, 6.9), col=ROJO, rot=-3))
    it.append(T("y no es la hora pico", 1500, 1340, 66, _f(e, 2, 0.82), _f(e, 2, 1.0), col=GRIS, rot=-1))
    return it


# ------------------------------------------------------------------ 29 · Trampas Siberianas
ARG_LL = [(-67.0, -22.9), (-66.2, -22.1), (-65.0, -22.1), (-64.3, -22.8), (-62.6, -22.2), (-60.0, -24.0), (-57.6, -25.3), (-55.9, -27.3),
          (-54.6, -25.6), (-53.7, -26.2), (-53.8, -27.2), (-55.7, -28.2), (-57.6, -30.2), (-58.2, -32.5), (-58.4, -33.9), (-58.4, -34.5),
          (-57.5, -35.3), (-57.1, -36.3), (-56.7, -36.9), (-57.5, -38.1), (-59.0, -38.7), (-62.1, -39.0), (-62.3, -40.4), (-64.9, -41.0),
          (-63.8, -42.2), (-65.2, -43.3), (-65.7, -45.0), (-67.6, -46.5), (-65.8, -47.7), (-67.6, -49.3), (-68.4, -50.2), (-69.2, -51.6),
          (-68.4, -52.3), (-69.0, -52.0), (-71.9, -51.0), (-72.6, -50.0), (-72.3, -49.0), (-72.0, -47.5), (-71.5, -46.0), (-71.8, -44.0),
          (-71.6, -42.0), (-71.8, -40.5), (-71.1, -38.0), (-70.4, -36.0), (-70.1, -34.5), (-69.9, -32.7), (-70.0, -30.0), (-69.0, -29.0),
          (-68.6, -27.0), (-68.3, -24.5)]
TDF_LL = [(-68.6, -52.7), (-66.4, -53.7), (-65.3, -54.7), (-68.6, -54.9)]


def _arg(x0=330, y0=380, kx=24.5, ky=31.0):
    f = lambda ll: [(x0 + (lo + 73.6) * kx, y0 + (-22.1 - la) * ky) for lo, la in ll]
    return f(ARG_LL), f(TDF_LL)


def lam_lava(e):
    it = titulo("Trampas Siberianas", e)
    # (1) fisura con chorros de lava (arriba a la derecha)
    gy, cx = 800, 1900
    it.append(S([(1250, gy), (cx - 20, gy), (cx + 10, gy + 70), (cx - 25, gy + 150)], _t(e, 0, 0.6), _t(e, 0, 2.2), w=8, col=INK))
    it.append(S([(cx + 40, gy), (2400, gy)], _t(e, 0, 0.6), _t(e, 0, 2.2), w=8, col=INK))
    it.append(S([(cx + 10, gy + 70), (cx + 40, gy)], _t(e, 0, 1.6), _t(e, 0, 2.2), w=8, col=INK))
    for k, (dx, hy) in enumerate([(-120, 330), (-50, 430), (30, 380), (110, 340), (190, 470)]):
        ta = _t(e, 0, 2.0 + 0.35 * k)
        arco = spline([(cx + 5, gy), (cx + dx * 0.5 + 5, gy - hy * 0.85), (cx + dx + 20, gy - hy), (cx + dx * 1.6, gy - hy * 0.55), (cx + dx * 2.0, gy - 40)])
        it.append(S(arco, ta, ta + 0.7, w=14, col=ROJO, jit=2.0, alpha=0.85))
    it.append(R([(cx - 40, gy), (cx - 30, gy - 260), (cx + 20, gy - 420), (cx + 70, gy - 260), (cx + 50, gy)], _t(e, 0, 3.2), _t(e, 0, 4.6), col=ROJO, alpha=0.55, marcador=True))
    it.append(T("2 a 7 millones", 1180, 340, 66, _t(e, 0, 4.8), _t(e, 0, 6.6), col=ROJO, rot=-2))
    it.append(T("de km³ de lava", 1180, 420, 66, _t(e, 0, 6.0), _t(e, 0, 8.0), col=ROJO, rot=-2))
    it.append(T("durante cientos de miles de años", 1250, 910, 58, _t(e, 0, 7.8), _t(e, 0, 10.5), col=INK, rot=-1))
    it.append(T("Para el Karoo, es el final", 1250, 240, 74, _t(e, 3, 0.6), _t(e, 3, 3.6), col=ROJO, rot=-2))
    # (2) Argentina cubierta de lava
    cont, tdf = _arg()
    ta0, ta1 = _t(e, 1, 0.2), _t(e, 1, 2.6)
    it.append(S(spline(cont, True, 4), ta0, ta1, w=7, col=INK, cerrado=True, jit=1.5))
    it.append(S(tdf, ta1 - 0.6, ta1 + 0.3, w=7, col=INK, cerrado=True, jit=1.0))
    it.append(R(cont, _t(e, 1, 3.0), _t(e, 1, 5.4), col=ROJO, alpha=0.62, marcador=True))
    it.append(R(tdf, _t(e, 1, 5.0), _t(e, 1, 5.8), col=ROJO, alpha=0.62, marcador=True))
    it.append(T("Argentina", 880, 560, 70, _t(e, 1, 0.4), _t(e, 1, 1.6), col=INK, rot=-2))
    it.append(T("Jujuy", 700, 360, 56, _t(e, 1, 4.6), _t(e, 1, 5.4), col=GRIS, rot=-1))
    it.append(T("Tierra del Fuego", 640, 1415, 56, _t(e, 1, 5.4), _t(e, 1, 6.6), col=GRIS, rot=-1))
    # regla de 1 km: bloque de lava vs. edificio más alto (828 m)
    gx, base = 720, 1380
    it.append(S([(gx, base), (gx + 330, base)], _t(e, 1, 3.8), _t(e, 1, 4.4), w=7, col=INK, jit=1.0))
    it.append(RC(gx + 20, base - 300, gx + 150, base, _t(e, 1, 4.2), _t(e, 1, 5.6), w=6, col=ROJO, jit=1.2))
    it.append(R([(gx + 20, base - 300), (gx + 150, base - 300), (gx + 150, base), (gx + 20, base)], _t(e, 1, 5.2), _t(e, 1, 6.0), col=ROJO, alpha=0.55, marcador=True))
    it.append(LL(gx - 10, base - 300, base, _t(e, 1, 5.6), _t(e, 1, 6.4), ancho=-38, w=6, col=INK))
    it.append(T("1 km de lava", gx - 30, base - 340, 62, _t(e, 1, 5.8), _t(e, 1, 6.8), col=ROJO, rot=-2))
    burj = [(gx + 210, base), (gx + 215, base - 120), (gx + 225, base - 170), (gx + 232, base - 215), (gx + 238, base - 248), (gx + 244, base - 215), (gx + 252, base - 170),
            (gx + 262, base - 120), (gx + 268, base)]
    it.append(S(burj, _t(e, 1, 6.2), _t(e, 1, 7.0), w=6, col=GRIS, jit=0.8, cerrado=True))
    it.append(T("más alto: 828 m", gx + 190, base - 285, 46, _t(e, 1, 6.8), _t(e, 1, 7.6), col=GRIS, rot=-1))
    # (3) gases y calor (abajo a la derecha)
    for k, (txt, y) in enumerate([("CO₂", 1100), ("azufre", 1180), ("metano", 1260)]):
        ta = _t(e, 2, 0.6 + 0.9 * k)
        it.append(T(txt, 1330, y, 72, ta, ta + 0.8, col=INK, rot=-2))
        it.append(FL((1330 + len(txt) * 28 + 70, y - 24), (1330 + len(txt) * 28 + 190, y - 70), ta + 0.5, ta + 0.9, w=6, col=GRIS, cabeza=24))
        for j in range(3):
            it.append(E(1330 + len(txt) * 28 + 230 + 40 * j, y - 80 - 24 * j, 14 + 4 * j, 14 + 4 * j, ta + 0.7 + 0.1 * j, ta + 1.0 + 0.1 * j, w=4, col=GRIS, jit=0.5))
    it.append(_termometro(2260, 970, 1230, _t(e, 2, 3.6), _f(e, 2, 0.9)))
    it.append(T("+6 a 8 °C", 2110, 1350, 62, _t(e, 2, 7.5), _t(e, 2, 9.5), col=ROJO, rot=-2))
    it.append(T("en el mar tropical", 2090, 1410, 44, _t(e, 2, 8.5), _t(e, 2, 10.5), col=GRIS, rot=-1))
    # conodonte: «dientecito» marino (zona central, entre Argentina y la fisura)
    cx0, cy0 = 920, 700
    dient = [(cx0, cy0), (cx0 + 40, cy0 - 20)] + [(cx0 + 40 + 16 * i, cy0 - 20 - (4 if i % 2 else 15)) for i in range(1, 8)] + [(cx0 + 170, cy0 - 14), (cx0 + 205, cy0 + 8)]
    it.append(S(dient, _t(e, 2, 10.5), _t(e, 2, 12.5), w=6, col=OCRE, jit=0.8))
    it.append(T("conodontes: dientes de bichitos marinos", 880, 760, 48, _t(e, 2, 11.5), _t(e, 2, 14.5), col=OCRE, rot=-1))
    it.append(T("¿qué vino primero? se discute", 1330, 1340, 50, _t(e, 2, 14.5), _t(e, 2, 17.5), col=GRIS, rot=-1))
    return it


# ------------------------------------------------------------------ 30b · los trilobites
def _trilobite(cx, cy, L, t0, t1):
    """Trilobites vistos desde arriba: escudo cefálico, 9 segmentos, pigidio, dos ojos."""
    W = L * 0.55
    segs = []
    n = 9

    def fn(capa, t, f):
        ff = min(1.0, f * 1.15)
        cab = _elipse_pts(cx, cy - L * 0.34, W * 0.5, L * 0.16, 30, np.pi, 2 * np.pi)
        capa.tinta(cab, min(1, ff * 3), 8, INK)
        capa.tinta([(cx - W * 0.5, cy - L * 0.34), (cx - W * 0.46, cy + L * 0.25), (cx - W * 0.2, cy + L * 0.42), (cx, cy + L * 0.47),
                    (cx + W * 0.2, cy + L * 0.42), (cx + W * 0.46, cy + L * 0.25), (cx + W * 0.5, cy - L * 0.34)], max(0, min(1, (ff - 0.1) * 1.6)), 8, INK)
        for k in range(n):
            yk = cy - L * 0.30 + k * L * 0.062
            hw = W * (0.5 - 0.003 * k * 6) * (1 - 0.35 * (k / n) ** 2)
            capa.tinta([(cx - hw, yk), (cx - hw * 0.18, yk + 6), (cx + hw * 0.18, yk + 6), (cx + hw, yk)], max(0, min(1, (ff - 0.25 - 0.04 * k) * 4)), 5, INK, 0.85)
        capa.tinta([(cx - W * 0.17, cy - L * 0.34), (cx - W * 0.14, cy + L * 0.30)], max(0, min(1, (ff - 0.3) * 2)), 6, GRIS)
        capa.tinta([(cx + W * 0.17, cy - L * 0.34), (cx + W * 0.14, cy + L * 0.30)], max(0, min(1, (ff - 0.3) * 2)), 6, GRIS)
        for sg in (-1, 1):
            capa.tinta(_elipse_pts(cx + sg * W * 0.30, cy - L * 0.36, W * 0.07, W * 0.045, 12), max(0, min(1, (ff - 0.6) * 4)), 5, INK)
        if ff > 0.7:
            k = (ff - 0.7) / 0.3
            cuerpo = [(cx - W * 0.5, cy - L * 0.34), (cx - W * 0.46, cy + L * 0.25), (cx - W * 0.2, cy + L * 0.42), (cx, cy + L * 0.47),
                      (cx + W * 0.2, cy + L * 0.42), (cx + W * 0.46, cy + L * 0.25), (cx + W * 0.5, cy - L * 0.34)] + list(cab[::-1])
            capa.relleno(cuerpo, INK, 0.13 * k)
    return F(fn, (cx - W * 0.6, cy - L * 0.55, cx + W * 0.6, cy + L * 0.55), t0, t1)


def lam_trilobite(e):
    it = titulo("Los trilobites se despiden", e, size=106)
    it.append(_trilobite(720, 860, 1000, _t(e, 0, 0.4), _t(e, 0, 5.0)))
    it.append(T("trilobites", 1250, 520, 100, _t(e, 0, 1.5), _t(e, 0, 3.0), col=INK, rot=-2))
    it.append(T("«cochinillas gigantes» del mar", 1250, 620, 62, _t(e, 0, 3.5), _t(e, 0, 6.0), col=GRIS, rot=-1))
    ta = _t(e, 0, 6.5)
    it.append(FL((1250, 760), (2300, 760), ta, ta + 2.5, w=8, col=INK, cabeza=40))
    it.append(T("casi 300 millones de años en los océanos", 1250, 850, 60, _t(e, 0, 7.5), _t(e, 0, 10.5), col=OCRE, rot=-1))
    for c in CR(720, 860, 420, _t(e, 1, 0.6), _t(e, 1, 2.0), w=22, col=ROJO):
        it.append(c)
    it.append(T("extinguidos. Para siempre.", 1250, 960, 74, _t(e, 1, 1.5), _t(e, 1, 4.0), col=ROJO, rot=-2))
    for k, (g, nom) in enumerate([("🪸", "corales"), ("🐚", "moluscos"), ("🐟", "peces")]):
        x = 1330 + 330 * k
        ta = _t(e, 1, 4.0 + 1.1 * k)
        it.append(GL(g, x, 1090, 150, ta, ta + 0.6, col=INK))
        it.append(T(nom, x - 80, 1210, 52, ta + 0.2, ta + 0.9, col=GRIS, rot=-1))
        for c in CR(x, 1090, 90, ta + 0.6, ta + 1.0, w=10, col=ROJO):
            it.append(c)
    ta = _t(e, 1, 8.0)
    for k in range(3):
        it.append(S(spline([(1250, 1290 + 18 * k), (1400, 1270 + 18 * k), (1550, 1310 + 18 * k), (1700, 1280 + 18 * k)]), ta + 0.2 * k, ta + 0.8 + 0.2 * k, w=5, col=AZUL, alpha=0.7))
    it.append(T("sin oxígeno (O₂)", 1750, 1330, 56, ta + 0.5, ta + 1.8, col=AZUL, rot=-2))
    return it


# ------------------------------------------------------------------ 33 · pariente, no abuelo
def lam_arbol(e):
    it = titulo("Pariente, no abuelo", e)
    base = (1500, 1390)
    tr = [base, (1500, 1250), (1495, 1120)]
    ramas = [  # (puntos, línea, offset, color, etiqueta, pos-etiqueta, cortada)
        (tr, 0, 0.6, INK, None, None, False),
        ([(1495, 1120), (1560, 960), (1650, 780), (1780, 600), (1880, 460)], 0, 2.0, VERDE, "mamíferos (vos)", (1930, 480), False),
        ([(1560, 960), (1460, 820), (1400, 660), (1390, 520)], 0, 4.8, ROJO, "Vetusodon", (1130, 500), True),
        ([(1495, 1120), (1360, 1040), (1230, 990), (1120, 900)], 2, 3.2, GRIS, "dicinodontes", (760, 900), True),
        ([(1650, 780), (1800, 760), (1930, 700), (2060, 690)], 2, 4.2, GRIS, "Cynognathus", (2040, 650), True),
        ([(1560, 960), (1700, 940), (1860, 910), (2000, 920)], 2, 5.0, GRIS, "Thrinaxodon", (1930, 990), True),
        ([(1780, 600), (1700, 520), (1640, 430), (1620, 370)], 2, 6.0, GRIS, "Probainognathus", (1090, 340), True),
        ([(1495, 1120), (1430, 1180), (1330, 1230), (1250, 1330)], 2, 7.0, GRIS, "otras ramas", (880, 1380), True),
    ]
    for pts, li, off, col, lab, pos, cort in ramas:
        ta = _t(e, li, off)
        sp = spline(pts)
        it.append(S(sp, ta, ta + (1.2 if li == 0 and off > 1 else 1.5), w=26 if col == INK else 14, col=col if col != GRIS else INK, jit=2.0, alpha=0.85 if col != GRIS else 0.55))
        if lab:
            it.append(T(lab, pos[0], pos[1], 60, ta + 0.9, ta + 1.9, col=col, rot=-2))
        if cort:
            x, y = pts[-1]
            for c in CR(x, y, 22, ta + 1.2, ta + 1.7, w=9, col=ROJO):
                it.append(c)
    it.append(T("un primo, de una rama cercana", 200, 620, 66, _t(e, 0, 3.5), _t(e, 0, 6.5), col=ROJO, rot=-2))
    it.append(FL((560, 560), (1100, 480), _t(e, 0, 5.8), _t(e, 0, 6.6), w=7, col=ROJO))
    it.append(T("?", 1460, 640, 220, _t(e, 1, 1.0), _t(e, 1, 2.0), col=ROJO, rot=6))
    it.append(T("¿dónde va? la ciencia discute", 200, 730, 66, _t(e, 1, 0.8), _t(e, 1, 4.0), col=GRIS, rot=-1))
    lx = 260
    it.append(T("no fue una escalera", 200, 960, 66, _t(e, 2, 1.8), _t(e, 2, 4.0), col=ROJO, rot=-1))
    it.append(S([(lx, 1010), (lx, 1380)], _t(e, 2, 0.4), _t(e, 2, 1.2), w=8, col=INK, jit=1.0))
    it.append(S([(lx + 150, 1010), (lx + 150, 1380)], _t(e, 2, 0.8), _t(e, 2, 1.6), w=8, col=INK, jit=1.0))
    for k in range(5):
        y = 1060 + k * 75
        it.append(S([(lx, y), (lx + 150, y)], _t(e, 2, 1.0 + 0.15 * k), _t(e, 2, 1.3 + 0.15 * k), w=7, col=INK, jit=1.0))
    for c in CR(lx + 75, 1195, 150, _t(e, 2, 2.2), _t(e, 2, 3.4), w=16, col=ROJO):
        it.append(c)
    it.append(T("fue un arbusto", 620, 1260, 90, _t(e, 2, 6.0), _t(e, 2, 8.0), col=VERDE, rot=-3))
    return it


# ------------------------------------------------------------------ 33b · una cifra para tu cabeza
def lam_tiempo_oido(e):
    it = titulo("Una cifra para tu cabeza", e, size=108)
    y = 560
    it.append(FL((300, y), (2260, y), _t(e, 0, 0.6), _t(e, 0, 3.2), w=9, col=INK, cabeza=44))
    it.append(T("último Vetusodon", 200, y + 90, 60, _t(e, 0, 2.5), _t(e, 0, 4.2), col=INK, rot=-2))
    it.append(T("primeros mamíferos", 1780, y + 90, 60, _t(e, 0, 4.0), _t(e, 0, 5.6), col=VERDE, rot=-2))
    for k in range(12):                                  # tic… tac… cada ~3 millones de años
        x = 340 + k * 150
        ta = _t(e, 0, 4.4 + 0.45 * k)
        it.append(S([(x, y - 26), (x, y + 26)], ta, ta + 0.2, w=8, col=GRIS, jit=0))
    it.append(S([(300, y - 100), (300, y - 40)], _t(e, 0, 6.0), _t(e, 0, 6.4), w=7, col=ROJO, jit=0))
    it.append(S([(2260, y - 100), (2260, y - 40)], _t(e, 0, 7.0), _t(e, 0, 7.4), w=7, col=ROJO, jit=0))
    it.append(S([(300, y - 70), (2260, y - 70)], _t(e, 0, 6.0), _t(e, 0, 7.4), w=7, col=ROJO, jit=1.0))
    it.append(T("30 a 50 millones de años", 760, y - 100, 84, _t(e, 0, 6.8), _t(e, 0, 9.0), col=ROJO, rot=-1))
    # tres cambios chiquitos
    xs = [250, 1000, 1760]
    ta = _t(e, 1, 0.4)
    # (1) diente que se achica
    d1 = [(xs[0], 960), (xs[0] + 40, 790), (xs[0] + 90, 960)]
    d2 = [(xs[0] + 250, 960), (xs[0] + 270, 890), (xs[0] + 295, 960)]
    it.append(S(d1, ta, ta + 0.9, w=8, col=INK, cerrado=True))
    it.append(FL((xs[0] + 120, 920), (xs[0] + 220, 930), ta + 0.8, ta + 1.4, w=7, col=GRIS, cabeza=26))
    it.append(S(d2, ta + 1.3, ta + 1.9, w=8, col=INK, cerrado=True))
    it.append(T("un diente que se achica", xs[0] - 20, 1060, 54, ta + 0.6, ta + 2.2, col=GRIS, rot=-1))
    # (2) hueso que se acomoda
    tb = _t(e, 1, 3.2)
    it.append(E(xs[1] + 40, 880, 40, 28, tb, tb + 0.7, w=8, col=INK))
    it.append(FL((xs[1] + 100, 870), (xs[1] + 340, 800), tb + 0.6, tb + 1.2, w=7, col=GRIS, cabeza=26))
    it.append(E(xs[1] + 390, 790, 20, 14, tb + 1.1, tb + 1.7, w=8, col=INK))
    it.append(T("un hueso que se acomoda", xs[1] - 20, 1060, 54, tb + 0.5, tb + 2.2, col=GRIS, rot=-1))
    # (3) paladar que se cierra
    tc = _t(e, 1, 5.8)
    it.append(S([(xs[2], 860), (xs[2] + 170, 860)], tc, tc + 0.6, w=10, col=INK, jit=1.0))
    it.append(S([(xs[2] + 250, 860), (xs[2] + 420, 860)], tc + 0.4, tc + 1.0, w=10, col=INK, jit=1.0))
    it.append(FL((xs[2] + 190, 810), (xs[2] + 240, 810), tc + 0.9, tc + 1.3, w=6, col=GRIS, cabeza=18))
    it.append(S([(xs[2] + 170, 862), (xs[2] + 250, 862)], tc + 1.3, tc + 1.7, w=10, col=ROJO, jit=0.5))
    it.append(T("un paladar que se cierra", xs[2] - 40, 1060, 54, tc + 0.6, tc + 2.2, col=GRIS, rot=-1))
    # nadie lo planeó… hoy escuchás una canción
    it.append(T("Nadie lo planeó. Nadie lo supo.", 200, 1230, 82, _t(e, 2, 0.3), _t(e, 2, 3.5), col=INK, rot=-1))
    it.append(T("Hoy, cada canción que escuchás usa el resultado.", 200, 1350, 66, _t(e, 2, 4.2), _t(e, 2, 8.0), col=ROJO, rot=-1))
    oreja = spline([(2020, 1190), (2050, 1135), (2115, 1130), (2152, 1190), (2146, 1262), (2112, 1322), (2088, 1372), (2050, 1362), (2034, 1330)])
    it.append(S(oreja, _t(e, 2, 3.8), _t(e, 2, 5.5), w=8, col=INK))
    it.append(S(spline([(2056, 1196), (2092, 1172), (2118, 1212), (2108, 1262), (2078, 1300)]), _t(e, 2, 5.0), _t(e, 2, 5.8), w=6, col=INK))
    it.append(E(2064, 1252, 13, 13, _t(e, 2, 5.6), _t(e, 2, 6.0), w=5, col=INK, jit=0))
    it.append(GL("🎵", 2290, 1180, 110, _t(e, 2, 6.0), _t(e, 2, 6.8), col=ROJO))
    it.append(GL("🎶", 2330, 1330, 100, _t(e, 2, 6.6), _t(e, 2, 7.4), col=ROJO))
    return it


# ------------------------------------------------------------------ 34a · el clímax: de la mandíbula al oído
CAB_PERFIL = [(15, 130), (18, 100), (5, 80), (2, 55), (10, 30), (30, 8), (55, 2), (78, 10), (88, 28), (92, 38), (100, 50), (94, 56), (96, 62), (92, 66),
              (94, 72), (88, 86), (78, 92), (60, 95), (55, 105), (58, 130)]


def _cabeza_humana(ox, oy, s):
    return spline([(ox + a * s, oy + b * s) for a, b in CAB_PERFIL])


def _centro(pts):
    p = np.asarray(pts, np.float32)
    return float(p[:, 0].mean()), float(p[:, 1].mean())


def _viaje_huesos(ruta, t0, t1, c_art, c_cua):
    """Dos huesitos (articular y cuadrado) que se achican mientras viajan de la bisagra al oído."""
    ruta = np.asarray(ruta, np.float32)
    seg = np.hypot(*np.diff(ruta, axis=0).T)
    cum = np.concatenate([[0], np.cumsum(seg)]) / seg.sum()

    def pos(k):
        i = int(np.clip(np.searchsorted(cum, k) - 1, 0, len(ruta) - 2))
        a = (k - cum[i]) / max(cum[i + 1] - cum[i], 1e-6)
        return ruta[i] + (ruta[i + 1] - ruta[i]) * a

    def fn(capa, t, f):
        e_ = f * f * (3 - 2 * f)
        sc = 1.0 - 0.62 * e_
        capa.tinta(ruta, e_, 4, GRIS, 0.35)
        for dk, (cx, cy), nom in ((0.0, c_art, "a"), (0.07, c_cua, "c")):
            k = float(np.clip(e_ * (1 + 0.07) - dk, 0, 1))
            p = pos(k)
            rx, ry = 38 * sc, 30 * sc
            el = _elipse_pts(p[0], p[1] + (0 if nom == "a" else -rx * 0.9), rx, ry, 24)
            capa.relleno(el, AMAR, 0.85)
            capa.tinta(el, 1.0, max(3, 8 * sc), INK, 0.9, True)
    return F(fn, (900, 500, 2020, 900), t0, t1)


def _vibra(x, y0, y1, t0, t1, amp=18):
    def fn(capa, t, f):
        ys = np.linspace(y0, y1, 24)
        w = amp * np.sin(t * 38.0) * np.sin((ys - y0) / (y1 - y0) * np.pi)
        capa.tinta(np.stack([x + w, ys], 1), 1.0, 9, ROJO, 0.9)
    return F(fn, (x - 40, y0, x + 40, y1), t0, t1)


def _onda_sonido(cx, cy, t0, t1, radios=(90, 140, 190)):
    o = []
    for k, r in enumerate(radios):
        o.append(S(_elipse_pts(cx, cy, r, r, 18, np.pi * 0.78, np.pi * 1.22), t0 + 0.25 * k, t0 + 0.7 + 0.25 * k, w=7, col=AZUL, alpha=0.8, jit=0))
    return o


def lam_oido(e):
    it = titulo("Lo que te guardé", e)
    SX, SY, SW = 110, 330, 1000
    P_ = craneo_partes(SX, SY, SW, flip=True)
    it += craneo(SX, SY, SW, _t(e, 0, 1.2), _t(e, 0, 5.0), partes=("craneo", "orbita", "narina", "dientes", "mandibula"), wl=8, flip=True)
    c_art, c_cua = _centro(P_["articular"]), _centro(P_["cuadrado"])
    # --- 1) la bisagra: articular + cuadrado
    ta = _t(e, 1, 1.0)
    it.append(T("mandíbula de varios huesos", 110, 1040, 58, ta - 0.4, ta + 2.2, col=GRIS, rot=-1))
    it.append(S(P_["dentario"], ta, ta + 1.4, w=9, col=OCRE, cerrado=True))
    it.append(R(P_["articular"], _t(e, 1, 4.8), _t(e, 1, 5.6), col=AMAR, alpha=0.9, marcador=True))
    it.append(R(P_["cuadrado"], _t(e, 1, 5.4), _t(e, 1, 6.2), col=AMAR, alpha=0.9, marcador=True))
    it.append(S(P_["articular"], _t(e, 1, 4.8), _t(e, 1, 5.6), w=7, col=ROJO, cerrado=True, jit=0.8))
    it.append(S(P_["cuadrado"], _t(e, 1, 5.4), _t(e, 1, 6.2), w=7, col=ROJO, cerrado=True, jit=0.8))
    it.append(FL((c_art[0] - 150, 870), (c_art[0] - 6, c_art[1] + 28), _t(e, 1, 5.0), _t(e, 1, 5.8), w=7, col=ROJO, cabeza=28))
    it.append(T("articular", c_art[0] - 400, 925, 56, _t(e, 1, 5.4), _t(e, 1, 6.5), col=ROJO, rot=-2))
    it.append(FL((c_cua[0] + 150, 870), (c_cua[0] + 22, c_cua[1] + 24), _t(e, 1, 6.0), _t(e, 1, 6.8), w=7, col=ROJO, cabeza=28))
    it.append(T("cuadrado", c_cua[0] + 120, 925, 56, _t(e, 1, 6.2), _t(e, 1, 7.3), col=ROJO, rot=-2))
    it.append(T("= la bisagra de la boca", 110, 1115, 66, _t(e, 1, 8.0), _t(e, 1, 11.0), col=INK, rot=-1))
    # --- 2) la bisagra se muda; los huesitos viajan al oído
    nx, ny = SX + (100 - 38) * SW / 100, SY + 36 * SW / 100
    it.append(E(nx, ny, 26, 26, _t(e, 2, 0.8), _t(e, 2, 1.6), w=9, col=VERDE))
    it.append(FL((nx + 4, 352), (nx + 4, ny - 36), _t(e, 2, 1.3), _t(e, 2, 2.0), w=7, col=VERDE, cabeza=28))
    it.append(T("articulación nueva", nx - 270, 338, 58, _t(e, 2, 1.8), _t(e, 2, 3.4), col=VERDE, rot=-2))
    CX, CY, CS = 1750, 330, 5.6
    it.append(S(_cabeza_humana(CX, CY, CS), _t(e, 2, 4.0), _t(e, 2, 6.0), w=8, col=INK))
    ex, ey = CX + 28 * CS, CY + 58 * CS
    oreja = spline([(ex - 18, ey - 70), (ex - 54, ey - 26), (ex - 48, ey + 44), (ex - 6, ey + 80), (ex + 32, ey + 52), (ex + 34, ey - 34), (ex + 6, ey - 74), (ex - 18, ey - 70)])
    it.append(S(oreja, _t(e, 2, 5.5), _t(e, 2, 6.8), w=8, col=INK))
    it.append(S(spline([(ex - 4, ey - 44), (ex - 26, ey - 6), (ex - 12, ey + 36), (ex + 12, ey + 16)]), _t(e, 2, 6.4), _t(e, 2, 7.2), w=6, col=INK))
    ruta = spline([(c_art[0], c_art[1]), (c_art[0] + 70, c_art[1] - 190), (1250, 520), (1600, 560), (ex - 14, ey + 4)])
    it.append(_viaje_huesos(ruta, _t(e, 2, 7.4), _t(e, 2, 12.4), c_art, c_cua))
    it.append(T("se achicaron…", 1180, 350, 62, _t(e, 2, 9.0), _t(e, 2, 11.0), col=OCRE, rot=-2))
    it.append(T("…y se fueron al oído", 1180, 425, 62, _t(e, 2, 11.0), _f(e, 2, 1.0), col=OCRE, rot=-2))
    # --- 3) martillo, yunque, estribo (recuadro ampliado)
    rx0, ry0, rx1, ry1 = 860, 1000, 1760, 1410
    it.append(RC(rx0, ry0, rx1, ry1, _t(e, 3, 0.1), _t(e, 3, 1.1), w=6, col=GRIS, jit=1.5))
    it.append(S([(ex - 14, ey + 82), (rx1 - 20, ry0)], _t(e, 3, 0.1), _t(e, 3, 1.0), w=4, col=GRIS, jit=0, alpha=0.7))
    it.append(S([(ex - 50, ey + 40), (rx1 - 200, ry0)], _t(e, 3, 0.1), _t(e, 3, 1.0), w=4, col=GRIS, jit=0, alpha=0.7))
    my = 1190
    mx, yx, yy, sx_, sy_ = 1090, 1290, 1170, 1470, 1210
    it.append(S(spline([(rx0 + 50, my - 100), (rx0 + 72, my), (rx0 + 50, my + 100)]), _t(e, 3, 0.8), _t(e, 3, 1.5), w=7, col=INK))
    it.append(T("tímpano", rx0 + 10, ry1 - 24, 48, _t(e, 3, 1.2), _t(e, 3, 2.0), col=GRIS, rot=-1))
    mar = [(mx - 70, my - 6), (mx - 20, my - 34), (mx + 40, my - 18), (mx + 70, my + 10), (mx + 30, my + 34), (mx - 30, my + 20)]
    it.append(S(spline(mar, True), _t(e, 3, 1.8), _t(e, 3, 3.0), w=7, col=INK, cerrado=True))
    it.append(R(mar, _t(e, 3, 3.0), _t(e, 3, 3.6), col=AMAR, alpha=0.9, marcador=True))
    it.append(T("martillo", mx - 70, ry1 - 24, 48, _t(e, 3, 3.0), _t(e, 3, 3.8), col=ROJO, rot=-1))
    yun = [(yx - 40, yy - 40), (yx + 20, yy - 50), (yx + 60, yy - 10), (yx + 30, yy + 50), (yx - 20, yy + 60), (yx - 30, yy + 10)]
    it.append(S(spline(yun, True), _t(e, 3, 3.6), _t(e, 3, 4.4), w=7, col=INK, cerrado=True))
    it.append(R(yun, _t(e, 3, 4.2), _t(e, 3, 4.8), col=AMAR, alpha=0.9, marcador=True))
    it.append(T("yunque", yx - 95, ry1 - 24, 48, _t(e, 3, 4.2), _t(e, 3, 5.0), col=ROJO, rot=-1))
    est = [(sx_ - 40, sy_ + 24), (sx_ - 12, sy_ - 24), (sx_ + 12, sy_ - 24), (sx_ + 40, sy_ + 24), (sx_ + 16, sy_ + 24), (sx_ + 8, sy_ - 2), (sx_ - 8, sy_ - 2), (sx_ - 16, sy_ + 24)]
    it.append(S(est, _t(e, 3, 4.6), _t(e, 3, 5.4), w=7, col=INK, cerrado=True))
    it.append(T("estribo (ya estaba)", sx_ - 110, ry1 - 24, 40, _t(e, 3, 5.0), _t(e, 3, 6.0), col=GRIS, rot=-1))
    cl = [(1640 + 46 * np.cos(a) * (0.35 + 0.65 * a / 14), 1230 + 46 * np.sin(a) * (0.35 + 0.65 * a / 14)) for a in np.linspace(0, 14, 40)]
    it.append(S(cl, _t(e, 3, 5.0), _t(e, 3, 6.0), w=5, col=INK, jit=0))
    # --- 4) la cadena del sonido
    ta = _t(e, 4, 0.4)
    it += _onda_sonido(ex, ey, ta, ta + 1.4)
    it.append(T("tu voz (mi voz)", 1310, 830, 50, ta, ta + 1.0, col=AZUL, rot=-2))
    it.append(_vibra(rx0 + 60, my - 110, my + 110, _t(e, 4, 1.2), _t(e, 5, 0.0), amp=20))
    for k, (a, b) in enumerate([((rx0 + 90, my), (mx - 80, my)), ((mx + 76, my + 6), (yx - 50, yy + 4)), ((yx + 66, yy + 10), (sx_ - 50, sy_ - 8)), ((sx_ + 50, sy_ + 6), (1590, 1226))]):
        t_a = _t(e, 4, 2.6 + 2.0 * k)
        it.append(FL(a, b, t_a, t_a + 0.6, w=9, col=ROJO, cabeza=24))
    it.append(GL("🧠", CX + 62 * CS, CY + 36 * CS, 170, _t(e, 4, 9.2), _t(e, 4, 10.4), col=ROJO))
    it.append(FL((ex + 26, ey - 60), (CX + 50 * CS, CY + 44 * CS), _t(e, 4, 8.6), _t(e, 4, 9.6), w=8, col=ROJO))
    # --- 5) cierre: Vetusodon, doscientos cincuenta millones de años después
    it.append(AN("vetusodon", 330, 1290, 480, _t(e, 5, 0.4), _t(e, 5, 3.4), frame=3, rellenar=True, w=6))
    it.append(T("Vetusodon", 150, 1410, 50, _t(e, 5, 3.2), _t(e, 5, 4.4), col=INK, rot=-1))
    for k, (cx_, cy_, r_) in enumerate([(mx, my, 110), (yx, yy, 100)]):
        it.append(E(cx_, cy_, r_, r_ * 0.7, _t(e, 5, 5.0 + 0.7 * k), _t(e, 5, 5.8 + 0.7 * k), w=9, col=AMAR, jit=2.0))
    it.append(T("¡estás escuchando", 1800, 1200, 58, _t(e, 5, 6.2), _t(e, 5, 7.4), col=ROJO, rot=-2))
    it.append(T("con pedazos de un", 1800, 1272, 58, _t(e, 5, 7.2), _t(e, 5, 8.8), col=ROJO, rot=-2))
    it.append(T("bicho como Vetusodon!", 1800, 1344, 58, _t(e, 5, 8.6), _t(e, 5, 10.4), col=ROJO, rot=-2))
    return it


# ------------------------------------------------------------------ 34 · mosaico de mamíferos
def lam_mosaico(e):
    it = titulo("Lo que nos regaló", e)
    it.append(T("más de 6.700 especies de mamíferos", 1000, 235, 82, _t(e, 0, 3.0), _t(e, 0, 7.0), col=ROJO, rot=-1))
    glifos = [g for g in ["🐈", "🐎", "🐄", "🐖", "🐑", "🐐", "🦌", "🦏", "🦛", "🐪", "🦒", "🐒", "🦍", "🐇", "🐁", "🐀", "🐿", "🦔", "🐻", "🐼", "🦘", "🐨",
                                 "🦥", "🦦", "🦨", "🦡", "🐺", "🦊", "🦝", "🐆", "🐅", "🦁", "🐃", "🐂", "🐬", "🦭", "🐏", "🦙", "🐩", "🐳", "🦫", "🦣", "🦬", "🐹", "🐰", "🐭", "🐮", "🐷"]]
    cols, filas = 13, 4
    rng = np.random.default_rng(7)
    orden = rng.permutation(cols * filas)
    # posiciones fijas para los cuatro nombrados y «vos»
    fijos = {(1, 3): "🐕", (3, 6): "🦇", (1, 8): "🐋", (3, 10): "🐘", (0, 12): "🧍"}
    celdas = {}
    gi = 0
    for r in range(filas):
        for c in range(cols):
            celdas[(r, c)] = fijos.get((r, c)) or glifos[gi % len(glifos)]
            if (r, c) not in fijos:
                gi += 1
    x0, y0, paso = 150, 440, 185
    for n, k in enumerate(orden):
        r, c = divmod(int(k), cols)
        ta = _t(e, 0, 3.5 + 6.2 * n / len(orden))
        it.append(GL(celdas[(r, c)], x0 + c * paso + 80, y0 + r * paso + 80, 150, ta, ta + 0.5, col=INK if (r, c) not in fijos else INK))
    for k, ((r, c), g) in enumerate(fijos.items()):
        ta = _t(e, 1, 0.1 + 1.45 * k)
        it.append(E(x0 + c * paso + 80, y0 + r * paso + 80, 98, 98, ta, ta + 0.6, w=9, col=ROJO, jit=2.0))
        it.append(R(_elipse_pts(x0 + c * paso + 80, y0 + r * paso + 80, 98, 98, 24), ta + 0.3, ta + 0.8, col=AMAR, alpha=0.5, marcador=True))
    it.append(T("pelo  ·  leche  ·  corazón con calor propio  ·  huesitos en el oído", 150, 1290, 66, _t(e, 1, 7.4), _t(e, 1, 12.5), col=INK, rot=-1))
    it.append(T("oír  ·  masticar con cuidado  ·  respirar mientras comemos", 150, 1390, 66, _t(e, 2, 0.9), _t(e, 2, 5.5), col=ROJO, rot=-1))
    return it


# ------------------------------------------------------------------ 06b · tu gato ya lo sabe (analogía)
def lam_analogia(e):
    it = titulo("Tu gato ya lo sabe", e)
    x1, x2 = 330, 1560
    it.append(T("animal de hoy", x1, 520, 84, _t(e, 1, 0.2), _t(e, 1, 1.4), col=AZUL, rot=-1))
    it.append(SU(x1, x1 + 640, 560, _t(e, 1, 1.0), _t(e, 1, 1.6), w=6, col=AZUL))
    it.append(T("pariente fósil", x2, 520, 84, _t(e, 1, 1.2), _t(e, 1, 2.4), col=ROJO, rot=-1))
    it.append(SU(x2, x2 + 640, 560, _t(e, 1, 2.0), _t(e, 1, 2.6), w=6, col=ROJO))
    it.append(GL("\U0001F408", 520, 860, 330, _t(e, 1, 0.8), _t(e, 1, 2.4), col=INK))
    it.append(GL("\U0001F415", 980, 880, 330, _t(e, 1, 1.4), _t(e, 1, 3.0), col=INK, flip=True))
    it.append(AN("vetusodon", 1900, 900, 760, _t(e, 1, 2.0), _t(e, 1, 4.5), frame=5, rellenar=False, w=6))
    it.append(FL((1180, 850), (1480, 850), _t(e, 1, 3.2), _t(e, 1, 4.0), w=9, col=GRIS))
    it.append(FL((1480, 850), (1180, 850), _t(e, 1, 3.4), _t(e, 1, 4.2), w=9, col=GRIS))
    sello = [(300, 1090), (1180, 1070), (1200, 1250), (320, 1270)]
    it.append(S(sello, _t(e, 2, 0.6), _t(e, 2, 1.4), w=12, col=ROJO, cerrado=True, jit=2))
    it.append(T("ANALOGÍA, NO PRUEBA", 360, 1210, 92, _t(e, 2, 0.9), _t(e, 2, 2.2), col=ROJO, rot=-2))
    it.append(T("es adivinar la receta mirando la torta", 1260, 1190, 64, _t(e, 2, 2.6), _t(e, 2, 5.4), col=INK, rot=-1))
    esp = [(2000 + (14 + 7 * k) * np.cos(k * 0.9), 1180 + (14 + 7 * k) * np.sin(k * 0.9)) for k in range(0, 24)]    # espiral: «girar tres veces»
    it.append(S(esp, _t(e, 3, 0.8), _t(e, 3, 3.4), w=7, col=VERDE, jit=1))
    it.append(T("giro", 2090, 1330, 58, _t(e, 3, 2.4), _t(e, 3, 3.8), col=VERDE, rot=-3))
    return it


# ------------------------------------------------------------------ 09b · pelo y leche
def lam_coprolito(e):
    it = titulo("Pelo y leche", e)
    it.append(E(620, 800, 330, 190, _t(e, 0, 0.4), _t(e, 0, 2.0), w=9, col=OCRE))                     # coprolito
    rng = np.random.default_rng(9)
    for k in range(26):                                                                                # fibras huecas
        x, y = rng.uniform(430, 800), rng.uniform(700, 900)
        a = rng.uniform(-0.8, 0.8)
        it.append(S([(x, y), (x + 60 * np.cos(a), y + 60 * np.sin(a))], _t(e, 0, 2.0 + k * 0.07), _t(e, 0, 2.2 + k * 0.07), w=4, col=INK, jit=0))
    it.append(E(1050, 560, 130, 130, _t(e, 0, 3.0), _t(e, 0, 3.8), w=10, col=AZUL))                   # lupa
    it.append(S([(1140, 650), (1260, 790)], _t(e, 0, 3.6), _t(e, 0, 4.2), w=14, col=AZUL))
    it.append(T("coprolitos rusos: fibras huecas", 250, 1130, 66, _t(e, 0, 3.6), _t(e, 0, 6.0), col=INK, rot=-1))
    it.append(T("¿pelos? posible…", 250, 1230, 66, _t(e, 1, 0.8), _t(e, 1, 2.6), col=ROJO, rot=-2))
    # glándula → folículo
    it.append(E(1780, 700, 190, 120, _t(e, 2, 0.8), _t(e, 2, 2.2), w=8, col=VERDE))
    it.append(S([(1780, 580), (1780, 330)], _t(e, 2, 1.8), _t(e, 2, 2.8), w=10, col=VERDE))
    it.append(T("glándula de la piel", 1560, 860, 62, _t(e, 2, 2.2), _t(e, 2, 4.0), col=VERDE, rot=-1))
    it.append(T("folículo del pelo", 1900, 320, 58, _t(e, 2, 3.0), _t(e, 2, 4.6), col=VERDE, rot=-1))
    it.append(FL((2100, 720), (2250, 720), _t(e, 2, 4.4), _t(e, 2, 5.0), w=8, col=ROJO))
    it.append(GL("\U0001F95B", 2400, 720, 190, _t(e, 2, 5.0), _t(e, 2, 6.0), col=INK))
    # el gato amasando
    it.append(GL("\U0001F408", 1250, 1180, 300, _t(e, 3, 1.2), _t(e, 3, 3.0), col=INK))
    for k in range(3):
        it.append(S([(1140 + 60 * k, 1250), (1160 + 60 * k, 1300)], _t(e, 3, 3.0 + 0.6 * k), _t(e, 3, 3.4 + 0.6 * k), w=9, col=OCRE, jit=1))
    it.append(T("amasar = pedir leche (inferencia, no prueba)", 1490, 1260, 60, _t(e, 3, 3.4), _t(e, 3, 7.0), col=ROJO, rot=-1))
    return it


# ------------------------------------------------------------------ registro
LAMINAS = {"04b": lam_calendario, "05": lam_cajon, "05b": lam_datacion, "05c": lam_boceto, "06": lam_escala, "06b": lam_analogia, "09b": lam_coprolito, "07": lam_dientes,
           "08b": lam_sinapsido, "09": lam_pelaje, "10": lam_paladar, "14b": lam_pangea, "17": lam_mandibula, "19": lam_owen,
           "20": lam_owen_huxley, "21": lam_boca, "28b": lam_barras, "29": lam_lava, "30b": lam_trilobite, "33": lam_arbol,
           "33b": lam_tiempo_oido, "34a": lam_oido, "34": lam_mosaico}


def lamina(esc):
    """esc = escena de tiempos_v4.cargar(). Devuelve la Lamina (con caché) o None si la escena no usa libreta/infografía."""
    k = esc["esc"]
    if k not in LAMINAS:
        return None
    if k not in _CACHE:
        _CACHE[k] = Lamina(H.encajar(LAMINAS[k](esc)), seed=sum(ord(c) for c in k) + 11, papel_id=1 + (sum(ord(c) for c in k) % 3))
    return _CACHE[k]


def lamina_en(esc, t, cam, W=1280, H=720):
    return lamina(esc).frame(t, cam, W, H)
