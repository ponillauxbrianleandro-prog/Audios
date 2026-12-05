#!/usr/bin/env python3
"""Intro de posicionamiento (escenas 01–03) en la paleta del libro: blanco · gris · negro · amarillo.

El mundo que se ve debajo es el multiplano habitual (en gris del libro) con el animal caminando de perfil; encima, cada cifra «nace» con un rótulo de
papel/marcador amarillo, en el momento en que la voz la dice. Al llegar a «Vetusodon» (03, 7,66 s) hay un corte seco del gris al color pleno.

  frame(pl, t, W, H, pipe)            fotograma crudo del plano (lo usa Pipeline._crudo)
  superponer(img, pl, t_esc, pipe)    dibuja los rótulos sobre el cuadro ya graduado, 1920×1080 (float32 RGB 0–1)
  T_COLOR                             instante (escena 03) del corte a color
"""
import math
import sys
from pathlib import Path

import numpy as np
import skia

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

FUENTE = str(AQUI / "fuentes" / "Caveat.ttf")
# colores del libro (v2): oro-oliva de la mano, burdeos de la tapa, crema de las hojas, oliva medio (sin gris, sin blanco, sin negro)
AMARILLO, NEGRO, CREMA, GRIS = (214, 192, 78), (74, 28, 34), (240, 224, 184), (126, 120, 58)
T_COLOR = 7.66
_F = {}


def _font(px, bold=True):
    k = (int(px), bold)
    if k not in _F:
        f = skia.Font(skia.Typeface.MakeFromFile(FUENTE), int(px))
        f.setEmbolden(bold)
        _F[k] = f
    return _F[k]


def _col(c, a=255):
    return skia.Color(int(c[0]), int(c[1]), int(c[2]), int(a))


def _ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def _pop(u):
    """0→1 con sobrepaso (resorte)."""
    u = min(1.0, max(0.0, u))
    if u >= 1:
        return 1.0
    return 1 + (-1) * math.exp(-5.5 * u) * math.cos(9.0 * u)


def _trazo(w, col=NEGRO, a=255, cap=True):
    p = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=w, Color=_col(col, a), StrokeJoin=skia.Paint.kRound_Join)
    if cap:
        p.setStrokeCap(skia.Paint.kRound_Cap)
    return p


def _rell(col, a=255):
    return skia.Paint(AntiAlias=True, Color=_col(col, a))


# ------------------------------------------------------------------ primitivas de rótulo
def texto(c, s, x, y, px, fill=AMARILLO, rot=0.0, esc=1.0, contorno=NEGRO, halo=CREMA, ancla="c", alpha=255):
    f = _font(px)
    w = f.measureText(s)
    ox = -w / 2 if ancla == "c" else (0 if ancla == "i" else -w)
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(esc, esc)
    if halo is not None:
        c.drawString(s, ox, 0, f, _trazo(px * 0.30, halo, alpha))
    c.drawString(s, ox, 0, f, _trazo(px * 0.14, contorno, alpha))
    c.drawString(s, ox, 0, f, _rell(fill, alpha))
    c.restore()
    return w


def cinta(c, x, y, w, h, rot=0.0, col=CREMA, alpha=255, seed=1):
    """Tira de papel con bordes cortados a mano y sombra."""
    rng = np.random.default_rng(seed)
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    pts = []
    n = 14
    for i in range(n + 1):
        pts.append((-w / 2 + w * i / n, -h / 2 + rng.uniform(-3, 3)))
    for i in range(n + 1):
        pts.append((w / 2 - w * i / n, h / 2 + rng.uniform(-3, 3)))
    p = skia.Path()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    p.close()
    sombra = skia.Paint(AntiAlias=True, Color=skia.Color(0, 0, 0, int(80 * alpha / 255)))
    c.save()
    c.translate(5, 7)
    c.drawPath(p, sombra)
    c.restore()
    c.drawPath(p, _rell(col, alpha))
    c.drawPath(p, _trazo(3.5, NEGRO, alpha))
    c.restore()


def etiqueta(c, s, x, y, px, rot=0.0, esc=1.0, col=CREMA, alpha=255, fill=NEGRO):
    f = _font(px, False)
    w = f.measureText(s)
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(esc, esc)
    cinta(c, 0, -px * 0.30, w + px * 0.9, px * 1.25, 0.0, col, alpha, seed=len(s))
    c.drawString(s, -w / 2, 0, f, _rell(fill, alpha))
    c.restore()


