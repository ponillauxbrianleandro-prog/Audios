"""Fondos de calle/estacionamiento con suelo mojado, ciudad en capas, neón y cableado. Paleta intercambiable."""
from __future__ import annotations
import numpy as np, cv2, skia
from ..util import *
from ..draw import *
from ..paintenv import sky, skyline, water, palm, over
from ..stylize import tonemap, bloom, split_tone, grunge
from .vice_skyline import PAL as VPAL

def pal_variant(name):
    P = dict(VPAL)
    if name == "night_neon":
        P.update(top=hex2rgb("#07031a"), upper=hex2rgb("#1b0c4a"), mid=hex2rgb("#5a1a80"), low=hex2rgb("#c2297a"), horizon=hex2rgb("#ff4f8e"), glow=hex2rgb("#ff3d86"), sun=hex2rgb("#ffe0f0"), ray=hex2rgb("#ff62a8"),
                 cloud_dark=hex2rgb("#140836"), cloud_lit=hex2rgb("#a3206b"), cloud_rim=hex2rgb("#ff7ab8"), bld_top=hex2rgb("#0c0626"), bld_bot=hex2rgb("#3b1260"), bld_haze=hex2rgb("#8a2a7e"), edge=hex2rgb("#4fe0ff"),
                 win_warm=hex2rgb("#ffb15a"), win_cool=hex2rgb("#58e4ff"), w_far=hex2rgb("#6a1d6e"), w_near=hex2rgb("#0b0520"), asphalt=hex2rgb("#241238"), neon_a=hex2rgb("#ff2d95"), neon_b=hex2rgb("#35e6ff"))
    elif name == "golden_lot":
        P.update(top=hex2rgb("#35205e"), upper=hex2rgb("#b04a8a"), mid=hex2rgb("#ff6f5e"), low=hex2rgb("#ff9a4a"), horizon=hex2rgb("#ffd07a"), glow=hex2rgb("#ffa24a"), sun=hex2rgb("#fff3d2"), ray=hex2rgb("#ffc27a"),
                 cloud_dark=hex2rgb("#6a2a74"), cloud_lit=hex2rgb("#ff9a5a"), cloud_rim=hex2rgb("#ffe0a8"), bld_top=hex2rgb("#4a2468"), bld_bot=hex2rgb("#b0507a"), bld_haze=hex2rgb("#f07a7a"), edge=hex2rgb("#ffd08a"),
                 win_warm=hex2rgb("#fff0b0"), win_cool=hex2rgb("#9af0ff"), w_far=hex2rgb("#ff9a70"), w_near=hex2rgb("#5a2a7a"), asphalt=hex2rgb("#4a2c5e"), neon_a=hex2rgb("#ff4f9a"), neon_b=hex2rgb("#ffd25a"))
    elif name == "dusk_hwy":
        P.update(top=hex2rgb("#120a3a"), upper=hex2rgb("#3a1a7a"), mid=hex2rgb("#a2307e"), low=hex2rgb("#e4506a"), horizon=hex2rgb("#ff8a58"), glow=hex2rgb("#ff7a5e"), sun=hex2rgb("#ffe6c8"), ray=hex2rgb("#ff9a7a"),
                 cloud_dark=hex2rgb("#2a1060"), cloud_lit=hex2rgb("#d0407f"), cloud_rim=hex2rgb("#ffb090"), bld_top=hex2rgb("#1a0c44"), bld_bot=hex2rgb("#5a2070"), bld_haze=hex2rgb("#b0407e"), edge=hex2rgb("#ff9a7a"),
                 win_warm=hex2rgb("#ffd89a"), win_cool=hex2rgb("#7fe8ff"), w_far=hex2rgb("#c8456e"), w_near=hex2rgb("#1a0c38"), asphalt=hex2rgb("#2a1844"), neon_a=hex2rgb("#ff2d55"), neon_b=hex2rgb("#3a6aff"))
    return P

def asphalt_ground(W, H, hz, P, sky_refl, seed=5, sheen=0.55, sun_x=None):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); d = np.clip((yy - hz) / max(H - hz, 1), 0, 1)
    base = lerp(P["w_far"] * 0.7 + P["asphalt"] * 0.3, P["asphalt"], np.sqrt(d)[..., None])
    sp = fbm(H, W, 1.1, seed); cr = fbm(H, W, 2.0, seed + 1)
    tex = (0.82 + 0.35 * sp[..., None]) * (0.9 + 0.2 * smoothstep(0.45, 0.6, cr)[..., None])
    base = base * tex
    # charcos/reflejo vertical (calle mojada): cielo+luces volteados con estiramiento vertical
    my = np.clip(hz - (yy - hz) * 0.85, 0, H - 1).astype(np.float32)
    rip = (fbm(H, W, 1.6, seed + 2) - 0.5)
    mx = np.clip(xx + rip * 26 * (0.3 + d * 1.5), 0, W - 1).astype(np.float32)
    refl = cv2.remap(sky_refl.astype(np.float32), mx, my, cv2.INTER_LINEAR)
    refl = cv2.GaussianBlur(refl, (0, 0), sigmaX=4, sigmaY=14)
    puddle = smoothstep(0.52, 0.62, fbm(H, W, 2.4, seed + 3)) * 0.65 + 0.35
    fres = sheen * (0.25 + 0.75 * (1 - d) ** 1.4) * puddle
    img = base * (1 - fres[..., None]) + refl * fres[..., None] * 1.15
    return np.clip(img, 0, 2.5), smoothstep(hz - 1, hz + 2, yy)

