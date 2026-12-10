"""Vice-City-at-dusk scenery drawn by code: gradient sky with a banded sun, hazy skyline, art-deco facades with real relief (recessed windows,
frames, cornices, balconies, awnings, neon) lit by the sunset through the sculpt lighting, palms, road. Layers are pre-rendered wide RGBA images that the
shot compositor slides at different speeds (parallax).
"""
from __future__ import annotations

import cv2
import numpy as np
import skia

from .forms.sculpt import Camera, Field
from .materials import Lighting, Palette, shade, tonemap_painterly, srgb2lin, lin2srgb

SKY_TOP, SKY_MID, SKY_LOW, SKY_HOR = (0.20, 0.12, 0.42), (0.62, 0.20, 0.55), (0.98, 0.38, 0.45), (1.0, 0.66, 0.34)
CYAN = (0.25, 0.90, 0.95)


def _vgrad(w, h, stops):
    ys = np.linspace(0, 1, h, dtype=np.float32)
    pos = [p for p, _ in stops]
    img = np.stack([np.interp(ys, pos, [c[i] for _, c in stops]) for i in range(3)], -1)
    return np.repeat(img[:, None, :], w, 1)


def sky(w, h, horizon=0.62, sun_x=0.5, sun_r=0.17, seed=1):
    """Gradient sky + banded retro sun + haze glow. Returns float RGB 0..1 (h,w,3)."""
    img = _vgrad(w, h, [(0, SKY_TOP), (horizon * 0.45, SKY_MID), (horizon * 0.80, SKY_LOW), (horizon, SKY_HOR), (1, SKY_HOR)])
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy, R = sun_x * w, horizon * h - sun_r * h * 1.15, sun_r * h
    d = np.hypot(xx - cx, yy - cy)
    glow = np.exp(-(d / (R * 2.6)) ** 2)[..., None]
    img = img + glow * np.array([0.55, 0.22, 0.10], np.float32)
    disc = d < R
    t = np.clip((yy - (cy - R)) / (2 * R), 0, 1)
    col = np.stack([np.interp(t, [0, 0.5, 1], [1.0, 1.0, 0.95]), np.interp(t, [0, 0.5, 1], [0.92, 0.55, 0.26]), np.interp(t, [0, 0.5, 1], [0.45, 0.35, 0.50])], -1)
    band = ((t > 0.52) & (((t - 0.52) * 11) % 1.0 < (0.12 + (t - 0.52) * 1.15)))           # horizontal slits that widen toward the bottom
    disc = disc & ~band
    a = np.clip((R - d) / 2.0, 0, 1) * (~band)
    img = img * (1 - a[..., None]) + col * a[..., None]
    rng = np.random.default_rng(seed)
    for _ in range(40):                                                                      # a few stars high up
        x, y = int(rng.random() * w), int(rng.random() * h * 0.28)
        img[y:y + 2, x:x + 2] += 0.35 * (1 - y / (h * 0.28))
    return np.clip(img, 0, 1).astype(np.float32)


def skyline(w, h, base_y, seed=2, haze=(0.50, 0.28, 0.62), hmin=0.12, hmax=0.38, lights=True):
    """Far silhouette skyline (RGBA float). Very far buildings may be silhouettes; windows are lit specks."""
    rng = np.random.default_rng(seed)
    surf = skia.Surface(w, h)
    c = surf.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    p = skia.Paint(AntiAlias=True)
    x = -20
    while x < w + 20:
        bw = int(rng.uniform(60, 170))
        bh = int(rng.uniform(hmin, hmax) * h)
        top = base_y - bh
        p.setColor4f(skia.Color4f(haze[0] * rng.uniform(0.85, 1.05), haze[1] * rng.uniform(0.85, 1.05), haze[2] * rng.uniform(0.9, 1.1), 1))
        c.drawRect(skia.Rect(x, top, x + bw, base_y + 5), p)
        if rng.random() < 0.4:
            c.drawRect(skia.Rect(x + bw * 0.25, top - bh * 0.12, x + bw * 0.75, top), p)
        if rng.random() < 0.18:
            c.drawRect(skia.Rect(x + bw * 0.46, top - bh * 0.35, x + bw * 0.54, top), p)
        if lights:
            lp = skia.Paint(AntiAlias=True)
            for _ in range(int(bw * bh / 900)):
                lp.setColor4f(skia.Color4f(1.0, rng.uniform(0.65, 0.85), rng.uniform(0.35, 0.6), rng.uniform(0.45, 0.9)))
                c.drawRect(skia.Rect(x + rng.uniform(4, bw - 6), top + rng.uniform(6, bh - 4), 0, 0).makeOffset(0, 0).makeOutset(0, 0) if False else skia.Rect.MakeXYWH(x + rng.uniform(4, bw - 6), top + rng.uniform(6, bh - 4), 3, 4), lp)
        x += bw + int(rng.uniform(-10, 14))
    a = np.array(surf.makeImageSnapshot(), copy=True)           # RGBA8 (premultiplied)
    return a.astype(np.float32) / 255.0


