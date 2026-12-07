"""Sprites pintados por código con volumen: autos y personajes (vista lateral), con luz de color.
Se dibujan con skia directamente sobre el lienzo; el sombreado sale de degradés lineales/radiales
orientados a la luz (clave cálida + contraluz de color), no de rellenos planos."""
from __future__ import annotations
import numpy as np, skia, math
from .util import hex2rgb

def C(rgb, a=1.0):
    r, g, b = [float(x) for x in rgb[:3]]; return skia.Color4f(min(max(r, 0), 1), min(max(g, 0), 1), min(max(b, 0), 1), a)

def paint(color=None, shader=None, style=skia.Paint.kFill_Style, width=0, blur=0.0, a=1.0, blend=None):
    p = skia.Paint(AntiAlias=True, Style=style, StrokeWidth=width, StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join)
    if shader is not None: p.setShader(shader)
    elif color is not None: p.setColor4f(C(color, a))
    if blur > 0: p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    if blend is not None: p.setBlendMode(blend)
    return p

def lin(x0, y0, x1, y1, stops):
    cols = [C(c).toColor() for _, c in stops]; pos = [p for p, _ in stops]
    return skia.GradientShader.MakeLinear([(x0, y0), (x1, y1)], cols, pos)

def rad(cx, cy, r, stops):
    cols = [C(c).toColor() for _, c in stops]; pos = [p for p, _ in stops]
    return skia.GradientShader.MakeRadial((cx, cy), r, cols, pos)

def P(pts, closed=True):
    p = skia.Path(); p.moveTo(*pts[0])
    for q in pts[1:]: p.lineTo(*q)
    if closed: p.close()
    return p

def S(pts, closed=True):
    """Spline suave (Catmull-Rom) por puntos."""
    pts = [tuple(map(float, q)) for q in pts]; n = len(pts); p = skia.Path(); p.moveTo(*pts[0])
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = pts[(i - 1) % n] if (closed or i > 0) else pts[i]; p1 = pts[i]; p2 = pts[(i + 1) % n]
        p3 = pts[(i + 2) % n] if (closed or i + 2 < n) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6); c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        p.cubicTo(*c1, *c2, *p2)
    if closed: p.close()
    return p

class Look:
    """Entorno de luz para un plano: dirección de la clave (+1 viene de la derecha, -1 izquierda), colores."""
    def __init__(self, key="#ffb070", fill="#6a3fc0", rim="#ff5fa8", amb="#3a2060", side=-1, strength=1.0):
        self.key, self.fill, self.rim, self.amb = [hex2rgb(x) for x in (key, fill, rim, amb)]
        self.side = side; self.k = strength

def shade_stops(base, look, hi=1.0):
    """Degradé de sombra->luz para una superficie convexa con la luz del lado look.side."""
    b = np.array(base, np.float32)
    dark = b * 0.22 + look.amb * 0.55 * 0.3 + look.fill * 0.12
    mid = b * 0.75 + look.fill * 0.05
    lit = np.clip(b * 1.05 + look.key * 0.42 * look.k, 0, 1.4)
    return dark, mid, lit

