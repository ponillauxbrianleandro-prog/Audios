#!/usr/bin/env python3
"""Prueba sintética de volumen de un tronco (ronda 5): dibuja UN árbol aislado a varias distancias sobre fondo liso, sin niebla ni etalonaje, con el `flora` actual y con
el estado anterior (se saca de git: `--rev`, por defecto 996b180 = antes de los cambios de la ronda 5) y mide el perfil lateral de luminancia del tronco: (p90−p10)/media (0 = raya plana) y el ancho en px.

  python test_tronco_r5.py [--rev COMMIT] [--guardar DIR]
"""
import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("NUMBA_NUM_THREADS", "2")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import cv2
import importlib
import subprocess


def correr(modname, esp, dist, guardar=None):
    fl = importlib.import_module("pintura." + modname)
    B = fl.Banco(nvar=3)
    W, H = 1280, 720
    f = 0.5 * W / np.tan(np.radians(30))
    camv = np.array([0.0, 1.2, 0.0, 1.0, 0.0, f, W / 2, H / 2], np.float64)
    luz = np.array([-0.50, 0.62, -0.42, -0.6, -0.8, 0.0, 0.62 * 0.95 * 1.35, 0.46], np.float64)
    luz[:3] /= np.linalg.norm(luz[:3])
    viento = np.array([0.8, 0.6, 0.0, 0.33, 1.0, 0.0], np.float64)
    out = []
    ie = fl.ESPECIES.index(esp)
    for z in dist:
        fb = np.zeros((H, W, 4), np.float32)
        lod = 0 if z < 9 else (1 if z < 24 else (2 if z < 70 else 3))
        inst = np.zeros((1, 15), np.float64)
        inst[0, :5] = (0.0, z, 0.0, 1.0, 0.0)
        inst[0, 5], inst[0, 6], inst[0, 7] = ie, 1, lod
        inst[0, 8:11] = 1.0
        inst[0, 11] = 1.0
        fl.dibujar(fb, camv, luz, viento, np.zeros((8, 4)), 0, inst, B.tab, B.PR, 0.0, 1.0)
        a = fb[..., 3]
        lum = fb[..., 0] * 0.2126 + fb[..., 1] * 0.7152 + fb[..., 2] * 0.0722
        # fila a 1,5 m de altura (por encima de la base, por debajo de las ramas)
        hm = 0.8 if esp == "conifer" else 1.5        # altura de la fila medida (m): por encima de la base y por debajo de las ramas
        y = int(H / 2 - f * (hm - 1.2) / z)
        fila = a[y] > 0.6
        xs = np.nonzero(fila)[0]
        if len(xs) < 3:
            out.append((z, None, 0))
            continue
        # el tronco es el grupo de columnas más cercano al centro
        cx = W // 2
        g = xs[np.abs(xs - cx) < max(8, 0.6 * (xs.max() - xs.min()) + 8)]
        p = lum[y, g.min():g.max() + 1]
        red = float((np.quantile(p, 0.9) - np.quantile(p, 0.1)) / max(p.mean(), 1e-6))
        out.append((z, red, int(g.max() - g.min() + 1)))
        if guardar:
            c = (np.clip(fb[..., :3] * 255, 0, 255)).astype(np.uint8)
            cv2.imwrite(str(Path(guardar) / ("%s_%s_%03d.png" % (modname, esp, z))), c[..., ::-1][max(0, y - 90):y + 90, cx - 160:cx + 160])
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--guardar", default="")
    ap.add_argument("--rev", default="996b180")
    a = ap.parse_args()
    raiz = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=Path(__file__).resolve().parent, text=True).strip()
    src = subprocess.check_output(["git", "show", "%s:episodio-005-vetusodon/render/pintura/flora.py" % a.rev], cwd=raiz, text=True)
    (Path(__file__).resolve().parent / "pintura" / "flora_old.py").write_text(src)          # copia temporal (en .gitignore)
    if a.guardar:
        Path(a.guardar).mkdir(parents=True, exist_ok=True)
    dist = [5, 9, 15, 25, 40, 70]
    print("especie    dist(m)  ancho_px antes→después   redondez antes→después")
    for esp in ("tree", "conifer"):
        A = correr("flora_old", esp, dist, a.guardar or None)
        N = correr("flora", esp, dist, a.guardar or None)
        for (z, ra, wa), (_, rn, wn) in zip(A, N):
            print("%-9s %6d   %4d → %-4d        %s → %s" % (esp, z, wa, wn, "-" if ra is None else "%.3f" % ra, "-" if rn is None else "%.3f" % rn))
