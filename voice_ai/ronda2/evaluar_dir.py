#!/usr/bin/env python3
"""Evalúa todos los wav de una carpeta de líneas (nombre <id>__ref<N>.wav) con ojos_voz y agrupa por referencia.
  voice_ai/.venv_eval/bin/python voice_ai/ronda2/evaluar_dir.py voice_ai/ronda2/bake/cb_B [salida.json]
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
import guion_lineas as GL  # noqa: E402
from ojos_voz import OjosVoz  # noqa: E402

COLS = ("similitud_hablante", "wer", "dnsmos_ovrl", "pal_min_totales", "pal_min_articulacion", "f0_mediana_hz", "f0_rango_p5_p95_st", "f0_desvio_por_frase_st", "energia_desvio_db", "arousal")


def main():
    carpeta = Path(sys.argv[1])
    L = {l["id"]: l for l in GL.lineas()}
    o = OjosVoz()
    filas = {}
    for w in sorted(carpeta.glob("*__ref*.wav")):
        lid = w.name.split("__")[0]
        r = o.medir(w, texto=L[lid]["tts"])
        filas[w.stem] = r
        print(w.stem, {k: (round(float(r.get(k)), 3) if r.get(k) is not None else None) for k in COLS}, flush=True)
    grupo = defaultdict(list)
    for k, r in filas.items():
        grupo[k.split("__")[1]].append(r)
    resumen = {g: {c: round(float(np.mean([r[c] for r in rs if r.get(c) is not None])), 3) for c in COLS} for g, rs in grupo.items()}
    print("\nPROMEDIO por referencia")
    for g, v in resumen.items():
        print(g, v)
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(json.dumps(dict(filas=filas, resumen=resumen), indent=1, ensure_ascii=False, default=float))


if __name__ == "__main__":
    main()
