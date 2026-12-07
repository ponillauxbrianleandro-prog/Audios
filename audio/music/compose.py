#!/usr/bin/env python3
"""Música ORIGINAL por código para los shorts: rock'n'roll de los 80 con capas electrónicas (Vice City).
Todo sintetizado en numpy + pedalboard (sin samples ni canciones de nadie). Las canciones de referencia solo se analizan."""
import sys
from pathlib import Path
import numpy as np, soundfile as sf
from pedalboard import Pedalboard, HighpassFilter, LowpassFilter, Chorus, Reverb, Distortion, Compressor, Limiter, PeakFilter, Delay, HighShelfFilter, LowShelfFilter

SR = 44100
def midi2hz(m): return 440.0 * 2 ** ((np.asarray(m) - 69) / 12)

def saw(f, n, detune=(0,), phase_rng=None):
    t = np.arange(n) / SR; y = np.zeros(n)
    for d in detune:
        ff = f * 2 ** (d / 1200); ph = (ff * t + (phase_rng.random() if phase_rng is not None else 0)) % 1.0
        y += 2 * ph - 1
        # polyBLEP simple
        dt = ff / SR; m = ph < dt; y[m] -= 2 * (ph[m] / dt - ph[m] ** 2 / dt ** 2 - 0.5) * 0 + 0
    return y / len(detune)

def adsr(n, a=0.005, d=0.1, s=0.7, r=0.08):
    e = np.ones(n); a_, d_, r_ = int(a * SR), int(d * SR), int(r * SR)
    e[:a_] = np.linspace(0, 1, a_); e[a_:a_ + d_] = np.linspace(1, s, d_) if a_ + d_ <= n else e[a_:a_ + d_]
    e[a_ + d_:] = s; e[max(n - r_, 0):] *= np.linspace(1, 0, min(r_, n)); return e

def lp(x, fc, order=2):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(order, fc / (SR / 2), "low", output="sos"), x)
def hp(x, fc, order=2):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(order, fc / (SR / 2), "high", output="sos"), x)

def kick(): 
    n = int(0.35 * SR); t = np.arange(n) / SR; f = 45 + 110 * np.exp(-t * 28); ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) * np.exp(-t * 9) + 0.25 * np.random.default_rng(1).standard_normal(n) * np.exp(-t * 90)) * 0.95
def snare(rng):
    n = int(0.3 * SR); t = np.arange(n) / SR; body = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 28) * 0.6
    nz = hp(rng.standard_normal(n), 1800) * np.exp(-t * 17); return (body + nz * 0.9) * 0.8
def hat(rng, open_=False):
    n = int((0.22 if open_ else 0.06) * SR); t = np.arange(n) / SR; return hp(rng.standard_normal(n), 7000) * np.exp(-t * (14 if open_ else 70)) * 0.35

def pluck(f, n, rng):
    """Karplus-Strong + distorsión ligera: guitarra de power chord."""
    N = int(SR / f); buf = rng.uniform(-1, 1, N); out = np.zeros(n); idx = 0
    for i in range(n):
        out[i] = buf[idx]; buf[idx] = 0.5 * (buf[idx] + buf[(idx + 1) % N]) * 0.9985; idx = (idx + 1) % N
    return out

