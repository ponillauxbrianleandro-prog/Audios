#!/usr/bin/env python3
"""QA de encuadre: ¿se ve el animal protagonista en cada plano de paisaje?

Para cada plano con animal renderiza (a baja resolución) 3 instantes con y sin animales y mide el área que cambia.
  python qa_visibilidad.py [--solo 100-200] [--salida qa_vis.json]
Un plano falla si el animal se ve (área ≥ 1,2 % del cuadro; 0,7 % en gran angular) en menos de 2 de los 3 instantes.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
W, H = 480, 270
INSERTOS = ("inserto_insecto", "inserto_flora")


def umbral(tipo):
    """Área mínima visible: el gran angular muestra al animal chico a propósito (pero presente)."""
    return 0.007 if tipo == "gran_angular" else 0.012


def medir(P, esc, pl, fr=(0.15, 0.5, 0.85)):
    sh = esc.construir(pl)
    sin = dict(sh)
    sin["animals"] = lambda t: []
    out = []
    for f in fr:
        t = pl["dur"] * f
        a = esc.fotograma(sh, t, W, H)
        b = esc.fotograma(sin, t, W, H)
        d = np.abs(a - b).max(-1) > 0.06
        out.append(float(d.mean()))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo", default="")
    ap.add_argument("--salida", default=str(AQUI / "qa_vis.json"))
    a = ap.parse_args()
    from render_planos import parsear
    pl = json.loads((AQUI / "planos.json").read_text())
    sel = parsear(a.solo) if a.solo else set(range(len(pl)))
    from pipeline import Pipeline
    P = Pipeline()
    P._motor()
    import escenario as esc
    res = {}
    t0 = time.time()
    for i, p in enumerate(pl):
        if i not in sel or p["modo"] not in ("paisaje", "gag") or p["tipo"] in INSERTOS:
            continue
        if p["modo"] in ("libreta", "info") and P.escenas and False:
            continue
        # los planos de libreta/info que caen a paisaje (sin lámina) se miden igual; los demás se descartan al no tener animales en escena
        try:
            res[i] = medir(P, esc, p)
        except Exception as e:  # noqa: BLE001
            res[i] = [-1, -1, -1]
        if len(res) % 25 == 0:
            print(len(res), "planos", f"{time.time() - t0:.0f}s", flush=True)
            Path(a.salida).write_text(json.dumps(res))
    Path(a.salida).write_text(json.dumps(res))
    malos = [i for i, v in res.items() if sum(x >= umbral(pl[i]["tipo"]) for x in v) < 2]
    print("MALOS:", len(malos), "de", len(res), malos)


if __name__ == "__main__":
    main()
