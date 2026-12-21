"""SFX y ambiente procedurales (NumPy/SciPy): deterministas por semilla, sin modelos ni derechos de terceros.

Es la línea base verificable del motor; un adaptador a modelos generativos (p. ej. Stable Audio Open Small) es opcional
y NO forma parte de lo verificado (ver engine/docs/AUDIO_MODELS_AUDIT.md).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy import signal

SR = 44100


def _t(dur: float) -> np.ndarray:
    return np.arange(int(dur * SR)) / SR


def _env(n: int, a: float = 0.005, d: float = 0.05, s: float = 0.6, r: float = 0.1) -> np.ndarray:
    """ADSR lineal; a/d/r en segundos."""
    na, nd, nr = int(a * SR), int(d * SR), int(r * SR)
    ns = max(0, n - na - nd - nr)
    e = np.concatenate([np.linspace(0, 1, max(na, 1)), np.linspace(1, s, max(nd, 1)), np.full(ns, s), np.linspace(s, 0, max(nr, 1))])
    return np.pad(e, (0, max(0, n - len(e))))[:n]


def _filt(x, kind, fc, order=4):
    sos = signal.butter(order, fc, btype=kind, fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def _norm(x, peak_db=-3.0):
    return (x / (np.abs(x).max() + 1e-12) * 10 ** (peak_db / 20)).astype(np.float32)


def _norm_lufs(x, target=-26.0, peak_limit_db=-3.0):
    """Normaliza por sonoridad (LUFS) para camas de ambiente; limita el pico para no recortar."""
    import pyloudnorm as pyln
    v = pyln.Meter(SR).integrated_loudness(x.astype(np.float64))
    y = x * 10 ** ((target - v) / 20)
    pk = np.abs(y).max()
    if pk > 10 ** (peak_limit_db / 20):
        y = y / pk * 10 ** (peak_limit_db / 20)
    return y.astype(np.float32)


def _rng(seed):
    return np.random.default_rng(seed)


# ----------------------------------------------------------------------------- SFX
def coin(seed=0):
    t = _t(0.35)
    f = np.where(t < 0.07, 988.0, 1319.0)
    x = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.5 + np.sin(2 * np.pi * np.cumsum(f * 2) / SR) * 0.25
    return _norm(x * _env(len(t), 0.002, 0.03, 0.7, 0.2))


def jump(seed=0):
    t = _t(0.28)
    f = 260 + 520 * (t / t[-1]) ** 0.7
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.3 * np.sin(4 * np.pi * np.cumsum(f) / SR)
    return _norm(x * _env(len(t), 0.004, 0.04, 0.6, 0.15))


def hit(seed=0):
    r = _rng(seed)
    t = _t(0.22)
    thump = np.sin(2 * np.pi * np.cumsum(180 * np.exp(-t * 18)) / SR) * np.exp(-t * 16)
    noise = _filt(r.standard_normal(len(t)), "bandpass", [800, 5000]) * np.exp(-t * 40)
    return _norm(thump + 0.5 * noise)


def explosion(seed=0):
    r = _rng(seed)
    t = _t(1.6)
    sweep = np.zeros_like(t)
    sos_chunks = 16
    for i in range(sos_chunks):
        a, b = i * len(t) // sos_chunks, (i + 1) * len(t) // sos_chunks
        fc = 2500 * np.exp(-3.2 * (i / sos_chunks)) + 80
        sweep[a:b] = _filt(r.standard_normal(b - a), "lowpass", min(fc, SR / 2 - 100), 2)
    boom = np.sin(2 * np.pi * np.cumsum(70 * np.exp(-t * 3)) / SR)
    x = (sweep * 0.8 + boom * 0.9) * np.exp(-t * 2.2)
    x[: int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
    return _norm(x)


def laser(seed=0):
    t = _t(0.32)
    f = 1800 * np.exp(-t * 6) + 220
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.4 * np.sign(np.sin(2 * np.pi * np.cumsum(f * 0.5) / SR))
    return _norm(x * _env(len(t), 0.002, 0.05, 0.5, 0.15))


def click(seed=0):
    r = _rng(seed)
    t = _t(0.05)
    x = _filt(r.standard_normal(len(t)), "highpass", 2500) * np.exp(-t * 160)
    return _norm(x)


def whoosh(seed=0):
    r = _rng(seed)
    t = _t(0.7)
    x = np.zeros_like(t)
    n = 24
    for i in range(n):
        a, b = i * len(t) // n, (i + 1) * len(t) // n
        fc = 300 + 5000 * np.sin(np.pi * i / n) ** 2
        x[a:b] = _filt(r.standard_normal(b - a), "bandpass", [fc * 0.7, min(fc * 1.3, SR / 2 - 100)], 2)
    return _norm(x * np.sin(np.pi * t / t[-1]) ** 1.5)


def footstep(seed=0):
    r = _rng(seed)
    t = _t(0.16)
    thud = np.sin(2 * np.pi * np.cumsum(110 * np.exp(-t * 25)) / SR) * np.exp(-t * 30)
    scuff = _filt(r.standard_normal(len(t)), "bandpass", [500, 3000]) * np.exp(-t * 45) * 0.35
    return _norm(thud + scuff)


def powerup(seed=0):
    t = _t(0.6)
    notes = np.repeat([392.0, 494.0, 587.0, 784.0], len(t) // 4 + 1)[: len(t)]
    x = np.sin(2 * np.pi * np.cumsum(notes) / SR) * 0.6 + np.sin(4 * np.pi * np.cumsum(notes) / SR) * 0.2
    return _norm(x * _env(len(t), 0.003, 0.05, 0.8, 0.15))


def error(seed=0):
    t = _t(0.3)
    x = np.sign(np.sin(2 * np.pi * 140 * t)) * 0.4 + np.sin(2 * np.pi * 105 * t) * 0.5
    return _norm(x * _env(len(t), 0.003, 0.03, 0.8, 0.1))


def ui_confirm(seed=0):
    t = _t(0.16)
    f = np.where(t < 0.07, 880.0, 1175.0)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR)
    return _norm(x * _env(len(t), 0.002, 0.02, 0.6, 0.06))


# ----------------------------------------------------------------------------- ambiente en bucle (costura con fundido cruzado)
def _loopify(x: np.ndarray, fade_s: float = 0.6) -> np.ndarray:
    n = int(fade_s * SR)
    head, tail = x[:n], x[-n:]
    w = np.linspace(0, 1, n)
    mix = head * w + tail * (1 - w)            # el final se funde hacia el principio: sin salto en la costura
    return np.concatenate([mix, x[n:-n]])


def wind_loop(seed=0, dur=8.0, loop=True):
    r = _rng(seed)
    n = int((dur + 1.2) * SR)
    base = r.standard_normal(n)
    lfo = 0.55 + 0.45 * _filt(r.standard_normal(n), "lowpass", 0.35, 2)
    lfo = (lfo - lfo.min()) / (lfo.max() - lfo.min() + 1e-9) * 0.8 + 0.2
    x = _filt(base, "bandpass", [180, 1400], 2) * lfo
    return _norm_lufs(_loopify(x) if loop else x[: int(dur * SR)], -26.0)  # loop=False: recorte seco (control negativo de las pruebas)


def rain_loop(seed=0, dur=8.0):
    r = _rng(seed)
    n = int((dur + 1.2) * SR)
    x = _filt(r.standard_normal(n), "highpass", 1800, 2) * 0.5
    drops = (r.random(n) < 0.0009).astype(float)
    x += _filt(np.convolve(drops, np.exp(-np.arange(300) / 40.0), mode="same") * r.standard_normal(n), "highpass", 3000, 2) * 1.5
    return _norm_lufs(_loopify(x), -28.0)


CATALOG = {"coin": (coin, "sfx"), "jump": (jump, "sfx"), "hit": (hit, "sfx"), "explosion": (explosion, "sfx"), "laser": (laser, "sfx"),
           "click": (click, "ui"), "whoosh": (whoosh, "sfx"), "footstep": (footstep, "sfx"), "powerup": (powerup, "sfx"),
           "error": (error, "sfx"), "ui_confirm": (ui_confirm, "ui"), "wind_loop": (wind_loop, "ambient"), "rain_loop": (rain_loop, "ambient")}


def write_wav(x: np.ndarray, path, sr: int = SR) -> Path:
    import soundfile as sf
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), x, sr, subtype="PCM_16")
    return Path(path)


def render(name: str, out, seed: int = 0) -> tuple[Path, str]:
    fn, cat = CATALOG[name]
    return write_wav(fn(seed), out), cat
