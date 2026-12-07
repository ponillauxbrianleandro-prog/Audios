#!/usr/bin/env python3
"""Métricas de voz comparables (humana vs generada vs resultado): prosodia, ritmo, dinámica, timbre.
Uso: python audio/analysis/metrics.py audio.wav [transcripcion.json] -> imprime y devuelve dict."""
import json, subprocess, sys
from pathlib import Path
import numpy as np, parselmouth, pyloudnorm as pyln, soundfile as sf
from parselmouth.praat import call

def cargar(ruta, sr=24000):
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ruta), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(pcm, np.float32), sr

def metricas(ruta, trans_json=None):
    x, sr = cargar(ruta)
    snd = parselmouth.Sound(x.astype(np.float64), sr)
    pit = snd.to_pitch(time_step=0.01, pitch_floor=70, pitch_ceiling=350)
    f0 = pit.selected_array["frequency"]; v = f0 > 0
    st = 12 * np.log2(f0[v] / np.median(f0[v]))
    # velocidad de cambio de F0 (st/s): expresividad de la melodía
    sv = np.where(v, 12 * np.log2(np.maximum(f0, 1) / np.median(f0[v])), np.nan)
    d = np.abs(np.diff(sv)) / 0.01; d = d[np.isfinite(d) & (d < 120)]
    pp = call([snd, pit], "To PointProcess (cc)")
    jit = call(pp, "Get jitter (local)", 0, 0, 0.0001, 0.02, 1.3) * 100
    shim = call([snd, pp], "Get shimmer (local)", 0, 0, 0.0001, 0.02, 1.3, 1.6) * 100
    hnr = call(snd.to_harmonicity_cc(), "Get mean", 0, 0)
    meter = pyln.Meter(sr); lufs = meter.integrated_loudness(x)
    # rango de loudness a corto plazo (aprox. LRA con ventanas de 3 s cada 1 s)
    sl = [meter.integrated_loudness(x[i:i + 3 * sr]) for i in range(0, max(len(x) - 3 * sr, 1), sr)]
    sl = np.array([s for s in sl if np.isfinite(s) and s > -60]); lra = float(np.percentile(sl, 95) - np.percentile(sl, 10)) if len(sl) > 3 else float("nan")
    # tilt espectral (dB/octava, 100 Hz–6 kHz)
    S = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2; fr = np.fft.rfftfreq(len(x), 1 / sr)
    sel = (fr > 100) & (fr < 6000); A = np.polyfit(np.log2(fr[sel]), 10 * np.log10(S[sel] + 1e-12), 1)[0]
    out = dict(dur=len(x) / sr, f0_med=float(np.median(f0[v])), f0_p10=float(np.percentile(f0[v], 10)), f0_p90=float(np.percentile(f0[v], 90)),
               f0_sigma_st=float(st.std()), f0_speed_st_s=float(np.median(d)), voiced=float(v.mean()), jitter_pct=float(jit), shimmer_pct=float(shim),
               hnr_db=float(hnr), lufs=float(lufs), lra_aprox=lra, tilt_db_oct=float(A), peak=float(np.abs(x).max()))
    if trans_json:
        t = json.loads(Path(trans_json).read_text()); ws = [w for s in t["segmentos"] for w in s["palabras"]]
        if len(ws) > 5:
            dur_hab = sum(w["fin"] - w["ini"] for w in ws); gaps = [b["ini"] - a["fin"] for a, b in zip(ws, ws[1:])]
            out.update(palabras_s=len(ws) / (ws[-1]["fin"] - ws[0]["ini"]), palabras_s_habla=len(ws) / dur_hab,
                       pausas_ge200ms_x_min=60 * sum(g >= 0.2 for g in gaps) / (ws[-1]["fin"] - ws[0]["ini"]), pausa_media_s=float(np.mean([g for g in gaps if g >= 0.2] or [0])))
    return out

if __name__ == "__main__":
    r = metricas(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    print(json.dumps({k: round(v, 3) for k, v in r.items()}, indent=1))
