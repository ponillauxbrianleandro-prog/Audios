#!/usr/bin/env python3
"""CLAP (laion/clap-htsat-unfused, Apache-2.0) como oido de «suena a banda real de blues» vs «suena a sintetizador/MIDI».

Uso: voice_ai/.venv_ears/bin/python clap_blues.py a.wav b.wav ...    -> tabla de similitudes (coseno x100) con textos.
Calibracion: se mide igual con clips reales (GTZAN blues, solo medicion) y con el esqueleto sintetico (SoundFont); la meta es quedar
mas cerca de los reales que del sintetico en la diferencia (real - sintetico).
"""
import sys, warnings, numpy as np, torch, librosa
warnings.filterwarnings("ignore")
from transformers import ClapModel, ClapProcessor
POS = ["a live blues band playing, warm electric guitar, upright bass and brushed drums, recorded in a room",
       "slow blues electric guitar solo with expressive bends, recorded with a real amplifier",
       "soulful blues harmonica played by a real musician",
       "a real acoustic double bass and brush drums swinging, live recording"]
NEG = ["a synthesizer playing midi notes, fake electronic instrument sounds",
       "cheap keyboard with preset instrument sounds",
       "harsh shrill metallic electronic sound",
       "a soundfont general midi rendition"]
def _t(o):
    return o if torch.is_tensor(o) else o.pooler_output


def main(files):
    m = ClapModel.from_pretrained("laion/clap-htsat-unfused").eval(); p = ClapProcessor.from_pretrained("laion/clap-htsat-unfused")
    with torch.no_grad():
        t = _t(m.get_text_features(**p(text=POS + NEG, return_tensors="pt", padding=True))); t = t / t.norm(dim=-1, keepdim=True)
        res = {}
        for f in files:
            y, _ = librosa.load(f, sr=48000, mono=True)
            n = 48000 * 10; sc = []
            for i in range(0, max(1, len(y) - n // 2), n):
                seg = y[i:i + n]
                if len(seg) < 48000 * 4: break
                a = _t(m.get_audio_features(**p(audio=seg, sampling_rate=48000, return_tensors="pt"))); a = a / a.norm(dim=-1, keepdim=True)
                sc.append((a @ t.T)[0].numpy())
            s = np.mean(sc, 0) * 100
            real = s[:len(POS)].mean(); fake = s[len(POS):].mean()
            res[f] = (real, fake, real - fake, s)
            print(f"{f.split('/')[-1]:24s} real {real:6.2f}  sintetico {fake:6.2f}  dif {real-fake:+6.2f}   " + " ".join(f"{v:5.1f}" for v in s))
    return res
if __name__ == "__main__":
    main(sys.argv[1:])
