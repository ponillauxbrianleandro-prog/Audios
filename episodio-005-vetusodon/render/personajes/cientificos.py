#!/usr/bin/env python3
"""Científicos del documental como personajes de caricatura realista (skia). NO calcan ninguna foto: son figuras genéricas con rasgos
distintivos (pelo, barba, anteojos, sombrero, ropa) pensadas para que el espectador las distinga; los nombres solo rotulan.

  busto(quien, expr="neutral", fase=0.0, h_px=420, hab=0.0, pal=None, espejo=False) -> RGBA uint8 (recortado, alto h_px)
  figura(quien, pose, fase=0.0, h_px=700, espejo=False)                            -> (RGBA uint8, anclas dict)   cuerpo entero/medio para el hotel
  PERSONAS                                                                          dict con los parámetros de cada uno

quien ∈ {"Abdala", "Gaetano", "Smith", "Rubidge", "Owen", "Narrador"} (Owen usa el asset pintado de biblioteca/owen.py).
Cara de 3/4 mirando a la DERECHA (espejo=True la gira). fase 0..1 cíclica (~2,6 s): respiración, parpadeo a ~0,82, deriva de la mirada.
Todo se dibuja con línea marrón cálida y volumen por degradado (luz arriba-izquierda), como el resto de los personajes.
"""
import math
import sys
from pathlib import Path

import numpy as np
import skia

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
sys.path.insert(0, str(RAIZ / "biblioteca"))

LINEA = (44, 26, 20)


def _col(rgb, a=255):
    return skia.Color(int(max(0, min(255, rgb[0]))), int(max(0, min(255, rgb[1]))), int(max(0, min(255, rgb[2]))), int(a))


def mix(a, b, t):
    return tuple(a[i] * (1 - t) + b[i] * t for i in range(3))


def oscuro(a, k=0.62):
    return tuple(v * k for v in a)


def claro(a, k=0.35):
    return tuple(v + (255 - v) * k for v in a)


# ------------------------------------------------------------------ personas (rasgos propios, sin parecido calcado)
PERSONAS = {
    "Abdala": dict(piel=(226, 176, 142), pelo=(58, 42, 36), pelo_estilo="ondas_atras", barba=(86, 70, 64), barba_tipo="corta", bigote=None, anteojos="redondos",
                   ropa=(98, 108, 78), ropa2=(70, 78, 56), camisa=(226, 212, 176), accesorio="chaleco", cara=1.0, mandibula=0.95, nariz=1.0, edad=0.35,
                   sombrero=None, cejas=(48, 34, 30)),
    "Gaetano": dict(piel=(214, 160, 124), pelo=(38, 28, 26), pelo_estilo="rulos", barba=(46, 34, 30), bigote=None, anteojos=None,
                    ropa=(70, 86, 118), ropa2=(46, 58, 86), camisa=(232, 226, 210), accesorio="buzo", cara=0.96, mandibula=1.02, nariz=0.95, edad=0.15,
                    sombrero=None, cejas=(36, 26, 24)),
    "Smith": dict(piel=(205, 150, 112), pelo=(150, 148, 146), pelo_estilo="corto_gris", barba=(168, 166, 162), bigote=None, anteojos=None,
                  ropa=(176, 150, 98), ropa2=(128, 106, 66), camisa=(196, 172, 120), accesorio="safari", cara=1.06, mandibula=1.10, nariz=1.08, edad=0.75,
                  sombrero="safari", cejas=(120, 118, 114)),
    "Rubidge": dict(piel=(232, 184, 154), pelo=(238, 236, 232), pelo_estilo="calvo_flequillo", barba=None, bigote=(226, 224, 220), anteojos="rectos",
                    ropa=(108, 64, 62), ropa2=(70, 40, 42), camisa=(222, 232, 238), accesorio="cardigan", cara=1.02, mandibula=0.92, nariz=1.04, edad=0.9,
                    sombrero=None, cejas=(200, 198, 194)),
    # Narrador humano (voz del canal): asset guardado para otros videos; NO aparece en este documental.
    "Narrador": dict(piel=(222, 170, 134), pelo=(62, 44, 34), pelo_estilo="corto_raya", barba=(70, 52, 42), barba_tipo="corta", bigote=None, anteojos=None,
                     ropa=(196, 150, 62), ropa2=(150, 108, 44), camisa=(240, 232, 208), accesorio="buzo", cara=1.0, mandibula=1.0, nariz=1.0, edad=0.40,
                     sombrero=None, cejas=(52, 38, 30)),
}

