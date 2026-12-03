#!/usr/bin/env python3
"""Busca, para los planos marcados por qa_visibilidad, una cámara en la que el animal SÍ se vea y guarda el ajuste en encuadres.json.

  python afinar_encuadres.py 36,107,263 [--salida enc_tmp.json]        (después: unir con encuadres.json)
Variantes por tipo de plano (altura/distancia de cámara, lado, sin planta de primer plano); se queda con la primera que pasa y, si ninguna pasa, con la de mayor área.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import qa_visibilidad as Q  # noqa: E402

VARIANTES = {
    "gran_angular": [dict(), dict(dist=5.0), dict(dist=5.0, h=1.7), dict(dist=4.4, h=1.7, fg0=1), dict(dist=6.2, h=2.3, fg0=1), dict(dist=4.4, h=2.0, lado=-1.0),
                     dict(dist=4.4, h=2.0, lado=1.0, fg0=1), dict(dist=3.6, h=1.5, fg0=1), dict(dist=3.4, h=2.4, fg0=1, lado=-1.0), dict(dist=3.0, h=1.3, fg0=1, lado=1.0)],
    "picado": [dict(), dict(dist=4.5), dict(dist=4.5, h=7.0), dict(dist=3.0, h=6.0), dict(dist=6.0, h=8.0)],
    "silueta": [dict(), dict(lado=-1.0), dict(lado=1.0, sil=(2.2, -2.0, 0.30)), dict(lado=-1.0, sil=(2.2, -2.0, 0.30)), dict(lado=1.0, sil=(1.2, -3.6, 0.15)),
                dict(lado=-1.0, sil=(1.2, -3.6, 0.15)), dict(lado=1.0, sil=(2.6, -1.2, 0.45)), dict(lado=-1.0, sil=(2.6, -1.2, 0.45))],
}


def puntaje(v, u):
    ok = sum(x >= u for x in v) >= 2 and min(v) >= 0.0
    return (1 if ok else 0, float(np.sum(v)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids")
    ap.add_argument("--salida", default=str(AQUI / "enc_tmp.json"))
    a = ap.parse_args()
    from pipeline import Pipeline
    P = Pipeline()
    P._motor()
    import escenario as esc
    pl = json.loads((AQUI / "planos.json").read_text())
    out = {}
    for i in (int(x) for x in a.ids.split(",")):
        p = pl[i]
        key = "%s_%s" % (p["esc"], p["k"])
        u = Q.umbral(p["tipo"])
        mejor = None
        for var in VARIANTES[p["tipo"]]:
            esc._ENC = {key: var}
            try:
                v = Q.medir(P, esc, p)
            except Exception as e:  # noqa: BLE001
                print("  error", var, e, flush=True)
                continue
            sc = puntaje(v, u)
            print(i, p["tipo"], var, [round(x, 3) for x in v], "OK" if sc[0] else "", flush=True)
            if mejor is None or sc > mejor[0]:
                mejor = (sc, var, v)
            if sc[0]:
                break
        out[key] = dict(mejor[1], _areas=[round(x, 4) for x in mejor[2]], _ok=bool(mejor[0][0]))
        Path(a.salida).write_text(json.dumps(out, indent=1))
    print("LISTO", {k: v["_ok"] for k, v in out.items()})


if __name__ == "__main__":
    main()
