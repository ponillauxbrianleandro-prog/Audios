"""
engine/core.py  --  Motor de estilo "GTA-IV 2.5D por código"
===========================================================
Todo se dibuja en un espacio de diseño fijo de 1920x1080. El factor de escala S
(env GTA_SCALE, por defecto 1.0) se aplica al crear cada superficie, de modo que
los assets jamás dependen de la resolución final.

Receta visual (ver ESTILO_Y_PIPELINE.md):
  - cel(): relleno pintado con gradiente de volumen + media luna de sombra fría
           + media luna de luz cálida + rim light + tinta de grosor variable
           (más pesada en el lado de la sombra, como el arte oficial de Rockstar).
  - grime(), brick(), etc.: materiales procedurales.
  - glow(): luz aditiva (neón, sol, faros).
  - fog(): perspectiva atmosférica (cada capa lejana vira a azul-gris).
"""
import math, os, random
import numpy as np
import skia

DW, DH = 1920, 1080                      # espacio de diseño
S = float(os.environ.get("GTA_SCALE", "1.0"))
OW, OH = int(round(DW * S)), int(round(DH * S))

# ----------------------------------------------------------------- color utils
def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))

def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))

def mul(a, k):
    return tuple(min(1, max(0, c * k)) for c in a)

def sat(c, k):
    g = 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]
    return tuple(min(1, max(0, g + (x - g) * k)) for x in c)

def col(c, a=1.0):
    return skia.Color4f(c[0], c[1], c[2], a)

WARM = hx("#ffd79a")      # luz de sol baja
COOL = hx("#3a4a8a")      # sombra fría saturada
VIOLET = hx("#4a2f6a")
INK = hx("#120d16")
FOG = hx("#9fb0b4")       # niebla teal-grisácea
GOLD = hx("#e8b83a")

def tone(base, k=1.0):
    """Devuelve (luz, medio, sombra, profunda) a partir de un color base."""
    lit = mix(base, WARM, 0.38 * k)
    lit = tuple(min(1, c * 1.12) for c in lit)
    mid = base
    sh = mix(mul(base, 0.62), COOL, 0.42 * k)
    sh = sat(sh, 1.18)
    deep = mix(mul(sh, 0.55), VIOLET, 0.35)
    return lit, mid, sh, deep

# ----------------------------------------------------------------- superficies
def new_surface(w=DW, h=DH, scale=None):
    sc = S if scale is None else scale
    s = skia.Surface(max(1, int(math.ceil(w * sc))), max(1, int(math.ceil(h * sc))))
    c = s.getCanvas()
    c.scale(sc, sc)
    return s, c

def surf_to_np(surf):
    return surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)   # RGBA uint8

def P(**kw):
    p = skia.Paint(AntiAlias=True)
    for k, v in kw.items():
        getattr(p, "set" + k)(v)
    return p

def fill(c, a=1.0, shader=None, blend=None, blur=0.0):
    p = skia.Paint(AntiAlias=True, Style=skia.Paint.kFill_Style)
    if shader is not None:
        p.setShader(shader)
    else:
        p.setColor4f(col(c, a))
    if blend is not None:
        p.setBlendMode(blend)
    if blur > 0:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p

def stroke(c, w, a=1.0, cap=skia.Paint.kRound_Cap, join=skia.Paint.kRound_Join, blend=None, blur=0.0):
    p = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=w)
    p.setColor4f(col(c, a))
    p.setStrokeCap(cap)
    p.setStrokeJoin(join)
    if blend is not None:
        p.setBlendMode(blend)
    if blur > 0:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p

def lin(p0, p1, colors, pos=None, a=1.0):
    cs = [col(c, a) if len(c) == 3 else skia.Color4f(*c) for c in colors]
    return skia.GradientShader.MakeLinear([skia.Point(*p0), skia.Point(*p1)], cs, pos)

def rad(cx, cy, r, colors, pos=None):
    cs = [col(c[:3], c[3] if len(c) > 3 else 1.0) for c in colors]
    return skia.GradientShader.MakeRadial(skia.Point(cx, cy), r, cs, pos)

# ----------------------------------------------------------------- paths
def poly(pts, closed=True):
    p = skia.Path()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    if closed:
        p.close()
    return p

