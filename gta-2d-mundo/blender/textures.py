"""
blender/textures.py -- Texturas 2D procedurales (skia) que alimentan los materiales de Blender:
letreros (inglés/cirílico), pantallas/vallas LED tipo Times Square, grafitis, hoja con alfa, decals de suciedad, matrícula.
Se generan una vez en blender/tex/*.png (deterministas por seed).
"""
import os, sys, math, random
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import numpy as np
from PIL import Image
from engine.core import *

TEX = os.path.join(HERE, 'blender', 'tex')
os.makedirs(TEX, exist_ok=True)

def _save(surf, name):
    a = surf_to_np(surf)
    Image.fromarray(a).save(os.path.join(TEX, name))
    return os.path.join(TEX, name)

def sign(name, label, fg, bg, w=1024, h=256, border=True, font='Inter-Black', size=None, sub=None):
    p = os.path.join(TEX, name + '.png')
    if os.path.exists(p): return p
    s, c = new_surface(w, h, scale=1.0)
    c.clear(skia.Color4f(*hx(bg), 1))
    g = lin((0, 0), (0, h), [mix(hx(bg), (1, 1, 1), 0.10), hx(bg), mix(hx(bg), (0, 0, 0), 0.25)])
    c.drawRect(skia.Rect.MakeWH(w, h), fill((0, 0, 0), shader=g))
    if border:
        c.drawRect(skia.Rect.MakeXYWH(10, 10, w - 20, h - 20), stroke(hx(fg), 6, 0.9))
        c.drawRect(skia.Rect.MakeXYWH(22, 22, w - 44, h - 44), stroke(hx(fg), 2, 0.6))
    size = size or (h * (0.5 if sub is None else 0.42))
    wd = text(c, label, w / 2, h * (0.62 if sub is None else 0.54), size, hx(fg), font=font, align='center')
    while wd > w * 0.88 and size > 20:
        size *= 0.92; c.clear(skia.Color4f(*hx(bg), 1)); c.drawRect(skia.Rect.MakeWH(w, h), fill((0, 0, 0), shader=g))
        if border:
            c.drawRect(skia.Rect.MakeXYWH(10, 10, w - 20, h - 20), stroke(hx(fg), 6, 0.9)); c.drawRect(skia.Rect.MakeXYWH(22, 22, w - 44, h - 44), stroke(hx(fg), 2, 0.6))
        wd = text(c, label, w / 2, h * (0.62 if sub is None else 0.54), size, hx(fg), font=font, align='center')
    if sub:
        text(c, sub, w / 2, h * 0.84, h * 0.17, mix(hx(fg), hx(bg), 0.2), font='Inter-Bold', align='center')
    # desgaste/suciedad
    grime(c, rect(0, 0, w, h), 0.6, 0.01, 3)
    return _save(s, name + '.png')

def led_screen(name, seed, w=1024, h=512, headline='', accent='#ffd23d'):
    p = os.path.join(TEX, name + '.png')
    if os.path.exists(p): return p
    rnd = random.Random(seed)
    s, c = new_surface(w, h, scale=1.0)
    c.clear(skia.Color4f(0.03, 0.03, 0.05, 1))
    cols = ['#e63a2e', '#ffd23d', '#2ee6d6', '#ff3d8b', '#4aa8ff', '#f2f2f2', '#6fd83a']
    for i in range(7):
        x, y = rnd.uniform(0, w * 0.6), rnd.uniform(0, h * 0.7)
        c.drawRect(skia.Rect.MakeXYWH(x, y, rnd.uniform(120, 500), rnd.uniform(60, 240)), fill(hx(rnd.choice(cols)), rnd.uniform(0.5, 1.0)))
    for i in range(6):
        c.drawCircle(rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(40, 160), fill(hx(rnd.choice(cols)), 0.55))
    c.drawRect(skia.Rect.MakeXYWH(0, h * 0.62, w, h * 0.38), fill(hx('#0a0a10'), 0.82))
    text(c, headline or rnd.choice(['CRAVE', 'ZIP 72', 'LIBERTY BEER', 'WEAZEL NEWS', 'ECOLA']), w / 2, h * 0.86, h * 0.22, hx(accent), align='center')
    # rejilla LED
    for x in range(0, w, 6): c.drawRect(skia.Rect.MakeXYWH(x, 0, 1.4, h), fill((0, 0, 0), 0.35))
    for y in range(0, h, 6): c.drawRect(skia.Rect.MakeXYWH(0, y, w, 1.4), fill((0, 0, 0), 0.35))
    return _save(s, name + '.png')

