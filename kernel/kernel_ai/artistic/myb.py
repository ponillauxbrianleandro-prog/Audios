"""Lee pinceles de MyPaint (.myb, CC0) y los traduce al pincel de Kernel.

La traducción es APROXIMADA: MyPaint estampa toques (dabs) cuya forma cambia con presión y velocidad; Kernel dibuja la pincelada
entera como una curva. Se traducen dureza, opacidad, arrastre del color, forma elíptica, desorden y tamaño; las dinámicas no."""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np

from .brush import BrushSpec

CARPETA = Path(__file__).with_name("pinceles")


@lru_cache(maxsize=None)
def cargar(nombre: str) -> tuple:
    """-> (BrushSpec, ancho en px que trae el pincel)."""
    d = json.loads((CARPETA / f"{nombre}.myb").read_text(encoding="utf-8"))["settings"]

    def v(clave, si_falta=0.0):
        return float(d.get(clave, {}).get("base_value", si_falta))

    dureza, desorden, forma = v("hardness", 0.8), v("offset_by_random"), v("elliptical_dab_ratio", 1.0)
    plano = float(np.clip((forma - 1.0) / 6.0, 0.0, 1.0))
    seco = v("dabs_per_basic_radius") >= 3 and v("smudge") == 0 and v("radius_by_random") > 0
    spec = BrushSpec(name=f"myb:{nombre}",
                     hardness=float(np.clip(dureza, 0.05, 1.0)),
                     flat=plano,
                     bristle=0.65 if plano > 0.5 else (0.45 if seco else 0.0),
                     grain=float(np.clip(desorden * 0.45 + max(0.0, 0.5 - dureza), 0.0, 0.85)),
                     dry=0.5 if seco and dureza < 0.5 else 0.0,
                     mix=float(np.clip(v("smudge") * 0.6, 0.0, 0.6)),
                     edge_noise=float(np.clip(desorden / 2.0 + v("radius_by_random") + v("tracking_noise"), 0.0, 0.8)),
                     flow=float(np.clip(v("opaque", 1.0), 0.2, 1.0)))
    return spec, 2.0 * math.exp(v("radius_logarithmic", 1.0))
