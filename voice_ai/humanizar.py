#!/usr/bin/env python3
"""Humaniza la prosodia de una toma de voz clonada (un solo paso PSOLA de Praat).

Problema que corrige: el TTS repite el mismo dibujo de entonación en cada frase (sube o baja siempre igual, al mismo ritmo).
Qué hace:
  1. parte la toma en tramos (por pausas y por mínimos de energía),
  2. quita la pendiente de cada tramo y le pone una pendiente nueva al azar (como la voz real: media ~0, dispersión ~2,5 st),
  3. comprime el rango de los agudos y baja la mediana al objetivo (graves se conservan),
  4. conserva la microentonación original (jitter) y varía la duración de cada tramo ±7 %.

  python3 humanizar.py ENTRADA.wav SALIDA.wav [--mediana 108] [--semilla 1]
"""
import argparse
import numpy as np, soundfile as sf, parselmouth
from parselmouth.praat import call
from scipy.ndimage import gaussian_filter1d


def contorno(snd, fl=60, fc=300):
    p = snd.to_pitch(time_step=0.01, pitch_floor=fl, pitch_ceiling=fc)
    f = p.selected_array["frequency"].copy(); t = p.xs()
    return t, f


def tramos(t, f, snd, min_s=0.9, max_s=3.0):
    """Índices de borde de tramos: silencios/sordos largos y mínimos de energía cuando el tramo supera max_s."""
    n = len(f); v = f > 0
    en = snd.to_intensity(minimum_pitch=75, time_step=0.01)
    e = np.interp(t, en.xs(), en.values[0])
    cortes = [0]
    last = 0
    i = 0
    while i < n:
        # sordo largo (>= 0.18 s) = pausa o fricativa larga
        if not v[i]:
            j = i
            while j < n and not v[j]: j += 1
            if (j - i) >= 18 and (i - last) * 0.01 >= min_s:
                cortes.append((i + j) // 2); last = cortes[-1]
            i = j
        else:
            i += 1
        if (i - last) * 0.01 > max_s:
            a, b = last + int(1.2 / 0.01), min(n - 1, last + int(max_s / 0.01))
            k = a + int(np.argmin(e[a:b])) if b > a else b
            cortes.append(k); last = k
    cortes.append(n)
    return sorted(set(cortes))


def humanizar(x, sr, mediana=108.0, semilla=1, rango=0.72, pend_sd=2.4, techo=4.5, dur_sd=0.05, desv_mediana=1.6):
    rng = np.random.default_rng(semilla)
    snd = parselmouth.Sound(x.astype(np.float64), sr)
    t, f = contorno(snd)
    v = f > 0
    if v.sum() < 20:
        return x
    st = np.full(len(f), np.nan); st[v] = 12 * np.log2(f[v] / 100.0)
    # rellena sordos con interpolación para curvas continuas
    idx = np.arange(len(f)); stc = np.interp(idx, idx[v], st[v])
    micro = stc - gaussian_filter1d(stc, 12)           # microentonación (jitter) ≈ 120 ms
    macro = gaussian_filter1d(stc, 12)
    cs = tramos(t, f, snd)
    objetivo = 12 * np.log2(mediana / 100.0)
    nueva = macro.copy()
    deriva = 0.0
    for a, b in zip(cs[:-1], cs[1:]):
        if b - a < 25: continue
        seg = macro[a:b]; vv = v[a:b]
        if vv.sum() < 15: continue
        m = np.mean(seg[vv]); n = len(seg); xs = (np.arange(n) - n / 2) / 100.0
        pend = np.polyfit(xs[vv], seg[vv], 1)[0]
        base = seg - pend * xs - m                         # sin pendiente ni media
        base = base * rango
        deriva = 0.6 * deriva + rng.normal(0, desv_mediana * 0.8)   # la altura de cada tramo deriva despacio
        npend = rng.normal(-0.3, pend_sd) / max(n / 100.0, 1.0)     # st totales de caída/subida en el tramo
        nseg = objetivo + deriva + base + npend * xs * max(n / 100.0, 1.0) / max(n / 100.0, 1.0)
        # los agudos se comprimen suavemente (tanh) sobre el centro del tramo
        c = objetivo + deriva
        ex = nseg - c
        ex = np.where(ex > 0, techo * np.tanh(ex / techo), ex)
        nueva[a:b] = c + ex
    # transiciones suaves entre tramos
    nueva = gaussian_filter1d(nueva, 8)
    final = nueva + micro * 1.0
    f_new = 100.0 * 2 ** (final / 12.0)
    # duración: factor por tramo (suavizado)
    fac = np.ones(len(f))
    for a, b in zip(cs[:-1], cs[1:]):
        fac[a:b] = 1 + rng.normal(0, dur_sd)
    fac = np.clip(gaussian_filter1d(fac, 15), 0.88, 1.12)
    man = call(snd, "To Manipulation", 0.01, 60, 300)
    pt = call("Create PitchTier", "p", 0, snd.xmax)
    for ti, fi, vi in zip(t, f_new, v):
        if vi: call(pt, "Add point", float(ti), float(fi))
    call([pt, man], "Replace pitch tier")
    dt = call("Create DurationTier", "d", 0, snd.xmax)
    for ti, fi in zip(t[::5], fac[::5]): call(dt, "Add point", float(ti), float(fi))
    call([dt, man], "Replace duration tier")
    out = call(man, "Get resynthesis (overlap-add)")
    y = out.values[0].astype(np.float32)
    return y


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("entrada"); ap.add_argument("salida")
    ap.add_argument("--mediana", type=float, default=108.0); ap.add_argument("--semilla", type=int, default=1)
    a = ap.parse_args()
    x, sr = sf.read(a.entrada); x = x if x.ndim == 1 else x.mean(1)
    sf.write(a.salida, humanizar(x.astype(np.float32), sr, a.mediana, a.semilla), sr)
