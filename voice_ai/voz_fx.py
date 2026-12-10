#!/usr/bin/env python3
"""Modificación de la voz clonada (ronda 4) — «más gruesa, de narrador», sin saltos, más natural, con efectos reales. Corre con voice_ai/.venv_fx
(parselmouth/Praat PSOLA, pyworld/WORLD, pedalboard). Todo parte de las TOMAS CRUDAS (nunca se procesa dos veces):

  limpiar_pausas_internas(y, sr)       acorta SOLO los silencios internos de una oración (comas) a ≤ 0,14 s; el habla no se toca
  nivelar(trozos)                      mismo nivel (±3 dB) entre oraciones: la referencia salta 1,2 dB entre grupos, la muestra de la ronda 3 saltaba 1,9
  manipular(y, sr, ritmo, elevacion)   PSOLA (un solo remuestreo): ritmo = factor de velocidad (> 1 más rápido) con deriva lenta ±3 % (humano, sin escalones)
                                       y elevación (st) del final de la oración: levanta la caída de F0 de los últimos 0,35 s (la voz «triste»)
  grueso(y, sr, ...)                   estante grave + realce de cuerpo + inclinación de agudos (pedalboard); NO resintetiza (la calidad no baja)
  susurro(y, sr)                       WORLD con F0 = 0 y excitación aperiódica: las mismas palabras y tiempos, sin sonoridad
  soplo(sr, dur, nivel)                respiración sintetizada (ruido filtrado con envolvente), para [suspiro]
  efecto_marca(y, sr, marca)           lento, rapido, grave, aparte, ternura, energia, ironia, suspiro (parámetros medidos, ver EFECTOS)
"""
import math
import numpy as np

EFECTOS = {                                   # ritmo (factor de velocidad), nivel (dB), tono (st), grave extra (dB)
    "lento": dict(ritmo=0.88, nivel=0.0, tono=0.0, elev=0.0),
    "rapido": dict(ritmo=1.08, nivel=0.0, tono=0.0, elev=0.0),
    "grave": dict(ritmo=0.93, nivel=0.0, tono=-1.5, elev=0.0, grave_db=1.5),
    "aparte": dict(ritmo=1.05, nivel=-3.0, tono=-1.0, elev=0.0),
    "ternura": dict(ritmo=0.95, nivel=-2.0, tono=0.0, elev=0.0),
    "energia": dict(ritmo=1.04, nivel=0.0, tono=0.0, elev=0.0),
    "ironia": dict(ritmo=1.0, nivel=0.0, tono=0.0, elev=0.0),
}


def _db(x):
    return 20 * math.log10(x + 1e-9)


def _tramos_habla(y, sr, margen_db=38.0, hop_s=0.01):
    h = int(hop_s * sr)
    n = len(y) // h
    rms = np.sqrt((y[: n * h].reshape(n, h) ** 2).mean(axis=1))
    db = 20 * np.log10(rms + 1e-9)
    return db > (np.percentile(db, 95) - margen_db), h


def limpiar_pausas_internas(y, sr, desde=0.10, tope=0.10, xfade_s=0.012):
    """Acorta los silencios internos ≥ `desde` s a 0,07 + 0,35·(largo − desde), con tope `tope` (las comas de Chatterbox duran 0,2–0,3 s: dos o tres por oración rompen el aliento)."""
    habla, h = _tramos_habla(y, sr)
    sil = ~habla                                  # _tramos_habla devuelve la máscara de HABLA; aquí buscamos los silencios
    d = np.diff(np.concatenate([[0], sil.astype(int), [0]]))
    ini, fin = np.where(d == 1)[0], np.where(d == -1)[0]
    trozos, pos = [], 0
    xf = int(xfade_s * sr)
    for a, b in zip(ini, fin):
        a_s, b_s = a * h, b * h
        largo = (b_s - a_s) / sr
        if a == 0 or b * h >= len(y) - h or largo < desde:
            continue
        nuevo = min(tope, 0.07 + 0.35 * (largo - desde))
        quitar = int((largo - nuevo) * sr)
        if quitar <= 2 * xf:
            continue
        m = (a_s + b_s) // 2
        c0, c1 = m - quitar // 2, m + quitar // 2
        trozos.append((pos, c0))
        pos = c1
    trozos.append((pos, len(y)))
    out = trozos and y[trozos[0][0]:trozos[0][1]].copy()
    for i0, i1 in trozos[1:]:
        seg = y[i0:i1]
        if len(out) > xf and len(seg) > xf:
            rampa = np.linspace(0, 1, xf)
            out[-xf:] = out[-xf:] * (1 - rampa) + seg[:xf] * rampa
            out = np.concatenate([out, seg[xf:]])
        else:
            out = np.concatenate([out, seg])
    return out.astype(np.float32)