def tv_screen(name, seed, w=512, h=288):
    p = os.path.join(TEX, name + '.png')
    if os.path.exists(p): return p
    rnd = random.Random(seed)
    s, c = new_surface(w, h, scale=1.0)
    g = lin((0, 0), (w, h), [hx(rnd.choice(['#2a6f86', '#a8402a', '#2a8a4a', '#6a3a8a'])), hx('#0a0e14')])
    c.drawRect(skia.Rect.MakeWH(w, h), fill((0, 0, 0), shader=g))
    for i in range(4):
        c.drawOval(skia.Rect.MakeXYWH(rnd.uniform(0, w * 0.7), rnd.uniform(0, h * 0.6), rnd.uniform(60, 200), rnd.uniform(40, 120)), fill(hx(rnd.choice(['#ffd9a0', '#e8e0d0', '#7ad0ff'])), 0.55, blur=10))
    c.drawRect(skia.Rect.MakeXYWH(0, h * 0.82, w, h * 0.18), fill(hx('#c82a2a'), 0.9))
    text(c, 'LIVE', 30, h * 0.96, h * 0.14, hx('#ffffff'), align='left')
    return _save(s, name + '.png')

def graffiti(name, seed, w=512, h=256):
    p = os.path.join(TEX, name + '.png')
    if os.path.exists(p): return p
    rnd = random.Random(seed)
    s, c = new_surface(w, h, scale=1.0)
    cols = ['#d63a6a', '#19b6b1', '#e8c13a', '#f2f2f2']
    for k in range(3):
        pth = skia.Path(); x, y = 40, h / 2 + rnd.uniform(-20, 20); pth.moveTo(x, y)
        for i in range(8):
            x += rnd.uniform(40, 60); y += rnd.uniform(-60, 60); y = max(40, min(h - 40, y)); pth.quadTo(x - 25, y + rnd.uniform(-50, 50), x, y)
        c.drawPath(pth, stroke(hx('#0c0a12'), 30 - k * 8, 0.85)); c.drawPath(pth, stroke(hx(rnd.choice(cols)), 20 - k * 6, 0.9))
    return _save(s, name + '.png')

def leaf(name='leaf', seed=1, w=256, h=256):
    p = os.path.join(TEX, name + '.png')
    if os.path.exists(p): return p
    s, c = new_surface(w, h, scale=1.0)
    for i, (cx, ang) in enumerate(((128, 0), (80, -0.5), (176, 0.5))):
        c.save(); c.translate(cx, 235); c.rotate(math.degrees(ang))
        pth = skia.Path(); pth.moveTo(0, 0); pth.cubicTo(-55, -60, -60, -150, 0, -220); pth.cubicTo(60, -150, 55, -60, 0, 0)
        g = lin((0, 0), (0, -220), [hx('#2c5a2a'), hx('#6a9a34'), hx('#9aba44')])
        c.drawPath(pth, fill((0, 0, 0), shader=g))
        c.drawPath(skia.Path().moveTo(0, 0).lineTo(0, -215) if False else pth, stroke(hx('#1a3a1a'), 2, 0.6))
        line(c, [(0, 0), (0, -210)], hx('#c8d88a'), 3, 0.7)
        for k in range(1, 6): line(c, [(0, -k * 34), (-28 + k * 3, -k * 34 - 26)], hx('#c8d88a'), 1.4, 0.45); line(c, [(0, -k * 34), (28 - k * 3, -k * 34 - 26)], hx('#c8d88a'), 1.4, 0.45)
        c.restore()
    return _save(s, name + '.png')

