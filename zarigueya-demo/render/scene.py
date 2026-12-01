"""Entorno: capas estáticas pre-renderizadas (parallax) + vegetación animada por el viento."""
import math
import numpy as np
import skia
from common import *
import opossum

HORIZON = 430
LW = 1700                      # ancho de las capas (coord. de diseño)
F_FAR, F_MID, F_GND = 0.15, 0.45, 1.0

_cache = {}


def new_layer():
    s = skia.Surface(int(LW * SC), int(H * SC))
    c = s.getCanvas()
    c.scale(SC, SC)
    return s, c


def blurred(img, sigma):
    s = skia.Surface(img.width(), img.height())
    c = s.getCanvas()
    p = skia.Paint()
    p.setImageFilter(skia.ImageFilters.Blur(sigma * SC, sigma * SC))
    c.drawImage(img, 0, 0, skia.SamplingOptions(skia.FilterMode.kLinear), p)
    return s.makeImageSnapshot()


def blit(canvas, img, dx, alpha=255):
    p = skia.Paint(AntiAlias=True, Alpha=alpha)
    canvas.drawImageRect(img, skia.Rect(dx, 0, dx + LW, H), skia.SamplingOptions(skia.FilterMode.kLinear), p)


def lin(x0, y0, x1, y1, cols, pos=None):
    return skia.GradientShader.MakeLinear([(x0, y0), (x1, y1)], cols, pos)


def rad(cx, cy, r, cols, pos=None):
    return skia.GradientShader.MakeRadial((cx, cy), r, cols, pos)


def leaf_path(r, w=0.5):
    p = skia.Path()
    p.moveTo(-r, 0)
    p.quadTo(0, -r * w, r, 0)
    p.quadTo(0, r * w, -r, 0)
    return p


LEAF_COLS = [((196, 128, 40), (120, 62, 22)), ((170, 74, 34), (96, 38, 24)), ((206, 170, 62), (130, 96, 34)),
             ((132, 120, 48), (74, 70, 30)), ((150, 90, 42), (88, 50, 28)), ((104, 112, 52), (58, 70, 34))]


def draw_leaf(canvas, x, y, r, ang, kind, flip=1.0, alpha=255, shadow=True, sigma=0):
    ca, cb = LEAF_COLS[kind % len(LEAF_COLS)]
    canvas.save()
    canvas.translate(x, y)
    canvas.rotate(math.degrees(ang))
    canvas.scale(1, flip)
    path = leaf_path(r)
    if shadow:
        canvas.save(); canvas.translate(1.5, 2.5)
        canvas.drawPath(path, blur_paint(1.2, Color=col(10, 8, 4, 110))); canvas.restore()
    p = skia.Paint(AntiAlias=True)
    p.setShader(lin(0, -r * .5, 0, r * .5, [col(*ca, alpha), col(*cb, alpha)]))
    if sigma:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, sigma))
    canvas.drawPath(path, p)
    if r > 5 and not sigma:
        canvas.drawLine(-r * .9, 0, r * .85, 0, skia.Paint(AntiAlias=True, StrokeWidth=max(0.6, r * 0.05),
                        Color=col(70, 40, 16, int(alpha * .55))))
    canvas.restore()


