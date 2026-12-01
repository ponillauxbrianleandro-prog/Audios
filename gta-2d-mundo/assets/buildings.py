"""
assets/buildings.py -- Fachadas, rascacielos y elementos arquitectónicos paramétricos.
Cada función dibuja sobre un canvas ya escalado (espacio de diseño). Todo es determinista
por `seed`, así que el mismo edificio puede regenerarse idéntico en futuros chats.
"""
import math, random
from engine.core import *

PALETTES = {
    "brownstone": dict(base="#8a5a48", trim="#c9b49a", dark="#4a2e2a"),
    "red_brick":  dict(base="#9a4a3a", trim="#d6c7a8", dark="#4d2420"),
    "yellow_brick": dict(base="#b99a58", trim="#e6d9b0", dark="#5a4524"),
    "grey_stone": dict(base="#7f868c", trim="#cfd3d2", dark="#383f48"),
    "teal_brick": dict(base="#4f7d80", trim="#c8d3c4", dark="#223f45"),
    "concrete":   dict(base="#8f8c86", trim="#cfc9bd", dark="#43403d"),
    "mustard":    dict(base="#b8883a", trim="#e8dcb4", dark="#59401a"),
}

# ----------------------------------------------------------------- piezas
def brick_wall(cv, x, y, w, h, base, seed=0, grime_k=0.6):
    """Ladrillo procedural: variación tonal por ladrillo, hiladas, mortero, suciedad."""
    rnd = random.Random(seed)
    path = rect(x, y, w, h)
    lit, mid, sh, deep = tone(base)
    g = lin((x, y), (x + w * 0.35, y + h), [mix(mid, lit, 0.45), mid, mix(mid, sh, 0.55)], [0, 0.5, 1])
    cv.drawRect(skia.Rect.MakeXYWH(x, y, w, h), fill(base, shader=g))
    bh, bw = 11.0, 32.0
    cv.save()
    cv.clipRect(skia.Rect.MakeXYWH(x, y, w, h))
    rows = int(h / bh) + 1
    for r in range(rows):
        yy = y + r * bh
        off = (r % 2) * bw / 2
        xx = x - off
        while xx < x + w:
            if rnd.random() < 0.42:
                t = rnd.uniform(-0.18, 0.18)
                c = mix(base, (1, 0.86, 0.7) if t > 0 else (0.15, 0.1, 0.2), abs(t))
                cv.drawRect(skia.Rect.MakeXYWH(xx + 1, yy + 1, bw - 2, bh - 2), fill(c, 0.55))
            xx += bw
        cv.drawRect(skia.Rect.MakeXYWH(x, yy, w, 1.2), fill(hx("#e8d9c0"), 0.10))
        cv.drawRect(skia.Rect.MakeXYWH(x, yy + bh - 1.4, w, 1.4), fill(hx("#150f18"), 0.13))
    cv.restore()
    grime(cv, path, grime_k * 0.55, freq=0.012, seed=seed + 4)
    grime(cv, path, grime_k * 0.35, freq=0.05, seed=seed + 9)
    return path

def stone_trim(cv, x, y, w, h, c, ink=2.2):
    cel(cv, rect(x, y, w, h), hx(c), ink=ink, vol=0.4, d=max(2, h * 0.25))

