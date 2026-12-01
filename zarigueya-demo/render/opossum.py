"""Zarigüeya (Didelphis virginiana): rig 2.5D + pelaje de hebras + cola prensil + guion de 10 s."""
import math
import numpy as np
import skia
from common import *
from fur import FurRegion, two_bone

S = 1.12                      # escala del animal
X_START = 470.0               # x en pantalla al inicio
CAM_K = 0.70                  # la cámara sigue al animal con este factor (parallax)

# ---------------------------------------------------------------- cinemática precalculada
_dt = 1 / 600
_T = np.arange(-1, 11, _dt)


def _speed(t):
    v = 98 * smooth(t, -0.5, 0.4) * (1 - smooth(t, 2.6, 3.45))
    return v


_V = _speed(_T)
_XW = np.cumsum(_V) * _dt            # distancia recorrida
_PH = np.cumsum(_V / 98.0 * 1.05) * _dt   # fase de marcha (ciclos)


def travelled(t): return float(np.interp(t, _T, _XW))
def gait_phase(t): return float(np.interp(t, _T, _PH))
def speed(t): return float(np.interp(t, _T, _V))


def sx_at(t):                 # x en pantalla del animal
    return X_START + (1 - CAM_K) * travelled(t)


def cam_at(t):                # desplazamiento de cámara
    return CAM_K * travelled(t)


FRUIT_REACH = 200.0
_final_sx = X_START + (1 - CAM_K) * travelled(10.0)
FRUIT_SCREEN_X = _final_sx + FRUIT_REACH * S + 4        # donde termina la fruta (pantalla, cámara final)
FRUIT_WORLD_X = FRUIT_SCREEN_X + cam_at(10.0)


# ---------------------------------------------------------------- perfiles
def prof_torso(t):
    t = np.asarray(t, float)
    x = np.clip(1 - (2 * t - 1) ** 2, 0.015, 1)
    return 64 * x ** 0.5 * (1.04 - 0.10 * t) + 3


def prof_head(t):                 # t=0 hocico, t=1 nuca
    t = np.asarray(t, float)
    return 3.6 + 29 * t ** 0.85 - 6 * t ** 4


def prof_up(t): return 17.5 - 5.5 * np.asarray(t, float)
def prof_lo(t): return 11.5 - 3.5 * np.asarray(t, float)


C_BODY = np.array([[22, 20, 20], [58, 55, 53], [112, 108, 101], [186, 180, 166], [238, 232, 218]], float)
C_FACE = np.array([[52, 47, 43], [118, 110, 100], [190, 182, 168], [232, 226, 212], [252, 248, 238]], float)
C_LEG = np.array([[20, 18, 18], [52, 48, 46], [96, 90, 84], [160, 150, 138], [210, 200, 186]], float)

TORSO = FurRegion(11, 15000, prof_torso, (24, 46), (1.2, 2.3), C_BODY, gk=0.9, curl=0.5, edge=0.32,
                  rest_down=(0, 1), outward=0.8)
HEAD = FurRegion(12, 5200, prof_head, (8, 17), (0.9, 1.7), C_FACE, gk=0.5, curl=0.25, edge=0.3,
                 rest_down=(0, 1), outward=0.6, flex=0.6)
LEGS = {k: (FurRegion(20 + i, 1100, prof_up, (12, 26), (1.0, 1.9), C_LEG, gk=0.2, edge=0.3, rest_down=(1, 0)),
            FurRegion(30 + i, 800, prof_lo, (8, 16), (0.9, 1.7), C_LEG, gk=0.2, edge=0.3, rest_down=(1, 0)))
        for i, k in enumerate(('far_f', 'far_h', 'near_f', 'near_h'))}
TORSO.set_rest((90, 0), (-104, 0))
HEAD.set_rest((200, 0), (80, 0))
for u_, l_ in LEGS.values():
    u_.set_rest((0, 0), (0, 40))
    l_.set_rest((0, 0), (0, 40))

PINK = (222, 156, 150)