# ----------------------------------------------------------------------------- relief facades
WALL = [(0.96, 0.60, 0.74), (0.52, 0.86, 0.86), (1.00, 0.74, 0.58), (0.72, 0.62, 0.94), (0.98, 0.84, 0.66)]


def facade_layer(w, h, base_y, seed=5, hmin=0.34, hmax=0.62, wmin=230, wmax=420, haze=0.0, haze_col=(0.62, 0.30, 0.62), light_dir=(0.75, -0.25, 0.6), gap=(6, 40)):
    """Row of art-deco buildings with real depth, shaded by the sculpt lighting. Returns RGBA float (h,w,4)."""
    rng = np.random.default_rng(seed)
    cam = Camera(scale=1.0)
    F = Field(h, w, cam)
    z, mat = F.z, F.mat
    z[:] = -1e9
    mat[:] = 0
    emit = np.zeros((h, w, 3), np.float32)
    x = int(rng.uniform(-60, 0))
    while x < w:
        bw = int(rng.uniform(wmin, wmax))
        bh = int(rng.uniform(hmin, hmax) * h)
        x0, x1, ytop = max(x, 0), min(x + bw, w), base_y - bh
        wall = int(rng.integers(0, len(WALL)))
        z[ytop:base_y, x0:x1] = 0
        mat[ytop:base_y, x0:x1] = wall
        # stepped top (art deco tiers)
        for k in range(int(rng.integers(1, 3))):
            inset = int(bw * (0.12 + 0.1 * k))
            th = int(bh * rng.uniform(0.07, 0.12))
            a0, a1 = max(x + inset, 0), min(x + bw - inset, w)
            if a1 > a0:
                z[ytop - th * (k + 1): ytop - th * k, a0:a1] = 10 + 8 * k
                mat[ytop - th * (k + 1): ytop - th * k, a0:a1] = wall
                ytop_k = ytop - th * (k + 1)
        # cornice
        z[ytop:ytop + 14, x0:x1] = 12
        z[ytop + 14:ytop + 20, x0:x1] = 6
        # window grid with frames, recess, lintel and sill
        cols = max(2, int(bw / 52))
        ww = int(bw / cols * 0.52)
        pitch = bw / cols
        floors = int((bh - 90) / 78)
        for f in range(floors):
            wy0 = ytop + 46 + f * 78
            if wy0 + 54 > base_y - 70:
                break
            for cx_ in range(cols):
                wx0 = int(x + pitch * cx_ + (pitch - ww) / 2)
                wx1 = wx0 + ww
                if wx1 <= 0 or wx0 >= w:
                    continue
                a0, a1 = max(wx0, 0), min(wx1, w)
                z[wy0 - 4:wy0 + 58, max(wx0 - 4, 0):min(wx1 + 4, w)] = 4              # frame
                z[wy0:wy0 + 54, a0:a1] = -12                                          # recessed glass
                mat[wy0:wy0 + 54, a0:a1] = 5
                z[wy0 + 56:wy0 + 62, max(wx0 - 7, 0):min(wx1 + 7, w)] = 9              # sill
                if rng.random() < 0.58:
                    warm = rng.random()
                    c = (1.0, 0.42 + 0.28 * warm, 0.16 + 0.22 * warm) if rng.random() < 0.8 else ((1.0, 0.28, 0.62) if rng.random() < 0.5 else CYAN)
                    emit[wy0 + 2:wy0 + 52, a0:a1] = np.array(c, np.float32) * rng.uniform(0.7, 1.25)
            if f % 3 == 2:                                                            # balcony slab
                z[wy0 + 62:wy0 + 74, x0:x1] = 15
                mat[wy0 + 62:wy0 + 74, x0:x1] = wall
        # vertical pilasters at the sides
        z[ytop + 20:base_y, x0:min(x0 + 14, x1)] = 8
        z[ytop + 20:base_y, max(x1 - 14, x0):x1] = 8
        # ground floor shop: dark opening, awning, neon
        sh0, sh1 = int(x + bw * 0.12), int(x + bw * 0.88)
        a0, a1 = max(sh0, 0), min(sh1, w)
        if a1 > a0:
            z[base_y - 70:base_y, a0:a1] = -16
            mat[base_y - 70:base_y, a0:a1] = 5
            emit[base_y - 64:base_y - 4, a0:a1] = np.array((1.0, 0.55, 0.40) if rng.random() < 0.6 else (0.35, 0.9, 1.0), np.float32) * 0.55
            ramp_h = 26
            for i in range(ramp_h):
                z[base_y - 82 + i, max(sh0 - 10, 0):min(sh1 + 10, w)] = 6 + i * 0.7           # awning slope
            mat[base_y - 82:base_y - 56, max(sh0 - 10, 0):min(sh1 + 10, w)] = 6
        if rng.random() < 0.7:                                                            # neon strip near the top
            ny = ytop + 28
            a0, a1 = max(int(x + bw * 0.2), 0), min(int(x + bw * 0.8), w)
            if a1 > a0:
                z[ny:ny + 8, a0:a1] = 16
                mat[ny:ny + 8, a0:a1] = 7
                emit[ny:ny + 8, a0:a1] = np.array((0.30, 0.95, 1.0) if rng.random() < 0.5 else (1.0, 0.25, 0.65), np.float32) * 1.6
        x += bw + int(rng.uniform(*gap))
    pal = Palette()
    for i, wcol in enumerate(WALL):
        pal.add(name=f"wall{i}", base=wcol, spec=0.05, spec_pow=12, micro=0.05, micro_scale=2.0, vary=0.4, vary_color=tuple(np.array(wcol) * 0.7))
    pal.add(name="glass", base=(0.10, 0.07, 0.20), spec=0.8, spec_pow=60)
    pal.add(name="awning", base=(0.95, 0.30, 0.50), spec=0.1, spec_pow=10, sheen=0.3)
    pal.add(name="neon", base=(0.9, 0.9, 0.9), spec=0.2, spec_pow=20)
    L = Lighting(key_dir=light_dir, key_color=(1.55, 0.88, 0.52), fill_dir=(-0.5, -0.2, 0.6), fill_color=(0.26, 0.14, 0.36), rim_dir=(-0.9, -0.2, 0.1), rim_color=(0.2, 0.55, 0.7),
                 sky=(0.30, 0.16, 0.38), ground=(0.18, 0.09, 0.14), ao_strength=0.9, shadow=True)
    r = shade(F, pal, L)
    rgb = r["rgb"] + emit * 1.4 * (F.mat == 5)[..., None] * 0 + emit
    img = tonemap_painterly(rgb, F.mask, exposure=1.15, painterly=0.0, sat=1.08)
    m = F.mask.astype(np.float32)
    if haze > 0:
        hc = np.array(haze_col, np.float32)
        img = img * (1 - haze) + hc * haze
    return np.dstack([img, m]).astype(np.float32)


