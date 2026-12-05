#!/usr/bin/env python3
"""Posprocesado LINEAL de la voz ya convertida (no cambia tiempos): calidez, cuerpo de cuarto, compresión suave,
respiración en el hueco reservado por `humanizar_v2.py`, nivel por línea.

  procesar(y_vc, sr_vc, meta) -> (y 44,1 kHz mono float32)
Quita lo «estéril» de la voz generada: realce de graves de proximidad, presencia domada, sala muy corta casi imperceptible
y una respiración real (ruido filtrado con ataque suave) antes de las frases largas.
"""
import zlib

import numpy as np
import pyloudnorm as pyln
from scipy import signal
from pedalboard import (Pedalboard, HighpassFilter, LowShelfFilter, PeakFilter, HighShelfFilter, Compressor, Reverb, Gain, Limiter)

SR_OUT = 44100
LUFS_LINEA = -20.0


def _cadena(gain_db):
    return Pedalboard([
        HighpassFilter(cutoff_frequency_hz=75),
        LowShelfFilter(cutoff_frequency_hz=170, gain_db=2.0, q=0.7),      # proximidad: cuerpo de «locutor»
        PeakFilter(cutoff_frequency_hz=3200, gain_db=-1.0, q=0.9),         # baja la dureza de la presencia
        HighShelfFilter(cutoff_frequency_hz=7000, gain_db=-1.5, q=0.7),    # sibilancia y hiss más suaves (menos recorte que la v4: más aire)
        Compressor(threshold_db=-24, ratio=2.2, attack_ms=12, release_ms=140),
        Reverb(room_size=0.10, damping=0.75, wet_level=0.035, dry_level=0.965, width=0.6),
        Gain(gain_db=gain_db),
        Limiter(threshold_db=-1.0),
    ])


def respiracion(rng, dur=0.36, sr=SR_OUT):
    """Inhalación sintética: ruido filtrado (250–2800 Hz) con subida suave y corte seco antes de la voz."""
    n = int(dur * sr)
    x = rng.normal(0, 1, n)
    sos = signal.butter(2, [250, 2800], btype="band", fs=sr, output="sos")
    x = signal.sosfilt(sos, x)
    t = np.linspace(0, 1, n)
    env = np.sin(np.pi * np.clip(t / 0.92, 0, 1) ** 1.4) ** 1.5               # sube, sostiene y cae rápido
    env *= np.clip((1 - t) / 0.06, 0, 1)
    x = x * env
    return (x / (np.max(np.abs(x)) + 1e-9)).astype(np.float32)


def procesar(y, sr, meta, seed=0):
    if sr != SR_OUT:
        y = signal.resample_poly(y, SR_OUT, sr).astype(np.float32) if SR_OUT % sr == 0 else \
            signal.resample(y, int(len(y) * SR_OUT / sr)).astype(np.float32)
    lead = int(meta["lead"] * SR_OUT)
    y = np.concatenate([np.zeros(lead, np.float32), y])
    y = _cadena(meta.get("gain_db", 0.0))(y[None, :], SR_OUT)[0]
    if meta.get("respira"):
        habla = y[lead:]
        pico = float(np.percentile(np.abs(habla), 99.5)) if len(habla) else 0.3
        rng = np.random.default_rng(seed or zlib.crc32(meta["id"].encode()))
        b = respiracion(rng) * pico * 0.10
        a = int(meta["respira_en"] * SR_OUT)
        y[a:a + len(b)] += b[:len(y) - a]
    m = pyln.Meter(SR_OUT)
    L = m.integrated_loudness(y.astype(np.float64)) if len(y) > SR_OUT // 2 else LUFS_LINEA
    if np.isfinite(L):
        y = y * 10 ** ((LUFS_LINEA - L) / 20)
    return np.clip(y, -0.98, 0.98).astype(np.float32)
