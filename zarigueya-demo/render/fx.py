"""Efectos físicos deterministas (función pura del tiempo): polvo, tierra, hojas, piedrita, insectos, luciérnagas."""
import math
import numpy as np
import skia
from common import *
from scene import draw_leaf, lin, rad
import opossum

CAM_FINAL = opossum.cam_at(10.0)


def light_shafts(canvas, t):
    for i in range(6):
        x = 120 + i * 230 + 30 * math.sin(t * 0.3 + i)
        w = 55 + 25 * math.sin(i * 1.7)
        a = 26 + 12 * math.sin(t * 0.7 + i * 2.1)
        p = skia.Path()
        p.moveTo(x, -20); p.lineTo(x + w, -20); p.lineTo(x + w * 2.4 - 330, H); p.lineTo(x - 330, H); p.close()
        pt = blur_paint(14, Color=col(255, 232, 160, int(a)))
        pt.setBlendMode(skia.BlendMode.kScreen)
        canvas.drawPath(p, pt)


def dust_air(canvas, t):
    """Motas y polvo flotando, arrastrados por el viento (posición cerrada = x0 - k*∫viento)."""
    r = np.random.default_rng(77)
    n = 110
    x0, y0 = r.uniform(0, 1500, n), r.uniform(200, 700, n)
    sz, ph, al = r.uniform(1.5, 5.5, n), r.uniform(0, 6.28, n), r.uniform(40, 150, n)
    for i in range(n):
        x = (x0[i] - 180 * float(wint(t)) * (0.5 + sz[i] / 8)) % 1500 - 100
        y = y0[i] + 9 * math.sin(t * 1.3 + ph[i]) - 20 * float(gust(t - x / 900)) * sz[i] / 5
        a = al[i] * (0.6 + 0.4 * math.sin(t * 2 + ph[i]))
        pt = blur_paint(sz[i] * 0.55, Color=col(255, 236, 190, int(a)))
        canvas.drawCircle(x, y, sz[i], pt)


def ground_dust(canvas, t):
    """Tierra y granos que el viento arrastra a ras de suelo; con las ráfagas forma nubes bajas."""
    r = np.random.default_rng(31)
    n = 90
    x0, y0 = r.uniform(0, 1500, n), r.uniform(470, 700, n)
    sz, ph = r.uniform(1.2, 3.4, n), r.uniform(0, 6.28, n)
    w2 = float(wint2(t))
    for i in range(n):
        x = (x0[i] - 120 * w2 * (0.7 + sz[i] / 6)) % 1500 - 100
        g = float(gust(t - x / 900))
        hop = abs(math.sin(t * 9 + ph[i] * 3)) * (4 + 16 * max(g - 0.6, 0)) * (sz[i] / 2)
        k = 0.4 + 0.6 * (y0[i] - 470) / 230
        canvas.drawCircle(x, y0[i] - hop, sz[i] * k * 1.1, skia.Paint(AntiAlias=True, Color=col(118, 92, 58, 210)))
    for tc, a in [(1.35, 70), (3.15, 40), (5.65, 70), (8.3, 130)]:     # nubes bajas de polvo
        e = math.exp(-((t - tc) / 0.9) ** 2)
        if e < 0.02:
            continue
        for k in range(7):
            x = (900 - 240 * (t - tc + 1.2) * 1.0 + k * 150) % 1500 - 100
            y = 640 - 40 * k % 120 + 10 * math.sin(t + k)
            pt = blur_paint(26, Color=col(204, 170, 112, int(a * e)))
            canvas.drawOval(skia.Rect(x - 120, y - 22, x + 120, y + 22), pt)


def falling_leaves(canvas, t, front=False):
    r = np.random.default_rng(55 if not front else 56)
    n = 6 if front else 11
    for i in range(n):
        tb = -3 + i * (13.5 / n) + r.uniform(-.4, .4)
        dur = r.uniform(4.5, 7.5)
        if not (tb <= t <= tb + dur):
            continue
        f = (t - tb) / dur
        x0 = r.uniform(300, 1400)
        k = 2.4 if front else r.uniform(0.7, 1.2)
        x = x0 - 150 * (float(wint(t)) - float(wint(tb))) * 1.1 + 40 * math.sin(f * 9 + i)
        y = -30 + f * 790
        ang = f * r.uniform(6, 14) * (1 if i % 2 else -1) + i
        flip = math.cos(f * r.uniform(12, 20) + i)
        draw_leaf(canvas, x, y, (7 if not front else 13) * k, ang, i, flip=flip if abs(flip) > .15 else .15,
                  shadow=False, sigma=5 if front else 0.0)


