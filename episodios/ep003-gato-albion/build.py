#!/usr/bin/env python
"""ep003 - the owner's cat in the Albion-look, GTA VI poster palette, true 3D depth. 9:16 Short, silent, 25 s, drawn 100 % by code (own numba mesh rasteriser).

  python build.py still <frame> [q]                 # one frame (q = resolution factor)
  python build.py strip <a:b:step> [q]              # contact strip of frames
  python build.py render [q] [--workers 4] [--frames a:b]    # all frames (resumable PNGs)
  python build.py assemble [q]                      # ffmpeg -> final.mp4
Shots: 1 hero 0-5 s | 2 run away 5-11 s | 3 run toward camera 11-19 s | 4 stop and look + end card 19-25 s
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

os.environ.setdefault("NUMBA_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import cv2
import numpy as np

import gmic
from engine import brush as BR, palette_gta6 as PAL, subs
from engine.mesh import cat as CTm, city as CITY, motion as M, paint as PT, raster as R

W, H, FPS = 1080, 1920, 30
CACHE = ROOT / "cache" / "ep003"
SS = 1.5

SUBS = [
    (0.35, 1.85, [("SE", 0), ("VIENE", 2)], 330, 150),
    (1.85, 3.20, [("UN", 0), ("NUEVO", 1), ("ESTILO", 2)], 330, 128),
    (3.45, 5.00, [("MÁS", 0), ("3D", 3), ("y MÁS", 0), ("REAL", 2)], 330, 118),
    (5.30, 8.20, [("TODO", 0), ("DIBUJADO", 2), ("CON", 0), ("CÓDIGO", 1)], 300, 120),
    (8.50, 10.9, [("pelo", 3), ("por", 0), ("pelo", 3)], 300, 150),
    (11.40, 13.90, [("luz", 1), ("y", 0), ("volumen", 2), ("de", 0), ("verdad", 1)], 300, 112),
    (14.40, 17.00, [("LOS", 0), ("PRÓXIMOS", 2), ("VIDEOS", 1)], 300, 124),
    (17.35, 19.0, [("SE", 0), ("VERÁN", 3), ("ASÍ", 2)], 300, 150),
    (19.45, 21.8, [("GRACIAS", 2), ("POR", 0), ("MIRAR", 1)], 300, 128),
    (22.2, 25.0, [("el link del canal", 3), ("está en la descripción", 2)], 1500, 84),
]
# poster-derived text colours (lightened in OKLab only for legibility): white, lavender (periwinkle), hot pink, orange accent
STYLE = {0: (1.0, 1.0, 1.0), 1: (0.72, 0.70, 1.0), 2: (1.0, 0.42, 0.70), 3: (1.0, 0.70, 0.40)}

_TL = None
_CITY = None


def timeline():
    global _TL
    if _TL is None:
        _TL = M.build_timeline()
    return _TL


def city():
    global _CITY
    if _CITY is None:
        p = CACHE / "city.npz"
        if p.exists():
            z = np.load(p); S = {k: z[k] for k in R.KEYS}
        else:
            CACHE.mkdir(parents=True, exist_ok=True)
            S = CITY.build_city(); np.savez_compressed(p, **S)
        c = S["P"].mean(1)
        _CITY = (S, c)
    return _CITY


def cull(S, c, cam, far=9500.0):
    d = c - cam.pos
    z = d @ cam.f
    m = (z > -500) & (np.einsum("ij,ij->i", d, d) < far * far)
    return {k: v[m] for k, v in S.items()}


_CAT = None


def render_layers(f, q=1.0, ss=SS):
    """Returns (rgb_linear HxWx3, depth HxW) at q*[W,H]."""
    global _CAT
    st = timeline()[f]
    cc = st["cam"]
    base = R.Cam(cc["pos"], cc["target"], int(round(W * q)), int(round(H * q)), fov=cc["fov"], roll=cc["roll"])
    cam = base.scaled(ss)
    if _CAT is None:
        _CAT = CTm.Cat()
    P = dict(head=st["head"], look=st["look"], blink=st["blink"], mouth=st["mouth"], ear=st["ear"])
    catS, meta = _CAT.soup(st["pose"], P, world=(st["pos"], st["psi"], 1.0), vel=st["vel"], t=f / FPS, wind=st["wind"])
    CS, cen = city()
    cityS = cull(CS, cen, base)
    ncity = len(cityS["P"])
    scene = R.concat(cityS, catS)
    # light: studio rig frozen per shot (mid-shot camera) so shadows stay stable
    shot = st["shot"]
    mid = timeline()[int((M.SHOT_START[shot - 1] + M.SHOT_START[shot]) // 2)]["cam"]
    mcam = R.Cam(mid["pos"], mid["target"], 540, 960, fov=mid["fov"])
    light = PT.Light.for_cam(mcam, key=(-0.55, 0.60, 0.65), haze_k=0.00011, haze_h=0.0015, fog_ref=250.0)
    c0 = st["pos"] + np.array([0, 24.0, 0])
    lc0 = R.LightCam(light.key, c0, 105, 1536); sd0 = R.shadow_depth(catS, lc0)                      # cat self-shadow (studio key)
    lc1 = R.LightCam(light.key, st["pos"] + np.array([0, 300, 0]), 1500, 1536); sd1 = R.shadow_depth(catS, lc1)
    fh = cam.f * np.array([1, 0, 1]); fh = fh / (np.linalg.norm(fh) + 1e-9)                          # world-sun map for the city: ahead of the camera
    lc2 = R.LightCam(light.sun, cam.pos * np.array([1, 0, 1]) + fh * 1000.0, 1900, 2048); sd2 = R.shadow_depth(scene, lc2)
    vb = R.rasterize(scene, cam)
    rgb, a = PT.shade(vb, cam, light, [(lc0, sd0), (lc1, sd1), (lc2, sd2)], ao_radius=10.0, ao_strength=1.0)
    k = ss
    w, h = base.w, base.h
    pm = PT.box_downsample(rgb * a[..., None], w, h)
    al = PT.box_downsample(a, w, h)
    dep = cv2.resize(np.where(np.isfinite(vb.depth), vb.depth, 1e6).astype(np.float32), (w, h), interpolation=cv2.INTER_NEAREST)
    cm = PT.box_downsample((vb.tid >= ncity).astype(np.float32), w, h)                                   # 1 on the cat (triangles appended after the city)
    sky = PT.sky(base, sun_az=0.0)
    img = pm + sky * (1 - al[..., None])
    dep = np.where(al > 0.5, dep, 1e6)
    return img.astype(np.float32), dep, base, st, cm


def post(img, dep, base, st, q):
    focus = st["cam"]["focus"]
    img = PT.dof(img, dep, focus, strength=0.16, max_px=8.0 * q, near_k=0.35, tol=0.35)
    img = PT.bloom(img, thr=0.95, amount=0.30, sigma=22 * q)
    # grade: gentle contrast, vignette, violet toe, grain
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2))
    vig = 1 - 0.28 * np.clip(r - 0.45, 0, 1) ** 1.6
    out = img * vig[..., None] * 1.16
    out = out + (np.random.default_rng(st["f"]).normal(0, 0.012, out.shape[:2]).astype(np.float32))[..., None]
    return out


def painterly(srgb, cm, dep, focus, q, f):
    """Hand-painted finish (tools wired in, see docs/pipeline_map.md): G'MIC anisotropic smoothing paints the environment flat-and-clean (edge-preserving,
    flow-following), OpenCV xphoto oil painting blots the far background, libmypaint lays real brush strokes (flow-aligned) on the lot; the cat keeps crisp facets."""
    h, w = srgb.shape[:2]
    half = cv2.resize(srgb * 255.0, (w // 2, h // 2), interpolation=cv2.INTER_AREA).astype(np.float32)
    gi = gmic.Image(half)
    gmic.run("smooth 40,0.7,0.6,0.6,1.1,0.8,30,2", [gi])
    sm = cv2.resize(np.clip(np.asarray(gi.to_numpy()).reshape(h // 2, w // 2, 3) / 255.0, 0, 1).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    env = 1.0 - cv2.GaussianBlur(cm, (0, 0), 2.5 * q + 0.5)
    out = srgb * (1 - 0.85 * env[..., None]) + sm * (0.85 * env[..., None])
    oil = cv2.xphoto.oilPainting(np.ascontiguousarray((out * 255).astype(np.uint8)), max(3, int(round(6 * q))), 3).astype(np.float32) / 255.0
    far = np.clip((dep - focus * 2.0) / (focus * 2.0), 0, 1) * env
    out = out * (1 - 0.6 * far[..., None]) + oil * (0.6 * far[..., None])
    out = BR.overpaint(out, q=q, brush="deevad/basic_digital_brush", blend=0.30, seed=7)
    out = out + np.random.default_rng(f).normal(0, 0.006, (h, w)).astype(np.float32)[..., None]
    return np.clip(out, 0, 1)


PAINT = True


def frame_image(f, q=1.0):
    img, dep, base, st, cm = render_layers(f, q)
    out = post(img, dep, base, st, q)
    srgb = PT.to_srgb8(out).astype(np.float32) / 255.0
    if PAINT:
        srgb = painterly(srgb, cm, dep, st["cam"]["focus"], q, f)
    srgb = subs.cut_fx(srgb, f, M.SHOT_START[1:-1])
    sub = subs.subtitles(f / FPS, q, SUBS, STYLE)
    srgb = srgb * (1 - sub[..., 3:4]) + sub[..., :3]
    return np.clip(srgb, 0, 1)


def write_frame(args):
    f, q, outdir = args
    p = Path(outdir) / f"f{f:05d}.png"
    if p.exists():
        return f, 0.0
    t = time.time()
    img = frame_image(f, q)
    cv2.imwrite(str(p), cv2.cvtColor((img * 255).astype(np.uint8), cv2.COLOR_RGB2BGR))
    return f, time.time() - t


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
        t0 = time.time(); img = frame_image(f, q)
        out = CACHE / f"still_{f:05d}_q{q}.png"
        cv2.imwrite(str(out), cv2.cvtColor((img * 255).astype(np.uint8), cv2.COLOR_RGB2BGR)); print("still", round(time.time() - t0, 1), "s ->", out)
    elif a.cmd == "strip":
        lo, hi, step = [int(v) for v in a.a[0].split(":")]; q = float(a.a[1]) if len(a.a) > 1 else 0.35
        jobs = list(range(lo, hi, step))
        with Pool(4) as pool:
            imgs = pool.map(_strip_one, [(f, q) for f in jobs])
        sheet = np.hstack(imgs)
        out = CACHE / f"strip_{lo}_{hi}_{step}.png"
        cv2.imwrite(str(out), cv2.cvtColor((sheet * 255).astype(np.uint8), cv2.COLOR_RGB2BGR)); print("->", out)
    elif a.cmd == "render":
        q = float(a.a[0]) if a.a else 1.0
        d = CACHE / "frames" / f"q{q}"; d.mkdir(parents=True, exist_ok=True)
        lo, hi = (0, M.N_FRAMES) if not a.frames else [int(v) for v in a.frames.split(":")]
        jobs = [(f, q, str(d)) for f in range(lo, hi)]
        t0 = time.time(); done = 0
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


def _strip_one(args):
    f, q = args
    return frame_image(f, q)


if __name__ == "__main__":
    main()
