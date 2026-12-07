"""Pintura procedural de entornos (cielo, nubes, rayos, ciudad, agua, palmeras) directo en sRGB.
Cada función devuelve capas (RGB, alpha) para componer con control artístico total."""
from __future__ import annotations
import numpy as np, cv2, skia
from .util import *
from .draw import mask, mask_polys, paint_fill

def over(base, rgb, a):
    a = a[..., None] if a.ndim == 2 else a
    return base * (1 - a) + rgb * a

def sky(W, H, hz, sun, pal, seed=1, t=0.0):
    """Cielo con degradé de 5 tonos, resplandor solar, nubes con subida de luz y rayos."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); sx, sy = sun
    img = gradient_v(H, W, [(0, pal["top"]), (0.20, pal["upper"]), (0.34, pal["mid"]), (0.34 + 0.58 * (hz / H - 0.34), pal["low"]), (hz / H, pal["horizon"]), (1.0, pal["horizon"])])
    rr = np.sqrt((xx - sx) ** 2 + (yy - sy) ** 2)
    glow = np.exp(-(rr / (0.20 * W)) ** 1.15) * 0.62 + np.exp(-(rr / (0.80 * W)) ** 1.0) * 0.30
    img = img + pal["glow"][None, None] * glow[..., None]
    # nubes: campo anisotrópico (estiradas en X) con corte por altura
    cl = cv2.resize(fbm(max(H // 5, 8), max(W // 28, 8), 2.7, seed + 3), (W, H), interpolation=cv2.INTER_CUBIC)
    cl2 = cv2.resize(fbm(max(H // 8, 8), max(W // 46, 8), 2.2, seed + 4), (W, H), interpolation=cv2.INTER_CUBIC)
    dens = smoothstep(0.54, 0.66, 0.6 * cl + 0.4 * cl2)
    band = smoothstep(0.30, 0.38, yy / H) * (1 - smoothstep(hz / H - 0.14, hz / H - 0.02, yy / H))
    dens *= band
    # sombreado: la parte de abajo recibe luz del sol (más cerca del sol = más brillante)
    dy = np.roll(blur(dens, 5), -10, 0) - np.roll(blur(dens, 5), 10, 0)   # >0 = borde inferior
    under = np.clip(dy * 3.5, 0, 1); top = np.clip(-dy * 3.0, 0, 1)
    near_sun = np.exp(-(np.abs(xx - sx) / (0.75 * W)) ** 2)
    cloud_rgb = pal["cloud_dark"][None, None] * (1 - under[..., None] * 0.8) + pal["cloud_lit"][None, None] * (under * near_sun * 1.2 + 0.15)[..., None]
    cloud_rgb = cloud_rgb + pal["cloud_rim"][None, None] * (blur(under, 2) * 0.6)[..., None]
    img = over(img, cloud_rgb, np.clip(dens * 0.92, 0, 1))
    # rayos crepusculares
    th = np.arctan2(yy - sy, xx - sx)
    k = np.random.default_rng(seed).random(512).astype(np.float32); k = np.convolve(np.tile(k, 3), np.ones(5) / 5, "same")[512:1024]
    idx = ((th + np.pi) / (2 * np.pi) * 511).astype(int) % 512
    n1 = k[idx]; ray = smoothstep(0.42, 0.7, n1) * np.exp(-(rr / (0.9 * W)) ** 1.1) * (yy < hz + 0.02 * H)
    img = img + pal["ray"][None, None] * (ray * 0.30)[..., None]
    # disco solar
    disc = smoothstep(0.075 * W, 0.068 * W, rr)
    img = over(img, pal["sun"][None, None] * np.ones_like(img), disc) + pal["sun"][None, None] * (np.exp(-(rr / (0.07 * W)) ** 2) * 0.6)[..., None]
    return np.clip(img, 0, 2.5), ray

def skyline(W, H, hz, pal, seed=2, layers=3, tall=1.0, sun_x=None):
    """Devuelve lista de (rgb, alpha, emis) por capa lejos->cerca."""
    rng = np.random.default_rng(seed); out = []; gap = None if sun_x is None else (sun_x - 70, sun_x + 70)
    cfg = [(0.085 * tall, 22, 52, 0.0), (0.12 * tall, 34, 80, 0.4), (0.17 * tall, 52, 120, 0.7)][:layers] if layers == 3 else [(0.3 * tall, 40, 100, 0.5)]
    for li, (hmax, wmin, wmax, near) in enumerate(cfg):
        fronts, sides, wins = [], [], []
        x = -30
        while x < W + 60:
            bw = int(rng.integers(wmin, wmax)); bh = int(H * rng.uniform(0.02, hmax) * (1.0 + (0.7 if rng.random() < 0.12 else 0)))
            x0, x1, y0, y1 = x, x + bw, hz - bh, hz + 6
            if gap and li < 2 and x1 > gap[0] and x0 < gap[1]: bh = int(bh * 0.25); y0 = hz - bh
            fronts.append([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
            if rng.random() < 0.5:
                tw = int(bw * rng.uniform(0.35, 0.7)); th_ = int(rng.uniform(20, 70) * (1 + near))
                xo = x0 + (bw - tw) // 2; fronts.append([(xo, y0 - th_), (xo + tw, y0 - th_), (xo + tw, y0), (xo, y0)]); wins.append((xo, y0 - th_, xo + tw, y0))
            if rng.random() < 0.4:
                cx = x0 + bw // 2; hh = int(rng.uniform(30, 120)); fronts.append([(cx - 1, y0 - th_ - hh if 'th_' in dir() else y0 - hh), (cx + 2, y0 - hh), (cx + 2, y0), (cx - 1, y0)])
            wins.append((x0, y0, x1, y1)); x += bw + int(rng.integers(-3, 8))
        mf = mask_polys(W, H, fronts)
        # luz de borde del lado del sol: diferencia con desplazamiento
        shift = np.roll(mf, 3, axis=1); edge_l = np.clip(mf - shift, 0, 1)
        top_edge = np.clip(mf - np.roll(mf, 2, axis=0), 0, 1)
        far = 1 - li / max(len(cfg) - 1, 1)  # 1 = más lejano
        base_top = lerp(pal["bld_top"], pal["bld_haze"], far * 0.7)
        base_bot = lerp(pal["bld_bot"], pal["bld_haze"], far * 0.55)
        t = np.clip((np.arange(H, dtype=np.float32) - (hz - H * 0.45)) / (H * 0.45), 0, 1)[:, None, None]
        rgb = (base_top[None, None] * (1 - t) + base_bot[None, None] * t) * np.ones((H, W, 3), np.float32)
        rgb = rgb * (0.88 + 0.24 * fbm(H, W, 2.4, seed + 5 + li)[..., None])
        rgb = rgb + pal["edge"][None, None] * (edge_l * 0.9 + top_edge * 0.5)[..., None] * (1 - 0.3 * far)
        # ventanas: filas encendidas con variación + resplandor
        wm = np.zeros((H, W), np.float32); sx_, sy_ = 7 + 3 * li, 10 + 4 * li
        for (x0, y0, x1, y1) in wins:
            for yv in range(max(y0 + 6, 0), min(y1 - 4, H - 4), sy_):
                row_on = rng.random() < 0.55
                for xv in range(max(x0 + 4, 0), min(x1 - 4, W - 4), sx_):
                    if rng.random() < (0.55 if row_on else 0.12): wm[yv:yv + 2 + li, xv:xv + 3 + (li > 0)] = rng.uniform(0.4, 1.0)
        wm *= mf
        wcol = np.where(rng.random((H, W, 1)) < 0.75, pal["win_warm"][None, None], pal["win_cool"][None, None]).astype(np.float32)
        emis = wcol * wm[..., None] * (1.5 - 0.4 * far) + wcol * blur(wm, 3)[..., None] * 0.7
        out.append((rgb.astype(np.float32), mf, emis.astype(np.float32)))
    return out

def water(W, H, hz, sun, pal, sky_img, city_img=None, seed=7):
    """Agua con degradé, ondas horizontales, columna de brillo solar y reflejo de la ciudad."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); sx, sy = sun
    d = np.clip((yy - hz) / max(H - hz, 1), 0, 1)
    base = lerp(pal["w_far"], pal["w_near"], np.sqrt(d)[..., None])
    # ondas: ruido muy estirado en X, más grueso hacia abajo (perspectiva)
    waves = np.zeros((H, W), np.float32)
    for k, (sh, sw, amp) in enumerate([(220, 6, 1.0), (120, 8, 0.7), (60, 10, 0.45)]):
        n = cv2.resize(fbm(max(H // sh, 8) + 8, max(W // sw, 8), 1.7, seed + k), (W, H), interpolation=cv2.INTER_CUBIC)
        waves += (n - 0.5) * amp
    persp = 0.35 + 1.6 * d
    wy = np.clip(yy + waves * 26 * persp, 0, H - 1)
    # reflejo del cielo/ciudad (volteado) con distorsión por ondas
    ref_src = sky_img if city_img is None else city_img
    my = np.clip(hz - (yy - hz) * 0.9, 0, H - 1).astype(np.float32); mx = np.clip(xx + waves * 70 * persp, 0, W - 1).astype(np.float32)
    refl = cv2.remap(ref_src.astype(np.float32), mx, my, cv2.INTER_LINEAR)
    refl = blur(refl, 2.0)
    fres = 0.25 + 0.55 * (1 - d) ** 1.5
    img = base * (1 - fres[..., None]) + refl * fres[..., None] * 0.9
    # columna de brillo solar: destellos horizontales
    spread = 16 + 150 * d
    col = np.exp(-((xx - sx) / spread) ** 2)
    sp = smoothstep(0.15, 0.6, waves * 1.2 + 0.2 + 0.3 * (fbm(H, W, 1.3, seed + 9) - 0.5))
    glit = col * sp * (1.0 - 0.45 * d) * 2.4
    img = img + pal["sun"][None, None] * glit[..., None] * 1.1 + pal["glow"][None, None] * (col * 0.25 * (1 - d))[..., None]
    am = smoothstep(hz - 1, hz + 2, yy)
    return np.clip(img, 0, 2.5), am

def palm(W, H, base, height, lean=0.15, sway=0.0, seed=0, flip=False, frond_len=0.42):
    """Palmera: máscara del tronco y de las hojas (para silueta con luz de borde)."""
    rng = np.random.default_rng(seed); bx, by = base
    top = (bx + lean * height + sway * 30, by - height)
    ctrl = (bx + lean * height * 0.2, by - height * 0.55)
    def pt(t): return ((1 - t) ** 2 * bx + 2 * (1 - t) * t * ctrl[0] + t ** 2 * top[0], (1 - t) ** 2 * by + 2 * (1 - t) * t * ctrl[1] + t ** 2 * top[1])
    L, R = [], []
    for i in range(24):
        t = i / 23; x, y = pt(t); x2, y2 = pt(min(t + 0.02, 1)); tx, ty = x2 - x, y2 - y; n = np.hypot(tx, ty) + 1e-6
        wd = lerp(0.034 * height, 0.017 * height, t) * (1 + 0.12 * np.sin(t * 60))
        L.append((x - ty / n * wd, y + tx / n * wd)); R.append((x + ty / n * wd, y - tx / n * wd))
    trunk = mask_polys(W, H, [L + R[::-1]])
    def fr(c):
        p = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeCap=skia.Paint.kRound_Cap); p.setColor4f(skia.Color4f(1, 1, 1, 1))
        n = 9
        for k in range(n):
            ang = (k / n) * 2 * np.pi + rng.uniform(-0.2, 0.2) ; ln = frond_len * height * rng.uniform(0.8, 1.15)
            dx, dy = np.cos(ang), np.sin(ang) * 0.55 - 0.15
            ex, ey = top[0] + dx * ln, top[1] + dy * ln + abs(dx) * ln * 0.42
            cx, cy = top[0] + dx * ln * 0.55, top[1] + dy * ln * 0.55 - ln * 0.18
            path = skia.Path(); path.moveTo(*top); path.quadTo(cx, cy, ex, ey)
            p.setStrokeWidth(max(3.0, height * 0.012)); c.drawPath(path, p)
            pm = skia.PathMeasure(path, False); Ls = pm.getLength()
            for j in range(1, 20):
                tt = j / 20 * Ls; ok, pos = pm.getPosTan(tt)[0:2] if False else (True, None)
                res = pm.getPosTan(tt); pos, tan = res[0], res[1]
                for s in (-1, 1):
                    ll = (1 - j / 20) ** 0.7 * ln * 0.26 * rng.uniform(0.7, 1.1)
                    nx, ny = -tan.fY * s, tan.fX * s
                    ex2, ey2 = pos.fX + (nx * 0.8 + tan.fX * 0.35) * ll, pos.fY + (ny * 0.8 + tan.fY * 0.35) * ll + ll * 0.45
                    p.setStrokeWidth(max(1.4, height * 0.0042)); c.drawLine(pos.fX, pos.fY, ex2, ey2, p)
    leaves = mask(W, H, fr)
    if flip:
        trunk = trunk[:, ::-1].copy(); leaves = leaves[:, ::-1].copy()
    return trunk, leaves
