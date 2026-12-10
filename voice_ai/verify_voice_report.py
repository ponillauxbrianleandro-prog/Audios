#!/usr/bin/env python3
"""Compare the regenerated lines (_verify/muestra_verif_informe.json) with the saved round-4 sample and the hard filters of seleccionar_v2."""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
new = json.loads((AQUI / "_verify" / "muestra_verif_informe.json").read_text())["por_linea"]
old = json.loads((AQUI / "ronda4" / "muestra_v2_informe.json").read_text())["por_linea"]
ok_all = True
print(f"{'line':7} {'sim':>11} {'WER':>11} {'fall st':>13} {'syl/s':>11}   (new / saved)")
for lid in sys.argv[1].split(","):
    n, o = new[lid], old.get(lid, {})
    fails = []
    # the saved sample is the truth: absolute filters of seleccionar_v2, but a line the saved sample also "failed" (Whisper cannot spell
    # Greek/Zulu names, e.g. 04_0 WER 0.39) only has to reproduce it, not beat it
    if n["similitud"] < min(0.72, o.get("similitud", 0.72) - 0.03): fails.append("similarity below saved sample")
    if n["wer"] > max(0.25, o.get("wer", 0.0) + 0.05): fails.append("WER above saved sample")
    if n["caida_final_st"] < -2: fails.append("final fall<-2st")
    if not (5.6 <= n["articulacion_sil_s"] <= 8.4): fails.append("rate out of 5.6-8.4")
    ok_all &= not fails
    print(f"{lid:7} {n['similitud']:.2f}/{o.get('similitud', float('nan')):.2f} {n['wer']:.2f}/{o.get('wer', float('nan')):.2f} "
          f"{n['caida_final_st']:+.2f}/{o.get('caida_final_st', float('nan')):+.2f} {n['articulacion_sil_s']:.2f}/{o.get('articulacion_sil_s', float('nan')):.2f}  {'FAIL ' + ','.join(fails) if fails else 'ok'}")
print("VOICE VERIFY:", "PASS" if ok_all else "FAIL")
sys.exit(0 if ok_all else 1)