EXPR = {   # ojos(abierto 0..1), ceja(arco, inclinación interior), boca(curva sonrisa -1..1, apertura)
    "neutral": dict(ab=1.0, arco=0.0, incl=0.0, sonrisa=0.15, boca=0.0),
    "sonrisa": dict(ab=0.86, arco=0.25, incl=-0.2, sonrisa=0.9, boca=0.10),
    "serio": dict(ab=0.9, arco=-0.1, incl=0.5, sonrisa=-0.25, boca=0.0),
    "concentrado": dict(ab=0.72, arco=-0.1, incl=0.7, sonrisa=-0.05, boca=0.0),
    "asombro": dict(ab=1.3, arco=0.8, incl=-0.6, sonrisa=0.0, boca=0.55),
    "duda": dict(ab=0.95, arco=0.3, incl=0.4, sonrisa=-0.1, boca=0.0),
}


# ------------------------------------------------------------------ geometría
def spline(pts, closed=True, n=12):
    P = [np.array(p, float) for p in pts]
    m = len(P)
    out = []
    for i in range(m if closed else m - 1):
        p0, p1, p2, p3 = P[(i - 1) % m], P[i], P[(i + 1) % m], P[(i + 2) % m]
        if not closed:
            p0 = P[max(i - 1, 0)]
            p3 = P[min(i + 2, m - 1)]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    if not closed:
        out.append(P[-1])
    return out


def path_de(pts, closed=True, n=12):
    pp = spline(pts, closed, n)
    p = skia.Path()
    p.moveTo(*pp[0])
    for q in pp[1:]:
        p.lineTo(*q)
    if closed:
        p.close()
    return p


def _trazo(w, col=LINEA, a=255):
    return skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=w, Color=_col(col, a), StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join)


def _relleno(col, a=255):
    return skia.Paint(AntiAlias=True, Color=_col(col, a))


def _vol(c, path, base, luz=(-0.35, -0.45), r=260, borde=5.0, centro=None, osc=0.58, cla=0.30):
    """Rellena `path` con volumen (degradado radial claro→oscuro) y contorno marrón."""
    b = path.getBounds()
    cx, cy = (centro if centro else (b.centerX() + luz[0] * b.width() * 0.5, b.centerY() + luz[1] * b.height() * 0.5))
    sh = skia.GradientShader.MakeRadial(skia.Point(cx, cy), r, [_col(claro(base, cla)), _col(base), _col(oscuro(base, osc))], [0.0, 0.45, 1.0])
    c.drawPath(path, skia.Paint(AntiAlias=True, Shader=sh))
    if borde > 0:
        c.drawPath(path, _trazo(borde))


def _tubo(c, p0, p1, w0, w1, base, borde=4.0, osc=0.62):
    p0, p1 = np.array(p0, float), np.array(p1, float)
    d = p1 - p0
    L = np.linalg.norm(d) + 1e-6
    n = np.array([-d[1], d[0]]) / L
    path = skia.Path()
    a = [p0 + n * w0 / 2, p1 + n * w1 / 2, p1 - n * w1 / 2, p0 - n * w0 / 2]
    path.moveTo(*a[0])
    path.lineTo(*a[1])
    path.arcTo(skia.Rect(p1[0] - w1 / 2, p1[1] - w1 / 2, p1[0] + w1 / 2, p1[1] + w1 / 2), math.degrees(math.atan2(n[1], n[0])), -180, False)
    path.lineTo(*a[3])
    path.arcTo(skia.Rect(p0[0] - w0 / 2, p0[1] - w0 / 2, p0[0] + w0 / 2, p0[1] + w0 / 2), math.degrees(math.atan2(-n[1], -n[0])), -180, False)
    path.close()
    sh = skia.GradientShader.MakeLinear([skia.Point(*(p0 + n * w0 * 0.5)), skia.Point(*(p0 - n * w0 * 0.5))], [_col(claro(base, 0.22)), _col(base), _col(oscuro(base, osc))], [0.0, 0.5, 1.0])
    c.drawPath(path, skia.Paint(AntiAlias=True, Shader=sh))
    c.drawPath(path, _trazo(borde))


def _ik(p_hombro, p_mano, l1, l2, lado=1):
    """Codo para un brazo de dos huesos (cinemática inversa); lado = +1/-1 dobla el codo hacia un lado u otro."""
    s, m = np.array(p_hombro, float), np.array(p_mano, float)
    d = m - s
    L = np.linalg.norm(d)
    L = min(max(L, 1e-3), l1 + l2 - 1e-3)
    a = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
    h = math.sqrt(max(l1 * l1 - a * a, 0.0))
    u = d / (np.linalg.norm(d) + 1e-9)
    n = np.array([-u[1], u[0]]) * lado
    return s + u * a + n * h