# ---------------------------------------------------------------- guion
def pose(t):
    P = {}
    eat = smooth(t, 3.45, 4.25) * (1 - smooth(t, 8.05, 8.85))
    up = smooth(t, 8.2, 8.9)
    P['eat'], P['up'] = eat, up
    P['pick'] = smooth(t, 3.7, 4.3)
    ph = gait_phase(t)
    P['phase'] = ph
    P['m'] = float(np.clip(speed(t) / 60.0, 0, 1))
    P['sniff'] = smooth(t, 1.2, 1.9) * (1 - smooth(t, 3.7, 4.1))
    return P


def bites(t):
    """(angulo, tiempo) de mordiscos -> cuántos aplicados."""
    return [i for i, tb in enumerate((4.75, 5.55, 6.35, 7.15)) if t >= tb]


def draw_leg(canvas, hipP, footP, bend, scale, parts, wind, lag, tphase, bright):
    knee, foot = two_bone(hipP, footP, 54 * scale, 56 * scale, bend)
    up_, lo_ = parts
    up_.fill(canvas, hipP, knee, scale, col(56, 52, 50), col(36, 33, 32), 0.55)
    lo_.fill(canvas, knee, foot, scale, col(56, 52, 50), col(36, 33, 32), 0.55)
    up_.render(canvas, hipP, knee, scale, wind, lag, tphase, brightness=bright)
    lo_.render(canvas, knee, foot, scale, wind, lag, tphase, brightness=bright)
    return foot


def draw_paw(canvas, foot, scale, tilt=0.0, bright=1.0):
    canvas.save()
    canvas.translate(foot[0] + 8 * scale, foot[1] - 3 * scale)
    canvas.rotate(math.degrees(tilt))
    k = bright
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeLinear([(0, -8 * scale), (0, 8 * scale)],
                [col(*(np.array(PINK) * k + 20 * (k > .9))), col(*(np.array((170, 110, 108)) * k))]))
    canvas.drawOval(skia.Rect(-15 * scale, -6.5 * scale, 15 * scale, 6.5 * scale), p)
    for i in range(4):                      # dedos
        x = (4 + i * 4.2) * scale
        y = (-4.2 + i * 2.8) * scale
        canvas.drawOval(skia.Rect(x - 2.6 * scale, y - 2.4 * scale + 1, x + 2.6 * scale, y + 2.4 * scale + 4 * scale),
                        skia.Paint(AntiAlias=True, Color=col(*(np.array((236, 176, 170)) * k))))
    canvas.restore()


def draw_tail(canvas, root, t, ph, scale, e, up, wind):
    n = 16
    seg = 15.5 * scale
    base_ang = 2.55 + 0.35 * e - 0.25 * up
    pts = [np.array(root, float)]
    ang = base_ang
    gw = abs(wind) * 0.35
    for i in range(1, n + 1):
        f = i / n
        sway = (0.16 + 0.18 * gw) * math.sin(2 * math.pi * 0.8 * t - f * 3.2 + ph * 0.5) * f
        ang_i = base_ang + (1.25 + 0.6 * e) * f ** 1.5 + sway + 0.5 * gw * f * f
        d = np.array([math.cos(ang_i), math.sin(ang_i)])
        nxt = pts[-1] + d * seg
        nxt[1] = min(nxt[1], GROUND_Y + 6)
        pts.append(nxt)
    pts = np.array(pts)
    # grosor
    w = np.linspace(14.5, 3.2, n + 1) * scale
    tang = np.gradient(pts, axis=0)
    tang /= np.linalg.norm(tang, axis=1)[:, None] + 1e-9
    nv = np.stack([-tang[:, 1], tang[:, 0]], 1)
    top = pts + nv * w[:, None]
    bot = pts - nv * w[:, None]
    path = skia.Path()
    path.moveTo(*top[0])
    for p in top[1:]:
        path.lineTo(*p)
    for p in bot[::-1]:
        path.lineTo(*p)
    path.close()
    y0, y1 = pts[:, 1].min() - 12, pts[:, 1].max() + 12
    paint = skia.Paint(AntiAlias=True)
    paint.setShader(skia.GradientShader.MakeLinear([(0, y0), (0, y1)], [col(232, 176, 170), col(122, 78, 78)]))
    canvas.drawPath(path, paint)
    # base peluda oscura y anillos de escamas
    for i in range(1, n):
        a, b = pts[i] + nv[i] * w[i], pts[i] - nv[i] * w[i]
        shade = 70 if i < 5 else 95
        canvas.drawLine(a[0], a[1], b[0], b[1], skia.Paint(AntiAlias=True, StrokeWidth=1.0,
                        Color=col(110, 66, 66, shade + 40)))
    # brillo especular a lo largo
    hl = skia.Path()
    for i in range(2, n):
        q = pts[i] + nv[i] * w[i] * -0.45
        (hl.moveTo if i == 2 else hl.lineTo)(*q)
    canvas.drawPath(hl, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.6,
                                   Color=col(255, 226, 216, 150)))
    # base oscura y peluda que se funde con el cuerpo
    gp = skia.Paint(AntiAlias=True)
    gp.setShader(skia.GradientShader.MakeLinear([tuple(pts[0]), tuple(pts[5])], [col(46, 42, 40, 255), col(46, 42, 40, 0)]))
    canvas.drawPath(path, gp)
    return pts


