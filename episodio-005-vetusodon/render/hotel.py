#!/usr/bin/env python3
"""Escena final (36): el hotel de los científicos, en corte, de noche temprano.

Edificio escalonado de 5 habitaciones sobre pasto; un científico por cuarto con su reposo propio:
  0 Rubidge  lee con los pies sobre una silla junto a la fogata (hogar de piedra)
  1 Smith    las manos sobre una mesa mirando un mapa; la bolsa de explorador a la derecha de su pierna derecha
  2 Abdala   dibuja y descarta hojas (el trazo del lápiz sigue el dibujo, apenas visible)
  3 Gaetano  mide un cráneo con calibre
  4 Owen     anota y gruñe (asset pintado de biblioteca/owen.py)
y, abajo a la derecha, la casita del perro con la mascota durmiendo. Cada plano es un recorrido de cámara ≤ 4 s.

  frame(pl, t, W, H, pipe) -> float32 RGB (H, W, 3)
"""
import math
import sys
from pathlib import Path

import numpy as np
import skia

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI / "personajes"))
sys.path.insert(0, str(AQUI.parent / "biblioteca"))
import cientificos as CI  # noqa: E402
import cv2  # noqa: E402
import sprites3d as S3D  # noqa: E402

CW, CH = 2560, 1440
RW, RH = 380, 300
SX, SY = 400, 150
X0, YB0 = 200, 1110
SUELO = 1135                                           # línea del pasto
S = 0.28                                               # escala del científico (unidades de cabeza → px)
LINEA = (40, 24, 20)
ROOMS = [dict(x=X0 + k * SX, yb=YB0 - k * SY) for k in range(5)]
PUERTO = (2290, SUELO)                                 # casita del perro

# cámara por plano de la escena 36: (cx, cy, zoom) inicio → fin
def _centro(k):
    r = ROOMS[k]
    return (r["x"] + RW / 2, r["yb"] - RH / 2 + 5)


CAMARAS = [
    ((1230, 740, 1.06), (1260, 730, 1.12)),                                            # 0 gran angular del hotel
    ((_centro(0)[0] - 10, _centro(0)[1] - 2, 4.55), (_centro(0)[0] + 24, _centro(0)[1] - 2, 4.90)),   # 1 Rubidge: la habitación llena la pantalla
    ((_centro(1)[0] + 40, _centro(1)[1] - 2, 4.90), (_centro(1)[0] + 6, _centro(1)[1] - 2, 4.55)),    # 2 Smith
    ((_centro(2)[0] - 6, _centro(2)[1] - 2, 4.55), (_centro(2)[0] + 26, _centro(2)[1] - 2, 4.90)),    # 3 Abdala
    ((_centro(3)[0] - 14, _centro(3)[1] - 2, 4.90), (_centro(3)[0] + 18, _centro(3)[1] - 2, 4.55)),   # 4 Gaetano
    ((_centro(4)[0] + 4, _centro(4)[1] - 2, 4.55), (_centro(4)[0] - 22, _centro(4)[1] - 2, 4.90)),    # 5 Owen
    ((PUERTO[0] - 60, PUERTO[1] - 70, 3.40), (PUERTO[0] - 20, PUERTO[1] - 80, 3.10)),         # 6 casita del perro
    ((1450, 800, 1.38), (1150, 740, 1.12)),                                            # 7 plano general final (se aleja)
]


def _p(col, a=255, **kw):
    return skia.Paint(AntiAlias=True, Color=skia.Color(int(col[0]), int(col[1]), int(col[2]), int(a)), **kw)


def _tr(w, col=LINEA, a=255):
    return skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=w, Color=skia.Color(int(col[0]), int(col[1]), int(col[2]), int(a)),
                      StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join)


def caja(c, x, y, w, h, col, r=0, borde=3.0, sombra=False):
    rr = skia.Rect(x, y, x + w, y + h)
    if r:
        c.drawRoundRect(rr, r, r, _p(col))
        if borde:
            c.drawRoundRect(rr, r, r, _tr(borde))
    else:
        c.drawRect(rr, _p(col))
        if borde:
            c.drawRect(rr, _tr(borde))


def degrade(c, x, y, w, h, c0, c1, horizontal=False):
    sh = skia.GradientShader.MakeLinear([skia.Point(x, y), skia.Point(x + (w if horizontal else 0), y + (0 if horizontal else h))],
                                        [skia.Color(*c0), skia.Color(*c1)], [0.0, 1.0])
    c.drawRect(skia.Rect(x, y, x + w, y + h), skia.Paint(AntiAlias=True, Shader=sh))


def brillo(c, x, y, r, col, a, a2=0):
    sh = skia.GradientShader.MakeRadial(skia.Point(x, y), r, [skia.Color(col[0], col[1], col[2], int(a)), skia.Color(col[0], col[1], col[2], int(a2))], [0.0, 1.0])
    c.drawCircle(x, y, r, skia.Paint(AntiAlias=True, Shader=sh))


