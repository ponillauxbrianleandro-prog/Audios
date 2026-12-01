"""
assets/props.py -- Mobiliario urbano: farolas, hidrantes, buzones, cestos, árboles, semáforos,
cables, adoquines, calzada. Todos con volumen (cel) + AO de contacto.
"""
import math, random
from engine.core import *

def lamp_post(cv, x, y, h=560, lit=True, t=0.0, s=1.0):
    """Farola de globo (estilo GTA IV): poste verde-negro, base ornamental, linterna con halo."""
    iron = hx("#23262b")
    contact_shadow(cv, x + 12 * s, y, 70 * s, 12 * s, 0.5)
    # sombra larga hacia la derecha
    cv.drawPath(tube([(x + 6, y + 2), (x + 140 * s, y + 10), (x + 330 * s, y + 18)], [8 * s, 6 * s, 3 * s]), fill(hx("#241a3a"), 0.28, blur=5))
    # base
    cel(cv, rrect(x - 17 * s, y - 40 * s, 34 * s, 40 * s, 5 * s), iron, ink=2.6, vol=0.5)
    cel(cv, rrect(x - 12 * s, y - 70 * s, 24 * s, 34 * s, 6 * s), iron, ink=2.6, vol=0.5)
    # fuste
    cel(cv, rect(x - 7 * s, y - h + 40 * s, 14 * s, h - 60 * s), iron, ink=2.6, vol=0.7, d=5)
    for yy in (y - 120 * s, y - 280 * s):
        cel(cv, rrect(x - 10 * s, yy, 20 * s, 9 * s, 3 * s), iron, ink=2.0, vol=0.5)
    # cuello y linterna
    ty = y - h
    cel(cv, rrect(x - 11 * s, ty + 28 * s, 22 * s, 18 * s, 4 * s), iron, ink=2.4, vol=0.5)
    # globo
    gl = oval(x, ty + 2 * s, 30 * s, 34 * s)
    g = rad(x - 6 * s, ty - 4 * s, 40 * s, [(1, 0.98, 0.82, 1.0 if lit else 0.5), (0.92, 0.92, 0.8, 0.95), (0.55, 0.62, 0.62, 0.9)], [0, 0.5, 1])
    cv.drawPath(gl, fill((0, 0, 0), shader=g))
    cv.drawPath(gl, stroke(iron, 3.0, 1.0))
    for a in (-14, 0, 14):
        line(cv, [(x + a * s, ty - 30 * s), (x + a * 0.7 * s, ty + 36 * s)], iron, 1.6 * s, 0.9)
    cel(cv, poly([(x - 34 * s, ty - 24 * s), (x, ty - 54 * s), (x + 34 * s, ty - 24 * s)]), iron, ink=2.6, vol=0.5)
    cv.drawCircle(x, ty - 56 * s, 5 * s, fill(iron))
    if lit:
        flick = 0.92 + 0.08 * math.sin(t * 11 + x)
        glow(cv, x, ty + 4 * s, 170 * s, hx("#ffd890"), 0.55 * flick, core=0.8)
        cone_light(cv, x, ty + 30 * s, 330 * s, 120 * s, hx("#ffdca0"), 0.18 * flick)

def hydrant(cv, x, y, s=1.0):
    contact_shadow(cv, x + 6, y, 46 * s, 8 * s, 0.5)
    cel(cv, rrect(x - 13 * s, y - 52 * s, 26 * s, 52 * s, 8 * s), hx("#d63a2a"), ink=2.6, vol=0.6)
    cel(cv, oval(x, y - 54 * s, 14 * s, 12 * s), hx("#d63a2a"), ink=2.6, vol=0.6)
    cel(cv, rrect(x - 19 * s, y - 36 * s, 38 * s, 12 * s, 5 * s), hx("#e8553a"), ink=2.4, vol=0.6)
    cel(cv, rrect(x - 17 * s, y - 8 * s, 34 * s, 9 * s, 3 * s), hx("#a8281c"), ink=2.2, vol=0.5)
    cv.drawCircle(x - 20 * s, y - 30 * s, 5 * s, fill(hx("#f2d23a")))