# ===================================================================== CAPA LEJANA
def build_far():
    s, c = new_layer()
    p = skia.Paint()
    p.setShader(lin(0, 0, 0, H, [col(138, 176, 166), col(214, 206, 156), col(240, 214, 150), col(130, 150, 100), col(70, 90, 62)],
                    [0, 0.42, 0.58, 0.72, 1]))
    c.drawRect(skia.Rect(0, 0, LW, H), p)
    q = skia.Paint(AntiAlias=True)
    q.setShader(rad(820, 250, 460, [col(255, 244, 200, 235), col(255, 230, 170, 90), col(255, 220, 150, 0)], [0, 0.4, 1]))
    c.drawRect(skia.Rect(0, 0, LW, H), q)
    for k, (y0, amp, colr) in enumerate([(300, 80, (170, 190, 166, 190)), (345, 60, (132, 160, 134, 215)), (388, 44, (100, 130, 104, 235))]):
        rp_ = skia.Path(); rp_.moveTo(0, H)
        for xx in range(0, LW + 24, 24):
            rp_.lineTo(xx, y0 - amp * float(vnoise(xx * 0.004 + k * 9, k * 3.7, k + 2)))
        rp_.lineTo(LW, H); rp_.close()
        c.drawPath(rp_, skia.Paint(AntiAlias=True, Color=col(*colr)))
    rng = np.random.default_rng(5)
    for i in range(11):                    # troncos lejanos
        x = rng.uniform(0, LW); w = rng.uniform(26, 62)
        a = rng.uniform(150, 215)
        tp = skia.Paint(AntiAlias=True)
        tp.setShader(lin(x - w / 2, 0, x + w / 2, 0, [col(96, 124, 112, int(a)), col(52, 76, 70, int(a))]))
        c.drawRect(skia.Rect(x - w / 2, 0, x + w / 2, HORIZON + 40), tp)
    for i in range(40):                    # copas lejanas
        x = rng.uniform(0, LW); y = rng.uniform(-20, 130); r = rng.uniform(40, 110)
        c.drawOval(skia.Rect(x - r, y - r * .5, x + r, y + r * .5), blur_paint(18, Color=col(70, 100, 70, 150)))
    c.drawRect(skia.Rect(0, HORIZON - 40, LW, H), skia.Paint(Shader=lin(0, HORIZON - 40, 0, HORIZON + 80,
                [col(230, 214, 160, 0), col(190, 190, 140, 190)])))
    return blurred(s.makeImageSnapshot(), 3.2)


# ===================================================================== CAPA MEDIA
OWL_LAYER = (936, 238)
ROCK_LAYER = (1150, 300)     # esquina superior de la saliente
TRUNK_XS = [210, 560, 1000, 1420]


def build_mid():
    s, c = new_layer()
    rng = np.random.default_rng(9)
    for x in TRUNK_XS:
        w = rng.uniform(78, 118)
        tp = skia.Paint(AntiAlias=True)
        tp.setShader(lin(x - w / 2, 0, x + w / 2, 0, [col(132, 112, 78), col(92, 82, 58), col(46, 46, 36), col(30, 34, 28)],
                         [0, 0.28, 0.75, 1]))
        path = skia.Path()
        path.moveTo(x - w / 2 - 20, HORIZON + 50)
        path.quadTo(x - w / 2 + 4, HORIZON - 40, x - w / 2, HORIZON - 120)
        path.lineTo(x - w / 2 + 3, -10); path.lineTo(x + w / 2 - 3, -10)
        path.lineTo(x + w / 2, HORIZON - 120)
        path.quadTo(x + w / 2 - 4, HORIZON - 40, x + w / 2 + 24, HORIZON + 50)
        path.close()
        c.drawPath(path, tp)
        for k in range(55):                 # corteza
            bx = x + rng.uniform(-.48, .48) * w
            y0 = rng.uniform(-10, HORIZON); ln = rng.uniform(30, 120)
            tone = 22 + 40 * ((bx - x) / w < -0.1)
            c.drawLine(bx, y0, bx + rng.normal(0, 3), y0 + ln, skia.Paint(AntiAlias=True, StrokeWidth=rng.uniform(1, 2.6),
                       Color=col(20, 18, 12, int(60 + tone))))
        for k in range(10):                 # musgo
            mx = x + rng.uniform(-.5, .5) * w; my = rng.uniform(120, HORIZON + 20)
            c.drawOval(skia.Rect(mx - 14, my - 22, mx + 14, my + 22), blur_paint(6, Color=col(86, 120, 44, 150)))
    # rama del búho (sale del tronco x=1000)
    br = skia.Path()
    ox, oy = OWL_LAYER
    br.moveTo(1000, oy + 44); br.quadTo(950, oy + 36, 860, oy + 52); br.lineTo(858, oy + 64)
    br.quadTo(950, oy + 54, 1000, oy + 76); br.close()
    bp = skia.Paint(AntiAlias=True)
    bp.setShader(lin(0, oy + 30, 0, oy + 80, [col(122, 100, 70), col(48, 40, 30)]))
    c.drawPath(br, bp)
    # roca / saliente
    rx, ry = ROCK_LAYER
    rock = skia.Path()
    rock.moveTo(rx - 150, HORIZON + 50); rock.lineTo(rx - 130, ry + 90); rock.quadTo(rx - 100, ry + 20, rx - 40, ry + 6)
    rock.lineTo(rx + 20, ry); rock.quadTo(rx + 70, ry + 12, rx + 110, ry + 60); rock.lineTo(rx + 150, HORIZON + 50); rock.close()
    rp = skia.Paint(AntiAlias=True)
    rp.setShader(lin(rx - 140, ry, rx + 140, ry + 120, [col(176, 160, 130), col(112, 104, 88), col(60, 58, 50)], [0, .5, 1]))
    c.drawPath(rock, rp)
    for k in range(26):                    # grietas y manchas
        x0 = rng.uniform(rx - 120, rx + 120); y0 = rng.uniform(ry + 10, HORIZON)
        c.drawLine(x0, y0, x0 + rng.normal(0, 18), y0 + rng.uniform(10, 40), skia.Paint(AntiAlias=True, StrokeWidth=1.3, Color=col(30, 28, 22, 150)))
    c.drawOval(skia.Rect(rx - 150, ry + 60, rx + 120, ry + 130), blur_paint(14, Color=col(70, 100, 44, 120)))
    # ferns lejanos / matorral
    for i in range(34):
        x = rng.uniform(0, LW); y = rng.uniform(HORIZON - 10, HORIZON + 40); r = rng.uniform(26, 60)
        c.drawOval(skia.Rect(x - r, y - r * .6, x + r, y + r * .4), blur_paint(8, Color=col(56, 90, 40, 190)))
    c.drawRect(skia.Rect(0, HORIZON - 30, LW, H), skia.Paint(Shader=lin(0, HORIZON - 30, 0, HORIZON + 60,
                [col(220, 210, 160, 0), col(176, 180, 130, 120)])))
    return blurred(s.makeImageSnapshot(), 1.3)


