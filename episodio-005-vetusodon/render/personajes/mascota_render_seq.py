#!/usr/bin/env python3
"""Paso 2 de 2 (entorno .venv_bpy): renderiza assets/mascota3d/poses.json → PNG RGBA (Cycles + OIDN, reanudable) + manifest.json.

  .venv_bpy/bin/python personajes/mascota_render_seq.py [--px 540] [--muestras 16] [--tags gag cameo_06 ...] [--cada N] [--prueba]
--cada N: renderiza 1 de cada N cuadros (pruebas); --prueba: solo 9 cuadros clave del gag a baja resolución.
"""
import argparse
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import mascota_3d as M3  # noqa: E402

OUT = AQUI.parent.parent / "assets" / "mascota3d"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--px", type=int, default=640)
    ap.add_argument("--muestras", type=int, default=16)
    ap.add_argument("--tags", nargs="*")
    ap.add_argument("--cada", type=int, default=1)
    ap.add_argument("--carpeta", default=str(OUT))
    a = ap.parse_args()
    D = json.loads((OUT / "poses.json").read_text())
    carpeta = Path(a.carpeta)
    m = M3.Mascota(px=a.px, muestras=a.muestras, sombra=False)
    man_f = carpeta / "manifest.json"
    man = json.loads(man_f.read_text()) if man_f.exists() else {"fps": D["fps"], "px": a.px, "tags": {}}
    man["px"] = a.px
    for tag, d in D["tags"].items():
        if a.tags and tag not in a.tags:
            continue
        poses = d["poses"][::a.cada]
        fr = M3.render_serie(m, poses, carpeta, tag)
        man["tags"][tag] = dict(dur=d["dur"], paso=a.cada, frames=fr)
        man_f.write_text(json.dumps(man))
    print("hecho; tiempo medio %.2fs/cuadro" % (sum(m.t_render) / max(len(m.t_render), 1)))


if __name__ == "__main__":
    main()
