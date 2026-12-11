#!/usr/bin/env python3
"""Master suave de una pista generada (cruda -> lista para mezclar): HPF 40 Hz, estante de agudos -3 dB desde 3,5 kHz, LPF 9 kHz,
compresion muy leve, nivel -20 LUFS y pico <= -1,5 dBFS (sin limitador) integrado. Escribe PCM float 48 kHz estereo.
Uso: python master_blues.py gen/blues_A.wav gen/final/blues_A.wav [--agudos -3]"""
import argparse, numpy as np, soundfile as sf, pyloudnorm as pyln
from pedalboard import Pedalboard, HighpassFilter, HighShelfFilter, LowpassFilter, Compressor, Limiter, PeakFilter
ap = argparse.ArgumentParser(); ap.add_argument("entrada"); ap.add_argument("salida"); ap.add_argument("--agudos", type=float, default=-3.0)
ap.add_argument("--shelf-f", type=float, default=3500.0); ap.add_argument("--lpf", type=float, default=9000.0)
ap.add_argument("--lufs", type=float, default=-20.0); ap.add_argument("--muesca", type=float, default=-2.0, help="dB a 2,5 kHz (hueco para la voz)")
a = ap.parse_args()
y, sr = sf.read(a.entrada, dtype="float32", always_2d=True)
tabla = Pedalboard([HighpassFilter(40), PeakFilter(2500, a.muesca, 0.7), HighShelfFilter(a.shelf_f, a.agudos, 0.7), LowpassFilter(a.lpf),
                    Compressor(threshold_db=-22, ratio=1.4, attack_ms=40, release_ms=250)])
y = tabla(y.T.copy(), sr).T
L = pyln.Meter(sr).integrated_loudness(y)
y = y * 10 ** ((a.lufs - L) / 20)
pico = np.abs(y).max()
if pico > 10 ** (-1.5 / 20):                      # el limitador de pedalboard sube el nivel (makeup): se usa solo una reduccion de ganancia
    y = y * (10 ** (-1.5 / 20) / pico)
import os; os.makedirs(os.path.dirname(os.path.abspath(a.salida)), exist_ok=True)
sf.write(a.salida, y, sr, subtype="FLOAT")
print(a.salida, f"{len(y)/sr:.1f} s  LUFS {pyln.Meter(sr).integrated_loudness(y):.1f}  pico {20*np.log10(np.abs(y).max()):.1f} dBFS")
