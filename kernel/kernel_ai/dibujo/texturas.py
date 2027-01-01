"""Texturas propias y repetibles para el personaje del juego: tejido, sarga, lona, cuero, piel y hebras de pelo.

Todo sale de cuentas (ruido periódico y ondas), sin abrir ninguna imagen. Cada material entrega (color que multiplica, relieve como mapa de normales)."""
from __future__ import annotations

import io

import numpy as np
from PIL import Image

LADO = 512


def _ruido(r: np.random.Generator, escala: float, lado: int = LADO, estira: tuple = (1.0, 1.0)) -> np.ndarray:
    """Ruido que se repite sin costura (filtrado en frecuencia), en [-1, 1]. `escala`: tamaño del grano en píxeles."""
    fy = np.fft.fftfreq(lado)[:, None] * estira[1]
    fx = np.fft.rfftfreq(lado)[None, :] * estira[0]
    filtro = np.exp(-((fx ** 2 + fy ** 2) * (escala * 2.2) ** 2))
    n = np.fft.irfft2(np.fft.rfft2(r.standard_normal((lado, lado))) * filtro, s=(lado, lado))
    n -= n.mean()
    return (n / (np.abs(n).max() + 1e-9)).astype(np.float32)


def _normales(h: np.ndarray, fuerza: float) -> np.ndarray:
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * fuerza
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * fuerza
    n = np.stack([-dx, dy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def _png(a: np.ndarray) -> bytes:
    a = (np.clip(a, 0, 1) * 255).round().astype(np.uint8)
    out = io.BytesIO()
    Image.fromarray(a).save(out, "PNG", optimize=True)
    return out.getvalue()


def _gris(v: np.ndarray) -> np.ndarray:
    return np.repeat(v[..., None], 3, 2)


def material(clase: str, semilla: int = 7) -> tuple:
    """-> (png de color, png de normales, lado de la baldosa en decímetros)."""
    r = np.random.default_rng(semilla)
    y, x = np.mgrid[0:LADO, 0:LADO].astype(np.float32) / LADO
    tau = 2 * np.pi
    if clase == "punto":
        canale = np.sin(tau * 24 * x + 0.5 * _ruido(r, 18))
        vueltas = np.abs(np.sin(tau * 40 * y + np.pi * np.sin(tau * 24 * x)))
        h = 0.75 * canale + 0.35 * vueltas + 0.25 * _ruido(r, 2) + 0.9 * _ruido(r, 40, estira=(1.0, 2.0))
        color, fuerza, baldosa = 0.90 + 0.06 * canale + 0.05 * _ruido(r, 60), 2.4, 2.2
    elif clase == "sarga":
        trama = np.sin(tau * 48 * (x + y))
        h = 0.5 * trama + 0.4 * _ruido(r, 2) + 1.4 * _ruido(r, 45, estira=(1.0, 2.5))
        color, fuerza, baldosa = 0.89 + 0.05 * trama + 0.07 * _ruido(r, 50), 2.0, 2.5
    elif clase == "lona":
        trama = np.sin(tau * 44 * x) * np.sin(tau * 44 * y)
        h = 0.6 * trama + 0.5 * _ruido(r, 2) + 1.6 * _ruido(r, 55)
        color, fuerza, baldosa = 0.87 + 0.05 * trama + 0.09 * _ruido(r, 45) + 0.04 * _ruido(r, 3), 2.2, 2.8
    elif clase == "cuero":
        grano = np.abs(_ruido(r, 6)) ** 0.5
        h = 1.4 * grano + 1.2 * _ruido(r, 40) - 0.9 * np.clip(1 - np.abs(_ruido(r, 14)) * 9, 0, 1)
        color, fuerza, baldosa = 0.80 + 0.14 * np.clip(_ruido(r, 35) + 0.3, 0, 1) + 0.06 * grano, 2.6, 2.0
    elif clase == "piel":
        poros = np.clip(-_ruido(r, 2.2) - 0.15, 0, 1)
        h = -1.5 * poros + 0.35 * _ruido(r, 6) + 0.5 * _ruido(r, 30)
        color, fuerza, baldosa = 0.965 - 0.06 * np.clip(_ruido(r, 12), 0, 1) - 0.05 * poros, 1.3, 1.6
    else:
        raise ValueError(f"material desconocido: {clase}")
    return _png(_gris(color)), _png(_normales(h, fuerza)), baldosa


def hebras(semilla: int = 11) -> bytes:
    """Una mecha vista de frente (RGBA): u = de un borde al otro, v = de la raíz a la punta. Las puntas se deshacen en pelos."""
    r = np.random.default_rng(semilla)
    ancho, alto = 128, 512
    v = np.linspace(0, 1, alto)[:, None]
    u = np.linspace(0, 1, ancho)[None, :]
    alfa = np.zeros((alto, ancho), np.float32)
    tono = np.full((alto, ancho), 0.8, np.float32)
    for _ in range(54):
        c = r.uniform(0.04, 0.96) + r.uniform(0.01, 0.05) * np.sin(v * r.uniform(3, 9) + r.uniform(0, 6.28))
        c = c + (0.5 - c) * v * r.uniform(-0.2, 0.5)
        fin = r.uniform(0.62, 1.0)
        grosor = r.uniform(0.010, 0.024) * np.clip((fin - v) / 0.25, 0, 1) ** 0.5
        a = np.clip(1.6 - np.abs(u - c) / np.maximum(grosor, 1e-4), 0, 1) * (v < fin)
        t = r.uniform(0.62, 1.0)
        tono = np.where(a > alfa, t, tono)
        alfa = np.maximum(alfa, a.astype(np.float32))
    nucleo = np.clip(1.25 - np.abs(u - 0.5) * 3.4, 0, 1) * np.clip((0.32 - v) / 0.22, 0, 1)         # junto a la raíz la mecha es maciza
    alfa = np.maximum(alfa, nucleo.astype(np.float32))
    alfa *= np.clip(v / 0.09, 0, 1) ** 0.7                                                          # la raíz nace de a poco: sin canto recto
    return _png(np.concatenate([_gris(tono), alfa[..., None]], 2))


def caja(V: np.ndarray, F: np.ndarray, baldosa: float) -> tuple:
    """UV por proyección en caja (cada cara por su eje dominante) -> (índice de vértice original, F nuevo, uv)."""
    n = np.abs(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]))
    eje = n.argmax(1)
    clave = F.astype(np.int64) * 3 + eje[:, None]
    unicos, F2 = np.unique(clave, return_inverse=True)
    idx, e = unicos // 3, unicos % 3
    plano = np.array([[2, 1], [0, 2], [0, 1]])[e]
    uv = np.take_along_axis(V[idx], plano, 1) / baldosa
    return idx, F2.reshape(-1, 3), uv.astype(np.float32)