def palm_sprite(h=900, seed=1, lean=0.08, col=(0.10, 0.07, 0.22), rim=(1.0, 0.45, 0.60)):
    """Palm tree silhouette with a rim-lit edge (RGBA float). Fronds are curved spines with drooping leaflets."""
    rng = np.random.default_rng(seed)
    w = int(h * 0.9)
    surf = skia.Surface(w, h)
    c = surf.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    base = (w * 0.45, h - 4)
    top = (w * 0.45 + lean * h, h * 0.30)
    for pass_, (cc, off) in enumerate(((rim, 3.0), (col, 0.0))):
        p = skia.Paint(AntiAlias=True)
        p.setColor4f(skia.Color4f(*cc, 1))
        path = skia.Path()
        path.moveTo(base[0] - 11 + off, base[1])
        path.quadTo((base[0] + top[0]) / 2 - 8 + off, (base[1] + top[1]) / 2, top[0] - 4 + off, top[1])
        path.lineTo(top[0] + 4 + off, top[1])
        path.quadTo((base[0] + top[0]) / 2 + 10 + off, (base[1] + top[1]) / 2, base[0] + 12 + off, base[1])
        path.close()
        c.drawPath(path, p)
        for i in range(11):
            ang = -np.pi * 0.95 + i * (np.pi * 0.95 / 5.0) + rng.uniform(-0.1, 0.1)
            L = h * rng.uniform(0.26, 0.38)
            ex, ey = top[0] + np.cos(ang) * L, top[1] + np.sin(ang) * L * 0.55 + L * 0.35 * abs(np.cos(ang))
            mx, my = top[0] + np.cos(ang) * L * 0.55, top[1] + np.sin(ang) * L * 0.55 - L * 0.20
            for j in range(26):
                t = j / 25
                px = (1 - t) ** 2 * top[0] + 2 * (1 - t) * t * mx + t * t * ex
                py = (1 - t) ** 2 * top[1] + 2 * (1 - t) * t * my + t * t * ey
                tx = 2 * (1 - t) * (mx - top[0]) + 2 * t * (ex - mx)
                ty = 2 * (1 - t) * (my - top[1]) + 2 * t * (ey - my)
                n = np.hypot(tx, ty) + 1e-6
                nx, ny = -ty / n, tx / n
                ll = L * 0.17 * (1 - 0.6 * t)
                for sgn in (1, -1):
                    q = skia.Path()
                    q.moveTo(px + off, py)
                    q.lineTo(px + sgn * nx * ll + off + tx / n * ll * 0.3, py + sgn * ny * ll + ll * 0.55 + ty / n * ll * 0.3)
                    q.lineTo(px + tx / n * 6 + off, py + ty / n * 6)
                    q.close()
                    c.drawPath(q, p)
    return np.array(surf.makeImageSnapshot(), copy=True).astype(np.float32) / 255.0


