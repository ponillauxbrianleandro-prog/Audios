"""
assets/fx.py -- Vida ambiental: basura al viento, polvo en rayos de luz, vapor de alcantarilla,
palomas, humo de chimenea. Todo es función pura del tiempo t (reproducible, sin estado).
"""
import math, random
from engine.core import *

def _wind_x(t, seed):
    """Desplazamiento horizontal integrado del viento (ráfagas simplex)."""
    # integración analítica aproximada: v(t) = 70 + 90*wind
    return 70 * t + 90 * 0.9 * (1 - math.cos(t * 0.8 + seed)) * 0.55 + wind(t, 0, seed) * 60

class Litter:
    """Papeles, bolsas, vasos y hojas arrastrados por el viento por acera y calzada."""
    KINDS = ["paper", "paper", "bag", "cup", "leaf", "leaf", "flyer"]
    def __init__(self, n=34, seed=5, x_range=(0, 4200)):
        rnd = random.Random(seed)
        self.items = []
        for i in range(n):
            self.items.append(dict(
                kind=rnd.choice(self.KINDS), x0=rnd.uniform(*x_range), y0=rnd.choice([808, 826, 846, 800, 930, 1040]) + rnd.uniform(-8, 8),
                size=rnd.uniform(0.8, 1.35), ph=rnd.uniform(0, 6.28), lift=rnd.uniform(0.0, 1.0),
                c=rnd.choice(["#efe6cc", "#d8c07a", "#c8d4d8", "#e8e0e8", "#b0542a", "#6a8a3a"]), spd=rnd.uniform(0.6, 1.5)))
    def draw(self, cv, t, cam_x=0):
        for it in self.items:
            x = it["x0"] + _wind_x(t * it["spd"], it["ph"]) * 1.0
            lift = max(0.0, math.sin(t * 1.6 * it["spd"] + it["ph"])) ** 2 * 38 * it["lift"]
            y = it["y0"] - lift
            s = it["size"]
            rot = math.sin(t * 5 * it["spd"] + it["ph"]) * 40 + t * 90 * it["lift"]
            cv.save()
            cv.translate(x, y)
            cv.rotate(rot)
            k = it["kind"]
            c = hx(it["c"])
            if k in ("paper", "flyer"):
                sq = 0.35 + 0.65 * abs(math.cos(t * 6 * it["spd"] + it["ph"]))
                cv.scale(1, sq)
                cel(cv, rrect(-9 * s, -6 * s, 18 * s, 12 * s, 1.5), c, ink=1.4, vol=0.4, d=2)
                line(cv, [(-6 * s, -2 * s), (5 * s, -2 * s)], hx("#6a6a70"), 1.0, 0.6)
            elif k == "bag":
                sq = 0.5 + 0.5 * abs(math.sin(t * 3 * it["spd"] + it["ph"]))
                cv.scale(sq, 1)
                cel(cv, smooth([(-9 * s, 0), (-6 * s, -14 * s), (6 * s, -16 * s), (10 * s, 2 * s), (0, 8 * s)], True, 0.5), hx("#e8eef0"), ink=1.4, vol=0.5, d=2)
            elif k == "cup":
                cel(cv, poly([(-5 * s, -8 * s), (5 * s, -8 * s), (3.5 * s, 8 * s), (-3.5 * s, 8 * s)]), hx("#c8402a"), ink=1.4, vol=0.4, d=2)
            else:
                cel(cv, smooth([(-8 * s, 0), (0, -5 * s), (8 * s, 0), (0, 5 * s)], True, 0.5), hx("#b0702a" if it["lift"] > 0.5 else "#6a8a3a"), ink=1.2, vol=0.4, d=2)
            cv.restore()

