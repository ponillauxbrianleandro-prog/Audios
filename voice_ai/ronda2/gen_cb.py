#!/usr/bin/env python3
"""Genera líneas con Chatterbox multilingüe clonando un trozo de la voz del autor (mismo formato de salida que gen_f5.py).

  voice_ai/.venv_tts2/bin/python voice_ai/ronda2/gen_cb.py --refs 2 --lineas 01_0,01_1 --salida voice_ai/ronda2/bake/cb [--exag 0.8] [--cfg 0.3] [--semilla 7]
Marcas del guion → (exageración, cfg): energía (0,90; 0,30) · ironía (0,65; 0,40) · ternura (0,55; 0,45) · aparte (0,60; 0,40) · rápido (0,75; 0,25); base (--exag, --cfg).
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI))
import guion_lineas as GL  # noqa: E402
from gen_f5 import frases  # noqa: E402  (solo usa re/numpy: no importa f5_tts)

PARAMS = {"energia": (0.90, 0.30), "ironia": (0.65, 0.40), "ternura": (0.55, 0.45), "aparte": (0.60, 0.40), "rapido": (0.75, 0.25)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refs", default="1")
    ap.add_argument("--lineas", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--exag", type=float, default=0.75)
    ap.add_argument("--cfg", type=float, default=0.30)
    ap.add_argument("--temp", type=float, default=0.8)
    ap.add_argument("--semillas", default="7", help="lista de semillas: una toma por semilla (para elegir la mejor)")
    a = ap.parse_args()
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    tts = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    L = {l["id"]: l for l in GL.lineas()}
    tiempos = {}
    for rn in [int(r) for r in a.refs.split(",")]:
        ref = AQUI / "refs" / ("ref_%d.wav" % rn)
        for lid in a.lineas.split(","):
          for semilla in [int(v) for v in a.semillas.split(",")]:
            nombre = out / ("%s__ref%d_s%d.wav" % (lid, rn, semilla))
            if nombre.exists():
                continue                                                  # reanudable
            rng = np.random.RandomState(semilla)
            l = L[lid]
            ex, cf = a.exag, a.cfg
            for m in l["marcas"]:
                if m in PARAMS:
                    ex, cf = PARAMS[m]
            t0 = time.time()
            trozos = []
            for k, fr in enumerate(frases(l["tts"])):
                torch.manual_seed(semilla + k)
                w = tts.generate(fr, language_id="es", audio_prompt_path=str(ref), exaggeration=ex, cfg_weight=cf, temperature=a.temp)
                w = w.squeeze().cpu().numpy().astype(np.float32)
                act = np.where(np.abs(w) > 0.01 * np.abs(w).max())[0]
                w = w[max(0, act[0] - int(0.04 * tts.sr)): act[-1] + int(0.04 * tts.sr)]
                trozos += [w, np.zeros(int(tts.sr * rng.uniform(0.06, 0.26)), np.float32)]
            y = np.concatenate(trozos[:-1])
            sf.write(nombre, y, tts.sr)
            tiempos[nombre.stem] = dict(seg_generacion=round(time.time() - t0, 1), seg_audio=round(len(y) / tts.sr, 1), exag=ex, cfg=cf)
            print(nombre.stem, tiempos[nombre.stem], flush=True)
    (out / "tiempos.json").write_text(json.dumps(tiempos, indent=1))


if __name__ == "__main__":
    main()
