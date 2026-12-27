"""Movimiento secundario: lo que cuelga del cuerpo (pelo largo, coleta, trenza) no se mueve pegado a la cabeza: se queda atrás cuando la cabeza acelera y rebota.

Se simula un resorte amortiguado por eje (adelante-atrás y de costado) empujado por la aceleración de la cabeza que da el esqueleto; el ciclo se corre varias veces para que
el último cuadro empalme con el primero. Sale en la pose como `hair_swing` y `hair_side` (grados), que usa `wardrobe.add_hair`. Es una función pura de la ficha y las poses."""
from __future__ import annotations

import math

import numpy as np

from . import skeleton

SWINGERS = ("medium", "long", "wavy_long", "bob", "ponytail", "pigtails", "braid", "curly")
FPS = 12.0                       # cuadros por segundo por omisión: fija cuánto «tiempo» pasa entre cuadros (cada clip pasa el suyo)
STIFF, DAMP = 150.0, 9.5         # resorte algo flojo y con rebote (≈ 2 oscilaciones por segundo, amortiguación ~0,4)
GAIN = 85.0                      # grados de balanceo por m/s² de aceleración de la cabeza
MAX_DEG = 26.0


def head_track(card: dict, poses: list) -> np.ndarray:
    """Posición de la cabeza (metros relativos a la altura 1) en cada cuadro, en el marco del personaje (antes de girar la vista)."""
    return np.stack([skeleton.solve(card, p).J["head"] for p in poses]).astype(np.float64)


def _spring(target: np.ndarray, loop: bool, fps: float = FPS) -> np.ndarray:
    """Sigue `target` (n,) con un resorte amortiguado, a 4 subpasos por cuadro; si el clip es un ciclo se simulan 4 vueltas y se toma la última."""
    n = len(target)
    x = v = 0.0
    dt = 1.0 / fps / 4
    out = np.zeros(n)
    for lap in range(4 if loop else 1):
        for i in range(n):
            for _ in range(4):
                a = STIFF * (target[i] - x) - DAMP * v
                v += a * dt
                x += v * dt
            if lap == (3 if loop else 0):
                out[i] = x
    return out


def add_hair_swing(card: dict, poses: list, loop: bool = True, fps: float = FPS) -> list:
    """Agrega `hair_swing` / `hair_side` a cada pose (si el peinado cuelga). `fps` = cuadros por segundo con que se va a reproducir el clip. Devuelve las mismas poses."""
    if card["hair"]["style"] not in SWINGERS or len(poses) < 3:
        return poses
    h = head_track(card, poses) * 1.0
    n = len(h)
    # aceleración con diferencias finitas centrales (en bucle si el clip cierra el ciclo)
    idx = np.arange(n)
    prev = h[(idx - 1) % n] if loop else h[np.maximum(idx - 1, 0)]
    nxt = h[(idx + 1) % n] if loop else h[np.minimum(idx + 1, n - 1)]
    acc = (nxt - 2 * h + prev) * fps * fps * 1.7              # alturas de personaje → metros (≈1,7 m)
    fwd = np.clip(GAIN * acc[:, 2] / 9.8, -MAX_DEG, MAX_DEG)      # adelante (+z) → el pelo se queda atrás
    side = np.clip(-GAIN * acc[:, 0] / 9.8, -MAX_DEG, MAX_DEG)
    # un poco de caída constante hacia atrás con el movimiento vertical (el pelo «cae» más tarde que la cabeza)
    fwd = fwd + np.clip(GAIN * 0.25 * acc[:, 1] / 9.8, -8, 8)
    sw, sd = _spring(fwd, loop, fps), _spring(side, loop, fps)
    for p, a, b in zip(poses, sw, sd):
        p["hair_swing"] = round(float(np.clip(a, -MAX_DEG, MAX_DEG)), 3)
        p["hair_side"] = round(float(np.clip(b, -MAX_DEG, MAX_DEG)), 3)
    return poses
