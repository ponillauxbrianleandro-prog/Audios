#!/usr/bin/env python3
"""Candidato de tango para escuchar (hito C3): mezcla las pistas de `tango_v9.py`, aplica un master suave y, si se da una voz,
la pone encima con *ducking* (la música baja bajo la voz y respira en los silencios).

  python3 candidato.py --semilla 1 --nivel 2 --voz ../../voice_ai/muestras/c2/B2_humanizada_rapida_12pasos_cfg0.mp3 --salida cand1.mp3
Nivel de intensidad: 0 = bandoneón+bajo · 1 = +piano · 2 = +cuerdas (ver forma.json).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from pedalboard import Pedalboard, HighpassFilter, LowpassFilter, LowShelfFilter, PeakFilter, Compressor, Reverb, Limiter
from scipy import signal

AQUI = Path(__file__).resolve().parent
SR = 44100
# ganancia por instrumento (el bandoneón del SoundFont sale ~18 dB más bajo que las cuerdas)
GANANCIA_DB = {"bandoneon": +16.0, "bajo": -2.0, "piano": -3.0, "cuerdas": -4.0}


def leer(ruta):
    y, sr = sf.read(ruta, always_2d=True)
    if sr != SR:
        y = signal.resample_poly(y, SR, sr, axis=0)
    return y.astype(np.float32)


def mezclar_pistas(wavs, nivel, forma):
    pistas = forma["niveles"][str(nivel)]
    n = max(len(leer(wavs / f"{p}.wav")) for p in pistas)
    m = np.zeros((n, 2), np.float32)
    for p in pistas:
        y = leer(wavs / f"{p}.wav")
        m[: len(y)] += y * 10 ** (GANANCIA_DB[p] / 20)
    return m


def master(m):
    cad = Pedalboard([
        HighpassFilter(cutoff_frequency_hz=55),
        LowShelfFilter(cutoff_frequency_hz=180, gain_db=1.5, q=0.7),
        PeakFilter(cutoff_frequency_hz=2800, gain_db=-2.0, q=0.8),            # baja la aspereza del fuelle
        LowpassFilter(cutoff_frequency_hz=7500),                              # sin timbres agudos
        Compressor(threshold_db=-22, ratio=2.0, attack_ms=25, release_ms=250),
        Reverb(room_size=0.32, damping=0.6, wet_level=0.14, dry_level=0.86, width=1.0),
        Limiter(threshold_db=-1.0),
    ])
    return cad(m.T.copy(), SR).T


def envolvente_voz(v, atk=0.12, rel=0.55, umbral_db=-42):
    """Envolvente 0..1 de actividad de la voz (suavizada) para el ducking."""
    e = np.abs(v)
    b, a = signal.butter(2, 8 / (SR / 2))
    e = np.clip(signal.filtfilt(b, a, e), 0, None)
    act = (20 * np.log10(e + 1e-9) > umbral_db).astype(np.float32)
    k = int(0.35 * SR)                                                         # rellena huecos < 0,35 s (entre palabras)
    act = np.convolve(act, np.ones(k, np.float32), mode="same").clip(0, 1)
    out = np.zeros_like(act)
    ca, cr = np.exp(-1 / (atk * SR)), np.exp(-1 / (rel * SR))
    s = 0.0
    for i, x in enumerate(act):                                                # ataque rápido, liberación lenta
        s = x + (s - x) * (ca if x > s else cr)
        out[i] = s
    return out


def mezcla_final(musica, voz=None, lufs_musica=-27.0, lufs_voz=-17.0, duck_db=-9.0):
    meter = pyln.Meter(SR)
    L = meter.integrated_loudness(musica.astype(np.float64))
    musica = musica * 10 ** ((lufs_musica - L) / 20)
    if voz is None:
        return musica
    v = voz if voz.ndim == 1 else voz.mean(1)
    Lv = meter.integrated_loudness(np.stack([v, v], 1).astype(np.float64))      # se mide como estéreo (se duplica al mezclar)
    v = v * 10 ** ((lufs_voz - Lv) / 20)
    n = max(len(v), len(musica))
    ev = np.zeros(n, np.float32)
    ev[: len(v)] = envolvente_voz(v)
    g = 10 ** ((duck_db * ev) / 20)
    mus = np.zeros((n, 2), np.float32)
    mus[: len(musica)] = musica[:n]
    mus = mus * g[:, None]
    vv = np.zeros((n, 2), np.float32)
    vv[: len(v)] = v[:, None]
    return mus + vv


def a_mp3(y, ruta):
    tmp = Path(ruta).with_suffix(".wav")
    sf.write(tmp, np.clip(y, -0.98, 0.98), SR)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-b:a", "192k", str(ruta)], check=True)
    tmp.unlink()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wav", default=str(AQUI / "wav"))
    ap.add_argument("--nivel", type=int, default=2)
    ap.add_argument("--voz", default=None)
    ap.add_argument("--segundos", type=float, default=0, help="recorta la salida (0 = todo)")
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    forma = json.loads((AQUI / "forma.json").read_text())
    m = master(mezclar_pistas(Path(a.wav), a.nivel, forma))
    voz = None
    if a.voz:
        voz = leer(a.voz).mean(1)
        # la música arranca ~0,8 s antes de la voz y sigue ~2 s después
        m = m[: int((len(voz) / SR + 2.5) * SR)]
        voz = np.concatenate([np.zeros(int(0.8 * SR), np.float32), voz])
    y = mezcla_final(m, voz)
    if a.segundos:
        y = y[: int(a.segundos * SR)]
    fade = int(1.5 * SR)
    y[-fade:] *= np.linspace(1, 0, fade)[:, None]
    a_mp3(y, a.salida)
    print(a.salida, f"{len(y)/SR:.1f}s", file=sys.stderr)


if __name__ == "__main__":
    main()