def trash_can(cv, x, y, s=1.0, seed=0, overflow=True):
    contact_shadow(cv, x + 8, y, 70 * s, 10 * s, 0.5)
    body = poly([(x - 28 * s, y - 84 * s), (x + 28 * s, y - 84 * s), (x + 24 * s, y), (x - 24 * s, y)])
    cel(cv, body, hx("#3d4a4a"), ink=2.6, vol=0.7)
    for i in range(1, 6):
        cv.drawRect(skia.Rect.MakeXYWH(x - 26 * s + i * 8.5 * s, y - 84 * s, 1.6, 84 * s), fill(hx("#0c0a12"), 0.3))
    cel(cv, rrect(x - 32 * s, y - 92 * s, 64 * s, 12 * s, 4 * s), hx("#59696a"), ink=2.4, vol=0.5)
    if overflow:
        rnd = random.Random(seed)
        for i in range(6):
            cx = x - 22 * s + rnd.random() * 44 * s
            cel(cv, oval(cx, y - 100 * s - rnd.random() * 10 * s, 11 * s, 9 * s), hx(rnd.choice(["#e8e0cc", "#2a2a30", "#d8c07a", "#6a9aa8"])), ink=1.8, vol=0.5)
    cv.drawRect(skia.Rect.MakeXYWH(x - 30 * s, y - 30 * s, 20 * s, 30 * s), fill(hx("#ff3d8b"), 0.0))

def mailbox(cv, x, y, s=1.0):
    contact_shadow(cv, x + 6, y, 60 * s, 8 * s, 0.5)
    cel(cv, rect(x - 5 * s, y - 40 * s, 10 * s, 40 * s), hx("#2a2a30"), ink=2.0)
    cel(cv, rrect(x - 26 * s, y - 96 * s, 52 * s, 60 * s, 22 * s), hx("#2a62b8"), ink=2.6, vol=0.6)
    cel(cv, rrect(x - 20 * s, y - 70 * s, 40 * s, 10 * s, 3 * s), hx("#0c1a30"), ink=1.6)
    text(cv, "MAIL", x, y - 46 * s, 11 * s, hx("#e8f0ff"), align="center")

def newspaper_box(cv, x, y, s=1.0, c="#d8a82a"):
    contact_shadow(cv, x + 6, y, 62 * s, 8 * s, 0.5)
    cel(cv, rect(x - 22 * s, y - 70 * s, 44 * s, 70 * s), hx(c), ink=2.4, vol=0.6)
    cel(cv, rect(x - 17 * s, y - 62 * s, 34 * s, 34 * s), hx("#1a1a22"), ink=1.8)
    cv.drawRect(skia.Rect.MakeXYWH(x - 14 * s, y - 58 * s, 28 * s, 24 * s), fill(hx("#e8e0cc"), 0.8))
    for i in range(4):
        cv.drawRect(skia.Rect.MakeXYWH(x - 12 * s, y - 55 * s + i * 5 * s, 24 * s, 1.5), fill(hx("#2a2a30"), 0.7))

def bollard(cv, x, y, s=1.0):
    contact_shadow(cv, x + 5, y, 38 * s, 7 * s, 0.5)
    cel(cv, rrect(x - 10 * s, y - 56 * s, 20 * s, 56 * s, 7 * s), hx("#2a2c30"), ink=2.4, vol=0.6)
    cv.drawRect(skia.Rect.MakeXYWH(x - 10 * s, y - 40 * s, 20 * s, 5 * s), fill(hx("#e8c83a")))

def bench(cv, x, y, s=1.0):
    contact_shadow(cv, x + 10, y, 170 * s, 12 * s, 0.45)
    for bx in (x - 66 * s, x + 56 * s):
        cel(cv, rect(bx, y - 44 * s, 8 * s, 44 * s), hx("#1c1a20"), ink=2.2)
    for i in range(4):
        cel(cv, rrect(x - 80 * s, y - 62 * s + i * 8 * s, 160 * s, 7 * s, 2 * s), hx("#8a5a32"), ink=1.8, vol=0.5)
    for i in range(3):
        cel(cv, rrect(x - 80 * s, y - 108 * s + i * 14 * s, 160 * s, 11 * s, 2 * s), hx("#8a5a32"), ink=1.8, vol=0.5)

