"""Color: sRGB <-> OKLab/OKLCH (Björn Ottosson, dominio público). Todo el análisis de color de Kernel se hace en OKLab,
donde la distancia euclídea se parece a la diferencia percibida. Entradas/salidas en float32; RGB en [0,1]."""
from __future__ import annotations

import numpy as np

_M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                [0.2119034982, 0.6806995451, 0.1073969566],
                [0.0883024619, 0.2817188376, 0.6299787005]], np.float32)
_M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                [1.9779984951, -2.4285922050, 0.4505937099],
                [0.0259040371, 0.7827717662, -0.8086757660]], np.float32)
_M2I = np.linalg.inv(_M2.astype(np.float64)).astype(np.float32)
_M1I = np.linalg.inv(_M1.astype(np.float64)).astype(np.float32)


def srgb_to_linear(c):
    c = np.asarray(c, np.float32)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(np.float32)


def linear_to_srgb(c):
    c = np.clip(np.asarray(c, np.float32), 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055).astype(np.float32)


def rgb_to_oklab(rgb):
    """(...,3) sRGB [0,1] -> (...,3) OKLab (L en [0,1], a/b ≈ [-0.4,0.4])."""
    lin = srgb_to_linear(rgb)
    lms = np.cbrt(lin @ _M1.T)
    return (lms @ _M2.T).astype(np.float32)


def oklab_to_rgb(lab, clip=True):
    lab = np.asarray(lab, np.float32)
    lms = (lab @ _M2I.T) ** 3
    lin = lms @ _M1I.T
    rgb = linear_to_srgb(lin)
    return np.clip(rgb, 0, 1) if clip else rgb


def in_gamut(lab, eps=1e-4):
    lab = np.asarray(lab, np.float32)
    lin = ((lab @ _M2I.T) ** 3) @ _M1I.T
    return np.all((lin >= -eps) & (lin <= 1 + eps), axis=-1)


def to_oklch(lab):
    lab = np.asarray(lab, np.float32)
    C = np.hypot(lab[..., 1], lab[..., 2])
    h = np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % 360.0
    return np.stack([lab[..., 0], C, h], -1).astype(np.float32)


def from_oklch(lch):
    lch = np.asarray(lch, np.float32)
    h = np.radians(lch[..., 2])
    return np.stack([lch[..., 0], lch[..., 1] * np.cos(h), lch[..., 1] * np.sin(h)], -1).astype(np.float32)


def delta_e(a, b):
    """Distancia OKLab ×100 (≈ 1 es apenas perceptible, ≈ 10 es claramente otro color)."""
    return 100.0 * np.linalg.norm(np.asarray(a, np.float32) - np.asarray(b, np.float32), axis=-1)


def luminance(rgb):
    """Luminancia relativa (sRGB lineal) para contraste y sombreado."""
    lin = srgb_to_linear(rgb)
    return (lin @ np.array([0.2126, 0.7152, 0.0722], np.float32)).astype(np.float32)


def hex_to_rgb(h: str):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255.0


def rgb_to_hex(rgb) -> str:
    v = np.clip(np.round(np.asarray(rgb, np.float32) * 255), 0, 255).astype(int)
    return "#{:02x}{:02x}{:02x}".format(*v[:3])
