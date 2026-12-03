#!/usr/bin/env python3
"""Mide la duración del guion con la etapa rápida de voz (solo Kokoro, sin Seed-VC). Reanudable.
  .venv_vc/bin/python medir_guion.py   -> narracion/base_durs.json y narracion/base/<id>.wav
"""
import json, sys, time
from pathlib import Path
import numpy as np, soundfile as sf
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import guion_lineas, tts_base

OUT = AQUI / "narracion"; (OUT / "base").mkdir(parents=True, exist_ok=True)
F = OUT / "base_durs.json"
durs = json.loads(F.read_text()) if F.exists() else {}
L = guion_lineas.lineas()
t0 = time.time()
for i, x in enumerate(L):
    if x["id"] in durs:
        continue
    y, sr = tts_base.sintetizar(x["tts"], "em_alex", 0.97)
    sf.write(OUT / "base" / f"{x['id']}.wav", y, sr)
    durs[x["id"]] = round(len(y) / sr, 2)
    F.write_text(json.dumps(durs, indent=1))
    print(f"{i+1}/{len(L)} {x['id']} {durs[x['id']]}s · acumulado {sum(durs.values())/60:.1f} min · {(time.time()-t0)/60:.1f} min de CPU", flush=True)
tot = sum(durs.values())
pal = sum(len(x["pantalla"].split()) for x in L)
print(f"== TOTAL voz base {tot/60:.1f} min · {pal} palabras · {pal/(tot/60):.0f} palabras/min", flush=True)
