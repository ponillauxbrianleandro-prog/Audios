"""Pista sonora procedural para el clip «tiempo detenido» (8,6 s, estéreo, 44,1 kHz) con los bloques de sonido del motor
(engine/core/kengine/sfx.py + dsp.py): sin modelos ni muestras de terceros, determinista por semilla.
Línea de tiempo (coincide con t1_scene.gd: T_STOP = 3,2 s, órbita hasta 7,8 s, fundido hasta 8,6 s):
  0–3,2 s   lluvia que se «ralentiza» (filtro que se cierra), zumbido grave creciente, latidos que se aceleran, tajo en cámara lenta
  3,2 s     impacto: golpe sub-grave + estallido + esquirlas; la lluvia se corta en seco (el tiempo se detiene) y queda un pitido
  3,2–7,8 s mundo congelado: colchón grave + campanitas + pasadas lentas que acompañan la órbita de cámara
  7,8–8,6 s fundido
Uso:  make_soundtrack.py OUT.wav [--seed N]"""
import argparse
import sys
from pathlib import Path

import numpy as np
from scipy import signal

ENGINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ENGINE / "core"))
from kengine import dsp, sfx  # noqa: E402

SR = sfx.SR
T_TOTAL, T_STOP, T_ORBIT_END = 8.6, 3.2, 7.8
N = int(T_TOTAL * SR)


def tt(dur):
    return np.arange(int(dur * SR)) / SR


def bp(x, lo, hi, order=2):
    return signal.sosfilt(signal.butter(order, [lo, min(hi, SR / 2 - 100)], btype="bandpass", fs=SR, output="sos"), x)


def lp(x, fc, order=4):
    return signal.sosfilt(signal.butter(order, fc, btype="lowpass", fs=SR, output="sos"), x)


def hp(x, fc, order=2):
    return signal.sosfilt(signal.butter(order, fc, btype="highpass", fs=SR, output="sos"), x)


class Bus:
    def __init__(self):
        self.b = np.zeros((N, 2), dtype=np.float64)

    def add(self, x, t0, gain=1.0, pan=0.0):
        """pan: escalar o arreglo (-1 izq … +1 der) por muestra; ley de potencia constante."""
        i = int(round(t0 * SR))
        if i >= N or i + len(x) <= 0:
            return
        a, b = max(i, 0), min(i + len(x), N)
        x = np.asarray(x, dtype=np.float64)[a - i:b - i]
        p = np.asarray(pan, dtype=np.float64)
        p = p[a - i:b - i] if p.ndim else p
        ang = (np.clip(p, -1, 1) + 1.0) * np.pi / 4
        self.b[a:b, 0] += x * gain * np.cos(ang)
        self.b[a:b, 1] += x * gain * np.sin(ang)


def stretch(x, factor):
    """Alarga (factor > 1) bajando el tono: remuestreo racional."""
    from fractions import Fraction
    f = Fraction(factor).limit_denominator(50)
    return signal.resample_poly(x, f.numerator, f.denominator)


def thump(f0=72.0, f1=38.0, dur=0.28):
    t = tt(dur)
    f = f1 + (f0 - f1) * np.exp(-t * 28)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 14)


def sweep_noise(r, t0_f, t1_f, dur, blocks=48, q=0.32):
    n = int(dur * SR)
    x = np.zeros(n)
    for i in range(blocks):
        a, b = i * n // blocks, (i + 1) * n // blocks
        fc = t0_f * (t1_f / t0_f) ** (i / max(blocks - 1, 1))
        x[a:b] = bp(r.standard_normal(b - a), fc * (1 - q), fc * (1 + q), 2)
    return x


def fm_bell(f, dur=2.6):
    t = tt(dur)
    return np.sin(2 * np.pi * f * t + 1.6 * np.sin(2 * np.pi * 2.0 * f * t) * np.exp(-4.0 * t)) * np.exp(-1.7 * t) * np.minimum(t / 0.004, 1.0)


