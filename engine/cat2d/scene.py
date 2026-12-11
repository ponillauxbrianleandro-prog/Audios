"""2D GTA VI-poster environment, drawn by code in the same language as the cat (flat shapes + gradients, hard-edged planes, poster ramp colours).
Layers with real parallax: sky gradient, hazy far skyline, blurred translucent mid palms, mid buildings with small windows, a perspective sidewalk/street whose
tile joints converge to the vanishing point (so the ground slides faster near the camera), the cat, and dark blurred foreground palms that cross the frame.
Layers are pre-rendered once as periodic strips and blitted with a scroll offset, so frames are fast and perfectly consistent."""
from __future__ import annotations

import math

import numpy as np
import skia

from . import draw2d as D

W, H = 1080, 1920
TAU = 2 * math.pi


def _surface(w, h):
    return skia.Surface(int(w), int(h))


def _blur_image(img, sigma):
    return img.makeWithFilter(skia.ImageFilters.Blur(sigma, sigma), skia.IRect.MakeWH(img.width(), img.height()), skia.IRect.MakeWH(img.width(), img.height()))[0] if sigma > 0 else img


def _palm(cv, base, top, lean, color, seed, fronds=9, scale=1.0, alpha=1.0):
    rng = np.random.default_rng(seed)
    bx, by = base
    tx, ty = top
    mid = ((bx + tx) / 2 + lean, (by + ty) / 2)
    ring, c, _ = D.tube([(bx, by), mid, (tx, ty)], [34 * scale, 26 * scale, 16 * scale], n=10)
    cv_fill(cv, ring, color, alpha)
    for i in range(fronds):
        a = -math.pi / 2 + (i / (fronds - 1) - 0.5) * 2.9 + rng.uniform(-0.12, 0.12)
        d = np.array([math.cos(a), math.sin(a)])
        L = rng.uniform(190, 280) * scale
        p0 = np.array([tx, ty])
        p1 = p0 + d * L * 0.40 + np.array([0, -28 * scale])
        p2 = p0 + d * L * 0.80 + np.array([0, 18 * scale])
        p3 = p0 + d * L + np.array([0, 78 * scale])
        r, _, _ = D.tube([tuple(p0), tuple(p1), tuple(p2), tuple(p3)], [6 * scale, 30 * scale, 24 * scale, 2 * scale], n=8)
        cv_fill(cv, r, color, alpha)


def cv_fill(cv, ring, color, alpha=1.0):
    p = skia.Path()
    r = np.asarray(ring)
    p.moveTo(float(r[0][0]), float(r[0][1]))
    for q in r[1:]:
        p.lineTo(float(q[0]), float(q[1]))
    p.close()
    pt = skia.Paint(AntiAlias=True)
    pt.setColor4f(skia.Color4f(color[0], color[1], color[2], alpha))
    cv.drawPath(p, pt)


def _rect(cv, x, y, w, h, color, alpha=1.0, r=0):
    pt = skia.Paint(AntiAlias=True)
    pt.setColor4f(skia.Color4f(color[0], color[1], color[2], alpha))
    cv.drawRect(skia.Rect.MakeXYWH(x, y, w, h), pt)


def _grad_rect(cv, x, y, w, h, c0, c1, a0=1.0, a1=1.0):
    pt = skia.Paint(AntiAlias=True)
    pt.setShader(skia.GradientShader.MakeLinear([skia.Point(x, y), skia.Point(x, y + h)], [skia.Color4f(*c0, a0), skia.Color4f(*c1, a1)], [0, 1], skia.TileMode.kClamp))
    cv.drawRect(skia.Rect.MakeXYWH(x, y, w, h), pt)