# ------------------------------------------------------------------ cabeza (3/4 hacia la derecha), coordenadas locales: centro (0,0), alto ≈ 460
def _cara_pts(P):
    f, mj = P["cara"], P["mandibula"]
    return [(-8, -222), (96, -208), (156, -150), (178, -70), (181, -6), (198, 52), (186, 96), (164, 134 * mj + 8), (124, 186 * mj + 20),
            (64, 226 * mj + 18), (-4, 236 * mj + 16), (-76, 206 * mj + 12), (-136, 140 * mj + 6), (-170, 52), (-176, -40), (-160, -132), (-100, -196)]


def _pelo(c, P, esc):
    est, col = P["pelo_estilo"], P["pelo"]
    osc = oscuro(col, 0.55)
    if est == "corto_raya":
        top = path_de([(-176, -30), (-176, -130), (-130, -208), (-30, -246), (80, -236), (150, -192), (178, -120), (176, -78), (120, -128), (50, -168), (-20, -172), (-90, -150), (-140, -80), (-160, 10)])
        _vol(c, top, col, r=260, borde=5)
        c.drawPath(path_de([(-20, -172), (40, -200), (100, -190)], closed=False), _trazo(3.5, osc))
    elif est == "ondas_atras":                                                    # melena corta peinada hacia atrás, frente despejada, canas en las sienes
        top = path_de([(-182, 10), (-198, -80), (-170, -170), (-90, -238), (20, -262), (120, -240), (172, -170), (186, -100), (150, -128), (96, -156), (30, -164), (-30, -150), (-84, -120), (-128, -70), (-150, 0)])
        _vol(c, top, col, r=300, borde=5)
        for k, (a0, a1, a2) in enumerate([((-130, -90), (-30, -200), (70, -214)), ((-150, -40), (-70, -170), (30, -186)), ((-110, -130), (0, -226), (110, -206))]):
            c.drawPath(path_de([a0, a1, a2], closed=False), _trazo(3.4, claro(col, 0.28), 170))
        c.drawPath(path_de([(160, -150), (176, -108), (150, -128)]), _relleno((170, 166, 160)))
        c.drawPath(path_de([(-170, -20), (-178, 30), (-152, 10)]), _relleno((170, 166, 160)))
    elif est == "rulos":
        rng = np.random.default_rng(5)
        base = path_de([(-182, -10), (-186, -120), (-140, -210), (-40, -258), (70, -250), (150, -210), (186, -130), (182, -70), (130, -118), (40, -140), (-40, -138), (-110, -110), (-150, -40)])
        _vol(c, base, col, r=300, borde=5)
        for q in range(26):                                                       # rulos
            a = math.radians(rng.uniform(190, 355))
            rr = rng.uniform(205, 250)
            x, y = math.cos(a) * rr * 0.86, math.sin(a) * rr * 1.02 - 28
            R = rng.uniform(26, 44)
            _vol(c, _circ_path(x, y, R), mix(col, (90, 70, 60), rng.uniform(0, 0.28)), r=R * 1.8, borde=3.2)
    elif est == "corto_gris":
        top = path_de([(-176, 6), (-180, -90), (-150, -170), (-60, -212), (40, -214), (120, -178), (160, -110), (170, -50), (130, -92), (60, -118), (-30, -112), (-100, -86), (-150, -30)])
        _vol(c, top, col, r=250, borde=5)
    elif est == "calvo_flequillo":                                                # calvo con aureola blanca atrás y a los lados
        a = path_de([(-176, -92), (-186, -20), (-176, 60), (-148, 94), (-122, 40), (-130, -40), (-120, -100), (-148, -126)])
        _vol(c, a, col, r=160, borde=5)
        d = path_de([(150, -150), (172, -92), (150, -112)])
        c.drawPath(d, _relleno(col))
    return


def _circ_path(x, y, r):
    p = skia.Path()
    p.addCircle(x, y, r)
    return p