def draw_ear(canvas, c, ang, scale, far=False, twitch=0.0):
    canvas.save()
    canvas.translate(*c)
    canvas.rotate(math.degrees(ang + twitch))
    k = 0.72 if far else 1.0
    rx, ry = 13.5 * scale, 17 * scale
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial((-3 * scale, -5 * scale), 26 * scale,
                [col(*(np.array((78, 72, 72)) * k)), col(*(np.array((26, 22, 24)) * k))]))
    canvas.drawOval(skia.Rect(-rx, -ry, rx, ry), p)
    canvas.drawOval(skia.Rect(-rx * .62, -ry * .6, rx * .62, ry * .7),
                    skia.Paint(AntiAlias=True, Color=col(*(np.array((140, 96, 100)) * k), 170)))
    canvas.drawOval(skia.Rect(-rx, -ry, rx, ry), skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style,
                    StrokeWidth=1.3, Color=col(*(np.array((200, 160, 150)) * k), 120)))
    canvas.restore()


def draw_whiskers(canvas, nose, u, up, scale, wind, lag, t):
    paint = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.0, Color=col(246, 242, 232, 200))
    root = nose - u * 16 * scale + up * 2 * scale
    for i in range(8):
        a = (i - 3.5) * 0.17
        d = rot(u, a)
        sw = 0.25 * math.sin(t * 3 + i)
        tip = root + d * (74 - abs(i - 3.5) * 5) * scale + np.array([wind * 24, 0]) - np.array(lag) * 3
        mid = root + d * 38 * scale + np.array([wind * 8, 8 * (i - 3.5) * 0.4])
        p = skia.Path()
        p.moveTo(*root)
        p.quadTo(*(mid + np.array([0, 5 * scale])), *(tip + np.array([0, 9 * scale + 3 * sw])))
        canvas.drawPath(p, paint)