# ===================================================================== SUELO
LOG_LAYER = (-190, 462)            # x inicial, y de la línea de contacto


def build_ground():
    s, c = new_layer()
    rng = np.random.default_rng(21)
    p = skia.Paint()
    p.setShader(lin(0, HORIZON - 36, 0, H, [col(104, 96, 58, 0), col(108, 94, 58, 235), col(92, 74, 46), col(60, 46, 30), col(40, 32, 22)], [0, .12, .3, .7, 1]))
    c.drawRect(skia.Rect(0, HORIZON - 36, LW, H), p)
    for i in range(46):                    # arbustos bajos que rompen la línea del horizonte
        x = rng.uniform(0, LW); r = rng.uniform(30, 80)
        c.drawOval(skia.Rect(x - r, HORIZON - 4 - r * .22, x + r, HORIZON + 26), blur_paint(10, Color=col(40, 66, 30, 200)))
        c.drawOval(skia.Rect(x - r * .7, HORIZON - 12 - r * .2, x + r * .7, HORIZON + 14), blur_paint(9, Color=col(70, 102, 40, 140)))
    for i in range(70):                    # manchas de luz y de sombra en el suelo
        x = rng.uniform(0, LW); y = rng.uniform(HORIZON + 10, H - 10)
        k = (y - HORIZON) / (H - HORIZON)
        rx, ry = rng.uniform(40, 150) * (0.5 + k), rng.uniform(10, 36) * (0.5 + k)
        warm = rng.random() < 0.45
        c.drawOval(skia.Rect(x - rx, y - ry, x + rx, y + ry), blur_paint(18, Color=col(255, 214, 120, 70) if warm else col(10, 12, 6, 90)))
    for i in range(2600):                  # granulado de tierra
        x = rng.uniform(0, LW); y = rng.uniform(HORIZON, H)
        k = (y - HORIZON) / (H - HORIZON)
        r = rng.uniform(0.6, 2.4) * (0.5 + k * 1.2)
        v = rng.uniform(0.5, 1.4)
        c.drawCircle(x, y, r, skia.Paint(AntiAlias=True, Color=col(110 * v, 88 * v, 56 * v, 150)))
    # tronco caído
    lx, ly = LOG_LAYER
    L = 470
    for pass_ in range(2):
        lg = skia.Path()
        lg.moveTo(lx, ly - 74); lg.quadTo(lx + L / 2, ly - 88, lx + L, ly - 66)
        lg.lineTo(lx + L, ly + 4); lg.quadTo(lx + L / 2, ly + 16, lx, ly - 4); lg.close()
        if pass_ == 0:
            c.drawPath(lg, blur_paint(10, Color=col(6, 8, 4, 150)))
        else:
            g = skia.Paint(AntiAlias=True)
            g.setShader(lin(0, ly - 90, 0, ly + 14, [col(166, 138, 96), col(110, 86, 56), col(54, 42, 30), col(30, 26, 20)], [0, .35, .8, 1]))
            c.drawPath(lg, g)
    for k in range(90):
        x0 = lx + rng.uniform(4, L - 4); y0 = ly + rng.uniform(-80, 6)
        c.drawLine(x0, y0, x0 + rng.uniform(14, 60), y0 + rng.normal(0, 1.2),
                   skia.Paint(AntiAlias=True, StrokeWidth=rng.uniform(.8, 2.2), Color=col(34, 26, 16, int(rng.uniform(60, 150)))))
    for k in range(18):                   # musgo sobre el tronco
        x0 = lx + rng.uniform(10, L - 10)
        c.drawOval(skia.Rect(x0 - 28, ly - 98, x0 + 28, ly - 62), blur_paint(5, Color=col(96, 140, 48, 200)))
    for cx, cy, sz in [(lx + 120, ly - 40, 1.0), (lx + 330, ly - 28, 0.8)]:   # hongos en repisa
        for j in range(3):
            xx = cx + j * 20 * sz; yy = cy - j * 9 * sz
            sh = skia.Path(); sh.moveTo(xx - 22 * sz, yy); sh.quadTo(xx, yy - 18 * sz, xx + 24 * sz, yy)
            sh.quadTo(xx, yy + 5 * sz, xx - 22 * sz, yy)
            g = skia.Paint(AntiAlias=True); g.setShader(lin(0, yy - 14, 0, yy + 4, [col(242, 214, 160), col(160, 112, 66)]))
            c.drawPath(sh, g)
    ex = lx                              # extremo cortado con anillos (fuera de cuadro)
    c.drawOval(skia.Rect(ex - 20, ly - 70, ex + 20, ly + 6), skia.Paint(AntiAlias=True, Color=col(196, 164, 110)))
    for k in range(1, 6):
        c.drawOval(skia.Rect(ex - 20 + k * 3.4, ly - 70 + k * 6.2, ex + 20 - k * 3.4, ly + 6 - k * 6.2),
                   skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1, Color=col(110, 80, 46, 160)))
    # hojarasca: más grande hacia el frente
    for i in range(1100):
        y = HORIZON + 30 + (H - HORIZON - 30) * rng.random() ** 0.8
        k = (y - HORIZON) / (H - HORIZON)
        x = rng.uniform(0, LW)
        r = rng.uniform(4, 9) * (0.55 + k * 1.6)
        draw_leaf(c, x, y, r, rng.uniform(0, 6.28), int(rng.integers(0, 6)), flip=rng.uniform(.5, 1), alpha=int(rng.uniform(200, 255)))
    # guijarros
    for i in range(70):
        y = HORIZON + 20 + (H - HORIZON - 30) * rng.random() ** 0.8
        k = (y - HORIZON) / (H - HORIZON); x = rng.uniform(0, LW)
        rr = rng.uniform(4, 13) * (0.5 + k * 1.4)
        c.drawOval(skia.Rect(x - rr * .9, y + rr * .2, x + rr * 1.3, y + rr * .75), blur_paint(2, Color=col(8, 8, 4, 150)))
        sp = skia.Paint(AntiAlias=True); sp.setShader(rad(x - rr * .35, y - rr * .4, rr * 1.6, [col(188, 178, 156), col(88, 82, 70), col(46, 42, 36)], [0, .55, 1]))
        c.drawOval(skia.Rect(x - rr, y - rr * .72, x + rr, y + rr * .72), sp)
    for i in range(40):                   # ramitas
        y = HORIZON + 20 + (H - HORIZON - 30) * rng.random(); x = rng.uniform(0, LW)
        ln = rng.uniform(16, 46) * (0.5 + (y - HORIZON) / (H - HORIZON)); a = rng.uniform(-.5, .5)
        c.drawLine(x, y, x + math.cos(a) * ln, y + math.sin(a) * ln, skia.Paint(AntiAlias=True, StrokeWidth=rng.uniform(1.4, 3.2), Color=col(56, 40, 26)))
        c.drawLine(x, y - 1, x + math.cos(a) * ln, y + math.sin(a) * ln - 1, skia.Paint(AntiAlias=True, StrokeWidth=.9, Color=col(140, 108, 70, 160)))
    # hongos de piso
    for mx, my, sz in [(90, 640, 1.3), (1260, 636, 1.5), (1560, 560, 1.0)]:
        for j, (dx, dy, k) in enumerate([(0, 0, 1.0), (28, 6, .7), (-22, 8, .55)]):
            xx, yy, z = mx + dx * sz, my + dy * sz, sz * k
            c.drawOval(skia.Rect(xx - 20 * z, yy - 3 * z, xx + 28 * z, yy + 9 * z), blur_paint(4, Color=col(6, 6, 2, 150)))
            st = skia.Path(); st.moveTo(xx - 6 * z, yy); st.quadTo(xx - 8 * z, yy - 26 * z, xx - 5 * z, yy - 40 * z)
            st.lineTo(xx + 6 * z, yy - 40 * z); st.quadTo(xx + 9 * z, yy - 26 * z, xx + 7 * z, yy); st.close()
            g = skia.Paint(AntiAlias=True); g.setShader(lin(xx - 8 * z, 0, xx + 8 * z, 0, [col(250, 240, 214), col(176, 160, 128)]))
            c.drawPath(st, g)
            cap = skia.Path(); cap.moveTo(xx - 26 * z, yy - 38 * z); cap.quadTo(xx, yy - 82 * z, xx + 28 * z, yy - 38 * z)
            cap.quadTo(xx, yy - 30 * z, xx - 26 * z, yy - 38 * z)
            g2 = skia.Paint(AntiAlias=True); g2.setShader(rad(xx - 8 * z, yy - 62 * z, 44 * z, [col(236, 90, 60), col(170, 40, 34), col(96, 18, 24)], [0, .55, 1]))
            c.drawPath(cap, g2)
            for q in range(6):
                c.drawCircle(xx + rng.uniform(-16, 16) * z, yy - rng.uniform(46, 62) * z, rng.uniform(1.8, 3.6) * z, skia.Paint(AntiAlias=True, Color=col(255, 244, 220, 235)))
    return s.makeImageSnapshot()