def _ojo(c, P, centro, w, h, ab, mir, parp, near=True):
    cx, cy = centro
    hh = h * max(0.05, ab * (1 - parp))
    ojo = path_de([(cx - w, cy), (cx - w * 0.5, cy - hh), (cx + w * 0.5, cy - hh * 0.95), (cx + w, cy), (cx + w * 0.5, cy + hh * 0.8), (cx - w * 0.5, cy + hh * 0.85)])
    c.save()
    c.clipPath(ojo, skia.ClipOp.kIntersect, True)
    c.drawPath(ojo, _relleno((250, 246, 238)))
    ir = h * 0.78
    ix, iy = cx + mir[0] * w * 0.45, cy + mir[1] * h * 0.35
    c.drawCircle(ix, iy, ir, _relleno(mix(P["pelo"], (96, 70, 46), 0.55) if P["edad"] < 0.7 else (112, 132, 150)))
    c.drawCircle(ix, iy, ir * 0.5, _relleno((18, 12, 12)))
    c.drawCircle(ix - ir * 0.28, iy - ir * 0.30, ir * 0.22, _relleno((255, 255, 255)))
    c.restore()
    c.drawPath(ojo, _trazo(3.4))
    # párpado superior marcado y arruga
    c.drawPath(path_de([(cx - w * 1.05, cy - 2), (cx - w * 0.4, cy - hh * 1.2), (cx + w * 0.5, cy - hh * 1.15), (cx + w * 1.05, cy - 2)], closed=False), _trazo(4.6))


def _ceja(c, P, x0, y0, x1, y1, arco, grosor):
    mx, my = (x0 + x1) / 2, min(y0, y1) - 14 - arco * 16
    p = skia.Path()
    p.moveTo(x0, y0)
    p.quadTo(mx, my - 4, x1, y1)
    p.quadTo(mx, my + grosor * 0.9, x0, y0 + grosor * 0.5)
    p.close()
    c.drawPath(p, _relleno(P["cejas"]))
    c.drawPath(p, _trazo(2.4, oscuro(P["cejas"], 0.5)))


