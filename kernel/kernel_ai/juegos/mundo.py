"""Viste un juego 3D ya exportado con el mundo realista: recursos libres (si se pueden bajar) + vegetación propia. Queda en `art/mundo/`."""
from __future__ import annotations

import os
import wave
from pathlib import Path

import numpy as np

from ..research import recursos
from . import vegetacion


def pide_dibujo_animado(textos: list[str]) -> bool:
    t = " ".join(textos).lower()
    return any(k in t for k in ("dibujo animado", "cartoon", "cel shading", "toon", "low poly", "bajo poligonaje", "pixel"))


def ambiente(ruta: Path, semilla: int = 7, segundos: float = 24.0, frecuencia: int = 22050) -> Path:
    """Sonido del lugar, sintetizado: viento con ráfagas y cantos de pájaros. El final se funde con el principio para que el bucle no se note."""
    r = np.random.default_rng(semilla)
    n, cola = int(segundos * frecuencia), int(2.0 * frecuencia)
    total = n + cola
    t = np.arange(total) / frecuencia
    # viento: ruido filtrado en graves, con ráfagas lentas
    espectro = np.fft.rfft(r.standard_normal(total))
    f = np.fft.rfftfreq(total, 1.0 / frecuencia)
    viento = np.fft.irfft(espectro / (1.0 + (f / 320.0) ** 2) * (f / (f + 60.0)), total)
    viento /= np.abs(viento).max()
    rafaga = 0.55 + 0.25 * np.sin(2 * np.pi * t / 7.3) + 0.20 * np.sin(2 * np.pi * t / 3.1 + 1.7)
    onda = 0.22 * viento * rafaga
    # pájaros: frases cortas de silbidos que suben y bajan, a distintas distancias
    for _ in range(int(segundos * 0.5)):
        inicio = r.uniform(0, segundos - 1.5)
        base, fuerza = r.uniform(2300, 4800), r.uniform(0.025, 0.09)
        for k in range(int(r.integers(2, 6))):
            largo = r.uniform(0.05, 0.14)
            m = int(largo * frecuencia)
            i = int((inicio + k * r.uniform(0.11, 0.2)) * frecuencia)
            if i + m >= total:
                break
            u = np.linspace(0, 1, m)
            fi = base * (1 + r.uniform(-0.25, 0.25) * u + 0.06 * np.sin(2 * np.pi * r.uniform(2, 7) * u))
            onda[i:i + m] += fuerza * np.sin(2 * np.pi * np.cumsum(fi) / frecuencia) * np.sin(np.pi * u) ** 2
    mezcla = np.linspace(0, 1, cola)
    onda[:cola] = onda[:cola] * mezcla + onda[n:] * (1 - mezcla)
    onda = np.clip(onda[:n], -1, 1)
    Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(frecuencia)
        w.writeframes((onda * 32000).astype("<i2").tobytes())
    return Path(ruta)


def vestir(carpeta: Path, textos: list[str], *, semilla: int = 7, progress=None) -> dict:
    """-> {"cielo", "modelos", "propios", "faltan"}. `KERNEL_SIN_RECURSOS=1` no baja nada (pruebas y equipos sin red)."""
    P = progress or (lambda *_: None)
    t = " ".join(textos).lower()
    cielo = "tarde" if any(k in t for k in ("atardecer", "ocaso", "tarde", "sunset")) else ("nublado" if any(k in t for k in ("nublado", "lluvia", "niebla", "overcast")) else "dia")
    if os.environ.get("KERNEL_SIN_RECURSOS"):
        bajado = {"modelos": {}, "suelos": {}, "cielo": None, "faltan": {"todo": "sin recursos por pedido"}}
    else:
        bajado = recursos.mundo(cielo, progress=lambda f, m: P(0.6 * f, m))
    cat = vegetacion.preparar(Path(carpeta) / "art" / "mundo", bajado["modelos"], suelos=bajado["suelos"], cielo=bajado["cielo"], semilla=semilla,
                              progress=lambda f, m: P(0.6 + 0.4 * f, m))
    ambiente(Path(carpeta) / "art" / "mundo" / "ambiente.wav", semilla)
    piezas = [x for k, v in cat.items() if k != "_" for x in v]
    return {"cielo": bool(bajado["cielo"]), "modelos": sum(not x["propio"] for x in piezas), "propios": sum(x["propio"] for x in piezas), "faltan": bajado["faltan"],
            "licencia": recursos.LICENCIA}