def traffic_light(cv, x, y, h=420, phase=0, t=0.0):
    iron = hx("#1d1f24")
    contact_shadow(cv, x + 8, y, 50, 9, 0.5)
    cel(cv, rect(x - 6, y - h, 12, h), iron, ink=2.4, vol=0.7)
    cel(cv, rect(x - 6, y - h, 120, 10), iron, ink=2.2, vol=0.5)
    bx = x + 80
    cel(cv, rrect(bx, y - h + 8, 30, 80, 6), hx("#2a2c30"), ink=2.4, vol=0.4)
    states = ["red", "green", "yellow"]
    st = states[int((t * 0.33 + phase)) % 3]
    for i, c in enumerate(["#ff2a2a", "#ffd23a", "#2aff6a"]):
        on = (i == 0 and st == "red") or (i == 1 and st == "yellow") or (i == 2 and st == "green")
        cc = hx(c)
        cv.drawCircle(bx + 15, y - h + 24 + i * 24, 9, fill(mix(cc, (0, 0, 0), 0.65 if not on else 0.0)))
        if on:
            glow(cv, bx + 15, y - h + 24 + i * 24, 70, cc, 0.9, core=0.9)

def street_sign(cv, x, y, h, txt, s=1.0):
    cel(cv, rect(x - 3 * s, y - h, 6 * s, h), hx("#2a2c30"), ink=1.8)
    cel(cv, rrect(x - 40 * s, y - h - 10 * s, 80 * s, 24 * s, 3 * s), hx("#1f7a4a"), ink=2.2, vol=0.4)
    text(cv, txt, x, y - h + 8 * s, 14 * s, hx("#f2f6f2"), align="center", font="Inter-ExtraBold")

def parking_meter(cv, x, y, s=1.0):
    contact_shadow(cv, x + 4, y, 30, 6, 0.45)
    cel(cv, rect(x - 3 * s, y - 60 * s, 6 * s, 60 * s), hx("#3a3d44"), ink=1.8)
    cel(cv, rrect(x - 11 * s, y - 92 * s, 22 * s, 36 * s, 10 * s), hx("#4a4e56"), ink=2.2, vol=0.6)
    cv.drawCircle(x, y - 80 * s, 6 * s, fill(hx("#d8f0e8"), 0.9))

def manhole(cv, x, y, w=80):
    cv.drawOval(skia.Rect.MakeLTRB(x - w / 2, y - w * 0.11, x + w / 2, y + w * 0.11), fill(hx("#2a2830"), 0.9))
    cv.drawOval(skia.Rect.MakeLTRB(x - w / 2 + 6, y - w * 0.11 + 3, x + w / 2 - 6, y + w * 0.11 - 3), stroke(hx("#6a6e78"), 1.6, 0.6))

