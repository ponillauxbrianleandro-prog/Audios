#!/usr/bin/env python3
"""Bucle «oído → ajuste» del sintetizador de bandoneón: genera variantes de parámetros (reed.CFG), las mide con PANNs y se queda con la mejor.
  paso 1 (.venv_render):  python ajuste_reed.py gen  CARPETA N [SEMILLA]
  paso 2 (.venv_ears):    python ajuste_reed.py medir CARPETA
"""
import json
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))


def gen(carpeta, n, semilla):
    import soundfile as sf
    import reed
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(semilla)
    frase = [(62, 2, 84, "fuelle"), (65, 1, 76, "fuelle"), (69, 1, 80, "fuelle"), (67, 0.5, 70, "stacc"), (65, 0.5, 66, "stacc"), (64, 1, 72, "fuelle"),
             (62, 3, 90, "fuelle"), (74, 1, 96, "fuelle"), (72, 0.5, 70, "stacc"), (70, 0.5, 70, "stacc"), (69, 2, 86, "fuelle"), (67, 1, 78, "fuelle"), (65, 1, 74, "fuelle"),
             (64, 0.5, 70, "stacc"), (62, 0.5, 68, "stacc"), (61, 1, 80, "fuelle"), (62, 4, 92, "fuelle")]
    base = dict(reed.CFG)
    var = []
    for i in range(n):
        c = dict(base)
        if i > 0:
            c.update(exp=float(rng.uniform(0.45, 1.2)), fc0=float(rng.uniform(900, 3000)), fcg=float(rng.uniform(1500, 6000)), det=float(rng.uniform(3, 22)),
                     asim=float(rng.uniform(0.6, 1.8)), chiff=float(rng.uniform(0.05, 0.45)), aire=float(rng.uniform(0.01, 0.10)), oct=float(rng.uniform(0.1, 0.7)),
                     jit=float(rng.uniform(0, 0.01)), trem=float(rng.uniform(0.02, 0.10)), hs=float(rng.uniform(-6, 2)), vib=float(rng.uniform(0, 6)),
                     box=tuple(float(rng.uniform(1, 7)) for _ in range(3)))
        reed.CFG.update(c)
        ev, t = [], 0.0
        for (m, d, v, e) in frase:
            ev.append((t, d * 0.97, m, v, e))
            t += d
        y = reed.pista(ev, 122.0, t * 60 / 122.0)
        y = y / (np.abs(y).max() + 1e-9) * 0.7
        sf.write(carpeta / f"v{i:02d}.wav", np.concatenate([y, y]), reed.SR)
        var.append(c)
    (carpeta / "variantes.json").write_text(json.dumps(var, indent=1))
    print("generadas", n)


def medir(carpeta):
    import warnings
    warnings.filterwarnings("ignore")
    import csv
    import librosa
    from panns_inference import AudioTagging
    carpeta = Path(carpeta)
    at = AudioTagging(checkpoint_path=None, device="cpu")
    nombres = [r[2] for r in csv.reader(open(Path.home() / "panns_data" / "class_labels_indices.csv"))][1:]
    ix = {k: nombres.index(k) for k in ("Accordion", "Harmonica", "Organ", "Synthesizer", "Electric piano", "Keyboard (musical)", "Piano", "Music", "Violin, fiddle", "Reed instrument", "Wind instrument, woodwind instrument")
          if k in nombres}
    res = []
    for f in sorted(carpeta.glob("v*.wav")):
        y, _ = librosa.load(str(f), sr=32000, mono=True)
        out, _ = at.inference(y[None, :32000 * 10])
        o = out[0]
        S = np.abs(librosa.stft(y, n_fft=2048, hop_length=512))
        cen = float(np.mean(librosa.feature.spectral_centroid(S=S, sr=32000)))
        r = dict(archivo=f.name, centroide=cen, **{k: float(o[i]) for k, i in ix.items()})
        r["puntaje"] = r["Accordion"] + 0.5 * r["Harmonica"] + 0.25 * r.get("Reed instrument", 0) - 0.25 * (r["Synthesizer"] + r["Electric piano"]) - (0 if 1800 <= cen <= 3600 else 0.3)
        res.append(r)
    res.sort(key=lambda r: -r["puntaje"])
    (carpeta / "medidas.json").write_text(json.dumps(res, indent=1))
    for r in res[:6]:
        print(r["archivo"], "pun %.3f cen %.0f acc %.3f harm %.3f synth %.3f epiano %.3f kbd %.3f" % (r["puntaje"], r["centroide"], r["Accordion"], r["Harmonica"], r["Synthesizer"], r["Electric piano"], r["Keyboard (musical)"]))
    print("...", "base:", [r for r in res if r["archivo"] == "v00.wav"][0]["puntaje"])


if __name__ == "__main__":
    if sys.argv[1] == "gen":
        gen(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 1)
    else:
        medir(sys.argv[2])