def _buildings(cv, tile_w, base_y, hmin, hmax, color, win_alpha, seed, win=(14, 20), gap=(0, 10), width=(110, 230)):
    rng = np.random.default_rng(seed)
    x = 0.0
    while x < tile_w:
        w = float(rng.uniform(*width))
        h = float(rng.uniform(hmin, hmax))
        w = min(w, tile_w - x) if tile_w - x < 260 else w
        top = base_y - h
        shade = D.mix(color, D.DARKEST, 0.35)
        _rect(cv, x, top, w, h, color)
        _rect(cv, x + w * 0.62, top, w * 0.38, h, shade, 0.55)                                    # shade plane (the building's far face)
        if rng.random() < 0.5:                                                                      # setback tier
            tw = w * rng.uniform(0.45, 0.7)
            th = h * rng.uniform(0.08, 0.16)
            _rect(cv, x + (w - tw) / 2, top - th, tw, th, color)
        if win_alpha > 0:
            ww, wh = win
            for yy in np.arange(top + 26, base_y - 20, wh * 2.1):
                for xx in np.arange(x + 14, x + w - ww - 8, ww * 2.0):
                    if rng.random() < 0.34:
                        col = D.ORANGE if rng.random() < 0.45 else D.mix(D.PALE, D.air(0.1), 0.2)
                        _rect(cv, xx, yy, ww, wh, col, win_alpha)
        x += w + float(rng.uniform(*gap))
    return


def _strip(draw, tile_w, h, sigma=0.0):
    surf = _surface(tile_w, h)
    cv = surf.getCanvas()
    cv.clear(skia.ColorTRANSPARENT)
    draw(cv)
    img = surf.makeImageSnapshot()
    if sigma > 0:
        s2 = _surface(tile_w, h)
        c2 = s2.getCanvas()
        pt = skia.Paint()
        pt.setImageFilter(skia.ImageFilters.Blur(sigma, sigma, skia.TileMode.kRepeat))
        c2.drawImage(img, 0, 0, skia.SamplingOptions(), pt)
        img = s2.makeImageSnapshot()
    return img