def tree(cv, x, y, h=700, t=0.0, seed=0, season="green", s=1.0):
    """Árbol urbano (plátano) en alcorque: tronco alto con ramas, follaje en racimos irregulares
    con 3 tonos + luz solar; cada racimo se mece con el viento (simplex)."""
    rnd = random.Random(seed)
    contact_shadow(cv, x + 14, y, 120 * s, 16 * s, 0.5)
    cel(cv, rrect(x - 56 * s, y - 14 * s, 112 * s, 14 * s, 4 * s), hx("#4a4a50"), ink=2.2, vol=0.5)
    sway_top = wind(t, x, 0.3) * 7 * s
    trunk = tube([(x, y - 10 * s), (x + 3 * s, y - h * 0.3), (x - 3 * s + sway_top * 0.3, y - h * 0.62), (x + sway_top * 0.6, y - h * 0.82)],
                 [16 * s, 12 * s, 9 * s, 6 * s])
    cel(cv, trunk, hx("#6a5646"), ink=2.8, vol=0.7)
    grime(cv, trunk, 0.5, 0.1, seed, scale=s)
    # parches de corteza (plátano)
    for i in range(6):
        ty_ = y - 30 * s - i * h * 0.1
        cv.drawOval(skia.Rect.MakeXYWH(x - 9 * s + (i % 2) * 5, ty_, 11 * s, 26 * s), fill(hx("#b8b09a"), 0.55))
    cx0, cy0 = x + sway_top * 0.6, y - h * 0.82
    for ang, ln in ((-52, 150), (38, 160), (-12, 120), (-80, 100), (70, 110)):
        a_ = math.radians(ang - 90)
        br = tube([(cx0, cy0 + 40 * s), (cx0 + math.cos(a_) * ln * s * 0.5, cy0 + 40 * s + math.sin(a_) * ln * s * 0.5),
                   (cx0 + math.cos(a_) * ln * s, cy0 + 40 * s + math.sin(a_) * ln * s)], [6 * s, 4.5 * s, 3 * s])
        cel(cv, br, hx("#5a4636"), ink=2.0, vol=0.5)
    cols = {"green": ["#2f6a3a", "#4a8a3a", "#6aa83a", "#9ac83a"], "autumn": ["#b8502a", "#d8902a", "#e8b83a", "#a8402a"]}[season]
    blobs = []
    for i in range(42):
        ang = rnd.random() * math.tau
        rr = (rnd.random() ** 0.55) * 175 * s
        bx = cx0 + math.cos(ang) * rr * 1.15
        by = cy0 + math.sin(ang) * rr * 0.62 - 10 * s
        # color por altura: arriba claro, abajo oscuro
        hgt = (cy0 - by) / (110 * s)
        ci = max(0, min(3, int(1.6 + hgt * 1.6 + rnd.uniform(-0.7, 0.7))))
        blobs.append((by, bx, cols[ci], rnd.uniform(26, 48) * s, rnd.random() * 6.28))
    blobs.sort(key=lambda b_: -b_[0])        # los de abajo primero
    for by, bx, c, r, ph in blobs:
        sw = wind(t, bx, ph) * 8 * s + math.sin(t * 2.0 + ph) * 2.0 * s
        sw2 = wind(t + 3.1, bx, ph) * 3 * s
        pts = []
        for k in range(10):
            a_ = k / 10 * math.tau
            rr_ = r * (0.92 + 0.10 * math.sin(a_ * 3 + ph) + 0.05 * math.cos(a_ * 2 + ph * 2))
            pts.append((bx + sw + math.cos(a_) * rr_ * 1.15, by + sw2 + math.sin(a_) * rr_ * 0.9))
        p = smooth(pts, True, 0.55)
        cel(cv, p, hx(c), ink=2.0, vol=0.8, d=r * 0.24, hl=0.55, shadow=0.6)
    # sombra / luz derramada bajo la copa
    cv.drawOval(skia.Rect.MakeLTRB(cx0 - 160 * s, cy0 + 60 * s, cx0 + 170 * s, cy0 + 130 * s), fill(hx("#0d1a24"), 0.0))

def wires(cv, pts, c=None, sag=0.12, w=2.4, t=0.0, alpha=0.9):
    """Cable catenario entre puntos con ligera oscilación."""
    c = c or hx("#16141c")
    for i in range(len(pts) - 1):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        mx = (x0 + x1) / 2
        d = abs(x1 - x0) * sag
        p = skia.Path()
        p.moveTo(x0, y0)
        p.quadTo(mx, (y0 + y1) / 2 + d + math.sin(t * 1.3 + i) * 1.4, x1, y1)
        cv.drawPath(p, stroke(c, w, alpha))
        cv.drawPath(p, stroke(hx("#aab6c8"), 0.8, 0.22))