def hueso(c, x, y, L, rot=0.0, col=CREMA):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    r = L * 0.11
    c.drawLine(-L / 2, 0, L / 2, 0, _trazo(r * 1.5, NEGRO))
    c.drawLine(-L / 2, 0, L / 2, 0, _trazo(r * 1.0, col))
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * L / 2, sy * r * 0.8
            c.drawCircle(cx, cy, r * 1.15, _trazo(3.0, NEGRO))
            c.drawCircle(cx, cy, r * 1.15, _rell(col))
    c.restore()


def craneo(c, x, y, s, u=1.0):
    """Cráneo de perfil (hocico ancho a la izquierda), s = largo en px."""
    c.save()
    c.translate(x, y)
    c.scale(s / 100.0, s / 100.0)
    p = skia.Path()
    p.moveTo(-50, 8)
    p.cubicTo(-50, -10, -30, -16, -10, -18)
    p.cubicTo(10, -34, 38, -32, 48, -8)
    p.cubicTo(52, 6, 44, 18, 30, 20)
    p.lineTo(-6, 22)
    p.lineTo(-18, 26)
    p.lineTo(-24, 20)
    p.lineTo(-46, 22)
    p.close()
    c.drawPath(p, _rell(CREMA))
    c.drawPath(p, _trazo(4.2, NEGRO))
    c.drawCircle(10, -8, 9, _rell(NEGRO))
    for k in range(5):                                           # dientes
        xx = -44 + k * 6.5
        c.drawPath(skia.Path().moveTo(xx, 22).lineTo(xx + 3, 32).lineTo(xx + 6, 22), _trazo(2.8, NEGRO))
    c.drawPath(skia.Path().moveTo(-48, 14).lineTo(-40, 12), _trazo(3, NEGRO))
    c.restore()


def cajon(c, x, y, s, abierta=1.0, n_huesos=4, rot=0.0):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(s / 100.0, s / 100.0)
    for i in range(n_huesos):
        hueso(c, -20 + i * 15, -22 - 10 * abierta - (i % 2) * 6, 38, -20 + 12 * i)
    c.drawRoundRect(skia.Rect(-60, -10, 60, 50), 6, 6, _rell((196, 160, 96)))
    c.drawRoundRect(skia.Rect(-60, -10, 60, 50), 6, 6, _trazo(4.4, NEGRO))
    c.drawLine(-60, 12, 60, 12, _trazo(3.2, NEGRO))
    c.drawRoundRect(skia.Rect(-20, 18, 20, 30), 4, 4, _rell(CREMA))
    c.drawRoundRect(skia.Rect(-20, 18, 20, 30), 4, 4, _trazo(3.0, NEGRO))
    c.restore()


def estrella(c, x, y, r0, r1, n=10, col=AMARILLO, rot=0.0):
    p = skia.Path()
    for i in range(n * 2):
        a = rot + math.pi * i / n
        r = r1 if i % 2 == 0 else r0
        (p.moveTo if i == 0 else p.lineTo)(x + r * math.cos(a), y + r * math.sin(a))
    p.close()
    c.drawPath(p, _rell(col))
    c.drawPath(p, _trazo(4.0, NEGRO))


# ------------------------------------------------------------------ mapas
SUDAFRICA = [(16.5, -28.6), (17.8, -32.5), (18.4, -34.3), (20.0, -34.8), (22.1, -34.2), (25.6, -34.0), (27.9, -33.0), (31.0, -29.9), (32.1, -28.8),
             (32.9, -26.9), (32.0, -26.8), (31.9, -25.4), (31.3, -22.4), (29.4, -22.15), (27.0, -23.6), (25.2, -25.7), (22.8, -25.5), (20.0, -24.8),
             (20.0, -26.8), (20.6, -28.4), (19.0, -28.4), (17.0, -28.8)]
KAROO = [(20.2, -30.2), (23.0, -29.0), (26.0, -27.8), (29.0, -28.2), (30.6, -29.4), (30.0, -31.6), (27.4, -33.0), (23.4, -33.5), (20.8, -32.6)]


