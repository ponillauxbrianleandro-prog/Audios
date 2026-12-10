#!/usr/bin/env python3
"""«Oídos» de ritmo y vida de una locución (para medir «ni lenta, ni aburrida, ni regular»). Corre con voice_ai/.venv_ears.

  voice_ai/.venv_ears/bin/python voice_ai/ritmo_voz.py audio.(mp3|wav) [--json salida.json] [--palabras palabras.json] [--sin-whisper]

Mide, sobre la locución (no sobre los silencios):
  ritmo     palabras/min totales y «de articulación» (sin pausas), pal/min por frase (media, desvío y CV: cuánto cambia el ritmo de una frase a otra)
  pausas    cantidad, duración media, desvío, CV (pausas parejas = voz «regular» de máquina), % del tiempo en pausa
  entonación F0 mediana, rango p5–p95 en semitonos, desvío en st y desvío medio POR FRASE (variedad melódica), pendiente final de frase
  energía   desvío (dB) del nivel en tramos sonoros, rango p10–p95
  vitalidad índice 0–100 = promedio de 4 sub-índices (rango F0, desvío F0 por frase, CV de pausas, desvío de energía), cada uno normalizado contra los valores
            típicos de un narrador vivo (rango F0 14 st, desvío por frase 2,8 st, CV de pausas 0,8, desvío energía 7 dB). Sirve para COMPARAR con la referencia.
Las palabras con marcas de tiempo salen de faster-whisper (small, int8, español); se pueden guardar con --palabras y reutilizar.
"""
import argparse
import json
import subprocess
import sys
import warnings
from pathlib import Path

import re

import numpy as np

warnings.filterwarnings("ignore")
SR = 16000


def cargar16(ruta):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ruta), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(r, np.float32).astype(np.float64)


_WM = {}


def palabras_whisper(x, modelo="small"):
    from faster_whisper import WhisperModel
    if modelo not in _WM:
        _WM[modelo] = WhisperModel(modelo, device="cpu", compute_type="int8", cpu_threads=3)
    m = _WM[modelo]
    seg, _ = m.transcribe(x.astype(np.float32), language="es", beam_size=1, word_timestamps=True, condition_on_previous_text=False, vad_filter=False)
    out = []
    for s in seg:
        for w in (s.words or []):
            out.append(dict(w=w.word.strip(), t0=round(w.start, 3), t1=round(w.end, 3)))
    return out


def f0_contorno(x, sr=SR):
    import parselmouth
    snd = parselmouth.Sound(x, sr)
    p = snd.to_pitch_ac(time_step=0.01, pitch_floor=65, pitch_ceiling=300, very_accurate=False)
    f = p.selected_array["frequency"]
    t = p.xs()
    return t, np.where(f > 0, f, np.nan)


def st(f, ref):
    return 12 * np.log2(f / ref)


def silabas_es(palabra):
    """Cuenta sílabas de una palabra en español (grupos vocálicos; hiato entre dos vocales fuertes o con í/ú tónica). Heurística, igual para la referencia y para las muestras."""
    p = re.sub(r"[^a-záéíóúüñ]", "", palabra.lower())
    n, prev = 0, None
    for c in p:
        if c not in "aeoáéíóúiuü":
            prev = None
            continue
        if prev is None:
            n += 1
        elif (prev in "aeoáéó" and c in "aeoáéó") or c in "íú" or prev in "íú":
            n += 1
        prev = c
    return n


