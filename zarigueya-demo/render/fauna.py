"""Fauna del hábitat: búho barrado en la rama y mapache que cruza al fondo (ambos con pelaje/plumaje por hebras)."""
import math
import numpy as np
import skia
from common import *
from fur import FurRegion, two_bone
from scene import OWL_LAYER, F_MID, lin, rad
import opossum

# ------------------------------------------------------------------ búho (de frente)
C_OWL = np.array([[30, 22, 18], [78, 58, 42], [140, 108, 76], [204, 178, 136], [238, 224, 194]], float)


def _p_owl(t):
    t = np.asarray(t, float)
    return 36 * np.sqrt(np.clip(1 - (2 * t - 0.85) ** 2, 0.02, 1)) + 4


def _p_head(t):
    t = np.asarray(t, float)
    return 33 * np.sqrt(np.clip(1 - (2 * t - 1) ** 2, 0.03, 1)) + 2


OWL_BODY = FurRegion(41, 2600, _p_owl, (9, 17), (1.0, 1.8), C_OWL, gk=0.15, curl=0.2, edge=0.3, rest_down=(1, 0), flex=0.6)
OWL_HEAD = FurRegion(42, 1700, _p_head, (6, 12), (0.9, 1.5), C_OWL, gk=0.1, curl=0.2, edge=0.3, rest_down=(1, 0), flex=0.5)
OWL_BODY.set_rest((0, -40), (0, 60))
OWL_HEAD.set_rest((0, -84), (0, -22))


