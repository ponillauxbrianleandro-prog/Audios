"""Ratón de campo comiendo una manzana — 10 s, 1920x1080, 30 fps (frame por frame por código).

    python3 main.py --out /ruta/frames [--only 30 90] [--procs 4]
    python3 main.py --encode /ruta/frames salida.mp4 [audio.wav]
"""
import argparse, os, subprocess, sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mouse                                   # añade zarigueya-demo/render al path
import numpy as np, skia
from PIL import Image
from common import *
import scene, fx, world


def render_frame(i):
    t = i / FPS
    cam = 22.0 * t / DUR                       # paneo mínimo
    L = scene.layers()
    surf = skia.Surface(int(W * SC), int(H * SC))
    c = surf.getCanvas()
    c.scale(SC, SC)
    z = 1.0 + 0.045 * t / DUR                   # empuje suave (dolly)
    c.translate(W * 0.5, H * 0.66); c.scale(z, z); c.translate(-W * 0.5, -H * 0.66)
    scene.blit(c, L['far'], -scene.F_FAR * cam)
    scene.blit(c, L['mid2'], -scene.F_MID2 * cam)
    scene.blit(c, L['mid'], -scene.F_MID * cam)
    world.butterfly(c, t)
    scene.fog_bands(c, t, cam)
    scene.blit(c, L['gnd'], -scene.F_GND * cam)
    scene.draw_ferns(c, t, cam)
    scene.draw_grass(c, t, cam, front=False)
    fx.pebble(c, t, cam)
    fx.ground_dust(c, t)
    world.snail(c, t)
    world.ladybug(c, t)
    mouse.render(c, t)
    world.insects(c, t)
    scene.draw_grass(c, t, cam, front=True)
    fx.falling_leaves(c, t)
    scene.blit(c, L['fg'], -scene.F_FG * cam)
    fx.falling_leaves(c, t, front=True)
    fx.light_shafts(c, t)
    fx.fireflies(c, t)
    fx.dust_air(c, t)
    arr = surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)
    return i, fx.post(arr, t, seed=i)


def _work(a):
    i, outdir = a
    i, out = render_frame(i)
    Image.fromarray(out).save(os.path.join(outdir, f'f_{i:04d}.png'), compress_level=1)
    return i


def encode(frames_dir, mp4, audio=None):
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', os.path.join(frames_dir, 'f_%04d.png')]
    if audio:
        cmd += ['-i', audio]
    cmd += ['-c:v', 'libx264', '-preset', 'slow', '-crf', '22', '-pix_fmt', 'yuv420p', '-movflags', '+faststart']
    if audio:
        cmd += ['-c:a', 'aac', '-b:a', '192k', '-shortest']
    subprocess.run(cmd + [mp4], check=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out'); ap.add_argument('--only', nargs='*', type=int)
    ap.add_argument('--encode', nargs='+'); ap.add_argument('--procs', type=int, default=4)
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
