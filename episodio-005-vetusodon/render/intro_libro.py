#!/usr/bin/env python3
"""Intro de ráfaga (v3): 13 cortes en ~17 s con las cifras clave, en los colores del libro (burdeos de la tapa · oro-oliva de la mano · crema de las hojas), dibujada por código.

Cortes (cada uno ≤ 1,7 s, con golpe de entrada, temblor y deriva de cámara; ninguno queda quieto):
  A libro (3D, malla con textura) · B «252» · C «MILLONES DE AÑOS» + regla del tiempo · D eras del Paleozoico · E sello PÉRMICO ·
  F Pangea + alfiler en el Karoo (Sudáfrica) · G «600 000 km²» · H Pangea, «un solo continente» · I cajón con 4 fósiles · J cráneo y regla «18 cm» ·
  K título VETUSODON · L mandíbula resaltada · M huesecillos → tu oído («lo estás usando ahora»).
Los instantes salen de las líneas de la escena 01 (inicio y duración reales de la voz): cada corte cae sobre la frase que ilustra.

  frame(t, plan, W=1920, H=1080)  → float32 RGB (H, W, 3) 0..1;   plan = plan(lineas, dur)
  python3 intro_libro.py hoja salida.png        hoja de contacto de los 13 cortes
  python3 intro_libro.py video salida.mp4       la intro completa (con las duraciones reales de tiempos_v4)
"""
import math
import sys
from pathlib import Path

import cv2
import numpy as np
import skia

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

FPS = 24
INTER = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
CAVEAT = str(AQUI / "fuentes" / "Caveat.ttf")
# colores del libro (sin gris, sin blanco, sin negro)
BURD, BURD_O, BURD_C = (118, 32, 44), (66, 16, 32), (158, 52, 52)
ORO, OLIVA, OLIVA_O = (222, 198, 82), (150, 140, 46), (98, 90, 28)
CREMA, CREMA_O, TINTA = (242, 226, 186), (206, 178, 126), (52, 18, 32)
_F = {}
_BG = {}


# ------------------------------------------------------------------ utilidades
def col(c, a=255):
    return skia.Color(int(c[0]), int(c[1]), int(c[2]), int(a))


def fuente(px, tipo="inter"):
    k = (int(px), tipo)
    if k not in _F:
        ruta = INTER if (tipo == "inter" and Path(INTER).exists()) else CAVEAT
        f = skia.Font(skia.Typeface.MakeFromFile(ruta), int(px))
        f.setSubpixel(True)
        _F[k] = f
    return _F[k]


def pint(c, a=255, estilo=skia.Paint.kFill_Style, w=1.0, cap=skia.Paint.kRound_Cap, join=skia.Paint.kRound_Join, blur=0.0, aspero=0.0):
    p = skia.Paint(AntiAlias=True, Color=col(c, a), Style=estilo, StrokeWidth=w)
    p.setStrokeCap(cap)
    p.setStrokeJoin(join)
    if blur > 0:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    if aspero > 0:
        p.setPathEffect(skia.DiscretePathEffect.Make(6.0, aspero))
    return p


def trazo(c, w, a=255, **k):
    return pint(c, a, skia.Paint.kStroke_Style, w, **k)


def ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def sal(u):
    """Salida rápida: 1 − (1−u)³."""
    u = min(1.0, max(0.0, u))
    return 1 - (1 - u) ** 3


def golpe(u):
    """0→1 con sobrepaso y rebote corto (impacto de sello)."""
    u = min(1.0, max(0.0, u))
    if u >= 1:
        return 1.0
    return 1 - math.exp(-6.5 * u) * math.cos(10.5 * u)


def tiembla(tl, amp=14.0, dur=0.35, semilla=0):
    """Temblor que se apaga: (dx, dy) en px a los tl segundos del inicio del corte."""
    if tl > dur:
        return 0.0, 0.0
    k = (1 - tl / dur) ** 2
    return amp * k * math.sin(tl * 71 + semilla), amp * 0.7 * k * math.cos(tl * 83 + semilla * 1.7)


def texto(c, s, x, y, px, color, alin="c", tipo="inter", a=255, trk=0.0):
    f = fuente(px, tipo)
    w = f.measureText(s) + trk * max(len(s) - 1, 0)
    x0 = x - (w / 2 if alin == "c" else (w if alin == "d" else 0))
    if trk == 0.0:
        c.drawString(s, x0, y, f, pint(color, a))
    else:
        xx = x0
        for ch in s:
            c.drawString(ch, xx, y, f, pint(color, a))
            xx += f.measureText(ch) + trk
    return w


def texto_borde(c, s, x, y, px, relleno, borde, grosor, sombra=(30, 8, 20), alin="c", tipo="inter", trk=0.0):
    """Texto con contorno grueso y sombra marcada (estilo sello/cartel)."""
    f = fuente(px, tipo)
    w = f.measureText(s) + trk * max(len(s) - 1, 0)
    x0 = x - (w / 2 if alin == "c" else (w if alin == "d" else 0))
    for capa, (dx, dy, cc, st, gw) in enumerate([(grosor * 0.9, grosor * 1.1, sombra, False, 0), (0, 0, borde, True, grosor * 2), (0, 0, relleno, False, 0)]):
        xx = x0 + dx
        for ch in (s if trk else [s]):
            p = pint(cc, 255, skia.Paint.kStroke_Style if st else skia.Paint.kFill_Style, gw, join=skia.Paint.kRound_Join)
            c.drawString(ch, xx, y + dy, f, p)
            xx += f.measureText(ch) + trk
    return w


