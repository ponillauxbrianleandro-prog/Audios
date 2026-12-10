#!/usr/bin/env python
"""ep002 - the new look of the channel: a fat fluffy cat (owner's cat, GTA VI palette) drawn 100 % by code, 9:16 Short, silent, ~25 s.

  python build.py layers                      # pre-render the scenery layers (once)
  python build.py still <shot> <t> [q]        # one frame of a shot (q = resolution factor, 0.5 -> 540x960), for checking
  python build.py render [q] [--workers 4] [--frames a:b]   # all frames (resumable: existing PNGs are skipped)
  python build.py assemble [q]                # ffmpeg -> final.mp4
Shots: 1 portrait (0-5 s) | 2 side trot (5-14 s) | 3 three-quarter trot toward camera (14-20 s) | 4 portrait + end card (20-25 s)
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

os.environ.setdefault("NUMBA_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import cv2
import numpy as np
import skia

from engine import fur as FU, strands as ST, vicecity as VC
from engine.forms import animal as AN
from engine.forms.sculpt import Camera, Field
from engine.materials import Lighting, Palette, shade, tonemap_painterly

W, H, FPS = 1080, 1920, 30
CACHE = ROOT / "cache" / "ep002"
FRAMES_PER_SHOT = [150, 270, 180, 150]
SHOT_START = np.cumsum([0] + FRAMES_PER_SHOT)
N_FRAMES = int(SHOT_START[-1])
GROUND_Y = 1267                                         # building base line in the scenery layers
AURORA = [(0, (0.72, 1.0, 0.55)), (0.3, (0.15, 0.92, 0.80)), (0.62, (0.30, 0.45, 0.98)), (1, (0.62, 0.15, 0.62))]


def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def lerp(a, b, t):
    return a + (b - a) * t


# ----------------------------------------------------------------------------- scenery layers
def make_layers():
    CACHE.mkdir(parents=True, exist_ok=True)
    t = time.time()
    np.save(CACHE / "sky.npy", VC.sky(1500, H, horizon=0.60, sun_x=0.52, sun_r=0.14).astype(np.float16))
    np.save(CACHE / "far.npy", VC.skyline(2600, H, GROUND_Y - 120, seed=2, haze=(0.56, 0.30, 0.66), hmin=0.10, hmax=0.30).astype(np.float16))
    np.save(CACHE / "far2.npy", VC.skyline(3000, H, GROUND_Y - 40, seed=9, haze=(0.42, 0.20, 0.55), hmin=0.12, hmax=0.34).astype(np.float16))
    np.save(CACHE / "mid.npy", VC.facade_layer(5200, H, GROUND_Y, seed=5, hmin=0.17, hmax=0.30, haze=0.28, wmin=240, wmax=430).astype(np.float16))
    # palms: sprites at irregular positions on a long strip
    strip = np.zeros((H, 6400, 4), np.float32)
    rng = np.random.default_rng(4)
    x = 150
    k = 0
    while x < 6000:
        sp = VC.palm_sprite(int(rng.uniform(780, 980)), seed=k, lean=rng.uniform(-0.12, 0.12))
        h_, w_ = sp.shape[:2]
        y0 = GROUND_Y + 40 - h_
        sub = strip[y0:y0 + h_, x:x + w_]
        a = sp[..., 3:4]
        n = min(sub.shape[1], w_)
        sub[:, :n, :3] = sub[:, :n, :3] * (1 - a[:, :n]) + sp[:, :n, :3] * a[:, :n]
        sub[:, :n, 3:4] = np.maximum(sub[:, :n, 3:4], a[:, :n])
        x += int(rng.uniform(900, 1500))
        k += 1
    np.save(CACHE / "palms.npy", strip.astype(np.float16))
    road = VC.road(1500, H, GROUND_Y)
    np.save(CACHE / "road.npy", road.astype(np.float16))
    np.save(CACHE / "dashes.npy", VC.lane_dashes(2400, 0).astype(np.float16))
    print("layers", round(time.time() - t, 1), "s")


_L = {}


def layers():
    if not _L:
        for n in ("sky", "far", "far2", "mid", "palms", "road", "dashes"):
            _L[n] = np.load(CACHE / f"{n}.npy", mmap_mode="r")
    return _L


def crop_wrap(layer, x0, w, y0=0, h=None):
    Wl = layer.shape[1]
    h = layer.shape[0] if h is None else h
    x0 = int(x0) % Wl
    if x0 + w <= Wl:
        return np.asarray(layer[y0:y0 + h, x0:x0 + w], np.float32)
    return np.concatenate([np.asarray(layer[y0:y0 + h, x0:], np.float32), np.asarray(layer[y0:y0 + h, :w - (Wl - x0)], np.float32)], 1)


def over(base, rgba):
    a = rgba[..., 3:4]
    return base * (1 - a) + rgba[..., :3] * a


# ----------------------------------------------------------------------------- shots
class Shot:
    def __init__(self, idx):
        self.idx = idx
        self.n = FRAMES_PER_SHOT[idx - 1]
        self.t0 = SHOT_START[idx - 1] / FPS


def cam_for(shot: int, tl: float, q: float):
    """Camera and cat placement for a shot at local time tl (seconds). Returns dict."""
    d = FRAMES_PER_SHOT[shot - 1] / FPS
    u = ease(tl / d)
    if shot == 1:
        return dict(gait="idle", yaw=lerp(-0.80, -0.62, u), pitch=0.05, scale=lerp(26, 31, u), focus=(31, 41), screen=(560, 930), crop=(0, 120, 1080, 1920), speed=0.0, density=lerp(5.5, 7.0, u), blur=9, zoom=1.0)
    if shot == 2:
        return dict(gait="trot", yaw=lerp(-0.18, -0.34, u), pitch=0.03, scale=lerp(12.0, 13.2, u), focus=(0, 0), screen=(500, 1510), crop=(0, 560, 1080, 1760), speed=1.0, density=1.15, blur=0, zoom=1.0)
    if shot == 3:
        return dict(gait="trot", yaw=lerp(-0.98, -0.80, u), pitch=0.02, scale=lerp(14.0, 16.5, u), focus=(0, 0), screen=(500, 1600), crop=(0, 460, 1080, 1780), speed=0.62, density=1.5, blur=0, zoom=lerp(1.0, 1.12, u))
    return dict(gait="idle", yaw=lerp(-0.55, -0.72, u), pitch=0.04, scale=lerp(30, 27, u), focus=(31, 41), screen=(560, 880), crop=(0, 100, 1080, 1920), speed=0.0, density=6.0, blur=9, zoom=1.0)


def blink_val(shot, tl):
    times = {1: (1.7, 3.8), 4: (1.3, 3.2)}.get(shot, (2.0, 5.0, 7.5))
    v = 0.0
    for tb in times:
        x = (tl - tb) / 0.09
        if -1 < x < 2.2:
            v = max(v, float(np.clip(1 - abs(x - 0.6) / 1.2, 0, 1)) ** 0.8)
    return v


class CatRenderer:
    def __init__(self):
        self.pal = Palette()
        for nm, base in (("fur", (0.52, 0.18, 0.42)), ("eye", (0.95, 0.93, 0.95)), ("iris", (0.2, 0.2, 0.2)), ("nose", (0.34, 0.27, 0.42)), ("mouth", (0.22, 0.14, 0.30)),
                         ("inner", (1.0, 0.78, 0.88)), ("pad", (0.5, 0.3, 0.4)), ("lid", (0.62, 0.22, 0.46))):
            self.pal.add(name=nm, base=base, spec=0.9 if nm == "eye" else 0.1, spec_pow=120 if nm == "eye" else 20, sss=0.3)
        self.light = Lighting(key_dir=(0.7, -0.25, 0.55), key_color=(1.18, 0.78, 0.56), fill_dir=(-0.5, -0.1, 0.6), fill_color=(0.30, 0.16, 0.34), rim_dir=(-0.8, -0.3, -0.3),
                              rim_color=(0.25, 0.7, 0.8), sky=(0.28, 0.15, 0.34), ground=(0.20, 0.08, 0.12), ao_strength=0.8)
        rest = Field(300, 300, Camera(scale=3))
        S0 = AN.build_cat(rest, AN.CatParams(), AN.cat_pose(0.0, "idle"))
        P = FU.Patch
        self.patches = [
            P("body", ["chest", "belly", "hips", "shoulderL", "shoulderR", "thighL", "thighR"], 70000, (2.6, 4.6), 0.30, role="coat", spec=0.08),
            P("bodyfine", ["chest", "belly", "hips", "shoulderL", "shoulderR", "thighL", "thighR"], 80000, (3.2, 5.5), 0.10, role="coat", spec=0.3),
            P("neck", ["neck"], 22000, (3.2, 5.2), 0.22, role="ruff"),
            P("head", ["skull", "cheekL", "cheekR", "browpadL", "browpadR"], 40000, (1.8, 3.4), 0.16, role="face", m=4, spec=0.12),
            P("eyering", ["skull", "browpadL", "browpadR", "cheekL", "cheekR"], 30000, (0.5, 0.9), 0.07, role="face", m=3, spec=0.05, hole=0.9),
            P("muzzle", ["muzzle", "chin"], 10000, (0.9, 1.6), 0.10, role="face", m=3, spec=0.1),
            P("ears", ["earL", "earR", "earinnerL", "earinnerR"], 10000, (1.3, 2.6), 0.10, role="ear", m=4),
            P("legs", ["legLF", "legRF", "legLH", "legRH", "footLH", "footRH"], 40000, (2.2, 4.6), 0.22, role="leg", spec=0.1),
            P("paws", ["pawLF", "pawRF", "pawLH", "pawRH"], 9000, (0.9, 1.8), 0.12, role="leg", m=3),
            P("tail", ["tail"], 30000, (3.6, 6.5), 0.22, role="tail", m=6, spec=0.1),
        ]
        self.coats = {}
        self.S0 = S0

    def coat(self, density):
        key = round(float(density), 1)
        if key not in self.coats:
            self.coats[key] = FU.Coat(self.S0, self.patches, (0, 0, 0), np.eye(3, dtype=np.float32), density=key)
        return self.coats[key]

    def render(self, shot, tl, q):
        c = cam_for(shot, tl, q)
        gt = tl + (0 if shot != 3 else 3.3)                       # gait time (shot 3 continues the stride in a new phase)
        x0, y0, x1, y1 = [int(v * q) for v in c["crop"]]
        cw, ch = x1 - x0, y1 - y0
        sc = c["scale"] * q
        cam = Camera(yaw=c["yaw"], pitch=c["pitch"], scale=sc, cx=0, cy=0)
        fx, fy = c["focus"]
        qf = cam.project(np.array([[fx, fy, 0]], np.float32))[0]
        cam.cx = c["screen"][0] * q - x0 - qf[0]
        cam.cy = c["screen"][1] * q - y0 - qf[1]
        pose = AN.cat_pose(gt, c["gait"], amp=1.0 if shot != 3 else 0.9)
        look = tuple(cam.R().T @ np.array([0.2, 0.08, 1.0], np.float32))
        wob = 0.5 * np.sin(tl * 1.7)
        dcam = cam.R().T @ np.array([0.0, 0.0, 1.0], np.float32)
        hy_cam = float(np.arctan2(-dcam[2], dcam[0]))                  # head yaw that points the face at the camera
        turn = {1: ease(tl / 2.0) * 0.8, 4: 0.85}.get(shot, 0.0)       # portraits: the cat turns to look at us
        P = AN.CatParams(eye_size=1.3, look=look, blink=blink_val(shot, tl), mouth=(0.12 if shot != 4 else 0.12 + 0.7 * float(np.clip(np.sin((tl - 2.0) * 5.0) * (1 if 2.0 < tl < 3.3 else 0), 0, 1))),
                         ear_flick=(0.35 * float(np.exp(-((tl - 2.4) / 0.12) ** 2)) if shot in (1, 4) else 0.0, 0.0), head=(0.05 * wob + hy_cam * turn, 0.0, 0.0))
        F = Field(ch, cw, cam)
        S = AN.build_cat(F, P, pose)
        r = shade(F, self.pal, self.light, eye_kw=dict(aurora=AURORA, pupil=0.42, slit=0.10, iris_r=1.05))
        dens = c["density"] * (q ** 2) / (1.0)
        dens = max(0.25, min(dens * (1.0 if shot in (2, 3) else 1.0), 9.0))
        coat = self.coat(dens)
        wind_gust = 1.0 + 0.5 * np.sin(tl * 1.3)
        sl = coat.strands(S, gt, np.eye(3, dtype=np.float32), cam=cam, gust=wind_gust, view=(cw, ch, 80), wind=(-1.0 if c["speed"] > 0 else -0.35, 0.1, 0.25))
        wh = FU.whiskers(S, gt, None)
        kw = dict(key_dir=self.light.key_dir, key_color=self.light.key_color, ambient=self.light.sky, rim_dir=self.light.rim_dir, rim_color=self.light.rim_color, shadow=r["shadow"], ao=r["ao"])
        bufs = None
        for s_ in sl + [wh]:
            bufs = ST.render(s_, F, buffers=bufs, **kw)
        rgb = ST.composite(r["rgb"], bufs[0], bufs[1])
        mask = np.maximum(F.mask.astype(np.float32), bufs[1])
        img = tonemap_painterly(rgb, mask, exposure=0.95, painterly=0.35, sat=1.1)
        return img, mask, (x0, y0), c, S, cam


# ----------------------------------------------------------------------------- compositing
def background(shot, tl, q, c):
    L = layers()
    t_abs = tl + (0 if shot != 3 else 3.3)
    v = 1000.0 * c["speed"]                                         # ground speed in layer px per second
    scroll = v * t_abs if shot != 1 and shot != 4 else 30.0 * tl      # slow drift in portraits
    Wc = W
    img = crop_wrap(L["sky"], 60 + 0.02 * scroll, Wc)[..., :3]
    img = over(img, crop_wrap(L["far"], 100 + 0.08 * scroll, Wc))
    img = over(img, crop_wrap(L["far2"], 200 + 0.16 * scroll, Wc))
    img = over(img, crop_wrap(L["mid"], 300 + 0.30 * scroll, Wc))
    sway = np.sin(t_abs * 1.4) * 3.0
    pal_ = crop_wrap(L["palms"], 120 + 0.55 * scroll, Wc)
    if abs(sway) > 0.1:
        M = np.float32([[1, 0.004 * sway, -0.004 * sway * (GROUND_Y - 900)], [0, 1, 0]])
        pal_ = cv2.warpAffine(pal_, M, (Wc, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    img = over(img, pal_)
    img = over(img, crop_wrap(L["road"], 0, Wc))
    dash = crop_wrap(L["dashes"], scroll, Wc)
    ys = int(GROUND_Y + (H - GROUND_Y) * 0.60)
    strip = np.zeros((H, W, 4), np.float32)
    strip[ys:ys + dash.shape[0]] = dash[:min(dash.shape[0], H - ys)]
    img = over(img, strip)
    if c["zoom"] != 1.0:
        z = c["zoom"]
        M = cv2.getRotationMatrix2D((W / 2, GROUND_Y), 0, z)
        img = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    if c["blur"] > 0:
        img = cv2.GaussianBlur(img, (0, 0), c["blur"])
    if q != 1.0:
        img = cv2.resize(img, (int(W * q), int(H * q)), interpolation=cv2.INTER_AREA)
    return img


def grade(img):
    """Bloom on the brightest parts, vignette, a touch of grain."""
    h, w = img.shape[:2]
    lum = img.max(-1, keepdims=True)
    bright = np.clip(img - 0.62, 0, 1) * np.clip((lum - 0.62) * 3, 0, 1)
    bloom = cv2.GaussianBlur(bright, (0, 0), 12 * w / 1080) * 0.9 + cv2.GaussianBlur(bright, (0, 0), 40 * w / 1080) * 0.6
    out = img + bloom * np.array([1.0, 0.75, 0.9], np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    v = 1 - 0.30 * (((xx / w - 0.5) * 1.5) ** 2 + ((yy / h - 0.5) * 1.1) ** 2)
    out = out * v[..., None]
    rng = np.random.default_rng(1)
    out = out + rng.normal(0, 0.012, (h, w, 1)).astype(np.float32)
    return np.clip(out, 0, 1)


def contact_shadow(frame, S, cam, c, shot, q):
    """Soft violet blob under the paws (screen space)."""
    pts = []
    for k in ("LF", "RF", "LH", "RH"):
        st = S.get("paw" + k)
        if st is not None and st.sid >= 0:
            pts.append(st.pts[0])
    if not pts:
        return frame
    Q = cam.project(np.array(pts, np.float32))
    return Q


# ----------------------------------------------------------------------------- subtitles (kinetic)
def _font(size, weight="Black"):
    for fam in (f"/usr/share/fonts/opentype/inter/InterDisplay-{weight}.otf", f"/usr/share/fonts/opentype/inter/Inter-{weight}.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(fam):
            return skia.Font(skia.Typeface.MakeFromFile(fam), size)
    return skia.Font(None, size)


def ease_back(x):
    c1, c3 = 1.70158, 2.70158
    x = float(np.clip(x, 0, 1))
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


# script: (t_in, t_out, [(word, style)], y, size) ; style 0 = white, 1 = cyan, 2 = hot pink, 3 = orange
SUBS = [
    (0.35, 1.85, [("SE", 0), ("VIENE", 2)], 330, 150),
    (1.85, 3.30, [("UN", 0), ("NUEVO", 1), ("ESTILO", 2)], 330, 128),
    (3.30, 5.00, [("MÁS", 0), ("3D", 1), ("y MÁS", 0), ("REAL", 2)], 330, 118),
    (5.30, 8.30, [("TODO", 0), ("DIBUJADO", 2), ("CON", 0), ("CÓDIGO", 1)], 300, 120),
    (8.50, 11.40, [("pelo", 3), ("por", 0), ("pelo", 3)], 300, 150),
    (11.40, 14.00, [("luz", 1), ("y", 0), ("volumen", 2), ("de", 0), ("verdad", 1)], 300, 112),
    (14.40, 17.20, [("LOS", 0), ("PRÓXIMOS", 2), ("VIDEOS", 1)], 300, 124),
    (17.20, 20.00, [("SE", 0), ("VERÁN", 3), ("ASÍ", 2)], 300, 150),
    (20.30, 22.20, [("GRACIAS", 2), ("POR", 0), ("MIRAR", 1)], 300, 128),
    (22.40, 25.00, [("el link del canal", 1), ("está en la descripción", 2)], 1500, 84),
]
STYLE = {0: (1.0, 1.0, 1.0), 1: (0.25, 0.95, 1.0), 2: (1.0, 0.30, 0.68), 3: (1.0, 0.66, 0.25)}


def subtitles(tabs, q):
    surf = skia.Surface(int(W * q), int(H * q))
    cv = surf.getCanvas()
    cv.clear(skia.ColorTRANSPARENT)
    cv.scale(q, q)
    for (t0, t1, words, y, size) in SUBS:
        if not (t0 <= tabs <= t1 + 0.25):
            continue
        if y > 1400:                                                       # end card: dark pill behind the text for legibility
            pa = float(np.clip((tabs - t0) / 0.3, 0, 1))
            pp = skia.Paint(AntiAlias=True, Color4f=skia.Color4f(0.10, 0.03, 0.20, 0.72 * pa))
            cv.drawRoundRect(skia.Rect.MakeXYWH(70, y - 105, W - 140, 330), 60, 60, pp)
        font = _font(size)
        wh_ = []
        for w_, st in words:
            wh_.append(font.measureText(w_))
        gap = size * 0.26
        lines, cur, curw = [], [], 0
        for i, (w_, st) in enumerate(words):
            ww = wh_[i]
            if cur and curw + gap + ww > W - 150:
                lines.append((cur, curw)); cur, curw = [], 0
            cur.append(i); curw += (gap if cur[:-1] else 0) + ww
        lines.append((cur, curw))
        yy = y
        for li, (idxs, lw) in enumerate(lines):
            x = (W - lw) / 2
            for i in idxs:
                w_, st = words[i]
                tin = t0 + 0.07 * i + (0.12 * li)
                p = (tabs - tin) / 0.26
                if p < 0:
                    x += wh_[i] + gap
                    continue
                s = 0.35 + 0.65 * ease_back(p)
                out = 0.0 if tabs <= t1 else min((tabs - t1) / 0.22, 1)
                alpha = (1 - out) * min(p * 3, 1)
                dy = -out * 40
                cx, cy = x + wh_[i] / 2, yy + li * size * 1.12 + dy
                rot = np.sin(i * 1.7 + li) * 2.5 * (1 - min(p, 1))
                cv.save()
                cv.translate(cx, cy)
                cv.rotate(rot)
                cv.scale(s, s)
                col = STYLE[st]
                tp = skia.Paint(AntiAlias=True)
                glow = skia.Paint(AntiAlias=True, Color4f=skia.Color4f(col[0], col[1], col[2], 0.55 * alpha), MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 18))
                cv.drawString(w_, -wh_[i] / 2, size * 0.36, font, glow)
                st_p = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=size * 0.16, StrokeJoin=skia.Paint.kRound_Join, Color4f=skia.Color4f(0.10, 0.02, 0.18, alpha))
                cv.drawString(w_, -wh_[i] / 2, size * 0.36, font, st_p)
                tp.setColor4f(skia.Color4f(col[0], col[1], col[2], alpha))
                cv.drawString(w_, -wh_[i] / 2, size * 0.36, font, tp)
                cv.restore()
                x += wh_[i] + gap
    a = np.array(surf.makeImageSnapshot(), copy=True).astype(np.float32) / 255.0      # premultiplied RGBA
    return a


def cut_fx(img, fidx):
    """Whip + flash around the three hard cuts."""
    for cut in SHOT_START[1:-1]:
        d = fidx - cut
        if -3 <= d < 4:
            k = 1.0 - abs(d + 0.5) / 3.5
            kk = int(max(1, 90 * k)) | 1
            img = cv2.blur(img, (kk, 1))
            img = img + k * 0.35 * np.array([1.0, 0.55, 0.85], np.float32)
    return np.clip(img, 0, 1)


# ----------------------------------------------------------------------------- frame
_R = {}


def frame_image(fidx, q=1.0):
    shot = int(np.searchsorted(SHOT_START, fidx, side="right"))
    shot = min(shot, 4)
    tl = (fidx - SHOT_START[shot - 1]) / FPS
    tabs = fidx / FPS
    if "r" not in _R:
        _R["r"] = CatRenderer()
    cat, mask, (x0, y0), c, S, cam = _R["r"].render(shot, tl, q)
    bg = background(shot, tl, q, c)
    out = bg.copy()
    h, w = mask.shape
    # contact shadow (shots with ground)
    if c["gait"] != "idle":
        feet = np.array([S["pawLF"].pts[0], S["pawRF"].pts[0], S["pawLH"].pts[0], S["pawRH"].pts[0]], np.float32)
        Q = cam.project(feet)
        sh = np.zeros((int(H * q), int(W * q)), np.float32)
        cx_, cy_ = float(Q[:, 0].mean()) + x0, float(Q[:, 1].mean()) + y0 + 14 * q
        cv2.ellipse(sh, (int(cx_), int(cy_)), (int(c["scale"] * q * 32), int(c["scale"] * q * 3.2)), 0, 0, 360, 1.0, -1)
        sh = cv2.GaussianBlur(sh, (0, 0), 14 * q)
        out = out * (1 - 0.55 * sh[..., None]) + 0.55 * sh[..., None] * np.array([0.10, 0.04, 0.16], np.float32)
    ys, xs = slice(y0, y0 + h), slice(x0, x0 + w)
    m = mask[..., None]
    out[ys, xs] = out[ys, xs] * (1 - m) + cat * m
    out = grade(out)
    out = cut_fx(out, fidx)
    sub = subtitles(tabs, q)
    out = out * (1 - sub[..., 3:4]) + sub[..., :3]
    return np.clip(out, 0, 1)


def write_frame(args):
    fidx, q, outdir = args
    p = Path(outdir) / f"f{fidx:05d}.png"
    if p.exists():
        return fidx, 0.0
    t = time.time()
    img = frame_image(fidx, q)
    cv2.imwrite(str(p), cv2.cvtColor((img * 255).astype(np.uint8), cv2.COLOR_RGB2BGR))
    return fidx, time.time() - t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["layers", "still", "render", "assemble"])
    ap.add_argument("a", nargs="*")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--frames", default=None)
    a = ap.parse_args()
    if a.cmd == "layers":
        make_layers()
    elif a.cmd == "still":
        shot, t = int(a.a[0]), float(a.a[1])
        q = float(a.a[2]) if len(a.a) > 2 else 0.5
        f = int(SHOT_START[shot - 1] + t * FPS)
        t0 = time.time()
        img = frame_image(f, q)
        out = CACHE / f"still_s{shot}_{t:.1f}_q{q}.png"
        cv2.imwrite(str(out), cv2.cvtColor((img * 255).astype(np.uint8), cv2.COLOR_RGB2BGR))
        print("still", round(time.time() - t0, 1), "s ->", out)
    elif a.cmd == "render":
        q = float(a.a[0]) if a.a else 1.0
        d = CACHE / "frames" / f"q{q}"
        d.mkdir(parents=True, exist_ok=True)
        lo, hi = (0, N_FRAMES) if not a.frames else [int(v) for v in a.frames.split(":")]
        jobs = [(f, q, str(d)) for f in range(lo, hi)]
        t0 = time.time()
        done = 0
        with Pool(a.workers) as pool:
            for f, dt in pool.imap_unordered(write_frame, jobs, chunksize=1):
                done += 1
                if done % 10 == 0:
                    print(f"{done}/{len(jobs)} frames, {time.time() - t0:.0f}s elapsed, last {dt:.1f}s", flush=True)
        print("render done", round(time.time() - t0), "s")
    else:
        q = float(a.a[0]) if a.a else 1.0
        d = CACHE / "frames" / f"q{q}"
        out = Path(__file__).parent / ("final.mp4" if q == 1.0 else f"preview_q{q}.mp4")
        os.system(f'ffmpeg -y -loglevel error -framerate {FPS} -i "{d}/f%05d.png" -c:v libx264 -preset slow -crf 26 -maxrate 14M -bufsize 28M -pix_fmt yuv420p -movflags +faststart -an "{out}"')
        print("->", out)


if __name__ == "__main__":
    main()
