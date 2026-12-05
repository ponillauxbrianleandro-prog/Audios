#!/usr/bin/env python3
"""Tabla comparativa de candidatos a partir de los eval_*.json que deja evaluar.py (uno por fila).

Uso: python3 resumen_candidatos.py "$VOZ_TRABAJO/prueba/eval_*.json"
Columnas: F0 (Hz), F0rng (rango p5-p95 en semitonos), E4k% (energía sobre 4 kHz), f95 (Hz bajo los que está el 95 % de la energía),
UTMOS/DNS (naturalidad y calidad estimadas), WER (errores de palabra contra el texto original), sim_orig (parecido ECAPA con la voz
original: más bajo = más distinta), sim_ref (parecido con la referencia de timbre), edad estimada y p_hombre.
"""
import glob
import json
import os
import sys

import pandas as pd

pd.set_option("display.width", 250)
filas = []
for f in sorted(glob.glob(sys.argv[1])):
    d = json.load(open(f))
    m, i, t, n, e = d["medidas"], d.get("inteligibilidad", {}), d["parecido_timbre"], d["naturalidad"], d["edad_genero"]
    ref = [v for k, v in t.items() if k.startswith("con_ref_")]
    filas.append({"candidato": os.path.basename(f).replace("eval_", "").replace(".json", ""), "F0": m["f0_mediana_hz"],
                  "F0rng": m["f0_rango_p5_p95_st"], "HNR": m["hnr_db"], "E4k%": m["energia_sobre_4khz_pct"],
                  "f95": m["frecuencia_95pct_energia_hz"], "ruido_dB": m["piso_ruido_db"], "UTMOS": n["utmos22"],
                  "DNS_ovrl": n["dnsmos"]["ovrl"], "WER": i.get("wer_vs_original"), "ritmo": i.get("ritmo_global_sil_s"),
                  "sim_orig": t.get("con_original"), "sim_ref": ref[0] if ref else None, "edad": e["edad_mediana"],
                  "p_hombre": e["p_hombre"]})
print(pd.DataFrame(filas).to_string(index=False))