def compose(dur=60.0, bpm=118, seed=5):
    rng = np.random.default_rng(seed); spb = 60 / bpm; bar = 4 * spb; nbar = int(dur / bar) + 1; n = int((nbar * bar + 3) * SR)
    drums = np.zeros(n); bass = np.zeros(n); gtr = np.zeros(n); pad = np.zeros(n); lead = np.zeros(n); fx = np.zeros(n)
    prog = [(57, "m"), (53, "M"), (48, "M"), (55, "M")]        # Am - F - C - G  (A menor)
    def place(buf, x, t):
        i = int(t * SR); j = min(i + len(x), len(buf))
        if i < len(buf): buf[i:j] += x[: j - i]
    K, SN = kick(), snare(rng)
    for b in range(nbar):
        root, qual = prog[b % 4]; t0 = b * bar; sec = "intro" if b < 2 else ("main" if b < 16 else "peak")
        third = 3 if qual == "m" else 4
        # pad (acordes largos, detune ancho, cambia con el filtro)
        if True:
            ln = int((bar + 0.4) * SR); chord = sum(saw(midi2hz(root + 12 + iv), ln, (-9, 0, 10), rng) for iv in (0, third, 7)) / 3
            cut = 900 + 2200 * (1 if sec != "intro" else (b / 2)); pad_n = lp(chord, cut) * adsr(ln, 0.25, 0.3, 0.7, 0.35) * (0.28 if sec != "peak" else 0.34)
            place(pad, pad_n, t0)
        # bajo (corcheas con salto de octava)
        if sec != "intro" or b == 1:
            for k in range(8):
                nn = root - 12 + (12 if k in (3, 7) and sec == "peak" else 0); ln = int(spb * 0.5 * 0.9 * SR)
                s = lp(saw(midi2hz(nn), ln, (-6, 6), rng), 520, 2) * adsr(ln, 0.003, 0.08, 0.6, 0.04) * 0.55
                place(bass, s, t0 + k * spb * 0.5)
        # guitarra: power chords con silenciado (palm mute), 8avos
        if sec != "intro":
            for k in range(8):
                acc = k % 2 == 0; ln = int(spb * 0.5 * SR * (0.55 if not acc else 0.95))
                g = (pluck(midi2hz(root), ln, rng) + pluck(midi2hz(root + 7), ln, rng) * 0.8 + pluck(midi2hz(root + 12), ln, rng) * 0.7) * adsr(ln, 0.002, 0.05, 0.6, 0.03) * (0.4 if acc else 0.3)
                place(gtr, g, t0 + k * spb * 0.5)
        # batería
        if sec != "intro":
            for k in range(4):
                tt = t0 + k * spb
                if k in (0, 2) or (sec == "peak" and k == 3 and b % 2 == 1): place(drums, K, tt)
                if k in (1, 3): place(drums, SN, tt)
            for k in range(8): place(drums, hat(rng, open_=(k == 7 and b % 2 == 1)), t0 + k * spb * 0.5)
            if b % 4 == 3: 
                for k in range(4): place(drums, SN * (0.5 + 0.12 * k), t0 + 3 * spb + k * spb / 4)   # redoble
        # melodía principal (corchea-sincopada) en el tramo peak, con vibrato: motivo original en La menor pentatónica
        if sec == "peak" or (sec == "main" and b >= 8):
            motif = [(0, 0, 1), (1.5, 3, 0.5), (2, 2, 1), (3, 5, 0.5), (3.5, 3, 0.5)]
            sc = [0, 3, 5, 7, 10, 12]
            for (bt, deg, ln_b) in motif:
                f = midi2hz(root + 24 + sc[deg % 6]); ln = int(ln_b * spb * SR); t = np.arange(ln) / SR
                vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(t * 4, 1)
                s = lp(saw(f, ln, (-8, 0, 9), rng), 3800) * adsr(ln, 0.01, 0.1, 0.65, 0.08) * 0.24
                place(lead, s, t0 + bt * spb)
    # subida (riser) antes del final del gancho y golpes de transición
    for tt in (4.0,):
        rn = int(1.2 * SR); r = hp(rng.standard_normal(rn), 1500) * np.linspace(0, 1, rn) ** 2 * 0.35; place(fx, r, tt - 1.2)
    tr = Pedalboard([HighpassFilter(30)])
    # cadenas de efectos
    gtr = Pedalboard([HighpassFilter(90), Distortion(22), LowpassFilter(5200), PeakFilter(1500, 3, 0.8), Chorus(0.6, 0.2, 8, 0.15, 0.25), Reverb(room_size=0.18, wet_level=0.08)])(gtr[None].astype(np.float32), SR)[0]
    lead = Pedalboard([Chorus(0.8, 0.3, 9, 0.2, 0.4), Delay(spb * 0.75, 0.28, 0.22), Reverb(room_size=0.35, wet_level=0.2)])(lead[None].astype(np.float32), SR)[0]
    pad = Pedalboard([Chorus(0.4, 0.5, 12, 0.1, 0.5), Reverb(room_size=0.5, wet_level=0.25)])(pad[None].astype(np.float32), SR)[0]
    drums = Pedalboard([Compressor(-14, 3, 3, 90), Reverb(room_size=0.12, wet_level=0.07)])(drums[None].astype(np.float32), SR)[0]
    mix = drums * 0.9 + bass * 0.8 + gtr * 0.55 + lead * 0.7 + pad * 0.9 + fx
    mix = Pedalboard([HighpassFilter(28), Compressor(-16, 2.2, 15, 140), LowShelfFilter(110, 1.5), HighShelfFilter(7000, 1.0), Limiter(-1.0)])(mix[None].astype(np.float32), SR)[0]
    mix = mix[: int(dur * SR)]
    # fundido final
    fo = int(2.2 * SR); mix[-fo:] *= np.linspace(1, 0, fo)
    return (mix / np.abs(mix).max() * 0.9).astype(np.float32)

if __name__ == "__main__":
    out = Path(sys.argv[1]); dur = float(sys.argv[2]) if len(sys.argv) > 2 else 60.0
    m = compose(dur); sf.write(out, m, SR); print("música:", out, f"{len(m)/SR:.1f}s")