def layers():
    if not _cache:
        _cache['far'], _cache['mid'], _cache['gnd'] = build_far(), build_mid(), build_ground()
        _cache['mid2'], _cache['fg'] = build_mid2(), build_fg()
    return _cache


# ===================================================================== VEGETACIÓN ANIMADA
def blade(canvas, x, y, h, w, lean, c0, c1, sigma=0):
    tx, ty = x + lean, y - h
    cx, cy = x + lean * 0.25, y - h * 0.6
    p = skia.Path()
    p.moveTo(x - w, y); p.quadTo(cx - w * .5, cy, tx, ty); p.quadTo(cx + w * .5, cy, x + w, y); p.close()
    pt = skia.Paint(AntiAlias=True)
    pt.setShader(lin(x, y, tx, ty, [c0, c1]))
    if sigma:
        pt.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, sigma))
    canvas.drawPath(p, pt)


_grass_back = None
_grass_front = None


def _grass_data():
    global _grass_back, _grass_front
    if _grass_back is None:
        r = np.random.default_rng(3)
        n = 420
        _grass_back = dict(x=r.uniform(-40, LW, n), y=r.uniform(HORIZON + 20, 560, n), h=r.uniform(20, 56, n),
                           w=r.uniform(1.4, 2.8, n), ph=r.uniform(0, 6.28, n), tone=r.random(n))
        m = 70
        _grass_front = dict(x=r.uniform(-40, LW, m), y=r.uniform(690, 760, m), h=r.uniform(90, 200, m),
                            w=r.uniform(4, 8, m), ph=r.uniform(0, 6.28, m), tone=r.random(m))
    return _grass_back, _grass_front


