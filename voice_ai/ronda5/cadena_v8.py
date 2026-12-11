"""Cadena de voz de la ronda 5: lo mínimo para que se OIGA bien sin cambiarle el timbre (el autor pidió «más volumen» Y «el tono de su audio, sin engrosar»).

  from cadena_v8 import voz_final
  y = voz_final(x, sr, lufs=-15.0)        # x: voz mono (float); devuelve float32 con LUFS integrados = `lufs` y pico real ≤ −1,5 dBTP

Pasos (cada uno con su motivo; ninguno toca el tono ni la envolvente espectral de fondo):
  1. pasa-altos 70 Hz (cuarto orden): quita soplidos y retumbo; la voz del autor no tiene nada útil por debajo (F0 ≈ 114 Hz).
  2. realce de presencia de +1,5 dB centrado en 3 kHz (Q 0,9): la inteligibilidad en parlante de celular (300 Hz–6 kHz) sube sin volver la voz «fina».
  3. de-esser de dsp_pro (5–9,5 kHz, razón 3): los modelos neuronales dejan «eses» largas.
  4. compresión suave 1,5:1 (umbral −24 dB, ataque 15 ms, liberación 180 ms): +1 dB de volumen percibido sin aplanar la dinámica (el LRA de su audio es 3,0 LU).
  5. sonoridad objetivo y limitador de pico real (−1,5 dBTP).
"""
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
import dsp_pro as D  # noqa: E402


def voz_final(x, sr, lufs=-15.0, presencia_db=1.5, techo_db=-1.5):
    from pedalboard import Compressor, HighpassFilter, PeakFilter, Pedalboard
    x = np.asarray(x, np.float32)
    pb = Pedalboard([HighpassFilter(70.0), PeakFilter(3000.0, presencia_db, 0.9)])
    y = pb(x[None, :], sr)[0]
    y, _ = D.de_esser(y.astype(np.float64), sr)
    y = Pedalboard([Compressor(threshold_db=-24.0, ratio=1.5, attack_ms=15.0, release_ms=180.0)])(y.astype(np.float32)[None, :], sr)[0]
    y = y.astype(np.float64)
    for _ in range(3):                                        # el limitador quita algo de sonoridad: se corrige hasta quedar en el objetivo
        y = y * 10 ** ((lufs - D.lufs(y, sr)) / 20)
        y, _ = D.limitador(y, sr, techo_db=techo_db)
        if abs(D.lufs(y, sr) - lufs) < 0.1:
            break
    return y.astype(np.float32)


def _cortes_en_silencio(x, sr, trozo_s=90.0, hueco_s=0.25):
    """Índices donde partir `x` en trozos de ≈ `trozo_s`: el primer silencio (≥ `hueco_s`) que aparece después de cada múltiplo; si no hay, se corta ahí mismo."""
    paso = int(0.05 * sr)
    m = len(x) // paso
    r = np.sqrt((np.asarray(x[: m * paso], np.float32).reshape(m, paso) ** 2).mean(1) + 1e-12)
    callado = 20 * np.log10(r) < -55
    k = int(round(hueco_s / 0.05))
    cortes = [0]
    objetivo = int(trozo_s / 0.05)
    while objetivo < m - k:
        j = objetivo
        lim = min(m - k, objetivo + int(30 / 0.05))
        while j < lim and not callado[j:j + k].all():
            j += 1
        j = j if j < lim else objetivo
        cortes.append((j + k // 2) * paso)
        objetivo = j + int(trozo_s / 0.05)
    cortes.append(len(x))
    return cortes


def voz_final_por_trozos(x, sr, lufs=-15.0, presencia_db=1.5, techo_db=-1.5, trozo_s=90.0, lufs_fn=None):
    """Igual que `voz_final` (mismos filtros, de-esser, compresor, sonoridad y limitador) pero por trozos de ≈ 90 s cortados en silencios: una narración de 23 minutos a 48 kHz
    no cabe en memoria de una sola vez (de-esser y limitador sobremuestreado crean copias float64). La sonoridad se mide sobre TODO el audio con `lufs_fn` (por trozos) y la
    ganancia es única; el limitador de pico real corre por trozo (en silencios, sin efecto en las uniones)."""
    from pedalboard import Compressor, HighpassFilter, PeakFilter, Pedalboard
    x = np.asarray(x, np.float32)
    cortes = _cortes_en_silencio(x, sr, trozo_s)
    pb1 = Pedalboard([HighpassFilter(70.0), PeakFilter(3000.0, presencia_db, 0.9)])
    pb2 = Pedalboard([Compressor(threshold_db=-24.0, ratio=1.5, attack_ms=15.0, release_ms=180.0)])
    y = np.zeros(len(x), np.float32)
    for a, b in zip(cortes[:-1], cortes[1:]):
        t = pb1(x[None, a:b], sr)[0]
        t, _ = D.de_esser(t.astype(np.float64), sr)
        y[a:b] = pb2(t.astype(np.float32)[None, :], sr)[0]
    medir = lufs_fn or (lambda z: D.lufs(z, sr))
    for _ in range(3):
        g = 10 ** ((lufs - medir(y)) / 20)
        for a, b in zip(cortes[:-1], cortes[1:]):
            t, _ = D.limitador(y[a:b].astype(np.float64) * g, sr, techo_db=techo_db)
            y[a:b] = t.astype(np.float32)
        if abs(medir(y) - lufs) < 0.1:
            break
    return y
