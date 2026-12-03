#!/usr/bin/env python3
"""Genera la narración completa del guion v3 con la VOZ FINAL (elegida por el autor: versión «grave», -3,5 semitonos).

Cadena: texto -> fonemas rioplatenses (Kokoro-82M, voz em_alex, velocidad irregular por línea) -> Seed-VC modo F0
        (timbre de voces/voz_final_referencia_t22.mp3, tono ajustado a la mediana de esa voz y -3,5 semitonos, 20 pasos).
Reanudable: una línea = un wav en narracion/<escena>_<n>.wav. Escribe narracion/durs.json.

  .venv_vc/bin/python generar_narracion.py [--limite N] [--desde ID] [--pasos 20]
"""
import argparse, json, os, re, sys, time
from pathlib import Path
import numpy as np, soundfile as sf
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import tts_base
from vc_convert import VC   # carga Seed-VC (cambia el directorio de trabajo a tools/seed-vc)
import torch

GUION = AQUI.parent / "episodio-005-vetusodon" / "guion_v3.md"
REF = AQUI / "voces" / "voz_final_referencia_t22.mp3"
OUT = AQUI / "narracion"; OUT.mkdir(exist_ok=True)
SEMITONOS = -3.5


def lineas():
    esc = 0; n = 0; out = []
    for l in GUION.read_text().splitlines():
        m = re.match(r"## (\d+b?c?)\s*·", l)
        if m: esc = m.group(1); n = 0; continue
        m = re.match(r"V: (.+)", l)
        if m: out.append((f"{esc}_{n}", m.group(1).strip())); n += 1
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--limite", type=int); ap.add_argument("--pasos", type=int, default=20)
    a = ap.parse_args()
    L = lineas()[: a.limite] if a.limite else lineas()
    vc = VC(device=torch.device("cpu")) if os.environ.get("VC_F0") == "1" else None
    if vc is None:
        os.environ["VC_F0"] = "1"; vc = VC(device=torch.device("cpu"))
    durs_f = OUT / "durs.json"; durs = json.loads(durs_f.read_text()) if durs_f.exists() else {}
    t0 = time.time()
    for i, (k, txt) in enumerate(L):
        f = OUT / f"{k}.wav"
        if f.exists(): continue
        rng = np.random.default_rng(abs(hash(k)) % (2**32))
        vel = float(np.clip(rng.normal(0.97, 0.04), 0.88, 1.06))          # ritmo irregular por línea
        x, sr = tts_base.sintetizar(txt, "em_alex", vel)
        tmp = OUT / f"_src_{k}.wav"; sf.write(tmp, x, sr)
        sr2, y = vc.convertir(tmp, REF, a.pasos, f0=True, semitonos=SEMITONOS)
        sf.write(f, y, sr2); tmp.unlink(missing_ok=True)
        durs[k] = round(len(y) / sr2, 2); durs_f.write_text(json.dumps(durs, indent=1))
        print(f"{i+1}/{len(L)} {k} {durs[k]}s · {(time.time()-t0)/60:.1f} min", flush=True)
    print("== NARRACION LISTA", flush=True)
