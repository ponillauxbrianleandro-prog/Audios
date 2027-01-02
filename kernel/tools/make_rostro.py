#!/usr/bin/env python3
"""Arma `kernel_ai/pro3d/data/rostro_mit.npz`: la cabeza paramétrica de ICT-FaceKit Light (MIT, © 2020 USC Institute for Creative Technologies) en un archivo chico.

    python tools/make_rostro.py /ruta/al/clon/ict-facekit          (https://github.com/USC-ICT/ICT-FaceKit)

Guarda la cabeza media, 100 formas de identidad, los gestos (dispersos) y las coordenadas de textura. Los modos chicos van en int8 y los grandes en int16, cada uno con su
escala: el error máximo queda por debajo de 0,01 mm en identidad y 0,001 mm en gestos. Las unidades son decímetros (Y arriba, Z al frente, +x = izquierda de la persona)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

EXTRAS = ("cheekRaiser_L", "cheekRaiser_R", "PupilDilate_L", "PupilDilate_R")


def _verts(ruta: Path) -> np.ndarray:
    return np.array([[float(t) for t in x.split()[1:4]] for x in ruta.open() if x.startswith("v ")], np.float64) * 0.1


def leer(carpeta: Path) -> dict:
    V, T, F, FT, mat, mats, actual = [], [], [], [], [], [], 0
    for linea in (carpeta / "generic_neutral_mesh.obj").open():
        p = linea.split()
        if not p:
            continue
        if p[0] == "v":
            V.append([float(x) * 0.1 for x in p[1:4]])
        elif p[0] == "vt":
            T.append([float(x) for x in p[1:3]])
        elif p[0] == "usemtl":
            if p[1] not in mats:
                mats.append(p[1])
            actual = mats.index(p[1])
        elif p[0] == "f":
            q = [x.split("/") for x in p[1:]]
            F.append([int(x[0]) - 1 for x in q] + [-1] * (4 - len(q)))
            FT.append([int(x[1]) - 1 for x in q] + [-1] * (4 - len(q)))
            mat.append(actual)
    return {"V": np.array(V), "T": np.array(T), "F": np.array(F), "FT": np.array(FT), "mat": np.array(mat), "mats": mats}


def _entero(d: np.ndarray, tipo) -> tuple:
    tope = np.iinfo(tipo).max
    escala = float(np.abs(d).max()) / tope or 1.0
    return np.round(d / escala).astype(tipo), escala


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("clon", type=Path)
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "kernel_ai" / "pro3d" / "data" / "rostro_mit.npz")
    a = ap.parse_args()
    d = a.clon / "FaceXModel"
    g = leer(d)
    V = g["V"]
    out = {"V": V.astype(np.float32), "F": g["F"].astype(np.int32), "UV": g["T"].astype(np.float32), "FT": g["FT"].astype(np.int32), "mat": g["mat"].astype(np.uint8),
           "mats": np.array(g["mats"])}
    peor, grandes, chicos, eg, ec = 0.0, [], [], [], []
    for k in range(100):
        dd = _verts(d / f"identity{k:03d}.obj") - V
        q, s = _entero(dd, np.int16 if k < 12 else np.int8)
        (grandes if k < 12 else chicos).append(q)
        (eg if k < 12 else ec).append(s)
        peor = max(peor, float(np.abs(q * s - dd).max()))
    out.update(id_g=np.stack(grandes), id_ge=np.array(eg, np.float32), id_c=np.stack(chicos), id_ce=np.array(ec, np.float32))
    j = json.loads((d / "vertex_indices.json").read_text())
    nombres, cuantos, ids, ds, es, peor_g = [], [], [], [], [], 0.0
    for n in list(j["expressions"]) + [x for x in EXTRAS if (d / f"{x}.obj").is_file() and x not in j["expressions"]]:
        dd = _verts(d / f"{n}.obj") - V
        i = np.flatnonzero(np.abs(dd).max(1) > 2e-5)
        q, s = _entero(dd[i], np.int16)
        nombres.append(n)
        cuantos.append(len(i))
        ids.append(i.astype(np.uint16))
        ds.append(q)
        es.append(s)
        peor_g = max(peor_g, float(np.abs(q * s - dd[i]).max()))
    out.update(g_nombres=np.array(nombres), g_n=np.array(cuantos, np.int32), g_i=np.concatenate(ids), g_d=np.concatenate(ds), g_e=np.array(es, np.float32),
               p68=np.array(j["idx_to_landmark_verts"], np.int32))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    viejo = {}
    if a.out.is_file():                                       # los puntos calibrados con la red de la cara se conservan
        with np.load(a.out, allow_pickle=False) as z:
            viejo = {k: z[k] for k in z.files if k.startswith("mp_")}
    np.savez_compressed(a.out, **out, **viejo)
    print(f"{a.out}: {a.out.stat().st_size / 1e6:.2f} MB · {len(V)} vértices · {len(g['F'])} caras · 100 identidades (error máx {peor * 100:.4f} mm) · {len(nombres)} gestos (error máx {peor_g * 100:.5f} mm)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
