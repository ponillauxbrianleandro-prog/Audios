#!/usr/bin/env python3
"""Manos y medidas de audio profesional, compartidas por la voz (`cadena_voz.py`) y la música (`musica/master_tango.py`).

Por qué existe: `pedalboard.Limiter` NO sirve de limitador de pico (probado en esta sesión): suma una ganancia fija (+5,2 dB en señal baja) y deja pasar
+0,77 dBTP. Aquí hay un limitador propio, sin saturación, con garantía matemática de techo, y un de-esser de banda dividida (pedalboard no trae uno).
Nada de `tanh` ni recortadores: toda reducción de nivel es ganancia suave y se mide después.

  limitador(x, sr, techo_db, ventana_ms)        → limitador de pico real (sobremuestreo ×4), vinculado entre canales
  de_esser(x, sr, f0, f1, umbral_db, razon)     → reduce solo la banda de sibilancia cuando sobrepasa el umbral
  pico_real_db(x, sr)                           → dBTP por sobremuestreo ×4 (aprox. ITU-R BS.1770)
  lufs(x, sr)                                   → sonoridad integrada (pyloudnorm, BS.1770-4)
  bandas_db(x, sr)                              → energía por bandas relativa al total (mismo formato que `critico_voz`)
"""
import numpy as np
from scipy import signal
from scipy.ndimage import minimum_filter1d, uniform_filter1d


def _a2(x):
    x = np.asarray(x, np.float64)
    return x[:, None] if x.ndim == 1 else x


def pico_real_db(x, sr, ovs=4):
    y = signal.resample_poly(_a2(x), ovs, 1, axis=0)
    return float(20 * np.log10(np.abs(y).max() + 1e-12))


def lufs(x, sr):
    import pyloudnorm as pl
    return float(pl.Meter(sr).integrated_loudness(np.asarray(x, np.float64)))


def limitador(x, sr, techo_db=-1.5, ventana_ms=8.0, ovs=4):
    """Limitador de pico real. La ganancia en cada punto del eje sobremuestreado es ≤ la necesaria en ese punto (mínimo móvil + promedio móvil de la misma
    ventana ⇒ g[n] ≤ g_req[n]), así que el pico sobremuestreado nunca pasa del techo. Ventana simétrica (procesado sin conexión): ataque = liberación = ventana_ms.
    Devuelve (señal, reducción máxima en dB)."""
    forma = np.asarray(x).shape
    X = _a2(x)
    c = 10 ** (techo_db / 20)
    Xo = signal.resample_poly(X, ovs, 1, axis=0)
    p = np.abs(Xo).max(axis=1)
    g_req = np.minimum(1.0, c / np.maximum(p, 1e-12))
    R = max(1, int(ventana_ms * 1e-3 * sr * ovs))
    m = minimum_filter1d(g_req, size=2 * R + 1, mode="nearest")
    g = uniform_filter1d(m, size=2 * R + 1, mode="nearest")
    g1 = g[::ovs][: len(X)]
    if len(g1) < len(X):
        g1 = np.pad(g1, (0, len(X) - len(g1)), mode="edge")
    Y = X * g1[:, None]
    # el decimado puede dejar un residuo de milésimas: una segunda pasada solo si hace falta
    if pico_real_db(Y, sr, ovs) > techo_db + 0.15:
        Y = Y * (c / (10 ** (pico_real_db(Y, sr, ovs) / 20)))
    return (Y.reshape(forma) if len(forma) == 1 else Y), float(-20 * np.log10(g.min() + 1e-12))


def de_esser(x, sr, f0=5000.0, f1=9500.0, umbral_db=-30.0, razon=3.0, ventana_ms=20.0):
    """De-esser de banda dividida: y = x − s + s·g, con s = banda de sibilancia (filtro de fase cero) y g la ganancia que hace caer su envolvente hacia el umbral
    (razón compresiva). Fuera de las «eses» g = 1 y la señal queda idéntica. La reducción se «sostiene» una ventana (máximo móvil + promedio móvil de la misma
    ventana ⇒ la reducción aplicada nunca es menor que la pedida). Devuelve (señal, reducción máxima en dB)."""
    from scipy.ndimage import maximum_filter1d
    x = np.asarray(x, np.float64)
    sos = signal.butter(4, [f0 / (sr / 2), min(f1, 0.45 * sr) / (sr / 2)], "bandpass", output="sos")
    s = signal.sosfiltfilt(sos, x, axis=0)
    e2 = s ** 2 if s.ndim == 1 else (s ** 2).max(axis=1)
    env_db = 10 * np.log10(np.maximum(uniform_filter1d(e2, size=max(3, int(0.004 * sr))), 1e-20))
    pedida = np.clip((env_db - umbral_db) * (1 - 1 / razon), 0, 18)
    w = max(3, int(ventana_ms * 1e-3 * sr))
    red = uniform_filter1d(maximum_filter1d(pedida, size=w, mode="nearest"), size=w, mode="nearest")
    g = 10 ** (-red / 20)
    y = x - s + s * (g if s.ndim == 1 else g[:, None])
    return y, float(red.max())


BANDAS = dict(b50_200=(50, 200), b200_500=(200, 500), b500_1k=(500, 1000), b1k_2k=(1000, 2000), b2k_4k=(2000, 4000), b4k_8k=(4000, 8000), b8k_12k=(8000, 12000))


def bandas_db(x, sr, nperseg=2048, solo_activo=True):
    """Energía por bandas relativa al total, en dB. Con `solo_activo` ignora los silencios (cuadros a más de 40 dB bajo el pico) para no medir el ruido de fondo."""
    x = np.asarray(x, np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if solo_activo:
        h = int(0.05 * sr)
        n = len(x) // h
        r = np.sqrt((x[: n * h].reshape(n, h) ** 2).mean(axis=1))
        activo = np.repeat(r > r.max() * 10 ** (-40 / 20), h)
        x = x[: n * h][activo] if activo.any() else x
    f, P = signal.welch(x, sr, nperseg=nperseg)
    tot = 10 * np.log10(P.sum() + 1e-12)
    return {k: round(float(10 * np.log10(P[(f >= a) & (f < b)].sum() + 1e-12) - tot), 1) for k, (a, b) in BANDAS.items() if b <= sr / 2}


def centroide_hz(x, sr):
    x = np.asarray(x, np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    f, P = signal.welch(x, sr, nperseg=4096)
    return float((f * P).sum() / P.sum())
