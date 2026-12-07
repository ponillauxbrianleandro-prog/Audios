#!/usr/bin/env python3
"""Síntesis con Chatterbox multilingüe (MIT) clonando el timbre de la voz GENERADA de referencia.
Uso: .venv-chatterbox/bin/python audio/voice/synth_chatterbox.py frases.json salida_dir
frases.json: [{"id": "g1", "texto": "...", "exaggeration": 0.5, "cfg": 0.5}, ...]
(Nunca se clona la grabación humana: solo se mide en audio/analysis.)"""
import json, sys, time
from pathlib import Path
import torch, torchaudio
from chatterbox.mtl_tts import ChatterboxMultilingualTTS

ROOT = Path(__file__).resolve().parents[2]
REF = ROOT / "audio" / "voice" / "ref" / "voz_generada_ref.wav"

def main(frases_json, out_dir, seed=7):
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(4)
    t0 = time.time()
    model = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    print(f"modelo cargado en {time.time()-t0:.0f}s, sr={model.sr}", flush=True)
    for f in json.loads(Path(frases_json).read_text()):
        dest = out / f"{f['id']}.wav"
        if dest.exists():
            continue
        torch.manual_seed(f.get("seed", seed))
        t = time.time()
        wav = model.generate(f["texto"], language_id="es", audio_prompt_path=str(REF),
                             exaggeration=f.get("exaggeration", 0.55), cfg_weight=f.get("cfg", 0.4),
                             temperature=f.get("temperature", 0.8))
        torchaudio.save(str(dest), wav.cpu(), model.sr)
        print(f"{f['id']}: {wav.shape[-1]/model.sr:.1f}s de audio en {time.time()-t:.0f}s", flush=True)

if __name__ == "__main__":
    main(*sys.argv[1:3])
