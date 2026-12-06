#!/usr/bin/env python3
"""Renderiza assets/mascota3d/poses.json con la mascota dibujada por código (pintura/mascota_proc.py, sin Blender) → assets/mascota_proc/*.png + manifest.json.
Mismo formato que `mascota_render_seq.py` (lo lee `sprites3d.py`).  Reanudable.

  .venv_render/bin/python personajes/mascota_render_proc.py [--px 960] [--tags gag cameo_06 …] [--cada N]
"""
import argparse
import json
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(RAIZ))
from pintura.mascota_proc import MascotaProc, a_png  # noqa: E402

ENT = RAIZ.parent / "assets" / "mascota3d" / "poses.json"
OUT = RAIZ.parent / "assets" / "mascota_proc"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--px", type=int, default=960)
    ap.add_argument("--tags", nargs="*")
    ap.add_argument("--cada", type=int, default=1)
    a = ap.parse_args()
    D = json.loads(ENT.read_text())
    OUT.mkdir(parents=True, exist_ok=True)
    m = MascotaProc(px=a.px)
    man = {"fps": D["fps"], "px": a.px, "tags": {}}
    mf = OUT / "manifest.json"
    if mf.exists():
        old = json.loads(mf.read_text())
        if old.get("px") == a.px:
            man = old
    t0 = time.time()
    for tag, d in D["tags"].items():
        if a.tags and tag not in a.tags:
            continue
        frames = []
        for i, pose in enumerate(d["poses"][:: a.cada]):
            if pose.get("vis", True) is False:
                frames.append(dict(png=None, ax=0.0, ay=0.0))
                continue
            f = OUT / ("%s_%04d.png" % (tag, i))
            pre, ax, ay = m.capa(pose)
            if not f.exists():
                a_png(pre, f)
            frames.append(dict(png=f.name, ax=round(ax, 2), ay=round(ay, 2)))
            if i % 100 == 0:
                print("%s %d/%d  %.0fs" % (tag, i, len(d["poses"]), time.time() - t0), flush=True)
        man["tags"][tag] = dict(dur=d["dur"], paso=a.cada, frames=frames)
        mf.write_text(json.dumps(man))
    print("hecho en %.0fs" % (time.time() - t0))


if __name__ == "__main__":
    main()
