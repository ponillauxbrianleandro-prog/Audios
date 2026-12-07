#!/usr/bin/env python3
"""Genera líneas del guion con F5-TTS (modelo en español jpgallegoar/F5-Spanish) clonando timbre Y estilo de un trozo de la voz del autor.

  voice_ai/.venv_f5/bin/python voice_ai/ronda2/gen_f5.py --refs 1,2 --lineas 01_0,01_1 --salida voice_ai/ronda2/bake/f5 [--velocidad 1.05] [--nfe 32] [--cfg 2.0] [--semilla 7]

Salida: <salida>/<id>__ref<N>.wav (24 kHz) y tiempos.json. Cada línea se parte en frases (≤ 25 palabras) y se une con pausas cortas e irregulares (0,12–0,38 s).
Marcas del guion → velocidad: energía ×1,06 · rápido ×1,08 · lento ×0,92 · ternura ×0,94 · aparte ×1,04 (ver MARCA_VEL).
Los trozos de referencia y su transcripción salen de ronda2/refs/refs.json (los elige elegir_refs.py).
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
import guion_lineas as GL  # noqa: E402

MARCA_VEL = {"energia": 1.06, "rapido": 1.08, "lento": 0.92, "ternura": 0.94, "aparte": 1.04, "ironia": 1.0, "grave": 0.97}
SR = 24000


def frases(txt, maxp=25):
    partes = re.split(r"(?<=[.!?…:;])\s+", txt.strip())
    out, cur = [], ""
    for p in partes:
        if cur and len((cur + " " + p).split()) > maxp:
            out.append(cur)
            cur = p
        else:
            cur = (cur + " " + p).strip()
    if cur:
        out.append(cur)
    return out


def cargar_modelo():
    from huggingface_hub import hf_hub_download
    from f5_tts.api import F5TTS
    ck = hf_hub_download("jpgallegoar/F5-Spanish", "model_1250000.safetensors")
    voc = hf_hub_download("jpgallegoar/F5-Spanish", "vocab.txt")
    return F5TTS(model="F5TTS_Base", ckpt_file=ck, vocab_file=voc, device="cpu")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refs", default="1")
    ap.add_argument("--lineas", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--velocidad", type=float, default=1.05)
    ap.add_argument("--nfe", type=int, default=32)
    ap.add_argument("--cfg", type=float, default=2.0)
    ap.add_argument("--semilla", type=int, default=7)
    a = ap.parse_args()
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    refs = json.loads((AQUI / "refs" / "refs.json").read_text())
    L = {l["id"]: l for l in GL.lineas()}
    modelo = cargar_modelo()
    rng = np.random.RandomState(a.semilla)
    tiempos = {}
    for rn in [int(r) for r in a.refs.split(",")]:
        ref = refs[rn - 1]
        for lid in a.lineas.split(","):
            l = L[lid]
            vel = a.velocidad
            for m in l["marcas"]:
                vel *= MARCA_VEL.get(m, 1.0)
            t0 = time.time()
            trozos = []
            for k, fr in enumerate(frases(l["tts"])):
                wav, sr, _ = modelo.infer(ref_file=str(AQUI / "refs" / ref["archivo"]), ref_text=ref["texto"], gen_text=fr, speed=vel, nfe_step=a.nfe, cfg_strength=a.cfg,
                                          remove_silence=False, seed=a.semilla + k)
                w = np.asarray(wav, np.float32)
                act = np.where(np.abs(w) > 0.01 * np.abs(w).max())[0]            # recorta silencio de bordes (deja 40 ms)
                w = w[max(0, act[0] - int(0.04 * sr)): act[-1] + int(0.04 * sr)]
                trozos.append(w)
                trozos.append(np.zeros(int(sr * rng.uniform(0.12, 0.38)), np.float32))
            y = np.concatenate(trozos[:-1])
            sf.write(out / ("%s__ref%d.wav" % (lid, rn)), y, SR)
            tiempos["%s__ref%d" % (lid, rn)] = dict(seg_generacion=round(time.time() - t0, 1), seg_audio=round(len(y) / SR, 1), velocidad=round(vel, 3))
            print(lid, "ref", rn, tiempos["%s__ref%d" % (lid, rn)], flush=True)
    (out / "tiempos.json").write_text(json.dumps(tiempos, indent=1))


if __name__ == "__main__":
    main()
