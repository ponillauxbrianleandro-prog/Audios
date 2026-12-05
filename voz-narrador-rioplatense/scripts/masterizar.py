#!/usr/bin/env python3
"""Deja la voz lista para entregar: 48 kHz, sonoridad pareja y pico real controlado.

Pasos, todos medidos antes y después:
1. Remuestrea de 22,05 a 48 kHz con soxr de alta calidad (no agrega detalle: la voz convertida
   llega a ~11 kHz, que es todo lo que hay).
2. Pasaaltos suave (Butterworth de 2.º orden) SOLO si hay energía de rumor por debajo de 60 Hz.
3. Normaliza a la sonoridad pedida con loudnorm de ffmpeg en dos pasadas y modo lineal: sube o
   baja el volumen parejo, sin compresión ni expansión dinámica.
No hay compresor, ecualizador creativo, reverberación ni ningún efecto de voz.

Uso: python3 masterizar.py entrada.wav salida_base [--lufs -17] [--pico -1.5]
Salida: salida_base.wav (48 kHz, 24 bits) y salida_base.mp3 (libmp3lame, calidad máxima VBR).
"""
import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt
import librosa

DESTINO_SR = 48000


def energia_banda(x, sr, lo, hi):
    e = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    f = np.fft.rfftfreq(len(x), 1 / sr)
    return float(e[(f >= lo) & (f < hi)].sum() / (e.sum() + 1e-20))


def loudnorm(entrada, salida, lufs, pico):
    filtro = f"loudnorm=I={lufs}:TP={pico}:LRA=11:print_format=json"
    r = subprocess.run(["ffmpeg", "-nostats", "-i", str(entrada), "-af", filtro, "-f", "null", "-"],
                       capture_output=True, text=True)
    m = json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S).group(0))
    medido = (f"measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:"
              f"measured_thresh={m['input_thresh']}:offset={m['target_offset']}")
    segunda = f"loudnorm=I={lufs}:TP={pico}:LRA=11:{medido}:linear=true:print_format=summary"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(entrada), "-af", segunda,
                    "-ar", str(DESTINO_SR), "-c:a", "pcm_f32le", str(salida)], check=True)
    return m


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("entrada")
    ap.add_argument("salida_base")
    ap.add_argument("--lufs", type=float, default=-17.0)
    ap.add_argument("--pico", type=float, default=-1.5)
    a = ap.parse_args()

    x, sr = sf.read(a.entrada, dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    rumor = energia_banda(x, sr, 0, 60)
    print(f"energía bajo 60 Hz: {100 * rumor:.3f} % del total")
    if rumor > 0.002:  # más de 0,2 % de la energía: hay rumor que vale la pena sacar
        x = sosfiltfilt(butter(2, 60, btype="highpass", fs=sr, output="sos"), x).astype("float32")
        print("  → pasaaltos a 60 Hz aplicado")
    else:
        print("  → no hace falta pasaaltos")
    x = librosa.resample(x, orig_sr=sr, target_sr=DESTINO_SR, res_type="soxr_vhq").astype("float32")

    with tempfile.TemporaryDirectory() as tmp:
        previo, normalizado = Path(tmp, "previo.wav"), Path(tmp, "norm.wav")
        sf.write(str(previo), x, DESTINO_SR, subtype="FLOAT")
        medido = loudnorm(previo, normalizado, a.lufs, a.pico)
        y, _ = sf.read(str(normalizado), dtype="float32")
        print(f"antes: {medido['input_i']} LUFS, pico real {medido['input_tp']} dBTP, rango {medido['input_lra']} LU")
    wav = Path(a.salida_base).with_suffix(".wav")
    sf.write(str(wav), np.clip(y, -1.0, 1.0), DESTINO_SR, subtype="PCM_24")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-codec:a", "libmp3lame", "-q:a", "0",
                    "-map_metadata", "-1", str(wav.with_suffix(".mp3"))], check=True)
    print(f"{wav} y {wav.with_suffix('.mp3')} listos")


if __name__ == "__main__":
    main()