# ------------------------------------------------------------------ piedrita que cae de la saliente
def _pebble_state(t, x0, y0, tb, gy, g=880.0):
    """(x,y,rot,evento) de una piedrita en caída libre con 2 rebotes."""
    if t < tb:
        return None
    tt = t - tb
    vx = -22.0
    h = gy - y0
    t1 = math.sqrt(2 * h / g)
    if tt <= t1:
        return x0 + vx * tt, y0 + 0.5 * g * tt * tt, tt * 5, 'fall'
    v1 = g * t1 * 0.38
    t2 = 2 * v1 / g
    xb = x0 + vx * t1
    if tt <= t1 + t2:
        s = tt - t1
        return xb + 40 * s, gy - (v1 * s - 0.5 * g * s * s), tt * 5, 'b1'
    v2 = v1 * 0.45
    t3 = 2 * v2 / g
    xb2 = xb + 40 * t2
    if tt <= t1 + t2 + t3:
        s = tt - t1 - t2
        return xb2 + 30 * s, gy - (v2 * s - 0.5 * g * s * s), tt * 5, 'b2'
    xb3 = xb2 + 30 * t3
    roll = min(tt - t1 - t2 - t3, 0.5)
    return xb3 + 22 * roll - 22 * roll * roll, gy, tt * 5, 'roll'


PEBBLE_TB, PEBBLE_GY = 3.55, 524


def pebble(canvas, t, cam):
    rx = 1150 - 0.45 * cam - 25
    ry = 300 + 4
    # polvillo suelto en la saliente antes de caer
    if PEBBLE_TB - 0.45 < t < PEBBLE_TB + 0.5:
        r = np.random.default_rng(8)
        for i in range(10):
            k = (t - (PEBBLE_TB - 0.45)) * 0.9
            a = max(0, 190 * (1 - k))
            canvas.drawCircle(rx + r.normal(0, 8) - 10 * k, ry + 6 + 70 * k * r.uniform(.4, 1) * k, r.uniform(1, 2.6),
                              skia.Paint(AntiAlias=True, Color=col(150, 130, 100, int(a))))
    st = _pebble_state(t, rx, ry, PEBBLE_TB, PEBBLE_GY)
    if st is None:
        return
    x, y, rt, ev = st
    r_ = 8.5
    soft_ellipse(canvas, x + 5, PEBBLE_GY + 7, 11, 3.4, col(8, 8, 4, 130), 2.5)
    canvas.save()
    canvas.translate(x, y); canvas.rotate(math.degrees(rt))
    path = skia.Path()
    for k in range(9):
        a = k / 9 * 6.28
        rr = r_ * (0.85 + 0.25 * math.sin(k * 2.3))
        (path.moveTo if k == 0 else path.lineTo)(math.cos(a) * rr * 1.1, math.sin(a) * rr * .85)
    path.close()
    pt = skia.Paint(AntiAlias=True)
    pt.setShader(rad(-3, -4, 14, [col(206, 196, 172), col(114, 106, 92), col(50, 46, 40)], [0, .55, 1]))
    canvas.drawPath(path, pt)
    canvas.restore()
    # polvareda de cada impacto
    for tcol, nm in ((PEBBLE_TB + math.sqrt(2 * (PEBBLE_GY - ry) / 880.0), 1.0),):
        for kk, mult in enumerate((1.0, 0.55, 0.3)):
            td = tcol + [0, 0.5, 0.82][kk] * 0
        pass
    t_hit = PEBBLE_TB + math.sqrt(2 * (PEBBLE_GY - ry) / 880.0)
    if 0 <= t - t_hit < 1.4:
        f = (t - t_hit) / 1.4
        xh = rx - 22 * (t_hit - PEBBLE_TB)
        for k in range(9):
            sp = (k - 4) * 12
            soft = blur_paint(6 + 10 * f, Color=col(176, 146, 100, int(150 * (1 - f))))
            canvas.drawCircle(xh + sp * (0.4 + f * 1.6), PEBBLE_GY - 6 - 22 * f * (1 - abs(k - 4) / 5), 6 + 16 * f, soft)
        for k in range(8):               # terroncitos
            a = -0.5 - k * 0.3
            v = 60 + 22 * k
            tt = t - t_hit
            canvas.drawCircle(xh + math.cos(a) * v * tt * (1 if k % 2 else -1), PEBBLE_GY - 4 - (math.sin(-a) * 200 * tt - 440 * tt * tt),
                              1.6, skia.Paint(AntiAlias=True, Color=col(96, 72, 44, int(255 * (1 - f)))))


