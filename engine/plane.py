"""Avioneta de hélice (perfil) con volumen: fuselaje con degradé, ala en perspectiva, cabina, hélice difuminada.
Conserva SUS colores propios aunque el mundo cambie de paleta (firma visual del canal)."""
import math, skia, numpy as np
from .util import hex2rgb
from .sprites import paint, lin, rad, P, S, Look, shade_stops


def draw_plane(c, x, y, s=1.0, ang=0.0, facing=1, look=None, prop=0.0, body="#f0472a", belly="#f6e6c8", trim="#ffd24a", L=330, pilot=True, gear=True, trail=None):
    """(x,y) = centro del fuselaje. ang en radianes (positivo = morro hacia abajo). trail: [(dx,dy,alpha,radio)] puntos de humo en coords de pantalla relativas."""
    look = look or Look()
    bc, bl, tc = hex2rgb(body), hex2rgb(belly), hex2rgb(trim)
    dark, mid, lit = shade_stops(bc, look)
    if trail:
        for (dx, dy, a, r) in trail:
            c.drawCircle(x + dx, y + dy, r, paint((0.95, 0.88, 0.92), a=a * 0.5, blur=r * 0.55))
    c.save(); c.translate(x, y); c.scale(s * facing, s); c.rotate(math.degrees(ang)); u = L
    # ---- ala lejana (asoma por encima del fuselaje)
    c.drawPath(S([(0.12 * u, -0.07 * u), (-0.08 * u, -0.07 * u), (-0.17 * u, -0.145 * u), (0.04 * u, -0.15 * u)]), paint(shader=lin(0, -0.15 * u, 0, -0.07 * u, [(0, dark * 0.9), (1, dark * 0.55)])))
    # ---- estabilizador lejano
    c.drawPath(S([(-0.42 * u, -0.02 * u), (-0.50 * u, -0.075 * u), (-0.58 * u, -0.07 * u), (-0.52 * u, -0.01 * u)]), paint(dark * 0.75))
    # ---- fuselaje (esbelto, capota gruesa, cola afinada)
    fus = S([(0.53 * u, -0.005 * u), (0.50 * u, -0.055 * u), (0.40 * u, -0.088 * u), (0.22 * u, -0.102 * u), (0.05 * u, -0.116 * u), (-0.12 * u, -0.098 * u), (-0.32 * u, -0.062 * u), (-0.50 * u, -0.036 * u),
             (-0.58 * u, -0.022 * u), (-0.58 * u, 0.0), (-0.48 * u, 0.012 * u), (-0.30 * u, 0.042 * u), (-0.08 * u, 0.078 * u), (0.15 * u, 0.090 * u), (0.35 * u, 0.080 * u), (0.48 * u, 0.050 * u)])
    c.drawPath(fus, paint(shader=lin(0, -0.116 * u, 0, 0.09 * u, [(0, lit), (0.32, mid), (0.60, bc * 0.70 + look.fill * 0.10), (0.76, bl * 0.9 + look.fill * 0.12), (1, bl * 0.55 + look.amb * 0.4)])))
    c.save(); c.clipPath(fus)
    c.drawPath(S([(-0.6 * u, -0.012 * u), (0.6 * u, -0.030 * u), (0.6 * u, -0.010 * u), (-0.6 * u, 0.012 * u)], True), paint(tc, a=0.95))
    c.drawPath(S([(-0.6 * u, 0.020 * u), (0.6 * u, 0.0 * u), (0.6 * u, 0.006 * u), (-0.6 * u, 0.026 * u)], True), paint(hex2rgb("#2a1255"), a=0.7))
    c.drawRect(skia.Rect(0.37 * u, -0.12 * u, 0.40 * u, 0.1 * u), paint((0.05, 0.02, 0.1), a=0.35))      # junta de la capota
    for k in range(9):
        rx = -0.46 * u + k * 0.095 * u; c.drawCircle(rx, -0.052 * u + 0.004 * u * (k % 2), 0.0035 * u, paint((0, 0, 0), a=0.35))
    c.drawPath(S([(0.44 * u, -0.07 * u), (0.22 * u, -0.098 * u), (-0.10 * u, -0.088 * u), (0.12 * u, -0.080 * u), (0.42 * u, -0.052 * u)], True), paint(look.key * 1.2, a=0.55, blur=0.006 * u))
    c.drawRect(skia.Rect(-0.6 * u, 0.05 * u, 0.6 * u, 0.12 * u), paint(look.rim, a=0.28, blur=0.01 * u))
    c.restore()
    c.drawPath(fus, paint(look.rim, style=skia.Paint.kStroke_Style, width=max(1.4, 0.0065 * u), a=0.5))
    # ---- cabina (burbuja)
    can = S([(0.20 * u, -0.100 * u), (0.15 * u, -0.158 * u), (0.04 * u, -0.186 * u), (-0.07 * u, -0.168 * u), (-0.14 * u, -0.108 * u)])
    c.drawPath(can, paint(shader=lin(0, -0.19 * u, 0, -0.10 * u, [(0, hex2rgb("#f6b8e6")), (0.4, hex2rgb("#7a4ad0")), (1, hex2rgb("#1d0f48"))])))
    if pilot:
        c.save(); c.clipPath(can)
        c.drawOval(skia.Rect(0.0 * u, -0.168 * u, 0.078 * u, -0.092 * u), paint((0.05, 0.02, 0.1), a=0.9))
        c.drawRect(skia.Rect(0.01 * u, -0.12 * u, 0.12 * u, -0.10 * u), paint((0.05, 0.02, 0.1), a=0.9)); c.restore()
    c.drawPath(can, paint(look.rim, style=skia.Paint.kStroke_Style, width=max(1.4, 0.006 * u), a=0.75))
    c.drawLine(0.06 * u, -0.183 * u, 0.05 * u, -0.102 * u, paint((0.08, 0.04, 0.14), style=skia.Paint.kStroke_Style, width=max(1.5, 0.007 * u)))
    # ---- deriva (grande, con franja)
    fin = S([(-0.38 * u, -0.05 * u), (-0.47 * u, -0.235 * u), (-0.555 * u, -0.245 * u), (-0.595 * u, -0.03 * u)])
    c.drawPath(fin, paint(shader=lin(-0.56 * u, -0.24 * u, -0.40 * u, -0.04 * u, [(0, lit), (1, bc * 0.8)])))
    c.save(); c.clipPath(fin); c.drawRect(skia.Rect(-0.62 * u, -0.17 * u, -0.38 * u, -0.14 * u), paint(tc, a=0.95)); c.restore()
    c.drawPath(fin, paint(look.rim, style=skia.Paint.kStroke_Style, width=max(1.2, 0.005 * u), a=0.5))
    # ---- estabilizador cercano
    c.drawPath(S([(-0.40 * u, -0.008 * u), (-0.52 * u, 0.058 * u), (-0.62 * u, 0.05 * u), (-0.55 * u, -0.004 * u)]), paint(shader=lin(0, -0.01 * u, 0, 0.06 * u, [(0, mid), (1, dark)])))
    # ---- ala cercana (en perspectiva, hacia el espectador)
    wing = S([(0.25 * u, 0.020 * u), (-0.06 * u, 0.026 * u), (-0.26 * u, 0.205 * u), (0.12 * u, 0.215 * u)])
    c.drawPath(wing, paint(shader=lin(0.25 * u, 0.0, -0.10 * u, 0.21 * u, [(0, lit * 1.05 + look.key * 0.15), (0.5, mid), (1, dark * 0.9)])))
    c.save(); c.clipPath(wing)
    c.drawRect(skia.Rect(-0.3 * u, 0.175 * u, 0.3 * u, 0.215 * u), paint(tc, a=0.9))
    c.drawPath(S([(0.25 * u, 0.02 * u), (0.12 * u, 0.215 * u), (0.14 * u, 0.215 * u), (0.27 * u, 0.02 * u)], True), paint(look.rim, a=0.7, blur=1.5))
    c.restore()
    c.drawPath(wing, paint(look.rim, style=skia.Paint.kStroke_Style, width=max(1.2, 0.0055 * u), a=0.45))
    # ---- tren de aterrizaje
    if gear:
        c.drawLine(0.27 * u, 0.07 * u, 0.30 * u, 0.15 * u, paint((0.07, 0.04, 0.12), style=skia.Paint.kStroke_Style, width=max(2, 0.01 * u)))
        c.drawCircle(0.305 * u, 0.158 * u, 0.028 * u, paint((0.04, 0.03, 0.07))); c.drawCircle(0.305 * u, 0.158 * u, 0.013 * u, paint(hex2rgb("#a99ac8")))
        c.drawCircle(-0.52 * u, 0.02 * u, 0.012 * u, paint((0.04, 0.03, 0.07)))
    # ---- hélice
    c.drawOval(skia.Rect(0.52 * u, -0.1 * u, 0.58 * u, 0.1 * u), paint((0.95, 0.9, 0.98), a=0.18, blur=0.006 * u))
    c.save(); c.translate(0.54 * u, 0.0 * u)
    for k in range(2):
        ph = prop * 2 + k * math.pi / 2; ln = 0.12 * u * (0.25 + abs(math.cos(ph)) * 0.75)
        c.drawOval(skia.Rect(-0.008 * u, -ln, 0.008 * u, ln), paint((0.15, 0.1, 0.2), a=0.45, blur=1.5))
    c.drawCircle(0, 0, 0.022 * u, paint(shader=rad(-0.006 * u, -0.006 * u, 0.03 * u, [(0, tc * 1.1), (1, hex2rgb("#7a4a10"))])))
    c.restore()
    c.restore()
