#!/usr/bin/env python3
"""Foley v5 — efectos naturales SINTETIZADOS desde cero (originales: no hay licencias que acreditar).

Se modelan por su física, no por filtros genéricos:
  fuego        rumor grave + crepitar de impulsos con resonancias de madera (decaimientos de 3–30 ms) + siseo de brasas
  masticar     «chop» húmedo: ráfagas de ruido banda 250–1400 Hz moduladas al ritmo de la mandíbula + golpecito grave
  fruta        mordida crujiente: impulsos agudos muy cortos + jugo (ruido húmedo) + trago
  rama         chasquido de madera: clic + resonancias 500–2200 Hz con caída rápida + astillas
  pisada vegetal  crujido de hojas/tallos: microimpulsos filtrados 900–4500 Hz bajo una envolvente de peso + golpe sordo
  hojas        susurro de viento: ruido 2–7 kHz con modulación lenta (ráfagas)
  alas         zumbido de insecto: portadora 190–260 Hz con AM rápida y aire
  campana      parciales inarmónicos (1; 2,0; 2,76; 5,40; 8,93) con decaimiento largo
  ladrido      pulso glótico 380–520 Hz con formantes y caída de tono (cachorro/perro chico)
  boton        clic + «pop» elástico · papel · piedra · rasgar

Todas devuelven float32 mono a SR=48000, pico ≈ 0,9. `python3 foley_v5.py muestra.wav` genera una tira de muestra.
"""
import sys

import numpy as np
from scipy import signal

SR = 48000
RNG = np.random.default_rng(2025)


