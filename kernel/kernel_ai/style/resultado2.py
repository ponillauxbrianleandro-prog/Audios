"""Orquestador del Resultado 2 (pixel): lee las dos imágenes, viste a A con `vestir` (que NO abre archivos), mide y escribe la evidencia. Este módulo sí lee imágenes; el que pinta, no."""
from __future__ import annotations

import json

import numpy as np

from ..character.replica import seer
from . import descriptores as D
from .vestir import firma, novedad, proporciones, render, sellar, solo_recoloreado, vestir


def generar(ref_a, ref_b, salida, trabajo) -> dict:
    """Resultado 2 completo: viste a A, mide proporciones, novedad y estilo, repite sin la imagen y deja PNG + JSON en `salida`."""
    from pathlib import Path

    from PIL import Image
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    a = seer.see(np.asarray(Image.open(ref_a).convert("RGB")))
    o2 = seer.see(np.asarray(Image.open(ref_b).convert("RGB")))
    b, info = vestir(a)
    da, db, d2 = D.pixel(a), D.pixel(b), D.pixel(o2)
    nov = novedad(b, [a, o2])
    ctrl = novedad(solo_recoloreado(a), [a, o2])
    prop = proporciones(a, b)
    sello = sellar(a, ref_a, trabajo)
    k = 4
    ia, ib = render(a), render(b)
    ys, xs = np.nonzero(D._layer(b).idx >= 0)
    y0, y1 = max(0, ys.min() - 6), min(ia.shape[0], ys.max() + 8)
    big = lambda x: np.kron(x[y0:y1], np.ones((k, k, 1), np.uint8))                       # noqa: E731
    Image.fromarray(np.concatenate([big(ia), big(ib)], 1)).save(salida / "resultado2_comparacion.png")
    Image.fromarray(big(ib)).save(salida / "resultado2_personaje.png")
    doc = {"reglas_de_estilo_medidas_de_A": info["reglas"]["descriptores"], "piezas_nuevas_celdas": info["piezas"], "descriptores_resultado": db,
           "distancia_de_estilo_resultado_a_A": D.distancia(da, db), "distancia_de_estilo_resultado_a_soldado": D.distancia(d2, db), "distancia_de_estilo_A_a_soldado": D.distancia(da, d2),
           "proporciones": prop, "novedad": nov, "control_negativo_solo_recoloreado": {k: v for k, v in ctrl.items() if k.startswith("ok") or k == "iou_con_cada_original"},
           "sello_sin_la_imagen": sello, "bitmaps": 0, "firma": firma(b)}
    (salida / "resultado2.json").write_text(json.dumps(doc, indent=1, default=float))
    return doc