def window(cv, x, y, w, h, pal, rnd, lit=False, blind=0.0, sky=True, arch=False, ink=2.4):
    """Ventana de guillotina con marco, vidrio reflejando cielo, cortinas, dintel y alféizar."""
    trim = hx(pal["trim"])
    # dintel + alféizar
    cel(cv, rect(x - 7, y - 11, w + 14, 11), trim, ink=ink, vol=0.4, d=3)
    cel(cv, rect(x - 9, y + h, w + 18, 9), trim, ink=ink, vol=0.4, d=3)
    # sombra del hueco
    cv.drawRect(skia.Rect.MakeXYWH(x - 2, y, w + 4, h), fill(hx(pal["dark"]), 1.0))
    # vidrio
    gl = rect(x + 3, y + 3, w - 6, h - 6)
    if lit:
        g = lin((x, y), (x, y + h), [hx("#ffe3a0"), hx("#ffb95a"), hx("#d9783a")], [0, 0.55, 1])
    else:
        g = lin((x, y), (x + w * 0.4, y + h), [hx("#cfe6e2"), hx("#7faab0"), hx("#35546a")], [0, 0.45, 1])
    cv.drawPath(gl, fill((0, 0, 0), shader=g))
    cv.save()
    cv.clipPath(gl, skia.ClipOp.kIntersect, True)
    if lit:
        # siluetas interiores / cortinas
        k = rnd.random()
        cv.drawRect(skia.Rect.MakeXYWH(x + 3, y + 3, w * 0.22, h), fill(hx("#a8402a"), 0.65))
        cv.drawRect(skia.Rect.MakeXYWH(x + w * 0.74, y + 3, w * 0.22, h), fill(hx("#a8402a"), 0.65))
        if k > 0.5:
            cv.drawOval(skia.Rect.MakeXYWH(x + w * 0.38, y + h * 0.35, w * 0.2, h * 0.5), fill(hx("#2a1822"), 0.75))
        glow(cv, x + w / 2, y + h / 2, w * 1.5, hx("#ffb050"), 0.35)
    else:
        # reflejo diagonal de la ciudad
        cv.drawPath(poly([(x, y + h * 0.1), (x + w * 0.55, y), (x + w * 0.18, y + h), (x - 8, y + h)]), fill(hx("#ffffff"), 0.2))
        cv.drawPath(poly([(x + w * 0.7, y), (x + w, y), (x + w * 0.45, y + h), (x + w * 0.36, y + h)]), fill(hx("#ffffff"), 0.1))
        if blind > 0:
            cv.drawRect(skia.Rect.MakeXYWH(x + 3, y + 3, w - 6, (h - 6) * blind), fill(hx("#d8c9a6"), 0.95))
            for i in range(int((h - 6) * blind / 7)):
                cv.drawRect(skia.Rect.MakeXYWH(x + 3, y + 3 + i * 7, w - 6, 1), fill(hx("#6b5a3a"), 0.4))
    cv.restore()
    # marco y travesaños
    cv.drawPath(gl, stroke(hx("#2a2230"), 3.0, 1.0))
    cv.drawRect(skia.Rect.MakeXYWH(x + w / 2 - 2, y + 3, 4, h - 6), fill(hx("#2a2230")))
    cv.drawRect(skia.Rect.MakeXYWH(x + 3, y + h * 0.48, w - 6, 4), fill(hx("#2a2230")))
    cv.drawRect(skia.Rect.MakeXYWH(x + 3, y + h * 0.48, w - 6, 1.2), fill(hx("#ffffff"), 0.35))

def ac_unit(cv, x, y, w=54, h=40):
    cel(cv, rrect(x, y, w, h, 4), hx("#b9bcb8"), ink=2.2, vol=0.5)
    for i in range(5):
        cv.drawRect(skia.Rect.MakeXYWH(x + 6, y + 6 + i * 6, w - 12, 2), fill(hx("#3a3a40"), 0.7))
    cv.drawRect(skia.Rect.MakeXYWH(x + w * 0.3, y + h, 3, 18), fill(hx("#2a3a50"), 0.6, blur=1))

def fire_escape(cv, x, y_bottom, w, floors, fh):
    """Escalera de incendio de hierro: plataformas, barandas y escaleras en zigzag."""
    iron = hx("#1c1a22")
    top = y_bottom - floors * fh
    for f in range(floors):
        yy = y_bottom - (f + 1) * fh + fh * 0.62
        # plataforma
        cv.drawRect(skia.Rect.MakeXYWH(x, yy, w, 6), fill(iron))
        cv.drawRect(skia.Rect.MakeXYWH(x, yy, w, 1.4), fill(hx("#7a8aa0"), 0.6))
        # baranda
        cv.drawRect(skia.Rect.MakeXYWH(x, yy - 38, w, 3), fill(iron))
        for i in range(0, int(w), 9):
            cv.drawRect(skia.Rect.MakeXYWH(x + i, yy - 38, 2, 38), fill(iron))
        # rejilla (sombra)
        cv.drawRect(skia.Rect.MakeXYWH(x, yy + 6, w, 10), fill(hx("#0c0a12"), 0.25))
        # escalera en diagonal
        if f < floors - 1 or True:
            sx0 = x + (w - 34) if f % 2 == 0 else x + 4
            sx1 = x + 4 if f % 2 == 0 else x + (w - 34)
            for i in range(10):
                t = i / 9
                px = sx0 + (sx1 - sx0) * t
                py = yy + 6 + t * (fh - 10)
                cv.drawRect(skia.Rect.MakeXYWH(px, py, 14, 2.6), fill(iron))
            p = skia.Path(); p.moveTo(sx0, yy + 6); p.lineTo(sx1, yy + fh - 4)
            cv.drawPath(p, stroke(iron, 3))
            p2 = skia.Path(); p2.moveTo(sx0 + 14, yy + 6); p2.lineTo(sx1 + 14, yy + fh - 4)
            cv.drawPath(p2, stroke(iron, 3))
    cv.drawRect(skia.Rect.MakeXYWH(x - 2, top + fh * 0.62 - 40, 3, floors * fh), fill(iron))
    cv.drawRect(skia.Rect.MakeXYWH(x + w - 1, top + fh * 0.62 - 40, 3, floors * fh), fill(iron))