def smooth(pts, closed=True, tension=0.5):
    """Catmull-Rom -> cúbicas. Formas orgánicas (pelo, telas, hojas)."""
    n = len(pts)
    p = skia.Path()
    if n < 3:
        return poly(pts, closed)
    p.moveTo(*pts[0])
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = pts[(i - 1) % n] if (closed or i > 0) else pts[i]
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        p3 = pts[(i + 2) % n] if (closed or i + 2 < n) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) * tension / 3 * 2 / 2 * 1.0, p1[1] + (p2[1] - p0[1]) * tension / 3 * 2 / 2 * 1.0)
        c2 = (p2[0] - (p3[0] - p1[0]) * tension / 3 * 2 / 2 * 1.0, p2[1] - (p3[1] - p1[1]) * tension / 3 * 2 / 2 * 1.0)
        p.cubicTo(c1[0], c1[1], c2[0], c2[1], p2[0], p2[1])
    if closed:
        p.close()
    return p

def rrect(x, y, w, h, r):
    p = skia.Path()
    p.addRoundRect(skia.Rect.MakeXYWH(x, y, w, h), r, r)
    return p

def rect(x, y, w, h):
    p = skia.Path()
    p.addRect(skia.Rect.MakeXYWH(x, y, w, h))
    return p

def oval(cx, cy, rx, ry):
    p = skia.Path()
    p.addOval(skia.Rect.MakeLTRB(cx - rx, cy - ry, cx + rx, cy + ry))
    return p

def shifted(path, dx, dy):
    m = skia.Matrix()
    m.setTranslate(dx, dy)
    out = skia.Path()
    path.transform(m, out)
    return out

def pdiff(a, b):
    r = skia.Op(a, b, skia.PathOp.kDifference_PathOp)
    return r if r is not None else skia.Path()

def pinter(a, b):
    r = skia.Op(a, b, skia.PathOp.kIntersect_PathOp)
    return r if r is not None else skia.Path()

def punion(a, b):
    r = skia.Op(a, b, skia.PathOp.kUnion_PathOp)
    return r if r is not None else skia.Path()

def tube(pts, radii, smooth_out=True):
    """Cápsula cónica a lo largo de una polilínea -> contorno cerrado y limpio."""
    n = len(pts)
    left, right = [], []
    for i in range(n):
        if i == 0:
            dx, dy = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
        elif i == n - 1:
            dx, dy = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
        else:
            dx, dy = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        L = math.hypot(dx, dy) or 1e-6
        nx, ny = -dy / L, dx / L
        r = radii[i]
        left.append((pts[i][0] + nx * r, pts[i][1] + ny * r))
        right.append((pts[i][0] - nx * r, pts[i][1] - ny * r))
    def cap(c, r, a0, steps=6):
        return [(c[0] + math.cos(a0 - math.pi * k / steps) * r, c[1] + math.sin(a0 - math.pi * k / steps) * r)
                for k in range(1, steps)]
    dx, dy = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
    a_end = math.atan2(dy, dx) + math.pi / 2
    end_cap = cap(pts[-1], radii[-1], a_end)
    dx, dy = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
    a_st = math.atan2(dy, dx) - math.pi / 2
    st_cap = cap(pts[0], radii[0], a_st)
    ring = left + end_cap + right[::-1] + st_cap
    return smooth(ring, True, 0.35) if smooth_out else poly(ring)

# ----------------------------------------------------------------- cel shading
LIGHT = (-0.58, -0.81)       # dirección HACIA la luz (arriba-izquierda), normalizada aprox.