# ------------------------------------------------------------------ insectos que salen del suelo
def mound(canvas, x, y, k, sz=1.0):
    if k <= 0:
        return
    k = min(k, 1)
    canvas.drawOval(skia.Rect(x - 30 * sz, y - 4, x + 34 * sz, y + 9), blur_paint(4, Color=col(6, 6, 2, 150)))
    p = skia.Path()
    p.moveTo(x - 28 * sz, y); p.quadTo(x, y - 24 * sz * k, x + 30 * sz, y); p.close()
    g = skia.Paint(AntiAlias=True); g.setShader(lin(0, y - 24, 0, y, [col(122, 92, 56), col(70, 50, 30)]))
    canvas.drawPath(p, g)
    r = np.random.default_rng(int(x))
    for i in range(14):
        canvas.drawCircle(x + r.uniform(-24, 24) * sz, y - r.uniform(0, 16) * k, r.uniform(1, 2.4), skia.Paint(AntiAlias=True, Color=col(148, 116, 74)))


def beetle(canvas, x, y, ang, t, sz=1.0, bright=1.0):
    canvas.save(); canvas.translate(x, y); canvas.rotate(math.degrees(ang)); canvas.scale(sz, sz)
    canvas.drawOval(skia.Rect(-14, 6, 16, 12), blur_paint(2.5, Color=col(6, 6, 2, 160)))
    for i in range(3):                           # patas
        for side in (-1, 1):
            w = math.sin(t * 22 + i * 2.1 + (1 if side > 0 else 0) * math.pi)
            p = skia.Path(); p.moveTo(-4 + i * 5, side * 3); p.lineTo(-6 + i * 6 + 5 * w, side * 9 + 2 * w); p.lineTo(-8 + i * 6 + 9 * w, side * 11)
            canvas.drawPath(p, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.1, Color=col(20, 18, 14)))
    body = skia.Paint(AntiAlias=True)
    body.setShader(rad(-3, -5, 20, [col(110, 150, 120), col(24, 44, 40), col(8, 12, 12)], [0, .5, 1]))
    canvas.drawOval(skia.Rect(-13, -8, 13, 8), body)
    canvas.drawLine(-12, 0, 12, 0, skia.Paint(AntiAlias=True, StrokeWidth=0.8, Color=col(0, 0, 0, 170)))
    canvas.drawOval(skia.Rect(-8, -6, 4, -2), skia.Paint(AntiAlias=True, Color=col(230, 255, 240, 140)))
    canvas.drawOval(skia.Rect(11, -4.5, 19, 4.5), skia.Paint(AntiAlias=True, Color=col(16, 22, 20)))
    for side in (-1, 1):
        canvas.drawLine(17, side * 2, 24, side * 6 + 2 * math.sin(t * 9), skia.Paint(AntiAlias=True, StrokeWidth=0.9, Color=col(20, 20, 16)))
    canvas.restore()


