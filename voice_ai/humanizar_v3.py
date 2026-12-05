#!/usr/bin/env python3
"""Humanizador de prosodia v3 (voz enérgica, irregular y viva; semitonos calculados para clavar la mediana objetivo)
Basado en v2 (abajo la descripción original):

Humanizador de prosodia v2 — ETAPA PREVIA a Seed-VC (todo lo que cambia tiempos va aquí; después solo procesos lineales).

Entrada: una línea del guion (guion_lineas.lineas()). Salida: audio fuente 24 kHz para la conversión de voz + metadatos.

Qué hace, por línea:
  * ritmo irregular: velocidad por línea y por frase (normal alrededor de 0,97) + deriva lenta de ritmo dentro de cada frase;
  * pausas de largo variable según la puntuación y las marcas ([pausa], [lento], [aparte]…);
  * contorno de tono reescrito con Praat (PSOLA): realce de variaciones medias, recorte suave de agudos/graves extremos,
    declinación natural, caída final (ascenso moderado en preguntas), deriva lenta y microtemblor, énfasis en `*palabras*`;
  * hueco para la respiración (la respiración se mezcla DESPUÉS de la conversión, en `postproceso_voz.py`).
Los semitonos por línea para Seed-VC salen de las marcas (`semitonos_vc`), porque Seed-VC iguala la mediana de cada toma.

  .venv_vc/bin/python humanizar_v2.py 01_0 15_0 34a_3        # escribe narracion/fuente/<id>.wav y .json
"""
import json
import re
import sys
import unicodedata
import zlib
from pathlib import Path

import numpy as np
import soundfile as sf
import parselmouth
from parselmouth.praat import call

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import guion_lineas
import tts_base

SR = 24000
import os
OUT = AQUI / os.environ.get("NARRACION_DIR", "narracion_v5") / "fuente"
VEL_BASE = float(os.environ.get('VEL_BASE', '1.145'))            # velocidad base de Kokoro (1.0 = normal)
MEDIANA_OBJETIVO = float(os.environ.get('MEDIANA_HZ', '95'))   # grave de narrador (reales: ~92,6 Hz; V2-Y: 102 Hz)
SEMI_BASE = -4.5            # valor de reserva si no se puede medir el tono
BREATH_LEN = 0.38           # hueco reservado para la respiración dentro del silencio inicial

PAUSA = {".": (0.24, 0.46), "?": (0.30, 0.50), "!": (0.30, 0.50), ":": (0.16, 0.30), ";": (0.16, 0.30), "…": (0.45, 0.70)}   # más cortas que en v2: ritmo vivo


def _norm(w):
    w = unicodedata.normalize("NFD", w.lower())
    return re.sub(r"[^a-z0-9ñ]", "", "".join(c for c in w if unicodedata.category(c) != "Mn"))


def _suave(n, rng, sd, escala):
    """Ruido suave (interpolado) de desviación ~sd; `escala` = nº de muestras entre nudos."""
    k = max(2, int(np.ceil(n / escala)) + 2)
    v = rng.normal(0, sd, k)
    return np.interp(np.arange(n), np.linspace(0, n - 1, k), v)


def _rodilla(s, k_hi, r_hi, k_lo, r_lo):
    """Compresión de rodilla suave: respeta el rango medio y recorta solo agudos/graves extremos."""
    a = np.abs(s)
    hi = np.where(a <= k_hi, a, k_hi + r_hi * np.tanh((a - k_hi) / r_hi))
    lo = np.where(a <= k_lo, a, k_lo + r_lo * np.tanh((a - k_lo) / r_lo))
    return np.where(s >= 0, hi, -lo)


