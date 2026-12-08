import sys, numpy as np, torch, subprocess, soundfile as sf
from transformers import AutoFeatureExtractor, WavLMForXVector
torch.set_num_threads(4)
fe = AutoFeatureExtractor.from_pretrained("microsoft/wavlm-base-plus-sv")
m = WavLMForXVector.from_pretrained("microsoft/wavlm-base-plus-sv").eval()

def carga(ruta):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", ruta, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(r.stdout, np.float32)

def emb(x, ventana=6.0):
    out = []
    n = int(ventana * 16000)
    for i in range(0, max(1, len(x) - n // 2), n):
        t = x[i:i + n]
        if len(t) < 3 * 16000 or np.abs(t).max() < 1e-3:
            continue
        inp = fe(t, sampling_rate=16000, return_tensors="pt")
        with torch.no_grad():
            e = m(**inp).embeddings[0]
        out.append(torch.nn.functional.normalize(e, dim=-1).numpy())
    return np.array(out)

def cos(a, b):
    return float(np.mean(a @ b.T))

ref = carga("voice_ai/ref_nueva/voz_referencia.mp3")
# trozos de la referencia que NO se usaron para clonar (los 4 clones salen de 29–40, 85–97, 130–140 y 222–230 s)
libre = np.concatenate([ref[int(t0 * 16000): int(t1 * 16000)] for t0, t1 in [(45, 80), (150, 215), (240, 330)]])
E_ref = emb(libre)
# autoconsistencia de la referencia (techo): primera mitad vs segunda mitad de los trozos libres
h = len(E_ref) // 2
print("techo (ref vs ref, trozos distintos): %.3f" % cos(E_ref[:h], E_ref[h:]))
for nombre, ruta in [("muestra nueva", "voice_ai/ronda2/muestra_nueva_1min.wav")] + [(a, a) for a in sys.argv[1:]]:
    e = emb(carga(ruta))
    print("%-34s cos vs referencia = %.3f  (%d ventanas)" % (nombre[-34:], cos(e, E_ref), len(e)))
