#!/usr/bin/env python3
"""Sintetizador PROPIO de bandoneón/acordeón: lengüetas libres + fuelle + cajón (sin SoundFont, sin muestras).

Modelo (simplificado pero con los rasgos que distinguen a un bandoneón de un «acordeón de juguete»):
  · cada nota = 3 lengüetas: dos al unísono desafinadas ±5-7 cents (batido lento, «calor») y una a la octava (−9 dB), con fases al azar
  · cada lengüeta = suma de armónicos con pendiente k^-0,9 que se abre con la presión del fuelle (más presión → más brillo: filtro con fc(t) = f(presión))
  · ataque con *chiff*: ráfaga de ruido (2-5 kHz) de ~25 ms + sobretono de altura (+18 cents) que cae en ~30 ms: la lengüeta «arranca»
  · presión del fuelle: ataque rápido, vaivén lento (crescendo/decrescendo por frase), temblor de fuelle de 4,6 Hz solo en notas largas, soplido continuo de aire
  · articulaciones: «fuelle» (legato con arco), «stacc» (marcato seco), «mord» (apoyatura rápida), arrastre (sube desde un semitono abajo)
  · cajón: tres resonancias (≈ 520, 1250, 2600 Hz) y caída de agudos; micro-sala
La sinterización por armónicos usa la recurrencia de Chebyshev (sin llamar a sin() por armónico) y numba.
"""
import numpy as np
from numba import njit

SR = 44100
CFG = dict(exp=0.9, fc0=900.0, fcg=3300.0, det=5.5, asim=0.78, chiff=0.20, aire=0.022, oct=0.34, jit=0.0, trem=0.05, box=(4.0, 5.0, 3.0), hs=-4.5, vib=3.0)


@njit(cache=True, fastmath=True)
def _banco(f, A, fc, ph0, sr, asim, kp):
    """Suma de armónicos de una lengüeta. f (Hz), A (amplitud), fc (Hz, corte de brillo) por muestra. asim: peso extra de pares (timbre de caña)."""
    N = f.shape[0]
    y = np.zeros(N)
    ph = ph0
    two_pi = 2.0 * np.pi
    for i in range(N):
        ph += f[i] / sr
        ph -= np.floor(ph)
        th = two_pi * ph
        c2 = 2.0 * np.cos(th)
        s_prev = 0.0
        s_cur = np.sin(th)
        r = f[i] / fc[i]
        K = int(0.46 * sr / f[i])
        if K > 40:
            K = 40
        acc = 0.0
        for k in range(1, K + 1):
            x = k * r
            w = kp[k] / (1.0 + x * x)
            if k % 2 == 0:
                w *= asim
            acc += w * s_cur
            s_nxt = c2 * s_cur - s_prev
            s_prev = s_cur
            s_cur = s_nxt
        y[i] = acc * A[i]
    return y


def _biquad_bp(x, f0, q, sr=SR):
    from scipy.signal import lfilter
    w0 = 2 * np.pi * f0 / sr
    al = np.sin(w0) / (2 * q)
    b = np.array([al, 0, -al])
    a = np.array([1 + al, -2 * np.cos(w0), 1 - al])
    return lfilter(b / a[0], a / a[0], x)