def suave(pts, cerrado=True):
    """Curva Catmull-Rom → Bézier por los puntos."""
    P = skia.Path()
    n = len(pts)
    P.moveTo(*pts[0])
    rng = range(n) if cerrado else range(n - 1)
    for i in rng:
        p0, p1, p2, p3 = pts[(i - 1) % n], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        if not cerrado:
            p0 = pts[max(i - 1, 0)]
            p3 = pts[min(i + 2, n - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        P.cubicTo(c1[0], c1[1], c2[0], c2[1], p2[0], p2[1])
    if cerrado:
        P.close()
    return P


def gradiente(x0, y0, x1, y1, c0, c1):
    return skia.GradientShader.MakeLinear([(x0, y0), (x1, y1)], [col(c0), col(c1)])


def relleno_grad(x0, y0, x1, y1, c0, c1):
    p = skia.Paint(AntiAlias=True)
    p.setShader(gradiente(x0, y0, x1, y1, c0, c1))
    return p


# ------------------------------------------------------------------ fondos (cuero burdeos, pergamino oliva, papel crema), con textura
def _fondo(nombre, W, H):
    k = (nombre, W, H)
    if k in _BG:
        return _BG[k]
    from pintura import libro_tex as LT
    rng = np.random.default_rng({"burdeos": 1, "oliva": 2, "crema": 3, "burdeos2": 4}[nombre])
    if nombre in ("burdeos", "burdeos2"):
        img = LT.cuero(H, W, rng, base=(104, 28, 40) if nombre == "burdeos" else (84, 22, 36))
    elif nombre == "oliva":
        img = LT.cuero(H, W, rng, base=(128, 120, 44))
    else:
        img = LT.cuero(H, W, rng, base=(226, 206, 160))
        img = img * 0.55 + 0.45 * np.array(CREMA, np.float32)[None, None, :] / 255.0
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.hypot((xx - W / 2) / (W * 0.62), (yy - H / 2) / (H * 0.70))
    vig = np.clip(1.05 - 0.62 * r ** 2.2, 0.40, 1.05)
    img = img * vig[..., None]
    _BG[k] = np.clip(img, 0, 1).astype(np.float32)
    return _BG[k]


def _np_a_skia(a):
    u8 = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    u8 = np.dstack([u8, np.full(u8.shape[:2], 255, np.uint8)])
    return skia.Image.fromarray(np.ascontiguousarray(u8), skia.ColorType.kRGBA_8888_ColorType, skia.AlphaType.kOpaque_AlphaType)


def fondo(c, nombre, W, H, zoom=1.0, dx=0.0, dy=0.0, rot=0.0):
    img = _np_a_skia(_fondo(nombre, W, H))
    c.save()
    c.translate(W / 2 + dx, H / 2 + dy)
    c.rotate(rot)
    c.scale(zoom * 1.08, zoom * 1.08)
    c.drawImage(img, -W / 2, -H / 2, skia.SamplingOptions(skia.FilterMode.kLinear))
    c.restore()


# ------------------------------------------------------------------ piezas dibujadas por código
PANGEA = [(120, 170), (190, 128), (260, 112), (340, 96), (420, 90), (500, 104), (560, 100), (640, 92), (700, 92), (770, 108), (830, 134), (900, 190), (892, 240),
          (846, 270), (796, 284), (742, 306), (700, 346), (690, 388), (652, 414), (606, 440), (596, 474), (630, 500), (690, 512), (752, 528), (806, 562), (832, 626),
          (808, 690), (760, 744), (690, 786), (628, 818), (580, 862), (520, 912), (452, 936), (392, 922), (348, 886), (306, 840), (262, 782), (200, 724), (166, 668),
          (146, 610), (112, 540), (92, 470), (84, 400), (78, 330), (88, 262)]
KAROO = (548, 772)                                        # sur de África dentro de Pangea
CUENCA = [(0, -60), (50, -48), (82, -10), (74, 30), (30, 58), (-24, 52), (-70, 24), (-82, -22), (-44, -52)]


def disco_tierra(c, cx, cy, R, rot=0.0, zoom=1.0, foco=(500, 500), pin=0.0, t=0.0, mar=BURD_O):
    """Globo con Pangea: mar burdeos con graticula, continente oro-oliva con costas, alfiler en el Karoo (pin 0..1 = caída)."""
    c.save()
    c.translate(cx, cy)
    circ = skia.Path()
    circ.addCircle(0, 0, R)
    c.drawPath(circ, relleno_grad(-R, -R, R, R, (96, 24, 42), mar))
    c.clipPath(circ, doAntiAlias=True)
    s = R * 2.0 / 1000.0 * zoom
    c.rotate(rot)
    c.scale(s, s)
    c.translate(-foco[0], -foco[1])
    # graticula
    for k in range(-2, 13):
        c.drawLine(k * 100.0, -400, k * 100.0, 1400, trazo(OLIVA_O, 3.0 / max(s, 0.2), 140))
        c.drawLine(-400, k * 100.0, 1400, k * 100.0, trazo(OLIVA_O, 3.0 / max(s, 0.2), 140))
    # sombra y costa
    cont = suave(PANGEA)
    c.save()
    c.translate(10, 14)
    c.drawPath(cont, pint((40, 8, 22), 150, blur=10))
    c.restore()
    c.drawPath(cont, relleno_grad(80, 80, 900, 940, (214, 192, 78), (118, 108, 34)))
    c.save()
    c.clipPath(cont, doAntiAlias=True)
    rs = np.random.default_rng(5)
    for _ in range(46):                                    # relieve/vegetación: manchas oliva
        x, y = rs.uniform(80, 900), rs.uniform(90, 930)
        r = rs.uniform(20, 70)
        c.drawOval(skia.Rect.MakeXYWH(x - r, y - r * 0.6, r * 2, r * 1.2), pint(rs.choice([OLIVA, OLIVA_O, (176, 156, 60)]), 70, blur=r * 0.35))
    c.restore()
    c.drawPath(cont, trazo(CREMA, 7.0 / max(s, 0.3), 235, aspero=1.4))
    c.drawPath(cont, trazo(BURD_O, 2.2 / max(s, 0.3), 200))
    for (txt, x, y, ang) in (("LAURASIA", 400, 190, -4), ("GONDWANA", 400, 640, -4), ("TETIS", 760, 400, 90)):
        c.save()
        c.translate(x, y)
        c.rotate(ang)
        texto(c, txt, 0, 0, 58 if txt != "TETIS" else 44, BURD_O if txt != "TETIS" else CREMA_O, "c", "inter", int(200 * min(1.0, max(0.0, (1.9 - zoom) / 0.6))), trk=10)   # con el zoom los rótulos se desvanecen (no se cortan en el borde)
        c.restore()
    if pin > 0:
        px, py = KAROO
        r = (130 * (1 - pin) + 18) if pin < 1 else 18
        for k in range(3):                                   # ondas del impacto
            u = (t * 1.2 + k / 3.0) % 1.0
            c.drawCircle(px, py, 16 + 70 * u, trazo(CREMA, 5.0 / max(s, 0.3), int(200 * (1 - u))))
        alto = (1 - sal(pin)) * 260
        c.save()
        c.translate(px, py - alto)
        c.drawLine(0, 0, 0, -6, trazo(BURD_O, 3))
        c.drawCircle(0, -66, 34, pint((60, 14, 30), 120, blur=3))
        c.drawLine(0, -34, 0, 0, trazo((216, 200, 160), 7.0))
        c.drawCircle(0, -42, 28, pint(BURD_C))
        c.drawCircle(0, -42, 28, trazo(CREMA, 5))
        c.drawCircle(-9, -52, 8, pint(CREMA, 190))
        c.restore()
    c.restore()
    c.drawCircle(cx, cy, R, trazo(CREMA, 7))
    c.drawCircle(cx, cy, R + 13, trazo(ORO, 3, 190))


def cuenca(c, cx, cy, escala, u, t=0.0):
    """Mancha de la cuenca del Karoo rayada (se va rellenando con u)."""
    pts = [(x * escala + cx, y * escala + cy) for x, y in CUENCA]
    P = suave(pts)
    c.drawPath(P, pint(BURD_O, 120, blur=14))
    c.save()
    c.clipPath(P, doAntiAlias=True)
    c.drawPath(P, relleno_grad(cx - 90 * escala, cy - 70 * escala, cx + 90 * escala, cy + 70 * escala, (222, 198, 82), (150, 140, 46)))
    n = int(40 * u)
    for k in range(n):                                     # rayado diagonal que se va dibujando
        x = cx - 130 * escala + k * (260 * escala / 40)
        c.drawLine(x, cy - 90 * escala, x + 90 * escala, cy + 90 * escala, trazo(BURD, 3.5, 210))
    c.restore()
    c.drawPath(P, trazo(CREMA, 6, 240, aspero=1.2))


# cráneo de perfil (sinápsido): contorno en una caja de 1000×500
CRANEO = [(58, 262), (120, 236), (200, 214), (290, 192), (380, 170), (470, 148), (560, 128), (650, 112), (740, 108), (820, 122), (880, 160), (918, 216), (930, 286), (906, 346),
          (860, 372), (790, 384), (700, 394), (600, 402), (490, 404), (380, 398), (280, 386), (200, 372), (130, 350), (84, 318)]
MANDIBULA = [(120, 352), (200, 372), (280, 388), (380, 400), (490, 406), (600, 404), (700, 396), (790, 386), (860, 374), (906, 348), (880, 420), (820, 446), (740, 452),
             (640, 440), (520, 432), (400, 424), (290, 410), (190, 392), (130, 372)]


def craneo(c, cx, cy, ancho, mand_resalte=0.0, huesos_resalte=0.0, t=0.0, rot=0.0):
    """Cráneo de perfil, estilo fósil dibujado: hueso crema con sombra ámbar, órbita, ventana temporal, colmillos y suturas. Centro (cx, cy), `ancho` en px."""
    s = ancho / 1000.0
    c.save()
    c.translate(cx, cy)
    c.rotate(rot)
    c.scale(s, s)
    c.translate(-500, -260)
    cr = suave(CRANEO)
    md = suave(MANDIBULA)
    c.save()
    c.translate(14, 22)
    c.drawPath(cr, pint((40, 8, 22), 120, blur=16))
    c.drawPath(md, pint((40, 8, 22), 120, blur=16))
    c.restore()
    # mandíbula (detrás del cráneo en el dibujo, un tono más oscuro)
    gm = relleno_grad(0, 340, 0, 460, (232, 206, 150), (176, 138, 88))
    c.drawPath(md, gm)
    c.drawPath(md, trazo((120, 80, 50), 4, 200))
    # cráneo
    g = relleno_grad(0, 100, 0, 410, (246, 232, 196), (196, 162, 108))
    c.drawPath(cr, g)
    c.save()
    c.clipPath(cr, doAntiAlias=True)
    rs = np.random.default_rng(9)
    for _ in range(60):                                    # mota y poros del hueso
        x, y = rs.uniform(60, 930), rs.uniform(110, 400)
        r = rs.uniform(3, 16)
        c.drawOval(skia.Rect.MakeXYWH(x - r, y - r * 0.7, r * 2, r * 1.4), pint(rs.choice([(176, 138, 88), (222, 198, 150), (150, 110, 70)]), 70, blur=2.5))
    c.restore()
    c.drawPath(cr, trazo((110, 70, 44), 5, 230, aspero=0.9))
    # órbita, ventana temporal, narina, arco cigomático, suturas
    orb = skia.Path()
    orb.addOval(skia.Rect.MakeXYWH(380, 188, 150, 116))
    c.drawPath(orb, pint((74, 28, 34)))
    c.drawPath(orb, trazo((120, 78, 48), 5))
    c.drawOval(skia.Rect.MakeXYWH(410, 212, 70, 60), pint((34, 12, 26), 220))
    c.drawOval(skia.Rect.MakeXYWH(430, 222, 18, 18), pint(CREMA, 190))
    vt = skia.Path()
    vt.addOval(skia.Rect.MakeXYWH(620, 168, 190, 116))
    c.drawPath(vt, pint((74, 28, 34)))
    c.drawPath(vt, trazo((120, 78, 48), 6))
    c.drawOval(skia.Rect.MakeXYWH(104, 244, 36, 20), pint((74, 28, 34)))
    for pts in ([(540, 160), (580, 210), (600, 262), (590, 330)], [(300, 200), (340, 260), (350, 330)], [(180, 238), (230, 290), (250, 350)]):
        c.drawPath(suave(pts, False), trazo((130, 90, 58), 3, 180))
    c.drawPath(suave([(620, 300), (700, 322), (800, 322), (860, 300)], False), trazo((120, 78, 48), 5, 200))
    # dientes: incisivos, colmillo grande y postcaninos
    dent = lambda x, y, w, h: _diente(c, x, y, w, h)
    for k in range(4):
        dent(92 + k * 16, 320 - k * 2, 14, 40)
    dent(190, 342, 40, 128)
    for k in range(6):
        dent(268 + k * 42, 372 + k * 4, 22, 34 - k * 2)
    for k in range(4):
        dent(150 + k * 60, 376 + k * 2, 16, 26)
    if mand_resalte > 0:                                   # mandíbula resaltada: halo oro pulsante y contorno
        a = mand_resalte * (0.55 + 0.45 * math.sin(t * 14))
        c.drawPath(md, trazo(ORO, 22, int(150 * a), blur=14))
        c.drawPath(md, trazo(ORO, 8, int(255 * mand_resalte)))
    if huesos_resalte > 0:                                 # articulación: tres huesecillos que luego se vuelven los del oído
        for (x, y, r) in ((884, 372, 26), (850, 392, 18), (820, 404, 13)):
            c.drawCircle(x, y, r * 2.2, pint(ORO, int(180 * huesos_resalte * (0.6 + 0.4 * math.sin(t * 16))), blur=r))
            c.drawCircle(x, y, r, pint(CREMA, int(255 * huesos_resalte)))
            c.drawCircle(x, y, r, trazo(BURD, 4, int(255 * huesos_resalte)))
    c.restore()


def _diente(c, x, y, w, h):
    P = skia.Path()
    P.moveTo(x, y)
    P.quadTo(x + w * 0.5, y + h * 1.04, x + w, y)
    P.close()
    c.drawPath(P, relleno_grad(x, y, x, y + h, (250, 240, 206), (206, 176, 120)))
    c.drawPath(P, trazo((120, 78, 48), 2.5, 220))


def fosil(c, k, cx, cy, tam, u):
    """Cuatro fósiles del cajón: 0 colmillo · 1 casquete craneal · 2 fragmento de mandíbula · 3 vértebra. `u` = aparición 0..1."""
    c.save()
    c.translate(cx, cy)
    s = tam * (0.25 + 0.75 * golpe(u)) / 100.0
    c.scale(s, s)
    c.rotate((1 - u) * 25)
    sombra = pint((36, 8, 20), 120, blur=7)
    hueso = relleno_grad(-50, -50, 50, 50, (248, 234, 200), (190, 152, 100))
    borde = trazo((110, 70, 44), 3.2, 230, aspero=0.8)
    if k == 0:
        P = skia.Path()
        P.moveTo(-18, -60)
        P.cubicTo(30, -50, 36, 20, 12, 70)
        P.cubicTo(8, 30, -4, 0, -18, -10)
        P.close()
    elif k == 1:
        P = suave([(-60, 6), (-40, -34), (0, -50), (46, -36), (66, 4), (44, 40), (0, 52), (-40, 40)])
    elif k == 2:
        P = skia.Path()
        P.moveTo(-70, 10)
        P.cubicTo(-40, -22, 40, -26, 72, -2)
        P.cubicTo(60, 28, -30, 46, -70, 10)
        P.close()
    else:
        P = suave([(-36, -30), (-14, -38), (14, -38), (36, -30), (30, -4), (14, 6), (30, 30), (36, 40), (14, 44), (-14, 44), (-36, 40), (-30, 30), (-14, 6), (-30, -4)])
    c.save()
    c.translate(5, 8)
    c.drawPath(P, sombra)
    c.restore()
    c.drawPath(P, hueso)
    c.drawPath(P, borde)
    if k == 2:
        for i in range(4):
            _diente(c, -50 + i * 24, -14 + (i % 2), 11, 22)
    if k == 1:
        c.drawPath(suave([(-30, -10), (0, 6), (28, -12)], False), trazo((130, 90, 58), 2.5))
    c.restore()


def oido(c, cx, cy, tam, u, t):
    """Oído estilizado: caracol (cóclea en espiral), tres huesecillos y ondas de sonido que entran."""
    c.save()
    c.translate(cx, cy)
    s = tam / 400.0
    c.scale(s, s)
    # ondas entrando
    for k in range(4):
        w = (t * 1.6 + k / 4.0) % 1.0
        r = 300 - 250 * w
        a = int(230 * math.sin(math.pi * w) * u)
        c.drawArc(skia.Rect.MakeXYWH(-r - 160, -r, r * 2, r * 2), -45, 90, False, trazo(ORO, 12, a))
    # caracol
    pts = []
    for i in range(70):
        th = i / 69 * 5.6
        r = 112 * (1 - i / 69 * 0.82)
        pts.append((r * math.cos(th) * 1.05 + 40, r * math.sin(th)))
    c.drawPath(suave(pts, False), trazo((36, 8, 20), 46 * u + 1, 110, blur=6))
    c.drawPath(suave(pts, False), trazo(CREMA_O, 40 * u + 1))
    c.drawPath(suave(pts, False), trazo(CREMA, 20 * u + 1))
    # huesecillos: martillo, yunque, estribo
    for (x, y, r, a) in ((-70, -58, 34, 20), (-102, 4, 28, -10), (-76, 66, 20, 35)):
        c.save()
        c.translate(x, y)
        c.rotate(a)
        P = skia.Path()
        P.moveTo(-r, -r * 0.3)
        P.quadTo(0, -r * 1.1, r, -r * 0.2)
        P.quadTo(r * 1.1, r * 0.9, 0, r)
        P.quadTo(-r * 1.1, r * 0.8, -r, -r * 0.3)
        c.drawPath(P, pint(ORO, int(160 * u), blur=14))
        c.drawPath(P, pint(CREMA, int(255 * u)))
        c.drawPath(P, trazo(BURD, 5, int(255 * u)))
        c.restore()
    c.restore()


def sello(c, s, cx, cy, px, u, rot=-5.0, color=CREMA, fondo_c=BURD, borde_c=ORO, tipo="inter"):
    """Sello de caja: rectángulo con doble borde y texto, golpea con rebote (u 0..1) y deja ruido de tinta."""
    k = golpe(u)
    if u <= 0:
        return
    f = fuente(px, tipo)
    w = f.measureText(s) + px * 0.9
    h = px * 1.55
    c.save()
    c.translate(cx, cy)
    c.rotate(rot)
    c.scale(0.55 + 0.45 * k + 0.0, 0.55 + 0.45 * k)
    a = int(255 * min(1.0, u * 4))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-w / 2 + 12, -h / 2 + 16, w, h), 10, 10), pint((24, 4, 14), 150, blur=9))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h), 10, 10), pint(fondo_c, a))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-w / 2 + 10, -h / 2 + 10, w - 20, h - 20), 6, 6), trazo(borde_c, 6, a))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-w / 2 + 22, -h / 2 + 22, w - 44, h - 44), 4, 4), trazo(borde_c, 2.5, int(a * 0.8)))
    texto(c, s, 0, px * 0.36, px, color, "c", tipo, a)
    c.restore()