def water_tank(cv, x, y, seed=0):
    """Tanque de agua de madera sobre patas (icono de NYC / Liberty City)."""
    rnd = random.Random(seed)
    iron = hx("#241e26")
    for lx in (x + 8, x + 28, x + 52, x + 72):
        cv.drawRect(skia.Rect.MakeXYWH(lx, y + 62, 3, 36), fill(iron))
    cv.drawPath(stroke_line((x + 6, y + 98), (x + 78, y + 66)), stroke(iron, 2.2))
    body = rrect(x, y + 12, 84, 54, 6)
    cel(cv, body, hx("#7a5236"), ink=2.6, vol=0.5)
    for i in range(1, 8):
        cv.drawRect(skia.Rect.MakeXYWH(x + i * 10.5, y + 12, 1.6, 54), fill(hx("#2a1a12"), 0.5))
    for yy in (y + 24, y + 48):
        cv.drawRect(skia.Rect.MakeXYWH(x - 1, yy, 86, 3.4), fill(iron))
    roof = poly([(x - 5, y + 14), (x + 42, y - 14), (x + 89, y + 14)])
    cel(cv, roof, hx("#4e3a32"), ink=2.6, vol=0.5)

def stroke_line(a, b):
    p = skia.Path(); p.moveTo(*a); p.lineTo(*b); return p

def cornice(cv, x, y, w, pal, depth=34):
    """Cornisa saliente con dentículos y sombra proyectada hacia abajo."""
    trim = hx(pal["trim"])
    cv.drawRect(skia.Rect.MakeXYWH(x, y + depth, w, 46), fill(hx("#150f1a"), 0.35, blur=9))
    cel(cv, rect(x - 10, y, w + 20, 14), trim, ink=2.6, vol=0.5, d=4)
    cel(cv, rect(x - 4, y + 14, w + 8, 12), mix(trim, hx(pal["dark"]), 0.25), ink=2.4, vol=0.5, d=3)
    for i in range(0, int(w), 14):
        cel(cv, rect(x + i, y + 26, 9, 10), trim, ink=1.6, vol=0.3, d=2, shadow=0.7)

def graffiti(cv, x, y, s, seed=0):
    rnd = random.Random(seed)
    cols = [hx("#ff3d8b"), hx("#19c6c1"), hx("#ffd23d")]
    p = skia.Path()
    px, py = x, y
    p.moveTo(px, py)
    for i in range(7):
        px += rnd.uniform(14, 28) * s
        py += rnd.uniform(-22, 22) * s
        p.quadTo(px - 8 * s, py + rnd.uniform(-30, 30) * s, px, py)
    c = rnd.choice(cols)
    cv.drawPath(p, stroke(hx("#0c0a12"), 10 * s, 0.55))
    cv.drawPath(p, stroke(c, 6 * s, 0.7))
    cv.drawPath(p, stroke(hx("#ffffff"), 1.6 * s, 0.55))

def pipes_and_wires(cv, x, y, h, seed=0):
    iron = hx("#2a2630")
    cv.drawRect(skia.Rect.MakeXYWH(x, y, 5, h), fill(iron))
    cv.drawRect(skia.Rect.MakeXYWH(x, y, 1.4, h), fill(hx("#9aa0b0"), 0.5))
    for yy in range(int(y) + 30, int(y + h), 90):
        cv.drawRect(skia.Rect.MakeXYWH(x - 3, yy, 11, 4), fill(iron))