def nota(midi, dur, vel, art="fuelle", arrastre=False, rng=None, sr=SR, cents_extra=0.0):
    """Una nota → (L, R) float32. `dur` en segundos (ya incluye la liberación)."""
    rng = rng or np.random.default_rng(1)
    rel = 0.045 if art in ("stacc", "mord") else 0.085
    n = int((dur + rel) * sr)
    t = np.arange(n) / sr
    pres = (vel / 127.0) ** 0.9
    f0 = 440.0 * 2.0 ** ((midi - 69) / 12.0)
    # ---- presión del fuelle
    atk = 0.014 + 0.010 * (1 - pres)
    env = 1.0 - np.exp(-t / (atk / 3.0))
    if art == "fuelle":
        u = np.clip(t / max(dur, 1e-3), 0, 1)
        arco = 0.80 + 0.20 * np.sin(np.pi * np.clip(u * 0.85 + 0.06, 0, 1)) ** 0.9
        env = env * arco
    elif art in ("stacc", "mord"):
        env = env * np.exp(-t / (0.16 if art == "stacc" else 0.08))
    else:
        env = env * (0.92 + 0.08 * np.exp(-t / 0.3))
    g = np.ones(n)
    kf = int(rel * sr)
    ie = int(dur * sr)
    if ie < n:
        fin = np.arange(n - ie) / max(kf, 1)
        g[ie:] = np.clip(1 - fin, 0, 1) ** 1.5
    tr = 1.0 + (CFG["trem"] * np.clip((t - 0.18) / 0.3, 0, 1) * np.sin(2 * np.pi * (4.6 + 0.4 * rng.random()) * t) if (dur > 0.55 and art == "fuelle") else 0.0)
    jit = 1.0 + CFG["jit"] * np.convolve(rng.normal(0, 1, n), np.hanning(int(0.03 * sr) | 1) / np.hanning(int(0.03 * sr) | 1).sum(), 'same') * 6
    amp = pres * env * g * tr * jit
    # ---- altura: sobretono de arranque + arrastre + temblor leve
    cents = 18.0 * np.exp(-t / 0.030) + cents_extra
    if arrastre:
        cents = cents - 100.0 * np.clip(1 - t / 0.095, 0, 1) ** 1.5
    if dur > 0.55 and art == "fuelle":
        cents = cents + CFG["vib"] * np.clip((t - 0.3) / 0.4, 0, 1) * np.sin(2 * np.pi * 5.0 * t + 1.0)
    cents = cents + 1.6 * np.cumsum(rng.normal(0, 0.0045, n))
    fc = CFG["fc0"] + CFG["fcg"] * pres * (0.55 + 0.45 * np.clip(env, 0, 1))
    kp = np.array([0.0] + [k ** -CFG["exp"] for k in range(1, 64)], np.float64)
    d = CFG["det"] * (0.8 + 0.4 * rng.random())
    reeds = [(-d, 1.0, 0.0, -0.35), (+d * 0.9, 1.0, 0.0, +0.35), (1200.0, CFG["oct"], 0.0, 0.0)]
    L = np.zeros(n)
    R = np.zeros(n)
    for (dc, ga, _, pan) in reeds:
        f = f0 * 2.0 ** ((cents + dc) / 1200.0)
        fcx = fc if dc < 1000 else fc * 0.8
        y = _banco(f, amp * ga, fcx, rng.random(), float(sr), CFG["asim"], kp)
        L += y * np.cos((pan + 1) * np.pi / 4)
        R += y * np.sin((pan + 1) * np.pi / 4)
    # ---- chiff y soplido
    ruido = rng.normal(0, 1, n)
    chiff = _biquad_bp(ruido, 3200.0, 0.9) * np.exp(-t / 0.014) * (CFG["chiff"] * (0.5 + 0.5 * pres))
    aire = _biquad_bp(ruido, 1600.0, 0.5) * amp * CFG["aire"]
    ch = (chiff + aire) * g
    L += ch
    R += ch * 0.9
    return L.astype(np.float32), R.astype(np.float32)


def pista(evs, bpm, fin_s, sr=SR, semilla=3):
    """evs = [(t_beat, dur_beat, midi, vel, extra)] → estéreo float32 (con el cajón)."""
    from pedalboard import HighShelfFilter, HighpassFilter, Pedalboard, PeakFilter, Reverb
    rng = np.random.default_rng(semilla)
    beat = 60.0 / bpm
    total = int((fin_s + 3.0) * sr)
    out = np.zeros((total, 2), np.float32)
    for (tb, db_, m, v, extra) in evs:
        t0 = tb * beat
        dur = max(0.08, db_ * beat)
        art = "fuelle" if extra == "fuelle" else ("stacc" if extra in ("marcato", "stacc") else ("mord" if (extra is None and db_ < 0.2) else "plano"))
        arr = bool(extra == "fuelle" and dur >= beat and (hash((round(tb, 3), m)) % 5) == 0)
        L, R = nota(m, dur, v, art, arr, np.random.default_rng(int(rng.integers(1 << 30))), sr)
        i0 = int(t0 * sr)
        i1 = min(total, i0 + len(L))
        if i0 >= total:
            continue
        out[i0:i1, 0] += L[: i1 - i0]
        out[i0:i1, 1] += R[: i1 - i0]
    caj = Pedalboard([HighpassFilter(110.0), PeakFilter(520.0, CFG["box"][0], 1.2), PeakFilter(1250.0, CFG["box"][1], 1.5), PeakFilter(2600.0, CFG["box"][2], 1.4), HighShelfFilter(5500.0, CFG["hs"], 0.7),
                      Reverb(room_size=0.16, damping=0.7, wet_level=0.07, dry_level=0.93, width=0.9)])
    return caj(out.T.copy(), sr).T.astype(np.float32)


if __name__ == "__main__":
    import soundfile as sf
    import sys
    # prueba: escala de re menor, notas largas y cortas
    ev = []
    t = 0.0
    for i, (m, d, v, e) in enumerate([(62, 2, 84, "fuelle"), (65, 1, 76, "fuelle"), (69, 1, 80, "fuelle"), (67, 0.5, 70, "stacc"), (65, 0.5, 66, "stacc"), (64, 1, 72, "fuelle"),
                                       (62, 3, 90, "fuelle"), (74, 1, 96, "fuelle"), (72, 0.5, 70, "stacc"), (70, 0.5, 70, "stacc"), (69, 2, 86, "fuelle")]):
        ev.append((t, d * 0.97, m, v, e))
        t += d
    y = pista(ev, 122.0, t * 60 / 122.0)
    sf.write(sys.argv[1] if len(sys.argv) > 1 else "/tmp/reed_prueba.wav", y, SR)
    print("ok", y.shape, np.abs(y).max())
