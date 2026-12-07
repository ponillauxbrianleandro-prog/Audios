#!/usr/bin/env python3
"""Mezcla final del short #1: voz humanizada + música original (con ducking bajo la voz) + SFX sintetizados.
Objetivo: -14 LUFS integrados, pico real <= -1 dBTP. Salida: audio/final/mezcla.wav y mux con video_mudo.mp4 -> final.mp4"""
import os, sys, subprocess, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path[:0] = [ROOT, HERE]
import numpy as np, soundfile as sf, pyloudnorm as pyln
from scipy.signal import resample_poly, butter, sosfiltfilt
from pedalboard import Pedalboard, Limiter, Compressor, HighpassFilter
from audio.music.compose import compose
from audio.sfx.synth import mix_events
import storyboard as SB

SR = 44100

def smooth_env(x, attack=0.04, release=0.35):
    a = np.exp(-1 / (attack * SR)); r = np.exp(-1 / (release * SR)); e = np.zeros_like(x); y = 0.0
    # seguidor de envolvente vectorizado por bloques (suficiente para ducking)
    blk = 441; m = np.abs(x); peak = np.array([m[i:i + blk].max() for i in range(0, len(m), blk)])
    out = np.zeros_like(peak); y = 0.0
    for i, p in enumerate(peak):
        k = np.exp(-blk / (SR * (attack if p > y else release))); y = p + (y - p) * k; out[i] = y
    return np.repeat(out, blk)[: len(x)]

def true_peak_db(x):
    up = resample_poly(x, 4, 1); return 20 * np.log10(np.abs(up).max() + 1e-12)

def main():
    dur = SB.T_END; n = int(dur * SR)
    voz, sr = sf.read(os.path.join(HERE, "audio/narracion/narracion.wav"))
    if voz.ndim > 1: voz = voz.mean(1)
    if sr != SR: voz = resample_poly(voz, SR, sr)
    v = np.zeros(n); v[: min(len(voz), n)] = voz[:n]
    music = compose(dur, seed=5)[:n]
    if len(music) < n: music = np.pad(music, (0, n - len(music)))
    sfx = mix_events(SB.EVENTS, dur)[:n]
    meter = pyln.Meter(SR)
    # --- ducking: la música baja ~8 dB cuando habla la voz y sube en las pausas
    env = smooth_env(v, 0.03, 0.45); ref = np.percentile(env[env > 1e-3], 85); duck_amt = np.clip(env / ref, 0, 1) ** 0.8
    g_duck = 10 ** (-8.5 * duck_amt / 20)
    # --- dinámica de música: más presente en el gancho, en el golpe del cambio de paleta y en el cierre
    t = np.arange(n) / SR; g_sec = np.ones(n)
    g_sec *= 10 ** ((2.5 * np.exp(-((t - 0.4) / 1.2) ** 2) + 3.0 * np.exp(-((t - SB.K["flip_wipe0"] - 0.3) / 0.9) ** 2) + 2.5 * np.clip((t - 47.6) / 1.5, 0, 1) * (t > 47.6)) / 20)
    mus_lufs = meter.integrated_loudness(music.astype(np.float64)); music = music * 10 ** ((-20.5 - mus_lufs) / 20)
    music = music * g_duck * g_sec
    # SFX: bus a un nivel razonable
    sfx = sfx * 0.55
    mix = v + music + sfx
    # --- normalización: -14 LUFS con limitador, pico real <= -1 dBTP
    chain = Pedalboard([HighpassFilter(30), Compressor(-22, 2.2, 12, 140), Limiter(-1.4, 150)])
    def render(g):
        y = chain((mix * g)[None].astype(np.float32), SR)[0].astype(np.float64); tp = true_peak_db(y)
        if tp > -1.0: y = y * 10 ** ((-1.05 - tp) / 20)              # el pico real manda sobre el objetivo de LUFS
        return y
    g, best = 1.0, None
    for _ in range(12):
        y = render(g); L = float(meter.integrated_loudness(y))
        if best is None or abs(L + 14.0) < abs(best[1] + 14.0): best = (y, L, g)
        if abs(L + 14.0) < 0.2: break
        g *= 10 ** (0.8 * (-14.0 - L) / 20)
    y, L, g = best
    st = np.stack([y, y], 1).astype(np.float32)
    os.makedirs(os.path.join(HERE, "audio/final"), exist_ok=True)
    out_wav = os.path.join(HERE, "audio/final/mezcla.wav"); sf.write(out_wav, st, SR, subtype="PCM_24")
    info = dict(lufs=round(float(meter.integrated_loudness(y)), 2), true_peak_db=round(float(true_peak_db(y)), 2), dur=round(len(y) / SR, 3),
                voz_lufs=round(float(meter.integrated_loudness(v)), 2), musica_lufs=round(float(mus_lufs), 2))
    json.dump(info, open(os.path.join(HERE, "audio/final/mezcla_info.json"), "w"), indent=1); print(info)
    # --- mux
    vid = os.path.join(HERE, "video_mudo.mp4"); fin = os.path.join(HERE, "final.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", vid, "-i", out_wav, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-preset", "slow", "-crf", "21", "-maxrate", "14M", "-bufsize", "28M", "-pix_fmt", "yuv420p", "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
                    "-shortest", "-movflags", "+faststart", fin], check=True)
    print("final:", fin)

if __name__ == "__main__":
    main()
