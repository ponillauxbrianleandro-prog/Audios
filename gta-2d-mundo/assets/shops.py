"""
assets/shops.py -- Planta baja comercial: vitrinas con productos, toldos, neón, puertas.
Cada tienda devuelve un dict con zonas útiles (vitrina, puerta, punto de mirada del héroe)
para que la animación pueda hacer que el personaje "mire productos".
"""
import math, random
from engine.core import *
from assets.buildings import PALETTES

GROUND_H = 300

SHOPS = {
    "sneakers":  dict(name="KICKS & CO.", neon="#ff3d8b", awning=("#d4402e", "#f2e6c8"), wall="#2a2236"),
    "electronics": dict(name="LIBERTY ELECTRONICS", neon="#2ee6d6", awning=("#1f5fae", "#e8eef2"), wall="#1d2a38"),
    "boutique":  dict(name="URBAN THREADS", neon="#ffd23d", awning=("#1a1a22", "#c9a74a"), wall="#2e2024"),
    "deli":      dict(name="24H DELI & GROCERY", neon="#ff9a2e", awning=("#2f8a4a", "#f2e6c8"), wall="#2a2a1e"),
    "pawn":      dict(name="GOLD & PAWN", neon="#ffd23d", awning=("#8a2a2a", "#e8d9a8"), wall="#2a1e1a"),
    "barber":    dict(name="BROKER BARBERS", neon="#4aa8ff", awning=("#b8283a", "#f0f0f0"), wall="#1e2430"),
}

def _shoe(cv, x, y, s, c1, c2):
    """Zapatilla de perfil con suela, lengüeta y cordones, cel-shaded."""
    body = smooth([(x, y), (x + 4 * s, y - 14 * s), (x + 16 * s, y - 24 * s), (x + 30 * s, y - 20 * s),
                   (x + 44 * s, y - 10 * s), (x + 52 * s, y - 6 * s), (x + 52 * s, y), (x + 20 * s, y + 1 * s)], True, 0.35)
    cel(cv, body, hx(c1), ink=1.8, vol=0.5, d=3 * s)
    cel(cv, rrect(x - 1 * s, y - 2 * s, 54 * s, 6 * s, 3 * s), hx("#f2ece0"), ink=1.6, vol=0.3, d=2)
    cv.drawPath(poly([(x + 18 * s, y - 22 * s), (x + 34 * s, y - 14 * s), (x + 28 * s, y - 6 * s), (x + 12 * s, y - 10 * s)]), fill(hx(c2), 0.95))
    for i in range(3):
        line(cv, [(x + (22 + i * 5) * s, y - (18 - i * 2) * s), (x + (26 + i * 5) * s, y - (13 - i * 2) * s)], hx("#ffffff"), 1.4 * s, 0.9)

def _mannequin(cv, x, y, s, jacket, pants):
    cv.drawRect(skia.Rect.MakeXYWH(x - 14 * s, y - 4 * s, 28 * s, 4 * s), fill(hx("#1a1a1e")))
    cv.drawRect(skia.Rect.MakeXYWH(x - 1.5 * s, y - 70 * s, 3 * s, 70 * s), fill(hx("#2a2a30")))
    cel(cv, rrect(x - 17 * s, y - 130 * s, 34 * s, 62 * s, 7 * s), hx(jacket), ink=1.8, vol=0.5)
    cel(cv, rrect(x - 13 * s, y - 70 * s, 11 * s, 52 * s, 4 * s), hx(pants), ink=1.6, vol=0.4)
    cel(cv, rrect(x + 2 * s, y - 70 * s, 11 * s, 52 * s, 4 * s), hx(pants), ink=1.6, vol=0.4)
    cel(cv, oval(x, y - 140 * s, 8 * s, 10 * s), hx("#d8d2c8"), ink=1.6, vol=0.4)

def _tv(cv, x, y, w, h, c, rnd):
    cel(cv, rrect(x, y, w, h, 3), hx("#14121a"), ink=1.8, vol=0.2, shadow=0.3)
    g = lin((x, y), (x + w, y + h), [hx(c), mix(hx(c), hx("#0b0b18"), 0.6)])
    cv.drawRect(skia.Rect.MakeXYWH(x + 3, y + 3, w - 6, h - 6), fill((0, 0, 0), shader=g))
    # imagen de TV: franjas
    for i in range(3):
        cv.drawRect(skia.Rect.MakeXYWH(x + 6, y + 8 + i * (h / 4), (w - 12) * rnd.uniform(0.3, 0.9), h / 8), fill(hx("#ffffff"), 0.25))
    cv.drawPath(poly([(x + 3, y + 3), (x + w * 0.6, y + 3), (x + w * 0.25, y + h - 3), (x + 3, y + h - 3)]), fill(hx("#ffffff"), 0.12))
    glow(cv, x + w / 2, y + h / 2, w * 0.9, hx(c), 0.45)
    cv.drawRect(skia.Rect.MakeXYWH(x + w / 2 - 8, y + h, 16, 4), fill(hx("#14121a")))

