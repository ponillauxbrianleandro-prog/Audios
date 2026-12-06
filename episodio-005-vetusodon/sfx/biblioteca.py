#!/usr/bin/env python3
"""Biblioteca de sonidos CC0 (OpenGameArt, ver `INDEX.json`): lectura, recorte y variaciones para el mezclador v12.

Solo muestras sueltas de pasos, hojas, insectos, agua, fuego, masticado, tela y golpes + camas largas (viento, río, tormenta).
No se usan aves, caballos ni nada que no existiera en el Pérmico tardío. Todo a 48 kHz mono float32.

  from biblioteca import muestra, cama
  y = muestra("pasos_arena", seed=3, pitch=0.8)       # una toma al azar de la categoría, más grave
  b = cama("viento", dur=12.0, seed=1)                # fragmento largo con fundido de bucle
"""
import glob
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

AQUI = Path(__file__).resolve().parent
CC0 = AQUI / "cc0"
SR = 48000
_CACHE = {}

CATEGORIAS = {
    "pasos_hojas": ["different-steps-on-wood-stone-leaves-gravel-and-mud/leaves0*.ogg"],
    "pasos_arena": ["fantozzis-footsteps-grasssand-stone/Fantozzi-footsteps/flac/Fantozzi-Sand*.flac"],
    "pasos_piedra": ["fantozzis-footsteps-grasssand-stone/Fantozzi-footsteps/flac/Fantozzi-Stone*.flac",
                     "different-steps-on-wood-stone-leaves-gravel-and-mud/stone01.ogg"],
    "pasos_barro": ["different-steps-on-wood-stone-leaves-gravel-and-mud/mud02.ogg", "different-steps-on-wood-stone-leaves-gravel-and-mud/gravel.ogg"],
    "pasos_secos": ["footsteps-0/0*-footstep.ogg"],
    "hojas": ["20-rustles-dry-leaves/rustle/rustle*.flac"],
    "insecto": ["insect-sounds/insect[0-5].ogg"],
    "chapoteo": ["6-short-water-splashes/*.flac", "40-cc0-water-splash-slime-sfx/*.ogg"],
    "fuego": ["fire-crackling/fire-1.ogg"],
    "golpe": ["tree-chop-fall-thud/chop-tree-fall.ogg"],
    "animal": ["alien-animal-sounds/Alien animals/alien 1.wav", "alien-animal-sounds/Alien animals/alien 3.wav", "alien-animal-sounds/Alien animals/alien 4.wav",
               "alien-animal-sounds/Alien animals/alien 5.wav", "some-animal-noise/some animal noise.wav"],
}
LARGAS = {   # camas largas: (archivo, nivel de referencia)
    "viento": "mild-wind-background-noise/wind background noise 2.wav",
    "viento2": "park-ambiences/park_ambience_wind.wav",
    "rio": "park-ambiences/park_ambience_river.wav",
    "tormenta": "storm-arwen-2022/storm_arwen_2022.flac",
    "fuego_cama": "fireplace-sound-loop/fire.wav",
    "tela": "fabric-rustling/rustling.ogg",
    "masticar": "rabbit-eating/RabbitEating.wav",
    "grillos": "crickets-ambient-noise-loopable/*.mp3",
}