def draw_grass(canvas, t, cam, front=False):
    gb, gf = _grass_data()
    g = gf if front else gb
    sig = 3.5 if front else 0
    for i in range(len(g['x'])):
        x = g['x'][i] - cam * (1.35 if front else 1.0)
        x = (x + 80) % (LW + 80) - 80 if not front else (x + 120) % (LW + 160) - 120
        if x < -20 or x > W + 20:
            continue
        wx = float(wind_x(x, t))
        lean = wx * g['h'][i] * 0.55 + 4 * math.sin(t * 2.2 + g['ph'][i]) * g['h'][i] * 0.05
        tn = g['tone'][i]
        if front:
            c0, c1 = col(26, 38, 16), col(int(110 + 50 * tn), int(130 + 40 * tn), 40)
        else:
            c0, c1 = col(34, 52, 22), col(int(120 + 70 * tn), int(150 + 50 * tn), int(54 + 20 * tn))
        blade(canvas, x, g['y'][i], g['h'][i], g['w'][i], lean, c0, c1, sig)


FERNS = [(60, 575, 1.15), (1110, 515, 0.85), (1500, 600, 1.3), (1290, 505, 0.7)]


def draw_ferns(canvas, t, cam):
    for fi, (fx, fy, sz) in enumerate(FERNS):
        x0 = fx - cam
        if x0 < -200 or x0 > W + 200:
            continue
        r = np.random.default_rng(100 + fi)
        for k in range(8):
            base_ang = -math.pi / 2 + (k - 3.5) * 0.34 + r.normal(0, .05)
            L = (95 + r.uniform(-20, 30)) * sz
            wx = float(wind_x(x0, t))
            bend = wx * 0.35 + 0.06 * math.sin(t * 1.9 + k + fi)
            pts = []
            n = 18
            ang = base_ang
            px, py = x0, fy
            for j in range(n):
                f = j / n
                ang = base_ang + bend * f * f * 1.6 + 0.9 * f * f * (1 if (k - 3.5) > 0 else -1) * 0.9
                px += math.cos(ang) * L / n
                py += math.sin(ang) * L / n
                pts.append((px, py, ang, f))
            sp = skia.Path()
            sp.moveTo(x0, fy)
            for (px, py, a, f) in pts:
                sp.lineTo(px, py)
            canvas.drawPath(sp, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=2.2 * sz,
                                           Color=col(52, 84, 30)))
            for (px, py, a, f) in pts[2:]:
                ll = (1 - f) * 26 * sz + 5
                for side in (-1, 1):
                    la = a + side * (1.15 - 0.3 * f) + 0.08 * math.sin(t * 3 + px * 0.1)
                    ex, ey = px + math.cos(la) * ll, py + math.sin(la) * ll
                    lp = skia.Path()
                    lp.moveTo(px, py)
                    lp.quadTo((px + ex) / 2 + math.cos(a) * 3, (py + ey) / 2 + math.sin(a) * 3 - 2, ex, ey)
                    lp.quadTo((px + ex) / 2 - math.cos(a) * 2, (py + ey) / 2 - math.sin(a) * 2 + 3, px, py)
                    shade = 0.55 + 0.6 * f + (0.25 if side < 0 else 0)
                    canvas.drawPath(lp, skia.Paint(AntiAlias=True, Color=col(min(255, 54 * shade + 20), min(255, 108 * shade + 24), min(255, 38 * shade))))