def _poly(c, pts, k, cx, cy, lon0, lat0, fill=None, stroke=NEGRO, w=5, cierra=True, u=1.0, fa=255):
    p = skia.Path()
    for i, (lo, la) in enumerate(pts):
        X, Y = cx + (lo - lon0) * k, cy - (la - lat0) * k
        (p.moveTo if i == 0 else p.lineTo)(X, Y)
    if cierra:
        p.close()
    if fill is not None:
        c.drawPath(p, _rell(fill, fa))
    if stroke is not None:
        pa = _trazo(w, stroke)
        if u < 1.0:
            m = skia.PathMeasure(p, False)
            L = m.getLength()
            pa.setPathEffect(skia.DashPathEffect.Make([L * u + 1, L * 2], 0))
        c.drawPath(p, pa)


def mapa_sa(c, cx, cy, k, u, t_karoo):
    lon0, lat0 = 24.5, -29.0
    _poly(c, SUDAFRICA, k, cx, cy, lon0, lat0, fill=CREMA, u=u, fa=int(235 * _ease(u * 2)))
    if t_karoo > 0:
        _poly(c, KAROO, k, cx, cy, lon0, lat0, fill=AMARILLO, stroke=NEGRO, w=4, fa=int(235 * _ease(t_karoo)))


def mundo(c, cx, cy, k, m, u=1.0, resalta_sa=None):
    """Continentes de hoy (m=0) o juntados en Pangea (m=1) con la misma maqueta ilustrativa de la lámina 14b. Devuelve la posición (px) del sitio Karoo."""
    import laminas as L
    sitio = None
    for nom, pts in L.MUNDO.items():
        pts = np.asarray(pts, np.float32)
        pan = L._a_pangea(nom, pts)
        q = pts * (1 - m) + pan * m
        _poly(c, [tuple(v) for v in q], k, cx, cy, 0.0, 10.0, fill=CREMA, stroke=NEGRO, w=4.2, u=u, fa=int(240 * _ease(u * 3)))
        if nom == "AF":
            a = np.array([[24.0, -30.0]], np.float32)
            ap = L._a_pangea("AF", a)
            qq = a * (1 - m) + ap * m
            sitio = (cx + qq[0, 0] * k, cy - (qq[0, 1] - 10.0) * k)
    if resalta_sa is not None and sitio:
        r = 15 * (0.85 + 0.15 * math.sin(resalta_sa * 7))
        c.drawCircle(sitio[0], sitio[1], r, _rell(AMARILLO))
        c.drawCircle(sitio[0], sitio[1], r, _trazo(4, NEGRO))
    return sitio


# ------------------------------------------------------------------ guion de rótulos (tiempos de ESCENA en s)
def _num_fecha(c, tl, W, H):
    po = _pop(tl / 0.45)
    texto(c, "252.000.000", W * 0.5, H * 0.34, 210, esc=po, rot=-2)
    if tl > 0.6:
        texto(c, "años", W * 0.5 + 330, H * 0.34 + 110, 112, fill=CREMA, esc=_pop((tl - 0.6) / 0.4), rot=-4)


def _num_cm(c, tl, W, H):
    po = _pop(tl / 0.4)
    x0, x1, y = W * 0.5 - 330, W * 0.5 + 330, H * 0.50
    u = _ease(tl / 0.7)
    c.drawLine(x0, y, x0 + (x1 - x0) * u, y, _trazo(11, NEGRO))
    c.drawLine(x0, y, x0 + (x1 - x0) * u, y, _trazo(5, AMARILLO))
    for xx in (x0, x0 + (x1 - x0) * u):
        c.drawLine(xx, y - 34, xx, y + 34, _trazo(11, NEGRO))
        c.drawLine(xx, y - 28, xx, y + 28, _trazo(5, AMARILLO))
    craneo(c, W * 0.5, y - 118 * po, 330 * po)
    texto(c, "18 cm", W * 0.5, y + 150, 150, esc=_pop((tl - 0.4) / 0.4), rot=1.5)