# ------------------------------------------------------------------ AUTO (vista lateral)
def draw_car(c, x, y, s=1.0, body="#d94a8c", look=Look(), facing=1, lights=True, flip_v=False, headlight=1.0, glass_tint="#25134a",
             wheel_spin=0.0, body_len=520, shadow=True, exhaust=0.0, lean=0.0, damage=0.0, cop=False, siren=0.0, sy=1.0, driver_fn=None):
    """Coupé de los 80/Vice City. (x,y) = centro del eje del suelo, bajo la carrocería. facing=+1 mira a la derecha."""
    body_c = hex2rgb(body); dark, mid, lit = shade_stops(body_c, look)
    L = body_len; h = L * 0.27
    if flip_v: sy = -1.0
    c.save(); c.translate(x, y); c.scale(s * facing, s); c.rotate(math.degrees(lean))
    c.translate(0, -0.5 * h); c.scale(1, sy); c.translate(0, 0.5 * h)
    # sombra de contacto
    if shadow and sy > 0.2:
        c.drawOval(skia.Rect(-L * 0.56, -h * 0.07, L * 0.56, h * 0.13), paint((0, 0, 0), blur=9 * s, a=0.55))
        c.drawOval(skia.Rect(-L * 0.46, -h * 0.03, L * 0.46, h * 0.06), paint((0, 0, 0), a=0.5, blur=2.5))
    # carrocería (perfil con capó largo, cabina trasera inclinada)
    pts = [(-0.50 * L, -0.12 * h), (-0.52 * L, -0.42 * h), (-0.49 * L, -0.62 * h), (-0.30 * L, -0.70 * h), (-0.19 * L, -1.02 * h),
           (0.10 * L, -1.08 * h), (0.30 * L, -0.74 * h), (0.49 * L, -0.66 * h), (0.52 * L, -0.40 * h), (0.50 * L, -0.12 * h)]
    bp = S(pts)
    side_sign = look.side * facing
    g = lin(0, -1.1 * h, 0, 0, [(0, lit), (0.38, mid), (0.72, dark), (1, dark * 0.7)]) if sy > 0 else lin(0, 0, 0, -1.1 * h, [(0, lit), (0.38, mid), (0.72, dark), (1, dark * 0.7)])
    c.drawPath(bp, paint(shader=g))
    # reflejo del cielo (franja luminosa que corre por el flanco) y línea de cintura
    c.save(); c.clipPath(bp)
    refl = lin(-L * 0.5, 0, L * 0.5, 0, [(0, look.rim * 0.0 + look.fill * 0.0 + (0, 0, 0)), (0.5, (0, 0, 0))])
    c.drawPath(P([(-0.5 * L, -0.46 * h), (0.52 * L, -0.43 * h), (0.52 * L, -0.38 * h), (-0.5 * L, -0.40 * h)]), paint(look.key, a=0.30, blur=5 * s))
    c.drawPath(P([(-0.5 * L, -0.30 * h), (0.52 * L, -0.28 * h), (0.52 * L, -0.26 * h), (-0.5 * L, -0.28 * h)]), paint(look.rim, a=0.55, blur=2 * s))
    # franja inferior de rebote del suelo
    c.drawRect(skia.Rect(-L * 0.6, -0.2 * h, L * 0.6, 0), paint(shader=lin(0, -0.2 * h, 0, 0, [(0, (0, 0, 0)), (1, look.fill * 0.5)]), a=0.6))
    # destello de luz clave sobre el capó y techo
    c.drawOval(skia.Rect(0.18 * L, -0.80 * h, 0.46 * L, -0.66 * h), paint(shader=rad(0.32 * L, -0.73 * h, 0.14 * L, [(0, look.key * 1.4), (1, look.key * 0.0)]), a=0.8))
    # reflejo de horizonte en la chapa: cielo de color arriba, línea oscura, suelo abajo
    c.drawRect(skia.Rect(-L * 0.6, -0.66 * h, L * 0.6, -0.47 * h), paint(shader=lin(0, -0.66 * h, 0, -0.47 * h, [(0, look.rim * 0.9 + look.key * 0.35), (1, look.fill * 0.55)]), a=0.13))
    c.drawRect(skia.Rect(-L * 0.6, -0.475 * h, L * 0.6, -0.43 * h), paint((0.02, 0.0, 0.06), a=0.20, blur=1.6))
    # suciedad en los bajos (degradé pardo) y motas de barro/polvo
    c.drawRect(skia.Rect(-L * 0.6, -0.30 * h, L * 0.6, 0.02 * h), paint(shader=lin(0, -0.30 * h, 0, 0, [(0, (0.28, 0.17, 0.2)), (1, (0.12, 0.07, 0.09))]), a=0.30))
    rg = np.random.default_rng(int(L) + 3); sp = rg.random((90, 2))
    for u0, v0 in sp: c.drawCircle((u0 - 0.5) * L * 1.04, -(0.03 + v0 ** 2.2 * 0.5) * h, (0.8 + 1.6 * (u0 * 7 % 1)) * s, paint((0.12, 0.07, 0.1), a=0.30))
    for k in range(5):   # rayones finos
        x0 = (rg.random() - 0.5) * L * 0.8; y0 = -(0.2 + rg.random() * 0.4) * h
        c.drawLine(x0, y0, x0 + (0.04 + 0.05 * rg.random()) * L, y0 + 0.01 * h, paint((1, 0.95, 1), style=skia.Paint.kStroke_Style, width=1.0 * s + 0.4, a=0.18))
    # juntas de puertas, manija y zócalo
    sm = paint((0.02, 0.0, 0.05), style=skia.Paint.kStroke_Style, width=1.7 * s + 0.5, a=0.55)
    for xx, y1 in ((-0.13 * L, -0.66 * h), (0.20 * L, -0.66 * h)):
        pth = skia.Path(); pth.moveTo(xx, y1); pth.quadTo(xx - 0.008 * L, -0.40 * h, xx + 0.004 * L, -0.17 * h); c.drawPath(pth, sm)
    c.drawLine(-0.13 * L, -0.17 * h, 0.20 * L, -0.16 * h, sm)
    c.drawRoundRect(skia.Rect(0.10 * L, -0.575 * h, 0.17 * L, -0.545 * h), 3 * s, 3 * s, paint((0.02, 0.0, 0.05), a=0.5)); c.drawRoundRect(skia.Rect(0.10 * L, -0.575 * h, 0.17 * L, -0.56 * h), 3 * s, 3 * s, paint(look.key, a=0.55))
    c.drawRect(skia.Rect(-0.45 * L, -0.19 * h, 0.45 * L, -0.15 * h), paint((0.03, 0.02, 0.06), a=0.55))      # zócalo
    c.restore()
    # espejo lateral
    c.drawPath(S([(0.265 * L, -0.80 * h), (0.30 * L, -0.83 * h), (0.325 * L, -0.80 * h), (0.30 * L, -0.765 * h)]), paint(shader=lin(0, -0.83 * h, 0, -0.76 * h, [(0, lit), (1, dark)])))
    c.drawPath(S([(0.265 * L, -0.80 * h), (0.30 * L, -0.83 * h), (0.325 * L, -0.80 * h), (0.30 * L, -0.765 * h)]), paint(look.rim, style=skia.Paint.kStroke_Style, width=1.4 * s, a=0.6))
    c.drawPath(bp, paint(look.rim, style=skia.Paint.kStroke_Style, width=2.2 * s, a=0.55 if side_sign > 0 else 0.25))
    # ventanas
    win = S([(-0.20 * L, -0.72 * h), (-0.17 * L, -0.98 * h), (0.09 * L, -1.04 * h), (0.27 * L, -0.74 * h)])
    gc = hex2rgb(glass_tint)
    c.drawPath(win, paint(shader=lin(0, -1.05 * h, 0, -0.7 * h, [(0, gc * 1.5 + look.rim * 0.25), (0.5, gc), (1, gc * 0.6)])))
    c.save(); c.clipPath(win)
    if driver_fn: driver_fn(c, L, h, s)
    c.drawPath(P([(-0.12 * L, -1.06 * h), (-0.02 * L, -1.06 * h), (-0.16 * L, -0.70 * h), (-0.26 * L, -0.70 * h)]), paint(look.key, a=0.22))
    c.drawPath(P([(0.06 * L, -1.06 * h), (0.10 * L, -1.06 * h), (0.0 * L, -0.70 * h), (-0.03 * L, -0.70 * h)]), paint(look.rim, a=0.16))
    c.restore()
    c.drawLine(0.03 * L, -1.02 * h, 0.04 * L, -0.74 * h, paint((0.02, 0.01, 0.05), style=skia.Paint.kStroke_Style, width=3 * s))  # pilar B
    # parachoques / bajos
    c.drawPath(S([(-0.52 * L, -0.30 * h), (-0.53 * L, -0.12 * h), (-0.47 * L, -0.08 * h), (-0.47 * L, -0.28 * h)]), paint((0.03, 0.02, 0.06), a=0.9))
    c.drawPath(S([(0.52 * L, -0.30 * h), (0.53 * L, -0.12 * h), (0.47 * L, -0.08 * h), (0.47 * L, -0.28 * h)]), paint((0.03, 0.02, 0.06), a=0.9))
    # luces
    if lights:
        hl = 0.51 * L
        c.drawRoundRect(skia.Rect(hl - 46 * s, -0.55 * h, hl + 10 * s, -0.33 * h), 9 * s, 9 * s, paint((0.04, 0.03, 0.07)))
        c.drawRect(skia.Rect(hl - 36 * s, -0.285 * h, hl + 8 * s, -0.2 * h), paint((0.03, 0.02, 0.06), a=0.9))
        for gk in range(3): c.drawLine(hl - 34 * s, -0.27 * h + gk * 0.025 * h, hl + 6 * s, -0.27 * h + gk * 0.025 * h, paint((0.5, 0.45, 0.6), style=skia.Paint.kStroke_Style, width=1.2 * s, a=0.6))
        c.drawOval(skia.Rect(hl - 38 * s, -0.51 * h, hl + 4 * s, -0.37 * h), paint(shader=rad(hl - 14 * s, -0.44 * h, 26 * s, [(0, (1, 1, 0.95)), (0.6, (1, 0.93, 0.78)), (1, (0.75, 0.7, 0.8))])))
        if headlight > 0:
            c.drawOval(skia.Rect(hl - 90 * s, -0.62 * h, hl + 60 * s, -0.24 * h), paint(shader=rad(hl, -0.43 * h, 70 * s, [(0, (1, 0.93, 0.75) ), (1, (1, 0.7, 0.4))]), a=0.9 * headlight, blur=14 * s))
        tl = -0.52 * L
        c.drawOval(skia.Rect(tl - 6 * s, -0.52 * h, tl + 26 * s, -0.40 * h), paint((1, 0.1, 0.18)))
        c.drawOval(skia.Rect(tl - 24 * s, -0.58 * h, tl + 40 * s, -0.34 * h), paint((1, 0.1, 0.2), blur=10 * s, a=0.7))
    if cop and siren >= 0:
        for k, col in enumerate([(1, 0.1, 0.12), (0.1, 0.4, 1.0)]):
            a = 0.5 + 0.5 * math.sin(siren * 12 + k * math.pi)
            cx = (-0.04 + 0.1 * k) * L
            c.drawRect(skia.Rect(cx - 16 * s, -1.14 * h, cx + 14 * s, -1.06 * h), paint(col))
            c.drawOval(skia.Rect(cx - 90 * s, -1.5 * h, cx + 90 * s, -0.8 * h), paint(shader=rad(cx, -1.1 * h, 100 * s, [(0, col), (1, (col[0], col[1], col[2]))]), a=0.55 * a, blur=22 * s))
    if exhaust > 0:
        for i in range(7):
            u = i / 7; c.drawOval(skia.Rect(-0.56 * L - u * 90 * s - 10, -0.14 * h - u * 40 * s - 10 * (1 + u), -0.56 * L - u * 90 * s + 14 * (1 + u * 2), -0.14 * h - u * 40 * s + 6 * (1 + u)), paint((0.85, 0.8, 0.9), a=exhaust * (1 - u) * 0.35, blur=8 * s))
    # pasarruedas oscuros recortados en la chapa
    c.save(); c.clipPath(bp)
    for wx in (-0.30 * L, 0.31 * L):
        r_ = 0.100 * L; c.drawCircle(wx, -r_ * 0.9, r_ * 1.2, paint((0.01, 0.0, 0.03)))
    c.restore()
    # ruedas: neumático con flanco, llanta con rayos dobles, disco y pinza de freno
    for wx in (-0.30 * L, 0.31 * L):
        r = 0.100 * L
        c.save(); c.translate(wx, -r * 0.9)
        c.drawCircle(0, 0, r * 1.03, paint((0.01, 0.01, 0.02)))
        c.drawCircle(0, 0, r, paint(shader=rad(-r * 0.25 * side_sign, -r * 0.3, r * 1.3, [(0, (0.17, 0.16, 0.2)), (1, (0.03, 0.03, 0.05))])))
        c.drawCircle(0, 0, r * 0.88, paint((0.02, 0.02, 0.04), style=skia.Paint.kStroke_Style, width=r * 0.05, a=0.8))            # flanco
        c.drawCircle(0, 0, r * 0.66, paint(shader=rad(-r * 0.2 * side_sign, -r * 0.22, r * 0.9, [(0, hex2rgb("#f2e8ff")), (0.5, hex2rgb("#8a7ab0")), (1, hex2rgb("#2a2046"))])))
        c.drawCircle(0, 0, r * 0.5, paint((0.05, 0.04, 0.09)))                                                                        # hueco entre rayos
        c.drawCircle(0, 0, r * 0.44, paint(shader=rad(0, 0, r * 0.5, [(0, (0.35, 0.33, 0.4)), (1, (0.12, 0.11, 0.16))])))               # disco
        c.drawRect(skia.Rect(r * 0.22, -r * 0.14, r * 0.48, r * 0.12), paint((0.9, 0.25, 0.2), a=0.9))                                  # pinza
        c.save(); c.rotate(math.degrees(wheel_spin))
        for k in range(5):
            c.rotate(72)
            for off in (-0.07, 0.07):
                c.drawRoundRect(skia.Rect(off * r - r * 0.05, r * 0.05, off * r + r * 0.05, r * 0.64), r * 0.04, r * 0.04, paint(shader=lin(0, 0, 0, r * 0.64, [(0, hex2rgb("#fff2ff")), (1, hex2rgb("#7a6aa0"))])))
        c.restore()
        c.drawCircle(0, 0, r * 0.13, paint(shader=rad(-r * 0.03, -r * 0.03, r * 0.16, [(0, hex2rgb("#ffffff")), (1, hex2rgb("#5a4a7a"))])))
        c.drawCircle(0, 0, r * 1.0, paint(look.rim, style=skia.Paint.kStroke_Style, width=2 * s, a=0.35))
        c.drawCircle(0, 0, r * 0.98, paint((0.12, 0.07, 0.08), style=skia.Paint.kStroke_Style, width=r * 0.10, a=0.25, blur=2))        # polvo en el neumático
        c.restore()
    c.restore()