def dust(cv, t, cam_x, n=70, seed=2, light_zone=(0, 1920)):
    """Motas de polvo en suspensión, más densas en los haces de luz solar (espacio pantalla)."""
    rnd = random.Random(seed)
    for i in range(n):
        x0, y0 = rnd.uniform(0, DW), rnd.uniform(60, DH - 60)
        ph = rnd.uniform(0, 6.28)
        sp = rnd.uniform(0.3, 1.0)
        par = rnd.uniform(0.2, 1.2)           # profundidad (paralaje)
        x = (x0 - cam_x * par * 0.55 + t * 18 * sp + math.sin(t * 0.7 + ph) * 20) % (DW + 100) - 50
        y = y0 + math.sin(t * 0.9 * sp + ph) * 26 - t * 6 * sp
        y = (y - 60) % (DH - 100) + 60
        r = rnd.uniform(1.2, 3.2) * (0.6 + par * 0.5)
        a = rnd.uniform(0.25, 0.7) * (0.6 + 0.4 * math.sin(t * 1.3 + ph))
        cv.drawCircle(x, y, r, fill(hx("#fff0cc"), a, blur=0.8, blend=skia.BlendMode.kPlus))

def steam(cv, x, y, t, seed=1, w=1.0):
    """Vapor que sube de una alcantarilla: elipses borrosas que se ensanchan y se disipan."""
    rnd = random.Random(seed)
    for i in range(14):
        u = ((t * 0.32 + i / 14.0) % 1.0)
        px = x + math.sin(u * 6 + i) * 24 * w + wind(t, x, i) * 60 * u + 28 * u
        py = y - u * 280
        r = (22 + u * 70) * w
        a = (1 - u) ** 1.4 * 0.30
        cv.drawOval(skia.Rect.MakeLTRB(px - r, py - r * 0.7, px + r, py + r * 0.7), fill(hx("#e6e6f0"), a, blur=r * 0.5))

def chimney_smoke(cv, x, y, t, seed=1):
    for i in range(12):
        u = ((t * 0.18 + i / 12.0) % 1.0)
        px = x + wind(t, x, i) * 90 * u + 70 * u * u
        py = y - u * 340
        r = 14 + u * 70
        a = (1 - u) * 0.28
        cv.drawOval(skia.Rect.MakeLTRB(px - r, py - r * 0.8, px + r, py + r * 0.8), fill(hx("#9a96a4"), a, blur=r * 0.45))

def pigeon(cv, x, y, t, seed=0, flap_t=None):
    """Paloma posada picoteando; si flap_t está activo, despega."""
    ph = seed * 1.7
    peck = max(0.0, math.sin(t * 5 + ph)) * 6
    body = smooth([(x - 14, y - 18 + peck * 0.4), (x + 2, y - 26), (x + 16, y - 18 + peck * 0.2), (x + 10, y - 4), (x - 10, y - 4)], True, 0.5)
    cel(cv, body, hx("#7a8290"), ink=1.8, vol=0.6, d=3)
    head = oval(x + 16, y - 24 + peck, 6, 6)
    cel(cv, head, hx("#5a6070"), ink=1.6, vol=0.5, d=2)
    cv.drawPath(poly([(x + 21, y - 24 + peck), (x + 27, y - 22 + peck), (x + 21, y - 21 + peck)]), fill(hx("#d8a03a")))
    cv.drawRect(skia.Rect.MakeXYWH(x - 2, y - 5, 2, 8), fill(hx("#c85a5a")))
    cv.drawRect(skia.Rect.MakeXYWH(x + 4, y - 5, 2, 8), fill(hx("#c85a5a")))
    cv.drawPath(poly([(x + 10, y - 20), (x + 12, y - 14), (x + 15, y - 20)]), fill(hx("#3ad8a0"), 0.7))

def pigeon_fly(cv, x, y, t, seed=0):
    f = math.sin(t * 22 + seed)
    body = smooth([(x - 12, y), (x, y - 6), (x + 12, y - 1), (x, y + 6)], True, 0.5)
    cel(cv, body, hx("#7a8290"), ink=1.6, vol=0.5, d=2)
    w1 = poly([(x - 2, y - 3), (x - 18, y - 22 * f - 6), (x + 10, y - 4)])
    cel(cv, w1, hx("#a0a6b4"), ink=1.6, vol=0.4, d=2)