def _num_cuatro(c, tl, W, H):
    texto(c, "4", W * 0.5 - 150, H * 0.52, 340, esc=_pop(tl / 0.4), rot=-3)
    texto(c, "fósiles", W * 0.5 + 170, H * 0.52, 130, fill=CREMA, esc=_pop((tl - 0.25) / 0.4), rot=2)
    for i in range(4):
        u = _pop((tl - 0.15 - 0.40 * i) / 0.35)
        if u > 0:
            hueso(c, W * 0.5 - 345 + i * 230, H * 0.69, 170 * u, -18 + 14 * i)


def _interrogante(c, tl, W, H):
    u = _pop(tl / 0.5)
    bal = 4 * math.sin(tl * 5.0)
    texto(c, "?", W * 0.5, H * 0.58, 520, esc=u, rot=bal)
    if tl > 0.8:
        etiqueta(c, "una pregunta sin respuesta", W * 0.5, H * 0.76, 68, rot=-1.5, esc=_pop((tl - 0.8) / 0.4))


def _cajon_t(c, tl, W, H):
    u = _pop(tl / 0.5)
    cajon(c, W * 0.5, H * 0.50, 360 * u, 1.0, 4)
    if tl > 1.0:
        etiqueta(c, "la historia de este animal cabe en un cajón", W * 0.5, H * 0.78, 64, rot=-1, esc=_pop((tl - 1.0) / 0.4))


def _despues(c, tl, W, H):
    s = max(0.25, 1 - 0.75 * _ease(tl / 0.8))
    cajon(c, W * 0.5 - (W * 0.32) * _ease(tl / 0.8), H * 0.5 + (H * 0.18) * _ease(tl / 0.8), 360 * s, 1.0, 4)
    rng = np.random.default_rng(7)
    for i in range(46):                                           # lo que vino después: estallido que no cabe en el cuadro
        a = rng.uniform(0, 2 * math.pi)
        t0 = 0.5 + rng.uniform(0, 3.2)
        if tl < t0:
            continue
        r = 140 + (tl - t0) * rng.uniform(260, 520)
        x, y = W * 0.5 + r * math.cos(a) * 1.5, H * 0.5 + r * math.sin(a)
        estrella(c, x, y, 7 + 4 * rng.random(), 15 + 14 * rng.random(), 5, AMARILLO if i % 2 else CREMA, rng.uniform(0, 3))
    if tl > 0.9:
        etiqueta(c, "lo que vino después, no cabe en ningún lado", W * 0.5, H * 0.50, 78, rot=-1.5, esc=_pop((tl - 0.9) / 0.4))


def _rot_dato(c, tl, W, H, k, valor, y_pct, sub=None, rot=-1.5, col=AMARILLO):
    etiqueta(c, k, W * 0.5 - 380, H * y_pct - 130, 60, rot=-3, esc=_pop(tl / 0.35))
    texto(c, valor, W * 0.5, H * y_pct + 40, 190, fill=col, esc=_pop((tl - 0.15) / 0.45), rot=rot)
    if sub:
        etiqueta(c, sub, W * 0.5, H * y_pct + 150, 60, rot=1.2, esc=_pop((tl - 0.55) / 0.4))


def _era(c, tl, W, H):
    _rot_dato(c, tl, W, H, "ERA", "Paleozoico", 0.38)


def _periodo(c, tl, W, H):
    _rot_dato(c, tl, W, H, "PERÍODO", "Pérmico", 0.30, "el último de esa era")
    per = ["Cámbrico", "Ordovícico", "Silúrico", "Devónico", "Carbonífero", "Pérmico"]
    x0, wseg, y = W * 0.5 - 6 * 118 / 2 * 1.15, 118 * 1.15, H * 0.70
    for i, nm in enumerate(per):
        u = _pop((tl - 0.9 - 0.18 * i) / 0.3)
        if u <= 0:
            continue
        ult = i == 5
        r = skia.Rect(x0 + i * wseg + 3, y - 38 * u, x0 + (i + 1) * wseg - 3, y + 38 * u)
        c.drawRoundRect(r, 8, 8, _rell(AMARILLO if ult else CREMA))
        c.drawRoundRect(r, 8, 8, _trazo(4, NEGRO))
        f = _font(22, False)
        w = f.measureText(nm)
        c.drawString(nm, x0 + (i + 0.5) * wseg - w / 2, y + 7, f, _rell(NEGRO))


