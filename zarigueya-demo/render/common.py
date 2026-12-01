"""Utilidades comunes: colores, viento determinista, ruido, helpers de skia."""
import math
import numpy as np
import skia

W, H = 1280, 720          # coordenadas de diseño
SC = 1.5                  # escala -> 1920x1080
FPS = 30
DUR = 10.0
GROUND_Y = 585            # y de los pies de la zarigüeya (coord. de diseño)


def col(r, g, b, a=255):
    return skia.ColorSetARGB(int(a), int(r), int(g), int(b))


def hexcol(h, a=255):
    h = h.lstrip('#')
    return col(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def hexrgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=float)


def smooth(x, a=0.0, b=1.0):
    x = np.clip((np.asarray(x, dtype=float) - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def lerp(a, b, f):
    return a + (b - a) * f


def ramp(v, stops):
    """v en [0,1] (n,) -> colores (n,3) interpolando 'stops' (k,3)."""
    k = len(stops) - 1
    x = np.clip(v, 0, 1) * k
    i = np.minimum(x.astype(int), k - 1)
    f = (x - i)[:, None]
    return stops[i] * (1 - f) + stops[i + 1] * f


def pack(rgb, a):
    """rgb (n,3) 0-255 float, a (n,) 0-255 -> lista de ints ARGB."""
    r = np.clip(rgb[:, 0], 0, 255).astype(np.uint32)
    g = np.clip(rgb[:, 1], 0, 255).astype(np.uint32)
    b = np.clip(rgb[:, 2], 0, 255).astype(np.uint32)
    aa = np.clip(a, 0, 255).astype(np.uint32)
    return ((aa << 24) | (r << 16) | (g << 8) | b).tolist()


def blur_paint(sigma, **kw):
    p = skia.Paint(AntiAlias=True, **kw)
    if sigma > 0:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, sigma))
    return p


# ---------------------------------------------------------------- viento
_GUSTS = [(1.3, 0.55, 0.35), (3.1, 0.30, 0.30), (5.6, 0.55, 0.40), (8.3, 1.25, 0.55)]


def gust(t):
    t = np.asarray(t, dtype=float)
    g = 0.32 + 0.13 * np.sin(1.7 * t) + 0.10 * np.sin(4.3 * t + 1.0)
    for tc, a, w in _GUSTS:
        g = g + a * np.exp(-((t - tc) / w) ** 2)
    return g


def wind_x(x, t):
    """Viento horizontal (negativo = sopla de derecha a izquierda). Las ráfagas viajan hacia -x."""
    return -gust(np.asarray(t) + np.asarray(x) / 900.0)


_TT = np.linspace(-6, 16, 22 * 600 + 1)
_W1 = np.concatenate([[0], np.cumsum(gust(_TT[1:]) * (_TT[1] - _TT[0]))])
_W2 = np.concatenate([[0], np.cumsum(gust(_TT[1:]) ** 2 * (_TT[1] - _TT[0]))])


def wint(t):
    return np.interp(t, _TT, _W1)


def wint2(t):
    return np.interp(t, _TT, _W2)


# ---------------------------------------------------------------- ruido
def vnoise(x, y=0.0, seed=0):
    """Ruido de valor suave 2D vectorizado (barato)."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float) + 0 * x
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    xf, yf = x - xi, y - yi
    def h(a, b):
        n = (a * 374761393 + b * 668265263 + seed * 144665) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0
    u, v = xf * xf * (3 - 2 * xf), yf * yf * (3 - 2 * yf)
    return (h(xi, yi) * (1 - u) * (1 - v) + h(xi + 1, yi) * u * (1 - v)
            + h(xi, yi + 1) * (1 - u) * v + h(xi + 1, yi + 1) * u * v)


def rot(v, ang):
    c, s = math.cos(ang), math.sin(ang)
    return np.array([v[0] * c - v[1] * s, v[0] * s + v[1] * c])


def soft_ellipse(canvas, cx, cy, rx, ry, color, sigma, angle=0.0):
    canvas.save()
    canvas.translate(cx, cy)
    canvas.rotate(math.degrees(angle))
    p = blur_paint(sigma, Color=color)
    canvas.drawOval(skia.Rect(-rx, -ry, rx, ry), p)
    canvas.restore()
