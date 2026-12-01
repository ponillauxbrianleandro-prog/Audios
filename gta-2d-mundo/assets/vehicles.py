"""
assets/vehicles.py -- Autos de Liberty City (vista lateral, derecha por defecto).
Taxi amarillo, sedán, SUV, furgoneta. Ruedas giratorias, luces de freno/faros con halo,
bocina visible (destello + ondas). Todo paramétrico por `kind`, `color`, `scale`.
"""
import math, random
from engine.core import *

KINDS = {
    # roofline y silueta (x, y arriba positivo), long=450
    "sedan": dict(L=440, body=[(-222, 30), (-228, 58), (-216, 84), (-160, 94), (-112, 100), (-72, 156), (46, 158),
                              (118, 104), (196, 90), (224, 66), (224, 30)],
                  glass=[(-98, 106), (-66, 148), (-12, 148), (-12, 106)], glass2=[(0, 106), (0, 148), (44, 148), (104, 108)],
                  wheels=(-136, 138), wr=36),
    "taxi": dict(L=440, body=[(-222, 30), (-228, 58), (-216, 84), (-160, 94), (-112, 100), (-72, 156), (46, 158),
                              (118, 104), (196, 90), (224, 66), (224, 30)],
                 glass=[(-98, 106), (-66, 148), (-12, 148), (-12, 106)], glass2=[(0, 106), (0, 148), (44, 148), (104, 108)],
                 wheels=(-136, 138), wr=36),
    "suv": dict(L=470, body=[(-236, 32), (-242, 70), (-238, 134), (-215, 168), (-80, 176), (60, 178), (140, 120),
                             (210, 104), (238, 76), (238, 32)],
                glass=[(-208, 134), (-196, 166), (-96, 166), (-96, 134)], glass2=[(-80, 134), (-80, 166), (56, 168), (124, 124)],
                wheels=(-150, 150), wr=42),
    "van": dict(L=500, body=[(-250, 34), (-254, 150), (-246, 196), (-200, 204), (110, 204), (166, 150), (232, 112), (250, 80), (250, 34)],
                glass=[(112, 150), (112, 192), (160, 190), (206, 126)], glass2=[(112, 150), (112, 150), (112, 150)],
                wheels=(-150, 160), wr=40),
}

def _wheel(cv, x, y, r, rot):
    cel(cv, oval(x, y, r, r), hx("#16151a"), ink=2.8, vol=0.2, shadow=0.3)
    cel(cv, oval(x, y, r * 0.62, r * 0.62), hx("#aab0bc"), ink=2.0, vol=0.7)
    cv.save()
    cv.translate(x, y)
    cv.rotate(math.degrees(rot))
    for i in range(5):
        cv.rotate(72)
        cv.drawPath(poly([(-2, -r * 0.14), (2, -r * 0.14), (3, -r * 0.55), (-3, -r * 0.55)]), fill(hx("#3a3e48"), 0.9))
    cv.restore()
    cv.drawCircle(x, y, r * 0.14, fill(hx("#2a2c34")))

