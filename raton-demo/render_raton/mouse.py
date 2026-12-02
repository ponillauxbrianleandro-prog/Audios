"""Ratón de campo (Apodemus sylvaticus) visto de frente/3-4: camina desde el fondo hacia cámara, se sienta y come una manzana.
Rig 2.5D + pelaje por hebras (zarigueya-demo/render/fur.py). Patas con volumen (tubos sombreados, pies/manos con dedos esféricos, uñas, oclusión)."""
import math, os, sys
import numpy as np
import skia

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'zarigueya-demo', 'render'))
from common import *
from fur import FurRegion, two_bone, LIGHT

GROUND_FAR, GROUND_NEAR = 440.0, 612.0
S0, S1 = 0.34, 1.62
BITES_T = [7.05, 7.8, 8.5, 9.2]

# ------------------------------------------------------------ cinemática (funciones puras de t)
_dt = 1 / 600
_T = np.arange(-1, 11, _dt)


def _v(t):
    p1 = smooth(t, 1.75, 2.0) * (1 - smooth(t, 2.55, 2.8))
    p2 = smooth(t, 3.7, 3.9) * (1 - smooth(t, 4.35, 4.6))
    return smooth(t, -0.3, 0.25) * (1 - 0.97 * p1) * (1 - 0.97 * p2) * (1 - smooth(t, 4.9, 5.45))


_V = _v(_T)
_U = np.cumsum(_V) * _dt
_U = _U / _U[-1]
_PH = np.cumsum(_V * 3.0) * _dt


def state(t):
    u = float(np.interp(t, _T, _U))
    st = dict(u=u, ph=float(np.interp(t, _T, _PH)), m=float(np.clip(np.interp(t, _T, _V) / 0.45, 0, 1)))
    st['s'] = S0 + (S1 - S0) * u
    st['gy'] = GROUND_FAR + (GROUND_NEAR - GROUND_FAR) * u
    st['x'] = 690 - 130 * float(smooth(u)) + 26 * math.sin(u * 8.5) * (1 - u) ** 0.7
    st['up'] = float(smooth(t, 5.65, 6.4))
    st['hold'] = float(smooth(t, 5.95, 6.3))
    st['pick'] = float(smooth(t, 6.3, 6.95))
    nb = sum(1 for b in BITES_T if t >= b)
    st['nbites'] = nb
    st['nod'] = sum(math.exp(-((t - (b - 0.1)) / 0.16) ** 2) for b in BITES_T)
    st['chew'] = max([max(0.0, 1 - (t - b) / 0.55) * 0.5 * (1 - math.cos(2 * math.pi * 3.2 * (t - b))) for b in BITES_T if b <= t < b + 0.55] or [0.0])
    st['look'] = float(smooth(t, 9.45, 9.85))
    st['rot'] = 0.03 * math.sin(2.1 * t) * float(st['pick'] > 0.9)
    st['side'] = [(-1, 1, -1, 1)[i] for i in range(4)][st['nbites'] - 1] if st['nbites'] else 0
    st['bsw'] = sum((-1, 1, -1, 1)[i] * math.exp(-((t - (b - 0.05)) / 0.2) ** 2) for i, b in enumerate(BITES_T))
    return st


# ------------------------------------------------------------ paletas y regiones de pelaje
C_BACK = np.array([[52, 34, 20], [112, 76, 42], [170, 122, 68], [212, 168, 104], [240, 210, 154]], float)
C_BELLY = np.array([[118, 98, 78], [186, 164, 134], [230, 214, 184], [248, 238, 218], [255, 251, 242]], float)
C_LIMB = np.array([[84, 60, 38], [150, 112, 72], [206, 172, 124], [236, 212, 168], [250, 238, 206]], float)
C_FACE = np.array([[62, 40, 24], [128, 88, 50], [184, 134, 78], [222, 182, 120], [244, 218, 168]], float)


def _ell(r, p=0.85, base=2.0):
    return lambda t: r * np.sqrt(np.clip(1 - (2 * np.asarray(t, float) - 1) ** 2, 0.02, 1)) ** p + base


BODY = FurRegion(101, 7600, _ell(46, .85), (8, 17), (0.9, 1.6), C_BACK, gk=1.1, curl=0.3, edge=0.3, rest_down=(1, 0), outward=0.9)
BELLY = FurRegion(102, 3600, _ell(31, .9), (6, 12), (0.8, 1.4), C_BELLY, gk=1.0, curl=0.25, edge=0.3, rest_down=(1, 0), outward=0.9)
HEAD = FurRegion(103, 5600, lambda t: 40 * np.sqrt(np.clip(1 - (2 * np.asarray(t, float) - 1) ** 2, 0.03, 1)) ** 0.7 + 2,
                 (5, 11), (0.8, 1.4), C_FACE, gk=0.3, curl=0.2, edge=0.3, rest_down=(1, 0), outward=0.7, flex=0.5, radial=0.38)
