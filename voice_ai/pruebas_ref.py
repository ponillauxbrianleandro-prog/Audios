#!/usr/bin/env python3
"""Compara fragmentos de referencia: clona la misma frase con cada uno y mide el parecido con la voz original (resemblyzer + F0)."""
import sys, time, numpy as np, soundfile as sf, torch, parselmouth
from pathlib import Path
from qwen_tts import Qwen3TTSModel
from resemblyzer import VoiceEncoder, preprocess_wav
A = Path(__file__).resolve().parent
torch.set_num_threads(4)
m = Qwen3TTSModel.from_pretrained(str(A / "models/Qwen3-TTS-12Hz-1.7B-Base"), device_map="cpu", dtype=torch.float32)
enc = VoiceEncoder("cpu")
orig = enc.embed_utterance(preprocess_wav(str(A / "ref_nueva/clips/r1.wav")))
TXT = ("Hace doscientos cincuenta y dos millones de años, en el Karoo, Sudáfrica, vivió un animal que casi nadie conoce, "
       "y que, te guste o no, es pariente tuyo.")
def f0(x, sr):
    p = parselmouth.Sound(x.astype(np.float64), sr).to_pitch(pitch_floor=60, pitch_ceiling=350).selected_array["frequency"]; p = p[p > 0]
    return float(np.median(p)), float(np.std(12*np.log2(p/np.median(p))))
for k in sys.argv[1:]:
    ref = A / f"ref_nueva/clips/{k}.wav"; rt = (A / f"ref_nueva/clips/{k}.txt").read_text()
    pr = m.create_voice_clone_prompt(ref_audio=str(ref), ref_text=rt, x_vector_only_mode=False)
    t = time.time()
    w, sr = m.generate_voice_clone(text=TXT, language="Spanish", voice_clone_prompt=pr, max_new_tokens=400, temperature=0.7, top_k=30)
    x = w[0].astype(np.float32); dt = time.time() - t
    sf.write(str(A / f"pruebas/test_{k}.wav"), x, sr)
    sim = float(np.dot(orig, enc.embed_utterance(preprocess_wav(str(A / f"pruebas/test_{k}.wav")))))
    mf, sd = f0(x, sr)
    print(f"{k}: {len(x)/sr:.1f}s audio en {dt:.0f}s (x{dt/(len(x)/sr):.1f}) · similitud {sim:.3f} · F0 {mf:.0f} Hz sd {sd:.1f} st", flush=True)