def _fecha(c, tl, W, H):
    _rot_dato(c, tl, W, H, "FECHA", "−252.000.000", 0.40, "años antes de Cristo, más o menos")


def _lugar(c, tl, W, H):
    etiqueta(c, "LUGAR", W * 0.20, H * 0.26, 62, rot=-3, esc=_pop(tl / 0.35))
    texto(c, "Sudáfrica", W * 0.20, H * 0.40, 130, esc=_pop((tl - 0.2) / 0.45), rot=-2)
    mapa_sa(c, W * 0.70, H * 0.55, 34, _ease((tl - 0.3) / 1.2), _ease((tl - 2.0) / 0.8))
    if tl > 2.0:
        etiqueta(c, "cuenca del Karoo", W * 0.70, H * 0.50, 56, rot=-2, esc=_pop((tl - 2.0) / 0.4))
        etiqueta(c, "(esquema)", W * 0.70 + 190, H * 0.86, 36, rot=1)


def _km2(c, tl, W, H):
    texto(c, "600.000 km²", W * 0.5, H * 0.34, 190, esc=_pop(tl / 0.45), rot=-1.5)
    if tl > 1.0:
        u = _pop((tl - 1.0) / 0.4)
        x0 = W * 0.5
        for i in range(2):
            bx = x0 - 220 + i * 440
            r = skia.Rect(bx - 150 * u, H * 0.62 - 105 * u, bx + 150 * u, H * 0.62 + 105 * u)
            c.drawRoundRect(r, 26, 26, _rell(CREMA))
            c.drawRoundRect(r, 26, 26, _trazo(5, NEGRO))
            f = _font(36, False)
            for j, tx in enumerate(("provincia de", "Buenos Aires")):
                w = f.measureText(tx)
                c.drawString(tx, bx - w / 2, H * 0.62 - 10 + j * 44, f, _rell(NEGRO))
        c.drawRoundRect(skia.Rect(x0 - 410 * u, H * 0.62 - 150 * u, x0 + 410 * u, H * 0.62 + 150 * u), 40, 40, _trazo(7, AMARILLO))
        if tl > 1.7:
            texto(c, "× 2", x0, H * 0.84, 120, fill=CREMA, esc=_pop((tl - 1.7) / 0.4), rot=2)


def _atlantico(c, tl, W, H):
    k, cx, cy = 5.2, W * 0.5, H * 0.50
    m = _ease((tl - 1.6) / 2.8)
    mundo(c, cx, cy, k, m, u=_ease(tl / 0.8))
    if tl < 1.7:
        etiqueta(c, "Atlántico: todavía no", W * 0.5 - 150, H * 0.66, 70, rot=-2, esc=_pop((tl - 0.3) / 0.4))
    elif tl > 3.6:
        texto(c, "Pangea", W * 0.84, H * 0.72, 170, esc=_pop((tl - 3.6) / 0.45), rot=-2)


def _sur(c, tl, W, H):
    k, cx, cy = 5.2, W * 0.5, H * 0.50
    sitio = mundo(c, cx, cy, k, 1.0, u=1.0, resalta_sa=tl)
    texto(c, "Pangea", W * 0.84, H * 0.72, 170, rot=-2)
    if tl > 0.5 and sitio:
        u = _ease((tl - 0.9) / 0.8)
        lx, ly = W * 0.17, H * 0.80
        x0a, y0a = lx + 150, ly - 40
        c.drawLine(x0a, y0a, x0a + (sitio[0] - 20 - x0a) * u, y0a + (sitio[1] + 12 - y0a) * u, _trazo(10, NEGRO))
        c.drawLine(x0a, y0a, x0a + (sitio[0] - 20 - x0a) * u, y0a + (sitio[1] + 12 - y0a) * u, _trazo(5, AMARILLO))
        etiqueta(c, "mucho más al sur", lx, ly, 72, rot=-2, esc=_pop((tl - 0.5) / 0.4))


def _rocas(c, tl, W, H):
    etiqueta(c, "rocas rojizas", W * 0.25, H * 0.30, 68, rot=-3, esc=_pop(tl / 0.4))
    if tl > 2.0:
        etiqueta(c, "ríos que cambian de lugar", W * 0.72, H * 0.60, 68, rot=2, esc=_pop((tl - 2.0) / 0.4))


