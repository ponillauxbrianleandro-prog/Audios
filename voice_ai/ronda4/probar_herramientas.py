#!/usr/bin/env python3
"""Prueba REAL de cada herramienta nueva de la ronda 4 (voice_ai/.venv_fx), sobre un trozo de la muestra actual. Cada una imprime una medida, no solo «importó bien».
   voice_ai/.venv_fx/bin/python voice_ai/ronda4/probar_herramientas.py"""
import json, subprocess, sys, time, warnings
from pathlib import Path
import numpy as np, soundfile as sf
warnings.filterwarnings("ignore")
RAIZ = Path(__file__).resolve().parents[2]
x, sr = sf.read(RAIZ / "voice_ai/ronda2/muestra_nueva_1min.wav")
x = x.astype(np.float64)[: int(8 * sr)]                         # 8 s
res = {}

def mediana_f0(sig, fs):
    import parselmouth
    p = parselmouth.Sound(sig, fs).to_pitch_ac(time_step=0.01, pitch_floor=65, pitch_ceiling=300)
    f = p.selected_array["frequency"]; return float(np.median(f[f > 0])) if (f > 0).any() else 0.0, float((f > 0).mean())

# 1) Praat/Parselmouth: PSOLA — alargar ×1,136 (hablar un 12 % más lento) y comprobar duración y F0
import parselmouth
from parselmouth.praat import call
t0 = time.time()
snd = parselmouth.Sound(x, sr)
man = call(snd, "To Manipulation", 0.01, 60, 300)
dt = call("Create DurationTier", "d", 0, snd.duration); call(dt, "Add point", 0.0, 1.136); call(dt, "Add point", snd.duration, 1.136)
call([dt, man], "Replace duration tier")
y = call(man, "Get resynthesis (overlap-add)").values[0]
res["parselmouth_psola_lento"] = dict(razon_duracion=round(len(y) / len(x), 3), f0_antes=round(mediana_f0(x, sr)[0], 1), f0_despues=round(mediana_f0(y, sr)[0], 1), seg=round(time.time() - t0, 1))

# 2) WORLD (pyworld): análisis-síntesis y SUSURRO (F0 = 0, excitación aperiódica)
import pyworld as pw
t0 = time.time()
f0, t = pw.harvest(x, sr, f0_floor=65, f0_ceil=300, frame_period=5.0)
sp = pw.cheaptrick(x, f0, t, sr); ap = pw.d4c(x, f0, t, sr)
rec = pw.synthesize(f0, sp, ap, sr, 5.0)
sus = pw.synthesize(np.zeros_like(f0), sp, np.ones_like(ap), sr, 5.0)
r_rec = float(np.corrcoef(np.abs(np.fft.rfft(rec[:len(x)])[:2000]), np.abs(np.fft.rfft(x[:len(rec)])[:2000]))[0, 1])
res["pyworld"] = dict(resintesis_f0=round(mediana_f0(rec, sr)[0], 1), susurro_fraccion_sonora=round(mediana_f0(sus / (np.abs(sus).max() + 1e-9) * 0.5, sr)[1], 3), seg=round(time.time() - t0, 1))
sf.write(RAIZ / "voice_ai/ronda4/_prueba_susurro.wav", sus / (np.abs(sus).max() + 1e-9) * 0.5, sr)

# 3) Pedalboard: estante grave + compresor (medir el cambio de energía 100–300 Hz)
import pedalboard as pb
from scipy.signal import welch
def banda(sig, a, b):
    f, P = welch(sig, sr, nperseg=2048); return float(P[(f >= a) & (f < b)].sum())
tab = pb.Pedalboard([pb.LowShelfFilter(cutoff_frequency_hz=180, gain_db=3.0, q=0.7), pb.Compressor(threshold_db=-24, ratio=2.0, attack_ms=15, release_ms=120)])
z = tab(x.astype(np.float32)[None, :], sr)[0]
res["pedalboard"] = dict(grave_db_ganado=round(10 * np.log10(banda(z, 100, 300) / banda(x, 100, 300)), 2), pico_antes=round(float(np.abs(x).max()), 3), pico_despues=round(float(np.abs(z).max()), 3))

# 4) torchcrepe: F0 robusto (comparar con Praat)
import torch, torchcrepe
t0 = time.time()
a16 = torch.tensor(__import__("librosa").resample(x.astype(np.float32), orig_sr=sr, target_sr=16000))[None, :]
f, per = torchcrepe.predict(a16, 16000, hop_length=160, fmin=65, fmax=300, model="tiny", batch_size=512, device="cpu", return_periodicity=True)
f = f[0].numpy(); per = per[0].numpy(); ok = per > 0.5
res["torchcrepe"] = dict(f0_mediana=round(float(np.median(f[ok])), 1), f0_praat=round(mediana_f0(x, sr)[0], 1), fraccion_sonora=round(float(ok.mean()), 3), seg=round(time.time() - t0, 1))

# 5) rubberband (para comparar con atempo): binario o filtro de ffmpeg
try:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    res["rubberband_en_ffmpeg"] = "rubberband" in out
    import shutil; res["rubberband_binario"] = bool(shutil.which("rubberband"))
except Exception as e:
    res["rubberband"] = str(e)
print(json.dumps(res, indent=1, ensure_ascii=False))
(RAIZ / "voice_ai/ronda4/herramientas_prueba.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