def parametros_linea(linea, rng):
    m = set(linea["marcas"])
    vel = float(np.clip(rng.normal(VEL_BASE, 0.035), VEL_BASE - 0.09, VEL_BASE + 0.09))   # ritmo base vivo (≈ 165-170 palabras/min)
    pm = 1.0                                                        # multiplicador de pausas internas
    ganancia_tono = 1.38                                           # cuánto se realzan las variaciones de tono
    if "lento" in m:
        vel *= 0.90; pm *= 1.25
    if "rapido" in m:
        vel *= 1.06
    if "grave" in m:
        vel *= 0.94; pm *= 1.15
    if "aparte" in m:
        vel *= 1.05; pm *= 0.8
    if "energia" in m:
        vel *= 1.05; pm *= 0.8; ganancia_tono = 1.65
    if "ironia" in m:
        vel *= 0.97; pm *= 1.1; ganancia_tono = 1.5
    if "ternura" in m:
        vel *= 0.92; pm *= 1.2; ganancia_tono = 1.15
    lead = (0.5 if "pausa" in m else 0.0) + (1.1 if "pausa_larga" in m else 0.0)
    palabras = len(linea["pantalla"].split())
    respira = ("suspiro" in m) or ("pausa_larga" in m) or (palabras >= 16 and rng.random() < 0.35)
    semi_marca = (-1.0 if "grave" in m else 0.0) + (-0.4 if "aparte" in m else 0.0) + (0.4 if "energia" in m else 0.0) + (-0.3 if "ternura" in m else 0.0)
    gain_db = (-3.0 if "aparte" in m else 0.0) + (-2.0 if "ternura" in m else 0.0) + (1.0 if "energia" in m else 0.0)
    return dict(vel=vel, pm=pm, lead=lead, respira=bool(respira), semi_marca=round(semi_marca + float(rng.normal(0, 0.15)), 2),
                gain_db=gain_db, ganancia_tono=ganancia_tono, ironia="ironia" in m)


def sintetizar_frases(texto, vel, rng):
    """Una frase = una síntesis (con su propia velocidad); devuelve [(audio, puntuación_final)]."""
    p = tts_base.pipe()
    out = []
    for fr in [f for f in re.split(r"(?<=[.!?…:;])\s+", texto.strip()) if f]:
        ph = tts_base.fonemas(fr)
        v = float(np.clip(vel * rng.normal(1.0, 0.025), 0.90, 1.24))
        parts = [r.audio.numpy() for r in p.generate_from_tokens(ph, voice="em_alex", speed=v)]
        fin = fr.rstrip()[-1] if fr.rstrip() else "."
        out.append((np.concatenate(parts).astype(np.float64), fin if fin in PAUSA else "."))
    return out


def tiempos_palabras(y, enfasis):
    """Tiempos (inicio, fin) de las palabras enfatizadas con faster-whisper; si falla, estimación proporcional."""
    res = {}
    try:
        from faster_whisper import WhisperModel
        global _WH
        if "_WH" not in globals():
            _WH = WhisperModel("base", device="cpu", compute_type="int8")
        tmp = OUT / "_alin.wav"
        sf.write(tmp, y.astype(np.float32), SR)
        segs, _ = _WH.transcribe(str(tmp), language="es", word_timestamps=True)
        for s in segs:
            for w in s.words:
                n = _norm(w.word)
                for e in enfasis:
                    if _norm(e) == n and e not in res:
                        res[e] = (float(w.start), float(w.end))
        tmp.unlink(missing_ok=True)
    except Exception as ex:                                  # noqa: BLE001
        print("  (alineación por Whisper no disponible:", ex, ")", file=sys.stderr)
    return res


def moldear(y, rng, pm_final, enfasis_t, pregunta, vel_ritmo=0.05, ganancia_tono=1.38, ironia=False):
    """Praat PSOLA: nuevo contorno de tono y deriva de ritmo. y: float64 mono a SR."""
    snd = parselmouth.Sound(y, sampling_frequency=SR)
    dur = snd.xmax
    pitch = snd.to_pitch_ac(time_step=0.01, pitch_floor=65, pitch_ceiling=250)
    t = pitch.xs()
    f = pitch.selected_array["frequency"]
    ok = f > 0
    if ok.sum() < 8:
        return y
    med = float(np.median(f[ok]))
    s = np.zeros_like(f)
    s[ok] = 12 * np.log2(f[ok] / med)
    tt = t[ok]
    sv = s[ok]
    # 1) realce de variaciones medias + recorte suave (menos agudos y graves extremos)
    sv = sv * ganancia_tono
    sv = _rodilla(sv, 3.4, 1.4, 3.6, 1.6)
    # 2) declinación natural + caída final (o ascenso moderado si es pregunta)
    x = (tt - tt[0]) / max(tt[-1] - tt[0], 1e-3)
    sv = sv - 0.9 * x
    fin = np.clip((tt - (dur - 0.45)) / 0.45, 0, 1)
    sv = sv + (+2.4 if pregunta else (-3.0 if ironia else -1.8)) * fin ** 2
    # 3) deriva lenta + microtemblor
    sv = sv + _suave(len(sv), rng, 0.60, 35) + _suave(len(sv), rng, 0.24, 3)
    # 4) énfasis
    for (a, b) in enfasis_t:
        w = np.clip((tt - a) / max(b - a, 0.05), 0, 1)
        sv = sv + 2.6 * np.sin(np.pi * w) ** 2 * ((tt >= a) & (tt <= b))
    f_new = med * 2 ** (sv / 12)
    manip = call(snd, "To Manipulation", 0.01, 65, 250)
    ptier = call("Create PitchTier", "p", snd.xmin, snd.xmax)
    for ti, fi in zip(tt, f_new):
        call(ptier, "Add point", float(ti), float(fi))
    call([manip, ptier], "Replace pitch tier")
    # 5) ritmo: deriva lenta + alargue del énfasis
    dt = call("Create DurationTier", "d", snd.xmin, snd.xmax)
    n = max(8, int(dur / 0.2))
    tk = np.linspace(snd.xmin, snd.xmax, n)
    fac = 1 + np.clip(_suave(n, rng, vel_ritmo, 3), -0.08, 0.08)
    for (a, b) in enfasis_t:
        fac = fac + 0.14 * ((tk >= a - 0.05) & (tk <= b + 0.05))
    for ti, fi in zip(tk, fac):
        call(dt, "Add point", float(ti), float(fi))
    call([manip, dt], "Replace duration tier")
    out = call(manip, "Get resynthesis (overlap-add)")
    return np.asarray(out.values[0], dtype=np.float64)


