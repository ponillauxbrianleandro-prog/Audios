#!/usr/bin/env python3
"""Demo de ~1 min: muestra de la voz nueva (-15 LUFS) + blues generado (pista A) 18 dB bajo la voz mientras se habla, con ducking y muesca de 3 dB a 1-4 kHz; mezcla final -14 LUFS, pico <= -1,5 dBFS.
Uso: python demo_blues_voz.py VOZ.wav PISTA_BLUES.wav SALIDA.wav"""
import sys, numpy as np, soundfile as sf, pyloudnorm as pyln, librosa
from scipy import signal
voz_f, mus_f, out = sys.argv[1:4]
SR = 48000
v, sr = sf.read(voz_f, dtype="float32", always_2d=True); v = librosa.resample(v.mean(1), orig_sr=sr, target_sr=SR)
m, sr2 = sf.read(mus_f, dtype="float32", always_2d=True); assert sr2 == SR
lead, cola = int(2.5 * SR), int(3.0 * SR)
N = len(v) + lead + cola
voz = np.zeros(N, np.float32); voz[lead:lead + len(v)] = v
mus = np.zeros((N, 2), np.float32); mus[:] = m[:N]
n = int(0.05 * SR); k = len(voz) // n
rms = np.sqrt((voz[:k * n].reshape(k, n) ** 2).mean(1) + 1e-12); act = (20 * np.log10(rms) > -46).astype(np.float32)
act = np.convolve(act, np.ones(7, np.float32), "same").clip(0, 1); s = 0.0; duck = np.zeros_like(act)
for i, x in enumerate(act):
    s = x + (s - x) * (np.exp(-0.05 / 0.10) if x > s else np.exp(-0.05 / 0.90)); duck[i] = s
kd = np.interp(np.arange(N) / SR, np.arange(k) * 0.05 + 0.025, duck).astype(np.float32)
mus = mus * (10 ** (-12 * kd / 20))[:, None]
sos = signal.butter(2, [1000, 4000], "bandpass", fs=SR, output="sos")
mus = mus - signal.sosfilt(sos, mus, axis=0).astype(np.float32) * (1 - 10 ** (-3 / 20)) * kd[:, None]
hab = 20 * np.log10(rms) > -46
rm = np.sqrt((mus.mean(1)[:k * n].reshape(k, n) ** 2).mean(1) + 1e-12)
dif = 20 * np.log10(rm[hab].mean() / rms[hab].mean())
mus *= 10 ** ((-18.0 - dif) / 20)
sb = signal.butter(4, [300, 6000], "bandpass", fs=SR, output="sos")
vb = signal.sosfilt(sb, voz); mb = signal.sosfilt(sb, mus.mean(1))
rvb = np.sqrt((vb[:k * n].reshape(k, n) ** 2).mean(1) + 1e-12); rmb = np.sqrt((mb[:k * n].reshape(k, n) ** 2).mean(1) + 1e-12)
print("banda 300 Hz-6 kHz mientras habla: voz - musica = %.1f dB" % (20 * np.log10(rvb[hab].mean() / rmb[hab].mean())))
fade = np.ones(N, np.float32); f = int(2.0 * SR); fade[:f] = np.linspace(0, 1, f); fade[-f:] = np.linspace(1, 0, f); mus *= fade[:, None]
mez = mus.copy(); mez[:, 0] += voz; mez[:, 1] += voz
L = pyln.Meter(SR).integrated_loudness(mez); mez *= 10 ** ((-14.0 - L) / 20)
pico = np.abs(mez).max()
if pico > 10 ** (-1.5 / 20): mez *= 10 ** (-1.5 / 20) / pico
sf.write(out, mez, SR, subtype="PCM_16")
print(out, f"{N/SR:.1f} s", "LUFS %.1f" % pyln.Meter(SR).integrated_loudness(mez), "pico %.1f dBFS" % (20 * np.log10(np.abs(mez).max())), "musica-voz mientras habla: -18.0 dB")