def _bp(x, a, b, o=2):
    sos = signal.butter(o, [a, b], btype="band", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def _lp(x, fc, o=2):
    return signal.sosfilt(signal.butter(o, fc, btype="low", fs=SR, output="sos"), x)


def _hp(x, fc, o=2):
    return signal.sosfilt(signal.butter(o, fc, btype="high", fs=SR, output="sos"), x)


def _noise(n, rng=None):
    return (rng or RNG).normal(0, 1, n)


def _brown(n, rng=None):
    x = np.cumsum(_noise(n, rng))
    x -= signal.sosfilt(signal.butter(1, 20, btype="low", fs=SR, output="sos"), x)
    return x / (np.abs(x).max() + 1e-9)


def _norm(x, pico=0.9):
    x = np.asarray(x, np.float64)
    return (x / (np.abs(x).max() + 1e-9) * pico).astype(np.float32)


def _env_exp(n, tau):
    return np.exp(-np.arange(n) / (tau * SR))


def _res(n, f, q, rng=None):
    """Impulso filtrado por un resonador de frecuencia f y calidad q (sonido de madera/hueso)."""
    imp = np.zeros(n)
    imp[0] = 1.0
    w = 2 * np.pi * f / SR
    r = np.exp(-np.pi * f / q / SR)
    b, a = [1 - r], [1, -2 * r * np.cos(w), r * r]
    return signal.lfilter(b, a, imp)


# ------------------------------------------------------------------ fuego
def fuego(dur=8.0, intensidad=1.0, seed=1, lazo=True):
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    rumor = _lp(_brown(n, rng), 220) * 0.55
    rumor *= 0.75 + 0.25 * _lp(_noise(n, rng), 3.0, 1) / 0.5
    llama = _bp(_noise(n, rng), 90, 420) * 0.30 * (0.6 + 0.4 * np.abs(_lp(_noise(n, rng), 1.2, 1)) * 3)
    sis = _bp(_noise(n, rng), 3500, 9500) * 0.025
    crep = np.zeros(n)
    t = 0.0
    while t < dur - 0.2:
        t += rng.exponential(0.10 / max(intensidad, 0.2))
        i = int(t * SR)
        if i + 6000 >= n:
            break
        f = rng.uniform(900, 4800)
        a = rng.uniform(0.15, 1.0) ** 2 * (0.35 if rng.random() < 0.82 else 1.0)
        L = int(rng.uniform(0.003, 0.03) * SR)
        crep[i:i + 2000] += a * _res(2000, f, rng.uniform(4, 14)) * _env_exp(2000, L / SR) * 4
        if rng.random() < 0.10:                                                    # pequeños estallidos con eco de madera
            g = rng.uniform(300, 700)
            crep[i:i + 6000] += a * 0.8 * _res(6000, g, 6) * _env_exp(6000, 0.02) * 6
    y = rumor + llama + sis + crep * 0.55
    y = _hp(y, 45)
    if lazo:                                                                        # cierre sin clic: se funde el final con el comienzo
        f = int(0.4 * SR)
        y[:f] = y[:f] * np.linspace(0, 1, f) + y[-f:] * np.linspace(1, 0, f)
        y = y[:-f]
    return _norm(y, 0.55)


# ------------------------------------------------------------------ comer
def masticar(n_bocados=5, ritmo=2.1, seed=3, carne=True):
    rng = np.random.default_rng(seed)
    dur = n_bocados / ritmo + 0.4
    n = int(dur * SR)
    y = np.zeros(n)
    for k in range(n_bocados):
        t0 = 0.12 + k / ritmo + rng.normal(0, 0.03)
        i = int(t0 * SR)
        L = int(0.22 * SR)
        if i + L >= n:
            break
        tt = np.arange(L) / SR
        env = np.sin(np.pi * np.clip(tt / 0.20, 0, 1)) ** 1.5
        chop = _bp(_noise(L, rng), 250, 1400) * env * (1.0 + 0.6 * np.sin(2 * np.pi * rng.uniform(18, 30) * tt))
        wet = _bp(_noise(L, rng), 1200, 3400) * env * 0.35 * (rng.random(L) > 0.55)            # chasquidos de saliva
        thump = _lp(_noise(L, rng), 140) * _env_exp(L, 0.04) * 1.8                               # cierre de mandíbula
        y[i:i + L] += (chop * 0.75 + wet + thump) * (0.7 + 0.3 * rng.random())
        if not carne:
            y[i:i + L] += _hp(_noise(L, rng), 2500) * _env_exp(L, 0.012) * 0.5
    return _norm(y, 0.7)


def fruta(seed=4, mordidas=2):
    rng = np.random.default_rng(seed)
    n = int((0.45 * mordidas + 0.4) * SR)
    y = np.zeros(n)
    for k in range(mordidas):
        i = int((0.08 + 0.55 * k) * SR)
        L = int(0.30 * SR)
        crack = np.zeros(L)
        for _ in range(rng.integers(9, 16)):
            j = int(rng.exponential(0.035) * SR)
            if j + 400 < L:
                crack[j:j + 400] += rng.uniform(0.3, 1.0) * _res(400, rng.uniform(2200, 6500), 5) * _env_exp(400, 0.003) * 10
        jugo = _bp(_noise(L, rng), 600, 2600) * np.sin(np.pi * np.clip(np.arange(L) / L * 1.4, 0, 1)) * 0.22
        y[i:i + L] += crack + jugo
    j = int(0.6 * mordidas * SR)
    if j + 9000 < n:                                                                          # trago
        t = np.arange(9000) / SR
        y[j:j + 9000] += _lp(_noise(9000, rng), 500) * np.sin(np.pi * t / 0.19) ** 2 * 0.25
    return _norm(y, 0.7)


# ------------------------------------------------------------------ plantas y ramas
def rama(seed=5, grosor=1.0):
    rng = np.random.default_rng(seed)
    n = int(0.9 * SR)
    y = np.zeros(n)
    y[:60] += rng.normal(0, 1, 60) * 2.5
    for f, a in ((rng.uniform(480, 720) / grosor, 1.0), (rng.uniform(1100, 1500) / grosor, 0.7), (rng.uniform(1900, 2600), 0.4)):
        y += a * _res(n, f, rng.uniform(6, 14)) * _env_exp(n, 0.045 / np.sqrt(grosor)) * 14
    for _ in range(rng.integers(2, 5)):                                                        # astillas que siguen al corte
        j = int(rng.uniform(0.01, 0.16) * SR)
        y[j:j + 1200] += rng.uniform(0.2, 0.5) * _res(1200, rng.uniform(1800, 4200), 6) * _env_exp(1200, 0.004) * 8
    return _norm(y, 0.9)


def pisada_vegetal(seed=6, peso=1.0, humeda=0.0):
    rng = np.random.default_rng(seed)
    L = int((0.34 + 0.12 * peso) * SR)
    tt = np.arange(L) / SR
    env = (1 - np.exp(-tt / 0.012)) * np.exp(-tt / (0.10 + 0.05 * peso))
    g = np.zeros(L)
    for _ in range(int(40 * peso)):                                                            # microcrujidos de tallos y hojas
        j = int(rng.exponential(0.07) * SR)
        if j + 300 < L:
            g[j:j + 300] += rng.uniform(0.2, 1.0) * _res(300, rng.uniform(1200, 5200), 4) * _env_exp(300, 0.0025) * 7
    crunch = (_bp(_noise(L, rng), 900, 4800) * 0.45 + g * 0.8) * env
    thud = _lp(_noise(L, rng), 120) * np.exp(-tt / 0.05) * 2.0 * peso
    return _norm(crunch * (1 - 0.3 * humeda) + thud, 0.8)


def hojas(dur=4.0, fuerza=0.6, seed=7):
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    rafaga = np.clip(_lp(_noise(n, rng), 0.9, 1) * 1.6 + 0.35, 0, 1) ** 1.6
    y = _bp(_noise(n, rng), 1800, 7500) * rafaga * fuerza
    y += _bp(_noise(n, rng), 400, 1200) * rafaga * fuerza * 0.4
    f = int(0.3 * SR)
    y[:f] *= np.linspace(0, 1, f)
    y[-f:] *= np.linspace(1, 0, f)
    return _norm(y, 0.45)


def alas(dur=1.5, grande=False, seed=8):
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    f0 = (95 if grande else 215) * (1 + 0.04 * np.sin(2 * np.pi * 1.7 * t) + 0.02 * _lp(_noise(n, rng), 6, 1) * 3)
    fase = 2 * np.pi * np.cumsum(f0) / SR
    y = (np.sin(fase) + 0.5 * np.sin(2 * fase) + 0.25 * np.sin(3 * fase)) * (0.55 + 0.45 * np.sin(2 * np.pi * (28 if not grande else 55) * t))
    y += _bp(_noise(n, rng), 1500, 5500) * 0.10
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.7
    return _norm(y * env, 0.4)


# ------------------------------------------------------------------ campana, ladrido, botón
def campana(dur=1.8, base=1480.0, seed=9):
    n = int(dur * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for r, a, tau in ((1.0, 1.0, 0.95), (2.0, 0.6, 0.65), (2.76, 0.55, 0.50), (5.40, 0.30, 0.28), (8.93, 0.18, 0.15)):
        y += a * np.sin(2 * np.pi * base * r * t + RNG.uniform(0, 6.28)) * np.exp(-t / tau)
    y *= (1 - np.exp(-t / 0.0015))
    y += _hp(_noise(n, np.random.default_rng(seed)), 3000) * np.exp(-t / 0.006) * 0.35                  # golpe del badajo
    f = int(0.05 * SR)
    y[-f:] *= np.linspace(1, 0, f)
    return _norm(y, 0.8)


def _ladrido_uno(L, f0, seed):
    rng = np.random.default_rng(seed)
    t = np.arange(L) / SR
    f = f0 * (1.25 - 0.55 * np.clip(t / (L / SR), 0, 1)) * (1 + 0.015 * _lp(_noise(L, rng), 40, 1) * 8)
    fase = 2 * np.pi * np.cumsum(f) / SR
    glot = np.zeros(L)
    for h in range(1, 40):
        glot += np.sin(h * fase) / h ** 1.1
    y = 0
    for (fc, bw, g) in ((700, 160, 1.0), (1250, 220, 0.75), (2600, 400, 0.25)):
        y = y + g * _bp(glot, fc - bw, fc + bw, 2)
    y = y + _bp(_noise(L, rng), 800, 2500) * 0.25 * np.exp(-t / 0.05)
    env = (1 - np.exp(-t / 0.006)) * np.exp(-t / 0.085)
    return y * env


def ladrido(n=2, f0=430.0, seed=10):
    """Ladrido de perro chico: `n` «guau» separados 0,29 s."""
    L = int(0.22 * SR)
    total = int((0.29 * (n - 1) + 0.30) * SR)
    y = np.zeros(total)
    for k in range(n):
        i = int(0.29 * k * SR)
        y[i:i + L] += _ladrido_uno(L, f0 * (1 + 0.04 * k), seed + k)
    return _norm(y, 0.85)


def boton(seed=11):
    rng = np.random.default_rng(seed)
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    clic = _hp(_noise(n, rng), 1500) * np.exp(-t / 0.004) * 0.9
    tono = np.sin(2 * np.pi * (880 - 1500 * np.clip(t, 0, 0.06)) * t) * np.exp(-t / 0.05) * 0.5
    golpe = _lp(_noise(n, rng), 300) * np.exp(-t / 0.02) * 0.8
    return _norm(clic + tono + golpe, 0.8)


def papel_cae(seed=12, dur=0.8):
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    y = _bp(_noise(n, rng), 1500, 6500) * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2 * (0.3 + 0.7 * _lp(np.abs(_noise(n, rng)), 12, 1) * 4)
    y[int(0.62 * dur * SR):] *= 0.35
    return _norm(y, 0.35)


def piedra_golpe(seed=13):
    rng = np.random.default_rng(seed)
    n = int(0.5 * SR)
    y = _res(n, rng.uniform(380, 520), 9) * _env_exp(n, 0.07) * 6 + _hp(_noise(n, rng), 1200) * _env_exp(n, 0.005) * 0.6
    return _norm(y, 0.75)


def rasgar(dur=0.7, seed=14):
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    imp = (rng.random(n) > 0.985) * rng.uniform(0.3, 1.0, n)
    y = _bp(imp + _noise(n, rng) * 0.1, 1800, 7000) * (0.4 + 0.6 * np.abs(_lp(_noise(n, rng), 25, 1)) * 5) * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.5
    return _norm(y, 0.5)


def tira(ruta):
    """Una tira de muestra: cada efecto con 0,5 s de silencio entre uno y otro."""
    import soundfile as sf
    items = [fuego(5, lazo=False), masticar(6, carne=True), fruta(), rama(), pisada_vegetal(), pisada_vegetal(seed=7, peso=1.4), hojas(3), alas(1.4), alas(1.4, grande=True),
             campana(), ladrido(), boton(), papel_cae(), piedra_golpe(), rasgar()]
    gap = np.zeros(int(0.5 * SR), np.float32)
    sf.write(ruta, np.concatenate([np.concatenate([x, gap]) for x in items]), SR)


if __name__ == "__main__":
    tira(sys.argv[1] if len(sys.argv) > 1 else "foley_muestra.wav")
    print("ok")
