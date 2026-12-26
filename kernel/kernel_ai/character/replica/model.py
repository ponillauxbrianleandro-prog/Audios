"""Modelo de réplica: JSON plano (capas, paleta, partes, trazos). Sin arreglos de píxeles, sin bitmaps: `validate` lo comprueba."""
from __future__ import annotations

import hashlib
import json

import numpy as np

VERSION = 1
STAGES = ("silueta", "partes", "volumen", "detalle")           # orden de pintor
STROKE_TYPES = ("poly", "dot", "brush")                                  # polígono con huecos (relleno par-impar) y celda suelta; pintado (G3) suma curvas y toques con pincel
MAX_PALETTE = 256
TINY_LEN = 3                                                   # una pincelada de 3 px de largo o menos es «un toque» (se informa su proporción)
ONE_CELL_MAX_PIXEL_ART = 0.08                                   # trazos de una sola celda: a lo sumo el 8 % en pixel art


class ModelError(ValueError):
    pass


def stroke_cells(s: dict) -> int:
    """Celdas que cubre un trazo (si lo anotó el constructor) — para medir cuántos son de una sola celda."""
    return int(s.get("a", 0))


def compact(model: dict) -> dict:
    """Forma de guardado de una réplica pintada: las pinceladas como filas de enteros agrupadas por capa y etapa (el orden de la lista es el orden de pintura).
    Sigue siendo texto plano de números (nada de bitmaps); `expand` la devuelve a la forma de trabajo."""
    if model.get("mode") != "painted" or "brush_rows" in model:
        return model
    out = {k: v for k, v in model.items() if k != "strokes"}
    out["strokes"] = [s for s in model["strokes"] if s["t"] != "brush"]
    rows = {}
    for s in model["strokes"]:
        if s["t"] == "brush":
            rows.setdefault(s["l"], {}).setdefault(s["st"], []).append([s["k"], s.get("k2", -1), s["w"], s.get("al", 100), s.get("tx", 0)] + list(s["p"]))
    out["brush_rows"] = rows
    return out


def expand(model: dict) -> dict:
    if "brush_rows" not in model:
        return model
    out = {k: v for k, v in model.items() if k != "brush_rows"}
    strokes = list(model["strokes"])
    o = 0
    for layer, stages in model["brush_rows"].items():
        for st, rows in stages.items():
            for r in rows:
                d = {"t": "brush", "l": layer, "st": st, "k": r[0], "w": r[2], "al": r[3], "tx": r[4], "p": list(r[5:11]), "o": o, "z": 0}
                if r[1] >= 0:
                    d["k2"] = r[1]
                n = (((r[5] - r[7]) ** 2 + (r[6] - r[8]) ** 2) ** 0.5 + ((r[9] - r[7]) ** 2 + (r[10] - r[8]) ** 2) ** 0.5) / 4.0
                d["a"] = int(round(n))
                strokes.append(d)
                o += 1
    out["strokes"] = strokes
    return out


