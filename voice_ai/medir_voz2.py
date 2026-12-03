#!/usr/bin/env python3
"""Mide una o varias tomas: parecido con la voz objetivo (resemblyzer) y estadística de tono.
   .venv_vc/bin/python medir_voz2.py a.wav b.mp3 ..."""
import sys, numpy as np, librosa, parselmouth
from pathlib import Path
from resemblyzer import VoiceEncoder, preprocess_wav
AQUI = Path(__file__).resolve().parent
REF = AQUI / "voces" / "voz_final_referencia_t22.mp3"
enc = VoiceEncoder("cpu")
ref = enc.embed_utterance(preprocess_wav(str(REF)))

def f0(p):
    y, sr = librosa.load(p, sr=16000)
    f = parselmouth.Sound(y.astype(float), sr).to_pitch(time_step=0.01, pitch_floor=60, pitch_ceiling=300).selected_array["frequency"]
    f = f[f > 0]
    st = 12 * np.log2(f / np.median(f))
    return dict(med=float(np.median(f)), p5=float(np.percentile(f, 5)), p95=float(np.percentile(f, 95)), sd=float(np.std(st)),
                rango=float(np.percentile(st, 95) - np.percentile(st, 5)), dur=len(y) / sr)

def medir(p):
    s = float(np.dot(ref, enc.embed_utterance(preprocess_wav(str(p)))))
    return dict(parecido=s, **f0(str(p)))

if __name__ == "__main__":
    for p in sys.argv[1:]:
        m = medir(p)
        print(f"{Path(p).name}: parecido {m['parecido']:.3f} · F0 mediana {m['med']:.0f} Hz (p5 {m['p5']:.0f}, p95 {m['p95']:.0f}) · sd {m['sd']:.2f} st · rango p5-p95 {m['rango']:.1f} st · {m['dur']:.1f} s")
