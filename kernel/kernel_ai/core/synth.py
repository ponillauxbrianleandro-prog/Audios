"""Sonido procedural para los juegos que genera Kernel: efectos y un bucle musical corto, solo con NumPy (sin muestras ni modelos de terceros).

Todo es determinista: la misma semilla da exactamente los mismos bytes. Salida: WAV mono de 16 bits a 22 050 Hz (chico y sin dependencias).
No pretende competir con música compuesta a mano: son sonidos limpios, afinados y sin clics, suficientes para que el juego «suene».
Lo que se mide acá es técnico (nivel, recortes, silencio, continuidad del bucle); el gusto no se mide."""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

from .rng import rng

SR = 22050
A4 = 440.0

# escalas como semitonos sobre la tónica
SCALES = {"major": (0, 2, 4, 5, 7, 9, 11), "minor": (0, 2, 3, 5, 7, 8, 10), "pent_major": (0, 2, 4, 7, 9), "pent_minor": (0, 3, 5, 7, 10)}


def hz(midi: float) -> float:
    return A4 * 2.0 ** ((midi - 69) / 12.0)


def _t(dur: float) -> np.ndarray:
    return np.arange(int(round(dur * SR)), dtype=np.float64) / SR


def _env(n: int, attack=0.004, release=0.03) -> np.ndarray:
    """Envolvente con ataque y salida lineales cortos: nunca empieza ni termina con un salto."""
    e = np.ones(n)
    a, r = max(1, int(attack * SR)), max(1, int(release * SR))
    e[:a] = np.linspace(0.0, 1.0, a)
    e[-r:] = np.minimum(e[-r:], np.linspace(1.0, 0.0, r))
    return e


def _tone(f, dur, wave_="sine", decay=6.0, vib=0.0) -> np.ndarray:
    t = _t(dur)
    f = np.broadcast_to(np.asarray(f, dtype=np.float64), t.shape)
    ph = 2 * np.pi * np.cumsum(f) / SR
    if vib:
        ph = ph + vib * np.sin(2 * np.pi * 5.5 * t)
    if wave_ == "sine":
        y = np.sin(ph)
    elif wave_ == "tri":
        y = 2.0 / np.pi * np.arcsin(np.sin(ph))
    elif wave_ == "square":
        y = np.tanh(3.0 * np.sin(ph)) * 0.8
    elif wave_ == "saw":
        y = 2.0 * ((ph / (2 * np.pi)) % 1.0) - 1.0
    else:
        raise ValueError(wave_)
    return y * np.exp(-decay * t) * _env(len(t))


def _noise(dur: float, seed: int, lp: float = 0.0) -> np.ndarray:
    n = rng(seed, "noise", dur).standard_normal(int(dur * SR))
    if lp > 0:                                    # filtro de un polo: oscurece el ruido
        a = float(np.exp(-2 * np.pi * lp / SR))
        out = np.empty_like(n)
        acc = 0.0
        for i, x in enumerate(n):
            acc = a * acc + (1 - a) * x
            out[i] = acc
        n = out / (np.abs(out).max() + 1e-9)
    return n


def _fit(x: np.ndarray, peak: float) -> np.ndarray:
    m = float(np.abs(x).max())
    return x if m == 0 else x * (peak / m)


# ------------------------------------------------------------------------------------------------ efectos
def sfx(name: str, seed: int = 0) -> np.ndarray:
    if name == "jump":
        t = _t(0.20)
        y = _tone(280 + 360 * (t / 0.2) ** 0.7, 0.20, "square", decay=7.0) * 0.8 + _tone(560 + 720 * (t / 0.2) ** 0.7, 0.20, "sine", decay=9.0) * 0.25
    elif name == "coin":
        y = np.concatenate([_tone(hz(83), 0.07, "square", decay=2.0), _tone(hz(88), 0.22, "square", decay=9.0)]) * 0.7
    elif name == "gem":
        y = np.concatenate([_tone(hz(m), 0.09, "tri", decay=4.0) for m in (76, 80, 83, 88)] + [_tone(hz(88), 0.3, "tri", decay=7.0)])
    elif name == "hurt":
        t = _t(0.34)
        y = _tone(260 - 170 * (t / 0.34), 0.34, "saw", decay=4.0) * 0.7 + _noise(0.34, seed, 3000) * np.exp(-12 * t) * 0.5
    elif name == "stomp":
        t = _t(0.16)
        y = _tone(150 - 90 * (t / 0.16), 0.16, "sine", decay=14.0) + _noise(0.16, seed, 2500) * np.exp(-40 * t) * 0.5
    elif name == "win":
        y = np.concatenate([_tone(hz(m), 0.13, "square", decay=3.0) * 0.6 for m in (72, 76, 79)] + [_tone(hz(84), 0.6, "square", decay=3.5) * 0.6 + _tone(hz(79), 0.6, "tri", decay=3.5) * 0.4])
    elif name == "lose":
        y = np.concatenate([_tone(hz(m), 0.2, "tri", decay=3.0) for m in (67, 64, 60)] + [_tone(hz(55), 0.55, "tri", decay=3.0)])
    elif name == "click":
        y = _tone(880, 0.06, "square", decay=25.0) * 0.5
    elif name == "spring":
        t = _t(0.3)
        y = _tone(220 + 700 * (t / 0.3), 0.3, "tri", decay=5.0, vib=1.5)
    else:
        raise KeyError(name)
    return _fit(y * _env(len(y), attack=0.002, release=0.02), 0.8)       # todo efecto termina en cero: sin clics