def _titulo(c, tl, W, H):
    texto(c, "Vetusodon", W * 0.5, H * 0.34, 250, esc=_pop(tl / 0.45), rot=-2)
    for i, tx in enumerate(("robusto", "hocico ancho", "patas cortas")):
        u = _pop((tl - 1.2 - 1.1 * i) / 0.35)
        if u > 0:
            etiqueta(c, tx, W * (0.22 + 0.28 * i), H * (0.80 + 0.02 * (i % 2)), 62, rot=(-3, 2, -2)[i], esc=u)


def _final(c, tl, W, H):
    u = _pop(tl / 0.45)
    etiqueta(c, "quedate hasta el final", W * 0.5, H * 0.20, 82, rot=-1.5, esc=u)
    if tl > 1.2:
        texto(c, "?", W * 0.80, H * 0.60, 380, esc=_pop((tl - 1.2) / 0.5), rot=4 * math.sin(tl * 5))
        etiqueta(c, "su mandíbula guarda algo", W * 0.5, H * 0.80, 70, rot=1.5, esc=_pop((tl - 1.4) / 0.4))
    if tl > 4.6:
        etiqueta(c, "que estás usando ahora mismo", W * 0.5, H * 0.90, 64, rot=-1.5, esc=_pop((tl - 4.6) / 0.4))


ESCENAS = {
    "01": [(0.55, 3.75, _num_fecha), (3.85, 6.55, _num_cm), (6.65, 9.15, _num_cuatro), (9.30, 12.95, _interrogante), (13.30, 17.75, _cajon_t), (17.85, 22.9, _despues)],
    "02": [(0.55, 4.45, _era), (4.55, 8.75, _periodo), (8.85, 13.35, _fecha), (13.75, 19.2, _lugar), (19.5, 24.3, _km2), (24.55, 29.0, _atlantico), (29.2, 33.6, _sur)],
    "03": [(0.9, 7.5, _rocas), (7.66, 14.5, _titulo), (14.9, 23.2, _final)],
}


def _vestir(img, items, t, W, H):
    surf = skia.Surface.MakeRaster(skia.ImageInfo.Make(W, H, skia.ColorType.kRGBA_8888_ColorType, skia.AlphaType.kPremul_AlphaType))
    c = surf.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    hay = False
    for (t0, t1, fn) in items:
        if t0 <= t < t1:
            tl = t - t0
            sal = _ease((t1 - t) / 0.28)
            c.save()
            c.translate(W / 2, H / 2)
            c.scale(0.9 + 0.1 * sal, 0.9 + 0.1 * sal)
            c.translate(-W / 2, -H / 2)
            fn(c, tl, W, H)
            c.restore()
            hay = True
            alpha = sal
    if not hay:
        return img
    arr = np.array(surf.makeImageSnapshot().toarray()).astype(np.float32) / 255.0
    a = arr[..., 3:4]
    return img * (1 - a) + arr[..., :3]


def frame(pl, t, W, H, pipe):
    return pipe._paisaje(pl, t)


def superponer(img, pl, t_esc, pipe):
    items = ESCENAS.get(pl["esc"])
    if not items:
        return img
    h, w = img.shape[:2]
    return _vestir(img, items, t_esc, w, h)


if __name__ == "__main__":
    import cv2
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/intro.jpg"
    esc = sys.argv[2] if len(sys.argv) > 2 else "01"
    ts = [float(a) for a in sys.argv[3:]] or [1.5, 5.0, 7.5, 10.5, 15.0, 20.0]
    bg = np.full((1080, 1920, 3), (0.42, 0.42, 0.43), np.float32)
    tiles = []
    for t in ts:
        im = superponer(bg.copy(), {"esc": esc}, t, None)
        im = cv2.resize((np.clip(im, 0, 1) * 255).astype(np.uint8), (640, 360), interpolation=cv2.INTER_AREA)[..., ::-1].copy()
        cv2.putText(im, f"{esc} {t:.1f}", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        tiles.append(im)
    while len(tiles) % 3:
        tiles.append(np.zeros_like(tiles[0]))
    cv2.imwrite(out, np.vstack([np.hstack(tiles[i:i + 3]) for i in range(0, len(tiles), 3)]))