def _bottle(cv, x, y, s, c):
    cel(cv, rrect(x - 5 * s, y - 36 * s, 10 * s, 36 * s, 3 * s), hx(c), ink=1.4, vol=0.5, d=2)
    cel(cv, rrect(x - 2.2 * s, y - 50 * s, 4.4 * s, 16 * s, 2 * s), hx(c), ink=1.4, vol=0.5, d=1.5)
    cv.drawRect(skia.Rect.MakeXYWH(x - 4 * s, y - 24 * s, 8 * s, 8 * s), fill(hx("#f0e6c8"), 0.9))

def _crate_fruit(cv, x, y, s, rnd):
    cel(cv, rect(x, y - 30 * s, 70 * s, 30 * s), hx("#8a6038"), ink=2.0, vol=0.4)
    for i in range(7):
        c = rnd.choice(["#d63a2a", "#f2a22a", "#6fb83a", "#e8d03a"])
        cel(cv, oval(x + 8 * s + i * 9 * s, y - 36 * s, 6 * s, 6 * s), hx(c), ink=1.4, vol=0.5, d=2)

def _chain_display(cv, x, y, s, rnd):
    cv.drawRect(skia.Rect.MakeXYWH(x, y - 70 * s, 100 * s, 70 * s), fill(hx("#2a1822")))
    for i in range(4):
        p = skia.Path(); p.moveTo(x + 8 * s + i * 24 * s, y - 64 * s)
        p.quadTo(x + 20 * s + i * 24 * s, y - 20 * s - rnd.random() * 10, x + 32 * s + i * 24 * s, y - 64 * s)
        cv.drawPath(p, stroke(hx("#f2c94c"), 3.2 * s, 0.95))
        cv.drawPath(p, stroke(hx("#fff6c8"), 1.0 * s, 0.9))
    glow(cv, x + 50 * s, y - 30 * s, 70 * s, hx("#ffd23d"), 0.35)

def neon_text(cv, s, x, y, size, c, glowk=1.0, tube=True):
    """Letrero neón: halo de color + tubo blanco-rosado + sombra de rótulo."""
    w = text(cv, s, x, y, size, c, align="center", blur=size * 0.55 * glowk, a=0.9)
    text(cv, s, x, y, size, c, align="center", blur=size * 0.18, a=0.95)
    text(cv, s, x, y, size, mix(c, (1, 1, 1), 0.75), align="center", a=1.0)
    return w

def awning(cv, x, y, w, cA, cB, drop=34, stripe=30):
    """Toldo rayado con festón, sombra proyectada y vara."""
    n = int(w / stripe) + 1
    # sombra proyectada sobre la acera/vitrina
    cv.drawRect(skia.Rect.MakeXYWH(x, y + drop, w, 60), fill(hx("#140f1a"), 0.38, blur=12))
    top = poly([(x - 6, y), (x + w + 6, y), (x + w + 14, y + drop), (x - 14, y + drop)])
    for i in range(n):
        c = cA if i % 2 == 0 else cB
        sx = x + i * stripe
        sw = min(stripe, x + w - sx)
        if sw <= 0:
            break
        seg = poly([(sx, y), (sx + sw, y), (sx + sw + (sx - x) / w * 0 + 2, y + drop), (sx - 2, y + drop)])
        cel(cv, seg, hx(c), ink=1.6, vol=0.5, d=5, rim=False)
        sc = smooth([(sx - 2, y + drop), (sx + sw * 0.25, y + drop + 9), (sx + sw * 0.5, y + drop + 11), (sx + sw * 0.75, y + drop + 9), (sx + sw + 2, y + drop)], False)
        scp = skia.Path(sc); scp.lineTo(sx + sw + 2, y + drop - 1); scp.lineTo(sx - 2, y + drop - 1); scp.close()
        cel(cv, scp, hx(c), ink=1.6, vol=0.4, d=3, rim=False)
    cv.drawPath(poly([(x - 6, y), (x + w + 6, y), (x + w + 14, y + drop), (x - 14, y + drop)]), stroke(INK, 2.6, 0.8))

