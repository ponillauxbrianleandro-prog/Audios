"""Otra iluminación para el mismo personaje: atardecer, noche y contraluz. En el dibujo 3D+2D se recalcula la luz sobre el volumen de la figura;
en el render de Blender cambian el sol y el ambiente."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

# dir: hacia la luz (x derecha, y arriba, z hacia la cámara); colores en multiplicadores; borde: luz de canto
LUCES = {
    "atardecer": {"dir": (-0.85, 0.25, 0.45), "luz": (1.35, 0.86, 0.54), "ambiente": (0.48, 0.38, 0.44), "fondo": (168, 104, 86), "borde": 0.15,
                  "blender": {"direccion": [-0.85, 0.3, 0.45], "color": [1.0, 0.66, 0.38], "sol": 3.0, "ambiente": 0.4, "sombras": True}},
    "noche": {"dir": (0.7, 0.6, 0.38), "luz": (0.55, 0.74, 1.18), "ambiente": (0.22, 0.27, 0.42), "fondo": (28, 34, 58), "borde": 0.3,
              "blender": {"direccion": [0.7, 0.6, 0.38], "color": [0.55, 0.7, 1.0], "sol": 1.4, "ambiente": 0.18, "sombras": True}},
    "contraluz": {"dir": (0.25, 0.55, -0.8), "luz": (1.3, 1.14, 0.9), "ambiente": (0.52, 0.5, 0.52), "fondo": (236, 214, 170), "borde": 0.9,
                  "blender": {"direccion": [0.25, 0.55, -0.8], "color": [1.0, 0.9, 0.72], "sol": 4.0, "ambiente": 0.35, "sombras": True}},
}


def normales_de_figura(figura: np.ndarray) -> np.ndarray:
    """Normales de un volumen «inflado» desde la silueta: redondo hacia los bordes, de frente en el centro."""
    d = ndi.distance_transform_edt(figura).astype(np.float32)
    radio = max(3.0, float(np.percentile(d[figura], 92)) if figura.any() else 3.0)
    alto = np.sqrt(np.clip(1.0 - (1.0 - np.clip(d / radio, 0, 1)) ** 2, 0, 1)) * radio
    alto = ndi.gaussian_filter(alto, 1.5)
    gy, gx = np.gradient(alto)
    n = np.stack([-gx, gy, np.ones_like(alto)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def iluminar(img: np.ndarray, figura: np.ndarray, nombre: str, fondo_original) -> np.ndarray:
    """`img` RGB uint8, `figura` máscara. -> la misma escena con la luz `nombre`."""
    p = LUCES[nombre]
    n = normales_de_figura(figura)
    d = np.asarray(p["dir"], np.float32)
    d /= np.linalg.norm(d)
    directa = np.clip(n @ d, 0, 1)[..., None]
    canto = (np.clip(1.0 - n[..., 2], 0, 1) ** 2)[..., None] * np.clip((n[..., :2] @ d[:2]) + 0.6, 0, 1)[..., None]
    base = img.astype(np.float32)
    luz = np.asarray(p["luz"], np.float32)
    ilum = np.asarray(p["ambiente"], np.float32) + directa * luz * 0.95
    out = base * ilum + canto * luz * p["borde"] * 150.0
    # el fondo toma el color de la hora, conservando la sombra de contacto que ya tenía
    sombra = base / np.maximum(np.asarray(fondo_original, np.float32), 1.0)
    h = img.shape[0]
    grad = np.linspace(1.12, 0.8, h, dtype=np.float32)[:, None, None]
    fondo = np.asarray(p["fondo"], np.float32) * grad * np.clip(sombra, 0, 1.05)
    out = np.where(figura[..., None], out, fondo)
    return np.clip(out, 0, 255).astype(np.uint8)


__all__ = ["LUCES", "iluminar", "normales_de_figura"]
