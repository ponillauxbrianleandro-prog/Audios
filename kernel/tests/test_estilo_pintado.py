"""El ADN de pincelada de una réplica pintada se mide sobre partes+volumen: las pinceladas finas del detalle no lo mueven."""
from __future__ import annotations

import numpy as np

from kernel_ai.style import descriptores as D


def _modelo(gruesas_w, finas_w):
    st = [{"t": "brush", "l": "personaje", "st": "volumen", "k": 0, "w": w, "p": [0, 0, 40, 40, 80, 0], "a": 20} for w in gruesas_w]
    st += [{"t": "brush", "l": "personaje", "st": "detalle", "k": 0, "w": w, "p": [0, 0, 4, 4, 8, 0], "a": 2} for w in finas_w]
    return {"strokes": st}


def test_las_pinceladas_finas_no_definen_el_estilo():
    img = np.random.default_rng(0).integers(0, 255, (40, 40, 3), dtype=np.uint8)
    mask = np.ones((40, 40), bool)
    a = D.pintado(_modelo([60] * 50, [5] * 500), img, mask)
    b = D.pintado(_modelo([60] * 50, [5] * 5000), img, mask)           # 10 veces más detalle fino: mismo estilo
    assert a["pincelada_ancho"] == b["pincelada_ancho"] == 6.0
    assert b["pinceladas_finas"] == 5000 and a["pinceladas_gruesas"] == 50


def test_control_negativo_otro_volumen_si_cambia_el_estilo():
    img = np.random.default_rng(0).integers(0, 255, (40, 40, 3), dtype=np.uint8)
    mask = np.ones((40, 40), bool)
    a = D.pintado(_modelo([60] * 50, [5] * 50), img, mask)
    c = D.pintado(_modelo([200] * 50, [5] * 50), img, mask)            # pinceladas gruesas del triple de ancho
    assert D.distancia(a, c, ["pincelada_ancho"]) > 0.5