def cel(cv, path, base, L=LIGHT, d=None, ink=2.4, vol=0.55, rim=True, shadow=0.55,
        hl=0.45, inkc=INK, ink_heavy=1.9, fill_shader=None, tint=None):
    """Rellena `path` con el look pintado: volumen + sombra dura + luz dura + rim + tinta."""
    lit, mid, sh, deep = tone(base)
    if tint is not None:
        lit, mid, sh, deep = tint
    b = path.getBounds()
    w, h = max(b.width(), 1), max(b.height(), 1)
    ext = (abs(L[0]) * w + abs(L[1]) * h) * 0.5
    cx, cy = b.centerX(), b.centerY()
    p0 = (cx + L[0] * ext, cy + L[1] * ext)
    p1 = (cx - L[0] * ext, cy - L[1] * ext)
    if d is None:
        d = max(2.5, min(w, h) * 0.17)
    cv.save()
    cv.clipPath(path, skia.ClipOp.kIntersect, True)
    if fill_shader is not None:
        cv.drawPaint(fill(base, shader=fill_shader))
    else:
        g = lin(p0, p1, [mix(mid, lit, vol), mid, mix(mid, sh, vol)], [0, 0.5, 1.0])
        cv.drawPaint(fill(base, shader=g))
    # sombra dura (media luna del lado opuesto a la luz)
    if shadow > 0:
        sc = pdiff(path, shifted(path, L[0] * d, L[1] * d))
        cv.drawPath(sc, fill(sh, shadow))
        sc2 = pdiff(path, shifted(path, L[0] * d * 2.1, L[1] * d * 2.1))
        cv.drawPath(sc2, fill(deep, shadow * 0.55))
    # luz dura
    if hl > 0:
        hc = pdiff(path, shifted(path, -L[0] * d * 0.85, -L[1] * d * 0.85))
        cv.drawPath(hc, fill(lit, hl))
    # rim light cálido sobre el borde iluminado
    if rim:
        rimz = pdiff(path, shifted(path, -L[0] * d * 0.38, -L[1] * d * 0.38))
        cv.save()
        cv.clipPath(rimz, skia.ClipOp.kIntersect, True)
        cv.drawPath(path, stroke(mix(WARM, (1, 1, 1), 0.4), max(1.2, ink * 0.9), 0.85))
        cv.restore()
    cv.restore()
    # tinta
    if ink > 0:
        cv.drawPath(path, stroke(inkc, ink, 0.95))
        # línea más pesada del lado de la sombra
        big = rect(b.left() - 40, b.top() - 40, w + 80, h + 80)
        zone = pdiff(big, shifted(path, L[0] * d * 0.9, L[1] * d * 0.9))
        cv.save()
        cv.clipPath(zone, skia.ClipOp.kIntersect, True)
        cv.drawPath(path, stroke(inkc, ink * ink_heavy, 0.95))
        cv.restore()

def flat(cv, path, c, a=1.0):
    cv.drawPath(path, fill(c, a))

def line(cv, pts, c, w, a=1.0, blur=0.0):
    p = skia.Path()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    cv.drawPath(p, stroke(c, w, a, blur=blur))

# ----------------------------------------------------------------- texturas
_noise_cache = {}
def noise_shader(freq=0.02, octaves=3, seed=1, stitch=None):
    key = (round(freq, 5), octaves, seed)
    if key not in _noise_cache:
        _noise_cache[key] = skia.PerlinNoiseShader.MakeFractalNoise(freq, freq, octaves, seed)
    return _noise_cache[key]

def grime(cv, path, amount=0.35, freq=0.03, seed=3, color=None, scale=1.0):
    """Suciedad / manchas: ruido Perlin recortado al path, convertido en alfa oscura."""
    color = color or hx("#1a1620")
    nz = noise_shader(freq / scale, 4, seed)
    # luminancia -> alfa: a = clamp(k*(r) + off)
    k = 3.2
    m = [0, 0, 0, 0, color[0],
         0, 0, 0, 0, color[1],
         0, 0, 0, 0, color[2],
         k * amount, 0, 0, 0, -k * 0.52 * amount]
    cf = skia.ColorFilters.Matrix(m)
    p = skia.Paint(AntiAlias=True)
    p.setShader(nz)
    p.setColorFilter(cf)
    cv.save()
    cv.clipPath(path, skia.ClipOp.kIntersect, True)
    cv.drawPaint(p)
    cv.restore()

def streaks(cv, x, y, w, h, n, color, a=0.25, seed=0, width=(1, 4)):
    """Chorreaduras verticales (óxido, lluvia sucia en fachadas)."""
    rnd = random.Random(seed)
    for _ in range(n):
        sx = x + rnd.random() * w
        sy = y + rnd.random() * h * 0.5
        ln = rnd.random() * h * 0.6 + 20
        wd = rnd.uniform(*width)
        p = skia.Paint(AntiAlias=True)
        p.setShader(lin((sx, sy), (sx, sy + ln), [color + (a,), color + (0,)]) if False else
                    skia.GradientShader.MakeLinear([skia.Point(sx, sy), skia.Point(sx, sy + ln)],
                                                   [col(color, a), col(color, 0)]))
        cv.drawRect(skia.Rect.MakeXYWH(sx, sy, wd, ln), p)