def owl(canvas, t, cam):
    x = OWL_LAYER[0] - F_MID * cam
    y = OWL_LAYER[1] + 4
    wx = float(wind_x(x, t))
    wind = (wx * 0.6, 0)
    sway = 1.0 * math.sin(t * 0.8)
    soft_ellipse(canvas, x, y + 40, 30, 6, col(10, 10, 6, 120), 5)
    A, B = (x + sway * .3, y - 44), (x, y + 38)
    OWL_BODY.fill(canvas, A, B, 1.0, col(120, 92, 66), col(56, 42, 30), 0.85)
    OWL_BODY.render(canvas, A, B, 1.0, wind, (0, 0), t, brightness=0.95)
    r = np.random.default_rng(4)
    for i in range(26):                      # barras del pecho
        xx = x + r.uniform(-22, 22); yy = y - 10 + r.uniform(-14, 40)
        canvas.drawLine(xx, yy, xx + r.normal(0, 1), yy + r.uniform(5, 11), skia.Paint(AntiAlias=True, StrokeWidth=1.8, Color=col(60, 42, 30, 170)))
    # mirada: hacia la zarigüeya, luego hacia la roca cuando cae la piedrita, luego otra vez
    look = -0.6 + 1.5 * smooth(t, 3.35, 3.7) - 1.5 * smooth(t, 5.4, 5.9) + 0.5 * smooth(t, 8.2, 8.5)
    hx, hy = x + sway * .5 + look * 2.0, y - 52
    HA, HB = (hx, hy - 36), (hx, hy + 24)
    OWL_HEAD.fill(canvas, HA, HB, 1.0, col(150, 120, 90), col(80, 60, 44), 0.85)
    OWL_HEAD.render(canvas, HA, HB, 1.0, wind, (0, 0), t, brightness=1.0)
    # mechones de las orejas
    for side in (-1, 1):
        tp = skia.Path()
        tp.moveTo(hx + side * 16, hy - 24); tp.quadTo(hx + side * 22, hy - 36, hx + side * 21 + wx * 2, hy - 42)
        tp.quadTo(hx + side * 14, hy - 32, hx + side * 8, hy - 26); tp.close()
        canvas.drawPath(tp, skia.Paint(AntiAlias=True, Color=col(96, 72, 52)))
    # disco facial: dos lóbulos claros con borde oscuro
    cxs = hx + look * 2.5
    for side in (-1, 1):
        dp = skia.Paint(AntiAlias=True)
        dp.setShader(rad(cxs + side * 11, hy - 2, 20, [col(222, 204, 172), col(184, 156, 118), col(130, 102, 74)], [0, .65, 1]))
        canvas.drawOval(skia.Rect(cxs + side * 11 - 15, hy - 17, cxs + side * 11 + 15, hy + 16), dp)
        canvas.drawOval(skia.Rect(cxs + side * 11 - 15, hy - 17, cxs + side * 11 + 15, hy + 16), skia.Paint(
            AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.6, Color=col(86, 62, 44, 190)))
    # ojos pequeños: aro oscuro + iris + brillo (parpadea)
    blink = 1 - 0.95 * (math.exp(-((t - 2.4) / 0.06) ** 2) + math.exp(-((t - 7.1) / 0.06) ** 2) + math.exp(-((t - 5.7) / 0.06) ** 2))
    for side in (-1, 1):
        ex, ey = cxs + side * 11 + look * 1.5, hy - 2
        canvas.drawOval(skia.Rect(ex - 6.0, ey - 6.0 * blink - .5, ex + 6.0, ey + 6.0 * blink + .5), skia.Paint(AntiAlias=True, Color=col(38, 26, 20, 235)))
        ep = skia.Paint(AntiAlias=True)
        ep.setShader(rad(ex - 1.2, ey - 1.8, 7, [col(86, 62, 44), col(10, 6, 6)], [0, 1]))
        canvas.drawOval(skia.Rect(ex - 4.8, ey - 4.8 * blink, ex + 4.8, ey + 4.8 * blink), ep)
        if blink > .4:
            canvas.drawCircle(ex - 1.8, ey - 1.8, 1.5, skia.Paint(AntiAlias=True, Color=col(255, 255, 255, 240)))
    # pico ganchudo, bien visible
    bx, by = cxs + look * 1.2, hy + 1
    bk = skia.Path()
    bk.moveTo(bx - 6.5, by - 3); bk.quadTo(bx - 7, by + 8, bx, by + 17); bk.quadTo(bx + 7, by + 8, bx + 6.5, by - 3)
    bk.quadTo(bx, by - 7, bx - 6.5, by - 3); bk.close()
    bp = skia.Paint(AntiAlias=True)
    bp.setShader(lin(bx - 7, by - 6, bx + 7, by + 16, [col(248, 214, 110), col(214, 160, 56), col(138, 98, 36)], [0, .55, 1]))
    canvas.drawPath(bk, bp)
    canvas.drawPath(bk, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.0, Color=col(90, 60, 24, 200)))
    canvas.drawLine(bx, by - 3, bx, by + 13, skia.Paint(AntiAlias=True, StrokeWidth=0.8, Color=col(80, 52, 20, 190)))
    canvas.drawCircle(bx - 2.4, by - 1.6, 1.2, skia.Paint(AntiAlias=True, Color=col(255, 250, 220, 220)))
    for side in (-1, 1):                     # garras sobre la rama
        for k in range(3):
            canvas.drawLine(x + side * 12 + k * 3 * side, y + 38, x + side * 14 + k * 4 * side, y + 47, skia.Paint(AntiAlias=True, StrokeWidth=2.4, Color=col(46, 36, 28)))


# ------------------------------------------------------------------ mapache
C_RAC = np.array([[18, 16, 16], [54, 50, 48], [104, 98, 90], [168, 158, 142], [216, 208, 192]], float)


def _p_t(t):
    t = np.asarray(t, float)
    return 36 * np.sqrt(np.clip(1 - (2 * t - 1) ** 2, 0.02, 1)) ** 0.9 + 4


def _p_h(t):
    t = np.asarray(t, float)
    return 4 + 24 * t ** 0.85


def _p_l(t): return 12 - 3 * np.asarray(t, float)
def _p_tail(t): return 15 - 4 * np.asarray(t, float)