class Scene:
    def __init__(self, horizon=1010, ground=1330):
        self.hz, self.gy = horizon, ground
        c_far = D.mix(D.air(0.62), D.deep(0.55), 0.30)
        c_mid = D.mix(D.air(0.75), D.DARKEST, 0.55)
        # sky: the poster gradient, hot pink at the top to periwinkle at the horizon, with a faint orange glow low (not a sun)
        self.sky = self._sky(horizon)
        self.far = _strip(lambda cv: _buildings(cv, 2400, 640, 160, 420, c_far, 0.30, 11, win=(8, 12), width=(90, 200)), 2400, 700)
        self.palms_mid = _strip(lambda cv: [_palm(cv, (x, 990), (x + l * 0.4, 990 - hh), l, D.mix(D.PALM, D.air(0.5), 0.35), s, 9, 1.0, 0.55)
                                            for x, hh, l, s in ((260, 520, -70, 1), (980, 600, 90, 2), (1650, 480, -60, 3), (2150, 560, 70, 4))], 2400, 1000, sigma=5.0)
        self.mid = _strip(lambda cv: _buildings(cv, 3000, 500, 120, 360, c_mid, 0.55, 23, win=(12, 17), width=(150, 300), gap=(10, 60)), 3000, 520)
        self.fg = _strip(lambda cv: [_palm(cv, (x, 1700), (x + l * 0.5, 1700 - hh), l, D.mix(D.deep(0.92), D.PALM, 0.15), s, 10, 1.55, 0.94)
                                     for x, hh, l, s in ((520, 1200, -150, 5), (2650, 1300, 120, 6))], 3600, 1800, sigma=3.0)

    def _sky(self, hz):
        surf = _surface(W, H)
        cv = surf.getCanvas()
        pt = skia.Paint()
        stops = [0.0, 0.25, 0.5, 0.75, 1.0]
        ts = [0.02, 0.18, 0.36, 0.52, 0.68]
        pt.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, hz)], [skia.Color4f(*D.air(t), 1.0) for t in ts], stops, skia.TileMode.kClamp))
        cv.drawRect(skia.Rect.MakeXYWH(0, 0, W, hz + 2), pt)
        # soft orange-pink bloom low on the horizon (poster glow), painted as a wide translucent ellipse gradient
        pg = skia.Paint()
        pg.setShader(skia.GradientShader.MakeRadial(skia.Point(W * 0.55, hz - 30), 620, [skia.Color4f(*D.ORANGE, 0.30), skia.Color4f(*D.ORANGE, 0.0)], [0, 1], skia.TileMode.kClamp))
        cv.drawRect(skia.Rect.MakeXYWH(0, hz - 650, W, 680), pg)
        return surf.makeImageSnapshot()

    # ------------------------------------------------------------------ drawing
    def _tile(self, cv, img, scroll, y, par, extra_dx=0.0):
        w = img.width()
        x0 = -((scroll * par + extra_dx) % w)
        x = x0
        while x < W:
            cv.drawImage(img, x, y)
            x += w

    def draw_back(self, cv, scroll, cam_y=0.0, tilt=0.0):
        """Everything behind the cat. `scroll` = world distance travelled (px at the cat's ground plane), `cam_y` shifts layers vertically with depth, `tilt` = slow sway."""
        cv.drawImage(self.sky, 0, 0)
        hz = self.hz + cam_y * 0.2
        self._tile(cv, self.far, scroll, hz - 690 + cam_y * 0.1, 0.06, tilt * 30)
        self._tile(cv, self.palms_mid, scroll, hz - 1000 + cam_y * 0.15, 0.14, tilt * 60)
        self._tile(cv, self.mid, scroll, hz - 510 + cam_y * 0.3, 0.30, tilt * 90)
        self._ground(cv, scroll, cam_y)

    def _ground(self, cv, scroll, cam_y):
        hz, gy = self.hz, self.gy
        # far pavement/street band, then the sidewalk where the cat walks
        _grad_rect(cv, 0, hz, W, gy - hz + 80, D.mix(D.air(0.70), D.deep(0.6), 0.3), D.mix(D.air(0.62), D.deep(0.85), 0.5))
        _grad_rect(cv, 0, gy - 26, W, H - gy + 26, D.mix(D.air(0.6), D.DARKEST, 0.62), D.mix(D.deep(1.0), D.DARKEST, 0.8))
        _rect(cv, 0, gy - 30, W, 8, D.light_of(D.air(0.6), 0.8), 0.55)                                 # curb light edge
        # pink reflection sheen under the skyline
        _grad_rect(cv, 0, hz, W, 120, D.air(0.12), D.air(0.45), 0.35, 0.0)
        # tile joints converge to the vanishing point (540, horizon): their screen speed grows with depth below the horizon
        vp = np.array([540.0, hz])
        pitch = 190.0
        k0 = (scroll / pitch)
        for i in range(-6, 14):
            xg = 540 + (i - (k0 % 1.0)) * pitch * 1.0 - 540 + 540            # x on the sidewalk line (y = gy)
            for (ya, yb, a) in ((gy - 26, H, 0.22),):
                xa = vp[0] + (xg - vp[0]) * (ya - hz) / (gy - hz)
                xb = vp[0] + (xg - vp[0]) * (yb - hz) / (gy - hz)
                pth = skia.Path()
                pth.moveTo(xa - 2, ya); pth.lineTo(xa + 2, ya); pth.lineTo(xb + 6, yb); pth.lineTo(xb - 6, yb); pth.close()
                pt = skia.Paint(AntiAlias=True)
                pt.setColor4f(skia.Color4f(*D.deep(0.7), a))
                cv.drawPath(pth, pt)
        # road lane dashes on the far band
        for i in range(-3, 9):
            xg = (i - ((scroll * 0.55 / 300.0) % 1.0)) * 300
            _rect(cv, xg, hz + (gy - hz) * 0.45, 150, 7, D.PALE, 0.35)

    def draw_front(self, cv, scroll, cam_y=0.0, tilt=0.0):
        """Foreground palms: dark, blurred, close to the camera (fast parallax), crossing the frame."""
        self._tile(cv, self.fg, scroll, -70 + cam_y * 1.0, 1.55, tilt * 200)
