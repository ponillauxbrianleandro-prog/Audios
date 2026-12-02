"""Mundo del ratón: reutiliza las capas del bosque (zarigueya-demo/render) con composición nueva + fauna amable (mariposa, caracol, mariquita)."""
import math, os, sys
import numpy as np
import skia
import mouse                              # añade zarigueya-demo/render al sys.path
from common import *
import scene, fx


def butterfly(canvas, t):
    x = 1330 - 105 * (t + 0.4) + 38 * math.sin(t * 1.7)
    y = 170 + 34 * math.sin(t * 2.1) + 14 * math.sin(t * 5.3)
    if x < -40 or x > W + 40:
        return
    flap = 0.25 + 0.75 * abs(math.cos(t * 13))
    canvas.save()
    canvas.translate(x, y); canvas.rotate(-8 + 10 * math.sin(t * 2.1))
    for sd in (-1, 1):
        for (ox, oy, rx, ry, c0, c1) in ((14, -9, 17, 14, (255, 236, 120), (240, 190, 60)), (11, 8, 13, 11, (252, 214, 96), (228, 160, 48))):
            p = skia.Paint(AntiAlias=True)
            p.setShader(skia.GradientShader.MakeRadial((sd * ox * flap * .6, oy), max(rx, ry) * 1.2, [col(*c0), col(*c1), col(150, 96, 30)], [0, .6, 1]))
            canvas.drawOval(skia.Rect(sd * ox * flap - rx * flap, oy - ry, sd * ox * flap + rx * flap, oy + ry), p)
        canvas.drawCircle(sd * 12 * flap, -10, 2.6, skia.Paint(AntiAlias=True, Color=col(214, 110, 40, 220)))
    canvas.drawOval(skia.Rect(-2.4, -14, 2.4, 14), skia.Paint(AntiAlias=True, Color=col(52, 36, 24)))
    for sd in (-1, 1):
        canvas.drawLine(sd * 1, -14, sd * 7, -24, skia.Paint(AntiAlias=True, StrokeWidth=1, Color=col(52, 36, 24)))
    canvas.restore()


def snail(canvas, t):
    x = 1105 - 6.0 * t
    y = 592
    canvas.drawOval(skia.Rect(x - 36, y + 2, x + 40, y + 12), blur_paint(4, Color=col(8, 8, 2, 140)))
    bp = skia.Path()
    bp.moveTo(x - 30, y + 8); bp.quadTo(x - 28, y - 6, x - 10, y - 4); bp.quadTo(x + 14, y - 8, x + 30, y - 18 + 2 * math.sin(t * 2))
    bp.quadTo(x + 38, y - 14, x + 36, y + 2); bp.quadTo(x + 34, y + 10, x + 20, y + 9); bp.close()
    g = skia.Paint(AntiAlias=True); g.setShader(skia.GradientShader.MakeLinear([(0, y - 20), (0, y + 10)], [col(214, 190, 150), col(150, 124, 92)]))
    canvas.drawPath(bp, g)
    for sd in (0, 1):                          # antenas con ojitos
        ax_, ay_ = x + 32 + sd * 6, y - 16
        canvas.drawLine(ax_, ay_, ax_ + 5 + sd * 3, ay_ - 17 + 2 * math.sin(t * 3 + sd), skia.Paint(AntiAlias=True, StrokeWidth=2.2, Color=col(176, 148, 112)))
        canvas.drawCircle(ax_ + 5 + sd * 3, ay_ - 17 + 2 * math.sin(t * 3 + sd), 2.4, skia.Paint(AntiAlias=True, Color=col(30, 22, 18)))
    sp = skia.Paint(AntiAlias=True)
    sp.setShader(skia.GradientShader.MakeRadial((x - 10, y - 26), 34, [col(214, 150, 84), col(150, 92, 46), col(78, 46, 26)], [0, .55, 1]))
    canvas.drawCircle(x - 6, y - 14, 22, sp)
    for k in range(4):
        canvas.drawArc(skia.Rect(x - 6 - 20 + k * 5, y - 14 - 20 + k * 5, x - 6 + 20 - k * 5, y - 14 + 20 - k * 5), 30 + k * 40, 250, False,
                       skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.6, Color=col(70, 40, 20, 170)))
    canvas.drawCircle(x - 13, y - 21, 4, skia.Paint(AntiAlias=True, Color=col(255, 240, 210, 130)))


def ladybug(canvas, t):
    x = 392 + 10 * t
    y = 664 + 3 * math.sin(t * 1.2)
    canvas.save(); canvas.translate(x, y); canvas.rotate(-6 + 4 * math.sin(t * 6))
    canvas.drawOval(skia.Rect(-10, 3, 12, 9), blur_paint(2.2, Color=col(8, 8, 2, 150)))
    for i in range(3):
        for sd in (-1, 1):
            w = math.sin(t * 20 + i * 2.1 + (1 if sd > 0 else 0) * math.pi)
            canvas.drawLine(-4 + i * 4, sd * 3, -6 + i * 5 + 3 * w, sd * 9, skia.Paint(AntiAlias=True, StrokeWidth=1.1, Color=col(22, 18, 16)))
    sh = skia.Paint(AntiAlias=True)
    sh.setShader(skia.GradientShader.MakeRadial((-3, -4), 14, [col(255, 112, 88), col(214, 36, 30), col(110, 10, 16)], [0, .5, 1]))
    canvas.drawOval(skia.Rect(-9, -8, 9, 8), sh)
    canvas.drawLine(-9, 0, 9, 0, skia.Paint(AntiAlias=True, StrokeWidth=.9, Color=col(20, 10, 10)))
    for (px, py) in ((-4, -4), (4, -3), (-5, 3.5), (5, 3.5), (0, -1)):
        canvas.drawCircle(px, py, 1.6, skia.Paint(AntiAlias=True, Color=col(18, 12, 12)))
    canvas.drawOval(skia.Rect(8, -4, 14, 4), skia.Paint(AntiAlias=True, Color=col(20, 16, 16)))
    canvas.drawOval(skia.Rect(-6, -6.5, 1, -3), skia.Paint(AntiAlias=True, Color=col(255, 255, 255, 150)))
    canvas.restore()


def insects(canvas, t):
    k = float(smooth(t, 2.0, 2.6)) * (1 - float(smooth(t, 9.3, 9.8)))
    fx.mound(canvas, 1010, 672, k, 0.9)
    if t > 2.4:
        f = t - 2.4
        fx.beetle(canvas, 1002 - 24 * min(f, 6.0), 664 + 4 * float(smooth(f, 0, 0.6)), math.pi + 0.08 * math.sin(f * 4), t, 1.2)
    kw = float(smooth(t, 3.0, 3.8)) * (1 - float(smooth(t, 8.8, 9.4)))
    fx.mound(canvas, 215, 676, float(smooth(t, 2.9, 3.3)) * (1 - float(smooth(t, 9.0, 9.6))), 0.9)
    fx.worm(canvas, 215, 670, kw, t)
