"""CLI: genera estilos sintéticos etiquetados en fragmentos chicos y REANUDABLES (si se corta, no se pierde lo ya hecho).

    python -m kernel_ai.learning.gen_data --prefix train --start 0 --count 1200 --out-dir DATOS
    -> DATOS/train_0000000.npz, train_0000100.npz, ...   (un archivo por `--chunk` muestras; los que ya existen se saltean)

Cada muestra sale de una semilla: la misma semilla da la misma imagen y las mismas etiquetas. El conjunto de prueba usa
semillas distintas (100000+) y por eso no comparte escenas con el de entrenamiento."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

from . import synth


def make_chunk(start: int, count: int, side: int):
    imgs, labs, seeds = [], [], []
    for i in range(start, start + count):
        try:
            im, lab = synth.render_sample(i, side)
        except Exception as e:                      # una muestra mala no debe tirar el fragmento
            print(f"seed {i}: {type(e).__name__}: {e}", file=sys.stderr)
            continue
        imgs.append(im)
        labs.append(lab)
        seeds.append(i)
    return imgs, labs, seeds


def save_chunk(path: Path, imgs, labs, seeds):
    tmp = path.with_suffix(".tmp.npz")                # escritura atómica: un corte nunca deja un fragmento a medias
    np.savez_compressed(tmp, imgs=np.stack(imgs), labels=np.array([json.dumps(l) for l in labs]), seeds=np.array(seeds))
    os.replace(tmp, path)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="train", choices=["train", "test"])
    ap.add_argument("--start", type=int, required=True)
    ap.add_argument("--count", type=int, required=True)
    ap.add_argument("--chunk", type=int, default=100)
    ap.add_argument("--side", type=int, default=128)
    ap.add_argument("--out-dir", required=True)
    a = ap.parse_args(argv)
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    t0, done = time.time(), 0
    for s in range(a.start, a.start + a.count, a.chunk):
        n = min(a.chunk, a.start + a.count - s)
        path = out / f"{a.prefix}_{s:07d}.npz"
        if path.exists():
            print(f"{path.name}: ya existe, se saltea", flush=True)
            continue
        imgs, labs, seeds = make_chunk(s, n, a.side)
        if imgs:
            save_chunk(path, imgs, labs, seeds)
        done += len(imgs)
        print(f"{path.name}: {len(imgs)}/{n} muestras ({time.time() - t0:.0f}s)", flush=True)
    print(f"listo: {done} muestras nuevas en {time.time() - t0:.0f}s -> {out}", flush=True)


if __name__ == "__main__":
    main()
