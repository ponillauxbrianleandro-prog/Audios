#!/usr/bin/env python
"""ep007 - round 6: the cat with VOLUME. A fat naked body painted with inflated-height volume (engine/cat2d/body.py) + a coat of ~60 big BLUNT-lobed fur clumps on top (coat.py: never spears,
never shark teeth) + secondary motion (secondary.py: damped springs per clump, fat jiggle, breeze). 2D by code (skia), poster palette, same script/cuts as ep004-006. 9:16 Short, silent.

  python build.py still <frame> [q]            # one frame (q = scale for the preview file)
  python build.py strip <a:b:step> [q]         # contact strip
  python build.py render [--workers 4] [--frames a:b]
  python build.py assemble
Shots: 1 hero bust 0-5 s | 2 trot 5-8.4 s | 3 trot, slow down, stand 8.4-16.4 s | 4 bust + end card 16.4-22.4 s
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import cv2
import numpy as np
import skia

from engine import subs
from engine.cat2d import bust as B, cat_front as CF, cat_side as CS, coat as CT, draw2d as D, rig2 as R, scene as SC, secondary as SE

W, H, FPS = 1080, 1920, 30
SHOT_FRAMES = [150, 102, 240, 180]
SHOT_START = np.cumsum([0] + SHOT_FRAMES)
N_FRAMES = int(SHOT_START[-1])
CACHE = ROOT / "cache" / "ep007"

SUBS_REL = [
    (1, 0.35, 1.85, [("SE", 0), ("VIENE", 2)], 330, 150),
    (1, 2.10, 3.15, [("UN", 0), ("NUEVO", 1), ("ESTILO", 2)], 330, 128),
    (1, 3.40, 4.95, [("MÁS", 0), ("3D", 3), ("y MÁS", 0), ("REAL", 2)], 330, 118),
    (3, 0.50, 3.00, [("luz", 1), ("y", 0), ("volumen", 2), ("de", 0), ("verdad", 1)], 300, 112),
    (3, 3.40, 5.60, [("LOS", 0), ("PRÓXIMOS", 2), ("VIDEOS", 1)], 300, 124),
    (3, 5.75, 7.60, [("SE", 0), ("VERÁN", 3), ("ASÍ", 2)], 300, 150),
    (4, 0.45, 2.80, [("GRACIAS", 2), ("POR", 0), ("MIRAR", 1)], 300, 128),
    (4, 3.20, 5.95, [("el link del canal", 3), ("está en la descripción", 2)], 1500, 84),
]
STYLE = {0: (1.0, 1.0, 1.0), 1: (0.72, 0.70, 1.0), 2: (1.0, 0.42, 0.70), 3: (1.0, 0.70, 0.40)}


def subs_list():
    t = SHOT_START / FPS
    return [(t[sh - 1] + a, t[sh - 1] + b, w, y, sz) for (sh, a, b, w, y, sz) in SUBS_REL]


def lerp(a, b, x):
    return a + (b - a) * x


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


# --------------------------------------------------------------------------- timeline (cheap, deterministic, shared by render and gates)
GAIT2 = R.Gait(period=0.50, duty=0.52, speed=560.0, lift=52.0, bob=11.0, tail_amp=0.40, head_nod=3.5)
GAIT3 = R.Gait(period=0.62, duty=0.55, speed=410.0, lift=46.0, bob=9.0, tail_amp=0.30, head_nod=3.0)


def shot_of(f):
    sh = int(np.searchsorted(SHOT_START, f, side="right") - 1)
    return sh + 1, (f - SHOT_START[sh]) / FPS


def side_params(f):
    """(shot, t, moving m, speed multiplier, scale s, ground-y, gait) for the profile shots."""
    sh, t = shot_of(f)
    if sh == 2:
        return dict(sh=2, t=t, m=1.0, s=lerp(0.80, 0.86, t / 3.4), oy=1500, g=GAIT2)
    m = 1.0 - ease((t - 3.2) / 2.2)
    return dict(sh=3, t=t, m=m, s=lerp(0.84, 0.92, ease(t / 8.0)), oy=lerp(1505, 1560, ease(t / 8.0)), g=GAIT3)


_SCROLL = None


def scroll_table():
    """World distance travelled at each frame (cat ground-plane px): integral of m * gait.speed * s, so stance paws do not slide."""
    global _SCROLL
    if _SCROLL is None:
        sc = np.zeros(N_FRAMES + 1)
        for f in range(N_FRAMES):
            sh, t = shot_of(f)
            if sh in (2, 3):
                p = side_params(f)
                v = p["m"] * p["g"].speed * p["s"]
            else:
                v = 38.0                                                  # bust shots: the city drifts slowly behind
            sc[f + 1] = sc[f] + v / FPS
        _SCROLL = sc
    return _SCROLL


_SCENE = None


def scene():
    global _SCENE
    if _SCENE is None:
        _SCENE = SC.Scene(horizon=1170, ground=1500)
    return _SCENE


def bust_params(f):
    sh, t = shot_of(f)
    if sh == 1:
        return dict(s=lerp(1.12, 1.20, ease(t / 5.0)), ox=540, oy=1010 + 10 * ease(t / 5.0), look=(0.0, 0.0), t=t)
    gx = -0.95 * ease((t - 0.8) / 0.5) + 1.9 * ease((t - 2.4) / 0.6) - 0.95 * ease((t - 4.4) / 0.6)
    return dict(s=lerp(1.06, 1.12, ease(t / 6.0)), ox=540, oy=930, look=(gx, 0.12 * math.sin(t)), t=t + 20.0)


SHAKES = {1: (1.9, 3.7), 4: (1.0, 3.4)}               # head-shake events per bust shot (shot-local seconds): the fur and the fat whip behind the head


def bust_pose2(t, look=(0.0, 0.0), shakes=()):
    """ep006's idle bust pose + quick head shakes / happy bounces (the events that make the secondary motion obvious, like Albion's mount idles)."""
    p = B.bust_pose(t, look=look)
    for t0 in shakes:
        tau = t - t0
        if 0.0 <= tau < 1.1:
            env = math.exp(-tau / 0.30)
            p.tilt += 4.2 * math.sin(2 * math.pi * 3.2 * tau) * env
            p.dx += 13.0 * math.sin(2 * math.pi * 3.2 * tau + 0.6) * env
            p.dy += 7.0 * abs(math.sin(2 * math.pi * 1.6 * tau)) * env
            p.ear_l = max(p.ear_l, env * 0.9); p.ear_r = max(p.ear_r, env * 0.9)
    return p


def bust_pose_at(shot, t):
    if shot == 1:
        bp = bust_params(int(SHOT_START[0] + t * FPS + 1e-6))
        return bust_pose2(t, look=(0.0, 0.0), shakes=SHAKES[1])
    return bust_pose2(t + 20.0, look=bust_look(t), shakes=[x + 20.0 for x in SHAKES[4]])


def bust_look(t):
    gx = -0.95 * ease((t - 0.8) / 0.5) + 1.9 * ease((t - 2.4) / 0.6) - 0.95 * ease((t - 4.4) / 0.6)
    return (gx, 0.12 * math.sin(t))


def side_pose_at(shot, t):
    g = GAIT2 if shot == 2 else GAIT3
    m = 1.0 if shot == 2 else 1.0 - ease((t - 3.2) / 2.2)
    return R.pose(t, g, moving=m, phase0=0.15)


SHOT_DUR = {1: 150 / FPS, 2: 102 / FPS, 3: 240 / FPS, 4: 180 / FPS}
_TRACKS = {}
SEC_ENABLED = True                                          # gates switch it off to measure the secondary motion alone


def track(shot):
    """Secondary-motion track of a shot (precomputed once per process; forked workers inherit it)."""
    if shot not in _TRACKS:
        if shot in (2, 3):
            pa = lambda t, sh=shot: side_pose_at(sh, t)
            mv = (lambda t: 1.0) if shot == 2 else (lambda t: 1.0 - ease((t - 3.2) / 2.2))
            _TRACKS[shot] = SE.build_track(CT.specs(), pa, lambda ps: CS.Frame(ps, 0.0, 0.0, 1.0), 0.0, SHOT_DUR[shot], jiggle_pts=SE.SIDE_JIGGLE, moving_at=mv, seed=shot)
        else:
            pa = lambda t, sh=shot: bust_pose_at(sh, t)
            _TRACKS[shot] = SE.build_track(CT.bust_specs_cached(), pa, lambda ps: B.Frame(ps, 0.0, 0.0, 1.0), 0.0, SHOT_DUR[shot], jiggle_pts=SE.BUST_JIGGLE, moving_at=lambda t: 0.0, wind=0.8, seed=shot)
    return _TRACKS[shot]


def cat_layer(f):
    """Returns (RGBA layer image, items, kind, pose) for the cat of frame f."""
    sh, t = shot_of(f)
    lay = D.Canvas(W, H)
    if sh in (2, 3):
        p = side_params(f)
        ps = side_pose_at(sh, p["t"])
        ps.sec = track(sh).at(p["t"]) if SEC_ENABLED else {}
        items = CS.build(ps, ox=560, oy=p["oy"], s=p["s"], coat=True, coat_fn=CT.make_coat_fn(which="side"))
        CS.draw_all(lay, items)
        return lay.surf.makeImageSnapshot(), items, "side", ps
    bp = bust_params(f)
    ps = bust_pose_at(sh, t)
    ps.sec = track(sh).at(t) if SEC_ENABLED else {}
    items = CF.build(ps, ox=bp["ox"], oy=bp["oy"], s=bp["s"], coat=True, coat_fn=CT.make_coat_fn(which="bust"))
    CF.draw_all(lay, items)
    return lay.surf.makeImageSnapshot(), items, "bust", ps


def frame_rgb(f, with_text=True):
    sh, t = shot_of(f)
    sc = scroll_table()[f]
    cv = D.Canvas(W, H)
    sc_ = scene()
    tilt = 0.0
    cam_y = 0.0
    if sh in (2, 3):
        ps0 = None
    sc_.draw_back(cv.cv, sc, cam_y, tilt)
    img, items, kind, ps = cat_layer(f)
    if kind == "side":
        # soft ground shadow already inside the cat layer; blit the cat
        pass
    if kind == "side":                                   # glossy wet street: faded mirror image of the cat under the ground line
        oy = side_params(f)["oy"]
        cv.cv.save()
        cv.cv.clipRect(skia.Rect.MakeXYWH(0, oy, W, H - oy))
        cv.cv.saveLayer(None, None)
        cv.cv.translate(0, 2 * oy); cv.cv.scale(1, -1)
        cv.cv.drawImage(img, 0, 0)
        cv.cv.scale(1, -1); cv.cv.translate(0, -2 * oy)
        mk = skia.Paint(); mk.setBlendMode(skia.BlendMode.kDstIn)
        mk.setShader(skia.GradientShader.MakeLinear([skia.Point(0, oy), skia.Point(0, oy + 420)], [skia.Color4f(1, 1, 1, 0.26), skia.Color4f(1, 1, 1, 0.0)], [0, 1], skia.TileMode.kClamp))
        cv.cv.drawRect(skia.Rect.MakeXYWH(0, oy, W, 430), mk)
        cv.cv.restore(); cv.cv.restore()
    cv.cv.drawImage(img, 0, 0)
    if kind == "side":
        sc_.draw_front(cv.cv, sc, cam_y, tilt)
    rgb = cv.rgb()[..., :3].copy()
    if with_text:
        rgb = subs.cut_fx(rgb, f, SHOT_START[1:-1])
        sub = subs.subtitles(f / FPS, 1.0, subs_list(), STYLE)
        rgb = rgb * (1 - sub[..., 3:4]) + sub[..., :3]
    return np.clip(rgb, 0, 1)


def write_frame(args):
    f, outdir = args
    p = Path(outdir) / f"f{f:05d}.png"
    if p.exists():
        return f, 0.0
    t0 = time.time()
    img = frame_rgb(f)
    cv2.imwrite(str(p), cv2.cvtColor((img * 255).astype(np.uint8), cv2.COLOR_RGB2BGR))
    return f, time.time() - t0


def _strip_one(args):
    f, q = args
    im = frame_rgb(f)
    return cv2.resize(im, (int(W * q), int(H * q)), interpolation=cv2.INTER_AREA)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["still", "strip", "render", "assemble"])
    ap.add_argument("a", nargs="*")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--frames", default=None)
    a = ap.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    if a.cmd == "still":
        f = int(a.a[0]); q = float(a.a[1]) if len(a.a) > 1 else 0.5
        t0 = time.time(); im = _strip_one((f, q))
        out = CACHE / f"still_{f:05d}_q{q}.png"
        cv2.imwrite(str(out), cv2.cvtColor((im * 255).astype(np.uint8), cv2.COLOR_RGB2BGR)); print("still", round(time.time() - t0, 2), "s ->", out)
    elif a.cmd == "strip":
        lo, hi, step = [int(v) for v in a.a[0].split(":")]; q = float(a.a[1]) if len(a.a) > 1 else 0.3
        jobs = list(range(lo, hi, step))
        for sh_ in (1, 2, 3, 4):
            track(sh_)
        with Pool(4) as pool:
            imgs = pool.map(_strip_one, [(f, q) for f in jobs])
        sheet = np.hstack(imgs)
        out = CACHE / f"strip_{lo}_{hi}_{step}.png"
        cv2.imwrite(str(out), cv2.cvtColor((sheet * 255).astype(np.uint8), cv2.COLOR_RGB2BGR)); print("->", out)
    elif a.cmd == "render":
        d = CACHE / "frames"; d.mkdir(parents=True, exist_ok=True)
        for sh_ in (1, 2, 3, 4):
            track(sh_)                                              # workers are forked after this: they inherit the tracks
        lo, hi = (0, N_FRAMES) if not a.frames else [int(v) for v in a.frames.split(":")]
        jobs = [(f, str(d)) for f in range(lo, hi)]
        t0 = time.time(); done = 0
        with Pool(a.workers) as pool:
            for f, dt in pool.imap_unordered(write_frame, jobs, chunksize=1):
                done += 1
                if done % 40 == 0:
                    print(f"{done}/{len(jobs)} frames, {time.time() - t0:.0f}s, last {dt:.2f}s", flush=True)
        print("render done", round(time.time() - t0), "s")
    else:
        d = CACHE / "frames"
        out = Path(__file__).parent / "final.mp4"
        os.system(f'ffmpeg -y -loglevel error -framerate {FPS} -i "{d}/f%05d.png" -c:v libx264 -preset slow -crf 20 -maxrate 14M -bufsize 28M -pix_fmt yuv420p -movflags +faststart -an "{out}"')
        print("->", out)


if __name__ == "__main__":
    main()