# ----------------------------------------------------------------- edificios
def brick_building(cv, x, base_y, w, h, palette="red_brick", seed=0, floors=None, ground_h=300,
                   fire=True, roof_tank=False, cols=None, signs=True, lit_ratio=0.22):
    """
    Edificio de fachada completa con planta baja libre (la tienda se dibuja aparte).
    x,w: horizontal; base_y: línea del suelo; h: altura total.
    """
    rnd = random.Random(seed)
    pal = PALETTES[palette]
    top = base_y - h
    wall = brick_wall(cv, x, top, w, h, hx(pal["base"]), seed)
    # pilastras de esquina
    for px_ in (x, x + w - 26):
        cel(cv, rect(px_, top, 26, h), hx(pal["trim"]), ink=2.6, vol=0.5, d=6)
        for yy in range(int(top) + 8, int(base_y), 24):
            cv.drawRect(skia.Rect.MakeXYWH(px_, yy, 26, 1.4), fill(hx("#2a1c1a"), 0.18))
    cornice(cv, x, top, w, pal)
    fh = 250
    upper_h = h - ground_h - 40
    nfl = floors or max(1, int(upper_h // fh))
    ncol = cols or max(2, int((w - 90) // 150))
    cw = (w - 90) / ncol
    # separación entre plantas
    fl_y = base_y - ground_h
    cel(cv, rect(x - 6, fl_y - 14, w + 12, 16), hx(pal["trim"]), ink=2.6, vol=0.5, d=5)
    for f in range(nfl):
        yy = fl_y - (f + 1) * fh + 6
        if yy < top + 60:
            continue
        for c in range(ncol):
            wx = x + 45 + c * cw + cw * 0.18
            ww = cw * 0.64
            lit = rnd.random() < lit_ratio
            window(cv, wx, yy + 40, ww, fh * 0.56, pal, rnd, lit=lit, blind=(rnd.choice([0, 0, 0.3, 0.55]) if not lit else 0))
            if rnd.random() < 0.28 and not lit:
                ac_unit(cv, wx + ww * 0.1, yy + 40 + fh * 0.56 - 26, 50, 36)
        if f < nfl - 1:
            cel(cv, rect(x - 3, yy + fh - 12, w + 6, 10), hx(pal["trim"]), ink=2.2, vol=0.4, d=3)
    if fire and nfl >= 2 and w > 360:
        fx = x + w * rnd.uniform(0.35, 0.55)
        fire_escape(cv, fx, fl_y - 10, 150, nfl, fh)
    if roof_tank:
        water_tank(cv, x + w * 0.55, top - 96, seed)
    if rnd.random() < 0.6:
        graffiti(cv, x + w * rnd.uniform(0.3, 0.7), base_y - ground_h - 90, rnd.uniform(0.9, 1.4), seed)
    streaks(cv, x, top, w, h, 14, hx("#201820"), 0.16, seed, (2, 8))
    # sombra de AO en la base del edificio, y bajo la cornisa
    cv.drawRect(skia.Rect.MakeXYWH(x, base_y - 24, w, 24), fill(hx("#150f1a"), 0.28, blur=8))
    # borde de luz y sombra lateral: da volumen al bloque
    cv.drawRect(skia.Rect.MakeXYWH(x + w - 26, top, 26, h), fill(hx("#1b1738"), 0.22))
    return wall

def tower(cv, x, base_y, w, h, seed=0, style="glass", tint=None, lit=0.35, crown=None):
    """Rascacielos de fondo: bloques con ventanas encendidas y coronas diversas."""
    rnd = random.Random(seed)
    top = base_y - h
    tint = tint or hx("#7f93a6")
    lit_c, mid, sh, deep = tone(tint, 0.9)
    body = rect(x, top, w, h)
    g = lin((x, top), (x + w, top), [mix(mid, lit_c, 0.5), mid, sh], [0, 0.55, 1])
    cv.drawRect(skia.Rect.MakeXYWH(x, top, w, h), fill(tint, shader=g))
    # retícula de ventanas
    cw_, ch_ = 11.0, 17.0
    nx = int((w - 8) / cw_)
    ny = int((h - 20) / ch_)
    for i in range(nx):
        for j in range(ny):
            r = rnd.random()
            wx = x + 5 + i * cw_
            wy = top + 12 + j * ch_
            if r < lit:
                c = rnd.choice([hx("#ffe1a0"), hx("#ffcf7a"), hx("#fff1c8"), hx("#ffb860")])
                cv.drawRect(skia.Rect.MakeXYWH(wx, wy, cw_ - 3.5, ch_ - 6), fill(c, rnd.uniform(0.6, 1.0)))
            elif r < lit + 0.25:
                cv.drawRect(skia.Rect.MakeXYWH(wx, wy, cw_ - 3.5, ch_ - 6), fill(hx("#2b3b52"), 0.55))
    # bandas verticales (pilares) y horizontales (pisos técnicos)
    for i in range(0, nx, 4):
        cv.drawRect(skia.Rect.MakeXYWH(x + 5 + i * cw_ - 2, top, 2.5, h), fill(deep, 0.35))
    for j in range(8, ny, 14):
        cv.drawRect(skia.Rect.MakeXYWH(x, top + 12 + j * ch_ - 5, w, 4), fill(deep, 0.35))
    cv.drawPath(body, stroke(deep, 2.4, 0.9))
    cv.drawRect(skia.Rect.MakeXYWH(x, top, 3, h), fill(hx("#fff0d0"), 0.35))
    # corona
    crown = crown or rnd.choice(["flat", "step", "spire", "tank"])
    if crown == "step":
        cel(cv, rect(x + w * 0.12, top - 36, w * 0.76, 36), tint, ink=2.2, vol=0.4)
        cel(cv, rect(x + w * 0.26, top - 66, w * 0.48, 30), tint, ink=2.2, vol=0.4)
    elif crown == "spire":
        cel(cv, rect(x + w * 0.2, top - 24, w * 0.6, 24), tint, ink=2.2, vol=0.4)
        cv.drawPath(poly([(x + w * 0.3, top - 24), (x + w * 0.5, top - 112), (x + w * 0.7, top - 24)]), fill(deep))
        cv.drawRect(skia.Rect.MakeXYWH(x + w * 0.5 - 1.5, top - 150, 3, 40), fill(deep))
        glow(cv, x + w * 0.5, top - 150, 22, hx("#ff4a3a"), 0.8)
    elif crown == "tank":
        cv.drawRect(skia.Rect.MakeXYWH(x + w * 0.2, top - 20, w * 0.25, 20), fill(deep))
        cv.drawRect(skia.Rect.MakeXYWH(x + w * 0.6, top - 34, w * 0.18, 34), fill(deep))
    else:
        cv.drawRect(skia.Rect.MakeXYWH(x + w * 0.3, top - 14, w * 0.4, 14), fill(deep))
    return body

def crane(cv, x, base_y, h, seed=0):
    c = hx("#34303a")
    cv.drawRect(skia.Rect.MakeXYWH(x, base_y - h, 6, h), fill(c))
    cv.drawRect(skia.Rect.MakeXYWH(x - 90, base_y - h, 230, 5), fill(c))
    cv.drawRect(skia.Rect.MakeXYWH(x + 100, base_y - h, 2, 90), fill(c))
    cv.drawRect(skia.Rect.MakeXYWH(x + 90, base_y - h + 90, 22, 14), fill(hx("#c9742a")))

def bridge(cv, x, y, w, h, seed=0, fogc=None):
    """Puente colgante tipo Brooklyn: torres de piedra con arcos, cables, luces."""
    stone = hx("#6e6a66")
    lit, mid, sh, deep = tone(stone, 0.8)
    for tx in (x + w * 0.2, x + w * 0.8):
        cel(cv, rect(tx - 56, y, 112, h), stone, ink=2.4, vol=0.5)
        for ax in (-30, 30):
            arc = skia.Path()
            arc.moveTo(tx + ax - 16, y + 160); arc.lineTo(tx + ax - 16, y + 80)
            arc.quadTo(tx + ax, y + 40, tx + ax + 16, y + 80); arc.lineTo(tx + ax + 16, y + 160); arc.close()
            cv.drawPath(arc, fill(deep, 0.8))
    # cables
    for dy in (0, 16):
        for (a, b) in ((x, x + w * 0.2), (x + w * 0.2, x + w * 0.8), (x + w * 0.8, x + w)):
            p = skia.Path()
            p.moveTo(a, y + 220 + dy if a == x else y + 8 + dy)
            midx = (a + b) / 2
            p.quadTo(midx, y + (240 if a != x + w * 0.2 else 180) + dy, b, y + 8 + dy if b != x + w else y + 220 + dy)
            cv.drawPath(p, stroke(hx("#3a3c44"), 3, 0.95))
    # tablero con luces
    cv.drawRect(skia.Rect.MakeXYWH(x, y + h * 0.58, w, 18), fill(hx("#4a4650")))
    for i in range(0, int(w), 26):
        glow(cv, x + i, y + h * 0.58, 16, hx("#ffd890"), 0.55)
        cv.drawRect(skia.Rect.MakeXYWH(x + i - 1, y + h * 0.58 - 24, 2, 24), fill(hx("#3a3c44"), 0.9))
