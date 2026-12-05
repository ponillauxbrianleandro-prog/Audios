#!/usr/bin/env python3
"""Paso 1 de 2 (entorno .venv_render): lista, cuadro a cuadro a 30 fps, la pose 3D de la mascota en el gag y en cada cameo → assets/mascota3d/poses.json.
Paso 2 (entorno .venv_bpy): `mascota_render_seq.py` renderiza esas poses a PNG RGBA y escribe manifest.json.

  .venv_render/bin/python personajes/mascota_secuencias.py
"""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI)); sys.path.insert(0, str(AQUI.parent))
import cameos as CA  # noqa: E402
import gag_v5 as GA  # noqa: E402
import mascota_mapa as MM  # noqa: E402

FPS = 30
OUT = AQUI.parent.parent / "assets" / "mascota3d"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    D = {"fps": FPS, "tags": {}}
    n = int(GA.DUR * FPS) + 1
    gag = []
    for k in range(n):
        t = k / FPS
        m = GA.estado(t)["masc"]
        p = dict(m["pose"])
        P = MM.pose3d(p, t)
        if not m["vis"]:
            P["vis"] = False
        gag.append(P)
    D["tags"]["gag"] = dict(dur=GA.DUR, poses=gag)
    for c in CA.CAMEOS:
        n = int(c["dur"] * FPS) + 1
        poses = []
        for k in range(n):
            t = k / FPS
            _x, _y, p = CA.estado(c, t)
            poses.append(MM.pose3d(dict(p), t))
        D["tags"]["cameo_" + c["esc"]] = dict(dur=c["dur"], poses=poses)
    (OUT / "poses.json").write_text(json.dumps(D))
    print({k: len(v["poses"]) for k, v in D["tags"].items()})


if __name__ == "__main__":
    main()