def draw_fruit(canvas, c, scale, nbites, t):
    r = 26 * scale
    circle = skia.Path.Circle(c[0], c[1], r)
    big, small = skia.Path(), skia.Path()
    for i in range(nbites):
        a = -0.4 + i * 1.55
        rb = r * (0.40 + 0.03 * i)
        px, py = c[0] + math.cos(a) * r * 0.98, c[1] + math.sin(a) * r * 0.98
        big.addCircle(px, py, rb)
        small.addCircle(px, py, rb * 0.78)
    silhouette = skia.Op(circle, small, skia.PathOp.kDifference_PathOp) if nbites else circle
    skin = skia.Op(circle, big, skia.PathOp.kDifference_PathOp) if nbites else circle
    if silhouette.isEmpty():
        return
    canvas.drawPath(silhouette, blur_paint(0, Color=col(255, 242, 200)))
    if nbites:
        flesh = skia.Paint(AntiAlias=True)
        flesh.setShader(skia.GradientShader.MakeRadial((c[0] - 6 * scale, c[1] - 7 * scale), r * 1.4,
                        [col(255, 246, 214), col(214, 180, 108)]))
        canvas.drawPath(silhouette, flesh)
    q = skia.Paint(AntiAlias=True)
    q.setShader(skia.GradientShader.MakeRadial((c[0] - 8 * scale, c[1] - 9 * scale), r * 1.5,
                [col(244, 104, 66), col(190, 42, 36), col(110, 16, 26)], [0, .55, 1]))
    canvas.drawPath(skin, q)
    canvas.save(); canvas.clipPath(skin, doAntiAlias=True)
    canvas.drawOval(skia.Rect(c[0] - 15 * scale, c[1] - 17 * scale, c[0] - 3 * scale, c[1] - 8 * scale),
                    skia.Paint(AntiAlias=True, Color=col(255, 255, 255, 120)))
    for k in range(7):                       # vetas de la cáscara
        xk = c[0] + (k - 3) * 6 * scale
        canvas.drawLine(xk, c[1] - r, xk + (k - 3) * 2, c[1] + r, skia.Paint(AntiAlias=True, StrokeWidth=1.0, Color=col(255, 190, 120, 40)))
    canvas.restore()
    canvas.drawLine(c[0], c[1] - r * .92, c[0] + 3, c[1] - r - 8 * scale,
                    skia.Paint(AntiAlias=True, StrokeWidth=2.4, Color=col(70, 48, 30)))


def fruit_ground(t):
    sxf = FRUIT_WORLD_X - cam_at(t)
    return np.array([sxf, GROUND_Y + 5 - 4])