def dumps(model: dict) -> str:
    return json.dumps(compact(model), ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def loads(text: str) -> dict:
    return expand(json.loads(text))


def digest(model: dict) -> str:
    return hashlib.sha256(dumps(model).encode("utf-8")).hexdigest()


def validate(model: dict, *, pixel_art: bool = True) -> dict:
    """Comprobaciones estructurales: tipos de trazo permitidos, nada de bitmaps, límite de trazos de una celda. -> {ok, problems, stats}."""
    problems = []
    if model.get("version") != VERSION:
        problems.append("versión desconocida")
    pal = model.get("palette", [])
    if not (1 <= len(pal) <= MAX_PALETTE) or not all(isinstance(c, str) and len(c) == 7 and c[0] == "#" for c in pal):
        problems.append("paleta inválida")
    strokes = model.get("strokes", [])
    n_one = 0
    n_tiny = 0
    n_cells = 0
    for i, s in enumerate(strokes):
        if s.get("t") not in STROKE_TYPES:
            problems.append(f"trazo {i}: tipo {s.get('t')!r} no permitido")
            break
        if s["t"] == "poly":
            rings = s.get("r")
            if not rings or any((not isinstance(r, list)) or len(r) < 3 for r in rings):
                problems.append(f"trazo {i}: polígono sin anillos válidos")
                break
            for r in rings:
                if not all(isinstance(v, list) and len(v) == 2 and all(isinstance(q, (int, float)) for q in v) for v in r):
                    problems.append(f"trazo {i}: vértices no numéricos")
                    break
        elif s["t"] == "dot":
            if not (isinstance(s.get("x"), int) and isinstance(s.get("y"), int)):
                problems.append(f"trazo {i}: celda inválida")
                break
        if s["t"] == "brush":
            p = s.get("p")
            if not (isinstance(p, list) and len(p) == 6 and all(isinstance(v, int) for v in p)) or not isinstance(s.get("w"), int) or s["w"] <= 0 \
                    or not isinstance(s.get("k"), int) or not (0 <= s["k"] < (1 << 24)) or not (0 <= s.get("k2", 0) < (1 << 24)):
                problems.append(f"trazo {i}: pincelada inválida")
                break
            n_cells += int(s.get("a", 0))
            n_tiny += 1 if s.get("a", 0) <= TINY_LEN else 0
            if s.get("st") not in STAGES:
                problems.append(f"trazo {i}: etapa {s.get('st')!r} desconocida")
                break
            continue
        if not isinstance(s.get("c"), int) or not (0 <= s["c"] < max(1, len(pal))):
            problems.append(f"trazo {i}: color fuera de la paleta")
            break
        if s.get("st") not in STAGES:
            problems.append(f"trazo {i}: etapa {s.get('st')!r} desconocida")
            break
        a = stroke_cells(s)
        n_cells += a
        if s["t"] == "dot" or a <= 1:
            n_one += 1
    blob = dumps(model)
    for bad in ("base64", "data:image", "\\u0089PNG", "PNG\\r\\n", "JFIF"):
        if bad in blob:
            problems.append(f"parece traer un bitmap incrustado ({bad})")
    ratio = n_one / max(1, len(strokes))
    if pixel_art and ratio > ONE_CELL_MAX_PIXEL_ART:
        problems.append(f"{ratio * 100:.1f} % de los trazos son de una sola celda (máximo {ONE_CELL_MAX_PIXEL_ART * 100:.0f} %): es un bitmap disfrazado")
    return {"ok": not problems, "problems": problems, "stats": {"strokes": len(strokes), "one_cell": n_one, "one_cell_ratio": round(ratio, 4), "tiny_brush_ratio": round(n_tiny / max(1, len(strokes)), 4), "cells": n_cells, "json_bytes": len(blob.encode("utf-8"))}}


VISIBLE_MAX_PIXEL = {"le2": 0.15, "le4": 0.30}                    # pixel art: a lo sumo el 15 % de lo VISIBLE del personaje lo pone un trazo de ≤ 2 celdas y el 30 % uno de ≤ 4


def visible_stats(model: dict, layer: str = "personaje") -> dict:
    """Con qué trazos está hecho lo que se VE de una capa (tras pintar todo, quién es dueño de cada celda). Pixel art: fracciones de celdas visibles puestas por trazos de
    ≤ 2, ≤ 4 y ≤ 8 celdas y mediana del trazo visible; un «dominó» (regiones troceadas en trazos de 2 celdas) sale mal acá aunque pase la cuenta de trazos de una celda.
    Pintado: fracción de píxeles visibles puestos por pincelada de menos de 3 px de ancho y por una de 8 px o más."""
    from . import paint
    own, strokes = paint.visible_owners(model, layer)
    vis = own[own >= 0]
    if not vis.size:
        return {"visible": 0}
    ids, cnt = np.unique(vis, return_counts=True)
    if model.get("mode") == "painted":
        w = np.array([strokes[i].get("w", 0) / 10.0 if strokes[i]["t"] == "brush" else 99.0 for i in ids])
        tot = cnt.sum()
        return {"visible": int(tot), "ancho_le1": round(float(cnt[w <= 1.0].sum() / tot), 4), "ancho_le2_5": round(float(cnt[w <= 2.5].sum() / tot), 4),
                "ancho_lt3": round(float(cnt[w < 3].sum() / tot), 4), "ancho_ge8": round(float(cnt[w >= 8].sum() / tot), 4),
                "ancho_mediano": round(float(np.median(np.repeat(w, cnt)[:2_000_000])), 2)}
    area = np.array([max(1, int(strokes[i].get("a", 1))) for i in ids])
    tot = cnt.sum()
    return {"visible": int(tot), "le2": round(float(cnt[area <= 2].sum() / tot), 4), "le4": round(float(cnt[area <= 4].sum() / tot), 4), "le8": round(float(cnt[area <= 8].sum() / tot), 4),
            "mediana_celdas_del_trazo": int(np.median(np.repeat(area, cnt)))}


def visible_ok(stats: dict) -> list:
    return [f"{k}: {stats[k] * 100:.1f} % de lo visible (máximo {v * 100:.0f} %)" for k, v in VISIBLE_MAX_PIXEL.items() if stats.get(k, 0) > v]