def shopfront(cv, x, base_y, w, kind="sneakers", seed=0, pal="red_brick"):
    """Dibuja la planta baja entre base_y-GROUND_H y base_y. Devuelve zonas interactivas."""
    rnd = random.Random(seed)
    sp = SHOPS[kind]
    top = base_y - GROUND_H
    # pared base de la tienda (marco de piedra oscura)
    frame = hx(sp["wall"])
    cv.drawRect(skia.Rect.MakeXYWH(x, top, w, GROUND_H), fill(mix(frame, hx(PALETTES[pal]["dark"]), 0.5)))
    # cartel (banda superior)
    sign_h = 62
    cel(cv, rect(x + 6, top + 6, w - 12, sign_h), mix(frame, (0, 0, 0), 0.35), ink=2.6, vol=0.35, d=4)
    neon_text(cv, sp["name"], x + w / 2, top + 6 + sign_h * 0.68, 36 if len(sp["name"]) < 14 else 28, hx(sp["neon"]))
    glow(cv, x + w / 2, top + 40, w * 0.6, hx(sp["neon"]), 0.20)
    # toldo
    awning(cv, x + 8, top + sign_h + 14, w - 16, sp["awning"][0], sp["awning"][1])
    # vitrina
    wx, wy = x + 26, top + sign_h + 74
    door_w = 92
    ww = w - 52 - door_w - 14
    wh = GROUND_H - (sign_h + 74) - 44
    # bulkhead (zócalo)
    cel(cv, rect(wx - 8, wy + wh, ww + 16, 46), mix(frame, hx(PALETTES[pal]["trim"]), 0.15), ink=2.4, vol=0.4, d=5)
    for i in range(0, int(ww + 16), 22):
        cv.drawRect(skia.Rect.MakeXYWH(wx - 8 + i, wy + wh, 1.2, 46), fill(hx("#000000"), 0.25))
    # interior
    glass = rect(wx, wy, ww, wh)
    ig = lin((wx, wy), (wx, wy + wh), [hx("#ffe7b0"), hx("#c98a4a"), hx("#4a2e2a")], [0, 0.55, 1])
    cv.drawPath(glass, fill((0, 0, 0), shader=ig))
    cv.save()
    cv.clipPath(glass, skia.ClipOp.kIntersect, True)
    cv.drawRect(skia.Rect.MakeXYWH(wx, wy + wh - 18, ww, 18), fill(hx("#2a1812"), 0.55))   # suelo interior
    # luz de techo
    cv.drawRect(skia.Rect.MakeXYWH(wx + 8, wy + 8, ww - 16, 6), fill(hx("#fff6dc"), 0.9))
    glow(cv, wx + ww * 0.3, wy + 10, 110, hx("#fff0c8"), 0.55)
    glow(cv, wx + ww * 0.75, wy + 10, 110, hx("#fff0c8"), 0.55)
    items = []
    if kind == "sneakers":
        cv.drawRect(skia.Rect.MakeXYWH(wx, wy + 40, ww, wh), fill(hx("#2a1c3a"), 0.45))
        for r in range(3):
            yy = wy + 60 + r * 52
            cv.drawRect(skia.Rect.MakeXYWH(wx + 14, yy + 2, ww - 28, 5), fill(hx("#0a0814"), 0.85))
            cv.drawRect(skia.Rect.MakeXYWH(wx + 14, yy + 2, ww - 28, 1.2), fill(hx("#ff3d8b"), 0.8))
            n = int((ww - 40) / 60)
            for i in range(n):
                cols = rnd.choice([("#e8412e", "#ffd23d"), ("#2a8de0", "#ffffff"), ("#f2f2f2", "#ff3d8b"), ("#1c1c20", "#2ee6d6"), ("#6fb83a", "#ffffff")])
                _shoe(cv, wx + 24 + i * 60, yy, 1.0, *cols)
        items = [(wx + ww * 0.3, wy + wh * 0.55), (wx + ww * 0.7, wy + wh * 0.5)]
    elif kind == "electronics":
        for r in range(2):
            n = 4 if r == 0 else 3
            for i in range(n):
                _tv(cv, wx + 16 + i * (ww - 32) / n, wy + 40 + r * 100, (ww - 60) / n, 76,
                    rnd.choice(["#2ee6d6", "#ff3d8b", "#ffd23d", "#4aa8ff", "#9a5aff"]), rnd)
        items = [(wx + ww * 0.35, wy + wh * 0.4), (wx + ww * 0.7, wy + wh * 0.5)]
    elif kind == "boutique":
        for i in range(max(2, int(ww / 100))):
            _mannequin(cv, wx + 50 + i * 100, wy + wh - 18, 0.9, rnd.choice(["#c43a3a", "#2a7a8a", "#d8a43a", "#4a3a8a"]), rnd.choice(["#1c2a4a", "#2a2a2e", "#5a4a3a"]))
        items = [(wx + ww * 0.4, wy + wh * 0.5)]
    elif kind == "deli":
        for i in range(max(1, int(ww / 90))):
            _crate_fruit(cv, wx + 16 + i * 86, wy + wh - 18, 1.0, rnd)
        for i in range(int(ww / 28)):
            _bottle(cv, wx + 20 + i * 28, wy + 110, 0.9, rnd.choice(["#2f8a4a", "#d8902a", "#4a2a2a", "#2a5aa8"]))
        cv.drawRect(skia.Rect.MakeXYWH(wx, wy + 110, ww, 4), fill(hx("#1a1018")))
        items = [(wx + ww * 0.5, wy + wh * 0.5)]
    elif kind == "pawn":
        for i in range(max(1, int(ww / 110))):
            _chain_display(cv, wx + 14 + i * 110, wy + 130, 1.0, rnd)
        items = [(wx + ww * 0.4, wy + wh * 0.5)]
    elif kind == "barber":
        for i in range(2):
            cel(cv, rrect(wx + 60 + i * 150, wy + 90, 56, 90, 14), hx("#b82a3a"), ink=2, vol=0.5)
            cel(cv, rrect(wx + 70 + i * 150, wy + 40, 36, 60, 6), hx("#cfd8e0"), ink=2, vol=0.5)
        items = [(wx + ww * 0.5, wy + wh * 0.5)]
    cv.restore()
    # reflejo estático en el vidrio (el dinámico se superpone en cada frame)
    cv.save()
    cv.clipPath(glass, skia.ClipOp.kIntersect, True)
    refl = lin((wx, wy), (wx + ww, wy + wh * 0.6), [hx("#bfe7f0") + (0.0,) if False else (0.75, 0.9, 0.94), (0.75, 0.9, 0.94)], [0, 1])
    cv.drawPath(poly([(wx + ww * 0.05, wy), (wx + ww * 0.32, wy), (wx + ww * 0.12, wy + wh), (wx - 10, wy + wh)]), fill(hx("#d8f4ff"), 0.17))
    cv.drawPath(poly([(wx + ww * 0.42, wy), (wx + ww * 0.5, wy), (wx + ww * 0.3, wy + wh), (wx + ww * 0.22, wy + wh)]), fill(hx("#d8f4ff"), 0.10))
    cv.restore()
    # marco metálico
    cv.drawPath(glass, stroke(hx("#14111a"), 6, 1.0))
    cv.drawPath(glass, stroke(hx("#9aa4b4"), 1.4, 0.7))
    # letrero adhesivo en vidrio
    text(cv, rnd.choice(["SALE", "OPEN 24H", "NEW", "CASH", "50% OFF"]), wx + ww * 0.82, wy + 40, 26, hx("#ff3d3d"), a=0.9, align="center")
    # puerta
    dx = x + w - door_w - 22
    dh = wh + 40
    dy = wy
    cel(cv, rect(dx - 8, dy - 6, door_w + 16, dh + 6), mix(frame, hx(PALETTES[pal]["trim"]), 0.3), ink=2.4, vol=0.4, d=5)
    dg = rect(dx, dy, door_w, dh)
    cv.drawPath(dg, fill((0, 0, 0), shader=lin((dx, dy), (dx, dy + dh), [hx("#ffdca0"), hx("#a8683a"), hx("#3a2218")], [0, 0.6, 1])))
    cv.save(); cv.clipPath(dg, skia.ClipOp.kIntersect, True)
    cv.drawPath(poly([(dx + 8, dy), (dx + door_w * 0.5, dy), (dx + 10, dy + dh * 0.7), (dx - 6, dy + dh * 0.7)]), fill(hx("#d8f4ff"), 0.16))
    cv.restore()
    cv.drawPath(dg, stroke(hx("#14111a"), 5, 1.0))
    cv.drawRect(skia.Rect.MakeXYWH(dx + door_w * 0.5 - 2, dy, 4, dh), fill(hx("#14111a")))
    cel(cv, rrect(dx + door_w - 26, dy + dh * 0.5, 4, 40, 2), hx("#c8c8d0"), ink=1.4)
    cel(cv, rrect(dx + 24, dy + 36, 44, 18, 3), hx("#c82a2a"), ink=2, vol=0.3)
    text(cv, "OPEN", dx + 46, dy + 50, 14, hx("#fff0f0"), align="center")
    glow(cv, dx + 46, dy + 45, 50, hx("#ff3d3d"), 0.4)
    # AO + luz derramada en la acera
    cv.drawRect(skia.Rect.MakeXYWH(x, base_y - 6, w, 6), fill(hx("#0c0a12"), 0.3, blur=2))
    cv.drawPath(poly([(wx, base_y), (wx + ww, base_y), (wx + ww + 60, base_y + 80), (wx - 60, base_y + 80)]),
                fill((1, 0.78, 0.45), 0.10, blur=14, blend=skia.BlendMode.kPlus))
    return dict(kind=kind, name=sp["name"], window=(wx, wy, ww, wh), door=(dx, dy, door_w, dh), look=items,
                x=x, w=w, base_y=base_y, neon=sp["neon"])