def cabeza(c, quien, expr="neutral", fase=0.0, hab=0.0, mirada=None):
    """Dibuja la cabeza centrada en (0,0) mirando a la derecha. Devuelve dict de anclas (boca, mentón...)."""
    P = PERSONAS[quien]
    E = EXPR.get(expr, EXPR["neutral"])
    parp = max(0.0, 1.0 - abs(fase - 0.845) / 0.045) if 0.80 < fase < 0.89 else 0.0
    mir = mirada if mirada else (0.45 + 0.35 * math.sin(2 * math.pi * fase), -0.15 + 0.15 * math.sin(4 * math.pi * fase + 1))
    # nuca / pelo de atrás (calvo: aureola va después)
    pts = _cara_pts(P)
    cara = path_de(pts)
    piel = P["piel"]
    # oreja lejana (asoma detrás del perfil derecho)
    # cuello
    cuello = path_de([(-70, 150), (-60, 270), (100, 280), (96, 150)])
    _vol(c, cuello, oscuro(piel, 0.88), r=220, borde=5)
    # sombra del mentón sobre el cuello
    c.save()
    c.clipPath(cuello, skia.ClipOp.kIntersect, True)
    c.drawPath(path_de([(-80, 168), (-10, 226), (110, 196), (110, 150)]), _relleno(oscuro(piel, 0.55), 120))
    c.restore()
    _vol(c, cara, piel, r=330, borde=5.5, centro=(-50, -80))
    # rubor y arrugas según edad
    c.save()
    c.clipPath(cara, skia.ClipOp.kIntersect, True)
    c.drawCircle(70, 96, 52, _relleno((220, 110, 96), 46))
    c.drawCircle(-52, 84, 46, _relleno((220, 110, 96), 36))
    if P["edad"] > 0.5:
        for k in range(3):
            c.drawPath(path_de([(-18, -150 + k * 16), (50, -156 + k * 16 + 4 * math.sin(k)), (130, -150 + k * 16)], closed=False), _trazo(2.2, oscuro(piel, 0.6), int(120 * P["edad"])))
        c.drawPath(path_de([(34, 8), (48, 70), (66, 120)], closed=False), _trazo(2.4, oscuro(piel, 0.55), 110))
        c.drawPath(path_de([(144, 18), (160, 56)], closed=False), _trazo(2.2, oscuro(piel, 0.55), 110))
    c.restore()
    # oreja cercana
    ore = path_de([(-148, -20), (-176, -40), (-196, 10), (-182, 66), (-150, 72), (-136, 30)])
    _vol(c, ore, mix(piel, (200, 120, 100), 0.18), r=70, borde=4.4)
    c.drawPath(path_de([(-168, -6), (-176, 20), (-160, 46)], closed=False), _trazo(3, oscuro(piel, 0.55)))
    # pelo (tipos que van detrás de la frente)
    if P["pelo_estilo"] == "calvo_flequillo":
        _pelo(c, P, 1.0)
    # sombrero se dibuja al final; pelo con volumen:
    # ojos
    _ojo(c, P, (20, -14), 44, 30 * P["cara"], E["ab"], mir, parp)
    _ojo(c, P, (122, -10), 36, 26 * P["cara"], E["ab"], (mir[0] * 0.7 + 0.3, mir[1]), parp)
    # cejas
    grosor = 16 if P["edad"] > 0.6 else 12
    inc = E["incl"]
    _ceja(c, P, -30, -62 + inc * 10, 78, -66 - inc * 8, E["arco"], grosor)
    _ceja(c, P, 92, -60 - inc * 8, 158, -56 + inc * 10, E["arco"], grosor * 0.85)
    # nariz
    nz = P["nariz"]
    nar = skia.Path()
    nar.moveTo(70, -20)
    nar.cubicTo(80, 20, 88 + 10 * nz, 50, 96 + 42 * nz, 76 + 6 * nz)
    nar.cubicTo(110 + 44 * nz, 100 + 6 * nz, 88, 106, 62, 98)
    c.drawPath(nar, _trazo(4.4))
    c.drawPath(path_de([(70, 90), (88, 104), (112, 100)], closed=False), _trazo(3.6, oscuro(piel, 0.5)))
    c.drawCircle(86, 100, 4.0, _relleno(oscuro(piel, 0.35)))
    c.drawPath(path_de([(112, -4), (130, 40), (150 + 12 * nz, 70)], closed=False), _trazo(2.6, oscuro(piel, 0.6), 130))
    # boca + bigote + barba
    sonr = E["sonrisa"]
    ap = E["boca"] + hab
    my = 150 * P["mandibula"] ** 0.6
    mx0, mx1 = 8, 136
    boca = skia.Path()
    boca.moveTo(mx0, my - 4 * sonr)
    boca.quadTo((mx0 + mx1) / 2, my + 16 * sonr + 2, mx1, my - 14 * sonr)
    if ap > 0.02:
        boca.quadTo((mx0 + mx1) / 2 + 6, my + 16 * sonr + 8 + 38 * ap, mx0, my - 4 * sonr)
        boca.close()
        c.drawPath(boca, _relleno((92, 38, 40)))
        c.save()
        c.clipPath(boca, skia.ClipOp.kIntersect, True)
        c.drawRect(skia.Rect(mx0, my - 6, mx1, my + 6 + 10 * ap), _relleno((246, 240, 228)))
        c.restore()
    c.drawPath(boca, _trazo(4.2))
    if P["barba"] and P.get("barba_tipo") == "corta":                               # barba de tres días pegada a la mandíbula
        bc = path_de([(-150, 70), (-140, 140), (-90, 208), (-6, 250), (78, 238), (150, 186), (184, 108), (190, 64), (150, 96), (112, 124), (60, 128), (10, 122), (-58, 110), (-112, 94)])
        c.drawPath(bc, _relleno(P["barba"], 110))
        c.drawPath(path_de([(8, my - 4 * sonr), (74, my + 16 * sonr + 2), (136, my - 14 * sonr)], closed=False), _trazo(4.2))
    elif P["barba"]:
        barba = path_de([(-150, 62), (-146, 140), (-92, 214), (-6, 258), (80, 246), (152, 190), (186, 108), (190, 60), (150, 86), (110, 112), (60, 118), (10, 112), (-60, 100), (-110, 84)])
        _vol(c, barba, P["barba"], r=240, borde=4.6)
        c.drawPath(path_de([(8, my - 4 * sonr), (74, my + 16 * sonr + 2), (136, my - 14 * sonr)], closed=False), _trazo(4.2))
        if ap > 0.02:
            c.drawPath(boca, _relleno((92, 38, 40)))
            c.drawPath(boca, _trazo(4.2))
    if P["bigote"]:
        bg = path_de([(18, my - 18), (64, my - 30), (112, my - 26), (148, my - 20), (118, my - 12), (70, my - 14), (26, my - 8)])
        _vol(c, bg, P["bigote"], r=110, borde=3.8)
    # pelo del frente
    if P["pelo_estilo"] != "calvo_flequillo":
        _pelo(c, P, 1.0)
    # anteojos
    g = P["anteojos"]
    if g:
        cs = [(20, -14, 54), (122, -10, 44)] if g == "redondos" else [(20, -14, 58), (122, -10, 48)]
        for (x, y, r) in cs:
            if g == "redondos":
                c.drawCircle(x, y, r, _relleno((200, 230, 240), 70))
                c.drawCircle(x, y, r, _trazo(6.0, (40, 30, 28)))
                c.drawArc(skia.Rect(x - r * 0.7, y - r * 0.7, x + r * 0.7, y + r * 0.7), 200, 50, False, _trazo(3.2, (255, 255, 255), 190))
            else:
                rr = skia.Rect(x - r, y - r * 0.68, x + r, y + r * 0.68)
                c.drawRoundRect(rr, 12, 12, _relleno((200, 230, 240), 70))
                c.drawRoundRect(rr, 12, 12, _trazo(6.0, (50, 40, 36)))
                c.drawLine(x - r * 0.6, y - r * 0.5, x - r * 0.2, y - r * 0.55, _trazo(3.0, (255, 255, 255), 190))
        c.drawLine(cs[0][0] + cs[0][2], cs[0][1] - 4, cs[1][0] - cs[1][2], cs[1][1] - 2, _trazo(5.0, (40, 30, 28)))
        c.drawLine(cs[0][0] - cs[0][2], cs[0][1] - 2, -176, -4, _trazo(4.6, (40, 30, 28)))
    # sombrero
    if P["sombrero"] == "safari":
        ala = skia.Path()
        ala.addOval(skia.Rect(-250, -190, 250, -92))
        _vol(c, ala, (186, 160, 108), r=300, borde=5.4)
        copa = path_de([(-150, -150), (-142, -250), (-90, -320), (0, -336), (96, -322), (146, -252), (154, -150), (60, -128), (-60, -128)])
        _vol(c, copa, (196, 170, 118), r=260, borde=5.4)
        c.drawPath(path_de([(-148, -176), (0, -148), (152, -176), (150, -196), (0, -170), (-146, -200)]), _relleno((96, 70, 44)))
    return dict(boca=(70, my), mentón=(0, 236), ojos=(20, -14))


