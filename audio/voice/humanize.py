#!/usr/bin/env python3
"""Humaniza la voz sintética: remodela la melodía (F0), el ritmo (duraciones) y la dinámica con PSOLA de Praat,
agrega respiraciones/sala por código y ajusta el color tonal. Los objetivos salen de MEDIR la grabación humana
de referencia (audio/analysis/out/metrics_humana.json); esa grabación nunca se clona ni se reutiliza.
Uso: python audio/voice/humanize.py frases.json crudo_dir salida_dir"""
import json, sys
from pathlib import Path
import numpy as np, soundfile as sf, parselmouth, librosa
from parselmouth.praat import call
from pedalboard import LowpassFilter, Pedalboard, HighpassFilter, LowShelfFilter, HighShelfFilter, PeakFilter, Compressor, Reverb, Limiter, Gain, Distortion

SR = 24000
OBJ = dict(sigma_st=4.4, k_pitch=1.45, decl_st=-0.9, drift_st=0.45, dur_jitter=0.06, final_fall_st=-1.6)

def lisa(n, dur, hz, rng):
    """Ruido suave de baja frecuencia, normalizado a desvío 1."""
    m = max(int(dur * hz) + 4, 4); r = rng.standard_normal(m); k = np.hanning(5); r = np.convolve(r, k / k.sum(), "same")
    r /= r.std() + 1e-9; return np.interp(np.linspace(0, m - 1, n), np.arange(m), r)

def recortar(x, thr_db=-48, pad=0.06):
    a = np.abs(x); idx = np.where(a > 10 ** (thr_db / 20) * a.max())[0]
    i0, i1 = max(idx[0] - int(pad * SR), 0), min(idx[-1] + int(pad * SR), len(x)); return x[i0:i1]

def humanizar_frase(x, rng, pregunta=False, inicio_lista=False, k=None, fuerza=1.0):
    x = recortar(x); snd = parselmouth.Sound(x.astype(np.float64), SR)
    man = call(snd, "To Manipulation", 0.01, 70, 320)
    pt = call(man, "Extract pitch tier"); n = call(pt, "Get number of points")
    ts = np.array([call(pt, "Get time from index", i + 1) for i in range(n)]); fs = np.array([call(pt, "Get value at index", i + 1) for i in range(n)])
    T = snd.duration; med = np.median(fs); st = 12 * np.log2(fs / med)
    kk = (k or OBJ["k_pitch"]) ** fuerza
    new = kk * st + OBJ["decl_st"] * fuerza * (ts / T) + OBJ["drift_st"] * fuerza * lisa(len(ts), T, 2.5, rng)
    if inicio_lista: new += 0.9 * np.exp(-ts / 0.35)
    ff = np.clip((ts - (T - 0.35)) / 0.35, 0, 1); new += (OBJ["final_fall_st"] if not pregunta else 2.0) * ff
    new = np.clip(new, -10, 10); nf = med * 2 ** (new / 12)
    newpt = call("Create PitchTier", "p", 0, T)
    for t, f in zip(ts, nf): call(newpt, "Add point", float(t), float(f))
    call([man, newpt], "Replace pitch tier")
    dt = call("Create DurationTier", "d", 0, T)
    g = lisa(60, T, 4, rng); tt = np.linspace(0, T, 60)
    for t, v in zip(tt, g):
        f = 0.92 + OBJ["dur_jitter"] * fuerza * v + 0.14 * np.clip((t - (T - 0.25)) / 0.25, 0, 1)
        call(dt, "Add point", float(t), float(np.clip(f, 0.85, 1.25)))
    call([man, dt], "Replace duration tier")
    out = call(man, "Get resynthesis (overlap-add)"); return np.array(out.values[0], np.float32)

def respiracion(rng, dur=0.30, nivel_db=-31):
    n = int(dur * SR); r = rng.standard_normal(n).astype(np.float32)
    b = Pedalboard([HighpassFilter(350), PeakFilter(1800, 5, 0.7), HighShelfFilter(5000, -8)])
    r = b(r[None], SR)[0]; env = np.sin(np.linspace(0, np.pi, n)) ** 1.8; r = r * env
    return (r / (np.abs(r).max() + 1e-9) * 10 ** (nivel_db / 20)).astype(np.float32)

def cadena():
    return Pedalboard([HighpassFilter(75), LowShelfFilter(190, 2.2), PeakFilter(2800, 1.6, 0.9), HighShelfFilter(3400, -6.5), LowpassFilter(9500), Compressor(-24, 1.8, 8, 120),
                       Reverb(room_size=0.07, damping=0.75, wet_level=0.05, dry_level=1.0, width=0.5), Limiter(-1.0)])

PAUSAS = dict(g1=0.60, a1=0.28, a2=0.22, a3=0.80, b1=0.28, b2=0.22, b3=0.80, c1=0.32, c2=0.30, c3=0.24, c4=0.70, o1=0.0)
RESPIRA = {"a2", "c2", "g1"}; LISTA = {"a1", "b1", "c1"}

def main(frases_json, crudo, salida, seed=11, fuerza=1.0):
    rng = np.random.default_rng(seed); frases = json.loads(Path(frases_json).read_text()); salida = Path(salida); salida.mkdir(parents=True, exist_ok=True)
    board = cadena(); pieza = []; timing = {}; t = 0.25; out = [np.zeros(int(0.25 * SR), np.float32)]
    for f in frases:
        x, sr = sf.read(Path(crudo) / f"{f['id']}.wav", dtype="float32")
        if x.ndim > 1: x = x[:, 0]
        if sr != SR: x = librosa.resample(x, orig_sr=sr, target_sr=SR)
        h = humanizar_frase(x, rng, pregunta=f["texto"].strip().endswith("?"), inicio_lista=f["id"] in LISTA, fuerza=fuerza)
        h = h / (np.abs(h).max() + 1e-9) * 0.5
        if f["id"] in RESPIRA:
            b = respiracion(rng); out.append(b); out.append(np.zeros(int(0.05 * SR), np.float32)); t += (len(b) + 0.05 * SR) / SR
        timing[f["id"]] = [round(t, 3), round(t + len(h) / SR, 3)]; out.append(h); t += len(h) / SR
        gap = PAUSAS.get(f["id"], 0.3) * 0.85 * (1 + 0.1 * rng.standard_normal()); out.append(np.zeros(int(max(gap, 0) * SR), np.float32)); t += max(gap, 0)
    y = np.concatenate(out); y = board(y[None], SR)[0]
    # dinámica a nivel de frase: pequeña variación de ganancia (±1.2 dB) para un LRA más humano
    for f in frases:
        a, b = [int(v * SR) for v in timing[f["id"]]]; y[a:b] *= 10 ** (rng.uniform(-2.4, 2.0) / 20)
    import pyloudnorm as pyln
    m = pyln.Meter(SR); y = pyln.normalize.loudness(y, m.integrated_loudness(y), -16.0).astype(np.float32); y = np.clip(y, -0.98, 0.98)
    sf.write(salida / "narracion.wav", y, SR); (salida / "timing.json").write_text(json.dumps(dict(timing=timing, dur=len(y) / SR), indent=1))
    print(f"narración: {len(y)/SR:.1f}s ->", salida / "narracion.wav")

if __name__ == "__main__":
    main(*sys.argv[1:4])
