#!/usr/bin/env python3
"""
render.py -- Renderiza la animación del mundo (solo la animación sale como video; el MUNDO vive en el repo).
Uso:
  python render.py --video            # 10 s, 30 fps -> out/gta2d_walk_10s.mp4
  python render.py --still 3.2        # un cuadro -> out/still_3.2.png
  python render.py --sheet            # hoja de personaje -> out/character_sheet.png
  GTA_SCALE=0.667 python render.py --video   # 1280x720
"""
import sys, os, argparse, subprocess, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from multiprocessing import Pool

FPS, DUR = 30, 10.0
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
_scene = None

def _init():
    global _scene
    from world.scene import Scene
    _scene = Scene()

def _frame(i):
    from world.scene import render_frame
    return i, render_frame(_scene, i / FPS, i).tobytes()

def video(workers=4, name="gta2d_walk_10s.mp4"):
    from engine.core import OW, OH
    os.makedirs(OUT, exist_ok=True)
    n = int(FPS * DUR)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
           os.path.join(OUT, name)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    with Pool(workers, initializer=_init) as pool:
        for k, (i, buf) in enumerate(pool.imap(_frame, range(n), chunksize=2)):
            p.stdin.write(buf)
            if k % 30 == 0:
                print(f"frame {k}/{n}  {time.time()-t0:.0f}s", flush=True)
    p.stdin.close(); p.wait()
    print("OK ->", os.path.join(OUT, name))

def still(t):
    from PIL import Image
    from world.scene import Scene, render_frame
    os.makedirs(OUT, exist_ok=True)
    a = render_frame(Scene(), t, int(t * FPS))
    path = os.path.join(OUT, f"still_{t}.png")
    Image.fromarray(a).save(path); print(path)

def sheet():
    from PIL import Image
    from engine.core import new_surface, surf_to_np, skia, hx, fill, text, DW
    from assets.character import draw_character, Rig
    os.makedirs(OUT, exist_ok=True)
    poses = [("caminar A", dict(yaw=0, phase=0.7, amp=1, lean=5, shoulder_twist=8)),
             ("caminar B", dict(yaw=0, phase=2.6, amp=1, lean=5, shoulder_twist=8)),
             ("mirar vitrina (espalda)", dict(yaw=80, head_yaw=80, amp=0, stance_w=22, arm_R=-12, elbow_R=50, arm_L=-10, elbow_L=48)),
             ("giro 3/4", dict(yaw=40, head_yaw=45, amp=0, stance_w=12)),
             ("mira a cámara", dict(yaw=0, head_yaw=-34, amp=0))]
    W = 340 * len(poses) + 60
    s, c = new_surface(W, 640, scale=1.5)
    g = skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, 640)], [skia.Color4f(.55, .68, .72, 1), skia.Color4f(.93, .83, .66, 1)])
    p = skia.Paint(); p.setShader(g); c.drawRect(skia.Rect.MakeWH(W, 640), p)
    c.drawRect(skia.Rect.MakeLTRB(0, 560, W, 640), fill(hx("#7d7f86")))
    rig = Rig(); rig.k = 1.0 * rig.p["height"] / 420.0
    for i, (nm, pose) in enumerate(poses):
        x = 190 + i * 340
        draw_character(c, x, 560, pose, rig=rig)
        text(c, nm, x, 610, 20, hx("#1a1620"), align="center", font="Inter-Bold")
    Image.fromarray(surf_to_np(s)).save(os.path.join(OUT, "character_sheet.png"))
    print("sheet OK")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", action="store_true"); ap.add_argument("--still", type=float)
    ap.add_argument("--sheet", action="store_true"); ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    if a.sheet: sheet()
    if a.still is not None: still(a.still)
    if a.video: video(a.workers)