# =================================================================== fondo estático (se graba una vez)
def _fondo():
    rec = skia.PictureRecorder()
    c = rec.beginRecording(CW, CH)
    degrade(c, 0, 0, CW, SUELO, (30, 24, 62), (232, 138, 84))                       # cielo de atardecer
    rng = np.random.default_rng(3)
    for _ in range(70):                                                              # estrellas
        c.drawCircle(rng.uniform(0, CW), rng.uniform(0, 520), rng.uniform(1.2, 2.8), _p((255, 244, 214), rng.integers(120, 240)))
    brillo(c, 2000, 1060, 640, (255, 170, 96), 120)
    for i, (hx, hh, col) in enumerate([(300, 220, (66, 46, 82)), (1100, 300, (58, 40, 76)), (1900, 240, (62, 44, 80))]):   # colinas lejanas
        p = skia.Path()
        p.moveTo(hx - 900, SUELO)
        p.cubicTo(hx - 500, SUELO - hh * 1.3, hx + 500, SUELO - hh * 1.3, hx + 900, SUELO)
        c.drawPath(p, _p(col))
    degrade(c, 0, SUELO - 40, CW, CH - SUELO + 40, (76, 104, 58), (28, 52, 36))        # pasto
    for _ in range(420):
        x, y = rng.uniform(0, CW), rng.uniform(SUELO, CH)
        c.drawLine(x, y, x + rng.uniform(-6, 6), y - rng.uniform(10, 26), _tr(2.4, (96 + rng.integers(0, 40), 140 + rng.integers(0, 40), 70), 200))
    # --- edificio escalonado: base de ladrillo bajo cada cuarto (la parte que no da a la vista) y cuerpo de cada habitación
    for k, r in enumerate(ROOMS):
        x, yb = r["x"], r["yb"]
        if yb < SUELO - 10:
            caja(c, x - 10, yb, RW + 20, SUELO - yb + 12, (122, 82, 66), borde=3.5)
            for j in range(int((SUELO - yb) // 26) + 1):
                yy = yb + 26 * (j + 1)
                c.drawLine(x - 10, yy, x + RW + 10, yy, _tr(2.2, (80, 52, 42), 180))
                for q in range(int(RW // 52) + 1):
                    off = 26 if j % 2 else 0
                    c.drawLine(x + off + q * 52, yy - 26, x + off + q * 52, yy, _tr(2.2, (80, 52, 42), 150))
    for k, r in enumerate(ROOMS):
        _cuarto(c, k, r)
    # techo y letrero sobre el cuarto más alto
    r = ROOMS[4]
    tech = skia.Path()
    tech.moveTo(r["x"] - 30, r["yb"] - RH)
    tech.lineTo(r["x"] + RW / 2, r["yb"] - RH - 110)
    tech.lineTo(r["x"] + RW + 30, r["yb"] - RH)
    tech.close()
    c.drawPath(tech, _p((120, 54, 52)))
    c.drawPath(tech, _tr(4))
    caja(c, r["x"] + RW / 2 - 120, r["yb"] - RH - 210, 240, 70, (232, 214, 170), r=8, borde=4)
    f = skia.Font(skia.Typeface.MakeFromFile(str(AQUI / "fuentes" / "Caveat.ttf")), 62)
    f.setEmbolden(True)
    w = f.measureText("HOTEL")
    c.drawString("HOTEL", r["x"] + RW / 2 - w / 2, r["yb"] - RH - 158, f, _p((60, 30, 28)))
    for k in range(4):                                                               # cornisas entre cuartos
        r = ROOMS[k]
        caja(c, r["x"] - 12, r["yb"] - RH - 14, RW + 24, 16, (112, 78, 64), borde=3)
    _casita(c)
    return rec.finishRecordingAsPicture()


_PALETA = [((196, 168, 128), (150, 112, 82)), ((178, 188, 160), (132, 118, 84)), ((200, 170, 160), (140, 100, 80)), ((172, 186, 196), (120, 108, 92)),
           ((206, 186, 150), (146, 106, 78))]


def _pared(c, k, x, yb, w, off=0):
    """Papel pintado a rayas + sombra superior + piso con tablones + zócalo, de ancho `w` desde `x` (`off` mantiene el compás de las rayas al extender el cuarto)."""
    y = yb - RH
    paleta = _PALETA[k]
    caja(c, x, y, w, RH, paleta[0], borde=0)
    for q in range(-(off % 38) - 38, int(w) + 38, 38):                                # papel pintado a rayas
        c.drawRect(skia.Rect(x + q, y, x + q + 16, yb), _p(oscuro(paleta[0], 0.93), 255))
    degrade(c, x, y, w, RH * 0.7, (0, 0, 0, 60), (0, 0, 0, 0))
    caja(c, x, yb - 26, w, 26, paleta[1], borde=0)                                    # piso
    for q in range(-(off % 64), int(w), 64):
        c.drawLine(x + q, yb - 26, x + q, yb, _tr(2, (70, 48, 36), 160))
    caja(c, x, yb - 36, w, 12, oscuro(paleta[1], 0.8), borde=2.5)                     # zócalo


def _cuarto(c, k, r):
    x, yb = r["x"], r["yb"]
    y = yb - RH
    _pared(c, k, x, yb, RW)
    c.drawRect(skia.Rect(x, y, x + RW, yb), _tr(5))
    # ventana (el cielo de atardecer entra por ella)
    wx, wy, ww, wh = x + (RW - 120 if k % 2 == 0 else 28), y + 36, 92, 108
    degrade(c, wx, wy, ww, wh, (44, 36, 86), (244, 150, 90))
    c.drawLine(wx + ww / 2, wy, wx + ww / 2, wy + wh, _tr(4))
    c.drawLine(wx, wy + wh / 2, wx + ww, wy + wh / 2, _tr(4))
    c.drawRect(skia.Rect(wx, wy, wx + ww, wy + wh), _tr(5))
    cort = skia.Path()
    cort.moveTo(wx - 16, wy - 8)
    cort.cubicTo(wx + 22, wy + 40, wx + 12, wy + 80, wx - 12, wy + wh + 14)
    cort.lineTo(wx - 22, wy + wh + 14)
    cort.close()
    c.drawPath(cort, _p((142, 56, 62)))
    c.drawPath(cort, _tr(3))
    # lámpara colgante con luz tibia
    lx = x + RW * (0.5 if k not in (1,) else 0.62)
    c.drawLine(lx, y, lx, y + 52, _tr(3))
    pan = skia.Path()
    pan.moveTo(lx - 28, y + 76)
    pan.lineTo(lx - 12, y + 52)
    pan.lineTo(lx + 12, y + 52)
    pan.lineTo(lx + 28, y + 76)
    pan.close()
    c.drawPath(pan, _p((226, 190, 96)))
    c.drawPath(pan, _tr(3))
    brillo(c, lx, y + 90, 210, (255, 214, 130), 150)
    _muebles_fondo(c, k, r)


def oscuro(a, k=0.62):
    return tuple(v * k for v in a)


def _muebles_fondo(c, k, r):
    x, yb = r["x"], r["yb"]
    if k == 0:                                                                       # hogar de piedra a la derecha, estante con libros a la izquierda, banquito
        caja(c, x + 262, yb - 150, 110, 124, (126, 118, 110), r=6, borde=4)
        for q in range(3):
            for j in range(4):
                c.drawLine(x + 262 + j * 28, yb - 150 + q * 40, x + 262 + j * 28, yb - 110 + q * 40, _tr(2, (70, 66, 62), 160))
        c.drawRoundRect(skia.Rect(x + 284, yb - 126, x + 350, yb - 30), 30, 30, _p((24, 16, 14)))
        c.drawRect(skia.Rect(x + 256, yb - 158, x + 380, yb - 144), _p((96, 76, 62)))
        caja(c, x + 30, yb - 250, 120, 14, (100, 70, 52), borde=3)
        for q in range(7):
            caja(c, x + 36 + q * 15, yb - 250 - 38 - (q % 3) * 6, 12, 38 + (q % 3) * 6, [(150, 60, 56), (60, 90, 120), (190, 160, 70), (80, 110, 70)][q % 4], borde=2)
        caja(c, x + 196, yb - 62, 70, 36, (116, 74, 58), r=5, borde=3.5)             # banco para los pies
    elif k == 1:                                                                     # mesa con mapa a la derecha; sombrero en una percha
        caja(c, x + 308, yb - 260, 12, 12, (120, 90, 60), borde=2)
        hat = skia.Path()
        hat.addOval(skia.Rect(x + 290, yb - 252, x + 346, yb - 238))
        c.drawPath(hat, _p((176, 150, 96)))
        c.drawPath(hat, _tr(3))
        c.drawRoundRect(skia.Rect(x + 302, yb - 276, x + 334, yb - 246), 10, 10, _p((190, 164, 108)))
        c.drawRoundRect(skia.Rect(x + 302, yb - 276, x + 334, yb - 246), 10, 10, _tr(3))
    elif k == 2:                                                                     # tintero y cuadros de dibujos en la pared
        caja(c, x + 24, yb - 250, 78, 58, (236, 226, 196), borde=3)
        c.drawLine(x + 36, yb - 206, x + 90, yb - 236, _tr(3, (60, 50, 50)))
        caja(c, x + 112, yb - 262, 54, 66, (236, 226, 196), borde=3)
        c.drawCircle(x + 139, yb - 230, 14, _tr(3, (60, 50, 50)))
    elif k == 3:                                                                     # estantería con frascos y huesos
        caja(c, x + 24, yb - 250, 124, 12, (100, 70, 52), borde=3)
        caja(c, x + 24, yb - 190, 124, 12, (100, 70, 52), borde=3)
        for q in range(4):
            caja(c, x + 34 + q * 28, yb - 288 + 38, 20, 44, (180, 210, 196), r=6, borde=2.5)
            CIHueso(c, x + 40 + q * 28, yb - 205, 44, 16 * (q - 1.5))
    elif k == 4:                                                                     # biblioteca grande y reloj
        caja(c, x + 22, yb - 290, 120, 262, (96, 66, 52), borde=4)
        for j in range(4):
            c.drawLine(x + 22, yb - 290 + 66 * j, x + 142, yb - 290 + 66 * j, _tr(3))
            for q in range(7):
                caja(c, x + 28 + q * 16, yb - 290 + 66 * j + 14, 13, 50 - (q % 3) * 6, [(150, 60, 56), (60, 80, 100), (190, 160, 70), (90, 110, 70)][q % 4], borde=2)
        c.drawCircle(x + 330, yb - 240, 30, _p((236, 226, 196)))
        c.drawCircle(x + 330, yb - 240, 30, _tr(4))
        c.drawLine(x + 330, yb - 240, x + 330, yb - 262, _tr(3))
        c.drawLine(x + 330, yb - 240, x + 344, yb - 236, _tr(3))


def CIHueso(c, x, y, L, rot):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.drawLine(-L / 2, 0, L / 2, 0, _tr(9))
    c.drawLine(-L / 2, 0, L / 2, 0, _tr(5.5, (240, 232, 208)))
    for sx in (-1, 1):
        for sy in (-1, 1):
            c.drawCircle(sx * L / 2, sy * 4, 5, _p((240, 232, 208)))
    c.restore()


def _casita(c):
    x, y = PUERTO
    # sombra y casita de madera
    brillo(c, x, y + 8, 200, (0, 0, 0), 100)
    caja(c, x - 130, y - 150, 260, 150, (150, 104, 66), borde=5)
    for q in range(1, 6):
        c.drawLine(x - 130 + q * 43, y - 150, x - 130 + q * 43, y, _tr(2.4, (90, 60, 40), 170))
    tech = skia.Path()
    tech.moveTo(x - 160, y - 150)
    tech.lineTo(x, y - 250)
    tech.lineTo(x + 160, y - 150)
    tech.close()
    c.drawPath(tech, _p((140, 52, 50)))
    c.drawPath(tech, _tr(5))
    for q in range(1, 5):
        c.drawLine(x - 160 + q * 32 + 20, y - 150 - q * 4, x - 20 + q * 5, y - 235 + q * 8, _tr(2.4, (90, 36, 34), 150))
    arco = skia.Path()
    arco.moveTo(x - 70, y)
    arco.lineTo(x - 70, y - 84)
    arco.cubicTo(x - 70, y - 150, x + 70, y - 150, x + 70, y - 84)
    arco.lineTo(x + 70, y)
    arco.close()
    c.drawPath(arco, _p((30, 20, 18)))
    c.drawPath(arco, _tr(5))
    f = skia.Font(skia.Typeface.MakeFromFile(str(AQUI / "fuentes" / "Caveat.ttf")), 38)
    f.setEmbolden(True)
    c.drawString("dulce hogar", x - f.measureText("dulce hogar") / 2, y - 158, f, _p((236, 220, 180)))


_FONDO = None


# =================================================================== figuras y utilería animada
def _brazo(c, P, hombro, mano, lado, w=(82, 64)):
    codo = CI._ik(hombro, mano, 190, 205, lado)
    CI._tubo(c, hombro, tuple(codo), w[0], w[1] * 1.02, P["ropa"], borde=5)
    CI._tubo(c, tuple(codo), mano, w[1] * 1.02, w[1] * 0.78, P["ropa"], borde=5)
    pm = skia.Path()
    pm.addOval(skia.Rect(mano[0] - 44, mano[1] - 36, mano[0] + 44, mano[1] + 38))
    CI._vol(c, pm, P["piel"], r=90, borde=5)


def _cientifico(c, quien, x, y, fase, t, pose, expr="neutral", hab=0.0, rot=0.0, esc=S, espejo=False, largo=420):
    """Dibuja a la persona con la cabeza en (x, y) (px del mundo). `pose` trae mano_i/mano_d en COORDENADAS DEL MUNDO (px) y la mirada."""
    P = CI.PERSONAS[quien]
    resp = math.sin(2 * math.pi * fase)
    ca, sa = math.cos(math.radians(-rot)), math.sin(math.radians(-rot))

    def local(w):
        dx, dy = (w[0] - x) / esc, (w[1] - y) / esc
        return (dx * ca - dy * sa, dx * sa + dy * ca)

    c.save()
    c.translate(x, y)
    c.scale(esc * (-1 if espejo else 1), esc)
    c.rotate(rot)
    c.save()
    c.translate(0, 4 * resp)
    CI._ropa(c, quien, resp, y0=240, largo=largo)
    for lado, k in ((-1, "mano_i"), (1, "mano_d")):
        if pose.get(k) is not None:
            hombro = (-195, 280) if lado < 0 else (178, 280)
            _brazo(c, P, hombro, local(pose[k]), lado)
    c.restore()
    CI.cabeza(c, quien, expr, fase, hab, pose.get("mirada"))
    c.restore()


_B3 = {}
_ESC = 2.0                                          # px de pantalla por unidad del mundo (lo fija frame())
_ROPA = {}


def _color_ropa(quien):
    """Color medio de la ropa del busto 3D (parte baja del torso en el atlas) para que las mangas coincidan con el busto."""
    if quien not in _ROPA:
        im = cv2.imread(str(AQUI.parent / 'assets' / 'cientificos3d' / ('%s_neutral_0_0.png' % quien)), cv2.IMREAD_UNCHANGED)
        col = (84, 70, 70)
        if im is not None:
            ys0, ys1, xs0, xs1 = CI._caja_persona(quien)
            sub = im[ys0:ys1, xs0:xs1]
            H, W = sub.shape[:2]
            r = sub[int(H * 0.86):int(H * 0.96), int(W * 0.30):int(W * 0.70)]
            m = r[..., 3] > 200
            if m.any():
                col = tuple(int(v) for v in r[..., :3][m].mean(0)[::-1])
        _ROPA[quien] = col
    return _ROPA[quien]


def _busto3d(c, quien, cx, ybot, h, fase, expr="neutral", hab=0.0):
    """Busto 3D (atlas de Cycles de `cientificos_3d.py`) con la base en (cx, ybot) y alto `h` (px del mundo), con contorno oscuro como el resto del hotel.
    Lo que va delante (mueble, mesa con faldón, sillón) tapa la base. Devuelve False si no hay atlas (entonces se usa el dibujo plano)."""
    if not CI.hay_3d(quien):
        return False
    paso = int(round(fase * 18)) % 18
    hb = int(max(h * 1.5, h * _ESC * 1.05) // 48 * 48)                              # resolución según el zoom (a 4,6× el busto ocupa ~800 px de alto)
    key = (quien, expr, paso, int(hab * 4), hb)
    if key not in _B3:
        if len(_B3) > 240:
            _B3.clear()
        im = CI.busto_3d(quien, expr, paso / 18.0, hb, hab, False)
        a = im[..., 3]
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        borde = cv2.dilate(a, k)
        out = np.zeros_like(im)
        out[..., :3] = LINEA
        out[..., 3] = borde
        a3 = a[..., None].astype(np.float32) / 255
        out[..., :3] = (out[..., :3] * (1 - a3) + im[..., :3] * a3).astype(np.uint8)
        _B3[key] = skia.Image.fromarray(np.ascontiguousarray(out), skia.ColorType.kRGBA_8888_ColorType, skia.AlphaType.kUnpremul_AlphaType), out.shape[1], out.shape[0]
    sk, ww, hh = _B3[key]
    c.save()
    kf = hh / float(h)                                                               # píxeles del atlas por unidad del mundo
    c.translate(cx - ww / (2.0 * kf), ybot - hh / kf)
    c.scale(1 / kf, 1 / kf)
    c.drawImage(sk, 0, 0, skia.SamplingOptions(skia.FilterMode.kLinear), None)
    c.restore()
    return True


def _mano(c, quien, x, y, r=13, rot=-20.0, dedos=True):
    """Mano: palma, cuatro dedos en abanico y pulgar (más grande y con contorno que se lee a 1080p)."""
    piel = CI.PERSONAS[quien]["piel"] if quien in CI.PERSONAS else (232, 186, 150)       # Owen no está en PERSONAS: mismo tono que su busto 3D
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    if dedos:
        for j in range(4):
            a = (-24 + 16 * j)
            c.save()
            c.rotate(a)
            c.drawRoundRect(skia.Rect(r * 0.15, -r * 0.20, r * 1.55 - 0.08 * r * abs(j - 1.5), r * 0.26), r * 0.22, r * 0.22, _p(piel))
            c.drawRoundRect(skia.Rect(r * 0.15, -r * 0.20, r * 1.55 - 0.08 * r * abs(j - 1.5), r * 0.26), r * 0.22, r * 0.22, _tr(2.4))
            c.restore()
        c.save()
        c.rotate(-62)
        c.drawRoundRect(skia.Rect(0, -r * 0.2, r * 1.15, r * 0.28), r * 0.22, r * 0.22, _p(piel))
        c.drawRoundRect(skia.Rect(0, -r * 0.2, r * 1.15, r * 0.28), r * 0.22, r * 0.22, _tr(2.4))
        c.restore()
    c.drawOval(skia.Rect(-r, -r * 0.82, r * 0.55, r * 0.82), _p(piel))
    c.drawOval(skia.Rect(-r, -r * 0.82, r * 0.55, r * 0.82), _tr(2.8))
    c.restore()


def _brazos3d(c, quien, cx, ybot, h, mi, md):
    """Brazos con manga que salen de los hombros del busto 3D (hombros ≈ ±0,38·h de la línea central y 0,31·h sobre la base) hasta las manos.
    Se dibujan DESPUÉS del busto y ANTES de la mesa: la mesa tapa lo que queda detrás; las manos se dibujan encima con `_mano`."""
    ropa = _color_ropa(quien)
    for lado, mano in ((-1, mi), (1, md)):
        if mano is None:
            continue
        sh = (cx + lado * 0.375 * h, ybot - 0.30 * h)
        c1 = CI._ik(sh, mano, 0.40 * h, 0.40 * h, lado)
        c2 = CI._ik(sh, mano, 0.40 * h, 0.40 * h, -lado)
        codo = c1 if (c1[1] + 0.35 * abs(c1[0] - cx)) > (c2[1] + 0.35 * abs(c2[0] - cx)) else c2          # el codo cuelga hacia abajo y afuera
        CI._tubo(c, sh, tuple(codo), 0.150 * h, 0.125 * h, ropa, borde=4.5)
        CI._tubo(c, tuple(codo), mano, 0.125 * h, 0.088 * h, ropa, borde=4.5)
        c.drawCircle(codo[0], codo[1], 0.060 * h, _p(ropa))                          # codo redondeado: sin costura
        c.drawCircle(sh[0], sh[1], 0.074 * h, _p(ropa))                              # hombrera: sin costura con el busto


def _llama(c, x, y, t, s=1.0):
    brillo(c, x, y - 30 * s, 190 * s, (255, 150, 60), 140)
    for q, (wd, hh, col) in enumerate([(46, 74, (240, 90, 40)), (34, 58, (252, 160, 50)), (20, 40, (255, 232, 130))]):
        ph = t * (7.0 + q * 2.3) + q * 1.7
        c.save()
        c.translate(x, y)
        c.scale(s, s)
        p = skia.Path()
        h = hh * (1 + 0.14 * math.sin(ph))
        p.moveTo(-wd / 2, 0)
        p.cubicTo(-wd * 0.6 + 6 * math.sin(ph * 1.3), -h * 0.55, -wd * 0.1, -h * 0.7, 6 * math.sin(ph), -h)
        p.cubicTo(wd * 0.2, -h * 0.7, wd * 0.6 + 6 * math.sin(ph * 1.1), -h * 0.5, wd / 2, 0)
        p.close()
        c.drawPath(p, _p(col, 235))
        c.restore()
    rng = np.random.default_rng(int(t * 6) % 97)
    for _ in range(3):                                                              # chispas
        u = (t * 1.3 + rng.random()) % 1.0
        c.drawCircle(x + rng.uniform(-30, 30) * s, y - 40 * s - u * 120 * s, 3.2 * (1 - u), _p((255, 214, 120), int(255 * (1 - u))))


def _hoja_papel(c, x, y, w, h, rot=0.0, a=255, rayas=True):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.drawRect(skia.Rect(-w / 2, -h / 2, w / 2, h / 2), _p((244, 236, 212), a))
    c.drawRect(skia.Rect(-w / 2, -h / 2, w / 2, h / 2), _tr(2.4, LINEA, a))
    if rayas:
        for q in range(1, 5):
            c.drawLine(-w / 2 + 4, -h / 2 + q * h / 5, w / 2 - 4, -h / 2 + q * h / 5, _tr(1.2, (160, 140, 110), int(a * 0.6)))
    c.restore()


def _mesa(c, x0, x1, ytop, alto=96, col=(128, 86, 62), faldon=True):
    if faldon:
        caja(c, x0 + 8, ytop + 10, x1 - x0 - 16, 58, oscuro(col, 0.92), borde=3.5)
    caja(c, x0, ytop, x1 - x0, 14, oscuro(col, 1.12), borde=3.5)
    caja(c, x0 + 10, ytop + 14, 10, alto - 14, col, borde=3)
    caja(c, x1 - 20, ytop + 14, 10, alto - 14, col, borde=3)


# ---- cuarto 0: Rubidge
def _r0(c, t):
    r = ROOMS[0]
    x, yb = r["x"], r["yb"]
    fase = (t / 2.8) % 1.0
    _llama(c, x + 317, yb - 34, t, 1.05)
    # sillón (cuerpo) y respaldo
    caja(c, x + 18, yb - 140, 104, 118, (136, 70, 66), r=16, borde=4)
    es3d = _busto3d(c, "Rubidge", x + 104, yb - 52, 236, fase, "concentrado" if (t % 7.0) < 5.0 else "neutral")
    caja(c, x + 28, yb - 70, 150, 44, (150, 80, 74), r=14, borde=4)
    if es3d:
        _brazos3d(c, "Rubidge", x + 104, yb - 52, 236, (x + 92, yb - 124), (x + 168, yb - 124))
    c.save()
    c.translate(x + 82, yb - 160)
    P = CI.PERSONAS["Rubidge"]
    # cuerpo: tronco inclinado hacia atrás, muslo horizontal, pierna estirada hasta el banquito
    s = S
    hip = (x + 90, yb - 78)
    knee = (x + 190, yb - 82)
    foot = (x + 240, yb - 66)
    c.restore()
    CI._tubo(c, hip, knee, 40, 34, (92, 74, 60), borde=4)
    CI._tubo(c, knee, foot, 34, 28, (92, 74, 60), borde=4)
    zap = skia.Path()
    zap.addRoundRect(skia.Rect(foot[0] - 6, foot[1] - 18, foot[0] + 40, foot[1] + 10), 8, 8)
    c.drawPath(zap, _p((54, 38, 32)))
    c.drawPath(zap, _tr(3.5))
    # libro abierto sostenido con ambas manos
    pose = dict(mano_i=(x + 92, yb - 126), mano_d=(x + 170, yb - 126), mirada=(0.2, 0.55))
    if not es3d:
        _cientifico(c, "Rubidge", x + 108, yb - 218, fase, t, pose, "concentrado", rot=-3, esc=S)
    bx, by = x + 128, yb - 142
    c.save()
    c.translate(bx, by)
    c.rotate(-14)
    c.drawRoundRect(skia.Rect(-44, -28, 44, 28), 3, 3, _p((120, 56, 54)))
    c.drawRoundRect(skia.Rect(-44, -28, 44, 28), 3, 3, _tr(3))
    giro = (t % 4.2) / 4.2
    c.drawRect(skia.Rect(-40, -24, -1, 24), _p((244, 236, 212)))
    c.drawRect(skia.Rect(1, -24, 40, 24), _p((244, 236, 212)))
    for q in range(1, 5):
        c.drawLine(-36, -24 + q * 9, -6, -24 + q * 9, _tr(1.4, (150, 130, 100), 170))
        c.drawLine(6, -24 + q * 9, 36, -24 + q * 9, _tr(1.4, (150, 130, 100), 170))
    if giro > 0.88:                                                                 # pasa la hoja
        u = (giro - 0.88) / 0.12
        w = 38 * math.cos(u * math.pi)
        c.drawRect(skia.Rect(min(0, w), -24, max(0, w), 24), _p((250, 244, 224)))
        c.drawRect(skia.Rect(min(0, w), -24, max(0, w), 24), _tr(1.6, LINEA))
    c.restore()
    # mano del libro encima
    for xx, rr in ((bx - 38, -10), (bx + 38, 190)):
        _mano(c, "Rubidge", xx, by + 12, 12, rot=rr)


# ---- cuarto 1: Smith
def _r1(c, t):
    r = ROOMS[1]
    x, yb = r["x"], r["yb"]
    fase = (t / 3.0 + 0.2) % 1.0
    P = CI.PERSONAS["Smith"]
    # bolsa de explorador (a la derecha de la pierna derecha: queda entre sus piernas y la mesa)
    px_, hy = x + 156, yb - 26
    # piernas (el tronco termina en la cintura; los pantalones y las botas se ven)
    cin = yb - 86
    es3d = _busto3d(c, "Smith", x + 132, yb - 52, 236, fase, "concentrado" if (t % 6.0) < 4.2 else "sonrisa")
    if es3d:                                                                         # cajonera de campaña delante: tapa la base del busto
        caja(c, x + 60, yb - 84, 150, 60, (150, 104, 62), r=6, borde=4)
        for hx in (x + 100, x + 170):
            c.drawLine(hx - 10, yb - 56, hx + 10, yb - 56, _tr(5, (224, 196, 104)))
    else:
        CI._tubo(c, (x + 100, cin), (x + 96, yb - 26), 34, 28, (106, 90, 62), borde=4)
        CI._tubo(c, (x + 134, cin), (x + 142, yb - 26), 34, 28, (122, 104, 72), borde=4)
        for xx in (x + 96, x + 142):
            bt = skia.Path()
            bt.addRoundRect(skia.Rect(xx - 16, yb - 38, xx + 28, yb - 22), 6, 6)
            c.drawPath(bt, _p((66, 44, 32)))
            c.drawPath(bt, _tr(3.5))
    if es3d:
        _brazos3d(c, "Smith", x + 132, yb - 52, 236, (x + 206, yb - 112), (x + 252, yb - 112))
    bolsa = skia.Path()
    bolsa.addRoundRect(skia.Rect(px_ + 8, hy - 62, px_ + 78, hy + 4), 14, 14)
    c.drawPath(bolsa, _p((146, 96, 56)))
    c.drawPath(bolsa, _tr(4))
    c.drawRoundRect(skia.Rect(px_ + 14, hy - 62, px_ + 72, hy - 36), 10, 10, _p((124, 80, 46)))
    c.drawRoundRect(skia.Rect(px_ + 14, hy - 62, px_ + 72, hy - 36), 10, 10, _tr(3))
    c.drawLine(px_ + 43, hy - 44, px_ + 43, hy - 28, _tr(5, (220, 190, 100)))
    c.drawLine(px_ + 22, hy - 62, px_ + 24, hy - 78, _tr(5, (80, 56, 36)))
    c.drawLine(px_ + 66, hy - 62, px_ + 62, hy - 78, _tr(5, (80, 56, 36)))
    c.drawLine(px_ + 24, hy - 78, px_ + 62, hy - 78, _tr(5, (80, 56, 36)))
    # tronco inclinado hacia la mesa; manos apoyadas sobre el mapa
    lean = 16 + 1.4 * math.sin(2 * math.pi * fase)
    pose = dict(mano_i=(x + 206, yb - 110), mano_d=(x + 252, yb - 110), mirada=(0.3, 0.75))
    if not es3d:
        _cientifico(c, "Smith", x + 134, yb - 190, fase, t, pose, "concentrado", rot=lean, esc=S * 0.9, largo=250)
    # mesa del mapa, delante
    _mesa(c, x + 190, x + 372, yb - 110, 110)
    hoja = skia.Path()
    hoja.moveTo(x + 196, yb - 112)
    hoja.lineTo(x + 366, yb - 112)
    hoja.lineTo(x + 358, yb - 100)
    hoja.lineTo(x + 204, yb - 100)
    hoja.close()
    c.drawPath(hoja, _p((236, 220, 176)))
    c.drawPath(hoja, _tr(2.6))
    c.drawLine(x + 214, yb - 106, x + 262, yb - 108, _tr(1.8, (150, 70, 60)))
    c.drawLine(x + 262, yb - 108, x + 330, yb - 104, _tr(1.8, (60, 90, 130)))
    c.drawCircle(x + 300, yb - 107, 4, _p((196, 46, 46)))
    # el dedo recorre el mapa: punto brillante que se mueve despacio
    u = (t * 0.25) % 1.0
    c.drawCircle(x + 214 + 140 * u, yb - 106 + 2 * math.sin(u * 9), 3.0, _p((255, 236, 150, 180)))
    if es3d:
        _mano(c, "Smith", x + 206, yb - 112, 13, rot=10)
        _mano(c, "Smith", x + 214 + 140 * u, yb - 112 + 2 * math.sin(u * 9), 13, rot=-8)


# ---- cuarto 2: Abdala
def _r2(c, t):
    r = ROOMS[2]
    x, yb = r["x"], r["yb"]
    P = CI.PERSONAS["Abdala"]
    fase = (t / 2.7 + 0.35) % 1.0
    ciclo = 3.4
    u = (t % ciclo) / ciclo
    # papelera a la izquierda con bollos
    caja(c, x + 54, yb - 62, 52, 50, (120, 98, 76), r=6, borde=3.5)
    for j, (dx, dy) in enumerate([(14, -64), (32, -66), (24, -74)]):
        c.drawCircle(x + 54 + dx, yb - 62 + dy + 62 - 62, 11, _p((240, 232, 210)))
        c.drawCircle(x + 54 + dx, yb - 62 + dy + 62 - 62, 11, _tr(2.2))
    # silla
    caja(c, x + 170, yb - 150, 14, 120, (116, 76, 58), borde=3)
    # dibujante: mano con lápiz sigue el dibujo
    ang = 2 * math.pi * (t / 0.9)
    stroke_u = min(1.0, u / 0.72)
    tx, ty = x + 262 + 14 * math.sin(ang), yb - 102 + 3 * math.cos(ang * 2)
    if u >= 0.72:
        v = min(1.0, (u - 0.72) / 0.14)
        tx, ty = x + 262 - 150 * v, yb - 102 - 56 * math.sin(v * math.pi)
        if u >= 0.86:                                                               # vuelve al dibujo
            v2 = min(1.0, (u - 0.86) / 0.14)
            tx, ty = x + 112 + 150 * v2, yb - 102
    pose = dict(mano_i=(x + 214, yb - 104), mano_d=(tx, ty), mirada=(0.3, 0.7))
    es3d = _busto3d(c, "Abdala", x + 200, yb - 56, 236, fase, "concentrado" if u < 0.72 else ("serio" if u < 0.86 else "duda"))
    if es3d:
        _brazos3d(c, "Abdala", x + 200, yb - 56, 236, (x + 214, yb - 104), (tx, ty))
    if not es3d:
        _cientifico(c, "Abdala", x + 214, yb - 214, fase, t, pose, "concentrado", rot=2, esc=S)
    _mesa(c, x + 130, x + 330, yb - 94, 94)
    # hoja en la mesa con el dibujo que va apareciendo
    c.save()
    c.translate(x + 262, yb - 100)
    c.rotate(-4)
    if u < 0.86:
        _hoja_papel(c, 0, 0, 82, 16, 0, 255, rayas=False)
        n = int(24 * stroke_u)
        rng = np.random.default_rng(11)
        for q in range(n):
            a0 = rng.uniform(0, 2 * math.pi)
            c.drawLine(-34 + 68 * q / 24, rng.uniform(-3, 3), -34 + 68 * q / 24 + rng.uniform(2, 7), rng.uniform(-3, 3), _tr(1.4, (60, 50, 60), 190))
    c.restore()
    # hoja arrugada volando a la papelera
    if 0.72 <= u < 0.90:
        v = (u - 0.72) / 0.18
        hx = x + 262 - (262 - 74) * v
        hy = yb - 100 - 90 * math.sin(v * math.pi) + 60 * v * v
        c.drawCircle(hx, hy, 11, _p((240, 232, 210)))
        c.drawCircle(hx, hy, 11, _tr(2.2))
        c.drawLine(hx - 6, hy - 2, hx + 6, hy + 3, _tr(1.4, (150, 130, 100)))
    # lápiz en la mano
    if es3d:
        c.drawLine(tx + 2, ty - 2, tx + 22, ty - 20, _tr(5, (200, 150, 60)))
        _mano(c, "Abdala", tx, ty + 2, 12, rot=-35)
        _mano(c, "Abdala", x + 214, yb - 106, 12, rot=190)


# ---- cuarto 3: Gaetano
def _r3(c, t):
    r = ROOMS[3]
    x, yb = r["x"], r["yb"]
    fase = (t / 2.6 + 0.6) % 1.0
    ab = 0.5 + 0.5 * math.sin(2 * math.pi * t / 3.2)                                 # el calibre se abre y se cierra despacio
    pose = dict(mano_i=(x + 146 - 4 * ab, yb - 132), mano_d=(x + 240 + 4 * ab, yb - 132), mirada=(0.35, 0.7))
    es3d = _busto3d(c, "Gaetano", x + 168, yb - 56, 236, fase, "concentrado" if ab > 0.35 else "asombro")
    if es3d:
        _brazos3d(c, "Gaetano", x + 168, yb - 56, 236, (x + 146 - 4 * ab, yb - 124), (x + 236 + 4 * ab, yb - 124))
    if not es3d:
        _cientifico(c, "Gaetano", x + 160, yb - 214, fase, t, pose, "concentrado", rot=-2, esc=S)
    _mesa(c, x + 76, x + 300, yb - 92, 92)
    # cráneo sobre la mesa y calibre
    CI_craneo(c, x + 188, yb - 122, 78)
    c.drawLine(x + 150 - 4 * ab, yb - 144, x + 150 - 4 * ab, yb - 108, _tr(3.2, (200, 200, 206)))
    c.drawLine(x + 232 + 4 * ab, yb - 144, x + 232 + 4 * ab, yb - 108, _tr(3.2, (200, 200, 206)))
    c.drawLine(x + 146 - 4 * ab, yb - 144, x + 236 + 4 * ab, yb - 144, _tr(3.6, (200, 200, 206)))
    if es3d:
        _mano(c, "Gaetano", x + 146 - 4 * ab, yb - 126, 12, rot=-80)
        _mano(c, "Gaetano", x + 236 + 4 * ab, yb - 126, 12, rot=260)
    # libreta con cifras
    _hoja_papel(c, x + 280, yb - 98, 44, 12, 4)
    for q in range(3):
        c.drawLine(x + 262 + q * 12, yb - 100, x + 268 + q * 12, yb - 98, _tr(1.4, (60, 50, 60)))


def CI_craneo(c, x, y, L):
    c.save()
    c.translate(x, y)
    c.scale(L / 100.0, L / 100.0)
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
    c.drawPath(p, _p((236, 226, 196)))
    c.drawPath(p, _tr(3.6))
    c.drawCircle(10, -8, 9, _p((30, 22, 20)))
    for q in range(5):
        xx = -44 + q * 6.5
        c.drawLine(xx, 22, xx + 3, 31, _tr(2.6))
        c.drawLine(xx + 3, 31, xx + 6, 22, _tr(2.6))
    c.restore()


# ---- cuarto 4: Owen
def _r4(c, t, owen_img):
    r = ROOMS[4]
    x, yb = r["x"], r["yb"]
    ta = (t / 2.4) % 1.0
    es3d = _busto3d(c, "Owen", x + 170, yb - 58, 236, ta, "concentrado" if (t % 8.0) < 5.2 else ("burlon" if (t % 8.0) < 6.8 else "serio"))
    if not es3d:                                                                     # respaldo: asset pintado de biblioteca/owen.py
        h, w = owen_img.shape[:2]
        sc = 232.0 / h
        c.save()
        c.translate(x + 150 - w * sc / 2, yb - 70 - h * sc)
        c.scale(sc, sc)
        im = skia.Image.fromarray(np.ascontiguousarray(owen_img), skia.ColorType.kRGBA_8888_ColorType, skia.AlphaType.kUnpremul_AlphaType)
        c.drawImage(im, 0, 0, skia.SamplingOptions(skia.FilterMode.kLinear), None)
        c.restore()
    px_ = x + 222 + 12 * math.sin(2 * math.pi * t / 1.7)                             # la mano con la pluma va y viene sobre la libreta
    if es3d:
        _brazos3d(c, "Owen", x + 170, yb - 58, 236, (x + 116, yb - 100), (px_, yb - 102))
    _mesa(c, x + 70, x + 340, yb - 94, 94)
    if es3d:
        _mano(c, "Owen", x + 116, yb - 102, 12, rot=200)
        c.drawLine(px_ + 2, yb - 104, px_ + 20, yb - 126, _tr(4, (230, 220, 190)))
        _mano(c, "Owen", px_, yb - 102, 12, rot=-30)
    # libreta y tintero
    _hoja_papel(c, x + 214, yb - 100, 70, 12, -3)
    for q in range(4):
        c.drawLine(x + 184 + q * 14, yb - 102, x + 190 + q * 14, yb - 99, _tr(1.4, (60, 50, 60)))
    c.drawRoundRect(skia.Rect(x + 290, yb - 118, x + 312, yb - 96), 4, 4, _p((40, 36, 56)))
    c.drawRoundRect(skia.Rect(x + 290, yb - 118, x + 312, yb - 96), 4, 4, _tr(2.6))


_OWEN = {}


def _owen_frame(t):
    key = int((t / 2.4 % 1.0) * 16)
    if key not in _OWEN:
        import owen as OW
        im = OW.owen("severo", "busto_anotando", key / 16.0, "ambar", 620, 0.0)
        _OWEN[key] = np.array(im.convert("RGBA"))
    return _OWEN[key]


# ---- casita del perro: la mascota duerme
def _perro(c, t):
    x, y = PUERTO
    if S3D.disponible("hotel_dormir"):                                              # mascota 3D (Cycles) dormida, un ciclo de respiración en bucle
        capa = S3D.capa("hotel_dormir", t % 3.6, 150.0)
        if capa is not None:
            pre, ax, ay = capa
            arco = skia.Path()
            arco.moveTo(x - 70, y)
            arco.lineTo(x - 70, y - 84)
            arco.cubicTo(x - 70, y - 150, x + 70, y - 150, x + 70, y - 84)
            arco.lineTo(x + 70, y)
            arco.close()
            c.save()
            c.clipPath(arco, skia.ClipOp.kIntersect, True)
            sp = skia.Image.fromarray(np.ascontiguousarray((np.clip(pre, 0, 1) * 255 + 0.5).astype(np.uint8)), skia.ColorType.kRGBA_8888_ColorType, skia.AlphaType.kPremul_AlphaType)
            c.drawImage(sp, x - ax, y - 6 - ay, skia.SamplingOptions(skia.FilterMode.kLinear), None)
            c.restore()
            c.drawPath(arco, _tr(5))
            _zzz(c, x, y, t)
            return
    import mascota_v5 as MV
    resp = 0.5 + 0.5 * math.sin(2 * math.pi * t / 3.6)
    pose = dict(ojos="cerrados", boil=int(t * 8) % 7 + 1, sombra=0.0, espejo=True, squash=(1 + 0.012 * resp, 1 - 0.018 * resp), rot=(0, 0, 0), cam=(8.0, 62.0))
    PXM = 120
    spr, piv = MV.render(pose, px=PXM)
    im = skia.Image.fromarray(np.ascontiguousarray(spr), skia.ColorType.kRGBA_8888_ColorType, skia.AlphaType.kUnpremul_AlphaType)
    c.save()
    arco = skia.Path()
    arco.moveTo(x - 70, y)
    arco.lineTo(x - 70, y - 84)
    arco.cubicTo(x - 70, y - 150, x + 70, y - 150, x + 70, y - 84)
    arco.lineTo(x + 70, y)
    arco.close()
    c.clipPath(arco, skia.ClipOp.kIntersect, True)
    c.drawImage(im, x - piv[0] + 4, y - piv[1] - 18, skia.SamplingOptions(skia.FilterMode.kLinear), None)
    c.restore()
    c.drawPath(arco, _tr(5))
    _zzz(c, x, y, t)


def _zzz(c, x, y, t):
    f = skia.Font(skia.Typeface.MakeFromFile(str(AQUI / "fuentes" / "Caveat.ttf")), 54)
    f.setEmbolden(True)
    for q in range(3):                                                                # z z z
        u = ((t * 0.42) + q / 3.0) % 1.0
        a = int(255 * math.sin(math.pi * u))
        c.save()
        c.translate(x + 60 + 30 * u + 14 * q, y - 190 - 120 * u)
        c.scale(0.5 + 0.8 * u, 0.5 + 0.8 * u)
        c.drawString("z", -10, 0, f, _tr(9, (24, 16, 24), a))
        c.drawString("z", -10, 0, f, _p((246, 240, 224), a))
        c.restore()


# =================================================================== fotograma
def _cam(k, u):
    a, b = CAMARAS[k]
    u = u * u * (3 - 2 * u)
    return tuple(a[i] * (1 - u) + b[i] * u for i in range(3))


def _extender(c, k, t, ext=130):
    r = ROOMS[k]
    x, yb = r["x"], r["yb"]
    for x0, off in ((x - ext, -ext), (x + RW, RW)):
        c.save()
        c.clipRect(skia.Rect(x0, yb - RH - 30, x0 + ext, yb + 22))
        _pared(c, k, x0, yb, ext, off=off)
        c.drawRect(skia.Rect(x0, yb - RH - 30, x0 + ext, yb - RH), _p(oscuro(_PALETA[k][0], 0.55)))      # cielorraso
        c.drawLine(x0, yb - RH, x0 + ext, yb - RH, _tr(5))
        caja(c, x0, yb, ext, 22, (122, 82, 66), borde=0)
        c.drawLine(x0, yb, x0 + ext, yb, _tr(4))
        # luz del atardecer que entra por la ventana: cuña tibia sobre el piso y la pared
        sh = skia.Path()
        sh.moveTo(x0, yb - 120)
        sh.lineTo(x0 + ext, yb - 70)
        sh.lineTo(x0 + ext, yb - 26)
        sh.lineTo(x0, yb - 26)
        sh.close()
        c.drawPath(sh, _p((255, 196, 120), 34))
        c.restore()
    # el borde del cuarto se funde con la extensión: oscurecimiento suave en los extremos del cuadro
    for sgn, xe in ((-1, x - ext), (1, x + RW + ext)):
        degrade(c, xe if sgn < 0 else xe - 60, yb - RH - 30, 60, RH + 52, (20, 10, 14, 90 if sgn < 0 else 0), (20, 10, 14, 0 if sgn < 0 else 90), horizontal=True)


def frame(pl, t, W, H, pipe):
    global _FONDO
    if _FONDO is None:
        _FONDO = _fondo()
    k = min(pl["k"], len(CAMARAS) - 1)
    cx, cy, z = _cam(k, min(1.0, max(0.0, t / max(pl["dur"], 1e-3))))
    cx = min(max(cx, CW / (2 * z)), CW - CW / (2 * z))                        # la cámara nunca sale del cuadro pintado
    cy = min(max(cy, CH / (2 * z)), CH - CH / (2 * z))
    ts = pl["t_rel"] + t
    surf = skia.Surface.MakeRaster(skia.ImageInfo.Make(W, H, skia.ColorType.kRGBA_8888_ColorType, skia.AlphaType.kPremul_AlphaType))
    c = surf.getCanvas()
    c.clear(skia.Color(20, 16, 40))
    esc = W / CW * z
    global _ESC
    _ESC = esc * (1920.0 / W)                                                        # siempre se piensa en 1080p: el busto se prepara al tamaño final
    c.translate(W / 2, H / 2)
    c.scale(esc, esc)
    c.translate(-cx, -cy)
    c.drawPicture(_FONDO)
    _r0(c, ts)
    _r1(c, ts)
    _r2(c, ts)
    _r3(c, ts)
    _r4(c, ts, _owen_frame(ts) if not CI.hay_3d("Owen") else None)
    _perro(c, ts)
    if 1 <= k <= 5:                                                                  # cuarto en primer plano: la pared se extiende a los lados (sin ver los vecinos)
        _extender(c, k - 1, ts)
    # luciérnagas / polen de atardecer
    rng = np.random.default_rng(5)
    for q in range(26):
        ph = rng.uniform(0, 6.28)
        px_ = rng.uniform(0, CW) + 40 * math.sin(ts * 0.7 + ph)
        py_ = rng.uniform(SUELO - 400, CH - 80) + 30 * math.cos(ts * 0.9 + ph)
        a = 120 + 120 * math.sin(ts * 2.4 + ph)
        c.drawCircle(px_, py_, 3.6, _p((255, 236, 150), max(0, a)))
    arr = np.array(surf.makeImageSnapshot().toarray())
    return arr[..., :3].astype(np.float32) / 255.0


if __name__ == "__main__":
    import cv2
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/hotel.jpg"
    tl = []
    t0 = 0.0
    shots = [(0, 0.0, 2.1), (1, 2.1, 3.13), (2, 5.23, 3.34), (3, 8.57, 1.94), (4, 10.51, 2.98), (5, 13.49, 3.08), (6, 16.57, 2.02), (7, 18.59, 2.45)]
    for k, ta, du in shots:
        pl = dict(k=k, t_rel=ta, dur=du)
        for f in (0.15, 0.75):
            im = frame(pl, du * f, 1280, 720, None)
            im = cv2.resize((np.clip(im, 0, 1) * 255).astype(np.uint8), (640, 360), interpolation=cv2.INTER_AREA)[..., ::-1].copy()
            tl.append(im)
    cv2.imwrite(out, np.vstack([np.hstack(tl[i:i + 4]) for i in range(0, len(tl), 4)]))