def cinta_tiempo(c, W, H, u, y, ocultar=None):
    """Regla del tiempo profundo: se desliza muy rápido y frena en «252»."""
    c.drawRect(skia.Rect.MakeXYWH(0, y - 46, W, 92), pint(BURD_O, 235))
    c.drawLine(0, y - 46, W, y - 46, trazo(ORO, 4))
    c.drawLine(0, y + 46, W, y + 46, trazo(ORO, 4))
    base = 252.0 * (1 - sal(u))                                 # millones de años que se «ven» en el centro: arranca lejos y llega a 252
    esc = 14.0                                                  # px por millón de años
    for k in range(-30, 31):
        v = round(base / 10) * 10 + k * 10
        x = W / 2 + (v - base) * esc * 4.0
        if x < -80 or x > W + 80:
            continue
        c.drawLine(x, y - 30, x, y + 30, trazo(CREMA, 5 if v % 50 else 8))
        if v % 50 == 0 and v >= 0:
            texto(c, str(int(v)), x, y + 36 + 0, 30, CREMA_O, "c", "inter")
    c.drawLine(W / 2, y - 80, W / 2, y + 80, trazo(ORO, 8))
    P = skia.Path()
    P.moveTo(W / 2 - 22, y - 96)
    P.lineTo(W / 2 + 22, y - 96)
    P.lineTo(W / 2, y - 62)
    P.close()
    c.drawPath(P, pint(ORO))


