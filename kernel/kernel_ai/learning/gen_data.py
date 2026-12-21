"""CLI: genera un fragmento (shard) de estilos sintéticos etiquetados.  python -m kernel_ai.learning.gen_data --start 0 --count 100 --out s0.npz"""
from __future__ import annotations

import argparse
import json
import sys
import time

import numpy as np

from . import synth


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, required=True)
    ap.add_argument("--count", type=int, required=True)
    ap.add_argument("--side", type=int, default=128)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    imgs, labs = [], []
    t0 = time.time()
    for i in range(a.start, a.start + a.count):
        try:
            im, lab = synth.render_sample(i, a.side)
        except Exception as e:                      # una muestra mala no debe tirar el fragmento
            print(f"seed {i}: {type(e).__name__}: {e}", file=sys.stderr)
            continue
        imgs.append(im)
        labs.append(lab)
        if (len(imgs) % 50) == 0:
            print(f"{len(imgs)}/{a.count} ({time.time() - t0:.0f}s)", flush=True)
    np.savez_compressed(a.out, imgs=np.stack(imgs), labels=np.array([json.dumps(l) for l in labs]))
    print(f"listo: {len(imgs)} muestras en {time.time() - t0:.0f}s -> {a.out}", flush=True)


if __name__ == "__main__":
    main()
