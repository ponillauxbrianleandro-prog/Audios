"""UI de juego dibujada por código: botones de mando, anillos de progreso, tarjetas de capítulo, candado, texto con contorno."""
import math, skia, numpy as np
from .util import hex2rgb
from .sprites import C, paint, rad, lin

_FONT_CACHE = {}
def font(size, name="Inter Display Black"):
    key = (name, round(size))
    if key not in _FONT_CACHE:
        tf = skia.Typeface.MakeFromName(name, skia.FontStyle.Bold()) or skia.Typeface.MakeDefault()
        _FONT_CACHE[key] = skia.Font(tf, size)
    return _FONT_CACHE[key]

def text(c, s, x, y, size, fill=(1, 1, 1), stroke=None, shadow=None, align="center", a=1.0, rot=0.0, spacing=0.0, skew=0.0):
    f = font(size); w = f.measureText(s)
    if align == "center": x0 = x - w / 2
    elif align == "right": x0 = x - w
    else: x0 = x
    c.save(); c.translate(x, y); c.rotate(rot); c.skew(skew, 0); c.translate(-x, -y)
    if shadow:
        (sc, off) = shadow; c.drawString(s, x0 + off, y + off, f, paint(sc, a=a * 0.9))
    if stroke:
        (sc, sw) = stroke; p = paint(sc, style=skia.Paint.kStroke_Style, width=sw, a=a); c.drawString(s, x0, y, f, p)
    c.drawString(s, x0, y, f, paint(fill, a=a)); c.restore()

PS = dict(circle="#ff5a6e", triangle="#4fe0a0", square="#ff8ad8", cross="#6ab4ff")
XB = dict(a="#6ad84f", b="#ff5a5a", x="#4f8aff", y="#ffd84f")

def ps_symbol(c, cx, cy, r, kind, col, a=1.0):
    p = paint(col, style=skia.Paint.kStroke_Style, width=r * 0.2, a=a); p.setStrokeJoin(skia.Paint.kRound_Join)
    if kind == "circle": c.drawCircle(cx, cy, r * 0.5, p)
    elif kind == "square": c.drawRoundRect(skia.Rect(cx - r * 0.45, cy - r * 0.45, cx + r * 0.45, cy + r * 0.45), 4, 4, p)
    elif kind == "triangle":
        path = skia.Path(); path.moveTo(cx, cy - r * 0.55); path.lineTo(cx + r * 0.52, cy + r * 0.38); path.lineTo(cx - r * 0.52, cy + r * 0.38); path.close(); c.drawPath(path, p)
    elif kind == "cross":
        c.drawLine(cx - r * 0.42, cy - r * 0.42, cx + r * 0.42, cy + r * 0.42, p); c.drawLine(cx + r * 0.42, cy - r * 0.42, cx - r * 0.42, cy + r * 0.42, p)

def button(c, cx, cy, r, ps_kind, xb_letter, press=0.0, progress=None, a=1.0, glow=(1, 0.4, 0.7)):
    """Par de botones PS / Xbox con pulso de presión y anillo de progreso opcional."""
    sc = 1.0 - 0.14 * press
    for k, (dx, kind) in enumerate([(-r * 1.25, "ps"), (r * 1.25, "xb")]):
        x = cx + dx; c.save(); c.translate(x, cy); c.scale(sc, sc)
        c.drawCircle(0, 0, r * 1.5, paint(glow, a=0.35 * a * (0.4 + press), blur=r * 0.5))
        c.drawCircle(0, 0, r * 1.08, paint((0.02, 0.01, 0.06), a=0.92 * a))
        c.drawCircle(0, 0, r, paint(shader=rad(-r * 0.3, -r * 0.35, r * 1.4, [(0, (0.28, 0.2, 0.42)), (1, (0.07, 0.04, 0.14))]), a=a))
        if kind == "ps": ps_symbol(c, 0, 0, r, ps_kind, hex2rgb(PS[ps_kind]), a)
        else:
            c.drawCircle(0, 0, r * 0.62, paint(hex2rgb(XB[xb_letter.lower()]), a=a)); f = font(r * 0.95); w = f.measureText(xb_letter.upper())
            c.drawString(xb_letter.upper(), -w / 2, r * 0.33, f, paint((0.05, 0.02, 0.1), a=a))
        c.drawCircle(0, 0, r, paint((1, 1, 1), style=skia.Paint.kStroke_Style, width=2.2, a=0.45 * a)); c.restore()
    if progress is not None:
        for dx in (-r * 1.25, r * 1.25):
            oval = skia.Rect(cx + dx - r * 1.28, cy - r * 1.28, cx + dx + r * 1.28, cy + r * 1.28)
            c.drawArc(oval, -90, 360 * progress, False, paint((1, 0.9, 0.5), style=skia.Paint.kStroke_Style, width=r * 0.18, a=a))

def ring(c, cx, cy, r, frac, col=(0.4, 1, 0.6), a=1.0, width=14, back=(0, 0, 0)):
    oval = skia.Rect(cx - r, cy - r, cx + r, cy + r)
    c.drawArc(oval, 0, 360, False, paint(back, style=skia.Paint.kStroke_Style, width=width, a=0.45 * a))
    c.drawArc(oval, -90, 360 * max(frac, 0.001), False, paint(col, style=skia.Paint.kStroke_Style, width=width * 0.8, a=a))

def lock_icon(c, cx, cy, r, col=(1, 0.3, 0.4), a=1.0):
    c.drawRoundRect(skia.Rect(cx - r * 0.6, cy - r * 0.1, cx + r * 0.6, cy + r * 0.75), r * 0.12, r * 0.12, paint(col, a=a))
    sh = skia.Path(); sh.moveTo(cx - r * 0.38, cy - r * 0.1); sh.lineTo(cx - r * 0.38, cy - r * 0.45); sh.quadTo(cx, cy - r * 1.0, cx + r * 0.38, cy - r * 0.45); sh.lineTo(cx + r * 0.38, cy - r * 0.1)
    c.drawPath(sh, paint(col, style=skia.Paint.kStroke_Style, width=r * 0.18, a=a))
    c.drawCircle(cx, cy + r * 0.3, r * 0.1, paint((0.1, 0.02, 0.06), a=a))

def card(c, num, word, W, H, t, a=1.0, y=0.26, pal=("#ff4f9a", "#35e6ff")):
    """Tarjeta de capítulo estilo cartel: número gigante + palabra clave, entra con rebote."""
    k = min(t / 0.25, 1.0); bounce = 1 + 0.18 * math.sin(k * math.pi) * (1 - k); yy = H * y
    c.save(); c.translate(W / 2, yy); c.scale(bounce * (0.6 + 0.4 * k), bounce * (0.6 + 0.4 * k)); c.rotate(-3.5 * (1 - 0.0)); c.translate(-W / 2, -yy)
    text(c, str(num), W * 0.17, yy + 40, 210, fill=hex2rgb(pal[0]), stroke=((0.05, 0.0, 0.12), 14), shadow=(hex2rgb(pal[1]), 12), a=a)
    text(c, word, W * 0.56, yy - 6, 92, fill=(1, 1, 1), stroke=((0.05, 0.0, 0.12), 12), shadow=(hex2rgb(pal[0]), 8), a=a, skew=-0.12)
    c.restore()
