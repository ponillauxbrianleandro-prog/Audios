#!/usr/bin/env python3
"""Genera la narración de la ronda 5 con Qwen3-TTS (clonando la voz de voz_nueva2) por BLOQUES de líneas.

  voice_ai/.venv_qwen/bin/python voice_ai/ronda5/gen_qwen_v8.py --tomas 1,2 [--lineas 01_0,01_1,...] [--modelo Qwen/Qwen3-TTS-12Hz-1.7B-Base] [--salida voice_ai/ronda5/cands]

Reanudable (salta tomas ya escritas). Un .wav por bloque y toma: `<bloque>__<ref>_t<temp>_s<semilla>.wav`; `<salida>/tiempos.json` guarda el RTF real.
Sin retemporizado (PSOLA/atempo): el ritmo y la entonación son los del modelo; las pausas entre oraciones las pone el propio modelo con la puntuación.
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
sys.path.insert(0, str(AQUI))
import grupos_v8 as GR  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tomas", default="1,2")
    ap.add_argument("--lineas", default="", help="ids de líneas; se generan los bloques que las contienen")
    ap.add_argument("--modelo", default="Qwen/Qwen3-TTS-12Hz-1.7B-Base")
    ap.add_argument("--salida", default=str(AQUI / "cands"))
    ap.add_argument("--hilos", type=int, default=4)
    ap.add_argument("--desde", type=int, default=0, help="índice del primer bloque (para repartir el trabajo)")
    ap.add_argument("--hasta", type=int, default=10 ** 6)
    a = ap.parse_args()
    torch.set_num_threads(a.hilos)
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    G = GR.grupos()
    if a.lineas:
        want = set(a.lineas.split(","))
        G = [g for g in G if want & set(g["ids"])]
    G = G[a.desde:a.hasta]
    (out / "grupos.json").write_text(json.dumps(GR.grupos(), ensure_ascii=False, indent=0))
    from qwen_tts import Qwen3TTSModel
    t0 = time.time()
    m = Qwen3TTSModel.from_pretrained(a.modelo, device_map="cpu", dtype=torch.float32)
    print("modelo cargado en %.0f s" % (time.time() - t0), flush=True)
    tiempos_f = out / "tiempos.json"
    tiempos = json.loads(tiempos_f.read_text()) if tiempos_f.exists() else {}
    prompts = {}
    for tn in [int(v) for v in a.tomas.split(",")]:
        T = GR.TOMAS[tn]
        if T["ref"] not in prompts:
            ref = AQUI / "ref" / (T["ref"] + ".wav")
            prompts[T["ref"]] = m.create_voice_clone_prompt(ref_audio=str(ref), ref_text=(AQUI / "ref" / (T["ref"] + ".txt")).read_text())
        for g in G:
            nombre = out / ("%s__%s_t%.2f_s%d.wav" % (g["id"], T["ref"], T["temp"], T["semilla"]))
            if nombre.exists():
                continue
            torch.manual_seed(T["semilla"])
            t = time.time()
            wavs, sr = m.generate_voice_clone(text=g["texto"], language="Spanish", voice_clone_prompt=prompts[T["ref"]], max_new_tokens=int(g["pal"] * 9 + 48),
                                              temperature=T["temp"], top_k=40, subtalker_temperature=T["temp"])
            w = np.asarray(wavs[0], dtype=np.float32)
            sf.write(nombre, w, sr)
            d = len(w) / sr
            tiempos[nombre.stem] = dict(seg_generacion=round(time.time() - t, 1), seg_audio=round(d, 1), palabras=g["pal"], wpm=round(g["pal"] / d * 60, 1))
            tiempos_f.write_text(json.dumps(tiempos, indent=0))
            print(nombre.stem, tiempos[nombre.stem], "RTF=%.2f" % ((time.time() - t) / d), flush=True)


if __name__ == "__main__":
    main()
