"""DSP compartido (NumPy/SciPy): limitador de pico con anticipación para cualquier número de canales."""
from __future__ import annotations

import numpy as np


def limit(y: np.ndarray, sr: int, ceiling_db: float, lookahead_s: float = 0.005, release_s: float = 0.06) -> np.ndarray:
    """Limitador de pico con anticipación: la reducción de ganancia empieza antes del pico y se suelta suavemente.
    `y` es (n, canales); la ganancia se calcula con el canal más fuerte y se aplica a todos (conserva la imagen estéreo)."""
    from scipy.ndimage import maximum_filter1d, uniform_filter1d
    y = np.asarray(y, dtype=np.float64)
    if y.ndim == 1:
        y = y[:, None]
    c = 10 ** (ceiling_db / 20)
    a = np.abs(y).max(axis=1)
    need = np.minimum(1.0, c / np.maximum(a, 1e-9))                     # ganancia necesaria muestra a muestra
    la = max(1, int(lookahead_s * sr))
    red = 1.0 - need                                                    # reducción requerida (0..1)
    red = maximum_filter1d(red, size=2 * la + 1)                        # anticipación: se aplica antes y después del pico
    red = uniform_filter1d(red, size=la)                                # ataque suave
    rel = max(1, int(release_s * sr))
    red = np.maximum(red, uniform_filter1d(maximum_filter1d(red, size=rel), size=rel // 2 + 1))   # liberación suave
    g = np.minimum(1.0, 1.0 - red)
    out = y * g[:, None]
    over = np.abs(out) > c                                              # recorte duro residual (casi nunca)
    out[over] = np.sign(out[over]) * c
    return out.astype(np.float32)