def sidewalk(cv, x0, x1, y0, y1, seed=0):
    """Acera de losas con juntas en perspectiva suave, manchas y chicles."""
    rnd = random.Random(seed)
    base = hx("#9a9aa0")
    lit, mid, sh, deep = tone(base, 0.9)
    g = lin((0, y0), (0, y1), [mix(mid, sh, 0.45), mid, mix(mid, lit, 0.4)], [0, 0.6, 1])
    cv.drawRect(skia.Rect.MakeLTRB(x0, y0, x1, y1), fill(base, shader=g))
    # juntas verticales con leve inclinación (perspectiva)
    sx = 150
    xx = x0 - (x0 % sx)
    while xx < x1:
        line(cv, [(xx, y0), (xx - 30 - (xx - x0) * 0.0, y1)], hx("#1a1620"), 2.0, 0.28)
        xx += sx
    # juntas horizontales
    for f in (0.32, 0.68):
        yy = y0 + (y1 - y0) * f
        cv.drawRect(skia.Rect.MakeLTRB(x0, yy - 1, x1, yy + 1), fill(hx("#1a1620"), 0.22))
    for _ in range(int((x1 - x0) / 55)):
        px = x0 + rnd.random() * (x1 - x0)
        py = y0 + rnd.random() * (y1 - y0)
        cv.drawOval(skia.Rect.MakeXYWH(px, py, rnd.uniform(12, 40), rnd.uniform(3, 8)), fill(hx("#1a1620"), rnd.uniform(0.06, 0.16), blur=2))
    grime(cv, rect(x0, y0, x1 - x0, y1 - y0), 0.22, 0.008, seed + 3)
    grime(cv, rect(x0, y0, x1 - x0, y1 - y0), 0.12, 0.05, seed + 7)

def curb(cv, x0, x1, y, h=22):
    cel(cv, rect(x0, y, x1 - x0, h), hx("#bdb8ae"), ink=2.6, vol=0.5, d=5)
    cv.drawRect(skia.Rect.MakeLTRB(x0, y + h, x1, y + h + 14), fill(hx("#150f1a"), 0.4, blur=4))
    xx = x0
    while xx < x1:
        cv.drawRect(skia.Rect.MakeXYWH(xx, y, 1.6, h), fill(hx("#1a1620"), 0.4))
        xx += 160

def road(cv, x0, x1, y0, y1, seed=0, wet=0.0):
    """Asfalto: gradiente frío, grano, líneas de carril amarillas dobles, desgaste, parches."""
    rnd = random.Random(seed)
    base = hx("#4a4e58")
    g = lin((0, y0), (0, y1), [hx("#3b4048"), hx("#4c5260"), hx("#5a606c")], [0, 0.5, 1])
    cv.drawRect(skia.Rect.MakeLTRB(x0, y0, x1, y1), fill(base, shader=g))
    grime(cv, rect(x0, y0, x1 - x0, y1 - y0), 0.30, 0.007, seed + 1)
    grime(cv, rect(x0, y0, x1 - x0, y1 - y0), 0.16, 0.06, seed + 2)
    # parches y grietas
    for _ in range(int((x1 - x0) / 260)):
        px = x0 + rnd.random() * (x1 - x0)
        py = y0 + 10 + rnd.random() * (y1 - y0 - 20)
        cv.drawOval(skia.Rect.MakeXYWH(px, py, rnd.uniform(60, 190), rnd.uniform(10, 30)), fill(hx("#2a2e36"), 0.35, blur=1.5))
        pth = skia.Path(); pth.moveTo(px, py)
        for k in range(6):
            pth.lineTo(px + (k + 1) * 22, py + rnd.uniform(-9, 9))
        cv.drawPath(pth, stroke(hx("#16141c"), 1.8, 0.5))
    # doble línea amarilla
    ymid = y0 + (y1 - y0) * 0.62
    for dy in (-5, 5):
        dash = skia.DashPathEffect.Make([120, 0], 0)
        cv.drawRect(skia.Rect.MakeLTRB(x0, ymid + dy - 2, x1, ymid + dy + 2), fill(hx("#e8c13a"), 0.9))
    # desgaste de pintura
    for _ in range(int((x1 - x0) / 90)):
        px = x0 + rnd.random() * (x1 - x0)
        cv.drawRect(skia.Rect.MakeXYWH(px, ymid - 8, rnd.uniform(20, 70), 16), fill(hx("#4a4e58"), 0.55))
    # sombra del bordillo sobre el asfalto
    cv.drawRect(skia.Rect.MakeLTRB(x0, y0, x1, y0 + 18), fill(hx("#0c0a16"), 0.4, blur=7))