# ===================================================================== MÁS CAPAS DE PROFUNDIDAD
F_MID2, F_FG = 0.30, 1.9


def build_mid2():
    """Troncos delgados a media distancia (entre el fondo y el bosque principal)."""
    s, c = new_layer()
    rng = np.random.default_rng(14)
    for x in np.sort(rng.uniform(40, LW - 40, 9)):
        w = rng.uniform(34, 62)
        tp = skia.Paint(AntiAlias=True)
        tp.setShader(lin(x - w / 2, 0, x + w / 2, 0, [col(112, 128, 98, 235), col(64, 84, 66, 235), col(40, 58, 48, 235)], [0, .5, 1]))
        c.drawRect(skia.Rect(x - w / 2, -10, x + w / 2, HORIZON + 30), tp)
        for k in range(22):
            bx = x + rng.uniform(-.45, .45) * w; y0 = rng.uniform(0, HORIZON)
            c.drawLine(bx, y0, bx, y0 + rng.uniform(20, 80), skia.Paint(AntiAlias=True, StrokeWidth=1.2, Color=col(26, 36, 28, 90)))
    for i in range(30):
        x = rng.uniform(0, LW); y = rng.uniform(HORIZON - 20, HORIZON + 20); r = rng.uniform(30, 70)
        c.drawOval(skia.Rect(x - r, y - r * .5, x + r, y + r * .35), blur_paint(9, Color=col(64, 96, 54, 200)))
    c.drawRect(skia.Rect(0, HORIZON - 80, LW, H), skia.Paint(Shader=lin(0, HORIZON - 80, 0, HORIZON + 50, [col(214, 210, 160, 0), col(190, 196, 148, 150)])))
    return blurred(s.makeImageSnapshot(), 2.2)