def glow(cv, x, y, r, c, a=0.8, core=0.0):
    """Luz aditiva con caída suave (neón, sol, faros, farolas)."""
    g = skia.GradientShader.MakeRadial(
        skia.Point(x, y), r,
        [col(c, a), col(c, a * 0.35), col(c, 0)], [0, 0.35, 1])
    p = skia.Paint(AntiAlias=True)
    p.setShader(g)
    p.setBlendMode(skia.BlendMode.kPlus)
    cv.drawCircle(x, y, r, p)
    if core > 0:
        cv.drawCircle(x, y, r * 0.12, fill(mix(c, (1, 1, 1), 0.7), core, blend=skia.BlendMode.kPlus))

def cone_light(cv, x, y, length, spread, c, a=0.4, ang=90):
    """Cono de luz (farola / faro) con gradiente de caída."""
    cv.save()
    cv.translate(x, y)
    cv.rotate(ang - 90)
    path = poly([(0, 0), (-spread, length), (spread, length)])
    g = skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, length)],
                                       [col(c, a), col(c, 0)])
    p = skia.Paint(AntiAlias=True)
    p.setShader(g)
    p.setBlendMode(skia.BlendMode.kPlus)
    p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, spread * 0.12))
    cv.drawPath(path, p)
    cv.restore()

def contact_shadow(cv, x, y, w, h=None, a=0.55):
    """AO de contacto bajo un objeto (óvalo borroso frío)."""
    h = h or w * 0.12
    cv.drawOval(skia.Rect.MakeLTRB(x - w / 2, y - h / 2, x + w / 2, y + h / 2),
                fill(hx("#1b1530"), a, blur=h * 0.55))

def fog_overlay(img_surface_canvas, w, h, color, amount, top_bias=0.0):
    """Perspectiva atmosférica: cubre lo ya dibujado (SrcATop) con niebla."""
    p = skia.Paint()
    p.setColor4f(col(color, amount))
    p.setBlendMode(skia.BlendMode.kSrcATop)
    img_surface_canvas.drawRect(skia.Rect.MakeWH(w, h), p)

def text(cv, s, x, y, size, c, bold=True, a=1.0, align="left", font="Inter-Black", blur=0.0, spacing=0):
    paths = {
        "Inter-Black": "/usr/share/fonts/opentype/inter/Inter-Black.otf",
        "Inter-ExtraBold": "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
        "Inter-Bold": "/usr/share/fonts/opentype/inter/Inter-Bold.otf",
        "Inter-Medium": "/usr/share/fonts/opentype/inter/Inter-Medium.otf",
    }
    tf = _TF.get(font)
    if tf is None:
        tf = skia.Typeface.MakeFromFile(paths.get(font, paths["Inter-Black"])) or skia.Typeface("Arial")
        _TF[font] = tf
    f = skia.Font(tf, size)
    f.setEdging(skia.Font.Edging.kSubpixelAntiAlias)
    wdt = f.measureText(s) + spacing * max(0, len(s) - 1)
    if align == "center":
        x -= wdt / 2
    elif align == "right":
        x -= wdt
    p = fill(c, a, blur=blur)
    if spacing:
        for ch in s:
            cv.drawString(ch, x, y, f, p)
            x += f.measureText(ch) + spacing
    else:
        cv.drawString(s, x, y, f, p)
    return wdt
_TF = {}

# ----------------------------------------------------------------- registry
REGISTRY = {}

def asset(name, kind, tags=(), params=None, doc=""):
    """Decorador: registra un asset paramétrico en el catálogo del mundo."""
    def deco(fn):
        REGISTRY[name] = dict(name=name, kind=kind, tags=list(tags), params=dict(params or {}),
                              doc=doc or (fn.__doc__ or "").strip(), fn=fn,
                              module=fn.__module__)
        return fn
    return deco

# ----------------------------------------------------------------- ruido numpy (viento)
from opensimplex import OpenSimplex
_simplex = OpenSimplex(seed=7)
def wind(t, x=0.0, seed=0.0):
    return _simplex.noise3(x * 0.004, seed, t * 0.55)