RC_T = FurRegion(51, 3400, _p_t, (14, 26), (1.2, 2.2), C_RAC, gk=0.8, edge=0.3, rest_down=(0, 1))
RC_H = FurRegion(52, 1500, _p_h, (6, 12), (1.0, 1.7), C_RAC, gk=0.4, edge=0.3, rest_down=(0, 1), flex=0.6)
RC_TAIL = FurRegion(53, 2400, _p_tail, (14, 24), (1.2, 2.2), C_RAC, gk=0.3, edge=0.3, rest_down=(0, 1))
RC_L = {k: (FurRegion(60 + i, 380, _p_l, (8, 15), (1.1, 1.9), C_RAC, gk=0.1, rest_down=(1, 0)),
            FurRegion(70 + i, 260, _p_l, (6, 11), (1.0, 1.6), C_RAC, gk=0.1, rest_down=(1, 0))) for i, k in enumerate('abcd')}
RC_T.set_rest((76, 0), (-76, 0)); RC_H.set_rest((66, 0), (0, 0)); RC_TAIL.set_rest((0, 0), (-80, 20))
for a_, b_ in RC_L.values():
    a_.set_rest((0, 0), (0, 30)); b_.set_rest((0, 0), (0, 30))

RAC_T0, RAC_X0, RAC_XS = 2.9, 1400.0, 990.0
RAC_Y = 506.0


def rac_state(t):
    """(x, facing(-1 izq / +1 der), distancia recorrida, caminando 0..1)."""
    D = RAC_X0 - RAC_XS
    a = smooth((t - RAC_T0) / 1.7)
    b = smooth((t - 6.6) / 1.8)
    x = RAC_X0 - D * a + D * b
    dist = D * a + D * b
    v = abs(D * (smooth((t + .02 - RAC_T0) / 1.7) - smooth((t - .02 - RAC_T0) / 1.7)) / .04
            + D * (smooth((t + .02 - 6.6) / 1.8) - smooth((t - .02 - 6.6) / 1.8)) / .04)
    return x, (-1 if t < 6.6 else 1), dist, float(np.clip(v / 60, 0, 1))


