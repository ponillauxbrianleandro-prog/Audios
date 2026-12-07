"""Efectos de sonido sintetizados por código (whoosh, impactos, clics de UI, sirena, motor, derrape, vuelco, error)."""
import numpy as np
from scipy.signal import butter, sosfilt
SR = 44100
def _f(x, fc, kind="low", o=2): return sosfilt(butter(o, np.asarray(fc) / (SR / 2), kind, output="sos"), x)
def _t(d): return np.arange(int(d * SR)) / SR
def whoosh(d=0.7, rng=None, up=True):
    rng = rng or np.random.default_rng(1); t = _t(d); n = rng.standard_normal(len(t))
    fc = np.geomspace(300, 5000, len(t)) if up else np.geomspace(5000, 300, len(t)); y = np.zeros_like(n); blocks = 24
    for i in range(blocks):
        a, b = i * len(t) // blocks, (i + 1) * len(t) // blocks; y[a:b] = _f(n[a:b], min(fc[a], 9000), "band" if False else "low")
    env = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 1.5; return y * env * 0.5
def impact(d=0.6, rng=None):
    rng = rng or np.random.default_rng(2); t = _t(d); f = 55 + 90 * np.exp(-t * 20); ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) * np.exp(-t * 7) + 0.4 * _f(rng.standard_normal(len(t)), 1800) * np.exp(-t * 18)) * 0.9
def click(f=1200, d=0.07):
    t = _t(d); return np.sin(2 * np.pi * f * t) * np.exp(-t * 60) * 0.6 + np.sin(2 * np.pi * f * 2 * t) * np.exp(-t * 90) * 0.25
def ui_pop(): 
    t = _t(0.16); return np.sin(2 * np.pi * (500 + 1400 * t / 0.16) * t) * np.exp(-t * 28) * 0.55
def buzzer(d=0.45):
    t = _t(d); y = np.sign(np.sin(2 * np.pi * 110 * t)) * 0.45 + np.sign(np.sin(2 * np.pi * 117 * t)) * 0.3
    return _f(y, 1800) * np.minimum(t * 40, 1) * np.exp(-np.maximum(t - d * 0.7, 0) * 20)
def siren(d=2.0, wail=0.7):
    t = _t(d); f = 750 + 380 * np.sin(2 * np.pi * wail * t) ; ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sign(np.sin(ph)) * 0.25 + np.sin(ph) * 0.3; return _f(y, 4200) * 0.6
def engine_idle(d=2.0, rpm=800, rng=None):
    rng = rng or np.random.default_rng(3); t = _t(d); f0 = rpm / 60 * 2; y = np.zeros(len(t))
    for h in (1, 2, 3, 4, 6): y += np.sin(2 * np.pi * f0 * h * t + rng.random() * 6) / h ** 0.8
    y *= (1 + 0.25 * np.sin(2 * np.pi * 13 * t)); return _f(y, 700) * 0.5 + _f(rng.standard_normal(len(t)), 300) * 0.08
def rev(d=1.4, rng=None):
    t = _t(d); f = 60 + 160 * (t / d) ** 1.4; ph = 2 * np.pi * np.cumsum(f) / SR; y = np.sign(np.sin(ph)) * 0.25 + np.sin(ph * 2) * 0.2
    return _f(y, 1500) * np.minimum(t * 6, 1) * np.exp(-np.maximum(t - d * 0.8, 0) * 6) * 0.7
def screech(d=0.9, rng=None):
    rng = rng or np.random.default_rng(4); t = _t(d); n = rng.standard_normal(len(t)); y = _f(n, [1800, 5200], "band", 2) * (1 + 0.5 * np.sin(2 * np.pi * 90 * t))
    return y * np.minimum(t * 10, 1) * np.exp(-np.maximum(t - d * 0.5, 0) * 5) * 0.8
def flip_thud(rng=None):
    rng = rng or np.random.default_rng(5); y = np.zeros(int(1.4 * SR)); 
    for off, a in ((0.0, 1.0), (0.18, 0.5)):
        s = impact(0.8, rng) * a; i = int(off * SR); y[i:i + len(s)] += s[: len(y) - i]
    t = _t(1.4); y += _f(rng.standard_normal(len(t)), [900, 3500], "band") * np.exp(-t * 7) * 0.35; return y
def dust(d=0.9, rng=None):
    rng = rng or np.random.default_rng(6); t = _t(d); return _f(rng.standard_normal(len(t)), 2500) * np.exp(-t * 4) * 0.25
def riser(d=1.2, rng=None):
    rng = rng or np.random.default_rng(7); t = _t(d); return _f(rng.standard_normal(len(t)), 1200, "high") * (t / d) ** 2 * 0.5
def mix_events(events, dur, rng=None):
    """events: [(t, nombre, ganancia_db)] -> pista estéreo mono de dur segundos"""
    y = np.zeros(int(dur * SR)); lib = dict(whoosh=whoosh, whoosh_dn=lambda: whoosh(0.7, None, False), impact=impact, click=click, pop=ui_pop, buzzer=buzzer, siren=siren, idle=engine_idle,
                                           rev=rev, screech=screech, flip=flip_thud, dust=dust, riser=riser)
    for t, name, db in events:
        s = lib[name]() if callable(lib[name]) else lib[name]; s = s * 10 ** (db / 20); i = int(t * SR); j = min(i + len(s), len(y))
        if 0 <= i < len(y): y[i:j] += s[: j - i]
    return y
