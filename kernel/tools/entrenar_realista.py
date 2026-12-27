"""Entrena una escena con referencia decreciente (igual que `kernel escena entrenar`).
    python tools/entrenar_realista.py ESCENA.json REFERENCIA.jpg SALIDA_DIR [--siempre 320 --por-tramo 45]"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kernel_ai.pro3d import entrenar as E          # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("escena"), ap.add_argument("referencia"), ap.add_argument("salida")
ap.add_argument("--siempre", type=int, default=320), ap.add_argument("--por-tramo", type=int, default=45), ap.add_argument("--semilla", type=int, default=0)
a = ap.parse_args()
t0 = time.time()
r = E.entrenar(json.loads(Path(a.escena).read_text(encoding="utf-8")), a.referencia, a.salida, siempre=a.siempre, por_tramo=a.por_tramo, semilla=a.semilla,
               aviso=lambda h: h[0] % 20 == 0 and print(f"intento {h[0]} · consultas {h[1]} · error {h[2]} · {h[3]} · {time.time() - t0:.0f} s", flush=True))
print("error", r["error_inicial"], "->", r["error_final"], "con", r["consultas"], "consultas")
