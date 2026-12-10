#!/usr/bin/env python3
"""Deterministically cut the 4 reference clips (24 kHz mono) listed in refs/refs.json from ref_nueva/voz_referencia.mp3.
Faster than elegir_refs.py (which re-scores every window with DNSMOS) and gives exactly the clips used by the round-4 sample.
  python voice_ai/ronda2/cortar_refs.py
"""
import json
import subprocess
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SRC = AQUI.parents[0] / "ref_nueva" / "voz_referencia.mp3"
refs = json.loads((AQUI / "refs" / "refs.json").read_text())
for f in refs:
    w = AQUI / "refs" / f["archivo"]
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(f["t0"]), "-t", str(f["t1"] - f["t0"]), "-i", str(SRC), "-ac", "1", "-ar", "24000", str(w)], check=True)
    print("cut", w.name, round(f["t1"] - f["t0"], 1), "s")
