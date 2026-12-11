"""2D drawing helpers: poster colours (sRGB 0..1 tuples), splines, hard-edged shade planes (shapely), skia canvas with gradient fills."""
from __future__ import annotations

import math

import numpy as np
import skia
from shapely import affinity
from shapely.geometry import Polygon

from .. import palette_gta6 as PAL
from ..strands import lin2oklab, lin_to_srgb, oklab2lin, srgb_to_lin


# ----------------------------------------------------------------------------- colour
def _s(lin):
    return tuple(float(x) for x in np.clip(lin_to_srgb(np.asarray(lin, np.float32)), 0, 1))


def air(t):
    return _s(PAL.air(t))


def deep(t):
    return _s(PAL.deep(t))


PALE = _s(PAL.lin(PAL.PALE_PINK))
ORANGE = _s(PAL.lin(PAL.ACCENT_ORANGE))
BLUE = _s(PAL.lin(PAL.ACCENT_BLUE))
PALM = _s(PAL.palm_core())
INK = (0.10, 0.05, 0.20)                      # darkest value of the cat (eyes, mouth): the poster's deep indigo, never black


def mix(a, b, t):
    """OKLab mix of two sRGB colours."""
    la = lin2oklab(srgb_to_lin(np.array(a, np.float32)))
    lb = lin2oklab(srgb_to_lin(np.array(b, np.float32)))
    return _s(oklab2lin(la * (1 - t) + lb * t))


def lightness(c, dL):
    lab = lin2oklab(srgb_to_lin(np.array(c, np.float32)))
    lab = np.array(lab, np.float64)
    lab[0] = np.clip(lab[0] + dL, 0, 1)
    return _s(oklab2lin(lab))


def shade_of(c, amt=1.0):
    """Cool shadow of a colour: slides toward the poster's violet/indigo (never black) and darkens."""
    return mix(lightness(c, -0.16 * amt), PAL_DEEP_VIOLET, 0.42 * amt)


def light_of(c, amt=1.0):
    """Warm light of a colour: lighter, slides toward pale pink."""
    return mix(lightness(c, 0.06 * amt), PALE, 0.30 * amt)


PAL_DEEP_VIOLET = None  # set below (needs mix)


DARKEST = mix(deep(0.9), PALM, 0.55)          # the poster's own darkest value (palm silhouettes): core shadows, contact shadows, city silhouettes
PAL_DEEP_VIOLET = mix(deep(0.8), DARKEST, 0.50)


# ----------------------------------------------------------------------------- geometry
def catmull(pts, closed=True, n=7, corners=()):
    """Catmull-Rom spline through pts (list of (x, y)); indices in `corners` stay sharp (the spline is cut there). Returns an (m,2) array."""
    P = np.asarray(pts, np.float64)
    N = len(P)
    if N < 3:
        return P
    cs = set(i % N for i in corners)
    out = []
    rng = range(N) if closed else range(N - 1)
    for i in rng:
        p1, p2 = P[i], P[(i + 1) % N]
        p0 = P[(i - 1) % N] if (closed or i > 0) else P[i]
        p3 = P[(i + 2) % N] if (closed or i + 2 < N) else P[(i + 1) % N]
        if i in cs:
            p0 = p1 - (p2 - p1)
        if (i + 1) % N in cs:
            p3 = p2 + (p2 - p1)
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    if not closed:
        out.append(P[-1])
    return np.array(out)


