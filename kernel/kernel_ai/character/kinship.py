"""Base compartida entre personajes: si uno nuevo tiene proporciones parecidas a otro ya entrenado (misma familia de cuerpo), reusa lo que costó trabajo en
aquel: los puntos del esqueleto que corregiste a mano y, para el 3D, el grosor medido en su vista de costado. Si no se parecen (otra altura, otro cuerpo,
un cabezón contra un fortachón) se hace desde cero. No es una red que se reentrena: es memoria de medidas, y el resultado dice qué se reusó."""
from __future__ import annotations

import dataclasses
import math

import numpy as np

from . import face as face_mod
from . import mesh3d, puppet as puppet_mod, rig
from .library import Analysis, CharacterError, Library

LIMIT = 0.09            # diferencia media de proporciones: la misma base con otra ropa, pelo o gesto ≈ 0,02–0,05; otro cuerpo ≈ 0,19–0,22 (medido)
MATCH = 0.07            # un punto corregido se pasa solo si cae a menos de esto (en alturas de cuerpo) del detectado: misma postura


def measure(a: Analysis) -> dict | None:
    """Proporciones del cuerpo, sin unidades (no cambian con el tamaño de la imagen). Solo medidas que aguantan un cambio de ropa o de gesto: el ancho
    de hombros y el reparto torso/piernas no sirven (la armadura y la cadera estimada los mueven)."""
    j, body, m = a.joints, rig.body_height(a.joints), a.mask > 0.5
    ys = np.nonzero(m.any(axis=1))[0]
    if not body or not len(ys):
        return None

    def d(p, q):
        return math.dist(j[p], j[q])

    height = ys.max() - ys.min() + 1
    low = m[int(ys.min() + 0.75 * height):int(ys.min() + 0.95 * height)].sum(axis=1)      # franja de las pantorrillas
    out = {"head": d("head_top", "neck"),
           "trunk": d("neck", "pelvis") + sum(d(f"hip_{s}", f"knee_{s}") + d(f"knee_{s}", f"ankle_{s}") for s in "LR") / 2,
           "arms": sum(d(f"shoulder_{s}", f"elbow_{s}") + d(f"elbow_{s}", f"wrist_{s}") for s in "LR") / 2}
    out = {k: round(v / body, 4) for k, v in out.items()}
    out["bulk"] = round(float(m.sum()) / body ** 2, 4)
    out["legs_wide"] = round(float(np.median(low) / height), 4) if len(low) else 0.0
    return out


def difference(a: dict, b: dict) -> float:
    """Diferencia relativa media entre dos juegos de proporciones (0 = iguales)."""
    return float(np.mean([abs(a[k] - b[k]) / max((a[k] + b[k]) / 2, 0.04) for k in a if k in b]))


def _box(mask: np.ndarray):
    ys, xs = np.nonzero(mask > 0.5)
    return float(xs.min()), float(ys.min()), float(max(1, xs.max() - xs.min())), float(max(1, ys.max() - ys.min()))


def describe(analyses: dict, main_seq: int) -> dict | None:
    """Lo que este personaje puede prestar a otros: solo lo propio (lo corregido por la persona y lo medido en sus fotos)."""
    main = analyses[main_seq]
    ratios = measure(main)
    if ratios is None:
        return None
    x0, y0, w, h = _box(main.mask)
    fixes = {n: [round((x - x0) / w, 4), round((y - y0) / h, 4)] for n, (x, y) in main.joints.items() if main.joints_source.get(n) == "vos"}
    side = next((a for a in analyses.values() if a.view == "side"), None)
    profile = mesh3d.side_profile(side) if side is not None else None
    return {"view": main.view, "ratios": ratios, "fixes": fixes, "side": None if profile is None else [round(float(v), 4) for v in profile]}


def find(lib: Library, cid: str, a: Analysis) -> dict | None:
    """El personaje ya entrenado más parecido en proporciones (y con algo para prestar), o None. Si tiene vista de costado, su grosor viene ajustado
    al volumen de este (hasta un 15 %)."""
    mine = measure(a)
    if mine is None:
        return None
    best = None
    for other in lib.headers():
        if other["id"] == cid or other["kind"] == "environment":
            continue
        try:
            base = lib.get(other["id"]).get("learned", {}).get("base")
        except CharacterError:
            continue
        if not base or base.get("view") != a.view or not (base.get("fixes") or base.get("side")):
            continue
        score = difference(mine, base["ratios"])
        if score <= LIMIT and (best is None or score < best["score"]):
            best = dict(base, id=other["id"], name=other["name"], score=round(score, 3))
    if best and best.get("side"):
        k = float(np.clip(mine["bulk"] / max(best["ratios"]["bulk"], 1e-4), 0.85, 1.15))
        best["side"] = [round(v * k, 4) for v in best["side"]]
    return best


def transfer(a: Analysis, fixes: dict) -> tuple[Analysis, list[str]]:
    """Aplica a esta imagen los puntos corregidos en el personaje base (los tuyos de acá mandan). -> (análisis, puntos usados)."""
    if not fixes:
        return a, []
    x0, y0, w, h = _box(a.mask)
    body = rig.body_height(a.joints)
    joints, source, used = dict(a.joints), dict(a.joints_source), []
    for name, (rx, ry) in fixes.items():
        if name not in joints or source.get(name) == "vos":
            continue
        p = [round(x0 + rx * w, 2), round(y0 + ry * h, 2)]
        if math.dist(p, joints[name]) <= MATCH * body:
            joints[name], source[name] = p, "base"
            used.append(name)
    if not used:
        return a, []
    pup = puppet_mod.build(a.rgb, a.mask, joints, a.net_face)
    return dataclasses.replace(a, joints=joints, joints_source=source, puppet=pup, face=face_mod.detect(pup)), used