def car(cv, x, y, kind="sedan", color="#c8d0d8", scale=0.55, face=1, wheel_rot=0.0, brake=False,
        honk=0.0, t=0.0, night_lights=True, lights=True, plate="LIBERTY CITY", seed=0):
    """(x,y) = centro-X del coche, suelo (y). `honk` 0..1 intensidad de bocinazo."""
    kd = KINDS[kind]
    cv.save()
    cv.translate(x, y)
    cv.scale(scale * face, scale)
    cv.translate(0, 0)
    flip = lambda pts: [(px, -py) for px, py in pts]
    body = smooth(flip(kd["body"]), True, 0.36)
    # sombra de contacto + proyectada
    cv.drawOval(skia.Rect.MakeLTRB(-kd["L"] / 2 - 10, -14, kd["L"] / 2 + 36, 20), fill(hx("#150f24"), 0.55, blur=11))
    # carrocería
    col_ = hx(color)
    cel(cv, body, col_, ink=3.6 / max(scale, 0.3) * 0.6, vol=0.75, d=18, hl=0.5)
    grime(cv, body, 0.5, freq=0.04, seed=seed + 2)
    # línea de cintura / reflejo
    cv.save()
    cv.clipPath(body, skia.ClipOp.kIntersect, True)
    waist = skia.Path(); waist.moveTo(-kd["L"] / 2 + 6, -78); waist.quadTo(0, -86, kd["L"] / 2 - 6, -76)
    cv.drawPath(waist, stroke(hx("#ffffff"), 4, 0.35))
    cv.drawPath(waist, stroke(hx("#0c0a18"), 3, 0.25))
    # panel inferior oscuro (sombra del bajo)
    cv.drawRect(skia.Rect.MakeLTRB(-kd["L"] / 2, -52, kd["L"] / 2, -18), fill(hx("#1a1830"), 0.38))
    cv.restore()
    # ventanas
    for key in ("glass", "glass2"):
        pts = kd[key]
        if len(set(pts)) < 3:
            continue
        gp = smooth(flip(pts), True, 0.12)
        g = lin((pts[0][0], -pts[0][1] - 40), (pts[-1][0], -pts[0][1] + 60), [hx("#bfe0e6"), hx("#4a7a8a"), hx("#1a2a3a")], [0, 0.5, 1])
        cv.drawPath(gp, fill((0, 0, 0), shader=g))
        cv.save(); cv.clipPath(gp, skia.ClipOp.kIntersect, True)
        cv.drawPath(poly(flip([(pts[0][0] - 10, pts[0][1]), (pts[0][0] + 28, pts[1][1]), (pts[0][0] + 50, pts[1][1]), (pts[0][0] + 12, pts[0][1])])), fill(hx("#ffffff"), 0.30))
        cv.restore()
        cv.drawPath(gp, stroke(hx("#0e0c16"), 5, 1.0))
    # conductor (silueta)
    if kind != "van":
        cv.drawOval(skia.Rect.MakeXYWH(-6, -138, 36, 40), fill(hx("#150f1c"), 0.75))
    # puertas
    for dx in (-8, 100):
        cv.drawPath(stroke_path([(dx, -102), (dx, -34)]), stroke(hx("#0e0c16"), 2.4, 0.6))
    cel(cv, rrect(60, -88, 22, 5, 2), hx("#2a2c34"), ink=1.2)
    cel(cv, rrect(-70, -88, 22, 5, 2), hx("#2a2c34"), ink=1.2)
    # espejo
    cel(cv, rrect(96, -112, 16, 12, 4), col_, ink=2.0)
    # taxi
    if kind == "taxi":
        cel(cv, rrect(-30, -176, 56, 20, 4), hx("#f2e6a8"), ink=2.6, vol=0.3)
        text(cv, "TAXI", -2, -161, 14, hx("#1a1a22"), align="center")
        glow(cv, -2, -166, 60, hx("#ffe8a0"), 0.35)
        for i in range(10):
            cv.drawRect(skia.Rect.MakeXYWH(-210 + i * 22, -68, 11, 11), fill(hx("#14121a"), 0.9))
            cv.drawRect(skia.Rect.MakeXYWH(-199 + i * 22, -57, 11, 11), fill(hx("#14121a"), 0.9))
    # faros y luces traseras
    hl = hx("#fff3c8")
    fx = kd["L"] / 2 - 8
    cel(cv, rrect(fx - 22, -84, 28, 16, 6), hl, ink=2.2, vol=0.2, shadow=0.2)
    tx = -kd["L"] / 2 + 6
    tc = hx("#ff2a2a") if brake else hx("#a8201c")
    cel(cv, rrect(tx - 6, -86, 16, 20, 5), tc, ink=2.2, vol=0.3, shadow=0.2)
    if lights:
        fl = 1.0 + honk * 1.3
        glow(cv, fx, -76, 120 * fl, hx("#ffe8b0"), 0.45 + 0.4 * honk, core=0.8)
        cone_light(cv, fx + 6, -70, 300, 80, hx("#ffeab8"), 0.16 + 0.22 * honk, ang=0)
    if brake:
        glow(cv, tx, -76, 110, hx("#ff2a2a"), 0.85, core=0.9)
    else:
        glow(cv, tx, -76, 54, hx("#ff3a2a"), 0.35)
    # parachoques
    cel(cv, rrect(fx - 4, -50, 20, 14, 5), hx("#aeb4be"), ink=2.0, vol=0.6)
    cel(cv, rrect(tx - 10, -50, 20, 14, 5), hx("#aeb4be"), ink=2.0, vol=0.6)
    # matrícula
    cel(cv, rrect(-20, -48, 44, 16, 2), hx("#e8e6d8"), ink=1.6, vol=0.2)
    # ruedas
    for wx in kd["wheels"]:
        cv.drawOval(skia.Rect.MakeLTRB(wx - kd["wr"] - 7, -kd["wr"] * 2 + 12, wx + kd["wr"] + 7, 6), fill(hx("#0a0814"), 0.95))
        _wheel(cv, wx, -kd["wr"] + 2, kd["wr"], wheel_rot)
    # bocina: ondas
    if honk > 0.02:
        for i in range(3):
            r = 40 + i * 34 + honk * 14
            a = honk * (0.8 - i * 0.22)
            pa = skia.Path()
            pa.addArc(skia.Rect.MakeLTRB(fx - r + 20, -150 - r * 0.5, fx + r + 20, -150 + r * 0.5), -50, 100)
            cv.drawPath(pa, stroke(hx("#fff3c8"), 5, max(0, a)))
    cv.restore()
    return body

def stroke_path(pts):
    p = skia.Path(); p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    return p

for _k, _c in (("taxi", "#f2c21a"), ("sedan", "#8aa4b8"), ("suv", "#2a2c34"), ("van", "#d8d0c0")):
    pass
asset("vehicle_car", "vehicle", tags=["taxi", "sedan", "suv", "van"],
      params=dict(kind="taxi", color="#f2c21a", scale=0.55, face=1),
      doc="Autos laterales con ruedas animables, luces de freno, faros y bocina visual. kinds: taxi, sedan, suv, van.")(car)
