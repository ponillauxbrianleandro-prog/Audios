#!/usr/bin/env python3
"""Genera una pista de blues larga con ACE-Step 1.5 (turbo, MIT) via acestep.cpp en CPU: ace-lm (codigos) -> ace-synth (audio) con timbre de referencia CC0.
Uso: python gen_blues.py NOMBRE --bpm 66 --dur 200 --clave "A minor" --semilla 3 --caption "..." [--ref gen/ref_cc0.wav]
Salida: gen/NOMBRE.wav (48 kHz estereo, crudo, sin normalizar) y gen/req/NOMBRE.json"""
import argparse, json, subprocess, shutil, time
from pathlib import Path
AQUI = Path(__file__).resolve().parent
ACE = Path("/home/user/Audios/ext/acestep_cpp")
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nombre"); ap.add_argument("--bpm", type=int, default=66); ap.add_argument("--dur", type=int, default=200)
    ap.add_argument("--clave", default="A minor"); ap.add_argument("--semilla", type=int, default=3)
    ap.add_argument("--caption", default="blues, slow blues, clean electric guitar, soft guitar licks with bends, upright bass, brush drums, shuffle, vintage, warm, intimate, live recording, instrumental")
    ap.add_argument("--ref", default=str(AQUI / "gen" / "ref_cc0.wav")); ap.add_argument("--nice", type=int, default=10)
    a = ap.parse_args()
    req = AQUI / "gen" / "req" / (a.nombre + ".json")
    req.parent.mkdir(parents=True, exist_ok=True)
    req.write_text(json.dumps(dict(synth_model="acestep-v15-turbo-Q8_0.gguf", lm_model="acestep-5Hz-lm-1.7B-Q8_0.gguf", caption=a.caption, lyrics="[Instrumental]",
        bpm=a.bpm, duration=a.dur, keyscale=a.clave, timesignature="4", vocal_language="unknown", inference_steps=8, guidance_scale=1.0, shift=3.0,
        seed=a.semilla, output_format="wav16", use_cot_caption=False), indent=1))
    t0 = time.time()
    nz = ["nice", "-n", str(a.nice)]
    subprocess.run(nz + [str(ACE / "build/ace-lm"), "--models", str(ACE / "models"), "--request", str(req)], check=True)
    print(f"[gen_blues] LM listo {time.time()-t0:.0f} s", flush=True)
    req0 = req.with_name(req.stem + "0.json")
    subprocess.run(nz + [str(ACE / "build/ace-synth"), "--models", str(ACE / "models"), "--request", str(req0), "--ref-audio", a.ref, "--device", "CPU"], check=True)
    wav = req.with_name(req.stem + "00.wav")
    if not wav.exists():
        wav = req.with_name(req.stem + "0.wav")
    shutil.move(str(wav), str(AQUI / "gen" / (a.nombre + ".wav")))
    print(f"[gen_blues] listo {time.time()-t0:.0f} s -> gen/{a.nombre}.wav", flush=True)
main()