def raccoon(canvas, t, cam):
    if t < RAC_T0 - 0.3 or t > 8.6:
        return
    sc = 0.62
    x, face, dist, m = rac_state(t)
    x -= (cam - opossum.cam_at(10.0)) * 0.8
    ph = dist / 62.0
    wx = float(wind_x(x, t)) * 0.9 * (-face)
    wind = (wx, 0)
    canvas.save()
    if face < 0:
        canvas.translate(x, 0); canvas.scale(-1, 1); canvas.translate(-x, 0)
    soft_ellipse(canvas, x, RAC_Y + 4, 85 * sc, 8, col(8, 10, 6, 110), 6)
    bob = 2.0 * math.sin(2 * math.pi * 2 * ph)
    root = np.array([x, RAC_Y - 62 * sc + bob])
    T = lambda p: root + np.array(p, float) * sc

    def foot(hx, off):
        p = (ph + off) % 1.0
        if p < 0.6:
            o = 40 * (0.5 - p / 0.6) * m; lift = 0
        else:
            q = (p - 0.6) / 0.4; o = (-20 + 40 * q * q * (3 - 2 * q)) * m; lift = 14 * m * math.sin(math.pi * q)
        return np.array([hx + o * sc * 0.5 + 6 * sc, RAC_Y - lift * sc])

    # cola anillada
    ta, tb = T((-70, -8)), T((-70 - 82, 16 + 6 * math.sin(t * 2.2)))
    ringu = (tb - ta) / np.linalg.norm(tb - ta)
    def ring_tint(base):
        d = (base - ta) @ ringu / sc
        m = ((np.floor(d / 13.0) % 2) == 0) * 0.85
        m = np.where(d > 74, 0.95, m)
        return m, np.array([22, 20, 20.0])
    RC_TAIL.fill(canvas, ta, tb, sc, col(150, 140, 124), col(70, 64, 58), 0.85)
    RC_TAIL.render(canvas, ta, tb, sc, wind, (0, 0), t, tint=ring_tint, brightness=0.9)
    sh_a, sh_b = T((60, 24)), T((-58, 26))
    bends = {'a': -1, 'b': +1, 'c': -1, 'd': +1}
    legs = {'a': (sh_a + np.array([-6, 0]), foot(x + 60 * sc, 0.5), 'far'), 'b': (sh_b + np.array([-8, 0]), foot(x - 58 * sc, 0.0), 'far')}
    for k in 'ab':
        h_, f_, _ = legs[k]
        kn, ft = two_bone(h_, f_, 30 * sc, 32 * sc, bends[k])
        RC_L[k][0].render(canvas, h_, kn, sc, wind, (0, 0), t, brightness=0.62)
        RC_L[k][1].render(canvas, kn, ft, sc, wind, (0, 0), t, brightness=0.62)
    A, B = T((78, -2)), T((-78, 4))
    RC_T.fill(canvas, A, B, sc, col(130, 122, 110), col(52, 48, 44), 0.9)
    RC_T.render(canvas, A, B, sc, wind, (0, 0), t, brightness=0.88)
    for k, hx, off in (('c', sh_a, 0.0), ('d', sh_b, 0.5)):
        fx = foot(hx[0] + 2, off)
        kn, ft = two_bone(hx, fx, 30 * sc, 32 * sc, bends[k])
        RC_L[k][0].render(canvas, hx, kn, sc, wind, (0, 0), t, brightness=0.92)
        RC_L[k][1].render(canvas, kn, ft, sc, wind, (0, 0), t, brightness=0.92)
    # cabeza con antifaz
    sniff = (0.30 + 0.08 * math.sin(t * 9)) * smooth(t, 4.5, 4.9) * (1 - smooth(t, 6.2, 6.6))
    neck = T((72, -12))
    hang = 0.28 + 0.1 * math.sin(2 * math.pi * 2 * ph) + sniff
    u = np.array([math.cos(hang), math.sin(hang)])
    upv = np.array([u[1], -u[0]])
    nose = neck + u * 66 * sc
    eye = nose - u * 36 * sc + upv * 6 * sc
    def mask_tint(base):
        d = base - eye
        band = np.exp(-((d @ upv) / (7 * sc)) ** 2) * (np.abs(d @ u) < 32 * sc)
        dn = np.linalg.norm(base - nose, axis=1)
        m = np.maximum(band * 0.95, np.clip(1 - dn / (9 * sc), 0, 1))
        return m, np.array([22, 20, 20.0])
    RC_H.fill(canvas, nose, neck - u * 8 * sc, sc, col(170, 160, 146), col(82, 76, 68), 0.88)
    RC_H.render(canvas, nose, neck - u * 8 * sc, sc, wind, (0, 0), t, tint=mask_tint, brightness=0.95)
    for dx in (-12, 2):                       # orejas
        ec = neck + upv * 22 * sc + u * dx * sc
        canvas.drawOval(skia.Rect(ec[0] - 7 * sc, ec[1] - 9 * sc, ec[0] + 7 * sc, ec[1] + 9 * sc), skia.Paint(AntiAlias=True, Color=col(52, 48, 46)))
        canvas.drawOval(skia.Rect(ec[0] - 4 * sc, ec[1] - 5 * sc, ec[0] + 4 * sc, ec[1] + 6 * sc), skia.Paint(AntiAlias=True, Color=col(196, 170, 160)))
    canvas.drawCircle(nose[0], nose[1], 3.4 * sc, skia.Paint(AntiAlias=True, Color=col(14, 12, 12)))
    canvas.drawCircle(eye[0], eye[1], 2.6, skia.Paint(AntiAlias=True, Color=col(6, 4, 4)))
    canvas.drawCircle(eye[0] - 0.8, eye[1] - 0.9, 0.9, skia.Paint(AntiAlias=True, Color=col(255, 255, 255, 230)))
    canvas.restore()