# ------------------------------------------------------------------ ropa (busto y cuerpo)
def _torso_pts(P, ancho=1.0, y0=240, largo=420):
    a = ancho
    return [(-250 * a, y0 + 40), (-230 * a, y0 - 10), (-150 * a, y0 - 40), (-60, y0 - 30), (100, y0 - 28), (200 * a, y0 - 36), (268 * a, y0 + 10), (292 * a, y0 + 110), (300 * a, y0 + largo), (-300 * a, y0 + largo), (-280 * a, y0 + 120)]


def _ropa(c, quien, resp=0.0, y0=240, ancho=1.0, largo=420):
    P = PERSONAS[quien]
    cam, rp, rp2 = P["camisa"], P["ropa"], P["ropa2"]
    torso = path_de(_torso_pts(P, ancho, y0, largo), n=8)
    _vol(c, torso, rp, r=520, borde=6.0, centro=(-120, y0 + 20), osc=0.5)
    # cuello de camisa y V
    v = path_de([(-62, y0 - 30), (-10, y0 + 90), (36, y0 + 44), (100, y0 - 30)], closed=True, n=6)
    _vol(c, v, cam, r=200, borde=4.4)
    acc = P["accesorio"]
    if acc == "chaleco":                                                          # chaleco con bolsillos y cordón con credencial
        for sgn in (-1, 1):
            c.drawPath(path_de([(-30 * sgn + 30, y0 + 70), (-60 * sgn + 50, y0 + 400)], closed=False), _trazo(4.4, rp2))
        c.drawRoundRect(skia.Rect(-210, y0 + 190, -90, y0 + 290), 12, 12, _relleno(rp2))
        c.drawRoundRect(skia.Rect(-210, y0 + 190, -90, y0 + 290), 12, 12, _trazo(4.0))
        c.drawRoundRect(skia.Rect(112, y0 + 200, 232, y0 + 300), 12, 12, _relleno(rp2))
        c.drawRoundRect(skia.Rect(112, y0 + 200, 232, y0 + 300), 12, 12, _trazo(4.0))
        c.drawPath(path_de([(-52, y0 - 30), (6, y0 + 180)], closed=False), _trazo(4.4, (40, 40, 40)))
        c.drawRoundRect(skia.Rect(-12, y0 + 170, 52, y0 + 240), 6, 6, _relleno((236, 236, 226)))
        c.drawRoundRect(skia.Rect(-12, y0 + 170, 52, y0 + 240), 6, 6, _trazo(3.2))
    elif acc == "buzo":                                                           # buzo con capucha caída y cordones
        cap = path_de([(-150, y0 - 36), (-70, y0 - 100), (60, y0 - 110), (160, y0 - 40), (110, y0 + 6), (-10, y0 + 36), (-110, y0 + 8)], n=8)
        _vol(c, cap, rp2, r=260, borde=5.0)
        c.drawLine(-20, y0 + 40, -30, y0 + 200, _trazo(4.4, (230, 230, 220)))
        c.drawLine(40, y0 + 36, 52, y0 + 190, _trazo(4.4, (230, 230, 220)))
    elif acc == "safari":                                                         # camisa safari con bolsillos y solapa
        for x0 in (-212, 112):
            c.drawRoundRect(skia.Rect(x0, y0 + 160, x0 + 112, y0 + 270), 8, 8, _relleno(oscuro(rp, 0.84)))
            c.drawRoundRect(skia.Rect(x0, y0 + 160, x0 + 112, y0 + 270), 8, 8, _trazo(4.0))
            c.drawRect(skia.Rect(x0 - 2, y0 + 160, x0 + 114, y0 + 186), _relleno(oscuro(rp, 0.7)))
        c.drawLine(18, y0 + 90, 28, y0 + 420, _trazo(4.2, rp2))
    elif acc == "cardigan":
        c.drawLine(8, y0 + 70, 20, y0 + 420, _trazo(5.0, rp2))
        for k in range(4):
            c.drawCircle(14, y0 + 140 + k * 70, 9, _relleno((220, 200, 170)))
            c.drawCircle(14, y0 + 140 + k * 70, 9, _trazo(3.0))
        corb = path_de([(-6, y0 + 20), (28, y0 + 30), (40, y0 + 190), (8, y0 + 214), (-14, y0 + 190)])
        _vol(c, corb, (60, 72, 100), r=140, borde=3.8)
    return torso