def medir(ruta=None, x=None, palabras=None, usar_whisper=True):
    if x is None:
        x = cargar16(ruta)
    dur = len(x) / SR
    r = {}
    if palabras is None and usar_whisper:
        palabras = palabras_whisper(x)
    t, f0 = f0_contorno(x)
    ok = ~np.isnan(f0)
    med = float(np.nanmedian(f0))
    s = st(f0[ok], med)
    r["f0_mediana_hz"] = round(med, 1)
    r["f0_rango_p5_p95_st"] = round(float(np.percentile(s, 95) - np.percentile(s, 5)), 1)
    r["f0_desvio_st"] = round(float(np.std(s)), 2)
    # energía en tramos sonoros
    h = int(0.02 * SR)
    n = len(x) // h
    rms = np.sqrt((x[: n * h].reshape(n, h) ** 2).mean(axis=1)) + 1e-9
    db = 20 * np.log10(rms)
    voz = db > (np.percentile(db, 95) - 30)
    r["energia_desvio_db"] = round(float(np.std(db[voz])), 2)
    r["energia_rango_p10_p95_db"] = round(float(np.percentile(db[voz], 95) - np.percentile(db[voz], 10)), 1)
    r["duracion_s"] = round(dur, 1)
    if palabras:
        pw = [p for p in palabras if p["w"]]
        t0, t1 = pw[0]["t0"], pw[-1]["t1"]
        total = t1 - t0
        gaps = np.array([pw[i + 1]["t0"] - pw[i]["t1"] for i in range(len(pw) - 1)])
        pausas = gaps[(gaps >= 0.15) & (gaps <= 2.0)]          # pausas de habla; más de 2 s es un corte de edición, no una pausa natural
        cortes = int((gaps > 2.0).sum())
        r["palabras"] = len(pw)
        r["pal_min_totales"] = round(60 * len(pw) / total, 1)
        art = total - gaps[gaps >= 0.15].sum()
        r["pal_min_articulacion"] = round(60 * len(pw) / art, 1)
        # ritmo en sílabas/s: «palabras/min» castiga los textos de palabras largas (muestra 2,06 síl/pal; referencia del autor 1,87)
        sil = sum(max(1, silabas_es(p["w"])) for p in pw)
        r["silabas"] = sil
        r["sil_por_palabra"] = round(sil / len(pw), 2)
        r["sil_s_totales"] = round(sil / total, 2)
        r["sil_s_articulacion"] = round(sil / art, 2)
        r["cortes_de_edicion_mayores_2s"] = cortes
        r["pausas_n"] = int(len(pausas))
        r["pausa_media_s"] = round(float(pausas.mean()), 2) if len(pausas) else 0
        r["pausa_desvio_s"] = round(float(pausas.std()), 2) if len(pausas) else 0
        r["pausa_cv"] = round(float(pausas.std() / pausas.mean()), 2) if len(pausas) > 2 else 0
        r["pct_tiempo_en_pausa"] = round(float(100 * pausas.sum() / total), 1)
        # frases = tramos entre pausas ≥ 0,35 s
        frases, ini = [], 0
        for i in range(len(pw) - 1):
            if pw[i + 1]["t0"] - pw[i]["t1"] >= 0.35:
                frases.append(pw[ini: i + 1])
                ini = i + 1
        frases.append(pw[ini:])
        frases = [f for f in frases if len(f) >= 4]
        wpm_f = np.array([60 * len(f) / (f[-1]["t1"] - f[0]["t0"]) for f in frases])
        r["frases_n"] = len(frases)
        r["pal_min_frase_media"] = round(float(wpm_f.mean()), 1)
        r["pal_min_frase_desvio"] = round(float(wpm_f.std()), 1)
        r["pal_min_frase_cv"] = round(float(wpm_f.std() / wpm_f.mean()), 3)
        desv, pend = [], []
        for f in frases:
            m = (t >= f[0]["t0"]) & (t <= f[-1]["t1"]) & ok
            if m.sum() > 20:
                ss = st(f0[m], med)
                desv.append(np.std(ss))
                k = max(3, m.sum() // 5)
                pend.append(float(np.mean(ss[-k:]) - np.mean(ss[:k])))
        r["f0_desvio_por_frase_st"] = round(float(np.mean(desv)), 2) if desv else None
        r["f0_cambio_inicio_fin_frase_st"] = round(float(np.mean(pend)), 2) if pend else None
        subs = [min(1.0, r["f0_rango_p5_p95_st"] / 14.0), min(1.0, (r["f0_desvio_por_frase_st"] or 0) / 2.8), min(1.0, r["pausa_cv"] / 0.8), min(1.0, r["energia_desvio_db"] / 7.0)]
        r["vitalidad_0_100"] = round(100 * float(np.mean(subs)), 1)
        r["_palabras"] = palabras
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--json", default=None)
    ap.add_argument("--palabras", default=None, help="archivo JSON de palabras (si existe se reutiliza; si no, se crea)")
    ap.add_argument("--sin-whisper", action="store_true")
    a = ap.parse_args()
    pal = None
    if a.palabras and Path(a.palabras).exists():
        pal = json.loads(Path(a.palabras).read_text())
    r = medir(a.audio, palabras=pal, usar_whisper=not a.sin_whisper)
    if a.palabras and not Path(a.palabras).exists() and "_palabras" in r:
        Path(a.palabras).write_text(json.dumps(r["_palabras"], ensure_ascii=False))
    r.pop("_palabras", None)
    txt = json.dumps(r, indent=1, ensure_ascii=False)
    print(txt)
    if a.json:
        Path(a.json).write_text(txt)