ERAS = [("CÁMBRICO", (150, 140, 46)), ("ORDOVÍCICO", (118, 108, 34)), ("SILÚRICO", (176, 156, 60)), ("DEVÓNICO", (140, 70, 44)), ("CARBONÍFERO", (98, 90, 28)), ("PÉRMICO", (170, 52, 48))]


def eras(c, W, H, u, tl):
    """Seis bandas (eras del Paleozoico) que entran de golpe una tras otra y terminan en el Pérmico encendido."""
    n = len(ERAS)
    h = 112
    y0 = H / 2 - n * h / 2
    for i, (nom, cc) in enumerate(ERAS):
        ui = sal(min(1, max(0, (u * (n + 1.2) - i) / 1.0)))
        if ui <= 0:
            continue
        x = -W * (1 - ui)
        w = W * (0.55 + 0.07 * i)
        ultimo = i == n - 1
        c.drawRect(skia.Rect.MakeXYWH(x, y0 + i * h, w, h - 10), pint(cc, 255))
        c.drawRect(skia.Rect.MakeXYWH(x, y0 + i * h, w, h - 10), trazo(CREMA if ultimo else ORO, 5 if ultimo else 3))
        texto(c, nom, x + 42, y0 + i * h + h * 0.66, 62, CREMA, "i", "inter")
        texto(c, "%d M.a." % (539, 485, 444, 419, 359, 299)[i], x + w - 30, y0 + i * h + h * 0.66, 40, ORO, "d", "inter")
    return y0, h