def nivelar_suave(y, sr, rango_db=2.0, ventana_s=0.40, fuerza=0.7):
    """«Nivelador» lento de una línea: acerca el nivel de cada tramo de habla (ventana de `ventana_s`) al nivel mediano de la línea, con tope ±`rango_db`
    y una curva de ganancia suave (sin escalones: ni bombeo ni cambios bruscos de volumen entre grupos de aliento). Los silencios no se tocan."""
    from scipy.signal import fftconvolve
    habla, h = _tramos_habla(y, sr)
    n = len(habla)
    e = np.array([np.sqrt(np.mean(y[i * h:(i + 1) * h] ** 2) + 1e-12) for i in range(n)])
    db = 20 * np.log10(e + 1e-9)
    if habla.sum() < 10:
        return y
    obj = float(np.median(db[habla]))
    k = max(3, int(ventana_s / (h / sr)))
    w = np.hanning(k)
    w /= w.sum()
    num = fftconvolve(np.where(habla, db, 0.0), w, mode="same")
    den = fftconvolve(habla.astype(float), w, mode="same")
    loc = np.where(den > 0.05, num / np.maximum(den, 1e-6), obj)
    g = np.clip(fuerza * (obj - loc), -rango_db, rango_db)
    g = fftconvolve(g, np.hanning(max(3, int(0.25 / (h / sr)))) / np.hanning(max(3, int(0.25 / (h / sr)))).sum(), mode="same")
    gm = np.repeat(g, h)
    gm = np.concatenate([gm, np.full(max(0, len(y) - len(gm)), g[-1])])[:len(y)]
    return (y * 10 ** (gm / 20)).astype(np.float32)


def nivel_habla_db(y, sr):
    sil, h = _tramos_habla(y, sr)
    n = len(sil)
    seg = y[: n * h].reshape(n, h)[sil]
    return _db(float(np.sqrt((seg ** 2).mean()))) if len(seg) else -60.0


def nivelar(trozos, sr, tope_db=3.0):
    niv = [nivel_habla_db(t, sr) for t in trozos]
    objetivo = float(np.median(niv))
    return [(t * 10 ** (np.clip(objetivo - n, -tope_db, tope_db) / 20)).astype(np.float32) for t, n in zip(trozos, niv)]


def manipular(y, sr, ritmo=1.0, elevacion=0.0, tono=0.0, deriva=0.03, semilla=0, ventana_final=0.35, perfil=None, sordo=0.0):
    """PSOLA de Praat. ritmo > 1 = más rápido. elevacion: st que se SUMAN suavemente en los últimos `ventana_final` s (contrarresta la caída final). tono: st constantes.
    perfil: función t(s, tiempo de la toma) → st que se suman (p. ej. quitar la declinación de la oración: ver contorno_plan).
    sordo (0–1): reparto del acortamiento. 0 = parejo (como acelerar una cinta); 0,3 = los tramos SORDOS (consonantes, silencios) se acortan solo el 30 % de lo que se acorta el
    resto y las vocales compensan: así acelera la gente de verdad (vocales cortas, consonantes casi intactas) y hace falta menos estirado parejo para llegar al mismo ritmo."""
    import parselmouth
    from parselmouth.praat import call
    snd = parselmouth.Sound(y.astype(np.float64), sr)
    dur = snd.duration
    man = call(snd, "To Manipulation", 0.01, 65, 300)
    if abs(ritmo - 1.0) > 1e-3 or deriva > 0:
        rng = np.random.RandomState(semilla)
        puntos = np.arange(0.0, dur + 0.5, 0.5)
        paseo = np.convolve(rng.randn(len(puntos) + 4), np.ones(3) / 3, "same")[2:-2][: len(puntos)]
        dt = call("Create DurationTier", "d", 0, dur)
        if sordo > 1e-3 and ritmo > 1.02:
            pit = snd.to_pitch(0.01, 65, 300)
            f0 = pit.selected_array["frequency"]
            tt = pit.xs()
            vv = (f0 > 0).astype(float)
            k = np.ones(5) / 5.0                                               # 50 ms: sin saltos entre sonoro y sordo
            vv = np.convolve(vv, k, "same")
            tv, tu = float(vv.sum()) * 0.01, float((1 - vv).sum()) * 0.01
            ru = 1.0 + sordo * (ritmo - 1.0)
            resto = dur / ritmo - tu / ru
            rv = tv / resto if resto > 0.2 * tv else ritmo
            rate = vv * rv + (1 - vv) * ru
            for tp, r_ in zip(tt, rate):
                w = float(np.interp(tp, puntos, paseo))
                call(dt, "Add point", min(float(tp), dur), 1.0 / max(0.5, r_ * (1 + deriva * float(np.clip(w, -1.5, 1.5)))))
        else:
            for tp, w in zip(puntos, paseo):
                f_dur = 1.0 / max(0.5, ritmo * (1 + deriva * float(np.clip(w, -1.5, 1.5))))
                call(dt, "Add point", min(tp, dur), f_dur)
        call([dt, man], "Replace duration tier")
    if abs(elevacion) > 1e-3 or abs(tono) > 1e-3 or perfil is not None:
        pt = call(man, "Extract pitch tier")
        n = call(pt, "Get number of points")
        nuevo = call("Create PitchTier", "p", 0, dur)
        for i in range(1, n + 1):
            t = call(pt, "Get time from index", i)
            v = call(pt, "Get value at index", i)
            k = np.clip((t - (dur - ventana_final)) / ventana_final, 0.0, 1.0)
            k = k * k * (3 - 2 * k)
            st = tono + elevacion * k + (float(perfil(t)) if perfil is not None else 0.0)
            call(nuevo, "Add point", t, v * 2 ** (st / 12.0))
        call([nuevo, man], "Replace pitch tier")
    return np.asarray(call(man, "Get resynthesis (overlap-add)").values[0], np.float32)


