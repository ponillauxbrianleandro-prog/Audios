"""Helpers de dibujo vectorial -> máscaras AA para el GBuffer."""
from __future__ import annotations
import numpy as np, skia
from .util import surface, to_np, poly_path, smooth_path

def paint_fill(color=(1, 1, 1, 1)):
    p = skia.Paint(AntiAlias=True, Style=skia.Paint.kFill_Style)
    p.setColor4f(skia.Color4f(*color)); return p

def mask(w, h, fn):
    s = surface(w, h); c = s.getCanvas(); c.clear(skia.ColorTRANSPARENT); fn(c); return to_np(s)[..., 3]

def mask_poly(w, h, pts):
    return mask(w, h, lambda c: c.drawPath(poly_path(pts), paint_fill()))

def mask_polys(w, h, polys):
    def f(c):
        for pts in polys: c.drawPath(poly_path(pts), paint_fill())
    return mask(w, h, f)

def mask_stroke(w, h, pts, width, cap=skia.Paint.kRound_Cap):
    def f(c):
        p = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=width, StrokeCap=cap, StrokeJoin=skia.Paint.kRound_Join)
        p.setColor4f(skia.Color4f(1, 1, 1, 1)); c.drawPath(smooth_path(pts, closed=False), p)
    return mask(w, h, f)

def mask_circle(w, h, cx, cy, r):
    return mask(w, h, lambda c: c.drawCircle(cx, cy, r, paint_fill()))

def mask_rect(w, h, x0, y0, x1, y1):
    return mask(w, h, lambda c: c.drawRect(skia.Rect(x0, y0, x1, y1), paint_fill()))