# ------------------------------------------------------------------ plan: instantes de cada corte a partir de las líneas de la escena 01
def plan(lineas, dur):
    """lineas = [dict(t, dur)] de la escena 01 (t relativo al inicio de la escena). Devuelve lista de (nombre, t0, t1)."""
    L = [(l["t"], l["t"] + l["dur"]) for l in lineas[:4]]
    while len(L) < 4:
        a = L[-1][1] + 0.3 if L else 0.5
        L.append((a, a + 3.8))
    a0, a1 = L[0]
    b0, b1 = L[1]
    c0, c1 = L[2]
    d0, d1 = L[3]
    p = lambda u0, u1, x0, x1: (x0 + (x1 - x0) * u0, x0 + (x1 - x0) * u1)
    cuts = [("A", 0.0, a0)]
    segs = [("B", 0.00, 0.28, a0, a1), ("C", 0.28, 0.55, a0, a1), ("D", 0.55, 0.78, a0, a1), ("E", 0.78, 1.0, a0, a1),
            ("F", 0.00, 0.34, b0, b1), ("G", 0.34, 0.68, b0, b1), ("H", 0.68, 1.0, b0, b1),
            ("I", 0.00, 0.30, c0, c1), ("J", 0.30, 0.64, c0, c1), ("K", 0.64, 1.0, c0, c1),
            ("L", 0.00, 0.40, d0, d1), ("M", 0.40, 0.68, d0, d1), ("N", 0.68, 1.0, d0, d1)]
    prev = a0
    for nom, u0, u1, x0, x1 in segs:
        t0 = x0 + (x1 - x0) * u0
        t1 = x0 + (x1 - x0) * u1
        t0 = prev if cuts[-1][2] != t0 else t0
        cuts.append((nom, min(prev, t0), t1))
        prev = t1
    # alisa: cada corte empieza donde termina el anterior
    out = []
    for i, (nom, t0, t1) in enumerate(cuts):
        s = out[-1][2] if out else 0.0
        e = t1 if i < len(cuts) - 1 else dur
        out.append((nom, s, e))
    out[-1] = (out[-1][0], out[-1][1], dur)
    return out