MUZZLE = FurRegion(104, 2600, _ell(23, .8, 1.5), (3, 7), (0.7, 1.2), C_BELLY, gk=0.2, curl=0.15, edge=0.25, rest_down=(1, 0),
                   outward=0.5, flex=0.4, radial=0.45)
ARM = [(FurRegion(110 + i, 700, lambda t: 11.5 - 2.5 * np.asarray(t, float), (7, 14), (0.9, 1.5), C_LIMB, gk=0.15, edge=0.25, rest_down=(1, 0)),
        FurRegion(120 + i, 520, lambda t: 9.0 - 2 * np.asarray(t, float), (5, 10), (0.8, 1.4), C_LIMB, gk=0.15, edge=0.25, rest_down=(1, 0)))
       for i in range(2)]
LEG = [(FurRegion(130 + i, 800, lambda t: 16 - 4 * np.asarray(t, float), (8, 15), (0.9, 1.6), C_BACK, gk=0.15, edge=0.25, rest_down=(1, 0)),
        FurRegion(140 + i, 560, lambda t: 9.5 - 2.5 * np.asarray(t, float), (5, 10), (0.8, 1.4), C_LIMB, gk=0.15, edge=0.25, rest_down=(1, 0)))
       for i in range(2)]
BODY.set_rest((0, -100), (0, 0)); BELLY.set_rest((0, -80), (0, 0)); HEAD.set_rest((0, 30), (0, -36)); MUZZLE.set_rest((0, 26), (0, -4))
for a_, b_ in ARM + LEG:
    a_.set_rest((0, 0), (30, 0)); b_.set_rest((0, 0), (30, 0))


# ------------------------------------------------------------ helpers de dibujo 3D
def tube(canvas, A, B, w0, w1, lit, mid, dark, k=14):
    A, B = np.array(A, float), np.array(B, float)
    ax = B - A
    L = np.linalg.norm(ax)
    u = ax / max(L, 1e-6)
    n = np.array([-u[1], u[0]])
    if n @ LIGHT < 0:
        n = -n
    ts = np.linspace(0, 1, k)
    w = w0 + (w1 - w0) * ts
    top = A + np.outer(ts, ax) + np.outer(w, n)
    bot = A + np.outer(ts, ax) - np.outer(w, n)
    path = skia.Path()
    path.moveTo(*top[0])
    for p in top[1:]:
        path.lineTo(*p)
    for p in bot[::-1]:
        path.lineTo(*p)
    path.close()
    paint = skia.Paint(AntiAlias=True)
    c0, c1 = A + n * w0, A - n * w0
    paint.setShader(skia.GradientShader.MakeLinear([tuple(c0), tuple(c1)], [lit, mid, dark], [0, .45, 1]))
    paint.setAlpha(176)
    canvas.drawPath(path, paint)
    canvas.drawCircle(A[0], A[1], w0, paint)
    canvas.drawCircle(B[0], B[1], w1, paint)


def toe_paw(canvas, c, s, ang, rx, ry, nt, k=1.0, claws=True, shade=1.0):
    """Pie/mano 3D: elipsoide con degradé, dedos como esferas con brillo, almohadilla y uñitas."""
    canvas.save()
    canvas.translate(*c)
    canvas.rotate(math.degrees(ang))
    rx, ry = rx * s, ry * s
    # sombra de contacto/oclusión
    canvas.drawOval(skia.Rect(-rx * 1.1, ry * .35, rx * 1.15, ry * 1.25), blur_paint(3.2 * s, Color=col(10, 6, 2, 150)))
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial((-rx * .35, -ry * .5), max(rx, ry) * 1.7,
                [col(*(np.array((248, 204, 192)) * shade)), col(*(np.array((214, 150, 140)) * shade)), col(*(np.array((140, 88, 86)) * shade))],
                [0, .55, 1]))
    canvas.drawOval(skia.Rect(-rx, -ry, rx, ry), p)
    # almohadilla
    canvas.drawOval(skia.Rect(-rx * .45, -ry * .1, rx * .45, ry * .55), skia.Paint(AntiAlias=True, Color=col(*(np.array((196, 126, 124)) * shade), 150)))
    # dedos
    for i in range(nt):
        f = (i - (nt - 1) / 2) / max((nt - 1) / 2, 1)
        tx, ty = f * rx * .86, ry * (0.82 + 0.12 * (1 - f * f))
        r = rx * (0.30 + 0.04 * (1 - abs(f)))
        tp = skia.Paint(AntiAlias=True)
        tp.setShader(skia.GradientShader.MakeRadial((tx - r * .35, ty - r * .4), r * 1.8,
                     [col(*(np.array((252, 214, 204)) * shade)), col(*(np.array((216, 154, 146)) * shade)), col(*(np.array((150, 96, 94)) * shade))], [0, .55, 1]))
        canvas.drawOval(skia.Rect(tx - r, ty - r * .95, tx + r, ty + r * 1.1), tp)
        canvas.drawCircle(tx - r * .35, ty - r * .4, r * .22, skia.Paint(AntiAlias=True, Color=col(255, 255, 255, 170)))
        if claws:
            cl = skia.Path()
            cl.moveTo(tx - r * .5, ty + r * .75)
            cl.quadTo(tx, ty + r * 1.9, tx + r * .45, ty + r * .8)
            canvas.drawPath(cl, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=max(1.0, r * .32), Color=col(60, 44, 36, 230)))
    canvas.restore()


