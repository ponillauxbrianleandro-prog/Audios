"""Aleatoriedad determinista: la misma semilla + los mismos nombres dan siempre la misma secuencia."""
from __future__ import annotations

import hashlib

import numpy as np


def rng(seed: int | str = 0, *names) -> np.random.Generator:
    """Generador independiente por (semilla, nombres…). No comparte estado con otros módulos."""
    h = hashlib.sha256(("|".join([str(seed), *map(str, names)])).encode()).digest()
    return np.random.default_rng(np.random.SeedSequence(int.from_bytes(h[:16], "little")))
