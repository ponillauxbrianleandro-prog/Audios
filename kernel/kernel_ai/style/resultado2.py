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


# ------------------------------------------------------------------------------------------------------------------ para la app: cualquier personaje pixel de frente
REF_ANCLAS = {"top": 20, "neck": 79, "hip": 119, "ankle": 192, "cx": 53.7, "tw": 43}          # medidas en la vaquera, para la que está dibujado el armario


def anclas(seen) -> dict:
    """Alturas de cabeza/cuello/cadera/tobillo y ancho del torso de un personaje pixel con partes (celdas de su retícula)."""
    L = D._layer(seen)
    names = list(seen.part_names)
    m = L.idx >= 0

    def part(n):
        return (seen.parts == names.index(n)) & m
    h = part("head")
    t = part("torso")
    legs = part("leg_l") | part("leg_r")
    feet = part("foot_l") | part("foot_r")
    ty, tx = np.nonzero(t)
    ly = np.nonzero(legs)[0]
    fy = np.nonzero(feet)[0]
    return {"top": int(np.nonzero(h)[0].min()), "neck": int(np.nonzero(h)[0].max()), "hip": int(ly.min()), "ankle": int(fy.min() if len(fy) else ly.max()), "cx": float(tx.mean()), "tw": int(np.ptp(tx) + 1)}


def compatible(seen, tol: float = 0.12) -> dict:
    """¿El armario (casco, chaleco, mochila, fusil…) está dibujado para un cuerpo como este? Mide cuánto se aparta de la figura de referencia (relaciones, no tamaños) y dice qué no calza."""
    a = anclas(seen)
    h_ref, h = REF_ANCLAS["ankle"] - REF_ANCLAS["top"], a["ankle"] - a["top"]
    if h < 20:
        return {"ok": False, "motivo": "el personaje es demasiado chico", "anclas": a}
    esc = h / h_ref
    rel = {"cuello": (a["neck"] - a["top"]) / h / ((REF_ANCLAS["neck"] - REF_ANCLAS["top"]) / h_ref), "cadera": (a["hip"] - a["top"]) / h / ((REF_ANCLAS["hip"] - REF_ANCLAS["top"]) / h_ref),
           "ancho_torso": (a["tw"] / h) / (REF_ANCLAS["tw"] / h_ref)}
    mal = {k: round(v, 3) for k, v in rel.items() if abs(v - 1.0) > tol}
    return {"ok": bool(not mal and 0.97 <= esc <= 1.03), "motivo": None if (not mal and 0.97 <= esc <= 1.03) else ("proporciones distintas a las del armario: " + str(mal) if mal else f"el armario está dibujado a la escala de la vaquera (alto {h_ref} celdas); este personaje mide {h}"),
            "relaciones": rel, "escala": esc, "anclas": a}


def vestir_imagen(ref, salida, trabajo) -> dict:
    """Re-viste a UN personaje pixel (la imagen `ref`): la silueta nueva, el cuerpo, las medidas y el sello. No necesita una segunda imagen."""
    from pathlib import Path

    from PIL import Image
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    a = seer.see(np.asarray(Image.open(ref).convert("RGB")))
    c = compatible(a)
    if not c["ok"]:
        return {"hecho": False, "motivo": c["motivo"], "compatibilidad": c}
    b, info = vestir(a)
    nov = novedad(b, [a])
    ctrl = novedad(solo_recoloreado(a), [a])
    prop = proporciones(a, b)
    sello = sellar(a, ref, trabajo)
    k = 4
    ia, ib = render(a), render(b)
    ys, xs = np.nonzero(D._layer(b).idx >= 0)
    y0, y1 = max(0, ys.min() - 6), min(ia.shape[0], ys.max() + 8)
    big = lambda x: np.kron(x[y0:y1], np.ones((k, k, 1), np.uint8))                       # noqa: E731
    Image.fromarray(np.concatenate([big(ia), big(ib)], 1)).save(salida / "nuevo_comparacion.png")
    doc = {"hecho": True, "reglas_de_estilo_medidas": info["reglas"]["descriptores"], "piezas_celdas": info["piezas"], "proporciones": prop, "novedad": nov,
           "control_negativo_solo_recoloreado": {kk: v for kk, v in ctrl.items() if kk.startswith("ok")}, "sello_sin_la_imagen": sello, "bitmaps": 0, "compatibilidad": c,
           "ok": bool(prop["ok"] and nov["ok"] and sello["ok"])}
    (salida / "nuevo_medidas.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return doc
