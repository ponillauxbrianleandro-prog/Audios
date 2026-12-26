"""Música procedural determinista (NumPy/SciPy): línea base verificable del motor para música de juego.

No usa modelos ni muestras de terceros: compone (progresión de acordes sobre una escala, bajo, arpegio, melodía y batería)
y sintetiza (osciladores aditivos de banda limitada, ADSR, reverb por convolución). Misma semilla = mismo audio, y el
audio sale en bucle perfecto: las colas de las notas y de la reverb se pliegan sobre el principio (loop sin costura).
ACE-Step 1.5 (modelo generativo) está auditado pero diferido: necesita GPU (engine/docs/AUDIO_MODELS_AUDIT.md).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy import signal

from . import dsp
from .sfx import SR, _filt

NOTE = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}
SCALES = {"major": [0, 2, 4, 5, 7, 9, 11], "minor": [0, 2, 3, 5, 7, 8, 10], "dorian": [0, 2, 3, 5, 7, 9, 10],
          "mixolydian": [0, 2, 4, 5, 7, 9, 10], "phrygian": [0, 1, 3, 5, 7, 8, 10]}

# parámetros por estilo; "parts" decide qué capas suenan. target_lufs: sonoridad integrada del bucle.
STYLES: dict[str, dict] = {
    "adventure": dict(bpm=112, key="C", mode="major", bars=8, prog=[1, 5, 6, 4], parts=["pad", "bass", "arp", "lead", "drums"],
                      lead="soft", drums="rock", reverb=0.30, target_lufs=-17.0),
    "calm":      dict(bpm=68, key="A", mode="minor", bars=8, prog=[1, 6, 3, 7], parts=["pad", "bass", "arp", "lead"],
                      lead="soft", drums=None, reverb=0.55, target_lufs=-21.0, slow=True),
    "tension":   dict(bpm=96, key="E", mode="phrygian", bars=8, prog=[1, 2, 1, 5], parts=["pad", "bass", "arp", "drums"],
                      lead="soft", drums="sparse", reverb=0.40, target_lufs=-19.0, pulse_bass=True),
    "battle":    dict(bpm=150, key="D", mode="minor", bars=8, prog=[1, 1, 6, 7], parts=["pad", "bass", "arp", "lead", "drums"],
                      lead="pulse", drums="drive", reverb=0.18, target_lufs=-15.5, pulse_bass=True, sixteenth_bass=True),
    "chiptune":  dict(bpm=132, key="G", mode="major", bars=8, prog=[1, 4, 5, 1], parts=["bass", "arp", "lead", "drums"],
                      lead="pulse", drums="chip", reverb=0.0, target_lufs=-17.0, chip=True),
}


# ----------------------------------------------------------------------------- teoría mínima
def _hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def _midi(deg: int, tonic: int, scale: list[int]) -> int:
    """Grado de escala (0 = tónica, puede ser negativo o >6) -> nota MIDI. tonic: MIDI de la tónica en la octava 4."""
    o, i = divmod(deg, 7)
    return tonic + 12 * o + scale[i]


# ----------------------------------------------------------------------------- síntesis
def _adsr(n: int, a: float, d: float, s: float, r: float) -> np.ndarray:
    na, nd, nr = max(1, int(a * SR)), max(1, int(d * SR)), max(1, int(r * SR))
    if na + nd + nr > n:                                   # nota más corta que el ADSR: se comprime
        k = n / (na + nd + nr)
        na, nd, nr = max(1, int(na * k)), max(1, int(nd * k)), max(1, int(nr * k))
    ns = max(0, n - na - nd - nr)
    e = np.concatenate([np.linspace(0, 1, na, endpoint=False), np.linspace(1, s, nd, endpoint=False), np.full(ns, s), np.linspace(s, 0, nr)])
    return np.pad(e, (0, max(0, n - len(e))))[:n]


def _t(n: int) -> np.ndarray:
    return np.arange(n) / SR


def _harm(f: float, n: int, amps: np.ndarray, detune: float = 1.0, vib: tuple[float, float] | None = None) -> np.ndarray:
    """Suma de armónicos de banda limitada con amplitudes `amps[k-1]` (aditiva: sin aliasing)."""
    kmax = int(min(len(amps), max(1, 0.45 * SR / (f * detune))))
    t = _t(n)
    ph = 2 * np.pi * f * detune * t
    if vib:                                                # vibrato: frecuencia f*(1 + depth*sin(2*pi*rate*t)) -> fase integrada
        rate, depth = vib
        ph = ph - 2 * np.pi * f * detune * depth / (2 * np.pi * rate) * np.cos(2 * np.pi * rate * t) * np.minimum(1.0, t / 0.35)
    k = np.arange(1, kmax + 1)
    return (np.sin(np.outer(ph, k)) * amps[:kmax]).sum(axis=1)


_SAW = 1.0 / np.arange(1, 25)
_TRI = np.array([(1.0 / k ** 2) * (1 if (k % 4 == 1) else -1) if k % 2 else 0.0 for k in range(1, 20)])
_SQ = np.array([1.0 / k if k % 2 else 0.0 for k in range(1, 30)])


def _pulse_amps(duty: float = 0.25, kmax: int = 30) -> np.ndarray:
    k = np.arange(1, kmax + 1)
    return np.sin(np.pi * k * duty) / k * 1.3


def _pad(f: float, n: int) -> tuple[np.ndarray, np.ndarray]:
    e = _adsr(n, 0.35, 0.4, 0.75, min(0.9, n / SR * 0.4))
    return _harm(f, n, _SAW * 0.5, 1.004) * e, _harm(f, n, _SAW * 0.5, 0.996) * e


def _bass(f: float, n: int, chip: bool = False) -> np.ndarray:
    e = _adsr(n, 0.006, 0.12, 0.55, 0.09)
    if chip:
        return _harm(f, n, _TRI * 1.0) * e * 1.4
    return (_harm(f, n, np.array([1.0, 0.35, 0.12, 0.06])) + 0.18 * _harm(f, n, _SAW)) * e


def _pluck(f: float, n: int, tau: float = 0.26, chip: bool = False) -> np.ndarray:
    t = _t(n)
    if chip:
        return _harm(f, n, _pulse_amps(0.125)) * np.exp(-t / 0.18) * _adsr(n, 0.002, 0.02, 1.0, 0.02) * 0.6
    return _harm(f, n, np.abs(_TRI) * 1.6) * np.exp(-t / tau) * _adsr(n, 0.003, 0.02, 1.0, 0.03)


def _lead(f: float, n: int, kind: str) -> np.ndarray:
    e = _adsr(n, 0.012, 0.08, 0.72, 0.12)
    if kind == "pulse":
        return _harm(f, n, _pulse_amps(0.25), vib=(5.5, 0.004)) * e * 0.7
    return _harm(f, n, np.array([1.0, 0.0, 0.28, 0.0, 0.1]), vib=(5.2, 0.005)) * e


def _kick(n: int = int(0.32 * SR)) -> np.ndarray:
    t = _t(n)
    f = 45 + 95 * np.exp(-t / 0.035)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.11)
    return x + 0.25 * np.random.default_rng(1).standard_normal(n) * np.exp(-t / 0.004)


def _snare(n: int = int(0.28 * SR)) -> np.ndarray:
    t = _t(n)
    noise = _filt(np.random.default_rng(2).standard_normal(n), "bandpass", [1400, 9000], 2) * np.exp(-t / 0.075)
    return 0.8 * noise + 0.5 * np.sin(2 * np.pi * 185 * t) * np.exp(-t / 0.05)


def _hat(open_: bool = False) -> np.ndarray:
    n = int((0.22 if open_ else 0.06) * SR)
    t = _t(n)
    return _filt(np.random.default_rng(3).standard_normal(n), "highpass", 7000, 2) * np.exp(-t / (0.09 if open_ else 0.017))


def _noise_drum(kind: str) -> np.ndarray:
    """Batería de 8 bits: ruido con decaimiento (chiptune)."""
    n = int({"kick": 0.14, "snare": 0.16, "hat": 0.05}[kind] * SR)
    t = _t(n)
    r = np.random.default_rng({"kick": 4, "snare": 5, "hat": 6}[kind])
    if kind == "kick":
        f = 40 + 120 * np.exp(-t / 0.03)
        return np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * np.exp(-t / 0.07) * 0.7
    nz = np.sign(r.standard_normal(n))
    return nz * np.exp(-t / (0.05 if kind == "snare" else 0.012)) * (0.5 if kind == "snare" else 0.35)


_DRUM_CACHE: dict = {}


def _drum(name: str) -> np.ndarray:
    if name not in _DRUM_CACHE:
        _DRUM_CACHE[name] = {"kick": _kick, "snare": _snare, "hat": lambda: _hat(False), "ohat": lambda: _hat(True),
                             "ckick": lambda: _noise_drum("kick"), "csnare": lambda: _noise_drum("snare"), "chat": lambda: _noise_drum("hat")}[name]()
    return _DRUM_CACHE[name]


# ----------------------------------------------------------------------------- composición
_RHYTHMS = [[(0, 4), (4, 2), (6, 2), (8, 4), (12, 4)], [(0, 2), (2, 2), (4, 4), (8, 2), (10, 2), (12, 4)], [(0, 6), (6, 2), (8, 8)],
            [(2, 2), (4, 2), (6, 2), (8, 2), (10, 2), (12, 4)], [(0, 3), (3, 3), (6, 2), (8, 4), (12, 2), (14, 2)], [(0, 8), (8, 4), (12, 4)]]
_ARPS = [[0, 1, 2, 3, 2, 1, 0, 1], [0, 2, 1, 3, 2, 4, 3, 1], [0, 1, 2, 1, 3, 2, 1, 2], [3, 2, 1, 0, 1, 2, 3, 4]]


def compose(style: str, seed: int, *, bars: int | None = None, bpm: float | None = None, key: str | None = None,
            mode: str | None = None, loops: int = 1) -> dict:
    """Devuelve eventos por capa y metadatos. Cada compás usa su propio RNG derivado de (semilla, compás % bars):
    repetir el bucle repite exactamente las mismas notas (condición para que loops=2 == dos veces loops=1)."""
    sp = dict(STYLES[style])
    if bars:
        sp["bars"] = int(bars)
    if bpm:
        sp["bpm"] = float(bpm)
    if key:
        sp["key"] = key
    if mode:
        sp["mode"] = mode
    scale = SCALES[sp["mode"]]
    tonic = 60 + NOTE[sp["key"]]
    nbars = sp["bars"]
    step_s = round(60.0 / sp["bpm"] / 4 * SR)                  # muestras por semicorchea (entero: bucle exacto)
    ev: dict[str, list] = {k: [] for k in ("pad", "bass", "arp", "lead", "kick", "snare", "hat", "ohat")}
    glob = np.random.default_rng([seed, 9999])
    arp_pat = _ARPS[int(glob.integers(len(_ARPS)))]
    lead_deg = 4                                              # empieza en la quinta
    drums = sp.get("drums")
    chords = []
    for bar in range(nbars * loops):
        b = bar % nbars
        base = bar * 16
        rb = np.random.default_rng([seed, b])
        if b == 0:
            lead_deg = 4
        c = sp["prog"][b % len(sp["prog"])] - 1                # grado del acorde (base 0)
        chords.append(c + 1)
        triad = [c, c + 2, c + 4]
        ev["pad"].append((base, 16, [_midi(c - 7, tonic, scale)] + [_midi(d, tonic, scale) for d in triad]))
        if "bass" in sp["parts"]:
            root = _midi(c - 14, tonic, scale)
            if sp.get("sixteenth_bass"):
                for s in range(16):
                    ev["bass"].append((base + s, 1, root if s % 4 != 3 else root + 12 if rb.random() < 0.35 else root))
            elif sp.get("pulse_bass"):
                for s in range(0, 16, 2):
                    ev["bass"].append((base + s, 2, root if s % 8 != 6 else _midi(c - 14 + 4, tonic, scale)))
            else:
                ev["bass"].append((base, 6, root))
                ev["bass"].append((base + 8, 4, root))
                ev["bass"].append((base + 12, 4, _midi(c - 14 + 4, tonic, scale) if rb.random() < 0.6 else root))
        if "arp" in sp["parts"]:
            tones = [_midi(c + k, tonic, scale) for k in (0, 2, 4, 7, 9, 11)]
            slow = sp.get("slow", False)
            stp = 4 if slow else 2
            for i, s in enumerate(range(0, 16, stp)):
                ev["arp"].append((base + s, stp, tones[arp_pat[i % len(arp_pat)] % len(tones)] + (12 if sp.get("chip") else 0)))
        if "lead" in sp["parts"] and (b >= 2 or sp.get("chip") or style == "battle"):          # la melodía entra en el compás 3
            for (s, ln) in _RHYTHMS[int(rb.integers(len(_RHYTHMS)))]:
                strong = (s % 8 == 0)
                if strong:                                      # notas fuertes: tono del acorde más cercano
                    cands = sorted([c, c + 2, c + 4, c + 7, c + 9, c + 11], key=lambda d: (abs(d + 7 - lead_deg), rb.random()))
                    lead_deg = cands[int(rb.integers(2))] + 7
                else:
                    lead_deg += int(rb.choice([-2, -1, -1, 1, 1, 2]))
                lead_deg = int(np.clip(lead_deg, 4, 13))
                ev["lead"].append((base + s, max(1, ln - (1 if ln > 2 else 0)), _midi(lead_deg, tonic, scale)))
        if drums:
            _drums(ev, drums, base, b, nbars, rb)
    return {"style": style, "seed": seed, "bpm": sp["bpm"], "key": sp["key"], "mode": sp["mode"], "bars": nbars, "loops": loops,
            "step": step_s, "events": ev, "params": sp, "chords": chords[:nbars], "scale": scale, "tonic_pc": NOTE[sp["key"]]}


def _drums(ev: dict, kind: str, base: int, b: int, nbars: int, rb) -> None:
    fill = (b == nbars - 1)
    if kind == "rock":
        for s in (0, 8):
            ev["kick"].append((base + s,))
        ev["kick"].append((base + 10,)) if rb.random() < 0.4 else None
        for s in (4, 12):
            ev["snare"].append((base + s,))
        for s in range(0, 16, 2):
            ev["hat"].append((base + s,))
    elif kind == "sparse":
        ev["kick"].append((base,))
        if b % 2 == 1:
            ev["snare"].append((base + 12,))
        for s in (6, 14):
            ev["hat"].append((base + s,))
    elif kind == "drive":
        for s in range(0, 16, 4):
            ev["kick"].append((base + s,))
        for s in (4, 12):
            ev["snare"].append((base + s,))
        for s in range(16):
            ev["hat"].append((base + s,)) if s % 2 == 0 or rb.random() < 0.5 else None
    elif kind == "chip":
        for s in (0, 6, 8):
            ev["kick"].append((base + s,))
        for s in (4, 12):
            ev["snare"].append((base + s,))
        for s in range(0, 16, 2):
            ev["hat"].append((base + s,))
    if fill:                                                    # relleno de caja en el último compás
        for s in (12, 13, 14, 15):
            ev["snare"].append((base + s,))


# ----------------------------------------------------------------------------- mezcla
def _place(buf: np.ndarray, x, start: int, pan: float = 0.0, gain: float = 1.0) -> None:
    """Suma una nota (mono o estéreo) en `buf` (n,2) con panorama de potencia constante; trunca lo que exceda el buffer."""
    if start >= len(buf):
        return
    if isinstance(x, tuple):
        l, r = x
    else:
        th = (pan + 1) * np.pi / 4
        l, r = x * np.cos(th), x * np.sin(th)
    m = min(len(l), len(buf) - start)
    buf[start:start + m, 0] += l[:m] * gain
    buf[start:start + m, 1] += r[:m] * gain


def _reverb_ir(rt60: float = 1.6, seed: int = 7) -> np.ndarray:
    n = int(rt60 * SR)
    t = _t(n)
    r = np.random.default_rng(seed)
    ir = np.stack([_filt(r.standard_normal(n), "lowpass", 5200, 2) * np.exp(-6.9 * t / rt60) for _ in range(2)], axis=1)
    ir[: int(0.012 * SR)] *= np.linspace(0, 1, int(0.012 * SR))[:, None]       # pre-retardo suave
    return ir / np.sqrt((ir ** 2).sum(axis=0, keepdims=True))


def _fold(x: np.ndarray, n: int) -> np.ndarray:
    """Pliega la cola (lo que pasa de n muestras) sobre el principio: el bucle suena continuo al repetirse."""
    y = x[:n].copy()
    for k in range(n, len(x), n):
        seg = x[k:k + n]
        y[:len(seg)] += seg
    return y


def render(style: str = "adventure", seed: int = 0, *, bars: int | None = None, bpm: float | None = None, key: str | None = None,
           mode: str | None = None, loops: int = 1, fold: bool = True, target_lufs: float | None = None) -> tuple[np.ndarray, dict]:
    """Audio estéreo float32 (n,2) a 44,1 kHz y metadatos. `fold=False` deja la cola sin plegar (control negativo de las pruebas)."""
    from . import audioqa
    song = compose(style, seed, bars=bars, bpm=bpm, key=key, mode=mode, loops=loops)
    sp, ev, st = song["params"], song["events"], song["step"]
    n_loop = song["bars"] * 16 * st * loops
    tail = int(3.2 * SR)
    total = n_loop + tail
    tracks = {k: np.zeros((total, 2)) for k in ("pad", "bass", "arp", "lead", "drums")}
    tonic = 60 + song["tonic_pc"]
    chip = bool(sp.get("chip"))
    for (s, ln, notes) in ev["pad"]:
        if "pad" not in sp["parts"]:
            break
        dur = ln * st
        for m in notes:
            _place(tracks["pad"], _pad(_hz(m), dur + int(0.9 * SR)), s * st)
    for (s, ln, m) in ev["bass"]:
        _place(tracks["bass"], _bass(_hz(m), ln * st + int(0.1 * SR), chip), s * st, 0.0)
    for i, (s, ln, m) in enumerate(ev["arp"]):
        _place(tracks["arp"], _pluck(_hz(m), max(ln * st, int(0.35 * SR)), 0.5 if sp.get("slow") else 0.24, chip), s * st, -0.3 if i % 2 else 0.3)
    for (s, ln, m) in ev["lead"]:
        _place(tracks["lead"], _lead(_hz(m), ln * st + int(0.12 * SR), sp["lead"]), s * st, 0.15)
    dk, ds, dh = ("ckick", "csnare", "chat") if chip else ("kick", "snare", "hat")
    for (s,) in ev["kick"]:
        _place(tracks["drums"], _drum(dk), s * st, 0.0, 1.0)
    for (s,) in ev["snare"]:
        _place(tracks["drums"], _drum(ds), s * st, 0.05, 0.75)
    for (s,) in ev["hat"]:
        _place(tracks["drums"], _drum(dh), s * st, 0.3, 0.35)
    for (s,) in ev["ohat"]:
        _place(tracks["drums"], _drum("ohat"), s * st, 0.3, 0.3)
    # filtros por capa (a nivel de pista: más rápido y estable que por nota)
    for ch in (0, 1):
        tracks["pad"][:, ch] = _filt(tracks["pad"][:, ch], "lowpass", 2400, 2)
        tracks["bass"][:, ch] = _filt(tracks["bass"][:, ch], "lowpass", 700 if not chip else 1800, 2)
        if not chip:
            tracks["lead"][:, ch] = _filt(tracks["lead"][:, ch], "lowpass", 6500 if sp["lead"] == "soft" else 9000, 2)
    gains = {"pad": 0.30, "bass": 0.52, "arp": 0.30, "lead": 0.36, "drums": 0.55} if not chip else \
            {"pad": 0.0, "bass": 0.5, "arp": 0.26, "lead": 0.32, "drums": 0.42}
    dry = sum(tracks[k] * gains[k] for k in tracks)
    rv = sp.get("reverb", 0.0)
    if rv > 0:
        send = (tracks["pad"] * 0.35 + tracks["arp"] * 0.55 + tracks["lead"] * 0.45) * gains["pad"] / 0.30
        ir = _reverb_ir()
        wet = np.stack([signal.fftconvolve(send[:, c], ir[:, c]) for c in (0, 1)], axis=1) * rv
        wet = wet[: total + len(ir)]
        mix = np.zeros((len(wet), 2))
        mix[:total] += dry
        mix += wet
    else:
        mix = dry
    for ch in (0, 1):                                          # 30 Hz paso alto: sin DC/rumble
        mix[:, ch] = _filt(mix[:, ch], "highpass", 30, 2)
    y = _fold(mix, n_loop) if fold else mix[:n_loop].copy()
    tgt = sp["target_lufs"] if target_lufs is None else target_lufs
    cur = audioqa.lufs(y.astype(np.float32), SR)
    gain_db = 0.0 if cur is None else tgt - cur
    for _ in range(6):                                          # ganancia al LUFS objetivo + limitador de true-peak (itera: limitar baja la sonoridad)
        z = dsp.limit(y * 10 ** (gain_db / 20), SR, -1.5 - 0.3)
        got = audioqa.lufs(z, SR)
        if got is None or abs(got - tgt) < 0.3:
            break
        gain_db += tgt - got
    meta = {"style": style, "seed": seed, "bpm": song["bpm"], "bpm_effective": round(60.0 / (4 * st / SR), 3), "key": song["key"],
            "mode": song["mode"], "bars": song["bars"], "loops": loops, "chords": song["chords"], "duration_s": round(len(z) / SR, 3),
            "target_lufs": tgt, "folded": fold, "scale_pitch_classes": sorted({(song["tonic_pc"] + s) % 12 for s in song["scale"]}),
            "tonic_pc": song["tonic_pc"], "sample_rate": SR, "generator": "kengine.music (procedural, deterministic)"}
    return z.astype(np.float32), meta


def write(style: str, out, seed: int = 0, **kw) -> dict:
    """Renderiza y escribe WAV 16 bits + `.music.json` con los metadatos."""
    import soundfile as sf
    x, meta = render(style, seed, **kw)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out), x, SR, subtype="PCM_16")
    meta["file"] = str(out)
    out.with_suffix(".music.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    return meta


# ----------------------------------------------------------------------------- análisis musical (para verificar, no para decorar)
def scale_fraction(x: np.ndarray, sr: int, scale_pcs: list[int], lo: float = 60.0, hi: float = 2000.0) -> float:
    """Fracción de la energía espectral (60 Hz-2 kHz) que cae en clases de altura de la escala. El ruido reparte parejo: 7/12 ≈ 0,58."""
    m = x.mean(axis=1) if x.ndim == 2 else x
    f, p = signal.welch(m, sr, nperseg=1 << 15)
    sel = (f >= lo) & (f <= hi)
    pc = np.round(12 * np.log2(f[sel] / 440.0) + 9).astype(int) % 12
    e = np.bincount(pc, weights=p[sel], minlength=12)
    return float(e[list(scale_pcs)].sum() / (e.sum() + 1e-30))


def beat_strength(x: np.ndarray, sr: int, bpm: float) -> dict:
    """Periodicidad rítmica en el pulso declarado: autocorrelación del flujo espectral comparada con el resto de retardos."""
    m = x.mean(axis=1) if x.ndim == 2 else x
    hop = 512
    _, _, z = signal.stft(m, sr, nperseg=1024, noverlap=1024 - hop)
    mag = np.abs(z)
    flux = np.maximum(0, np.diff(mag, axis=1)).sum(axis=0)
    flux = flux - flux.mean()
    ac = np.correlate(flux, flux, "full")[len(flux) - 1:]
    ac = ac / (ac[0] + 1e-12)
    lag = (60.0 / bpm) * sr / hop
    sel = lambda L: float(ac[int(round(L * 0.97)):int(round(L * 1.03)) + 1].max())          # noqa: E731
    at_beat = max(sel(lag), sel(2 * lag))
    other = np.median(np.abs(ac[int(lag * 0.5):int(lag * 6)]))
    return {"acf_at_beat": round(at_beat, 3), "acf_median": round(float(other), 3), "ratio": round(at_beat / (other + 1e-9), 2)}
