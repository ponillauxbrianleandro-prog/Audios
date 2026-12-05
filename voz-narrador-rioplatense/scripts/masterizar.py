#!/usr/bin/env python3
"""Deja la voz lista para entregar: 48 kHz, sonoridad pareja y pico real controlado.

Pasos, todos medidos antes y después:
1. Remuestrea de 22,05 a 48 kHz con soxr de alta calidad (no agrega detalle: la voz convertida
   llega a ~11 kHz, que es todo lo que hay).
2. Pasaaltos suave (Butterworth de 2.º orden) SOLO si hay energía de rumor por debajo de 60 Hz.
3. Una ganancia fija y pareja lleva la sonoridad integrada (EBU R128) al objetivo. Es el mismo
   cambio de volumen para toda la grabación: la dinámica queda intacta.
4. Si con esa ganancia algún pico pasa del techo de pico real, un limitador de pico baja SOLO
   esos instantes, con un ataque y una liberación suaves (ventana de Hann de 24 ms). Se informa
   cuántos instantes toca y cuántos dB baja. No hay compresor, ecualizador ni efectos de voz.

(Antes se usaba `loudnorm` de ffmpeg, pero cuando la ganancia lineal no cabe bajo el techo cae
en un modo dinámico que mueve el volumen de un segundo a otro; se midió y por eso se reemplazó.)

Uso: python3 masterizar.py entrada.wav salida_base [--lufs -19] [--pico -1.5]
Salida: salida_base.wav (48 kHz, 24 bits) y salida_base.mp3 (libmp3lame, calidad máxima VBR).
"""
import argparse
import re
import subprocess
import tempfile
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from scipy.ndimage import minimum_filter1d
from scipy.signal import butter, resample_poly, sosfiltfilt

DESTINO_SR = 48000
LOOKAHEAD = 0.012  # s: el limitador mira 12 ms hacia cada lado
SUAVIZADO = 0.024  # s: ventana de Hann con la que se suaviza la curva de ganancia


def energia_banda(x, sr, lo, hi):
    e = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    f = np.fft.rfftfreq(len(x), 1 / sr)
    return float(e[(f >= lo) & (f < hi)].sum() / (e.sum() + 1e-20))


def medir_ebur128(x, sr):
    """Sonoridad integrada (LUFS), rango (LU) y pico real (dBTP) con ffmpeg."""
    with tempfile.TemporaryDirectory() as tmp:
        ruta = Path(tmp, "m.wav")
        sf.write(str(ruta), x, sr, subtype="FLOAT")
        r = subprocess.run(["ffmpeg", "-nostats", "-i", str(ruta), "-af", "ebur128=peak=true", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
    resumen = r[r.rfind("Summary:"):]
    lufs = float(re.search(r"I:\s+(-?[\d.]+) LUFS", resumen).group(1))
    lra = float(re.search(r"LRA:\s+(-?[\d.]+) LU", resumen).group(1))
    pico = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", resumen).group(1))
    return lufs, lra, pico


def pico_real(x):
    """Magnitud de pico real por muestra (sobremuestreo x4), para vigilar picos entre muestras."""
    sobre = resample_poly(x, 4, 1)
    m = np.abs(sobre[:len(x) * 4]).reshape(-1, 4).max(axis=1)
    return m


def limitar(x, techo_db):
    """Baja solo los instantes que pasan del techo. Devuelve (señal, curva_de_ganancia)."""
    techo = 10 ** (techo_db / 20)
    m = pico_real(x)
    necesaria = np.minimum(1.0, techo / np.maximum(m, 1e-9))
    if necesaria.min() >= 1.0:
        return x, np.ones(len(x))
    la = int(LOOKAHEAD * DESTINO_SR)
    g = minimum_filter1d(necesaria, size=2 * la + 1, mode="nearest")
    v = np.hanning(int(SUAVIZADO * DESTINO_SR) | 1)
    borde = len(v)
    g = np.convolve(np.pad(g, borde, constant_values=1.0), v / v.sum(), mode="same")[borde:-borde]
    g = np.minimum(g, 1.0)
    # el mínimo seguido de suavizado garantiza g <= necesaria; se comprueba abajo con ebur128
    return (x * g).astype("float32"), g


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("entrada")
    ap.add_argument("salida_base")
    ap.add_argument("--lufs", type=float, default=-19.0)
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

    lufs0, lra0, tp0 = medir_ebur128(x, DESTINO_SR)
    ganancia = a.lufs - lufs0
    y = (x * 10 ** (ganancia / 20)).astype("float32")
    print(f"antes: {lufs0:.1f} LUFS, rango {lra0:.1f} LU, pico {tp0:.1f} dBTP → ganancia fija {ganancia:+.2f} dB")
    y, g = limitar(y, a.pico)
    reduccion = -20 * np.log10(np.maximum(g, 1e-9))
    activo = reduccion > 0.05
    print(f"limitador de pico (techo {a.pico} dBTP): baja {reduccion.max():.2f} dB como máximo, "
          f"toca {100 * activo.mean():.2f} % de las muestras ({activo.sum() / DESTINO_SR * 1000:.0f} ms), "
          f"> 1 dB en {1000 * (reduccion > 1).sum() / DESTINO_SR:.0f} ms")
    lufs1, lra1, tp1 = medir_ebur128(y, DESTINO_SR)
    print(f"después: {lufs1:.1f} LUFS, rango {lra1:.1f} LU, pico {tp1:.1f} dBTP")
    wav = Path(a.salida_base).with_suffix(".wav")
    sf.write(str(wav), np.clip(y, -1.0, 1.0), DESTINO_SR, subtype="PCM_24")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-codec:a", "libmp3lame", "-q:a", "0",
                    "-map_metadata", "-1", str(wav.with_suffix(".mp3"))], check=True)
    print(f"{wav} y {wav.with_suffix('.mp3')} listos")


if __name__ == "__main__":
    main()