def tube(center, widths, n=8):
    """Closed outline of a variable-width tube along a smooth centreline (list of (x, y)); widths are full widths at each centre point."""
    c = catmull(center, closed=False, n=n)
    w = np.interp(np.linspace(0, 1, len(c)), np.linspace(0, 1, len(widths)), widths)
    d = np.gradient(c, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
    nrm = np.stack([-d[:, 1], d[:, 0]], 1)
    left = c + nrm * (w[:, None] / 2)
    right = c - nrm * (w[:, None] / 2)
    return np.concatenate([left, right[::-1]], 0), c, nrm


def poly(pts):
    p = Polygon(pts)
    return p if p.is_valid else p.buffer(0)


def crescents(shape, light_dir, k_shadow, k_light, simplify=0.0):
    """Hard-edged planes of a rounded form lit from `light_dir` (unit vector pointing TOWARD the light, screen space):
    shadow = shape minus the shape shifted toward the light; light = shape minus the shape shifted away from it. Returns (light, shadow) polygons."""
    s = shape.simplify(simplify) if simplify > 0 else shape
    lx, ly = light_dir
    sh = s.difference(affinity.translate(s, lx * k_shadow, ly * k_shadow))
    li = s.difference(affinity.translate(s, -lx * k_light, -ly * k_light))
    return li, sh


def as_rings(g):
    """Polygon or MultiPolygon -> list of exterior coordinate arrays."""
    if g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [np.array(g.exterior.coords)]
    return [np.array(p.exterior.coords) for p in g.geoms if not p.is_empty]


# ----------------------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg=None):
        self.w, self.h = w, h
        self.surf = skia.Surface(w, h)
        self.cv = self.surf.getCanvas()
        self.cv.clear(skia.ColorTRANSPARENT if bg is None else skia.Color4f(*bg, 1.0))

    @staticmethod
    def _c(c, a=1.0):
        return skia.Color4f(c[0], c[1], c[2], a)

    def _path(self, ring):
        p = skia.Path()
        r = np.asarray(ring)
        p.moveTo(float(r[0][0]), float(r[0][1]))
        for q in r[1:]:
            p.lineTo(float(q[0]), float(q[1]))
        p.close()
        return p

    def fill(self, geom_or_ring, c0, c1=None, angle=90.0, alpha=1.0, blend=None):
        """Fill a polygon (shapely or ring array). Linear gradient c0 -> c1 along `angle` (degrees, 0 = +x, 90 = +y/down) across the bbox."""
        rings = as_rings(geom_or_ring) if hasattr(geom_or_ring, "geom_type") else [np.asarray(geom_or_ring)]
        for ring in rings:
            if len(ring) < 3:
                continue
            pt = skia.Paint(AntiAlias=True)
            if c1 is not None and c1 != c0:
                x0, y0 = ring.min(0)
                x1, y1 = ring.max(0)
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                d = np.array([math.cos(math.radians(angle)), math.sin(math.radians(angle))])
                half = 0.5 * (abs(d[0]) * (x1 - x0) + abs(d[1]) * (y1 - y0)) + 1e-3
                a, b = np.array([cx, cy]) - d * half, np.array([cx, cy]) + d * half
                cols = [self._c(mix(c0, c1, k / 4.0), alpha) for k in range(5)]                 # OKLab-interpolated stops: no muddy mid-tones
                pt.setShader(skia.GradientShader.MakeLinear([skia.Point(*a), skia.Point(*b)], cols, [k / 4.0 for k in range(5)], skia.TileMode.kClamp))
            else:
                pt.setColor4f(self._c(c0, alpha))
            if blend is not None:
                pt.setBlendMode(blend)
            self.cv.drawPath(self._path(ring), pt)

    def stroke(self, pts, c, width, alpha=1.0, round_cap=True):
        pt = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=width, StrokeCap=skia.Paint.kRound_Cap if round_cap else skia.Paint.kButt_Cap,
                        StrokeJoin=skia.Paint.kRound_Join)
        pt.setColor4f(self._c(c, alpha))
        p = skia.Path()
        r = np.asarray(pts)
        p.moveTo(float(r[0][0]), float(r[0][1]))
        for q in r[1:]:
            p.lineTo(float(q[0]), float(q[1]))
        self.cv.drawPath(p, pt)

    def ellipse(self, cx, cy, rx, ry, c0, c1=None, angle=90.0, rot=0.0, alpha=1.0):
        t = np.linspace(0, 2 * math.pi, 40, endpoint=False)
        x, y = rx * np.cos(t), ry * np.sin(t)
        cr, sr = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        ring = np.stack([cx + x * cr - y * sr, cy + x * sr + y * cr], 1)
        self.fill(ring, c0, c1, angle, alpha)

    def rgb(self):
        a = np.array(self.surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kUnpremul_AlphaType), np.float32) / 255.0
        return a