# ------------------------------------------------------------------ PERSONA (perfil), rig por ángulos
def limb(c, a, b, ra, rb, col, look, rim=True):
    """Segmento cónico con degradé perpendicular (volumen cilíndrico)."""
    dx, dy = b[0] - a[0], b[1] - a[1]; n = math.hypot(dx, dy) + 1e-6; nx, ny = -dy / n, dx / n
    pts = [(a[0] + nx * ra, a[1] + ny * ra), (b[0] + nx * rb, b[1] + ny * rb), (b[0] - nx * rb, b[1] - ny * rb), (a[0] - nx * ra, a[1] - ny * ra)]
    dark, mid, lit = shade_stops(col, look)
    # el lado hacia la luz es el que tiene normal con componente de look.side
    toward = nx * look.side
    p0 = (a[0] + nx * ra * (1 if toward > 0 else -1), a[1] + ny * ra * (1 if toward > 0 else -1)); p1 = (a[0] - nx * ra * (1 if toward > 0 else -1), a[1] - ny * ra * (1 if toward > 0 else -1))
    sh = lin(p0[0], p0[1], p1[0], p1[1], [(0, lit), (0.45, mid), (0.85, dark), (1, dark * 0.6 + look.rim * 0.25)])
    path = S([pts[0], ((pts[0][0] + pts[1][0]) / 2 + nx * 0.05 * ra, (pts[0][1] + pts[1][1]) / 2), pts[1], pts[2], ((pts[2][0] + pts[3][0]) / 2, (pts[2][1] + pts[3][1]) / 2), pts[3]])
    c.drawPath(path, paint(shader=sh)); return path

