#!/usr/bin/env python3
"""Exporta los apoyos reales del animal (cada pisada del motor) a `eventos_motor.json` para que la mezcla (mezcla_v13) los use como pisadas del foley.

  .venv_render/bin/python exportar_motor.py [--max N]
Formato: {índice_de_plano: [[t_en_el_plano, pata, peso], …]}   (peso 1,0 = pisada normal; 0,6 = amasar/suave)
No dibuja nada: solo avanza el actor del plano a 24 fps.
"""
import argparse
import json
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=0)
    a = ap.parse_args()
    from pipeline import Pipeline
    from pintura import tomas_nuevas as TN
    P = Pipeline()
    P._nuevo()
    out = {}
    t0 = time.time()
    n = 0
    for i, pl in enumerate(P.planos):
        if pl["modo"] not in ("paisaje", "gag") or i not in P._asign:
            continue
        if pl["tipo"].startswith("inserto") and pl.get("accion") not in ("caminar", "girar", "jugar", "rastrear"):
            continue
        shot, meta = TN.construir(pl, P._asign[i], 1280, 720)
        dur = pl["dur"]
        k = 0
        while k / 24.0 <= dur:
            shot["cam"](k / 24.0, 1280, 720)
            k += 1
        ev = meta["eventos_sonido"]() if callable(meta.get("eventos_sonido")) else []
        pasos = []
        for e in ev:
            te = float(e[0]) - TN.LEAD
            if 0.0 <= te <= dur and (len(e) < 2 or e[1] in ("paso", None) or isinstance(e[1], int)):
                pasos.append([round(te, 3), int(e[-1]) if isinstance(e[-1], (int, float)) else 0, 1.0])
        if pasos:
            out[i] = pasos
        n += 1
        if a.max and n >= a.max:
            break
        if n % 40 == 0:
            print(n, f"{time.time() - t0:.0f}s", flush=True)
    (AQUI / "eventos_motor.json").write_text(json.dumps(out))
    print("planos con pisadas:", len(out), "de", n, f"· {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