# ------------------------------------------------------------------ cortes
def _libro_a(c, W, H, tl, dur, libro):
    fondo(c, "burdeos", W, H, 1.0 + 0.04 * tl, 0, 0)
    u = sal(tl / max(dur, 0.2) * 1.6)
    d = 1.5 + 3.4 * (1 - u)                                # el libro llega desde cerca de la cámara
    rock = (1 - u) * 0.5 + 0.06 * math.sin(tl * 9) * (1 - ease(tl / dur))
    from pintura.mascota_proc import _rot
    R = _rot(0.12 * (1 - u) + rock * 0.5, rock * 0.6, math.radians(-90 + 14 * (1 - u)))
    pre = libro.libro_solo(W, H, R, (0, 0, 0), (0.28, -0.85, d + 0.9), (0, 0, 0), 2150 * H / 1080.0, ssaa=2)
    img = _np_a_skia(np.clip(pre[..., :3] + 0.0, 0, 1))
    # sombra del libro sobre la tapa
    return pre


def corte(c, nom, tl, dur, W, H, libro=None):
    """Dibuja el corte `nom` (instante local tl en s, duración dur). Devuelve (RGBA del libro 3D si es el A)."""
    u = tl / max(dur, 1e-3)
    sx, sy = tiembla(tl, 16, 0.32, ord(nom))
    c.save()
    c.translate(sx, sy)
    if nom == "B":                                                    # 252
        fondo(c, "burdeos", W, H, 1.0 + 0.07 * u, 0, -10 * u)
        n = int(252 * sal(min(1, tl / 0.55)))
        k = golpe(min(1, tl / 0.28)) if tl > 0.55 else 0.4 + 0.6 * ease(tl / 0.55)
        c.save()
        c.translate(W / 2, H * 0.55)
        sc = 0.78 + 0.22 * k
        c.scale(sc, sc)
        c.save()
        c.rotate(-3)
        texto_borde(c, "%d" % n, 0, 190, 640, CREMA, ORO, 9, (30, 6, 18), "c", "inter")
        c.restore()
        c.restore()
        texto(c, "MILLONES", W / 2, H * 0.16, 70, ORO, "c", "inter", int(255 * ease(tl / 0.4)), trk=18)
    elif nom == "C":                                                  # MILLONES DE AÑOS + regla
        fondo(c, "oliva", W, H, 1.0 + 0.05 * u)
        cinta_tiempo(c, W, H, min(1.0, tl / (dur * 0.75)), H * 0.30)
        k = golpe(min(1, tl / 0.35))
        c.save()
        c.translate(W / 2, H * 0.66)
        c.scale(0.7 + 0.3 * k, 0.7 + 0.3 * k)
        c.rotate(2)
        texto_borde(c, "252 MILLONES", 0, 0, 190, CREMA, BURD, 8, (40, 8, 22), "c", "inter")
        texto_borde(c, "DE AÑOS", 0, 200, 190, CREMA, BURD, 8, (40, 8, 22), "c", "inter")
        c.restore()
    elif nom == "D":                                                  # eras del Paleozoico
        fondo(c, "burdeos2", W, H, 1.0 + 0.04 * u)
        texto(c, "PALEOZOICO", W / 2, 150, 92, ORO, "c", "inter", 255, trk=12)
        eras(c, W, H, min(1.0, tl / (dur * 0.92)), tl)
    elif nom == "E":                                                  # sello PÉRMICO
        fondo(c, "oliva", W, H, 1.0 + 0.06 * (1 - u), 0, 0, rot=1.5 * (1 - u))
        sello(c, "PÉRMICO", W / 2, H * 0.47, 260, min(1.0, tl / 0.32), -6.0)
        if tl > 0.3:
            texto(c, "EL FINAL DEL PALEOZOICO", W / 2, H * 0.80, 74, BURD_O, "c", "inter", int(255 * ease((tl - 0.3) / 0.3)), trk=6)
        for k in range(14):                                          # salpicadura de tinta al golpear
            ang = k / 14 * 2 * math.pi + 0.4
            r = 380 * sal(min(1, tl / 0.25)) + 40 * (k % 3)
            c.drawCircle(W / 2 + math.cos(ang) * r * 1.4, H * 0.47 + math.sin(ang) * r * 0.55, 6 + (k % 4) * 3, pint(BURD, int(220 * (1 - ease(tl / dur)))))
    elif nom == "F":                                                  # Pangea + alfiler en el Karoo
        fondo(c, "burdeos", W, H, 1.0 + 0.03 * u)
        z = 1.0 + 1.1 * ease(u)
        foco = (500 + (KAROO[0] - 500) * ease(u), 500 + (KAROO[1] - 500) * ease(u))
        disco_tierra(c, W * 0.5, H * 0.52, 470, rot=-8 * (1 - u), zoom=z, foco=foco, pin=min(1.0, max(0.0, (tl - 0.30) / 0.30)), t=tl)
        if tl > 0.45:
            k = golpe((tl - 0.45) / 0.3)
            c.save()
            c.translate(W * 0.5, H * 0.90)
            c.scale(0.8 + 0.2 * k, 0.8 + 0.2 * k)
            texto_borde(c, "SUDÁFRICA · CUENCA DEL KAROO", 0, 0, 62, CREMA, BURD_O, 7, (24, 4, 14), "c", "inter")
            c.restore()
    elif nom == "G":                                                  # 600 000 km²
        fondo(c, "oliva", W, H, 1.0 + 0.05 * u)
        n = int(600000 * sal(min(1, tl / 0.5)))
        s = ("%d" % n)
        s = (s[:-3] + " " + s[-3:]) if len(s) > 3 else s
        k = golpe(min(1, tl / 0.3))
        c.save()
        c.translate(W * 0.36, H * 0.47)
        c.scale(0.8 + 0.2 * k, 0.8 + 0.2 * k)
        c.rotate(-2)
        texto_borde(c, s, 0, 90, 250, CREMA, BURD, 8, (40, 8, 22), "c", "inter")
        c.restore()
        texto_borde(c, "km²", W * 0.36, H * 0.82, 170, ORO, BURD, 7, (40, 8, 22), "c", "inter")
        cuenca(c, W * 0.80, H * 0.50, 3.0 * (0.8 + 0.2 * k), min(1.0, tl / 0.7), tl)
    elif nom == "H":                                                  # un solo continente: Pangea
        fondo(c, "burdeos2", W, H, 1.0 + 0.04 * u)
        disco_tierra(c, W * 0.5, H * 0.535, 400, rot=6 * u - 4, zoom=1.0 + 0.05 * u, pin=1.0, t=tl)
        k = golpe(min(1, tl / 0.3))
        c.save()
        c.translate(W * 0.5, H * 0.115)
        c.scale(0.8 + 0.2 * k, 0.8 + 0.2 * k)
        texto_borde(c, "UN SOLO CONTINENTE", 0, 0, 84, CREMA, BURD_O, 7, (24, 4, 14), "c", "inter", trk=4)
        c.restore()
        sello(c, "PANGEA", W * 0.5, H * 0.92, 100, min(1.0, max(0.0, (tl - 0.35) / 0.25)), 3.0, CREMA, OLIVA_O, ORO)
    elif nom == "I":                                                  # cajón con 4 fósiles
        fondo(c, "crema", W, H, 1.0 + 0.04 * u)
        ca = sal(min(1.0, tl / 0.35))
        c.save()
        c.translate(W * 0.5, H * 0.54 + (1 - ca) * 600)
        w, h = 1500, 560
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-w / 2 + 14, -h / 2 + 20, w, h), 22, 22), pint((40, 8, 22), 130, blur=14))
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h), 22, 22), relleno_grad(0, -h / 2, 0, h / 2, (132, 40, 46), (84, 22, 36)))
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-w / 2 + 26, -h / 2 + 26, w - 52, h - 52), 12, 12), trazo(ORO, 6))
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-120, h / 2 - 76, 240, 40), 20, 20), pint(ORO))
        for i in range(4):                                           # compartimientos con fósiles
            cx = -w / 2 + 190 + i * 374
            c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(cx - 150, -h / 2 + 62, 300, 330), 14, 14), pint((226, 204, 158)))
            c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(cx - 150, -h / 2 + 62, 300, 330), 14, 14), trazo((120, 78, 48), 4))
            fosil(c, i, cx, -h / 2 + 228, 270, min(1.0, max(0.0, (tl - 0.25 - i * 0.13) / 0.35)))
        c.restore()
        k = golpe(min(1, max(0, tl - 0.1) / 0.3))
        c.save()
        c.translate(W * 0.5, H * 0.13)
        c.scale(0.7 + 0.3 * k, 0.7 + 0.3 * k)
        texto_borde(c, "4 FÓSILES", 0, 0, 150, CREMA, BURD, 8, (40, 8, 22), "c", "inter")
        c.restore()
    elif nom == "J":                                                  # cráneo + regla 18 cm
        fondo(c, "oliva", W, H, 1.0 + 0.05 * u)
        k = golpe(min(1, tl / 0.3))
        craneo(c, W * 0.5, H * 0.46, 1400 * (0.86 + 0.14 * k), 0.0, 0.0, tl, rot=-2.5 + 3.0 * u)
        w = 1400 * 0.86 * 0.95 * sal(min(1.0, max(0.0, (tl - 0.3) / 0.45)))
        y = H * 0.83
        c.drawLine(W / 2 - 600, y, W / 2 - 600 + w * 0.88, y, trazo(CREMA, 9))
        c.drawLine(W / 2 - 600, y - 26, W / 2 - 600, y + 26, trazo(CREMA, 9))
        c.drawLine(W / 2 - 600 + w * 0.88, y - 26, W / 2 - 600 + w * 0.88, y + 26, trazo(CREMA, 9))
        for q in range(19):
            xx = W / 2 - 600 + w * 0.88 * q / 18
            c.drawLine(xx, y, xx, y + (16 if q % 5 else 24), trazo(CREMA, 4))
        if tl > 0.55:
            kk = golpe((tl - 0.55) / 0.3)
            c.save()
            c.translate(W / 2, H * 0.92)
            c.scale(0.7 + 0.3 * kk, 0.7 + 0.3 * kk)
            texto_borde(c, "18 cm", 0, 0, 130, CREMA, BURD, 8, (40, 8, 22), "c", "inter")
            c.restore()
    elif nom == "K":                                                  # título
        fondo(c, "burdeos", W, H, 1.0 + 0.06 * (1 - u))
        k = golpe(min(1, tl / 0.3))
        c.save()
        c.translate(W * 0.5, H * 0.50)
        c.rotate(-3 + 3 * ease(u))
        c.scale(0.55 + 0.45 * k, 0.55 + 0.45 * k)
        texto_borde(c, "VETUSODON", 0, 90, 236, CREMA, ORO, 10, (24, 4, 14), "c", "inter", trk=4)
        c.restore()
        if tl > 0.35:
            texto(c, "EL GRANDE", W * 0.5, H * 0.78, 92, ORO, "c", "inter", int(255 * ease((tl - 0.35) / 0.3)), trk=26)
        for kx in range(18):
            ang = kx / 18 * 2 * math.pi
            r = (330 + 50 * (kx % 3)) * sal(min(1, tl / 0.3))
            c.drawCircle(W / 2 + math.cos(ang) * r * 1.6, H * 0.5 + math.sin(ang) * r * 0.5, 4 + (kx % 4) * 3, pint(ORO, int(210 * (1 - ease(u)))))
    elif nom == "L":                                                  # mandíbula resaltada
        fondo(c, "oliva", W, H, 1.0 + 0.05 * u)
        z = 1.0 + 1.0 * ease(min(1, tl / 0.4))
        craneo(c, W * 0.5 - (W * 0.1) * ease(u) * z + 80, H * 0.42 - 150 * ease(u) * (z - 1) + 40, 1400 * z, mand_resalte=sal(min(1, tl / 0.3)), t=tl, rot=-2.0)
        k = golpe(min(1, max(0.0, tl - 0.15) / 0.3))
        c.save()
        c.translate(W * 0.5, H * 0.90)
        c.scale(0.75 + 0.25 * k, 0.75 + 0.25 * k)
        texto_borde(c, "LA MANDÍBULA", 0, 0, 112, CREMA, BURD, 8, (40, 8, 22), "c", "inter", trk=4)
        c.restore()
    elif nom == "M":                                                  # huesecillos de la articulación brillan
        fondo(c, "burdeos2", W, H, 1.0 + 0.05 * u)
        a = ease(min(1, tl / 0.3))
        z = 1.0 + 0.5 * ease(u)
        craneo(c, W * 0.5 - 170 * ease(u), H * 0.47, 1300 * z, huesos_resalte=a, t=tl, rot=-2.0)
        k = golpe(min(1, max(0.0, tl - 0.15) / 0.3))
        c.save()
        c.translate(W * 0.5, H * 0.90)
        c.scale(0.75 + 0.25 * k, 0.75 + 0.25 * k)
        texto_borde(c, "TRES HUESECILLOS", 0, 0, 104, CREMA, BURD_O, 7, (24, 4, 14), "c", "inter", trk=3)
        c.restore()
    elif nom == "N":                                                  # ...que hoy son los de tu oído
        fondo(c, "oliva", W, H, 1.0 + 0.04 * u)
        k = sal(min(1.0, tl / 0.35))
        oido(c, W * 0.5, H * 0.46, 1000 * (0.85 + 0.15 * k), k, tl)
        kk = golpe(min(1, max(0.0, tl - 0.15) / 0.3))
        c.save()
        c.translate(W * 0.5, H * 0.90)
        c.scale(0.75 + 0.25 * kk, 0.75 + 0.25 * kk)
        texto_borde(c, "LOS DE TU OÍDO, AHORA", 0, 0, 104, CREMA, BURD, 8, (40, 8, 22), "c", "inter", trk=2)
        c.restore()
    c.restore()