def worm(canvas, x, y, k, t):
    """Lombriz que sale de un montículo, ondulando."""
    if k <= 0.01:
        return
    n = 22
    pts = []
    L = 62 * min(k, 1)
    for i in range(n + 1):
        f = i / n
        yy = y - f * L * 0.9 + 5 * math.sin(t * 5 + f * 7) * f
        xx = x + 20 * math.sin(f * 3.2 + t * 2.8) * f * min(k, 1) + 16 * f * f
        pts.append((xx, yy))
    path = skia.Path()
    path.moveTo(*pts[0])
    for p in pts[1:]:
        path.lineTo(*p)
    canvas.drawPath(path, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=8.2, StrokeCap=skia.Paint.kRound_Cap,
                                     Color=col(150, 82, 78)))
    canvas.drawPath(path, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=5.4, StrokeCap=skia.Paint.kRound_Cap,
                                     Color=col(218, 138, 128)))
    hl = skia.Path(); hl.moveTo(pts[0][0] - 1.4, pts[0][1])
    for p in pts[1:]:
        hl.lineTo(p[0] - 1.6, p[1])
    canvas.drawPath(hl, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.4, Color=col(255, 214, 200, 170)))
    for i in range(2, n, 2):
        canvas.drawCircle(pts[i][0], pts[i][1], 3.6, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=0.8, Color=col(150, 80, 76, 160)))


def insects(canvas, t, cam):
    ds = cam - CAM_FINAL                        # cámara casi fija tras 3.5 s
    bx, by = 960 - ds, 650
    k = smooth(t, 4.9, 5.4) * (1 - smooth(t, 9.2, 9.7))
    mound(canvas, bx, by, k, 1.0)
    if t > 5.2:
        f = (t - 5.2)
        px = bx - 8 - 38 * f if f < 3.8 else bx - 8 - 38 * 3.8
        py = by - 8 + 8 * smooth(f, 0, 0.6) + 3 * math.sin(f * 3)
        beetle(canvas, px, py, math.pi + 0.08 * math.sin(f * 4), t, 1.25)
    wx, wy = 300 - ds, 662
    k2 = smooth(t, 6.0, 6.8) * (1 - smooth(t, 8.6, 9.3))
    mound(canvas, wx, wy, smooth(t, 5.9, 6.3) * (1 - smooth(t, 9.0, 9.6)), 1.0)
    worm(canvas, wx, wy - 6, k2, t)


def fireflies(canvas, t):
    r = np.random.default_rng(12)
    for i in range(26):
        x0, y0 = r.uniform(60, 1250), r.uniform(150, 560)
        ph = r.uniform(0, 6.28)
        x = x0 + 40 * math.sin(t * 0.6 + ph) + 30 * float(wint(t)) * -0.4
        y = y0 + 26 * math.sin(t * 0.9 + ph * 2)
        a = max(0.0, math.sin(t * 2.6 + ph)) ** 2
        if a < 0.03:
            continue
        for rr, aa in ((16, 40), (7, 90), (2.4, 255)):
            pt = blur_paint(rr * .5, Color=col(255, 242, 150, int(aa * a)))
            pt.setBlendMode(skia.BlendMode.kPlus)
            canvas.drawCircle(x, y, rr, pt)


# ------------------------------------------------------------------ postproceso
def post(arr, t, seed=0):
    """Bloom suave + viñeta + corrección de color cálida + grano (numpy/PIL)."""
    from PIL import Image, ImageFilter
    img = arr[:, :, :3].astype(np.float32) / 255.0
    pil = Image.fromarray(arr[:, :, :3]).resize((img.shape[1] // 4, img.shape[0] // 4), Image.BILINEAR)
    pil = pil.filter(ImageFilter.GaussianBlur(5))
    bl = np.asarray(pil.resize((img.shape[1], img.shape[0]), Image.BILINEAR), dtype=np.float32) / 255.0
    bright = np.clip(bl - 0.55, 0, 1)
    img = img + bright * np.array([1.0, 0.85, 0.55]) * 0.55
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h * 0.52) / (h / 2)) ** 2)
    vig = 1 - 0.38 * np.clip(d - 0.55, 0, 1.2) ** 1.6
    img = img * vig[:, :, None]
    # curva suave + tono cálido en luces y azulado en sombras
    img = np.clip(img, 0, 1.2)
    lum = img.mean(2, keepdims=True)
    img = img * (1 + 0.06 * (lum - 0.5)) + (np.array([0.02, 0.0, -0.02]) * lum) + np.array([-0.012, 0.0, 0.02]) * (1 - lum)
    img = img * 0.98
    rng = np.random.default_rng(seed)
    img = img + rng.normal(0, 0.012, img.shape[:2])[:, :, None]
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)
