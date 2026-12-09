#!/usr/bin/env python3
"""Mide (y deja en la caché `<mont>/_medidas.json`) todas las tomas MONTADAS que aún no estén medidas, sin armar ninguna muestra.
Sirve para ir adelantando trabajo mientras `gen_cb_v2.py` sigue generando; `seleccionar_v2.py` después reutiliza la caché y solo mide el total.

  voice_ai/.venv_eval/bin/python voice_ai/ronda4/medir_lote.py --mont voice_ai/ronda4/mont_v7p
"""
import argparse
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import seleccionar_v2 as S  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mont", required=True)
    a = ap.parse_args()
    mont = Path(a.mont)
    L = {l["id"]: l for l in S.GL.lineas()}
    o = S.OjosVoz()
    cache_f = mont / "_medidas.json"
    cache = json.loads(cache_f.read_text()) if cache_f.exists() else {}
    n = 0
    for w in sorted(mont.glob("*__ref*.wav")):
        lid = w.name.split("__")[0]
        if lid not in L:
            continue
        try:
            S.medir_toma(o, w, L[lid]["tts"], cache, cache_f)
            n += 1
        except Exception as e:  # noqa: BLE001
            print("ERROR", w.name, str(e)[:160], flush=True)
    print("tomas con medida:", n, flush=True)


if __name__ == "__main__":
    main()