def make_ir(r, dur=2.2, pre=0.018):
    n = int(dur * SR)
    t = np.arange(n) / SR
    ir = np.stack([r.standard_normal(n) * np.exp(-t * 3.1), r.standard_normal(n) * np.exp(-t * 3.1)], axis=1)
    ir[:, 0] = lp(ir[:, 0], 6500, 2)
    ir[:, 1] = lp(ir[:, 1], 6000, 2)
    ir = np.concatenate([np.zeros((int(pre * SR), 2)), ir])
    return ir / np.sqrt((ir ** 2).sum() / 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    r = np.random.default_rng(a.seed)
    dry, send = Bus(), Bus()

    # ---- 1) lluvia estéreo que «se ralentiza» (el filtro se cierra) y se corta en seco al detenerse el tiempo
    dur = T_STOP + 0.4
    lanes = []
    for lane in range(2):
        base = sfx.rain_loop(a.seed + lane, dur=dur)[: int(dur * SR)]
        views = [base, lp(base, 5200, 2), lp(base, 2300, 2)]
        t = tt(dur)
        w = np.clip(t / T_STOP, 0, 1)
        k1 = np.clip(1 - np.abs(w * 2 - 1), 0, 1) * 1.0           # mezcla suave entre 3 versiones cada vez más oscuras
        k0 = np.clip(1 - w * 2, 0, 1)
        k2 = np.clip(w * 2 - 1, 0, 1)
        y = views[0] * k0 + views[1] * k1 + views[2] * k2
        gate = np.where(t < T_STOP - 0.004, 1.0, np.clip(1 - (t - (T_STOP - 0.004)) / 0.004, 0, 1))
        lanes.append(y * gate * (0.55 + 0.25 * w))
    for lane, y in enumerate(lanes):
        dry.b[: len(y), lane] += y

    # ---- 2) tensión previa al golpe: zumbido grave + barrido de ruido + latidos que se aceleran
    t = tt(T_STOP)
    prog = np.clip((t - 0.6) / (T_STOP - 0.6), 0, 1)
    drone = (np.sin(2 * np.pi * 55 * t + 0.6 * np.sin(2 * np.pi * 0.23 * t)) + 0.55 * np.sin(2 * np.pi * 82.4 * t + 0.4 * np.sin(2 * np.pi * 0.31 * t))) * prog ** 1.6 * 0.20
    dry.add(drone, 0.0, 1.0, 0.0)
    sw = sweep_noise(r, 220, 7000, 2.45)
    sw *= np.clip(tt(2.45) / 2.45, 0, 1) ** 2.4
    dry.add(sw * 0.55, 0.72, 1.0, np.linspace(0.5, -0.2, len(sw)))
    send.add(sw, 0.72, 0.25, 0.0)
    for k, tb in enumerate((1.85, 2.38, 2.78, 3.0, 3.12)):
        g = 0.30 + 0.07 * k                           # latidos que se aceleran, pero siempre por debajo del impacto
        th = thump()
        dry.add(th, tb, g, 0.0)
        if tb + 0.13 < T_STOP - 0.03:                 # el latido «de respuesta» no puede sonar una vez detenido el tiempo
            dry.add(thump(62, 34, 0.24), tb + 0.13, g * 0.55, 0.0)

    # ---- 3) tajo en cámara lenta: «whoosh» del motor estirado ×3,4 (tono grave) barriendo de derecha a izquierda
    wsh = stretch(sfx.whoosh(3), 3.4)
    wsh = wsh / (np.abs(wsh).max() + 1e-9)
    env = np.sin(np.pi * np.clip(np.arange(len(wsh)) / len(wsh), 0, 1)) ** 1.2
    dry.add(wsh * env * 0.8, 0.85, 1.0, np.linspace(0.75, -0.55, len(wsh)))
    send.add(wsh * env, 0.85, 0.3, 0.0)

    # ---- 4) impacto en T_STOP: golpe sub-grave + estallido + esquirlas de vidrio, todo a la izquierda (donde cae el bruto)
    tb = tt(2.4)
    f = 32 + 62 * np.exp(-tb * 7.0)
    boom = np.cos(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tb * 2.1) * np.minimum(tb / 0.002, 1.0)   # empieza en el máximo (con 2 ms de rampa): ataque inmediato
    dry.add(boom * 1.0, T_STOP, 1.0, -0.1)
    slam = lp(r.standard_normal(int(0.06 * SR)), 520, 2) * np.exp(-tt(0.06) * 55) * np.minimum(tt(0.06) / 0.001, 1.0)
    dry.add(slam * 0.7, T_STOP, 1.0, -0.15)                     # «portazo» seco: lo que el oído sincroniza con el corte de imagen
    dry.add(sfx.hit(1), T_STOP, 1.0, -0.35)
    ex = lp(sfx.explosion(2), 2200, 2)
    dry.add(ex, T_STOP, 0.9, -0.4)
    send.add(ex, T_STOP, 0.7, -0.3)
    crack = hp(r.standard_normal(int(0.06 * SR)), 1200) * np.exp(-tt(0.06) * 75)
    dry.add(crack, T_STOP, 0.3, -0.3)
    for i in range(30):
        dt = float(r.exponential(0.32))
        fc = float(r.uniform(2300, 7600))
        ln = float(r.uniform(0.035, 0.11))
        s = bp(r.standard_normal(int(ln * SR)), fc * 0.8, fc * 1.25, 2) * np.exp(-tt(ln) * 38)
        g = 0.34 * np.exp(-dt * 1.6) * float(r.uniform(0.5, 1.0))
        pan = float(np.clip(r.normal(-0.5, 0.3), -1, 1))
        dry.add(s, T_STOP + 0.02 + dt, g, pan)
        send.add(s, T_STOP + 0.02 + dt, g * 0.8, pan)
    # pitido tras el golpe (el oído «zumba» cuando todo se detiene) + eco del impacto
    t = tt(3.0)
    ring = (np.sin(2 * np.pi * 3135 * t) + 0.3 * np.sin(2 * np.pi * 6270 * t)) * np.exp(-t * 1.35) * np.minimum(t / 0.03, 1)
    dry.add(ring * 0.035, T_STOP + 0.02, 1.0, 0.1)

    # ---- 5) mundo congelado: colchón grave (acorde de La menor con novena) y campanitas
    pad_t = tt(T_ORBIT_END + 0.5 - (T_STOP + 0.05))
    pad = np.zeros_like(pad_t)
    for fr, ga in ((110.0, 1.0), (164.81, 0.8), (220.0, 0.7), (246.94, 0.45), (329.63, 0.35)):
        for det in (-0.35, 0.0, 0.4):
            pad += ga * np.sin(2 * np.pi * (fr + det) * pad_t + r.uniform(0, 6.28))
    pad = lp(pad, 1500, 2) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.17 * pad_t - 1.2)) * np.minimum(pad_t / 1.6, 1.0)
    dry.add(pad * 0.026, T_STOP + 0.05, 1.0, np.sin(2 * np.pi * 0.05 * pad_t) * 0.35)
    send.add(pad * 0.026, T_STOP + 0.05, 0.6, 0.0)
    for tb2, fr, pn in ((4.15, 659.26, -0.45), (4.85, 987.77, 0.35), (5.7, 783.99, -0.15), (6.5, 880.0, 0.5), (7.15, 659.26, -0.3)):
        b = fm_bell(fr)
        dry.add(b, tb2, 0.07, pn)
        send.add(b, tb2, 0.11, pn)
    # pasadas lentas que acompañan la órbita de la cámara (3,6–7,8 s)
    for k, (t0, dur2, f0, f1) in enumerate(((3.6, 1.9, 380, 1500), (5.2, 2.0, 1500, 420), (6.5, 1.3, 420, 1100))):
        n2 = sweep_noise(r, f0, f1, dur2, q=0.45)
        e2 = np.sin(np.pi * np.arange(len(n2)) / len(n2)) ** 2
        pan = np.sin(np.linspace(0, np.pi, len(n2)) + k * 1.1) * 0.7
        dry.add(n2 * e2 * 0.17, t0, 1.0, pan)
        send.add(n2 * e2, t0, 0.14, pan)

    # ---- reverberación (salida de envío) y mezcla final
    ir = make_ir(r)
    wet = np.stack([signal.fftconvolve(send.b[:, c], ir[:, c])[:N] for c in range(2)], axis=1)
    mix = dry.b + wet * 0.55
    t = np.arange(N) / SR
    fade_out = np.where(t < T_ORBIT_END, 1.0, np.cos(np.clip((t - T_ORBIT_END) / (T_TOTAL - T_ORBIT_END), 0, 1) * np.pi / 2) ** 1.5)
    mix *= (np.minimum(t / 0.05, 1.0) * fade_out)[:, None]
    # sonoridad objetivo −17 LUFS integrados y techo de pico −2 dBFS (deja ≥ 1 dBTP de margen entre muestras)
    import pyloudnorm as pyln
    lufs = pyln.Meter(SR).integrated_loudness(mix.astype(np.float64))
    mix *= 10 ** ((-17.0 - lufs) / 20)
    mix = dsp.limit(mix, SR, -2.0)
    sfx.write_wav(mix, a.out)
    print("OK", a.out, "LUFS_antes", round(lufs, 2), "pico_dBFS", round(20 * np.log10(np.abs(mix).max() + 1e-12), 2))


if __name__ == "__main__":
    main()