class Person:
    """Perfil realista (7,5 cabezas). Todas las medidas en unidades de 'altura de cabeza' u; s = escala px."""
    def __init__(self, skin="#c68863", top="#2f6f6a", pants="#2b2b3a", shoes="#e8e1d0", hair="#1a1210", female=False, cap=False, glasses=True, jacket=None):
        self.skin, self.top, self.pants, self.shoes, self.hair = [hex2rgb(x) for x in (skin, top, pants, shoes, hair)]
        self.female, self.cap, self.glasses = female, cap, glasses
        self.jacket = hex2rgb(jacket) if jacket else None

def ik2(a, b_len1, b_len2, target, bend=1):
    """IK de 2 huesos en 2D. Devuelve (codo, mano) alcanzando 'target' si puede."""
    dx, dy = target[0] - a[0], target[1] - a[1]; d = min(math.hypot(dx, dy), b_len1 + b_len2 - 1e-3); d = max(d, abs(b_len1 - b_len2) + 1e-3)
    ang = math.atan2(dy, dx); cosA = (b_len1 ** 2 + d ** 2 - b_len2 ** 2) / (2 * b_len1 * d); A = math.acos(max(-1, min(1, cosA))) * bend
    e = (a[0] + b_len1 * math.cos(ang + A), a[1] + b_len1 * math.sin(ang + A))
    hnd = (a[0] + d * math.cos(ang), a[1] + d * math.sin(ang)); return e, hnd