# ------------------------------------------------------------------ salidas
def _recorte(img):
    a = img[..., 3] > 8
    ys, xs = np.where(a)
    if len(ys) == 0:
        return img
    return img[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def _escala(img, h_px):
    import cv2
    h, w = img.shape[:2]
    s = h_px / h
    return cv2.resize(img, (max(1, int(w * s)), int(h_px)), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)


def _surf(W, H):
    return skia.Surface.MakeRaster(skia.ImageInfo.Make(W, H, skia.ColorType.kRGBA_8888_ColorType, skia.AlphaType.kUnpremul_AlphaType))


def _a_np(surf):
    return np.array(surf.makeImageSnapshot().toarray())


# ---- bustos 3D (atlas de sprites de Cycles hechos por `cientificos_3d.py atlas`) ------------------------------------------------
ATLAS_DIR = Path(__file__).resolve().parents[2] / "assets" / "cientificos3d"
EXPR_3D = {   # nombre de expresión del guion/overlays → expresión del atlas
    "neutral": "neutral", "sonrisa": "sonrisa", "serio": "serio", "concentrado": "concentrado", "asombro": "asombro", "duda": "duda",
    "severo": "serio", "indignado": "indignado", "orgulloso": "sonrisa", "sorprendido": "asombro", "pensativo": "concentrado",
    "burlon": "burlon", "anotando": "concentrado",
}
BLINK_PASO = {"Abdala": 11, "Gaetano": 6, "Smith": 14, "Rubidge": 9, "Owen": 12}     # cada uno parpadea en otro instante del ciclo (0..17)
_SPR, _CAJA = {}, {}


def _sprite3d(quien, expr, nb, parp):
    clave = (quien, expr, nb, parp)
    if clave not in _SPR:
        import cv2
        f = ATLAS_DIR / ("%s_%s_%d_%d.png" % (quien, expr, nb, int(parp)))
        if not f.exists() and parp:
            f = ATLAS_DIR / ("%s_%s_%d_0.png" % (quien, expr, nb))
        im = cv2.imread(str(f), cv2.IMREAD_UNCHANGED) if f.exists() else None
        _SPR[clave] = None if im is None else im[..., [2, 1, 0, 3]].copy()
    return _SPR[clave]


def _caja_persona(quien):
    """Caja de recorte común a todos los sprites de la persona (así el busto no «salta» al cambiar de expresión)."""
    if quien not in _CAJA:
        ys0 = xs0 = 10 ** 6
        ys1 = xs1 = -1
        for f in ATLAS_DIR.glob(quien + "_*_0_0.png"):
            import cv2
            a = cv2.imread(str(f), cv2.IMREAD_UNCHANGED)[..., 3] > 8
            ys, xs = np.where(a)
            if len(ys):
                ys0, ys1, xs0, xs1 = min(ys0, ys.min()), max(ys1, ys.max()), min(xs0, xs.min()), max(xs1, xs.max())
        _CAJA[quien] = (ys0, ys1 + 1, xs0, xs1 + 1) if ys1 >= 0 else None
    return _CAJA[quien]


def hay_3d(quien):
    return ATLAS_DIR.exists() and any(ATLAS_DIR.glob(quien + "_neutral_0_0.png"))


def busto_3d(quien, expr="neutral", fase=0.0, h_px=420, hab=0.0, espejo=False):
    import cv2
    ex = EXPR_3D.get(expr, "neutral")
    nb = 0 if hab < 0.12 else (1 if hab < 0.28 else 2)
    paso = int(round(fase * 18)) % 18
    parp = nb == 0 and paso == BLINK_PASO.get(quien, 11)
    im = _sprite3d(quien, ex, nb, parp)
    if im is None:
        im = _sprite3d(quien, "neutral", nb, False)
    ys0, ys1, xs0, xs1 = _caja_persona(quien)
    # premultiplicar para remuestrear sin halos
    a = im[..., 3:4].astype(np.float32) / 255
    pm = np.concatenate([im[..., :3].astype(np.float32) * a, a * 255], axis=-1)
    resp = math.sin(2 * math.pi * fase)
    H, W = pm.shape[:2]
    ang = 0.8 * math.sin(2 * math.pi * fase * 0.5)
    M = cv2.getRotationMatrix2D((W / 2, H), -ang, 1.0 + 0.006 * resp)           # respiración (escala) y giro lento, anclados a la base
    pm = cv2.warpAffine(pm, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    pm = pm[ys0:ys1, xs0:xs1]
    s = h_px / pm.shape[0]
    pm = cv2.resize(pm, (max(1, int(pm.shape[1] * s)), int(h_px)), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    al = np.clip(pm[..., 3:4], 0, 255)
    rgb = np.where(al > 0.5, pm[..., :3] / np.maximum(al / 255, 1e-3), 0)
    out = np.concatenate([np.clip(rgb, 0, 255), al], axis=-1).astype(np.uint8)
    return out[:, ::-1].copy() if espejo else out


def busto(quien, expr="neutral", fase=0.0, h_px=420, hab=0.0, pal=None, espejo=False, mirada=None):
    if hay_3d(quien):
        return busto_3d(quien, expr, fase, h_px, hab, espejo)
    if quien == "Owen":
        import owen as OW
        from PIL import Image
        ex = expr if expr in OW.NOMBRES else ("sorprendido" if expr == "asombro" else ("pensativo" if expr == "concentrado" else "neutral"))
        im = OW.owen(ex, "busto", fase, pal or "ambar", h_px, hab)
        a = np.array(im.convert("RGBA"))
        return a[:, ::-1].copy() if espejo else a
    surf = _surf(1000, 1250)
    c = surf.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    resp = math.sin(2 * math.pi * fase)
    c.translate(520, 470)
    c.rotate(0.8 * math.sin(2 * math.pi * fase * 0.5))
    c.save()
    c.translate(0, 4 * resp)
    _ropa(c, quien, resp, y0=240)
    c.restore()
    cabeza(c, quien, expr, fase, hab, mirada)
    img = _recorte(_a_np(surf))
    img = _escala(img, h_px)
    return img[:, ::-1].copy() if espejo else img


if __name__ == "__main__":
    import cv2
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/cientificos.png"
    fila = []
    for q in ("Abdala", "Gaetano", "Smith", "Rubidge", "Owen"):
        col = []
        for ex, fs, hb in (("neutral", 0.1, 0.0), ("sonrisa", 0.3, 0.3), ("concentrado", 0.84, 0.0)):
            im = busto(q, ex, fs, 360, hb)
            canvas = np.full((380, 380, 4), (190, 196, 190, 255), np.uint8)
            h, w = im.shape[:2]
            x0 = max(0, (380 - w) // 2)
            w2 = min(w, 380)
            y0 = 380 - h
            a = im[:, :w2, 3:4].astype(np.float32) / 255
            canvas[y0:380, x0:x0 + w2, :3] = (canvas[y0:380, x0:x0 + w2, :3] * (1 - a) + im[:, :w2, :3] * a).astype(np.uint8)
            col.append(canvas[..., :3])
        fila.append(np.vstack(col))
    cv2.imwrite(out, np.hstack(fila)[..., ::-1])