def ear(canvas, c, s, ang, tw=0.0, far=False):
    canvas.save()
    canvas.translate(*c)
    canvas.rotate(math.degrees(ang + tw))
    rx, ry = 21 * s, 26 * s
    k = 0.85 if far else 1.0
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial((-rx * .3, -ry * .4), ry * 1.5,
                [col(*(np.array((204, 156, 104)) * k)), col(*(np.array((142, 98, 58)) * k)), col(*(np.array((86, 56, 34)) * k))], [0, .6, 1]))
    canvas.drawOval(skia.Rect(-rx, -ry, rx, ry), p)
    q = skia.Paint(AntiAlias=True)
    q.setShader(skia.GradientShader.MakeRadial((0, ry * .15), ry * .9, [col(246, 190, 178, 235), col(214, 138, 128, 235), col(150, 90, 84, 200)], [0, .6, 1]))
    canvas.drawOval(skia.Rect(-rx * .72, -ry * .68, rx * .72, ry * .8), q)
    for i in range(5):                       # venitas
        a = -0.6 + i * 0.3
        canvas.drawLine(0, ry * .6, math.sin(a) * rx * .55, -ry * .5, skia.Paint(AntiAlias=True, StrokeWidth=.9, Color=col(176, 100, 100, 110)))
    canvas.drawOval(skia.Rect(-rx, -ry, rx, ry), skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.8 * s, Color=col(70, 44, 26, 200)))
    r = np.random.default_rng(3)
    for i in range(26):                      # pelitos del borde
        a = r.uniform(-2.9, 0.0) if True else 0
        x0, y0 = math.cos(a) * rx * .98, math.sin(a) * ry * .98
        canvas.drawLine(x0, y0, x0 * 1.1, y0 * 1.12, skia.Paint(AntiAlias=True, StrokeWidth=1.1, Color=col(226, 186, 128, 200)))
    canvas.restore()


# ------------------------------------------------------------ manzana
BITE_WA = [-math.pi / 2 + d for d in (-0.5, 0.55, -1.0, 1.05)]


def apple_geom(t, ra):
    """Mordiscos: (ángulo, distancia al centro, radio, edad, avance). Cada bocado es más profundo y grande; la manzana nunca desaparece."""
    out = []
    for i, tb in enumerate(BITES_T):
        if t >= tb - 0.02:
            out.append((BITE_WA[i], ra * (0.90 - 0.04 * i), ra * (0.40 + 0.035 * i), t - tb, float(smooth(t, tb - 0.02, tb + 0.12))))
    return out


def _cluster(cx, cy, ang, d, rb, grow, scale=1.0):
    """Hueco de mordisco: círculo principal + 'dientes' festoneados."""
    p = skia.Path()
    bx, by = cx + math.cos(ang) * d, cy + math.sin(ang) * d
    rr = rb * grow * scale
    p.addCircle(bx, by, rr * 0.86)
    for k in range(7):
        a = ang + math.pi + (k - 3) * 0.34
        p.addCircle(bx + math.cos(a) * rr * 0.80, by + math.sin(a) * rr * 0.80, rr * 0.26)
    return p


