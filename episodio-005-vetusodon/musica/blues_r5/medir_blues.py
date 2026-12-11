#!/usr/bin/env python3
"""Compuertas «blues» (ronda 5): mide un audio con herramientas reales y devuelve números (correr con voice_ai/.venv_ears).

  voice_ai/.venv_ears/bin/python musica/blues_r5/medir_blues.py audio.wav [--json salida.json]

Mide: etiquetas AudioSet (PANNs CNN14; promedio en ventanas de 10 s) de instrumentos (guitarra, armónica, bajo, batería, órgano/piano, sintetizador), de estilo (Blues,
Jazz, R&B) y de lo que NO queremos (voz hablada/cantada, ruido, campanas/timbres, sintetizador); espectro (centroide, bandas, 2–8 kHz bajo el total), recortes y pico,
sonoridad integrada (pyloudnorm), tempo y regularidad de pulso (madmom), y «agudeza» de Zwicker (mosqito) si está instalado.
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
sys.path.insert(0, str(AQUI.parent))
import critico_musica as CM  # noqa: E402

DESEADAS = ["Guitar", "Electric guitar", "Acoustic guitar", "Steel guitar, slide guitar", "Plucked string instrument", "Bass guitar", "Double bass", "Harmonica", "Drum kit",
            "Drum", "Organ", "Hammond organ", "Electronic organ", "Piano", "Electric piano", "Blues", "Jazz", "Rhythm and blues", "Soul music"]
NO_DESEADAS = ["Speech", "Singing", "Male singing", "Female singing", "Vocal music", "Humming", "Synthesizer", "Drum machine", "Noise", "Hiss", "Buzz", "Static", "Distortion",
               "Clang", "Bell", "Chime", "Tubular bells", "Cowbell", "Ringtone"]


def etiquetas_ventanas(y, sr):
    import librosa
    from panns_inference import AudioTagging
    at = AudioTagging(checkpoint_path=None, device="cpu")
    y32 = librosa.resample(y, orig_sr=sr, target_sr=32000)
    n = 320000
    res = []
    for i in range(0, max(1, len(y32) - n // 2), n):
        seg = y32[i:i + n]
        if len(seg) < 32000 * 4:
            break
        out, _ = at.inference(seg[None, :])
        res.append(out[0])
    m = np.mean(res, 0)
    mx = np.max(res, 0)
    nombres = [r[2] for r in csv.reader(open(Path.home() / "panns_data" / "class_labels_indices.csv"))][1:]
    f = lambda lst: {k: dict(media=float(m[nombres.index(k)]), max=float(mx[nombres.index(k)])) for k in lst if k in nombres}
    top = {nombres[i]: float(m[i]) for i in np.argsort(-m)[:10]}
    return f(DESEADAS), f(NO_DESEADAS), top


def espectro_bandas(y, sr):
    import librosa
    S = np.abs(librosa.stft(y, n_fft=4096, hop_length=1024)) ** 2
    f = np.linspace(0, sr / 2, S.shape[0])
    tot = S.sum()
    banda = lambda a, b: float(10 * np.log10(S[(f >= a) & (f < b)].sum() / tot + 1e-12))
    cen = float(np.mean(librosa.feature.spectral_centroid(S=np.sqrt(S), sr=sr)))
    return dict(centroide_hz=cen, db_50_200=banda(50, 200), db_200_800=banda(200, 800), db_800_2k=banda(800, 2000), db_2k_4k=banda(2000, 4000), db_4k_8k=banda(4000, 8000),
                db_2k_8k=banda(2000, 8000), db_mas_8k=banda(8000, sr / 2))


def agudeza(y, sr):
    try:
        from mosqito.sq_metrics import sharpness_din_from_loudness  # noqa: F401
        from mosqito.sq_metrics import loudness_zwst
        import librosa
        y = librosa.resample(y, orig_sr=sr, target_sr=48000)
        out = []
        for i in range(0, len(y) - 48000 * 3, 48000 * 10):
            seg = y[i:i + 48000 * 3]
            seg = seg / (np.abs(seg).max() + 1e-9) * 0.2
            N, N_spec, bark = loudness_zwst(seg, 48000, field_type="free")
            out.append(float(sharpness_din_from_loudness(N, N_spec, weighting="din")))
        return float(np.mean(out)) if out else None
    except Exception as e:                       # pragma: no cover
        return "no disponible: %s" % type(e).__name__


def medir(ruta, seg=None):
    import librosa
    import pyloudnorm as pyln
    y2, sr = librosa.load(str(ruta), sr=None, mono=False)
    y2 = np.atleast_2d(y2)
    mono = y2.mean(0).astype(np.float32)
    r = dict(archivo=str(ruta), duracion_s=float(len(mono) / sr), sr=int(sr))
    pico = float(np.abs(y2).max())
    r["pico_dbfs"] = float(20 * np.log10(pico + 1e-9))
    r["muestras_recortadas"] = int((np.abs(y2) >= 0.9999).sum())
    m = pyln.Meter(sr)
    r["lufs"] = float(m.integrated_loudness(y2.T.astype(np.float64)))
    y44 = librosa.resample(mono, orig_sr=sr, target_sr=44100)
    if seg:
        y44 = y44[:int(seg * 44100)]
    d, nd, top = etiquetas_ventanas(y44, 44100)
    r["etiquetas_deseadas"], r["etiquetas_no_deseadas"], r["top10"] = d, nd, top
    r["espectro"] = espectro_bandas(y44, 44100)
    r["pulso"] = CM.tempo_pulso(y44[:44100 * 60], 44100)
    r["agudeza_zwicker"] = agudeza(mono, int(sr))
    return r


def resumen(r):
    d, nd = r["etiquetas_deseadas"], r["etiquetas_no_deseadas"]
    g = lambda k: d.get(k, {}).get("media", 0.0)
    guit = max(g("Guitar"), g("Electric guitar"), g("Acoustic guitar"), g("Steel guitar, slide guitar"))
    print("%s  %.0f s  %.1f LUFS  pico %.1f dBFS  recortes %d" % (Path(r["archivo"]).name, r["duracion_s"], r["lufs"], r["pico_dbfs"], r["muestras_recortadas"]))
    print("  guitarra %.2f  armónica %.2f  bajo %.2f  batería %.2f  órgano %.2f  piano %.2f  blues %.2f  jazz %.2f  | sintetizador %.2f  voz/canto %.2f/%.2f  campana %.2f" % (
        guit, g("Harmonica"), max(g("Bass guitar"), g("Double bass")), max(g("Drum kit"), g("Drum")), max(g("Organ"), g("Hammond organ")), g("Piano"), g("Blues"), g("Jazz"),
        nd.get("Synthesizer", {}).get("media", 0), nd.get("Speech", {}).get("media", 0), nd.get("Singing", {}).get("media", 0), nd.get("Bell", {}).get("media", 0)))
    e = r["espectro"]
    print("  centroide %.0f Hz  2–8 kHz %.1f dB  >8 kHz %.1f dB  tempo %.0f BPM (estables %.2f)  agudeza %s" % (e["centroide_hz"], e["db_2k_8k"], e["db_mas_8k"], r["pulso"]["bpm"],
                                                                                                                  r["pulso"]["pulsos_estables"], r["agudeza_zwicker"]))
    print("  top:", ", ".join("%s %.2f" % (k, v) for k, v in list(r["top10"].items())[:6]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("audio", nargs="+")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    allr = []
    for f in a.audio:
        r = medir(f)
        resumen(r)
        allr.append(r)
    if a.json:
        Path(a.json).write_text(json.dumps(allr if len(allr) > 1 else allr[0], indent=1, ensure_ascii=False))
