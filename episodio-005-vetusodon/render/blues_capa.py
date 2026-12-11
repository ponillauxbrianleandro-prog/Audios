"""Capa de música «blues» para la mezcla del documental (ronda 5): reemplaza al tango v13.

Pistas generadas con ACE-Step 1.5 (musica/blues_r5/gen/final/*.wav, 48 kHz, ya masterizadas a −20 LUFS):
  calma (A)  niveles 0      — escena tranquila / reposo
  paseo (B)  niveles 1 y 2  — mundo, exploración, peligro leve
  tenso (C)  nivel 3        — fin del mundo / clímax
Cada escena elige pista por su nivel de tensión (tabla MUSICA de mezcla_v14). Cada pista sigue «donde iba» (posición acumulada solo mientras suena), con cambios
de pista fundidos en 3 s y bucle de la propia pista con fundido de 4 s. Se agrega ducking bajo la voz y una muesca de 3 dB a 1–4 kHz mientras se habla.
"""
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from pedalboard import Pedalboard, HighpassFilter, LowpassFilter
from scipy import signal

EP = Path(__file__).resolve().parent.parent
DIR = EP / "musica" / "blues_r5" / "gen" / "final"
SR = 48000
PISTA_DE_NIVEL = {0: "calma", 1: "paseo", 2: "paseo", 3: "tenso"}
ARCHIVO = {"calma": "blues_A.wav", "paseo": "blues_B.wav", "tenso": "blues_C2.wav"}


def db(x):
    return 10 ** (np.asarray(x, np.float64) / 20)


def _pista_en_bucle(nombre, xf_s=4.0):
    y, sr = sf.read(DIR / ARCHIVO[nombre], dtype="float32", always_2d=True)
    assert sr == SR, (nombre, sr)
    xf = int(xf_s * SR)
    P = len(y) - xf
    t = y[:P].copy()
    w = np.linspace(0, np.pi / 2, xf, dtype=np.float32)[:, None]
    t[:xf] = y[:xf] * np.sin(w) + y[P:P + xf] * np.cos(w)         # la cola se funde dentro del comienzo: el bucle no tiene costura
    return t, P


def _suavizar(x, k):
    ker = np.hanning(2 * k + 1)
    ker /= ker.sum()
    return np.convolve(np.pad(x, k, mode="edge"), ker, "valid")


def capa_musica(E, N, voz, MUSICA, control_voz, nivel_ref=1):
    pistas = {n: _pista_en_bucle(n) for n in ARCHIVO if (DIR / ARCHIVO[n]).exists()}
    if not pistas:
        raise FileNotFoundError(f"no hay pistas de blues en {DIR}")
    # si falta alguna pista, se usa la más cercana disponible
    orden = ["calma", "paseo", "tenso"]
    def real(n):
        if n in pistas:
            return n
        return min(pistas, key=lambda q: abs(orden.index(q) - orden.index(n)))
    paso = 0.05
    tc = np.arange(0, N / SR, paso)
    ind = {n: np.zeros_like(tc) for n in pistas}
    gdb = np.zeros_like(tc)
    for e in E:
        niv, g = MUSICA.get(e["esc"], (nivel_ref, -7))
        m = (tc >= e["t0"]) & (tc < e["t0"] + e["dur"])
        ind[real(PISTA_DE_NIVEL[niv])][m] = 1.0
        gdb[m] = g
    # fuera de escenas (relleno): la pista que sonó antes; se deja a 0 (silencio) y los cuadros sin escena no existen
    k = int(3.0 / paso)
    suave = {n: _suavizar(v, k) for n, v in ind.items()}
    gdb = _suavizar(gdb, int(1.6 / paso))
    # posición de lectura: tiempo acumulado mientras la pista suena (indicador SIN suavizar), así cada pista continúa donde se quedó
    pos = {n: np.concatenate([[0], np.cumsum(ind[n][:-1] * paso)]) * SR for n in pistas}
    tv, ev_ = control_voz(voz)
    duck = np.interp(tc, tv, ev_)
    mus = np.zeros((N, 2), np.float32)
    bloque = 20 * SR
    for b0 in range(0, N, bloque):
        b1 = min(N, b0 + bloque)
        idx = np.arange(b0, b1)
        ts = idx / SR
        seg = np.zeros((b1 - b0, 2), np.float32)
        for n, (t_, P) in pistas.items():
            g = np.interp(ts, tc, suave[n]).astype(np.float32)
            if g.max() < 1e-3:
                continue
            p = (np.interp(ts, tc, pos[n]).astype(np.int64)) % P
            seg += t_[p] * np.sqrt(np.clip(g, 0, 1))[:, None]       # fundido de potencia igual: la suma de los indicadores suavizados es 1
        gg = db(np.interp(ts, tc, gdb) - 12.0 * np.interp(ts, tc, duck)).astype(np.float32)
        mus[b0:b1] = seg * gg[:, None]
    # muesca de 3 dB a 1–4 kHz solo mientras se habla (la voz queda al frente en la banda de celular)
    sos = signal.butter(2, [1000, 4000], "bandpass", fs=SR, output="sos")
    banda = signal.sosfilt(sos, mus, axis=0).astype(np.float32)
    kd = np.interp(np.arange(N) / SR, tc, duck).astype(np.float32)
    mus = mus - banda * (1 - db(-3.0)) * kd[:, None]
    mus = Pedalboard([HighpassFilter(40), LowpassFilter(9000)])(mus.T.copy(), SR).T
    return mus