def draw_person(c, p: Person, x, y, s, look: Look, pose: dict, facing=1):
    """(x,y)= pie sobre el suelo. s = altura de cabeza en px. pose: lean, crouch, hip_x, l/r foot targets, hand targets, head_tilt..."""
    u = s; H = 7.5 * u
    lean = pose.get("lean", 0.0); crouch = pose.get("crouch", 0.0) * u
    sw = pose.get("swing", 0.0)        # fase de caminata
    c.save(); c.translate(x, y); c.scale(facing, 1)
    side = look.side * facing
    # puntos clave (x hacia adelante, y hacia arriba negativo)
    hip = (pose.get("hip_x", 0.0) * u, -(3.7 * u) + crouch + pose.get("bob", 0.0) * u)
    th_len, sh_len = 1.85 * u, 1.85 * u
    def foot_target(ph, lift):
        return (hip[0] + math.sin(ph) * 1.05 * u * pose.get("stride", 1.0), -0.12 * u - max(0, -math.cos(ph)) * lift * u)
    ft_l = pose.get("foot_l") or foot_target(sw, 0.5); ft_r = pose.get("foot_r") or foot_target(sw + math.pi, 0.5)
    spine = (hip[0] + math.sin(lean) * 2.5 * u, hip[1] - math.cos(lean) * 2.5 * u)
    neck = (spine[0] + math.sin(lean + pose.get("neck", 0.0)) * 0.6 * u, spine[1] - 0.55 * u * math.cos(lean))
    head_c = (neck[0] + math.sin(lean + pose.get("head", 0.1)) * 0.85 * u, neck[1] - 0.75 * u)
    shoulder = (spine[0] - 0.05 * u, spine[1] + 0.0 * u)
    # orden de dibujo: pierna lejana, brazo lejano, torso, pierna cercana, brazo cercano, cabeza
    far_is_l = side < 0
    legs = [("far", ft_l if far_is_l else ft_r), ("near", ft_r if far_is_l else ft_l)]
    arms_t = [pose.get("hand_far") or (shoulder[0] + math.sin(-sw + math.pi) * 1.1 * u + 0.1 * u, shoulder[1] + 3.2 * u * 0.82), pose.get("hand_near") or (shoulder[0] + math.sin(sw) * 1.1 * u + 0.1 * u, shoulder[1] + 3.2 * u * 0.82)]
    # sombra proyectada en el suelo (larga, hacia el lado opuesto a la luz)
    sdir = -look.side * facing
    c.save(); c.skew(0.9 * sdir, 0); c.scale(1, 0.18)
    c.drawOval(skia.Rect(-0.9 * u + hip[0] * 0.5, -0.5 * u, 0.9 * u + hip[0] * 0.5, 0.5 * u), paint((0, 0, 0), a=0.0)); c.restore()
    def leg(kind, ft, col_pants, shoe):
        shade = 0.72 if kind == "far" else 1.0
        kn, ank = ik2(hip, th_len, sh_len, ft, bend=-1 if True else 1)
        cp = col_pants * shade
        limb(c, hip, kn, 0.62 * u, 0.46 * u, cp, look); limb(c, kn, ank, 0.46 * u, 0.30 * u, cp, look)
        # zapato
        sx0, sy0 = ank
        sp = S([(sx0 - 0.25 * u, sy0 - 0.2 * u), (sx0 + 0.2 * u, sy0 - 0.2 * u), (sx0 + 0.95 * u, sy0 + 0.05 * u), (sx0 + 1.0 * u, sy0 + 0.28 * u), (sx0 - 0.3 * u, sy0 + 0.28 * u)])
        d_, m_, l_ = shade_stops(shoe * shade, look)
        c.drawPath(sp, paint(shader=lin(sx0, sy0 - 0.2 * u, sx0, sy0 + 0.28 * u, [(0, l_), (0.6, m_), (1, d_)])))
        c.drawRect(skia.Rect(sx0 - 0.3 * u, sy0 + 0.22 * u, sx0 + 1.0 * u, sy0 + 0.31 * u), paint((0.1, 0.07, 0.15), a=0.9))
    def arm(kind, target, col_sleeve, skin):
        shade = 0.7 if kind == "far" else 1.0
        e, hnd = ik2(shoulder, 1.55 * u, 1.45 * u, target, bend=1)
        slv = col_sleeve * shade
        limb(c, shoulder, e, 0.36 * u, 0.30 * u, slv if self_sleeve else skin * shade, look)
        limb(c, e, hnd, 0.30 * u, 0.22 * u, skin * shade, look)
        c.drawOval(skia.Rect(hnd[0] - 0.24 * u, hnd[1] - 0.2 * u, hnd[0] + 0.26 * u, hnd[1] + 0.3 * u), paint(skin * shade * 0.9 + look.key * 0.06))
    self_sleeve = pose.get("sleeves", True)
    leg("far", legs[0][1], p.pants, p.shoes)
    arm("far", arms_t[0], p.top, p.skin)
    # torso con pecho/espalda; degradé de luz lateral
    tw = (1.55 if not p.female else 1.35) * u
    ts = [(hip[0] - 0.55 * u, hip[1] + 0.2 * u), (hip[0] - 0.62 * u, hip[1] - 0.9 * u), (spine[0] - 0.75 * u, spine[1] + 0.35 * u), (shoulder[0] - 0.40 * u, shoulder[1] - 0.15 * u), (neck[0] - 0.1 * u, neck[1] + 0.2 * u),
          (shoulder[0] + 0.45 * u, shoulder[1] - 0.05 * u), (spine[0] + 0.62 * u, spine[1] + 0.5 * u), (hip[0] + 0.72 * u, hip[1] - 0.9 * u), (hip[0] + 0.62 * u, hip[1] + 0.2 * u)]
    torso = S(ts); dk, md, lt = shade_stops(p.top, look)
    c.drawPath(torso, paint(shader=lin(hip[0] - side * 0.9 * u, hip[1], hip[0] + side * 0.9 * u, hip[1], [(0, lt), (0.5, md), (1, dk)])))
    c.save(); c.clipPath(torso)
    # pliegues y luz de borde
    for k in range(4):
        fy = hip[1] - (0.3 + 0.5 * k) * u; c.drawPath(S([(hip[0] - 0.7 * u, fy), (hip[0] + 0.1 * u, fy - 0.15 * u * (k % 2 * 2 - 1)), (hip[0] + 0.8 * u, fy + 0.1 * u)], False), paint((0, 0, 0), style=skia.Paint.kStroke_Style, width=0.07 * u, a=0.22, blur=1.2))
    c.drawPath(S([(hip[0] - side * 0.6 * u, hip[1] + 0.2 * u), (hip[0] - side * 0.7 * u, hip[1] - 0.9 * u), (spine[0] - side * 0.78 * u, spine[1] + 0.3 * u)], False), paint(look.rim, style=skia.Paint.kStroke_Style, width=0.12 * u, a=0.85, blur=1.5))
    c.restore()
    if p.jacket is not None:
        pass
    # cinturón / camiseta ceñida
    c.drawRect(skia.Rect(hip[0] - 0.62 * u, hip[1] - 0.12 * u, hip[0] + 0.72 * u, hip[1] + 0.06 * u), paint((0.05, 0.03, 0.08), a=0.9))
    leg("near", legs[1][1], p.pants, p.shoes)
    # cuello y cabeza
    nk = hex2rgb("#000000")
    limb(c, (neck[0], neck[1] + 0.25 * u), head_c, 0.34 * u, 0.3 * u, p.skin * 0.92, look)
    hc = head_c; hs = 0.82 * u
    head = S([(hc[0] - 0.62 * hs, hc[1] - 0.2 * hs), (hc[0] - 0.55 * hs, hc[1] - 0.82 * hs), (hc[0] + 0.15 * hs, hc[1] - 1.02 * hs), (hc[0] + 0.72 * hs, hc[1] - 0.72 * hs),
              (hc[0] + 0.78 * hs, hc[1] - 0.25 * hs), (hc[0] + 0.98 * hs, hc[1] + 0.05 * hs), (hc[0] + 0.78 * hs, hc[1] + 0.2 * hs), (hc[0] + 0.7 * hs, hc[1] + 0.55 * hs),
              (hc[0] + 0.3 * hs, hc[1] + 0.95 * hs), (hc[0] - 0.2 * hs, hc[1] + 0.8 * hs), (hc[0] - 0.5 * hs, hc[1] + 0.3 * hs)])
    dk, md, lt = shade_stops(p.skin, look)
    c.drawPath(head, paint(shader=lin(hc[0] - side * 0.9 * hs, hc[1], hc[0] + side * 0.9 * hs, hc[1], [(0, lt), (0.5, md), (1, dk)])))
    c.drawPath(head, paint(look.rim, style=skia.Paint.kStroke_Style, width=0.07 * hs, a=0.5))
    # pelo / gorra
    hair = S([(hc[0] - 0.7 * hs, hc[1] + 0.05 * hs), (hc[0] - 0.62 * hs, hc[1] - 0.85 * hs), (hc[0] + 0.15 * hs, hc[1] - 1.12 * hs), (hc[0] + 0.78 * hs, hc[1] - 0.72 * hs), (hc[0] + 0.5 * hs, hc[1] - 0.52 * hs), (hc[0] - 0.1 * hs, hc[1] - 0.6 * hs), (hc[0] - 0.38 * hs, hc[1] - 0.15 * hs)])
    hd, hm, hl = shade_stops(p.hair, look)
    c.drawPath(hair, paint(shader=lin(hc[0] - side * 0.7 * hs, hc[1] - hs, hc[0] + side * 0.7 * hs, hc[1], [(0, hl + look.rim * 0.2), (0.6, hm), (1, hd)])))
    if p.female:   # coleta
        pt = skia.Path(); pt.moveTo(hc[0] - 0.62 * hs, hc[1] - 0.6 * hs); pt.quadTo(hc[0] - 1.5 * hs - pose.get("hair_sway", 0.0) * u, hc[1] - 0.2 * hs, hc[0] - 1.1 * hs - pose.get("hair_sway", 0.0) * u * 1.3, hc[1] + 1.2 * hs + pose.get("hair_sway", 0.0) * 0.2 * u)
        c.drawPath(pt, paint(shader=None, color=hl + look.rim * 0.15, style=skia.Paint.kStroke_Style, width=0.4 * hs))
    # lentes oscuros reflejando el atardecer
    if p.glasses:
        gx, gy = hc[0] + 0.45 * hs, hc[1] - 0.18 * hs
        c.drawPath(S([(gx - 0.15 * hs, gy - 0.1 * hs), (gx + 0.55 * hs, gy - 0.1 * hs), (gx + 0.5 * hs, gy + 0.22 * hs), (gx - 0.08 * hs, gy + 0.2 * hs)]), paint(shader=lin(gx, gy - 0.1 * hs, gx + 0.5 * hs, gy + 0.2 * hs, [(0, look.rim * 1.1), (0.45, (0.04, 0.02, 0.08)), (1, (0.02, 0.01, 0.05))])))
        c.drawLine(gx - 0.15 * hs, gy - 0.05 * hs, hc[0] - 0.55 * hs, gy - 0.02 * hs, paint((0.03, 0.02, 0.05), style=skia.Paint.kStroke_Style, width=0.06 * hs))
    # nariz/boca/sombras faciales
    c.drawLine(hc[0] + 0.88 * hs, hc[1] + 0.32 * hs, hc[0] + 0.62 * hs, hc[1] + 0.34 * hs, paint((0.25, 0.08, 0.1), style=skia.Paint.kStroke_Style, width=0.05 * hs, a=0.7))
    arm("near", arms_t[1], p.top, p.skin)
    c.restore()