def draw_apple(canvas, c, ra, rot, t, stem_ang=0.8):
    cx, cy = c
    circle = skia.Path.Circle(cx, cy, ra)
    bites = apple_geom(t, ra)
    big, small = skia.Path(), skia.Path()
    for (ang, d, rb, age, g) in bites:
        big = skia.Op(big, _cluster(cx, cy, ang + rot * 0 + (rot - 0) * 0, d, rb, g, 1.0), skia.PathOp.kUnion_PathOp)
        small = skia.Op(small, _cluster(cx, cy, ang, d, rb, g, 0.74), skia.PathOp.kUnion_PathOp)
    # NOTA: los ángulos ya incluyen la rotación acumulada al momento del mordisco; la manzana gira con 'rot' (ver render)
    silhouette = skia.Op(circle, small, skia.PathOp.kDifference_PathOp) if bites else circle
    skin = skia.Op(circle, big, skia.PathOp.kDifference_PathOp) if bites else circle
    # carne: degradé de profundidad + oxidación con el tiempo
    fl = skia.Paint(AntiAlias=True)
    fl.setShader(skia.GradientShader.MakeRadial((cx - ra * .25, cy - ra * .3), ra * 1.3,
                 [col(255, 248, 218), col(238, 214, 150), col(206, 170, 102)], [0, .55, 1]))
    canvas.drawPath(silhouette, fl)
    if bites:
        canvas.save(); canvas.clipPath(silhouette, doAntiAlias=True)
        for (ang, d, rb, age, g) in bites:
            ox = float(smooth(age, 0.3, 6.0)) * 0.55
            canvas.drawPath(_cluster(cx, cy, ang, d, rb, g, 0.86), skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=ra * .09,
                            Color=col(214, 170, 90, int(150 * (0.4 + ox)))))
            canvas.drawPath(_cluster(cx, cy, ang, d, rb, g, 0.74), blur_paint(ra * .05, Style=skia.Paint.kStroke_Style, StrokeWidth=ra * .10,
                            Color=col(120, 80, 36, 120)))
        canvas.restore()
    # cáscara con volumen esférico
    q = skia.Paint(AntiAlias=True)
    q.setShader(skia.GradientShader.MakeRadial((cx - ra * .38, cy - ra * .42), ra * 1.65,
                [col(255, 142, 104), col(220, 58, 46), col(168, 28, 34), col(104, 14, 26)], [0, .35, .72, 1]))
    canvas.drawPath(skin, q)
    canvas.save(); canvas.clipPath(skin, doAntiAlias=True)
    for k in range(5):                        # vetas suaves de la cáscara (curvas, no rayos)
        xk = cx + (k - 2) * ra * 0.42
        vp = skia.Path(); vp.moveTo(xk * 0.2 + cx * 0.8, cy - ra); vp.quadTo(xk + (k - 2) * ra * .10, cy, xk * 0.2 + cx * 0.8, cy + ra)
        canvas.drawPath(vp, blur_paint(ra * .02, Style=skia.Paint.kStroke_Style, StrokeWidth=ra * .07, Color=col(255, 170, 110, 34)))
    canvas.drawOval(skia.Rect(cx - ra * .30, cy - ra * 1.0, cx + ra * .30, cy - ra * .62), blur_paint(ra * .08, Color=col(70, 8, 16, 150)))   # hoyuelo del tallo
    canvas.drawOval(skia.Rect(cx - ra * .62, cy - ra * .74, cx - ra * .12, cy - ra * .36), blur_paint(ra * .06, Color=col(255, 255, 255, 150)))
    canvas.drawOval(skia.Rect(cx + ra * .18, cy + ra * .45, cx + ra * .78, cy + ra * .95), blur_paint(ra * .12, Color=col(60, 6, 14, 110)))
    canvas.restore()
    # hoyuelo + tallo (giran con la manzana)
    sa = -math.pi / 2 + stem_ang + rot
    sx, sy = cx + math.cos(sa) * ra * .93, cy + math.sin(sa) * ra * .93
    keep = True
    for (ang, d, rb, age, g) in bites:
        bx, by = cx + math.cos(ang) * d, cy + math.sin(ang) * d
        if math.hypot(sx - bx, sy - by) < rb * g:
            keep = False
    if keep:
        canvas.drawLine(sx, sy, sx + math.cos(sa) * ra * .28 + ra * .05, sy + math.sin(sa) * ra * .28, skia.Paint(
            AntiAlias=True, StrokeWidth=ra * .08, StrokeCap=skia.Paint.kRound_Cap, Color=col(72, 48, 30)))
        canvas.drawOval(skia.Rect(sx - ra * .14, sy - ra * .06, sx + ra * .14, sy + ra * .06), blur_paint(ra * .03, Color=col(80, 14, 20, 140)))