def streak_decal(name='streaks', seed=3, w=512, h=1024):
    p = os.path.join(TEX, name + '.png')
    if os.path.exists(p): return p
    rnd = random.Random(seed)
    s, c = new_surface(w, h, scale=1.0)
    for i in range(70):
        x = rnd.uniform(0, w); y0 = rnd.uniform(0, h * 0.5); ln = rnd.uniform(120, 700); wd = rnd.uniform(2, 14)
        g = skia.GradientShader.MakeLinear([skia.Point(x, y0), skia.Point(x, y0 + ln)], [col(hx('#150f0c'), rnd.uniform(0.25, 0.55)), col(hx('#150f0c'), 0)])
        pp = skia.Paint(AntiAlias=True); pp.setShader(g); pp.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 2.5))
        c.drawRect(skia.Rect.MakeXYWH(x, y0, wd, ln), pp)
    return _save(s, name + '.png')

def plate(name='plate'):
    p = os.path.join(TEX, name + '.png')
    if os.path.exists(p): return p
    s, c = new_surface(512, 256, scale=1.0)
    c.clear(skia.Color4f(0.86, 0.85, 0.78, 1))
    c.drawRect(skia.Rect.MakeXYWH(8, 8, 496, 240), stroke(hx('#1a2a6a'), 8, 1.0))
    text(c, 'LIBERTY CITY', 256, 80, 58, hx('#1a2a6a'), align='center', font='Inter-ExtraBold')
    text(c, '48 HFK 3', 256, 200, 100, hx('#14141a'), align='center')
    return _save(s, name + '.png')

def make_all():
    out = {}
    out['sign_deli'] = sign('sign_deli', '24H DELI & GROCERY', '#ffe0a0', '#2a1f14', sub='FRESH · COFFEE · LOTTO')
    out['sign_sneakers'] = sign('sign_sneakers', 'KICKS & CO.', '#ffd0e4', '#1c1220', sub='SNEAKERS · NEW DROPS')
    out['sign_electronics'] = sign('sign_electronics', 'LIBERTY ELECTRONICS', '#c8f4ff', '#0e1c24', sub='TV · AUDIO · REPAIR')
    out['sign_boutique'] = sign('sign_boutique', 'URBAN THREADS', '#ffe8b0', '#1c1812', sub='FASHION · OUTLET')
    out['sign_pawn'] = sign('sign_pawn', 'GOLD & PAWN', '#ffd870', '#241018', sub='CASH PAID · LOANS')
    out['sign_barber'] = sign('sign_barber', 'BROKER BARBERS', '#d0e4ff', '#10182a', sub='CUTS · SHAVES')
    out['sign_ru1'] = sign('sign_ru1', 'ПРОДУКТЫ', '#f2e6b0', '#7a1a1a', sub='МАГАЗИН 24 ЧАСА')
    out['sign_ru2'] = sign('sign_ru2', 'АПТЕКА', '#e8f2e8', '#1a5a3a', sub='PHARMACY')
    out['sign_gen1'] = sign('sign_gen1', 'CHECK CASHING', '#ffe86a', '#12141a', sub='NO ID NEEDED')
    out['sign_gen2'] = sign('sign_gen2', 'PIZZA & GYROS', '#ffffff', '#a82a1a', sub='SLICE · 1.50')
    out['sign_gen3'] = sign('sign_gen3', 'LAUNDROMAT', '#d8f0ff', '#1a3a6a', sub='WASH · DRY · FOLD')
    out['sign_gen4'] = sign('sign_gen4', 'BAR & GRILL', '#ffd0a0', '#2a1210', sub='COLD BEER')
    for i in range(6): out[f'led{i}'] = led_screen(f'led{i}', 10 + i)
    for i in range(4): out[f'tv{i}'] = tv_screen(f'tv{i}', 20 + i)
    for i in range(3): out[f'graf{i}'] = graffiti(f'graf{i}', 30 + i)
    out['leaf'] = leaf(); out['streaks'] = streak_decal(); out['plate'] = plate()
    return out

if __name__ == '__main__':
    print(len(make_all()), 'texturas')
