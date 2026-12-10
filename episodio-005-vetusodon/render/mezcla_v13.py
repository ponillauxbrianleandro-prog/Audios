#!/usr/bin/env python3
"""Mezcla final v13 del documental: voz v6 + tango v11 (122 BPM) + foley (muestras CC0 + síntesis propia + apoyos del motor) + ambientes AUDIBLES, 48 kHz estéreo, −16 LUFS.

Cambios sobre v12 (queja del autor: música fuerte, voz saturada, sin ambiente):
  · la música queda 16 dB POR DEBAJO de la voz mientras se habla (se mide y se corrige sola) y sube a 3-4 dB bajo la voz en las pausas (sidechain con ataque 0,10 s y
    liberación 0,9 s) + una muesca de 2 dB entre 1 y 4 kHz (banda de la voz)
  · se elimina el limitador tanh: se usa un limitador de pico real (pedalboard.Limiter) a −1,5 dBFS
  · ambientes y foley +9 / +5 dB (se oyen: viento, insectos, agua) y pisadas tomadas de los apoyos reales del animal (eventos_motor.json)


  python mezcla_v13.py [--salida ../video/cache/v5/audio/mezcla_v13.wav] [--sin-voz] [--max-min 0]

Capas
  voz      narracion/linea/<id>.wav colocada en esc.t0 + línea.t (la VC conserva el largo: diferencia ≤ 12 ms)
  música   tango_v10 (semilla 11, wav_v10/) en bucle de compás, con instrumentos por escena (curva de tensión de los 5 actos) y *ducking* bajo la voz
  foley    eventos de planos.json (viento, insectos, agua…), acciones del animal (pisadas, masticar, olfatear…), transiciones de papel,
           gag de suscripción (sincronizado con gag_v5.EVENTOS_SFX), hotel (fogata sonora)
  ambiente camas muy bajas por bioma/clima de cada escena
Regla dura: campana y ladrido separados ≥ 1,2 s (se comprueba y se escribe eventos_sfx.json).
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from pedalboard import Compressor, HighpassFilter, HighShelfFilter, Limiter, LowpassFilter, LowShelfFilter, Pedalboard, PeakFilter, Reverb
from scipy import signal

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
EP = AQUI.parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(EP / "sfx"))
import foley_v5 as F  # noqa: E402
import biblioteca as B  # noqa: E402   (muestras CC0 de sfx/cc0)
import tiempos_v4 as TV  # noqa: E402

SR = 48000
NAR = TV.NAR / "linea"                                                              # narracion_v7 si está completa (ronda 4), si no narracion_v6
STEMS_V13 = EP / "musica" / "stems_v13"                                              # tango v13 (134 BPM, registro grave, percusión real): stems por instrumento
CACHE_V13 = EP / "video" / "cache" / "v5" / "audio" / "tango_v13_grupos"
FORMA = json.loads((EP / "musica" / "forma.json").read_text())                      # solo se usa «niveles»: qué grupos suenan en cada nivel de tensión 0..3
FORMA13 = json.loads((STEMS_V13 / "forma_v13.json").read_text())
GRUPOS_V13 = {"bandoneon": ("bn_lead", "bn_marc"), "bajo": ("bajo_pizz", "bajo_arco"), "piano": ("piano",),
              "cuerdas": ("violines", "violines_spic", "cellos", "violin_solo"), "perc": ("perc",)}
GANANCIA_DB = {"bandoneon": 0.0, "bajo": 0.0, "piano": 0.0, "cuerdas": 0.0, "perc": 0.0}      # el balance entre instrumentos ya viene del master (LUFS «tocando» de cada parte)
MUS_BAJO_VOZ_DB = -16.0                                                              # música − voz (RMS) mientras se habla
AMB_EXTRA_DB, FOLEY_EXTRA_DB = 14.0, 9.0
LUFS_FINAL = -16.0
# (nivel de instrumentos 0..3, dB de la música en la escena) — curva de tensión: I números/gancho · II mundo · III peligro/humor · IV fin del mundo · V revelación y calma
MUSICA = {
    "01": (0, -7), "02": (0, -7), "03": (1, -4), "04": (1, -6), "04b": (0, -9), "05": (1, -6), "05b": (0, -9), "05c": (1, -7),
    "06": (1, -6), "07": (2, -4), "08": (1, -7), "08b": (0, -9), "09": (1, -7), "10": (2, -5), "11": (1, -6), "11b": (1, -7), "12": (1, -7), "13": (1, -7),
    "14": (1, -7), "14b": (1, -6), "15": (2, -4), "16": (2, -4), "17": (1, -6), "19": (1, -7), "20": (0, -9), "20b": (0, -9), "21": (1, -8),
    "24": (0, -13), "25": (1, -6), "25b": (1, -6), "26": (2, -4), "27": (2, -3), "28": (3, -2), "28b": (2, -4), "29": (3, -2), "29b": (2, -4),
    "30": (3, -2), "30b": (2, -4), "31": (3, -2), "31b": (2, -4), "32": (1, -6), "33": (2, -4), "33b": (1, -7), "34a": (3, -2), "34": (3, -1),
    "35": (1, -9), "36": (0, -14),
}
CAPITULOS = {"04", "08", "11", "17", "25", "28", "33"}
_C = {}


# =================================================================== utilidades
def rs(y, sr_in):
    if sr_in == SR:
        return y.astype(np.float32)
    g = np.gcd(SR, sr_in)
    return signal.resample_poly(y, SR // g, sr_in // g, axis=0).astype(np.float32)


def ajustar(y, n):
    y = np.asarray(y, np.float32)
    return np.pad(y, (0, max(0, n - len(y))))[:n]


def lufs_bajo_memoria(x, sr=SR):
    """Sonoridad integrada (ITU-R BS.1770-4: filtro K, bloques de 400 ms con 75 % de solape, compuerta absoluta −70 y relativa −10 LU) calculada por trozos.
    Es la misma medida que `pyloudnorm.Meter.integrated_loudness`, pero sin copiar toda la mezcla a float64 (≈ 1,3 GB + copias internas): así cabe junto al render."""
    from scipy.signal import lfilter
    filtros = list(pyln.Meter(sr)._filters.values())
    x = x if x.ndim == 2 else x[:, None]
    hop = int(round(0.1 * sr))
    ne = len(x) // hop
    E = np.zeros((x.shape[1], ne))
    paso = 20 * sr // hop * hop                                          # trozos de 20 s alineados a un salto
    for ch in range(x.shape[1]):
        zi = [np.zeros(max(len(f.a), len(f.b)) - 1) for f in filtros]
        for s0 in range(0, ne * hop, paso):
            seg = x[s0:min(s0 + paso, ne * hop), ch].astype(np.float64)
            for k, f in enumerate(filtros):
                seg, zi[k] = lfilter(f.b, f.a, seg, zi=zi[k])
                seg *= f.passband_gain
            E[ch, s0 // hop: s0 // hop + len(seg) // hop] = (seg.reshape(-1, hop) ** 2).sum(1)
    if ne < 4:
        return -70.0
    blk = 4 * hop
    z = (E[:, 0:ne - 3] + E[:, 1:ne - 2] + E[:, 2:ne - 1] + E[:, 3:ne]) / blk
    G = np.array([1.0, 1.0, 1.0, 1.41, 1.41])[: x.shape[1], None]
    with np.errstate(divide="ignore"):
        l = -0.691 + 10 * np.log10((G * z).sum(0))
        ok = l >= -70.0
        if not ok.any():
            return -70.0
        gr = -0.691 + 10 * np.log10((G[:, 0] * z[:, ok].mean(1)).sum()) - 10.0
        ok2 = (l > gr) & (l > -70.0)
        if not ok2.any():
            return -70.0
        return float(-0.691 + 10 * np.log10((G[:, 0] * z[:, ok2].mean(1)).sum()))


def limitar(x, techo_db=-1.5, anticipo_ms=5.0, liberacion_ms=120.0):
    """Limitador de pico con anticipación (sin saturación tanh y SIN ganancia de compensación: pedalboard.Limiter subía la sonoridad ~4 dB y se descartó).
    Ganancia = mínimo del pico en una ventana de ±anticipo, liberación exponencial y suavizado: garantiza que ningún muestreo pasa de `techo_db`."""
    from numba import njit
    from scipy.ndimage import minimum_filter1d, uniform_filter1d

    @njit(cache=True)
    def _liberar(g, alfa):
        out = np.empty_like(g)
        prev = 1.0
        for n in range(g.shape[0]):
            v = g[n]
            prev = v if v < prev + (1.0 - prev) * alfa else prev + (1.0 - prev) * alfa
            out[n] = prev
        return out

    techo = 10 ** (techo_db / 20)
    pico = np.abs(x).max(axis=1) if x.ndim == 2 else np.abs(x)
    greq = np.minimum(1.0, techo / np.maximum(pico, 1e-9)).astype(np.float64)
    la = max(2, int(anticipo_ms * 1e-3 * SR))
    gmin = minimum_filter1d(greq, size=2 * la - 1, mode="nearest")
    g = _liberar(gmin, 1.0 - np.exp(-1.0 / (liberacion_ms * 1e-3 * SR)))
    g = uniform_filter1d(g, size=la, mode="nearest")
    y = x * (g[:, None] if x.ndim == 2 else g)
    return np.clip(y, -techo, techo).astype(np.float32)


def db(x):
    return 10 ** (x / 20.0)


def pan_lr(y, p):
    """y mono → estéreo con paneo equipotencia, p ∈ [-1, 1]."""
    a = (p + 1) * np.pi / 4
    return np.stack([y * np.cos(a), y * np.sin(a)], 1).astype(np.float32)


def poner(bus, y, t, g=1.0, p=0.0):
    i = int(t * SR)
    if i >= len(bus) or i + len(y) <= 0:
        return
    j = min(len(bus), i + len(y))
    k0 = max(0, -i)
    s = pan_lr(y[k0:j - i], p) * g if y.ndim == 1 else y[k0:j - i] * g
    bus[max(i, 0):j] += s


def _env_ramp(t, pts):
    xs, ys = zip(*pts)
    return np.interp(t, xs, ys)


# =================================================================== foley propio (además de foley_v5)
def _rng(s):
    return np.random.default_rng(int(s))


def tierra(seed=1, dur=0.6):
    r, n = _rng(seed), int(dur * SR)
    t = np.arange(n) / SR
    y = F._bp(F._noise(n, r), 350, 2600) * (0.25 + 0.75 * np.abs(F._lp(F._noise(n, r), 18, 1)) * 5) * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.7
    for _ in range(5):                                                                     # granitos
        i = int(r.uniform(0, dur * 0.9) * SR)
        y[i:i + 900] += F._res(900, r.uniform(1500, 3500), 6, r) * F._env_exp(900, 0.004) * 0.6
    return F._norm(y, 0.5)


def olfateo(seed=2):
    r = _rng(seed)
    y = np.zeros(int(0.7 * SR))
    for k, t0 in enumerate((0.02, 0.26, 0.44)):
        L = int(r.uniform(0.09, 0.14) * SR)
        i = int(t0 * SR)
        b = F._bp(F._noise(L, r), 1400, 5200) * np.sin(np.pi * np.arange(L) / L) ** 1.5 * (1 - 0.2 * k)
        y[i:i + L] += b
    return F._norm(y, 0.4)


def lamer(seed=3, dur=1.4):
    r, n = _rng(seed), int(dur * SR)
    y = np.zeros(n)
    t0 = 0.05
    while t0 < dur - 0.2:
        L = int(r.uniform(0.08, 0.14) * SR)
        i = int(t0 * SR)
        f = r.uniform(380, 800)
        tt = np.arange(L) / SR
        y[i:i + L] += np.sin(2 * np.pi * (f + 900 * tt) * tt) * np.exp(-tt / 0.03) * 0.5 + F._bp(F._noise(L, r), 500, 2200) * np.exp(-tt / 0.04) * 0.4
        t0 += r.uniform(0.17, 0.30)
    return F._norm(y, 0.4)


def rascar(seed=4, dur=0.9):
    r, n = _rng(seed), int(dur * SR)
    t = np.arange(n) / SR
    y = F._bp(F._noise(n, r), 1800, 6500) * (0.5 + 0.5 * np.sin(2 * np.pi * 9 * t)) * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.6
    return F._norm(y, 0.35)


def exhalar(seed=5, dur=1.3):
    r, n = _rng(seed), int(dur * SR)
    t = np.arange(n) / SR
    y = F._bp(F._noise(n, r), 250, 1800) * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.4 + 0.25 * np.sin(2 * np.pi * (140 - 30 * t / dur) * t) * np.sin(np.pi * np.clip(t / dur, 0, 1))
    return F._norm(y, 0.35)


def scuttle(seed=6, dur=0.6):
    r, n = _rng(seed), int(dur * SR)
    y = np.zeros(n)
    t = 0.0
    while t < dur - 0.03:
        i = int(t * SR)
        y[i:i + 400] += F._res(400, r.uniform(2500, 6000), 6, r) * F._env_exp(400, 0.002) * r.uniform(0.3, 1.0)
        t += r.uniform(0.014, 0.03)
    return F._norm(y, 0.3)


def gota(seed=7):
    r = _rng(seed)
    n = int(0.25 * SR)
    t = np.arange(n) / SR
    f = r.uniform(500, 900)
    return F._norm(np.sin(2 * np.pi * (f + 2400 * t) * t) * np.exp(-t / 0.045), 0.4)


def burbujas(seed=8):
    y = np.zeros(int(1.0 * SR))
    r = _rng(seed)
    for t0 in sorted(r.uniform(0, 0.7, 4)):
        g = gota(int(r.integers(0, 99)))
        i = int(t0 * SR)
        y[i:i + len(g)] += g[:len(y) - i]
    return F._norm(y, 0.4)


def chapoteo(seed=9):
    r, n = _rng(seed), int(0.7 * SR)
    t = np.arange(n) / SR
    y = F._bp(F._noise(n, r), 200, 2600) * np.exp(-t / 0.12) * 0.8
    g = gota(seed)
    y[int(0.08 * SR):int(0.08 * SR) + len(g)] += g[:n - int(0.08 * SR)] * 0.5
    return F._norm(y, 0.5)


def trueno(seed=10, dur=3.6):
    r, n = _rng(seed), int(dur * SR)
    t = np.arange(n) / SR
    y = F._lp(F._brown(n, r), 140) * (1 - np.exp(-t / 0.4)) * np.exp(-t / 1.4) * 4 + F._lp(F._noise(n, r), 400) * np.exp(-t / 0.8) * 0.2
    return F._norm(y, 0.7)


def lluvia(dur=3.0, fuerza=0.5, seed=11):
    r, n = _rng(seed), int(dur * SR)
    y = F._bp(F._noise(n, r), 2500, 9500) * 0.5 + F._bp(F._noise(n, r), 600, 2000) * 0.18
    f = int(0.3 * SR)
    y[:f] *= np.linspace(0, 1, f)
    y[-f:] *= np.linspace(1, 0, f)
    return F._norm(y, 0.35 * fuerza + 0.1)


def pasos_lejanos(seed=12, dur=3.0):
    r, n = _rng(seed), int(dur * SR)
    y = np.zeros(n)
    t = 0.2
    while t < dur - 0.3:
        i = int(t * SR)
        L = int(0.2 * SR)
        tt = np.arange(L) / SR
        y[i:i + L] += np.sin(2 * np.pi * r.uniform(55, 85) * tt) * np.exp(-tt / 0.06) * r.uniform(0.5, 1.0)
        t += r.uniform(0.35, 0.6)
    return F._norm(F._lp(y, 220), 0.4)


def thud(seed=13):
    r, n = _rng(seed), int(0.45 * SR)
    t = np.arange(n) / SR
    return F._norm(np.sin(2 * np.pi * 85 * t) * np.exp(-t / 0.09) + F._lp(F._noise(n, r), 400) * np.exp(-t / 0.03) * 0.5, 0.8)


def grillos(dur=6.0, seed=14):
    r, n = _rng(seed), int(dur * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for f0, rate, ph in ((4300, 4.2, 0.0), (5100, 3.3, 1.7), (3800, 5.1, 0.6)):
        y += np.sin(2 * np.pi * f0 * t + 3 * np.sin(2 * np.pi * 30 * t)) * (np.sin(2 * np.pi * rate * t + ph) > 0.4) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.17 * t + ph * 3)) * 0.2
    f = int(0.5 * SR)
    y[:f] *= np.linspace(0, 1, f)
    y[-f:] *= np.linspace(1, 0, f)
    return F._norm(y, 0.25)


def viento_bed(dur, fuerza=0.35, seed=15):
    y = F.hojas(dur=dur, fuerza=fuerza, seed=seed)
    return y


def agua_bed(dur, seed=16):
    r, n = _rng(seed), int(dur * SR)
    t = np.arange(n) / SR
    y = F._bp(F._noise(n, r), 350, 1600) * (0.5 + 0.5 * F._lp(np.abs(F._noise(n, r)), 1.5, 1) * 4)
    return F._norm(y, 0.25)


def obtener(nombre, **kw):
    k = (nombre, tuple(sorted(kw.items())))
    if k not in _C:
        fn = {"hojas": F.hojas, "alas": F.alas, "pisada": F.pisada_vegetal, "masticar": F.masticar, "rama": F.rama, "campana": F.campana,
              "ladrido": F.ladrido, "boton": F.boton, "papel": F.papel_cae, "piedra": F.piedra_golpe, "rasgar": F.rasgar, "fuego": F.fuego,
              "tierra": tierra, "olfateo": olfateo, "lamer": lamer, "rascar": rascar, "exhalar": exhalar, "scuttle": scuttle, "gota": gota,
              "burbujas": burbujas, "chapoteo": chapoteo, "trueno": trueno, "lluvia": lluvia, "lejanos": pasos_lejanos, "thud": thud,
              "grillos": grillos, "animal": lambda **k: np.zeros(int(0.5 * SR), np.float32)}[nombre]
        y = np.asarray(fn(**kw), np.float32)
        _C[k] = _con_muestras(nombre, y, kw)
    return _C[k]


def _norm1(y):
    return y / (np.abs(y).max() + 1e-9)


def _suma(a, b, gb):
    n = max(len(a), len(b))
    return np.pad(a, (0, n - len(a))) + np.pad(b, (0, n - len(b))) * gb


def _con_muestras(nombre, y, kw):
    """Suma una toma real (CC0) a la síntesis propia: la síntesis da el cuerpo y el tiempo exacto, la muestra da el detalle real."""
    seed = int(kw.get("seed", 1))
    try:
        if nombre == "pisada":
            peso = kw.get("peso", 1.0)
            if peso < 0.5:                                                             # patitas de bicho: clics reales de insecto
                return _norm1(_suma(_norm1(y), B.muestra("insecto", seed, pitch=1.15), 0.7))
            cat = ("pasos_arena", "pasos_hojas", "pasos_secos", "pasos_barro")[seed % 4]
            return _norm1(_suma(_norm1(y), B.muestra(cat, seed, pitch=0.76), 1.1))
        if nombre == "hojas":
            return _norm1(_suma(_norm1(y), B.muestra("hojas", seed, dur=kw.get("dur", 1.0), pitch=0.9), 1.0))
        if nombre == "masticar":
            return _norm1(_suma(_norm1(y), B.tramo("masticar", seed, dur=len(y) / SR, pitch=0.8), 0.9))
        if nombre in ("chapoteo", "burbujas"):
            return _norm1(_suma(_norm1(y), B.muestra("chapoteo", seed, pitch=1.0 if nombre == "chapoteo" else 1.5), 0.9))
        if nombre == "tierra":
            return _norm1(_suma(_norm1(y), B.muestra("pasos_barro", seed, pitch=0.7), 0.8))
        if nombre == "scuttle":
            return _norm1(_suma(_norm1(y), B.muestra("insecto", seed, pitch=1.0), 0.8))
        if nombre == "thud":
            return _norm1(_suma(_norm1(y), B.muestra("golpe", seed, pitch=1.0, dur=0.7), 0.7))
        if nombre == "papel":
            return _norm1(_suma(_norm1(y), B.tramo("tela", seed, dur=len(y) / SR, pitch=1.0), 0.9))
        if nombre == "animal":
            return B.muestra("animal", seed, pitch=kw.get("pitch", 1.0))
    except Exception as exc:                                                            # una muestra ilegible no frena la mezcla
        print("AVISO muestra", nombre, exc, flush=True)
    return y


# =================================================================== eventos
EV_MAP = {   # evento del plano → (sonido, kwargs, dB pico, paneo máx)
    "hoja_cae": ("hojas", dict(dur=0.7, fuerza=0.3), -34, 0.7), "viento_hojas": ("hojas", dict(dur=2.2, fuerza=0.55), -33, 0.6),
    "insecto_vuelo": ("alas", dict(dur=1.2), -33, 0.8), "libelula": ("alas", dict(dur=1.5, grande=True), -32, 0.8),
    "insecto_tierra": ("pisada", dict(peso=0.2), -36, 0.7), "cucaracha": ("scuttle", dict(dur=0.6), -32, 0.7),
    "ceniza": ("hojas", dict(dur=1.4, fuerza=0.25), -37, 0.5), "diictodon_asoma": ("tierra", dict(dur=0.6), -30, 0.7),
    "manada_lejana": ("lejanos", dict(dur=3.0), -34, 0.5), "ondas_agua": ("gota", dict(), -34, 0.6), "anfibio_orilla": ("chapoteo", dict(), -31, 0.7),
    "rayo_lejano": ("trueno", dict(dur=3.6), -26, 0.4), "lluvia": ("lluvia", dict(dur=3.0, fuerza=0.4), -36, 0.3), "remolino": ("hojas", dict(dur=2.5, fuerza=0.7), -32, 0.5),
    "cinodonte_pequeno": ("animal", dict(pitch=1.5), -33, 0.7), "ramas_quiebran": ("rama", dict(), -28, 0.6), "burbujas": ("burbujas", dict(), -34, 0.5),
}
ACCION_MAP = {"olfatear": ("olfateo", dict(), -28), "beber": ("lamer", dict(dur=1.4), -29), "cavar": ("tierra", dict(dur=0.9), -28),
              "rascarse": ("rascar", dict(dur=0.9), -31), "bostezar": ("exhalar", dict(dur=1.3), -30)}


def _apoyos_motor():
    f = AQUI / "eventos_motor.json"
    return {int(k): v for k, v in json.loads(f.read_text()).items()} if f.exists() else {}


def eventos_sfx(E, planos):
    """Lista (t_abs, nombre, kwargs, dB, pan, etiqueta) con todo el foley de sincronía. Las pisadas salen de los apoyos reales de las patas del motor (eventos_motor.json)."""
    ev = []
    mot = _apoyos_motor()
    rng = np.random.default_rng(77)
    esc = {e["esc"]: e for e in E}
    for pl in planos:
        t0 = pl["t0"]
        for (te, nom) in (pl.get("evento") or []):
            if nom in EV_MAP:
                s, kw, d, pm = EV_MAP[nom]
                kw = dict(kw)
                if s in ("hojas", "pisada", "alas", "scuttle", "tierra", "chapoteo", "gota", "burbujas", "rama", "lluvia", "animal"):
                    kw["seed"] = int(rng.integers(1, 12))
                ev.append((t0 + te, s, kw, d, float(rng.uniform(-pm, pm)), "evento:" + nom))
        if pl["modo"] in ("paisaje", "intro") and not pl["tipo"].startswith("inserto"):
            a = pl.get("accion")
            ap = mot.get(planos.index(pl)) if mot else None
            if ap:
                for (tt, pata, peso) in ap:
                    ev.append((t0 + tt, "pisada", dict(seed=int(rng.integers(1, 12)), peso=float(peso)), -27 - (0 if peso >= 1.0 else 3), float(rng.uniform(-0.3, 0.3)), "motor:apoyo"))
                if a in ACCION_MAP:
                    s_, kw_, d_ = ACCION_MAP[a]
                    kw_ = dict(kw_)
                    kw_["seed"] = int(rng.integers(1, 12))
                    ev.append((t0 + 0.25, s_, kw_, d_, float(rng.uniform(-0.2, 0.2)), "accion:" + a))
                elif a == "comer":
                    ev.append((t0 + 0.2, "masticar", dict(n_bocados=max(2, int(pl["dur"] / 0.5)), seed=int(rng.integers(1, 12)), carne=True), -29, 0.0, "accion:comer"))
                continue
            if a == "caminar":
                tt = 0.25
                while tt < pl["dur"] - 0.25:
                    ev.append((t0 + tt, "pisada", dict(seed=int(rng.integers(1, 12)), peso=1.0), -27, float(rng.uniform(-0.2, 0.2)), "accion:caminar"))
                    tt += 0.62
            elif a in ("girar", "jugar", "rastrear"):                                    # pasos más cortos y animados según la acción
                paso, kw_p = {"girar": (0.46, 1.0), "jugar": (0.34, 0.7), "rastrear": (0.58, 0.9)}[a]
                tt = 0.2
                while tt < pl["dur"] - 0.2:
                    ev.append((t0 + tt + float(rng.normal(0, 0.03)), "pisada", dict(seed=int(rng.integers(1, 12)), peso=kw_p), -27, float(rng.uniform(-0.3, 0.3)), "accion:" + a))
                    tt += paso * float(rng.uniform(0.88, 1.12))
                if a == "rastrear":
                    ev.append((t0 + 0.3, "olfateo", dict(seed=int(rng.integers(1, 12))), -28, 0.0, "accion:rastrear_olfato"))
            elif a == "amasar":                                                         # pisotones blandos alternados, como un gato sobre una manta
                tt = 0.25
                while tt < pl["dur"] - 0.25:
                    ev.append((t0 + tt, "pisada", dict(seed=int(rng.integers(1, 12)), peso=0.6), -31, float(rng.uniform(-0.15, 0.15)), "accion:amasar"))
                    tt += 0.52 * float(rng.uniform(0.9, 1.1))
            elif a == "cavar_echarse":
                ev.append((t0 + 0.2, "tierra", dict(dur=0.9, seed=int(rng.integers(1, 12))), -28, 0.0, "accion:cavar"))
                ev.append((t0 + max(0.4, pl["dur"] - 0.8), "thud", dict(seed=int(rng.integers(1, 12))), -33, 0.0, "accion:echarse"))
            elif a == "comer":
                ev.append((t0 + 0.2, "masticar", dict(n_bocados=max(2, int(pl["dur"] / 0.5)), seed=int(rng.integers(1, 12)), carne=True), -29, 0.0, "accion:comer"))
            elif a in ACCION_MAP:
                s, kw, d = ACCION_MAP[a]
                kw = dict(kw)
                kw["seed"] = int(rng.integers(1, 12))
                ev.append((t0 + 0.25, s, kw, d, float(rng.uniform(-0.2, 0.2)), "accion:" + a))
    # transiciones de papel y pasos de página
    for e in E:
        if e["t0"] > 0:
            if e["esc"] in CAPITULOS:
                ev.append((e["t0"] + 0.05, "papel", dict(dur=0.9, seed=3), -22, 0.0, "pasar_pagina"))
            else:
                ev.append((e["t0"] + 0.02, "rasgar", dict(dur=0.55, seed=int(e["esc"][:2]) + 5), -26, 0.0, "papel_rasgado"))
    # intro de ráfaga: un roce de papel en cada corte y un golpe seco cada dos cortes (las cifras «golpean»)
    import intro_libro as IL
    e01 = esc["01"]
    for q, (nom, a, b) in enumerate(IL.plan(e01["lineas"], e01["dur"])):
        if a <= 0.0:
            continue
        ev.append((e01["t0"] + a, "papel", dict(dur=0.35, seed=int(a * 10) + 1), -26, float(rng.uniform(-0.3, 0.3)), "rotulo"))
        if q % 2 == 1:
            ev.append((e01["t0"] + a + 0.04, "thud", dict(seed=q + 40), -25, 0.0, "intro:golpe"))
    # globos de científicos
    for e in E:
        n = len(e["globos"])
        for q, g in enumerate(e["globos"]):
            t0 = e["dur"] * (0.30 + 0.30 * q / max(n, 1)) if e["esc"] != "34a" else e["lineas"][4]["t"] + 5.0
            ev.append((e["t0"] + t0, "papel", dict(dur=0.5, seed=q + 21), -27, 0.5 if g["quien"] != "Owen" else -0.5, "globo"))
    # gag de suscripción (sincronizado con gag_v5)
    import gag_v5 as GA
    e24 = esc["24"]
    base = e24["t0"] + GA.T_INICIO_ESC(e24)
    mapa = {"pop": ("boton", dict(seed=21), -16), "piedra": ("piedra", dict(seed=22), -13), "boton": ("boton", dict(seed=23), -10), "golpe": ("thud", dict(seed=24), -14),
            "golpe_chico": ("thud", dict(seed=25), -20), "papel": ("papel", dict(dur=0.9, seed=26), -16), "campana": ("campana", dict(dur=GA.DUR_CAMPANA), -12),
            "ladrido": ("ladrido", dict(n=1, seed=30), -12)}
    for k, (t, nom) in enumerate(GA.EVENTOS_SFX):
        s, kw, d = mapa[nom]
        kw = dict(kw)
        if nom == "ladrido":
            kw["seed"] = 30 + k
        ev.append((base + t, s, kw, d, 0.1, "gag:" + nom))
    # hotel: hojas del libro y bollos de papel
    e36 = esc["36"]
    for tt in np.arange(4.2, e36["dur"], 4.2):
        ev.append((e36["t0"] + float(tt) - 0.35, "papel", dict(dur=0.5, seed=int(tt * 7)), -31, -0.6, "hotel:pagina"))
    for tt in np.arange(3.4 * 0.78, e36["dur"], 3.4):
        ev.append((e36["t0"] + float(tt), "papel", dict(dur=0.6, seed=int(tt * 5)), -29, 0.1, "hotel:bollo"))
    ev.sort(key=lambda x: x[0])
    return ev


def chequeo_campana_ladrido(ev):
    camp = [(t, t + F.campana(dur=1.8).shape[0] / SR) for (t, s, *_r) in ev if s == "campana"]
    lad = [t for (t, s, *_r) in ev if s == "ladrido"]
    fallos = []
    for (a, b) in camp:
        for l in lad:
            if not (l >= b + 1.2 or l <= a - 1.2 - 0.3):
                fallos.append(f"campana {a:.2f}-{b:.2f} y ladrido {l:.2f}: separación < 1,2 s")
    return fallos


# =================================================================== capas
def capa_voz(E, N, max_t):
    voz = np.zeros(N, np.float32)
    faltan = []
    for e in E:
        for l in e["lineas"]:
            f = NAR / f"{l['id']}.wav"
            if not f.exists():
                faltan.append(l["id"])
                continue
            y, sr = sf.read(f, dtype="float32", always_2d=True)
            y = rs(y.mean(1), sr)
            i = int((e["t0"] + l["t"]) * SR)
            if i < N:
                voz[i:i + len(y)] += y[:N - i]
    return voz, faltan


def control_voz(voz, paso=0.05):
    """Envolvente de actividad (0..1) a baja frecuencia de muestreo, con ataque rápido y liberación lenta."""
    n = int(paso * SR)
    m = len(voz) // n
    rms = np.sqrt((voz[:m * n].reshape(m, n) ** 2).mean(1) + 1e-12)
    act = (20 * np.log10(rms) > -46).astype(np.float32)
    k = 7
    act = np.convolve(act, np.ones(k, np.float32), "same").clip(0, 1)
    out = np.zeros_like(act)
    s = 0.0
    ca, cr = np.exp(-paso / 0.10), np.exp(-paso / 0.90)
    for i, x in enumerate(act):
        s = x + (s - x) * (ca if x > s else cr)
        out[i] = s
    return np.arange(m) * paso + paso / 2, out


def grupos_tango_v13():
    """Los 5 grupos del tango v13 ya procesados como en master_tango (cadena por instrumento, panorama, nivel «tocando», sala por convolución, contraste por sección),
    a 48 kHz y en caché (WAV float) para no repetir el cálculo (≈ 2 min)."""
    CACHE_V13.mkdir(parents=True, exist_ok=True)
    if all((CACHE_V13 / f"{g}.wav").exists() for g in GRUPOS_V13):
        return {g: sf.read(CACHE_V13 / f"{g}.wav", dtype="float32", always_2d=True)[0] for g in GRUPOS_V13}
    sys.path.insert(0, str(EP / "musica"))
    import master_tango as MT  # noqa: E402
    from pedalboard import Convolution
    partes = MT.preparar_partes(str(STEMS_V13))
    n = max(len(v[0]) for v in partes.values()) + int(1.2 * MT.SR)
    env = MT.envolvente_secciones(str(STEMS_V13), n)[:, None]
    out = {}
    for g, miembros in GRUPOS_V13.items():
        seco = np.zeros((n, 2), np.float32)
        sala = np.zeros((n, 2), np.float32)
        for m in miembros:
            if m not in partes:
                continue
            y, envio, _, _ = partes[m]
            seco[:len(y)] += y
            sala[:len(y)] += y * 10 ** (envio / 20)
        conv = Pedalboard([Convolution(str(EP / "musica" / "ir_sala.wav"), mix=1.0), HighpassFilter(180), LowpassFilter(5200)])
        hum = conv(sala.T, MT.SR).T[:n] * 0.9
        y = (seco + hum) * env
        y = rs(y, MT.SR)
        sf.write(CACHE_V13 / f"{g}.wav", y, SR, subtype="FLOAT")
        out[g] = y
        print(f"  grupo {g}: {len(y) / SR:.1f} s", flush=True)
    return out


def capa_musica(E, N, voz):
    grupos = grupos_tango_v13()
    stems = {p: y * db(GANANCIA_DB[p]) for p, y in grupos.items()}
    comp = 240.0 / FORMA13["bpm"]                                              # compás de 4 tiempos
    P_ = int(round(FORMA13["compases"] * comp * SR))                            # 132 compases = periodo del bucle (alineado al compás)
    xf = min(int(1.2 * SR), min(len(y) for y in stems.values()) - P_)
    assert xf > int(0.4 * SR), "los stems no tienen cola suficiente para el bucle"
    w_ = np.linspace(0, np.pi / 2, xf, dtype=np.float32)[:, None]
    for p in list(stems):                                                      # bucle sin costura: la cola del final (sala) se funde dentro del comienzo
        s_ = stems[p]
        t_ = s_[:P_].copy()
        t_[:xf] = s_[:xf] * np.sin(w_) + s_[P_:P_ + xf] * np.cos(w_)
        stems[p] = t_
    # curvas de control por escena (nivel de instrumentos y ganancia), con rampas de 1,6 s en las uniones
    tc = np.arange(0, N / SR, 0.05)
    nivel_p = {p: np.zeros_like(tc) for p in stems}
    gdb = np.zeros_like(tc)
    for e in E:
        niv, g = MUSICA.get(e["esc"], (1, -7))
        m = (tc >= e["t0"]) & (tc < e["t0"] + e["dur"])
        for p in stems:
            nivel_p[p][m] = 1.0 if p in FORMA["niveles"][str(niv)] else 0.0
        gdb[m] = g
    k = int(1.6 / 0.05)
    ker = np.hanning(k * 2 + 1)
    ker /= ker.sum()
    for p in stems:
        nivel_p[p] = np.convolve(np.pad(nivel_p[p], k, mode="edge"), ker, "valid")
    gdb = np.convolve(np.pad(gdb, k, mode="edge"), ker, "valid")
    # voz → ducking
    tv, ev_ = control_voz(voz)
    duck = np.interp(tc, tv, ev_)
    # mezcla por bloques de 20 s
    mus = np.zeros((N, 2), np.float32)
    bloque = 20 * SR
    for b0 in range(0, N, bloque):
        b1 = min(N, b0 + bloque)
        idx = np.arange(b0, b1)
        pos = idx % P_
        seg = np.zeros((b1 - b0, 2), np.float32)
        for p, s_ in stems.items():
            g = np.interp(idx / SR, tc, nivel_p[p]).astype(np.float32)
            if g.max() < 1e-3:
                continue
            seg += s_[pos] * g[:, None]
        gg = db(np.interp(idx / SR, tc, gdb) - 14.0 * np.interp(idx / SR, tc, duck)).astype(np.float32)
        mus[b0:b1] = seg * gg[:, None]
    cad = Pedalboard([HighpassFilter(45), HighShelfFilter(3500, -2.0, 0.7), LowpassFilter(9000),                       # sala y estante de agudos ya vienen del master del tango v13
                      Compressor(threshold_db=-24, ratio=1.8, attack_ms=28, release_ms=240)])
    mus = cad(mus.T.copy(), SR).T
    return mus


def camas(E, planos, N):
    """Camas ambientales muy bajas por escena (viento / grillos / agua / lluvia / fuego), con fundidos de 1 s."""
    bus = np.zeros((N, 2), np.float32)
    por = {}
    for pl in planos:
        por.setdefault(pl["esc"], []).append(pl)
    for e in E:
        pls = por.get(e["esc"], [])
        if not pls or all(p["modo"] in ("libreta", "info") for p in pls):
            continue
        bio = max(set(p["bioma"] for p in pls), key=[p["bioma"] for p in pls].count)
        cli = max(set(p["clima"] for p in pls), key=[p["clima"] for p in pls].count)
        dur = e["dur"] + 1.0
        y = np.zeros(int(dur * SR), np.float32)
        if e["esc"] == "36":
            y += ajustar(F.fuego(dur=dur, intensidad=1.0, seed=3), len(y)) * db(-27) / 0.55
            y += ajustar(B.cama("fuego_cama", dur, seed=2), len(y)) * db(-27)
            y += ajustar(B.cama("grillos", dur, seed=4), len(y)) * db(-36)
        else:
            # Solo grabaciones reales CC0 que PANNs lee como lo que son (viento «Wind» 0,10 · grillos «Cricket» 0,85 / «Insect» 0,83 · río «Stream» 0,48).
            # Se descartaron: el viento sintético (se leía como ruido blanco/explosión), los grillos sintéticos (como sintetizador), `park_ambience_wind` (tiene aves,
            # que no existían en el Pérmico) y el agua sintética (ruido rosa).
            y += ajustar(B.cama("viento", dur, seed=int(e["t0"]) % 50), len(y)) * db(-36 if bio != "extincion" else -33)
            if bio in ("bosque", "ribera", "pantano", "ladera") and cli not in ("ceniza", "nieve", "tormenta"):
                y += ajustar(B.cama("grillos", dur, seed=int(e["t0"]) % 17 + 1), len(y)) * db(-37 if bio == "ladera" else -34)
            if bio in ("ribera", "pantano"):
                y += ajustar(B.cama("rio", dur, seed=int(e["t0"]) % 40), len(y)) * db(-35)
            if cli == "lluvia" or bio == "extincion":
                y += ajustar(B.cama("tormenta", dur, seed=int(e["t0"]) % 30), len(y)) * db(-35 if cli == "lluvia" else -37)
            if cli == "lluvia":
                y += ajustar(lluvia(dur=dur, fuerza=0.5, seed=5), len(y)) * db(-33)
            if bio == "extincion" or cli == "ceniza":
                y += F._lp(F._brown(len(y), np.random.default_rng(5)), 160) * db(-36)
        f = int(1.0 * SR)
        y[:f] *= np.linspace(0, 1, f)
        y[-f:] *= np.linspace(1, 0, f)
        poner(bus, y, e["t0"] - 0.5, g=db(AMB_EXTRA_DB))
    return bus


def capa_sfx(ev, N):
    bus = np.zeros((N, 2), np.float32)
    for (t, nombre, kw, d, p, _et) in ev:
        y = obtener(nombre, **kw)
        pico = np.abs(y).max() + 1e-9
        poner(bus, y / pico, t, g=db(d + FOLEY_EXTRA_DB), p=p)
    return bus


# =================================================================== principal
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(EP / "video" / "cache" / "v5" / "audio" / "mezcla_v13.wav"))
    ap.add_argument("--sin-voz", action="store_true")
    ap.add_argument("--max-min", type=float, default=0)
    a = ap.parse_args()
    E = TV.cargar()
    planos = json.loads((AQUI / "planos.json").read_text())
    tot = E[-1]["t0"] + E[-1]["dur"]
    if a.max_min:
        tot = min(tot, a.max_min * 60)
    N = int((tot + 1.0) * SR)
    t_ini = time.time()
    print(f"total {tot / 60:.2f} min · {len(E)} escenas", flush=True)
    voz, faltan = capa_voz(E, N, tot)
    if faltan:
        print(f"AVISO: faltan {len(faltan)} líneas de voz (se deja silencio): {faltan[:6]}…", flush=True)
    if a.sin_voz:
        voz[:] = 0
    print("voz ok", f"{time.time() - t_ini:.0f}s", flush=True)
    mus = capa_musica(E, N, voz)
    print("música ok", f"{time.time() - t_ini:.0f}s", flush=True)
    ev = eventos_sfx(E, planos)
    ev = [x for x in ev if x[0] < tot]
    fallos = chequeo_campana_ladrido(ev)
    if fallos:
        print("FALLO campana/ladrido:", fallos)
        sys.exit(1)
    (Path(a.salida).parent).mkdir(parents=True, exist_ok=True)
    (Path(a.salida).parent / "eventos_sfx.json").write_text(json.dumps([[round(t, 3), s, d, et] for (t, s, kw, d, p, et) in ev]))
    sfx = capa_sfx(ev, N)
    amb = camas(E, planos, N)
    print("foley ok", f"{time.time() - t_ini:.0f}s", len(ev), "eventos", flush=True)
    # voz: nivel −17 LUFS (medida sobre la voz sola) y un poco de aire
    meter = pyln.Meter(SR)
    v = voz
    if np.abs(v).max() > 0:
        Lv = lufs_bajo_memoria(np.stack([v, v], 1))
        v = v * db(-17.0 - Lv)
    # diagnóstico de audibilidad: música frente a voz mientras se habla y en las pausas (frames de 50 ms)
    nb = int(0.05 * SR)
    m_ = len(v) // nb
    rv = np.sqrt((v[:m_ * nb].reshape(m_, nb) ** 2).mean(1) + 1e-12)
    rm = np.sqrt((mus[:m_ * nb].mean(1).reshape(m_, nb) ** 2).mean(1) + 1e-12)
    hab = 20 * np.log10(rv) > -46
    if hab.sum() > 20 and (~hab).sum() > 20:
        print(f"audibilidad: música − voz = {20*np.log10(rm[hab].mean()/rv[hab].mean()):.1f} dB mientras habla · música en pausas = {20*np.log10(rm[~hab].mean()+1e-9):.1f} dBFS (rms)", flush=True)
    if hab.sum() > 20:                                                                   # la música se nivela sola: −16 dB bajo la voz mientras se habla
        dif = 20 * np.log10(rm[hab].mean() / rv[hab].mean())
        mus *= db(MUS_BAJO_VOZ_DB - dif)
        print(f"música nivelada: {dif:.1f} dB → {MUS_BAJO_VOZ_DB:.1f} dB bajo la voz mientras habla", flush=True)
    pk = [20 * np.log10(np.abs(c).max() + 1e-9) for c in (v, mus, sfx, amb)]
    rms_ = [20 * np.log10(np.sqrt((np.asarray(c, np.float64) ** 2).mean()) + 1e-9) for c in (v, mus, sfx, amb)]
    print(f"RMS (dBFS) de cada capa antes de la ganancia final: voz {rms_[0]:.1f} · música {rms_[1]:.1f} · foley {rms_[2]:.1f} · ambiente {rms_[3]:.1f}  (ambiente = voz {rms_[3] - rms_[0]:+.1f} dB)", flush=True)
    mezcla = mus + sfx
    del mus, sfx
    mezcla += amb
    del amb
    mezcla[:, 0] += v
    mezcla[:, 1] += v
    L = lufs_bajo_memoria(mezcla)
    print(f"sonoridad previa {L:.1f} LUFS · capas: voz {pk[0]:.1f} música {pk[1]:.1f} foley {pk[2]:.1f} ambiente {pk[3]:.1f} dBFS pico", flush=True)
    ganancia = LUFS_FINAL - L
    base = mezcla
    for it in range(4):                                  # el limitador quita algo de sonoridad: se corrige hasta quedar en −16 ± 0,15 LUFS
        mezcla = limitar(base * db(ganancia))
        L2 = lufs_bajo_memoria(mezcla)
        print(f"  pasada {it + 1}: ganancia {ganancia:+.2f} dB → {L2:.2f} LUFS · pico {20 * np.log10(np.abs(mezcla).max()):.2f} dBFS", flush=True)
        if abs(L2 - LUFS_FINAL) < 0.15:
            break
        ganancia += LUFS_FINAL - L2
    del base
    sf.write(a.salida, np.clip(mezcla, -0.99, 0.99)[: int((tot + 0.5) * SR)], SR, subtype="PCM_16")
    print(f"MEZCLA: {a.salida}  {tot / 60:.2f} min  {L2:.1f} LUFS  pico {20 * np.log10(np.abs(mezcla).max()):.1f} dBFS  ({time.time() - t_ini:.0f}s)", flush=True)


if __name__ == "__main__":
    main()
