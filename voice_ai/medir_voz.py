import sys, numpy as np, librosa, parselmouth
from resemblyzer import VoiceEncoder, preprocess_wav
enc = VoiceEncoder("cpu")
ref = enc.embed_utterance(preprocess_wav("ref_nueva/clips2/t44.wav"))
def f0(p):
    y, sr = librosa.load(p, sr=16000)
    f = parselmouth.Sound(y.astype(float), sr).to_pitch(time_step=0.01, pitch_floor=60, pitch_ceiling=300).selected_array["frequency"]; f = f[f > 0]
    return np.median(f), np.percentile(f, 5), np.percentile(f, 95), np.std(12 * np.log2(f / np.median(f)))
for p in sys.argv[1:]:
    s = float(np.dot(ref, enc.embed_utterance(preprocess_wav(p)))); m, a, b, sd = f0(p)
    print(f"{p}: similitud con tu voz {s:.3f} · F0 mediana {m:.0f} (p5 {a:.0f}, p95 {b:.0f}) sd {sd:.1f} st")