def neon_sign(W, H, x, y, w, h, col, seed=0, text_bars=4):
    """Cartel de neón (rectángulo con tubos) -> (emis, mask)"""
    rng = np.random.default_rng(seed); em = np.zeros((H, W, 3), np.float32)
    m = mask(W, H, lambda c: c.drawRect(skia.Rect(x, y, x + w, y + h), paint_fill()))
    s = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=max(3, h * 0.07), StrokeCap=skia.Paint.kRound_Cap)
    def tubes(c):
        s.setColor4f(skia.Color4f(1, 1, 1, 1))
        c.drawRoundRect(skia.Rect(x + 6, y + 6, x + w - 6, y + h - 6), 8, 8, s)
        for k in range(text_bars):
            yy_ = y + h * (0.25 + 0.5 * k / max(text_bars - 1, 1)); x0 = x + w * 0.15; x1 = x + w * rng.uniform(0.55, 0.85)
            c.drawLine(x0, yy_, x1, yy_, s)
    tm = mask(W, H, tubes)
    em = col[None, None] * (tm * 2.2 + blur(tm, 6) * 1.6 + blur(tm, 24) * 1.4)[..., None]
    return em.astype(np.float32), m

def build(W, H, kind="night_neon", seed=4, horizon=0.50, sun_x=0.62):
    P = pal_variant(kind); hz = int(H * horizon)
    sun = (int(W * sun_x), int(hz - H * 0.08))
    img, ray = sky(W, H, hz, sun, P, seed)
    em = np.zeros_like(img)
    for i, (rgb, m, e) in enumerate(skyline(W, H, hz, P, seed + 2, 3, tall=1.5 if kind == "night_neon" else 1.0, sun_x=sun[0])):
        fog = 0.55 - 0.2 * i; hc = img[min(hz + 1, H - 1), W // 2][None, None]
        img = over(img, rgb * (1 - fog) + hc * fog * 0.8, m); em = em * (1 - m[..., None]) + e
    # edificios de borde cercanos (muros) con ventanas y neón
    rng = np.random.default_rng(seed + 11)
    for side in (-1, 1):
        wb = int(W * 0.26); x0 = 0 if side < 0 else W - wb; top = int(hz - H * rng.uniform(0.28, 0.42))
        pts = [(x0 - 10, top), (x0 + wb + 10, top + (40 if side < 0 else 0)), (x0 + wb + 10, H), (x0 - 10, H)]
        m = mask_polys(W, H, [pts])
        shade = lerp(P["bld_top"], P["bld_bot"], np.clip((np.arange(H)[:, None, None] - top) / (H - top), 0, 1))
        brick = (0.82 + 0.3 * fbm(H, W, 1.3, seed + 20)[..., None]) * np.ones((H, W, 3), np.float32)
        yy_, xx_ = np.mgrid[0:H, 0:W]
        courses = (((yy_ // 14) % 2) * 0.0 + (np.sin(yy_ * np.pi / 7) > 0.92) * 0.25).astype(np.float32)[..., None]
        streak = cv2.resize(fbm(max(H // 3, 8), max(W // 40, 8), 2.0, seed + 33), (W, H), interpolation=cv2.INTER_CUBIC)
        col = shade * brick * (1 - courses * 0.5) * (0.78 + 0.45 * streak[..., None])
        floors = ((np.arange(H)[:, None] % 54) < 3).astype(np.float32)[..., None]; col = col * (1 - 0.35 * floors)
        edge = np.clip(m - np.roll(m, 5 * side * -1, 1), 0, 1)
        col = col + P["edge"][None, None] * edge[..., None] * 0.55
        img = over(img, col, m)
        # ventanas del muro
        wm = np.zeros((H, W), np.float32)
        for yv in range(top + 40, hz + int(H * 0.2), 54):
            row_on = rng.random() < 0.7
            for xv in range(x0 + 22, x0 + wb - 30, 36):
                if rng.random() < (0.6 if row_on else 0.12): wm[yv:yv + 28, xv:xv + 18] = rng.uniform(0.3, 1.0)
        wcol = np.where(rng.random((H, W, 1)) < 0.6, P["win_warm"][None, None], P["win_cool"][None, None])
        em = em * (1 - m[..., None]) + wcol * (wm * m)[..., None] * 1.6 + wcol * blur(wm * m, 8)[..., None] * 0.9
        if kind != "golden_lot":
            sy = int(hz + H * rng.uniform(-0.02, 0.1)); e_, m_ = neon_sign(W, H, x0 + (30 if side < 0 else wb - 200), sy, 170, 70, P["neon_a"] if side < 0 else P["neon_b"], seed + side)
            em = em + e_
    ground_src = img + em * 0.7
    gimg, gm = asphalt_ground(W, H, hz, P, ground_src, seed + 30, sheen=0.62 if kind != "golden_lot" else 0.4)
    img = over(img, gimg, gm)
    # reflejos de neón/ventanas en el suelo (columnas verticales difusas)
    refl_em = cv2.remap(em.astype(np.float32), *[m.astype(np.float32) for m in np.meshgrid(np.arange(W, dtype=np.float32), np.clip(hz - (np.arange(H, dtype=np.float32) - hz) * 0.9, 0, H - 1))], cv2.INTER_LINEAR)
    refl_em = cv2.GaussianBlur(refl_em, (0, 0), sigmaX=5, sigmaY=22) * (gm[..., None]) * 0.55
    em = em + refl_em * (np.arange(H, dtype=np.float32)[:, None, None] > hz)
    # líneas de carril en perspectiva
    vp = (W * 0.52, hz)
    lanes = np.zeros((H, W), np.float32)
    for off in (-1.2, 0.0, 1.2):
        pts = [(vp[0] + off * 4, hz + 2), (vp[0] + off * 4 + 4, hz + 2), (vp[0] + off * W * 0.55 + 20, H), (vp[0] + off * W * 0.55 - 20, H)]
        if off == 0.0:
            for k in range(0, 14):
                t0 = (k / 14) ** 2.0; t1 = ((k + 0.45) / 14) ** 2.0
                a = (vp[0] + 3 + 0 * W * t0, hz + (H - hz) * t0); b = (vp[0] + 3, hz + (H - hz) * t1)
                wd0, wd1 = 2 + 22 * t0, 2 + 22 * t1
                lanes = np.maximum(lanes, mask_polys(W, H, [[(a[0] - wd0, a[1]), (a[0] + wd0, a[1]), (b[0] + wd1, b[1]), (b[0] - wd1, b[1])]]))
    img = over(img, P["horizon"][None, None] * 0.75 + P["win_warm"][None, None] * 0.15, lanes * 0.5 * gm)
    # postes + cableado
    for px, ph, pw in [(int(W * 0.30), 0.38, 9), (int(W * 0.78), 0.30, 7)]:
        top = int(hz - H * ph)
        pole = mask_polys(W, H, [[(px - pw, top), (px + pw, top), (px + pw * 1.8, hz + int(H * 0.12)), (px - pw * 1.8, hz + int(H * 0.12))]])
        arm = mask_polys(W, H, [[(px - 90, top + 18), (px + 90, top + 10), (px + 90, top + 22), (px - 90, top + 30)]])
        img = over(img, P["bld_top"][None, None] * 0.3, np.clip(pole + arm, 0, 1))
        for k, ox in enumerate((-80, 0, 80)):
            cv2.circle(em, (px + ox, top + 28), 3, (0.0, 0.0, 0.0), -1)
        em[top + 22: top + 34, px - 86: px - 70] += P["win_warm"] * 1.8
    wires = np.zeros((H, W), np.float32)
    for k in range(5):
        x0_, y0_ = 0, int(hz - H * (0.34 - k * 0.012)); x1_, y1_ = W, int(hz - H * (0.28 - k * 0.012))
        pts = np.array([[x, (1 - x / W) * y0_ + (x / W) * y1_ + 90 * np.sin(np.pi * x / W) * (1 + 0.2 * k)] for x in range(0, W + 8, 8)], np.int32)
        cv2.polylines(wires, [pts], False, 1.0, 2, cv2.LINE_AA)
    img = over(img, P["bld_top"][None, None] * 0.2, wires * 0.85)
    return img, em, dict(hz=hz, sun=sun, P=P)

def grade(img, em, P, seed=1, exposure=1.1, bloom_tint=(1.0, 0.75, 0.9), grain=0.018, vign=0.4, tone=None, saturation=1.0):
    H, W = img.shape[:2]
    lin = srgb2lin(np.clip(img, 0, 1.6)) + em
    b = bloom(lin, thr=0.8, sigma=(6, 22, 70), gain=(0.32, 0.36, 0.5), tint=bloom_tint)
    out = lin2srgb(tonemap(lin + b, exposure))
    if tone is not None: out = split_tone(out, *tone, 0.3)
    yv = luma(out)[..., None]; out = np.clip(yv + (out - yv) * saturation, 0, 1)
    gr, sc = grunge(H, W, seed + 10); out = out * (1 - 0.10 * (1 - gr)[..., None] * (1 - yv * 0.7))
    rng = np.random.default_rng(seed); n = blur(rng.standard_normal((H, W)).astype(np.float32), 0.6) * 1.2
    out = out + n[..., None] * grain
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    out = out * (1 - vign * smoothstep(0.6, 1.5, r))[..., None]
    return np.clip(out, 0, 1)