def render(canvas, t):
    """Dibuja la zarigüeya completa en el instante t (coordenadas de diseño)."""
    P = pose(t)
    e, up, m, ph = P['eat'], P['up'], P['m'], P['phase']
    s = S
    sx = sx_at(t)
    wx = float(wind_x(sx, t))
    wind = (wx * 1.0, -0.12 * abs(wx))
    dtl = 0.07
    lag = np.array([(sx_at(t) - sx_at(t - dtl)), 0.0]) * 0.55
    tphase = t

    # sombra
    soft_ellipse(canvas, sx + 12, GROUND_Y + 7, 165 * s, 17 * s, col(10, 14, 8, 140), 9)

    # --- pose del torso (pivote en la cadera trasera)
    pitch = -0.50 * e + 0.035 * math.sin(2 * math.pi * 2 * ph) * m - 0.07 * up
    bob = 3.2 * math.sin(2 * math.pi * 2 * ph + 0.6) * m * s + 1.5 * math.sin(t * 2.1) * (1 - m)
    breathe = 1.0 + 0.012 * math.sin(2 * math.pi * 0.9 * t * (1 + 2 * e))
    hip_local = np.array([-72.0, 36.0])
    hipfix = np.array([sx - 72 * s, GROUND_Y - (82 - 26 * e) * s + bob])
    root = hipfix - rot(hip_local * s, pitch)
    T = lambda p: root + rot(np.array(p, float) * s, pitch)

    shoulder, hip = T((62, 34)), T(hip_local)
    shoulder_far, hip_far = T((54, 33)), T((-82, 35))

    # --- cabeza (aim hacia la fruta mientras come)
    neck = T((82, -12))
    walk_ang = 0.22 + 0.10 * P['sniff'] + 0.06 * math.sin(2 * math.pi * 6.2 * t) * P['sniff'] \
        + 0.05 * math.sin(2 * math.pi * 2 * ph + 1) * m
    tgt = T((136, 56))
    aim = math.atan2(*(tgt - neck)[::-1])
    eat_ang = aim + 0.05 * math.sin(2 * math.pi * 3.6 * t) * (e > 0.5)
    ang = lerp(walk_ang, eat_ang, e)
    ang = lerp(ang, -0.68 + 0.06 * math.sin(2 * math.pi * 2.4 * t) + 0.05 * math.sin(2 * math.pi * 7 * t), up)
    L_head = 118 * s
    u = np.array([math.cos(ang), math.sin(ang)])
    upv = np.array([u[1], -u[0]])
    nose = neck + u * (L_head - 12 * s)
    headB = neck - u * 12 * s

    # --- fruta
    held = nose + u * 14 * s + np.array([6 * s, 22 * s])
    fg = fruit_ground(t)
    pk = P['pick']
    fpos = fg * (1 - pk) + held * pk
    fpos = fpos - np.array([0, 34 * math.sin(math.pi * pk)])
    fallen = t > 8.1
    if fallen:                                    # el corazón cae al suelo
        k = smooth(t, 8.1, 8.55)
        fpos = held * (1 - k) + (np.array([held[0] + 22, GROUND_Y - 6])) * k
    fruit_visible = t < 8.1 + 0.001 or True
    nb = len(bites(t))

    # ---- patas (objetivos de los pies)
    stride = 62.0
    def walk_foot(hip_x_unrot, off_ph, k):
        p = (ph + off_ph) % 1.0
        if p < 0.6:
            off = stride * (0.5 - p / 0.6); lift = 0.0
        else:
            q = (p - 0.6) / 0.4
            qs = q * q * (3 - 2 * q)
            off = -stride / 2 + stride * qs
            lift = 23 * math.sin(math.pi * q)
        return np.array([hip_x_unrot + off * m * s * 0.5 + 8 * s, GROUND_Y - lift * m * s])
    walk_root_x = sx
    fnear = walk_foot(walk_root_x + 62 * s, 0.0, 0)
    ffar = walk_foot(walk_root_x + 54 * s, 0.5, 0)
    hnear = walk_foot(walk_root_x - 72 * s, 0.5, 0)
    hfar = walk_foot(walk_root_x - 82 * s, 0.0, 0)
    # comiendo: patas traseras planas, delanteras sujetan la fruta
    hnear = hnear * (1 - e) + np.array([hipfix[0] + 22 * s, GROUND_Y]) * e
    hfar = hfar * (1 - e) + np.array([hipfix[0] + 4 * s, GROUND_Y]) * e
    fnear = fnear * (1 - e) + (held + np.array([-6, 9]) * s) * e
    ffar = ffar * (1 - e) + (held + np.array([-12, 2]) * s) * e

    # ---- dibujo en orden de profundidad
    tail_root = T((-100, 2))
    tail_pts = draw_tail(canvas, tail_root, t, ph, s, e, up, wx)

    draw_leg(canvas, shoulder_far, ffar, -1, s, LEGS['far_f'], wind, lag, tphase, 0.62)
    f_h_far = draw_leg(canvas, hip_far, hfar, +1, s, LEGS['far_h'], wind, lag, tphase, 0.62)
    draw_paw(canvas, hfar, s, bright=0.62)

    # torso
    A_t, B_t = T((92, -2)), T((-106, 4))
    TORSO.fill(canvas, A_t, B_t, s * breathe, col(122, 116, 108), col(52, 48, 46), 0.9)
    TORSO.render(canvas, A_t, B_t, s * breathe, wind, lag, tphase, brightness=0.84)

    draw_leg(canvas, hip, hnear, +1, s, LEGS['near_h'], wind, lag, tphase, 0.95)
    draw_paw(canvas, hnear, s)

    # orejas lejana + cabeza
    ear_c = neck + upv * 25 * s - u * 4 * s
    draw_ear(canvas, ear_c + np.array([-9, 2]) * s, ang - 0.2, s, far=True,
             twitch=0.12 * math.sin(t * 5.3) * 0.5 + 0.35 * up)
    eye = nose - u * (0.60 * L_head) + upv * 8 * s
    def tint2(base):
        d = np.linalg.norm(base - eye, axis=1)
        mask = np.clip(1 - (d - 5 * s) / (14 * s), 0, 1) ** 1.2 * 0.95
        dn = np.linalg.norm(base - nose, axis=1)
        pm = np.clip(1 - dn / (13 * s), 0, 1)
        m_ = np.maximum(mask, pm)
        cols = np.where((pm > mask)[:, None], np.array([214.0, 140, 138])[None, :], np.array([40.0, 36, 36])[None, :])
        return m_, cols
    # tint con color por hebra
    def tint_wrap(base):
        m_, cols = tint2(base)
        return m_, cols
    HEAD.fill(canvas, nose, headB, s, col(214, 208, 192), col(128, 120, 108), 0.88)
    _render_head(canvas, nose, headB, s, wind, lag, tphase, tint_wrap)
    # boca
    mouth = skia.Path()
    mouth.moveTo(*(nose - u * 3 * s + upv * -4 * s))
    mouth.quadTo(*(nose - u * 26 * s + upv * -9 * s), *(nose - u * 48 * s + upv * -7 * s + np.array([0, 2 * math.sin(t * 22 * (e > .5))])))
    canvas.drawPath(mouth, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.4, Color=col(70, 54, 50, 190)))
    # nariz brillante
    nr = skia.Rect(nose[0] - 6.5 * s, nose[1] - 5.5 * s, nose[0] + 5.5 * s, nose[1] + 5.5 * s)
    npaint = skia.Paint(AntiAlias=True)
    npaint.setShader(skia.GradientShader.MakeRadial((nose[0] - 2 * s, nose[1] - 3 * s), 10 * s,
                     [col(255, 190, 186), col(190, 104, 108)]))
    canvas.drawOval(nr, npaint)
    canvas.drawCircle(nose[0] - 2.2 * s, nose[1] - 2.6 * s, 1.6 * s, skia.Paint(AntiAlias=True, Color=col(255, 255, 255, 220)))
    canvas.drawCircle(nose[0] + 1.5 * s, nose[1] + 0.5 * s, 1.2 * s, skia.Paint(AntiAlias=True, Color=col(70, 30, 36)))
    # ojito: pequeño, negro, húmedo
    blink = 1.0 - 0.9 * float(np.exp(-((t - 2.35) / 0.05) ** 2) + np.exp(-((t - 6.9) / 0.05) ** 2) + np.exp(-((t - 9.2) / 0.05) ** 2))
    ew, eh = 5.4 * s, 5.4 * s * blink
    canvas.drawOval(skia.Rect(eye[0] - ew - 1.6, eye[1] - eh - 1.6, eye[0] + ew + 1.6, eye[1] + eh + 1.6),
                    skia.Paint(AntiAlias=True, Color=col(24, 20, 20, 150)))
    ep = skia.Paint(AntiAlias=True)
    ep.setShader(skia.GradientShader.MakeRadial((eye[0] - 1.5 * s, eye[1] - 2 * s), 8 * s,
                 [col(66, 52, 48), col(6, 4, 6)]))
    canvas.drawOval(skia.Rect(eye[0] - ew, eye[1] - eh, eye[0] + ew, eye[1] + eh), ep)
    if blink > 0.5:
        canvas.drawCircle(eye[0] - 1.8 * s, eye[1] - 2.0 * s, 1.7 * s, skia.Paint(AntiAlias=True, Color=col(255, 255, 255, 235)))
        canvas.drawCircle(eye[0] + 1.6 * s, eye[1] + 1.7 * s, 0.8 * s, skia.Paint(AntiAlias=True, Color=col(200, 220, 255, 150)))
    # oreja cercana
    draw_ear(canvas, ear_c + np.array([4, 0]) * s, ang - 0.12, s, twitch=0.14 * math.sin(t * 6.1 + 1) * 0.5 + 0.3 * up)

    # fruta + patas delanteras
    if nb < 5:
        draw_fruit(canvas, fpos, s, nb if t < 8.1 else 4, t)
    draw_leg(canvas, shoulder, fnear, -1, s, LEGS['near_f'], wind, lag, tphase, 1.0)
    draw_paw(canvas, fnear, s * (1 - 0.35 * e), tilt=-0.5 * e)
    draw_paw(canvas, ffar, s * (1 - 0.35 * e), tilt=-0.4 * e, bright=0.8)
    draw_whiskers(canvas, nose, u, upv, s, wx, lag, t)

    return dict(nose=nose, eye=eye, root=root, tail=tail_pts, sx=sx, held=held, fpos=fpos)


def _render_head(canvas, nose, headB, s, wind, lag, tphase, tint):
    base = HEAD.render(canvas, nose, headB, s, wind, lag, tphase, tint=tint)
    return base
