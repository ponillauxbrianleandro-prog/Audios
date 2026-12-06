#!/usr/bin/env python3
"""«Oídos» para la música: mide un audio con herramientas reales y devuelve números (correr con voice_ai/.venv_ears).

  voice_ai/.venv_ears/bin/python musica/critico_musica.py audio.wav [--ref musica/ref/tango_referencia.mp3] [--seg 40]

Mide:
  · tempo y pulso (madmom RNN+DBN): BPM, regularidad (desvío relativo de los intervalos entre pulsos), compás por tiempos fuertes
  · etiquetas AudioSet (PANNs CNN14): «Accordion», «Music», «Tango»-afines (Musical instrument, Plucked string, Piano…) y las que NO queremos (Noise, Buzz,
    Static, Clipping, Speech)
  · espectro: centroide, planitud >4 kHz, pico y cresta (dB)
  · opcionalmente compara con una referencia (mismas métricas) y muestra la diferencia.
"""
import argparse
import csv
import json
import sys
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")
AQUI = Path(__file__).resolve().parent


def cargar(ruta, sr, seg=None, ini=0.0):
    import librosa
    y, _ = librosa.load(str(ruta), sr=sr, mono=True, offset=ini, duration=seg)
    return y.astype(np.float32)


def tempo_pulso(y, sr=44100):
    import librosa
    import soundfile as sf
    import tempfile
    from madmom.features.beats import RNNBeatProcessor, DBNBeatTrackingProcessor
    from madmom.features.downbeats import RNNDownBeatProcessor, DBNDownBeatTrackingProcessor
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "x.wav"
        sf.write(p, y, sr)
        act = RNNBeatProcessor()(str(p))
        beats = DBNBeatTrackingProcessor(fps=100, min_bpm=60, max_bpm=200)(act)
        dact = RNNDownBeatProcessor()(str(p))
        db = DBNDownBeatTrackingProcessor(beats_per_bar=[3, 4], fps=100)(dact)
    ib = np.diff(beats)
    bpm = 60.0 / np.median(ib) if len(ib) else 0.0
    reg = float(np.std(ib) / np.mean(ib)) if len(ib) > 3 else 1.0
    comp = db[:, 1].astype(int) if len(db) else np.array([])
    cuatro = float((comp == 4).any()) if len(comp) else 0.0
    # estabilidad: fracción de pulsos cuyo intervalo está a ±12 % de la mediana
    ok = float(np.mean(np.abs(ib - np.median(ib)) < 0.12 * np.median(ib))) if len(ib) else 0.0
    return dict(bpm=float(bpm), regularidad=reg, pulsos_estables=ok, tiene_compas_4=cuatro, n_pulsos=int(len(beats)))


def etiquetas(y, sr=44100, top=8):
    import librosa
    from panns_inference import AudioTagging
    at = AudioTagging(checkpoint_path=None, device="cpu")
    y32 = librosa.resample(y, orig_sr=sr, target_sr=32000)
    n = 32000 * 10
    res = []
    for i in range(0, max(1, len(y32) - n // 2), n):
        seg = y32[i:i + n]
        if len(seg) < 32000 * 3:
            break
        out, _ = at.inference(seg[None, :])
        res.append(out[0])
    m = np.mean(res, 0)
    nombres = [r[2] for r in csv.reader(open(Path.home() / "panns_data" / "class_labels_indices.csv"))][1:]
    orden = np.argsort(-m)
    sel = {nombres[i]: float(m[i]) for i in orden[:top]}
    clave = {}
    for k in ("Accordion", "Music", "Musical instrument", "Plucked string instrument", "Piano", "Keyboard (musical)", "Harmonica", "Organ", "Bass guitar",
              "Double bass", "String section", "Tango", "Noise", "Buzz", "Static", "Distortion", "Speech", "Clipping", "Hiss"):
        if k in nombres:
            clave[k] = float(m[nombres.index(k)])
    return sel, clave


def espectro(y, sr=44100):
    import librosa
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=512)) + 1e-9
    f = np.linspace(0, sr / 2, S.shape[0])
    cen = float(np.mean(librosa.feature.spectral_centroid(S=S, sr=sr)))
    alta = S[f > 4000]
    planitud = float(np.mean(np.exp(np.mean(np.log(alta), 0)) / np.mean(alta, 0)))
    pico = float(20 * np.log10(np.abs(y).max() + 1e-9))
    rms = float(20 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-9))
    e_baja = float(np.mean(S[f < 200] ** 2) / np.mean(S ** 2))
    e_alta = float(np.mean(S[f > 6000] ** 2) / np.mean(S ** 2))
    return {"centroide_hz": cen, "planitud_4k": planitud, "pico_db": pico, "rms_db": rms, "cresta_db": pico - rms, "energia_bajo_200hz": e_baja, "energia_alto_6khz": e_alta}


def medir(ruta, seg=40.0, ini=0.0, sr=44100):
    y = cargar(ruta, sr, seg, ini)
    r = dict(archivo=str(ruta), seg=len(y) / sr)
    r["pulso"] = tempo_pulso(y, sr)
    top, clave = etiquetas(y, sr)
    r["etiquetas_top"], r["etiquetas_clave"] = top, clave
    r["espectro"] = espectro(y, sr)
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--ref", default=None)
    ap.add_argument("--seg", type=float, default=40.0)
    ap.add_argument("--ini", type=float, default=0.0)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    r = medir(a.audio, a.seg, a.ini)
    if a.ref:
        r["referencia"] = medir(a.ref, a.seg, 10.0)
    txt = json.dumps(r, indent=1, ensure_ascii=False)
    print(txt)
    if a.json:
        Path(a.json).write_text(txt)
