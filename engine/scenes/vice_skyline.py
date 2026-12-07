"""Plano 'atardecer Vice City' (vertical): cielo, nubes, rayos, ciudad en 3 capas, puente, agua y palmeras."""
from __future__ import annotations
import numpy as np, cv2
from ..util import *
from ..draw import *
from ..paintenv import *
from ..stylize import tonemap, bloom, split_tone, grunge

PAL = dict(top=hex2rgb("#1d0f55"), upper=hex2rgb("#5a2b9e"), mid=hex2rgb("#d0407f"), low=hex2rgb("#ff5f78"), horizon=hex2rgb("#ff9a58"),
           glow=hex2rgb("#ff8a5a"), sun=hex2rgb("#fff1d6"), ray=hex2rgb("#ffb08a"),
           cloud_dark=hex2rgb("#3a1a6e"), cloud_lit=hex2rgb("#ff8a6b"), cloud_rim=hex2rgb("#ffd7a0"),
           bld_top=hex2rgb("#2a1255"), bld_bot=hex2rgb("#7a2a7e"), bld_haze=hex2rgb("#c04a86"), edge=hex2rgb("#ffa57a"),
           win_warm=hex2rgb("#ffd89a"), win_cool=hex2rgb("#7fe8ff"),
           w_far=hex2rgb("#d9507e"), w_near=hex2rgb("#2a1160"))

def build(W=1080, H=1920, seed=3, sun_x=0.34, horizon=0.585, palms=True, t=0.0):
    hz = int(H * horizon); sun = (int(W * sun_x), int(hz - H * 0.11))
    img, ray = sky(W, H, hz, sun, PAL, seed, t)
    emis_total = np.zeros_like(img)
    layers = skyline(W, H, hz, PAL, seed + 2, 3, sun_x=sun[0])
    # ciudad sobre el cielo (lejos -> cerca), con bruma que se mezcla hacia el color del horizonte
    for i, (rgb, m, em) in enumerate(layers):
        fog = 0.62 - 0.22 * i
        horizon_col = img[min(hz + 1, H - 1), W // 2][None, None]
        rgbf = rgb * (1 - fog) + horizon_col * fog * 0.85
        img = over(img, rgbf, m); emis_total = emis_total * (1 - m[..., None]) + em
    # puente
    deck_y = int(hz + H * 0.010)
    deck = mask_polys(W, H, [[(0, deck_y), (W, deck_y - 5), (W, deck_y + 12), (0, deck_y + 17)]])
    pil = mask_polys(W, H, [[(x, deck_y), (x + 9, deck_y), (x + 9, deck_y + 55), (x, deck_y + 55)] for x in range(30, W, 130)])
    img = over(img, PAL["bld_top"][None, None] * 0.6, np.clip(deck + pil, 0, 1))
    lamps = np.zeros((H, W), np.float32)
    for lx in range(20, W, 62): cv2.circle(lamps, (lx, deck_y - 6), 2, 1.0, -1, cv2.LINE_AA)
    emis_total += PAL["win_warm"][None, None] * blur(lamps, 1.2)[..., None] * 2.2
    city_only = img.copy()
    # agua (refleja cielo+ciudad, incl. emisión)
    refl_src = img + emis_total * 0.6
    wimg, wm = water(W, H, hz, sun, PAL, refl_src, None, seed + 7)
    img = over(img, wimg, wm)
    # reflejo de ventanas en agua: franjas verticales
    em_ref = cv2.resize(blur(emis_total, 1.5), (W, H))
    yy = np.arange(H, dtype=np.float32)
    sm = np.zeros_like(em_ref); dd = np.clip((yy - hz) / (H - hz), 0, 1)
    for k in range(4):
        sm += np.roll(em_ref[::-1], 0, 0)[:H] * 0  # placeholder (mantener simple)
    img = img + cv2.GaussianBlur(np.ascontiguousarray(emis_total[::-1][: H - hz].copy()), (1, 0), 0, sigmaX=0.1) * 0 if False else img
    # palmeras en contraluz
    if palms:
        for (bx, by, ht, lean, fl, sd) in [(-W * 0.04, H + 30, H * 0.46, 0.30, False, 3), (W * 1.03, H + 30, H * 0.36, -0.30, True, 9)]:
            tr, lv = palm(W, H, (bx, by), ht, lean=lean if not fl else -abs(lean), seed=sd)
            sil = np.clip(tr + lv, 0, 1)
            rim = np.clip(sil - np.roll(sil, -4, 1), 0, 1) if not fl else np.clip(sil - np.roll(sil, 4, 1), 0, 1)
            col = PAL["bld_top"][None, None] * 0.35 * np.ones((H, W, 3), np.float32)
            col = col + PAL["cloud_rim"][None, None] * rim[..., None] * 0.9
            img = over(img, col, sil); emis_total = emis_total * (1 - sil[..., None])
    return img, emis_total, dict(sun=sun, hz=hz)

def render(W=1080, H=1920, seed=3, grain=0.018, vign=0.35, **kw):
    img, em, info = build(W, H, seed, **kw)
    lin = srgb2lin(np.clip(img, 0, 1.6)) + em * 1.2
    b = bloom(lin, thr=0.85, sigma=(6, 22, 70), gain=(0.30, 0.35, 0.45), tint=(1.0, 0.72, 0.85))
    out = tonemap(lin + b, 1.15); out = lin2srgb(out)
    out = split_tone(out, hex2rgb("#140a38"), hex2rgb("#b83a86"), hex2rgb("#ffcf9a"), 0.30)
    gr, sc = grunge(H, W, seed + 10)
    yv = luma(out)[..., None]
    out = out * (1 - 0.10 * (1 - gr)[..., None] * (1 - yv * 0.7))
    rng = np.random.default_rng(seed); n = blur(rng.standard_normal((H, W)).astype(np.float32), 0.6) * 1.2
    out = out + n[..., None] * grain
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    out = out * (1 - vign * smoothstep(0.6, 1.5, r))[..., None]
    return np.clip(out, 0, 1), info
