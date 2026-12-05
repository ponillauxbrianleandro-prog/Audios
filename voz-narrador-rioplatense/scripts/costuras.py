#!/usr/bin/env python3
"""Dibuja una tira de espectrogramas, uno por cada pausa insertada, para revisar los empalmes.

Cada panel muestra 0,5 s antes y después de la pausa, con el nivel de energía debajo, y marca
el inicio y el fin de la pausa. Sirve para ver clics, cortes en medio de un sonido o silencios
de distinto carácter que el resto.

Uso: python3 costuras.py audio.wav audio.sitios.json salida.png
"""
import json
import sys
from pathlib import Path

import librosa
import matplotlib
import numpy as np
import soundfile as sf

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

MARGEN = 0.5


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    audio, sitios_json, salida = sys.argv[1:]
    x, sr = sf.read(audio, dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    sitios = [s for s in json.loads(Path(sitios_json).read_text())["sitios"] if s["pausa_s"] > 0]
    columnas = 4
    filas = int(np.ceil(len(sitios) / columnas))
    fig, ejes = plt.subplots(filas, columnas, figsize=(columnas * 4.2, filas * 2.4), squeeze=False)
    for ax in ejes.ravel():
        ax.axis("off")
    for ax, s in zip(ejes.ravel(), sitios):
        a = max(s["inicio_pausa_s"] - MARGEN, 0.0)
        b = min(s["inicio_pausa_s"] + s["pausa_s"] + MARGEN, len(x) / sr)
        seg = x[int(a * sr):int(b * sr)]
        S = librosa.amplitude_to_db(np.abs(librosa.stft(seg, n_fft=512, hop_length=64)), ref=1.0, top_db=None)
        ax.axis("on")
        ax.imshow(S, origin="lower", aspect="auto", cmap="magma", vmin=-100, vmax=-20,
                  extent=[a, b, 0, sr / 2000])
        ax.set_ylim(0, 9)
        for t in (s["inicio_pausa_s"], s["inicio_pausa_s"] + s["pausa_s"]):
            ax.axvline(t, color="cyan", lw=0.8, ls="--")
        ax.set_title(f"idx {s['idx']} [{s['tipo']}] {s['pausa_s']:.2f} s · valle {s['profundidad_db']:.0f} dB"
                     f"{' · ' + s['estado'] if s['estado'] != 'ok' else ''}", fontsize=8)
        ax.tick_params(labelsize=6)
    fig.tight_layout()
    fig.savefig(salida, dpi=90)
    print(f"{len(sitios)} costuras -> {salida}")


if __name__ == "__main__":
    main()
