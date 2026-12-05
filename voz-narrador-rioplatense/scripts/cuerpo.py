#!/usr/bin/env python3
"""Realce suave del "cuerpo" (graves de la voz) con un filtro de estante bajo (RBJ biquad), solo si la medición lo pide.

No es un efecto de carácter: es una corrección de ±pocos dB cuya cantidad sale de comparar el espectro medio de la voz
con el de narradores reales (oir.py -> ltas_db_por_octava). Se aplica una sola vez, hacia adelante, sin compresión ni
cambio de tono. Deja el espectro antes/después en la salida para que se vea qué cambió.

Uso: python3 cuerpo.py entrada.wav salida.wav [--db 3] [--hz 180]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import sosfilt


def estante_bajo(sr, hz, db, pendiente=1.0):
    A = 10 ** (db / 40)
    w0 = 2 * np.pi * hz / sr
    alfa = np.sin(w0) / 2 * np.sqrt((A + 1 / A) * (1 / pendiente - 1) + 2)
    c = np.cos(w0)
    b0 = A * ((A + 1) - (A - 1) * c + 2 * np.sqrt(A) * alfa)
    b1 = 2 * A * ((A - 1) - (A + 1) * c)
    b2 = A * ((A + 1) - (A - 1) * c - 2 * np.sqrt(A) * alfa)
    a0 = (A + 1) + (A - 1) * c + 2 * np.sqrt(A) * alfa
    a1 = -2 * ((A - 1) + (A + 1) * c)
    a2 = (A + 1) + (A - 1) * c - 2 * np.sqrt(A) * alfa
    return np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]])


def respuesta_db(sos, sr, frecuencias):
    from scipy.signal import sosfreqz
    _, h = sosfreqz(sos, worN=np.asarray(frecuencias, dtype=float), fs=sr)
    return 20 * np.log10(np.abs(h))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("entrada")
    ap.add_argument("salida")
    ap.add_argument("--db", type=float, default=3.0, help="ganancia del estante bajo (dB)")
    ap.add_argument("--hz", type=float, default=180.0, help="frecuencia de transición (Hz)")
    a = ap.parse_args()
    x, sr = sf.read(a.entrada, dtype="float32")
    sos = estante_bajo(sr, a.hz, a.db)
    y = sosfilt(sos, x).astype("float32")
    sf.write(a.salida, y, sr)
    f = [80, 125, 180, 250, 500, 1000, 4000]
    print(json.dumps({"db_estante": a.db, "hz": a.hz,
                      "respuesta_db": {str(h): round(float(r), 2) for h, r in zip(f, respuesta_db(sos, sr, f))}}))


if __name__ == "__main__":
    sys.exit(main())