def contorno_plan(y, sr, alfa=0.75, tope=4.5, ventana_final=0.35):
    """Plan de F0 de UNA oración: quita `alfa` de la declinación lineal (Chatterbox baja 4–7 st hasta el final: la voz «triste»; la referencia del autor termina a +0,2 st)
    y calcula cuánto falta levantar al final. Devuelve (perfil(t) | None, pendiente st/s, caída final residual st)."""
    import parselmouth
    p = parselmouth.Sound(y.astype(np.float64), sr).to_pitch(time_step=0.01, pitch_floor=65, pitch_ceiling=320)
    f = p.selected_array["frequency"]
    t = p.xs()
    ok = f > 0
    if ok.sum() < 30:
        return None, 0.0, 0.0
    tt, st = t[ok], 12 * np.log2(f[ok] / 100.0)
    b, _ = np.polyfit(tt, st, 1)
    tm = float(tt.mean())
    perfil = (lambda x: float(np.clip(-alfa * b * (x - tm), -tope, tope))) if b < -0.3 else None
    st2 = st + (np.array([perfil(x) for x in tt]) if perfil else 0.0)
    ult = tt > tt[-1] - ventana_final
    caida = float(np.median(st2[ult]) - np.median(st2)) if ult.sum() >= 5 else 0.0
    return perfil, float(b), caida


def grueso(y, sr, estante_db=3.0, estante_hz=200.0, cuerpo_db=1.0, agudos_db=-1.5, agudos_hz=3500.0):
    import pedalboard as pb
    cadena = [pb.LowShelfFilter(cutoff_frequency_hz=estante_hz, gain_db=estante_db, q=0.7),
              pb.PeakFilter(cutoff_frequency_hz=260.0, gain_db=cuerpo_db, q=0.9),
              pb.HighShelfFilter(cutoff_frequency_hz=agudos_hz, gain_db=agudos_db, q=0.7)]
    return np.asarray(pb.Pedalboard(cadena)(y.astype(np.float32)[None, :], sr)[0], np.float32)


def susurro(y, sr, nivel_db=-9.0):
    import pyworld as pw
    x = y.astype(np.float64)
    f0, t = pw.harvest(x, sr, f0_floor=65, f0_ceil=300, frame_period=5.0)
    sp = pw.cheaptrick(x, f0, t, sr)
    s = pw.synthesize(np.zeros_like(f0), sp, np.ones_like(sp), sr, 5.0)
    from scipy.signal import butter, sosfilt
    s = sosfilt(butter(2, 120, "highpass", fs=sr, output="sos"), s)
    s = s / (np.sqrt(np.mean(s ** 2)) + 1e-9) * (np.sqrt(np.mean(x ** 2)) * 10 ** (nivel_db / 20) * 1.6)
    return s.astype(np.float32)


def soplo(sr, dur=0.55, nivel=0.02, semilla=3):
    from scipy.signal import butter, sosfilt
    rng = np.random.RandomState(semilla)
    r = rng.randn(int(dur * sr))
    r = sosfilt(butter(2, [300, 3200], "bandpass", fs=sr, output="sos"), r)
    n = len(r)
    k = np.arange(n) / n
    env = np.where(k < 0.4, (k / 0.4) ** 2, np.exp(-(k - 0.4) * 5.0))
    return (r / (np.abs(r).max() + 1e-9) * env * nivel).astype(np.float32)


def efecto_marca(y, sr, marca, semilla=0):
    """Aplica el efecto de una marca del guion a una oración ya generada. Devuelve el audio (el soplo de [suspiro] va antes)."""
    if marca == "suspiro":
        return np.concatenate([soplo(sr, nivel=0.35 * float(np.sqrt(np.mean(y ** 2)))), np.zeros(int(0.12 * sr), np.float32), y])
    e = EFECTOS[marca]
    z = manipular(y, sr, ritmo=e["ritmo"], elevacion=e.get("elev", 0.0), tono=e["tono"], deriva=0.02, semilla=semilla)
    if e.get("grave_db"):
        z = grueso(z, sr, estante_db=e["grave_db"], cuerpo_db=0.0, agudos_db=0.0)
    return (z * 10 ** (e["nivel"] / 20)).astype(np.float32)
