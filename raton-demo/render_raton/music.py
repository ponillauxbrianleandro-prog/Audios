"""Tango tranquilo de 10 s sintetizado por código (sin samples ni descargas): La menor, 72 bpm, 3 compases de 4/4.
Instrumentos sintéticos: bajo pulsado (marcato), guitarra (Karplus-Strong) con el ritmo 3+3+2 de la habanera/milonga,
'bandoneón' (lengüetas con vibrato y formantes) para la melodía, tamborcito suave y reverb por convolución.
Uso: python3 music.py salida.wav"""
import sys, wave
import numpy as np

SR = 44100
BPM = 72.0
BEAT = 60.0 / BPM
DUR = 10.0
N = int(SR * DUR)
rng = np.random.default_rng(7)


def hz(name):
    notes = {'C': 0, 'C#': 1, 'D': 2, 'D#': 3, 'E': 4, 'F': 5, 'F#': 6, 'G': 7, 'G#': 8, 'A': 9, 'A#': 10, 'B': 11}
    n, o = name[:-1], int(name[-1])
    return 440.0 * 2 ** ((notes[n] + 12 * (o + 1) - 69) / 12)


def put(track, t0, sig, gain=1.0):
    i = int(t0 * SR)
    if i >= len(track):
        return
    j = min(len(track), i + len(sig))
    track[i:j] += sig[: j - i] * gain


def env(n, a, r):
    e = np.ones(n)
    na, nr = int(a * SR), int(r * SR)
    if na > 0:
        e[:na] = np.linspace(0, 1, na) ** 1.5
    if nr > 0:
        e[-nr:] *= np.linspace(1, 0, nr) ** 1.5
    return e


def bass(f, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * t) + 0.45 * np.sin(2 * np.pi * 2 * f * t) + 0.18 * np.sin(2 * np.pi * 3 * f * t)
    s *= np.exp(-t / 0.28)
    click = rng.normal(0, 1, n) * np.exp(-t / 0.012) * 0.25
    return (s + click) * env(n, 0.003, 0.06)


def guitar(f, dur):
    n = int(dur * SR)
    p = max(int(SR / f), 2)
    buf = rng.uniform(-1, 1, p)
    out = np.empty(n)
    for i in range(n):
        k = i % p
        out[i] = buf[k]
        buf[k] = 0.5 * (buf[k] + buf[(k + 1) % p]) * 0.9965
    return out * env(n, 0.002, 0.12)


