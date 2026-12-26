"""Modelo de réplica: JSON plano (capas, paleta, partes, trazos). Sin arreglos de píxeles, sin bitmaps: `validate` lo comprueba."""
from __future__ import annotations

import hashlib
import json

VERSION = 1
STAGES = ("silueta", "partes", "volumen", "detalle")           # orden de pintor
STROKE_TYPES = ("poly", "dot")                                  # polígono con huecos (relleno par-impar) y celda suelta; pintado (G3) suma curvas y toques con pincel
MAX_PALETTE = 256
ONE_CELL_MAX_PIXEL_ART = 0.08                                   # trazos de una sola celda: a lo sumo el 8 % en pixel art


class ModelError(ValueError):
    pass


def stroke_cells(s: dict) -> int:
    """Celdas que cubre un trazo (si lo anotó el constructor) — para medir cuántos son de una sola celda."""
    return int(s.get("a", 0))


def dumps(model: dict) -> str:
    return json.dumps(model, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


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
    return {"ok": not problems, "problems": problems, "stats": {"strokes": len(strokes), "one_cell": n_one, "one_cell_ratio": round(ratio, 4), "cells": n_cells, "json_bytes": len(blob.encode("utf-8"))}}
