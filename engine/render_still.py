#!/usr/bin/env python3
"""Uso: python -m engine.render_still skyline out.png [escala]"""
import sys, time, numpy as np
from .util import save, hex2rgb

def main(name, out, scale=0.5):
    W, H = int(1080 * float(scale)), int(1920 * float(scale))
    t = time.time()
    if name == "skyline":
        from .scenes import vice_skyline
        img, info = vice_skyline.render(W, H)
    if name in ("night_neon", "golden_lot", "dusk_hwy"):
        from .scenes import street
        im, em, info = street.build(W, H, name); img = street.grade(im, em, info["P"], tone=(hex2rgb("#140a38"), hex2rgb("#b83a86"), hex2rgb("#ffcf9a")))
    save(img, out); print(f"{name} {W}x{H}: {time.time()-t:.1f}s -> {out}")

if __name__ == "__main__":
    main(*sys.argv[1:])
