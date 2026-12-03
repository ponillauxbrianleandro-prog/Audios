#!/usr/bin/env python3
"""Muestra para el autor (hito C2): voz humanizada (B) y, de las mismas frases, la cadena aprobada sin humanizar (A).
  .venv_vc/bin/python muestra_c2.py [--pasos 20] [--cfg 0.7]  ->  muestras/c2/B_humanizada.mp3, A_aprobada.mp3
"""
import argparse, json, os, subprocess, sys
from pathlib import Path
import numpy as np, soundfile as sf
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI)); os.environ["VC_F0"] = "1"
import guion_lineas, humanizar_v2 as H, postproceso_voz as P
import torch
from vc_convert import VC

ap = argparse.ArgumentParser(); ap.add_argument("--pasos", type=int, default=20); ap.add_argument("--cfg", type=float, default=0.7)
a = ap.parse_args()
REF = AQUI / "voces" / "voz_final_referencia_t22.mp3"
OUT = AQUI / "muestras" / "c2"; OUT.mkdir(parents=True, exist_ok=True)
L = {x["id"]: x for x in guion_lineas.lineas()}
B_IDS = ["01_0", "01_1", "15_0", "15_2", "34a_5"]
A_IDS = ["01_0", "01_1"]
vc = VC(device=torch.device("cpu"))
SRo = P.SR_OUT
def mp3(y, ruta):
    tmp = ruta.with_suffix(".wav"); sf.write(tmp, y, SRo)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-b:a", "192k", str(ruta)], check=True); tmp.unlink()
gap = np.zeros(int(0.55 * SRo), np.float32)
# B: humanizada, con dos configuraciones de Seed-VC (la aprobada y la rápida sin guía CFG)
CONF = [("B1_humanizada_20pasos_cfg07", 20, 0.7), ("B2_humanizada_rapida_12pasos_cfg0", 12, 0.0)]
fuentes = {}
for i in B_IDS:
    src, meta = H.humanizar_linea(L[i])
    fuentes[i] = (src[int(meta["lead"] * H.SR):], meta)
for nombre, pasos, cfg in CONF:
    piezas = []
    for i in B_IDS:
        habla, meta = fuentes[i]
        tmp = OUT / f"_{i}.wav"; sf.write(tmp, habla, H.SR)
        sr2, y = vc.convertir(tmp, REF, pasos, cfg=cfg, f0=True, semitonos=meta["semi"]); tmp.unlink()
        fin = P.procesar(y, sr2, meta); piezas += [fin, gap]
        print(nombre, i, f"{len(fin)/SRo:.1f}s", flush=True)
    mp3(np.concatenate(piezas), OUT / f"{nombre}.mp3")
# A: cadena aprobada, mismas frases, sin humanizar ni posprocesar (velocidad fija 0,97 como la muestra aprobada)
import tts_base
piezas = []
for i in A_IDS:
    y0, sr0 = tts_base.sintetizar(L[i]["tts"], "em_alex", 0.97)
    tmp = OUT / f"_a{i}.wav"; sf.write(tmp, y0, sr0)
    sr2, y = vc.convertir(tmp, REF, a.pasos, cfg=a.cfg, f0=True, semitonos=-3.5); tmp.unlink()
    y = np.asarray(y, np.float32)
    piezas += [np.interp(np.linspace(0, len(y) - 1, int(len(y) * SRo / sr2)), np.arange(len(y)), y).astype(np.float32) * 0.8, gap]
    print("A", i, flush=True)
mp3(np.concatenate(piezas), OUT / "A_aprobada_sin_humanizar.mp3")
print("== MUESTRA C2 LISTA", flush=True)