def build_fg():
    """Primer plano muy desenfocado: troncos de borde, follaje colgante y enredaderas (enmarcan, no tapan a los animales)."""
    s, c = new_layer()
    rng = np.random.default_rng(31)
    for x, w in ((10, 190), (1585, 200)):
        tp = skia.Paint(AntiAlias=True)
        tp.setShader(lin(x - w / 2, 0, x + w / 2, 0, [col(92, 74, 48), col(40, 34, 24), col(14, 14, 10)], [0, .45, 1]) if x < 800 else
                     lin(x - w / 2, 0, x + w / 2, 0, [col(16, 16, 12), col(46, 40, 28), col(110, 88, 56)], [0, .55, 1]))
        c.drawRect(skia.Rect(x - w / 2, -20, x + w / 2, H + 20), tp)
        for k in range(40):
            bx = x + rng.uniform(-.45, .45) * w; y0 = rng.uniform(0, H)
            c.drawLine(bx, y0, bx + rng.normal(0, 4), y0 + rng.uniform(40, 160), skia.Paint(AntiAlias=True, StrokeWidth=rng.uniform(2, 5), Color=col(10, 8, 6, 110)))
    for cx0, sgn in ((200, 1), (1380, -1)):        # follaje y ramas colgando desde arriba
        for i in range(70):
            x = cx0 + sgn * rng.uniform(-60, 260); y = rng.uniform(-30, 120)
            ll = rng.uniform(26, 58); a = rng.uniform(0.9, 2.2)
            c.save(); c.translate(x, y); c.rotate(math.degrees(a))
            p = leaf_path(ll, 0.34)
            pt = skia.Paint(AntiAlias=True); pt.setShader(lin(-ll, 0, ll, 0, [col(22, 46, 20), col(86, 122, 40)]))
            c.drawPath(p, pt); c.restore()
    for x in (330, 1500, 1160):                      # enredaderas
        vp = skia.Path(); vp.moveTo(x, -10)
        for k in range(1, 9):
            vp.lineTo(x + 14 * math.sin(k * 1.3 + x), k * 34)
        c.drawPath(vp, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=4, Color=col(26, 40, 20)))
    return blurred(s.makeImageSnapshot(), 7.5)


def fog_bands(canvas, t, cam):
    for i in range(6):
        x = (i * 330 + 22 * t - cam * 0.6) % 1900 - 300
        y = HORIZON - 10 + 30 * math.sin(i * 1.9)
        canvas.drawOval(skia.Rect(x - 260, y - 26, x + 260, y + 26), blur_paint(24, Color=col(236, 226, 176, 52)))