def _mediana_f0(y):
    snd = parselmouth.Sound(np.asarray(y, dtype=np.float64), sampling_frequency=SR)
    f = snd.to_pitch_ac(time_step=0.01, pitch_floor=65, pitch_ceiling=250).selected_array["frequency"]
    f = f[f > 0]
    return float(np.median(f)) if len(f) > 8 else None


def humanizar_linea(linea, seed=None):
    rng = np.random.default_rng(seed if seed is not None else zlib.crc32(linea["id"].encode()))
    prm = parametros_linea(linea, rng)
    frases = sintetizar_frases(linea["tts"], prm["vel"], rng)
    piezas, hh = [], []
    enf_all = list(linea["enfasis"])
    for i, (y, fin) in enumerate(frases):
        enf_t = []
        if enf_all:
            tw = tiempos_palabras(y, enf_all)
            enf_t = list(tw.values())
        y2 = moldear(y, rng, prm["pm"], enf_t, fin == "?", ganancia_tono=prm["ganancia_tono"], ironia=prm["ironia"] and i == len(frases) - 1)
        piezas.append(y2)
        if i < len(frases) - 1:
            lo, hi = PAUSA[fin]
            piezas.append(np.zeros(int(rng.uniform(lo, hi) * prm["pm"] * SR)))
    habla = np.concatenate(piezas)
    mediana = _mediana_f0(habla)
    semi = (12 * np.log2(MEDIANA_OBJETIVO / mediana) if mediana else SEMI_BASE) + prm["semi_marca"]
    semi = float(np.clip(semi, -8.0, -1.5))
    pico = np.max(np.abs(habla)) or 1.0
    habla = habla / pico * 0.7                                  # nivel de entrada constante para la conversión
    lead = prm["lead"] + (BREATH_LEN if prm["respira"] else 0.0)
    cola = 0.12
    y = np.concatenate([np.zeros(int(lead * SR)), habla, np.zeros(int(cola * SR))]).astype(np.float32)
    meta = dict(id=linea["id"], esc=linea["esc"], n=linea["n"], lead=round(lead, 3), habla_inicio=round(lead, 3),
                habla=round(len(habla) / SR, 3), dur=round(len(y) / SR, 3), respira=prm["respira"],
                respira_en=round(max(prm["lead"], 0.0), 3), semi=round(semi, 2), f0_fuente=round(float(mediana or 0), 1), gain_db=prm["gain_db"], vel=round(prm["vel"], 3),
                marcas=linea["marcas"], texto=linea["pantalla"])
    return y, meta


def escribir(linea, seed=None):
    OUT.mkdir(parents=True, exist_ok=True)
    y, meta = humanizar_linea(linea, seed)
    sf.write(OUT / f"{linea['id']}.wav", y, SR)
    (OUT / f"{linea['id']}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return meta


if __name__ == "__main__":
    ids = sys.argv[1:]
    L = {x["id"]: x for x in guion_lineas.lineas()}
    for i in ids or list(L):
        m = escribir(L[i])
        print(i, f"{m['dur']}s (habla {m['habla']}s, lead {m['lead']}s, semi {m['semi']}, vel {m['vel']})", flush=True)
