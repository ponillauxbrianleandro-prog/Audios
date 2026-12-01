"""Renderiza la animación de 10 s (300 fotogramas @30fps, 1920x1080) frame por frame por código.

Uso:
    python main.py --out /ruta/frames                 # todos los frames
    python main.py --out /ruta/frames --only 30 90    # solo algunos
    python main.py --encode /ruta/frames salida.mp4   # frames -> mp4 (ffmpeg)
"""
import argparse
import os
import subprocess
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import skia
from PIL import Image

from common import *
import scene, opossum, fx, fauna


def render_frame(i):
    t = i / FPS
    cam = opossum.cam_at(t)
    L = scene.layers()
    surf = skia.Surface(int(W * SC), int(H * SC))
    c = surf.getCanvas()
    c.scale(SC, SC)
    z = 1.0 + 0.04 * t / DUR                     # empuje suave de cámara (dolly)
    c.translate(W * 0.5, H * 0.62); c.scale(z, z); c.translate(-W * 0.5, -H * 0.62)
    scene.blit(c, L['far'], -scene.F_FAR * cam)
    scene.blit(c, L['mid2'], -scene.F_MID2 * cam)
    scene.blit(c, L['mid'], -scene.F_MID * cam)
    fauna.owl(c, t, cam)
    scene.fog_bands(c, t, cam)
    scene.blit(c, L['gnd'], -scene.F_GND * cam)
    scene.draw_ferns(c, t, cam)
    scene.draw_grass(c, t, cam, front=False)
    fauna.raccoon(c, t, cam)
    fx.pebble(c, t, cam)
    fx.ground_dust(c, t)
    opossum.render(c, t)
    fx.insects(c, t, cam)
    scene.draw_grass(c, t, cam, front=True)
    fx.falling_leaves(c, t)
    scene.blit(c, L['fg'], -scene.F_FG * cam)
    fx.falling_leaves(c, t, front=True)
    fx.light_shafts(c, t)
    fx.fireflies(c, t)
    fx.dust_air(c, t)
    arr = surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)
    out = fx.post(arr, t, seed=i)
    return i, out


def _work(args):
    i, outdir = args
    i, out = render_frame(i)
    Image.fromarray(out).save(os.path.join(outdir, f'f_{i:04d}.png'), compress_level=1)
    return i


def encode(frames_dir, mp4):
    cmd = ['ffmpeg', '-y', '-framerate', str(FPS), '-i', os.path.join(frames_dir, 'f_%04d.png'),
           '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', mp4]
    subprocess.run(cmd, check=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out')
    ap.add_argument('--only', nargs='*', type=int)
    ap.add_argument('--encode', nargs=2, metavar=('FRAMES_DIR', 'MP4'))
    ap.add_argument('--procs', type=int, default=4)
    a = ap.parse_args()
    if a.encode:
        encode(*a.encode)
        sys.exit()
    os.makedirs(a.out, exist_ok=True)
    idx = a.only if a.only else list(range(int(DUR * FPS)))
    with Pool(a.procs) as pool:
        for n, i in enumerate(pool.imap_unordered(_work, [(i, a.out) for i in idx])):
            if n % 10 == 0:
                print(f'{n + 1}/{len(idx)}', flush=True)