def _remuestrear(y, sr):
    if sr == SR:
        return y
    g = np.gcd(SR, sr)
    return signal.resample_poly(y, SR // g, sr // g).astype(np.float32)


def _leer(ruta):
    ruta = str(ruta)
    if ruta not in _CACHE:
        y, sr = sf.read(ruta, dtype="float32", always_2d=True)
        _CACHE[ruta] = _remuestrear(y.mean(1), sr).astype(np.float32)
        if len(_CACHE) > 24:
            _CACHE.pop(next(iter(_CACHE)))
    return _CACHE[ruta]


def archivos(cat):
    fs = []
    for pat in CATEGORIAS[cat]:
        fs += sorted(glob.glob(str(CC0 / pat)))
    return fs


def _pitch(y, f):
    """Cambio de velocidad (varispeed): f<1 más lento y más grave."""
    if abs(f - 1.0) < 1e-3:
        return y
    n = int(len(y) / f)
    return signal.resample(y, n).astype(np.float32) if n < 400000 else signal.resample_poly(y, 1000, int(round(1000 * f))).astype(np.float32)


def _recorte_energia(y, umbral_db=-48.0):
    a = np.abs(y)
    if a.max() < 1e-6:
        return y
    idx = np.where(a > a.max() * 10 ** (umbral_db / 20))[0]
    return y[max(0, idx[0] - 200): idx[-1] + 400]


def muestra(cat, seed=0, pitch=1.0, dur=None, pico=1.0):
    """Una toma de la categoría (elegida por `seed`), recortada al sonido, normalizada a `pico`."""
    fs = archivos(cat)
    if not fs:
        raise FileNotFoundError(cat)
    rng = np.random.default_rng(int(seed))
    y = _recorte_energia(_leer(fs[int(rng.integers(len(fs)))]))
    p = pitch * float(rng.uniform(0.94, 1.06))
    y = _pitch(y, p)
    if dur is not None:
        n = int(dur * SR)
        y = y[:n] if len(y) >= n else np.pad(y, (0, n - len(y)))
        f = min(len(y) // 4, int(0.08 * SR))
        y[-f:] *= np.linspace(1, 0, f, dtype=np.float32)
    return (y / (np.abs(y).max() + 1e-9) * pico).astype(np.float32)


def cama(nombre, dur, seed=0, pico=1.0):
    """Fragmento de `dur` s de una cama larga, con entrada/salida suaves (listo para sumar bajo)."""
    fs = sorted(glob.glob(str(CC0 / LARGAS[nombre])))
    y = _leer(fs[0])
    n = int(dur * SR)
    rng = np.random.default_rng(int(seed))
    if len(y) <= n + 1:                                                    # corta: se repite con fundido cruzado
        xf = min(int(1.0 * SR), len(y) // 3)
        sal = y.copy()
        while len(sal) < n:
            nuevo = y.copy()
            w = np.linspace(0, 1, xf, dtype=np.float32)
            sal[-xf:] = sal[-xf:] * (1 - w) + nuevo[:xf] * w
            sal = np.concatenate([sal, nuevo[xf:]])
        seg = sal[:n]
    else:
        i = int(rng.integers(0, len(y) - n))
        seg = y[i:i + n].copy()
    f = min(int(0.6 * SR), n // 4)
    seg[:f] *= np.linspace(0, 1, f, dtype=np.float32)
    seg[-f:] *= np.linspace(1, 0, f, dtype=np.float32)
    return (seg / (np.abs(seg).max() + 1e-9) * pico).astype(np.float32)


def tramo(nombre, seed=0, dur=1.0, pitch=1.0, pico=1.0):
    """Trozo corto al azar de una cama larga (por ejemplo, un bocado dentro del masticado, un frufrú de tela)."""
    fs = sorted(glob.glob(str(CC0 / LARGAS[nombre])))
    y = _leer(fs[0])
    rng = np.random.default_rng(int(seed))
    n = int(dur * SR * pitch)
    i = int(rng.integers(0, max(1, len(y) - n)))
    seg = _pitch(y[i:i + n].copy(), pitch)
    f = min(int(0.04 * SR), len(seg) // 4)
    seg[:f] *= np.linspace(0, 1, f, dtype=np.float32)
    seg[-f:] *= np.linspace(1, 0, f, dtype=np.float32)
    return (seg / (np.abs(seg).max() + 1e-9) * pico).astype(np.float32)


if __name__ == "__main__":
    for c in CATEGORIAS:
        print(f"{c:14s} {len(archivos(c)):3d} archivos", flush=True)
    for c in LARGAS:
        print(f"{c:14s} {len(glob.glob(str(CC0 / LARGAS[c])))} archivo(s)", flush=True)
    y = muestra("pasos_arena", 1, 0.8)
    print("muestra ok", len(y) / SR, "s")
    print("cama ok", len(cama("viento", 5.0, 1)) / SR, "s")