def road(w, h, y0, seed=3):
    """Warm asphalt with sidewalk, curb, reflective gradient. Returns RGB float over rows y0..h (rest transparent)."""
    img = np.zeros((h, w, 4), np.float32)
    rows = h - y0
    side = int(rows * 0.20)
    yy = np.arange(rows, dtype=np.float32)
    tt = (yy / rows)[:, None]
    sidewalk = np.array([0.78, 0.55, 0.72], np.float32)
    asphalt0, asphalt1 = np.array([0.34, 0.18, 0.38], np.float32), np.array([0.16, 0.09, 0.22], np.float32)
    col = np.where((yy < side)[:, None], sidewalk[None] * (0.92 + 0.08 * np.sin(yy[:, None] * 0.0)), asphalt0 * (1 - tt) + asphalt1 * tt)
    img[y0:, :, :3] = col[:, None, :]
    img[y0:, :, 3] = 1.0
    img[y0 + side - 6:y0 + side + 2, :, :3] = np.array([1.0, 0.72, 0.84], np.float32)     # curb highlight
    img[y0 + side + 2:y0 + side + 10, :, :3] = np.array([0.20, 0.10, 0.25], np.float32)   # curb shadow
    rng = np.random.default_rng(seed)
    n = rng.normal(0, 0.012, (rows, w, 1)).astype(np.float32)
    img[y0:, :, :3] = np.clip(img[y0:, :, :3] + n, 0, 1)
    return img


def lane_dashes(w, y, period=420, length=230, thick=12, col=(1.0, 0.82, 0.62)):
    """RGBA strip of lane dashes, periodic horizontally (period px) so it can be scrolled with a modulo."""
    surf = skia.Surface(w, thick + 8)
    c = surf.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    p = skia.Paint(AntiAlias=True)
    p.setColor4f(skia.Color4f(*col, 0.9))
    x = 0
    while x < w:
        c.drawRoundRect(skia.Rect.MakeXYWH(x, 4, length, thick), 4, 4, p)
        x += period
    return np.array(surf.makeImageSnapshot(), copy=True).astype(np.float32) / 255.0