# ------------------------------------------------------------------ cuadro final
_LIB = None


def _libro():
    global _LIB
    if _LIB is None:
        from pintura.mascota_proc import MascotaProc
        _LIB = MascotaProc(px=100, res_tex=1800)
    return _LIB


def frame(t, plan_, W=1920, H=1080):
    """Fotograma de la intro en el instante t (s desde el inicio de la escena 01)."""
    nom, t0, t1 = plan_[-1]
    for (n, a, b) in plan_:
        if a <= t < b:
            nom, t0, t1 = n, a, b
            break
    tl, dur = max(0.0, t - t0), max(t1 - t0, 1e-3)
    surf = skia.Surface.MakeRaster(skia.ImageInfo.Make(W, H, skia.kRGBA_8888_ColorType, skia.kPremul_AlphaType))
    c = surf.getCanvas()
    if nom == "A":
        libro = _libro()
        fondo(c, "burdeos", W, H, 1.0 + 0.04 * tl)
        u = sal(tl / max(dur, 0.2) * 1.5)
        d = 1.9 + 1.5 * (1 - u)
        rock = 0.5 * (1 - u) + 0.05 * math.sin(tl * 11) * (1 - ease(tl / dur))
        from pintura.mascota_proc import _rot
        R = _rot(0.20 * (1 - u) + rock * 0.3, rock * 0.5, math.radians(-90 + 16 * (1 - u)))
        pre = libro.libro_solo(W, H, R, (0, 0, 0), (0.22 * d / 1.9, -0.62 * d / 1.9, d), (0, 0, 0), 2150 * H / 1080.0, ssaa=2)
        # sombra proyectada detrás y el libro
        a = np.clip(pre[..., 3:4], 0, 1)
        base = np.array(surf.makeImageSnapshot().toarray())[..., :3].astype(np.float32) / 255.0
        sh = cv2.GaussianBlur(np.roll(np.roll(a[..., 0], 26, 0), 22, 1), (0, 0), 20)
        base = base * (1 - 0.55 * sh[..., None])
        img = base * (1 - a) + pre[..., :3]
    else:
        corte(c, nom, tl, dur, W, H)
        img = np.array(surf.makeImageSnapshot().toarray())[..., :3].astype(np.float32) / 255.0
    # posproceso: grano de papel, viñeta suave, destello de corte y desenfoque de movimiento en los 2 primeros cuadros
    rs = np.random.default_rng(int(t * FPS) + 3)
    img = img + (rs.standard_normal((H // 2, W // 2)).astype(np.float32).repeat(2, 0).repeat(2, 1)[..., None] * 0.012)
    if tl < 2.5 / FPS and nom != "A":
        k = 1 - tl / (2.5 / FPS)
        ker = np.zeros((1, 41), np.float32)
        ker[0, :] = 1.0 / 41
        img = img * (1 - 0.6 * k) + cv2.filter2D(img, -1, ker) * 0.6 * k
        img = img * (1 - 0.35 * k) + np.array(CREMA, np.float32)[None, None, :] / 255.0 * 0.35 * k
    return np.clip(img, 0, 1).astype(np.float32)


# ------------------------------------------------------------------ pruebas
def _plan_real():
    from tiempos_v4 import cargar
    E = [e for e in cargar() if e["esc"] == "01"][0]
    return plan(E["lineas"], E["dur"]), E


def _hoja(ruta):
    P, E = _plan_real()
    print([(n, round(a, 2), round(b, 2)) for n, a, b in P])
    ims = []
    for (n, a, b) in P:
        t = a + min(b - a - 0.05, 0.55)
        ims.append(cv2.resize(frame(t, P), (640, 360), interpolation=cv2.INTER_AREA))
    while len(ims) % 4:
        ims.append(np.zeros_like(ims[0]))
    filas = [np.hstack(ims[i: i + 4]) for i in range(0, len(ims), 4)]
    cv2.imwrite(ruta, cv2.cvtColor((np.vstack(filas) * 255).astype(np.uint8), cv2.COLOR_RGB2BGR))


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "hoja":
        _hoja(sys.argv[2])