SFX_NAMES = ("jump", "coin", "gem", "hurt", "stomp", "win", "lose", "click", "spring")


# ------------------------------------------------------------------------------------------------ música
def music_loop(seed: int = 0, mood: str = "bright", bpm: int = 108, bars: int = 8) -> np.ndarray:
    """Bucle de `bars` compases en 4/4: bajo, arpegio y percusión suave. Termina exactamente en un compás (empalma sin clic)."""
    r = rng(seed, "music", mood)
    root = int(r.integers(57, 63))                                          # La3…Re#4: tónica
    scale = SCALES["pent_major" if mood == "bright" else "pent_minor"]
    full = SCALES["major" if mood == "bright" else "minor"]
    progs = {"bright": [(0, 0), (5, 9), (3, 7), (4, 8)], "dark": [(0, 0), (5, 3), (6, 7), (4, 2)]}
    prog = progs.get(mood, progs["bright"])
    beat = 60.0 / bpm
    step = beat / 2                                                          # corcheas
    n_steps = bars * 8
    total = int(round(bars * 4 * beat * SR))
    mix = np.zeros(total + SR)                                               # cola extra para las notas que cruzan el final (se pliega al principio)

    def put(sig, t0, g=1.0):
        i = int(round(t0 * SR))
        mix[i:i + len(sig)] += sig * g

    for bar in range(bars):
        deg_root, deg_color = prog[bar % len(prog)]
        base = root + full[deg_root % 7] - 12
        t_bar = bar * 4 * beat
        for k, off in enumerate((0, 1.5, 2, 3.5)):                          # bajo sincopado
            put(_tone(hz(base + (7 if k == 2 else 0)), beat * 0.9, "tri", decay=3.2) * 0.55, t_bar + off * beat)
        for s in range(8):                                                   # arpegio de corcheas sobre la escala pentatónica
            idx = (int(r.integers(0, len(scale))) if s % 4 == 3 else [0, 2, 4, 2][s % 4]) % len(scale)
            m = root + 12 + full[deg_root % 7] + scale[idx] + (12 if s in (6,) else 0)
            put(_tone(hz(m), step * 1.6, "square", decay=6.0) * 0.16, t_bar + s * step)
        put(_tone(hz(root + 12 + full[deg_color % 7]), beat * 3.6, "sine", decay=0.8) * 0.12, t_bar)   # colchón suave
        for q in range(4):                                                   # percusión: bombo en 1 y 3, platillo en contratiempos
            if q % 2 == 0:
                tt = _t(0.14)
                put(_tone(120 - 70 * (tt / 0.14), 0.14, "sine", decay=18.0) * 0.7, t_bar + q * beat)
            put(_noise(0.04, seed + bar * 4 + q, 0) * np.exp(-_t(0.04) * 90) * 0.12, t_bar + q * beat + beat / 2)
    y = mix[:total].copy()
    y[:len(mix) - total] += mix[total:][:len(y)]                             # la cola se pliega al inicio: bucle continuo
    # sin clic en la costura: fundido de 3 ms a ambos lados del punto de empalme
    f = int(0.003 * SR)
    y[:f] *= np.linspace(0, 1, f)
    y[-f:] *= np.linspace(1, 0, f)
    return _fit(y, 0.6)


# ------------------------------------------------------------------------------------------------ archivos
def write_wav(path, x: np.ndarray) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(x, -1.0, 1.0) * 32767).astype("<i2")
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return p


def read_wav(path) -> np.ndarray:
    with wave.open(str(path), "rb") as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2 and w.getframerate() == SR
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float64) / 32767


def write_all(out_dir, seed: int = 0, mood: str = "bright") -> dict:
    """Escribe todos los efectos y la música en `out_dir`; devuelve {nombre: ruta relativa}."""
    out = Path(out_dir)
    files = {}
    for n in SFX_NAMES:
        write_wav(out / f"{n}.wav", sfx(n, seed))
        files[n] = f"{n}.wav"
    write_wav(out / "music.wav", music_loop(seed, mood))
    files["music"] = "music.wav"
    return files


def stats(x: np.ndarray) -> dict:
    """Medidas técnicas: pico, RMS, silencio inicial/final, recortes y salto en la costura del bucle."""
    pk = float(np.abs(x).max())
    rms = float(np.sqrt((x ** 2).mean()))
    return {"seconds": round(len(x) / SR, 3), "peak_dbfs": round(20 * np.log10(pk + 1e-12), 1), "rms_dbfs": round(20 * np.log10(rms + 1e-12), 1),
            "clipped": int((np.abs(x) >= 0.999).sum()), "seam_jump": round(float(abs(x[0] - x[-1])), 4)}