# ------------------------------------------------------------ migas y gotas (físicas deterministas; quedan en el suelo)
def crumbs(canvas, t, mouth_fn, ground_y, xc, s):
    for bi, tb in enumerate(BITES_T):
        if t < tb:
            continue
        r = np.random.default_rng(900 + bi)
        mx, my = mouth_fn(tb)
        for k in range(9):
            vx = r.normal(0, 22) * s
            vy = -r.uniform(10, 50) * s
            sz = r.uniform(1.0, 2.2) * s
            gy = ground_y + r.uniform(-4, 30) * s
            g = 520 * s
            tt = t - tb
            # tiempo de caída
            disc = vy * vy + 2 * g * (gy - my)
            tl = (-vy + math.sqrt(max(disc, 0))) / g
            if tt < tl:
                x, y = mx + vx * tt, my + vy * tt + 0.5 * g * tt * tt
            else:
                x, y = mx + vx * tl, gy
                # pequeño rebote
                b = tt - tl
                y -= max(0.0, 6 * s * math.sin(min(b / 0.18, 1) * math.pi)) if b < 0.18 else 0
            cc = col(246, 232, 190) if k % 3 else col(226, 70, 56)
            canvas.drawOval(skia.Rect(x - sz * .5, y + sz * .2, x + sz * 1.3, y + sz * .8), blur_paint(1.0, Color=col(10, 8, 4, 100)))
            canvas.drawCircle(x, y, sz, skia.Paint(AntiAlias=True, Color=cc))
        for k in range(2):                    # gotitas de jugo
            vx = r.normal(0, 8) * s
            tt = t - tb
            g = 420 * s
            gy = ground_y + r.uniform(2, 20) * s
            tl = math.sqrt(max(2 * (gy - my) / g, 0.01))
            if tt < tl:
                canvas.drawOval(skia.Rect(mx + vx * tt - 1.5 * s, my + 0.5 * g * tt * tt - 2.5 * s, mx + vx * tt + 1.5 * s, my + 0.5 * g * tt * tt + 2.5 * s),
                                skia.Paint(AntiAlias=True, Color=col(255, 242, 200, 190)))
            else:
                xx = mx + vx * tl
                canvas.drawOval(skia.Rect(xx - 3.2 * s, gy - 1 * s, xx + 3.2 * s, gy + 1.6 * s), blur_paint(0.8, Color=col(40, 28, 12, 90)))


# ------------------------------------------------------------ render principal
def foot_cycle(ph, off, m, rng, lift_h):
    p = (ph + off) % 1.0
    if p < 0.6:
        oy = lerp(rng[1], rng[0], p / 0.6); lift = 0.0
    else:
        q = (p - 0.6) / 0.4
        oy = lerp(rng[0], rng[1], q * q * (3 - 2 * q)); lift = lift_h * math.sin(math.pi * q)
    neutral = (rng[0] + rng[1]) / 2
    return lerp(neutral, oy, m), lift * m


def apple_ground(st_final):
    return None


FINAL = None


def final_state():
    global FINAL
    if FINAL is None:
        FINAL = state(10.0)
    return FINAL