def reed(f, dur, vib=1.0, level=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for det in (1.0, 1.0045, 0.9958):                      # tres lengüetas levemente desafinadas
        ph = 2 * np.pi * np.cumsum(f * det * (1 + 0.0065 * vib * np.sin(2 * np.pi * 5.3 * t) * np.minimum(t / 0.35, 1))) / SR
        w = np.zeros(n)
        for k in range(1, 12):
            w += np.sin(k * ph) / k ** 0.95
        out += w / 3
    swell = 0.82 + 0.18 * np.sin(np.pi * np.minimum(t / max(dur, 0.1), 1))      # fuelle
    breath = rng.normal(0, 1, n) * 0.012
    return (out * swell + breath) * env(n, 0.07, 0.14) * level


def brush(dur=0.09, g=1.0):
    n = int(dur * SR)
    x = rng.normal(0, 1, n)
    x = np.convolve(x, np.ones(6) / 6, mode='same')
    return x * np.exp(-np.arange(n) / SR / 0.03) * g


def build():
    bassT, guitT, reedT, percT = (np.zeros(N) for _ in range(4))
    # --- bajo (marcato en 4): 12 pulsos
    roots = ['A2', 'E3', 'A2', 'E3', 'D2', 'A2', 'E2', 'B2', 'A2', 'E3', 'A2', 'A2']
    for b, nme in enumerate(roots):
        put(bassT, b * BEAT, bass(hz(nme), BEAT * 0.9), 1.0 if b % 2 == 0 else 0.7)
        if b % 4 in (1, 3):
            put(percT, b * BEAT, brush(0.1, 0.5))
        put(percT, (b + 0.5) * BEAT, brush(0.05, 0.14))
    # --- guitarra: acordes en 3+3+2 (posiciones 0, 1.5, 3 de cada compás)
    chords = {'Am': ['A2', 'E3', 'A3', 'C4', 'E4'], 'Dm': ['D3', 'A3', 'D4', 'F4'], 'E7': ['E3', 'B3', 'D4', 'G#4']}
    def chord_at(beat):
        return 'Am' if beat < 4 or beat >= 8 else ('Dm' if beat < 6 else 'E7')
    for bar in range(3):
        for off, g in ((0.0, 0.8), (1.5, 0.55), (3.0, 0.7)):
            beat = bar * 4 + off
            if beat >= 11.9:
                continue
            for k, nme in enumerate(chords[chord_at(beat)]):
                put(guitT, beat * BEAT + k * 0.011, guitar(hz(nme), 0.5), g * 0.5)
    put(guitT, 11.0 * BEAT, np.zeros(1))
    # --- melodía en 'bandoneón'
    mel = [('E5', 0, 1.5), ('C5', 1.5, 0.5), ('D5', 2, 0.5), ('E5', 2.5, 0.5), ('A4', 3, 1.0),
           ('F5', 4, 1.5), ('E5', 5.5, 0.5), ('D5', 6, 1.0), ('G#4', 7, 0.5), ('B4', 7.5, 0.5),
           ('A4', 8, 2.0), ('C5', 10, 0.5), ('B4', 10.5, 0.5), ('A4', 11, 1.0)]
    for nme, b0, bl in mel:
        d = bl * BEAT * 0.97
        put(reedT, b0 * BEAT + 0.015, reed(hz(nme), d, vib=1.0 if bl >= 1 else 0.5), 0.9)
        put(reedT, b0 * BEAT + 0.015, reed(hz(nme) / 2, d, vib=0.6, level=0.35), 0.5)    # octava grave
    # nasalidad de bandoneón: realzar 700-2400 Hz y recortar agudos
    F = np.fft.rfft(reedT)
    fr = np.fft.rfftfreq(N, 1 / SR)
    F *= (1 + 1.4 * np.exp(-((fr - 1300) / 650) ** 2)) * (1 / (1 + (fr / 5200) ** 4))
    reedT = np.fft.irfft(F, N)
    # --- panorama + reverb
    def norm(x): return x / (np.max(np.abs(x)) + 1e-9)
    L = 0.55 * norm(bassT) + 0.50 * norm(guitT) + 0.36 * norm(reedT) + 0.14 * norm(percT)
    R = 0.55 * norm(bassT) + 0.34 * norm(guitT) + 0.50 * norm(reedT) + 0.14 * norm(percT)
    def reverb(x, seed):
        r = np.random.default_rng(seed)
        n = int(1.7 * SR)
        ir = r.normal(0, 1, n) * np.exp(-np.arange(n) / SR / 0.55)
        ir[: int(0.012 * SR)] = 0
        y = np.fft.irfft(np.fft.rfft(x, N + n) * np.fft.rfft(ir, N + n), N + n)[:N]
        return y / (np.max(np.abs(y)) + 1e-9) * 0.5
    wetL, wetR = reverb(L, 1), reverb(R, 2)
    L = L * 0.84 + wetL * 0.30
    R = R * 0.84 + wetR * 0.30
    t = np.arange(N) / SR
    fade = np.minimum(t / 0.15, 1) * np.clip((DUR - t) / 1.4, 0, 1) ** 1.2
    out = np.stack([L * fade, R * fade], 1)
    out = out / np.max(np.abs(out)) * 0.70             # pico ≈ -3 dBFS
    return out


def write(path, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == '__main__':
    out = build()
    write(sys.argv[1] if len(sys.argv) > 1 else 'tango.wav', out)
    print('duración %.2f s, pico %.2f dBFS' % (len(out) / SR, 20 * np.log10(np.max(np.abs(out)))))