def render(canvas, t):
    st = state(t)
    s, gy, x0, ph, m, up = st['s'], st['gy'], st['x'], st['ph'], st['m'], st['up']
    F = final_state()
    sF = F['s']
    ra = 36 * sF
    wx = float(wind_x(x0, t))
    wind = (wx * 0.45, 0)
    sway = 3.6 * s * math.sin(2 * math.pi * ph) * m
    bob = 2.6 * s * abs(math.sin(2 * math.pi * ph)) * m
    roll = 0.05 * math.sin(2 * math.pi * ph) * m
    x = x0 + sway

    # --- manzana en el suelo (posición fija, delante del lugar donde se sienta el ratón)
    ax_g = F['x']
    ay_g = F['gy'] + 20 * sF - ra * 0.82
    # --- postura
    by = lerp(-60, -72, up)
    ry = lerp(46, 62, up)
    rxs = lerp(48, 44, up) / 46
    head_c_local = (0.0, lerp(by - 36, by - ry - 18, up))
    nod = st['nod'] * 10 + 3 * math.sin(2 * math.pi * ph * 2) * m + 2.0 * math.sin(t * 2.3) * (1 - m)
    sniff = (smooth(t, 1.9, 2.1) * (1 - smooth(t, 2.6, 2.8)) + smooth(t, 3.7, 3.9) * (1 - smooth(t, 4.4, 4.6))) * 6 * math.sin(t * 22)
    P = lambda lx, ly: np.array([x + lx * s, gy + ly * s + 0.0])
    # sombra
    canvas.drawOval(skia.Rect(x0 - 70 * s, gy - 10 * s, x0 + 78 * s, gy + 16 * s), blur_paint(9 * s, Color=col(8, 8, 2, 150)))
    canvas.drawOval(skia.Rect(x0 - 40 * s, gy - 4 * s, x0 + 44 * s, gy + 9 * s), blur_paint(4 * s, Color=col(6, 6, 2, 150)))
    canvas.save()
    canvas.translate(x, gy)
    canvas.rotate(math.degrees(roll))
    canvas.translate(-x, -gy)

    # --- cola larga (detrás), se ve a un costado
    tail_root = P(14, by + 40)
    pts = [tail_root]
    for i in range(1, 15):
        f = i / 14
        a = 0.35 + 1.7 * f + 0.28 * math.sin(2 * math.pi * 0.7 * t - f * 3.0 + ph) + 0.15 * wx * f
        d = np.array([math.cos(a), math.sin(a)]) * 11 * s * (1.0 if f < .9 else .8)
        nxt = pts[-1] + d
        nxt[1] = min(nxt[1], gy + 4)
        pts.append(nxt)
    pts = np.array(pts)
    tp = skia.Path()
    tp.moveTo(*pts[0])
    for p_ in pts[1:]:
        tp.lineTo(*p_)
    canvas.drawPath(tp, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=5.8 * s, StrokeCap=skia.Paint.kRound_Cap, Color=col(120, 82, 66)))
    canvas.drawPath(tp, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=4.0 * s, StrokeCap=skia.Paint.kRound_Cap, Color=col(206, 156, 136)))
    canvas.drawPath(tp, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.2 * s, Color=col(255, 226, 210, 160)))

    # --- patas traseras (muslo peludo + pantorrilla + pie grande con dedos)
    for side, idx in ((-1, 0), (1, 1)):
        off = 0.0 if side < 0 else 0.5            # diagonal con las delanteras
        oy, lift = foot_cycle(ph, off + 0.25, m, (-8, 10), 13)
        fx = side * lerp(36, 48, up)
        fy_walk = oy * 0.6 - lift - 4
        fy_sit = -7
        fy = lerp(fy_walk, fy_sit, up)
        foot = P(fx, fy + bob / s * 0.0)
        hip = P(side * 32, by + 30)
        knee, foot_s = two_bone(hip, foot + np.array([0, -4 * s]), 30 * s, 30 * s, -side)
        # entre pasos la pata trasera queda parcialmente detrás del cuerpo
        tube(canvas, hip, knee, 12.0 * s, 9.0 * s, col(214, 168, 108), col(180, 134, 82), col(128, 90, 54))
        LEG[idx][0].render(canvas, hip, knee, s, wind, (0, 0), t, brightness=0.95)
        tube(canvas, knee, foot_s, 7.2 * s, 5.2 * s, col(238, 208, 160), col(210, 176, 128), col(164, 128, 90))
        LEG[idx][1].render(canvas, knee, foot_s, s, wind, (0, 0), t, brightness=1.0)
        toe_paw(canvas, foot_s + np.array([side * 2 * s, 5 * s]), s, side * (-0.28), 12.5, 15.5, 5, shade=0.96 if side > 0 else 0.9)

    # --- cuerpo
    bc = P(0, by - bob / s)
    A_b, B_b = P(0, by - ry - bob / s), P(0, by + ry - bob / s)
    BODY.fill(canvas, A_b, B_b, s * rxs, col(176, 128, 74), col(88, 58, 34), 0.86)
    BODY.render(canvas, A_b, B_b, s * rxs, wind, (0, 0), t, brightness=0.97)
    A_v, B_v = P(0, by - 0.50 * ry - bob / s), P(0, by + 0.96 * ry - bob / s)
    BELLY.fill(canvas, A_v, B_v, s * rxs, col(236, 224, 196), col(168, 146, 116), 0.86)
    BELLY.render(canvas, A_v, B_v, s * rxs, wind, (0, 0), t, brightness=0.96)

    # --- cabeza
    look = st['look']
    hx = head_c_local[0] + 5 * math.sin(2 * math.pi * ph) * m * 0.0 + 8 * look * 0.0
    hy = head_c_local[1] + (nod + sniff) * 0.0
    hc = P(hx, hy - bob / s * 1.2) + np.array([0.0, (nod + sniff) * s])
    tilt = 0.07 * math.sin(2 * math.pi * ph) * m + 0.12 * look * math.sin(t * 3) * 0.0 + 0.10 * look
    hc += np.array([-6 * s * look + st['bsw'] * 9 * s, 0])
    tilt += st['bsw'] * 0.08
    # orejas (detrás de la cabeza)
    tw = 0.10 * math.sin(t * 5.1) * (1 if m < 0.5 else 0.3) + 0.12 * smooth(t, 3.4, 3.7) * math.sin(t * 20) * (1 - smooth(t, 3.9, 4.2))
    ear(canvas, hc + np.array([-33 * s, -31 * s]), s, -0.42, tw, far=False)
    ear(canvas, hc + np.array([33 * s, -31 * s]), s, 0.42, -tw, far=True)
    A_h, B_h = hc + np.array([0, 33 * s]), hc + np.array([0, -37 * s])
    HEAD.fill(canvas, A_h, B_h, s, col(214, 170, 108), col(130, 90, 52), 0.9)
    HEAD.render(canvas, A_h, B_h, s, wind, (0, 0), t, brightness=1.0)
    A_m, B_m = hc + np.array([0, 31 * s]), hc + np.array([0, 2 * s])
    MUZZLE.fill(canvas, A_m, B_m, s, col(240, 228, 204), col(190, 170, 140), 0.88)
    MUZZLE.render(canvas, A_m, B_m, s, wind, (0, 0), t, brightness=1.0)
    # mejillas llenas al masticar
    ch = st['chew']
    if ch > 0.02:
        for sd in (-1, 1):
            canvas.drawOval(skia.Rect(hc[0] + sd * 24 * s - 11 * s * (1 + ch), hc[1] + 6 * s, hc[0] + sd * 24 * s + 11 * s * (1 + ch), hc[1] + 28 * s + 4 * s * ch),
                            blur_paint(5 * s, Color=col(238, 214, 168, int(120 * ch))))
    # ojos: grandes, negros, húmedos (doble brillo)
    blink = 1 - 0.95 * (math.exp(-((t - 2.9) / 0.05) ** 2) + math.exp(-((t - 5.1) / 0.05) ** 2) + math.exp(-((t - 8.0) / 0.05) ** 2) + math.exp(-((t - 9.7) / 0.05) ** 2))
    for sd in (-1, 1):
        ec = hc + np.array([sd * 16 * s, -6 * s])
        er = 8.4 * s
        canvas.drawOval(skia.Rect(ec[0] - er * 1.5, ec[1] - er * 1.4, ec[0] + er * 1.5, ec[1] + er * 1.5), blur_paint(2.6 * s, Color=col(54, 32, 18, 170)))
        ep = skia.Paint(AntiAlias=True)
        ep.setShader(skia.GradientShader.MakeRadial((ec[0] - er * .3, ec[1] - er * .4), er * 1.5, [col(70, 52, 44), col(8, 6, 8)], [0, 1]))
        canvas.drawOval(skia.Rect(ec[0] - er, ec[1] - er * blink, ec[0] + er, ec[1] + er * blink), ep)
        if blink > .4:
            canvas.drawCircle(ec[0] - er * .38, ec[1] - er * .42, er * .36, skia.Paint(AntiAlias=True, Color=col(255, 255, 255, 245)))
            canvas.drawCircle(ec[0] + er * .38, ec[1] + er * .40, er * .17, skia.Paint(AntiAlias=True, Color=col(200, 222, 255, 170)))
            canvas.drawArc(skia.Rect(ec[0] - er, ec[1] - er, ec[0] + er, ec[1] + er), 20, 140, False, skia.Paint(
                AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=er * .12, Color=col(140, 120, 120, 90)))
        canvas.drawArc(skia.Rect(ec[0] - er * 1.12, ec[1] - er * 1.12, ec[0] + er * 1.12, ec[1] + er * 1.12), 200, 140, False, skia.Paint(
            AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=er * .22, Color=col(34, 20, 12, 190)))
    # nariz rosada brillante, boca
    nc = hc + np.array([0, 15 * s + 2 * s * math.sin(t * 20) * (1 if sniff != 0 else 0)])
    npaint = skia.Paint(AntiAlias=True)
    npaint.setShader(skia.GradientShader.MakeRadial((nc[0] - 2 * s, nc[1] - 2.5 * s), 9 * s, [col(255, 196, 192), col(206, 116, 118), col(150, 78, 86)], [0, .6, 1]))
    canvas.drawOval(skia.Rect(nc[0] - 6.5 * s, nc[1] - 4.5 * s, nc[0] + 6.5 * s, nc[1] + 4.5 * s), npaint)
    canvas.drawCircle(nc[0] - 2.2 * s, nc[1] - 2.0 * s, 1.5 * s, skia.Paint(AntiAlias=True, Color=col(255, 255, 255, 220)))
    mp = skia.Path()
    mp.moveTo(nc[0], nc[1] + 4.5 * s); mp.lineTo(nc[0], nc[1] + 9 * s)
    jaw = 1.5 * s * math.sin(2 * math.pi * 6 * t) * (ch > 0.05)
    mp.moveTo(nc[0] - 9 * s, nc[1] + 8 * s + jaw); mp.quadTo(nc[0] - 4 * s, nc[1] + 13 * s, nc[0], nc[1] + 9 * s)
    mp.quadTo(nc[0] + 4 * s, nc[1] + 13 * s, nc[0] + 9 * s, nc[1] + 8 * s + jaw)
    canvas.drawPath(mp, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.3 * s, Color=col(86, 52, 44, 210)))
    # bigotes
    wp = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=max(0.8, 1.0 * s), Color=col(250, 246, 236, 170))
    for sd in (-1, 1):
        for i in range(6):
            a = (i - 2.5) * 0.17 + 0.05
            base = nc + np.array([sd * 9 * s, 4 * s + (i - 2.5) * 1.2 * s])
            tip = base + np.array([sd * math.cos(a) * 46 * s, math.sin(a) * 46 * s + 6 * s]) + np.array([wx * 12 * s, 0])
            mid = base + np.array([sd * math.cos(a) * 24 * s, math.sin(a) * 24 * s - 1 * s])
            wpth = skia.Path(); wpth.moveTo(*base); wpth.quadTo(*mid, *tip)
            canvas.drawPath(wpth, wp)

    # --- manzana (sobre el suelo / en las manos)
    pick = st['pick']
    holdy = hc[1] + 34 * s + 0.92 * ra
    held = np.array([x0, holdy])
    ground_ap = np.array([ax_g, ay_g])
    e = pick
    apos = ground_ap * (1 - e) + held * e - np.array([0, 40 * s * math.sin(math.pi * e)])
    rot = st['rot']
    # el tamaño de la manzana es constante (en el suelo ya tiene su tamaño final); se aleja de cámara no, está al frente
    ra_now = 36 * sF
    hold = st['hold']

    def draw_arms():
        for side, idx in ((-1, 0), (1, 1)):
            oy, lift = foot_cycle(ph, 0.0 if side < 0 else 0.5, m, (-8, 14), 14)
            fx = side * 24
            fy = oy * 0.6 - lift
            walk_t = P(fx, fy)
            hand_t = np.array([apos[0] + side * ra_now * 0.93, apos[1] + ra_now * 0.12])
            tgt = walk_t * (1 - hold) + hand_t * hold
            sh = P(side * 27, by + 10 - bob / s)
            elbow, hand = two_bone(sh, tgt, 28 * s, 30 * s, side * 1)
            tube(canvas, sh, elbow, 8.0 * s, 6.6 * s, col(236, 208, 160), col(214, 180, 128), col(168, 130, 90))
            ARM[idx][0].render(canvas, sh, elbow, s, wind, (0, 0), t, brightness=1.0)
            tube(canvas, elbow, hand, 6.6 * s, 5.4 * s, col(240, 216, 172), col(220, 190, 142), col(176, 140, 100))
            ARM[idx][1].render(canvas, elbow, hand, s, wind, (0, 0), t, brightness=1.02)
            ang = side * (-0.35) * (1 - hold) + hold * (side * 1.05)
            toe_paw(canvas, hand + np.array([0, 3 * s]), s, ang if hold > 0.5 else side * -0.2, 8.6, 9.8, 4, claws=hold < 0.5 or True, shade=1.0)

    if hold < 0.5:
        draw_arms()
    if st['nbites'] >= 0:
        canvas.save()
        canvas.translate(*apos)
        canvas.rotate(math.degrees(rot))
        canvas.translate(-apos[0], -apos[1])
        if e < 0.02:
            canvas.drawOval(skia.Rect(apos[0] - ra_now * 1.0, apos[1] + ra_now * .72, apos[0] + ra_now * 1.15, apos[1] + ra_now * 1.0),
                            blur_paint(5, Color=col(8, 6, 2, 160)))
        draw_apple(canvas, apos, ra_now, 0.0, t)
        canvas.restore()

    if hold >= 0.5:
        draw_arms()
    canvas.restore()

    mouth = lambda tt: (x0, hc[1] + 26 * s)
    crumbs(canvas, t, lambda tt: (x0 + 2 * s, state(tt)['gy'] * 0 + hc[1] + 30 * s), F['gy'], x0, sF)
    return dict(head=hc, apple=apos, gy=gy, s=s)
