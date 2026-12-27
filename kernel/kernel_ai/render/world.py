"""Criaturas, objetos y escenarios 2D (complementan a builders.humanoid). Todo devuelve Scene con roles de color."""
from __future__ import annotations

import math

import numpy as np

from ..core.rng import rng
from .builders import DEFAULT_PALETTE
from .sdf import Scene


def _scene(kind, p, palette):
    pal = dict(DEFAULT_PALETTE); pal.update(palette or {})
    return Scene(palette=pal, meta={"kind": kind, "params": p})


# ------------------------------------------------------------------------------------------ criaturas (vista lateral, mirando a la derecha)
SPECIES = {
    "fox":    dict(body=(0.19, 0.11), head=0.1, snout=0.085, ears="pointed", ear_len=0.115, tail="bushy", leg=0.17, fur="fur", belly="fur_light", paws="dark", tip=True, mask=True),
    "cat":    dict(body=(0.16, 0.095), head=0.1, snout=0.04, ears="pointed", ear_len=0.085, tail="long", leg=0.15, fur="fur", belly="fur_light", paws="fur_light", tip=False, mask=False),
    "dog":    dict(body=(0.19, 0.11), head=0.105, snout=0.07, ears="floppy", ear_len=0.1, tail="short", leg=0.17, fur="fur", belly="fur_light", paws="fur_light", tip=False, mask=False),
    "rabbit": dict(body=(0.14, 0.11), head=0.095, snout=0.03, ears="long", ear_len=0.2, tail="pom", leg=0.13, fur="fur_light", belly="white", paws="fur_light", tip=False, mask=False),
    "bear":   dict(body=(0.2, 0.15), head=0.115, snout=0.055, ears="round", ear_len=0.045, tail="tiny", leg=0.15, fur="earth", belly="fur", paws="earth", tip=False, mask=False),
}


def creature(p=None, palette=None, seed=0):
    q = dict(species="fox", pose="stand", facing="right", cx=0.5)
    q.update(p or {})
    sp = SPECIES[q["species"]]
    sc = _scene("creature", q, palette)
    gy = 0.86
    bw, bh = sp["body"]
    leg = sp["leg"]
    bx, by = 0.46, gy - leg - bh * 0.85
    hd = sp["head"]
    hx, hy = bx + bw * 0.88, by - bh * 0.55
    fur, belly, paws = sp["fur"], sp["belly"], sp["paws"]
    # cola
    if sp["tail"] == "bushy":
        sc.add("tail", {"type": "bezier_ribbon", "ctrl": [(bx - bw * 0.8, by - bh * 0.1), (bx - bw * 1.6, by - bh * 0.4), (bx - bw * 1.7, by - bh * 1.7), (bx - bw * 1.2, by - bh * 1.9)], "widths": [0.05, 0.13, 0.12, 0.03]}, fur, z=-6, inflate=0.05, group="tail")
        if sp["tip"]:
            sc.add("tail_tip", {"type": "circle", "c": (bx - bw * 1.2, by - bh * 1.88), "r": 0.045}, "fur_light", z=-5, inflate=0.04, group="tail")
    elif sp["tail"] == "long":
        sc.add("tail", {"type": "bezier_ribbon", "ctrl": [(bx - bw * 0.85, by), (bx - bw * 1.5, by - bh * 0.3), (bx - bw * 1.4, by - bh * 1.7), (bx - bw * 0.9, by - bh * 1.9)], "widths": [0.04, 0.04, 0.035, 0.03]}, fur, z=-6, inflate=0.03, group="tail")
    elif sp["tail"] == "short":
        sc.add("tail", {"type": "bezier_ribbon", "ctrl": [(bx - bw * 0.85, by - bh * 0.1), (bx - bw * 1.2, by - bh * 0.6), (bx - bw * 1.1, by - bh * 1.0)], "widths": [0.045, 0.04, 0.025]}, fur, z=-6, inflate=0.03, group="tail")
    elif sp["tail"] == "pom":
        sc.add("tail", {"type": "circle", "c": (bx - bw * 0.95, by - bh * 0.1), "r": 0.045}, "white", z=-6, inflate=0.045, group="tail")
    else:
        sc.add("tail", {"type": "circle", "c": (bx - bw * 0.95, by - bh * 0.2), "r": 0.03}, fur, z=-6, inflate=0.03, group="tail")
    # patas (lejanas, z menor)
    for name, dxl, z, col in (("leg_far_b", -bw * 0.55, 0, fur), ("leg_far_f", bw * 0.55, 0, fur), ("leg_near_b", -bw * 0.38, 8, fur), ("leg_near_f", bw * 0.7, 8, fur)):
        top = (bx + dxl, by + bh * 0.4)
        foot = (bx + dxl + 0.004, gy - 0.016)
        sc.add(name, {"type": "capsule", "a": top, "b": foot, "r0": 0.034, "r1": 0.026}, col, z=z, inflate=0.03, group="legs")
        sc.add(name + "_paw", {"type": "ellipse", "c": (foot[0] + 0.012, gy - 0.012), "r": (0.04, 0.02)}, paws, z=z + 1, inflate=0.02, group="legs")
    # cuerpo
    sc.add("body", {"type": "union", "items": [{"type": "ellipse", "c": (bx, by), "r": (bw, bh)}, {"type": "ellipse", "c": (bx + bw * 0.55, by - bh * 0.08), "r": (bw * 0.55, bh * 1.05)}], "k": 0.05}, fur, z=10, inflate=bh * 0.9, group="body")
    sc.add("belly", {"type": "ellipse", "c": (bx + bw * 0.05, by + bh * 0.72), "r": (bw * 0.8, bh * 0.38)}, belly, z=11, inflate=0.03, group="body")
    sc.add("chest", {"type": "ellipse", "c": (hx - hd * 0.2, hy + hd * 1.0), "r": (hd * 0.55, hd * 0.75)}, belly, z=11, inflate=0.04, group="body")
    # cabeza
    for sgn in (-1, 1):   # orejas (la lejana detrás)
        ex = hx - hd * 0.15 + sgn * hd * 0.55
        zz = 18 if sgn < 0 else 24
        if sp["ears"] == "pointed":
            sc.add(f"ear_{sgn}", {"type": "poly", "pts": [(ex - hd * 0.32, hy - hd * 0.6), (ex + hd * 0.34, hy - hd * 0.6), (ex + sgn * hd * 0.06, hy - hd * 0.6 - sp["ear_len"])], "round": 0.008}, fur, z=zz, inflate=0.03, group="ears")
            sc.add(f"ear_in_{sgn}", {"type": "poly", "pts": [(ex - hd * 0.15, hy - hd * 0.62), (ex + hd * 0.17, hy - hd * 0.62), (ex + sgn * hd * 0.05, hy - hd * 0.6 - sp["ear_len"] * 0.7)], "round": 0.004}, "dark" if sp["mask"] else "blush", z=zz + 1, inflate=0.01, group="ears")
        elif sp["ears"] == "floppy":
            sc.add(f"ear_{sgn}", {"type": "ellipse", "c": (ex - hd * 0.05, hy - hd * 0.3), "r": (hd * 0.3, sp["ear_len"] * 0.55), "rot": 12 * sgn}, "earth", z=zz, inflate=0.03, group="ears")
        elif sp["ears"] == "long":
            sc.add(f"ear_{sgn}", {"type": "ellipse", "c": (ex - hd * 0.1, hy - hd * 0.65 - sp["ear_len"] * 0.45), "r": (hd * 0.24, sp["ear_len"] * 0.55), "rot": 8 * sgn}, fur, z=zz, inflate=0.03, group="ears")
            sc.add(f"ear_in_{sgn}", {"type": "ellipse", "c": (ex - hd * 0.1, hy - hd * 0.65 - sp["ear_len"] * 0.45), "r": (hd * 0.12, sp["ear_len"] * 0.4), "rot": 8 * sgn}, "blush", z=zz + 1, inflate=0.01, group="ears")
        else:
            sc.add(f"ear_{sgn}", {"type": "circle", "c": (ex, hy - hd * 0.75), "r": sp["ear_len"]}, fur, z=zz, inflate=0.03, group="ears")
    sc.add("head", {"type": "ellipse", "c": (hx, hy), "r": (hd * 1.05, hd)}, fur, z=26, inflate=hd * 0.95, group="head")
    sc.add("snout", {"type": "ellipse", "c": (hx + hd * 0.85, hy + hd * 0.25), "r": (sp["snout"], hd * 0.42)}, belly if q["species"] != "bear" else "fur", z=27, inflate=0.03, group="head")
    sc.add("nose", {"type": "ellipse", "c": (hx + hd * 0.85 + sp["snout"] * 0.85, hy + hd * 0.1), "r": (0.014, 0.011)}, "dark", z=29, inflate=0.01, spec=0.5, group="head")
    sc.add("eye", {"type": "ellipse", "c": (hx + hd * 0.38, hy - hd * 0.12), "r": (hd * 0.13, hd * 0.17)}, "eye", z=29, inflate=0, shade=0, group="face")
    sc.add("eye_hl", {"type": "circle", "c": (hx + hd * 0.34, hy - hd * 0.2), "r": hd * 0.05}, "white", z=30, inflate=0, shade=0, group="face")
    sc.add("mouth", {"type": "bezier_ribbon", "ctrl": [(hx + hd * 0.5, hy + hd * 0.42), (hx + hd * 0.8, hy + hd * 0.5), (hx + hd * 1.0, hy + hd * 0.4)], "widths": [0.006, 0.007, 0.005]}, "dark", z=29, inflate=0, shade=0, group="face")
    if sp["mask"]:
        sc.add("cheek", {"type": "ellipse", "c": (hx + hd * 0.1, hy + hd * 0.5), "r": (hd * 0.7, hd * 0.38)}, "fur_light", z=27, inflate=0.03, group="head")
    if q["facing"] == "left":
        from .sdf import place
        sc = place(sc, 1.0, 0, 0, flip=True)
    return sc


def blob(p=None, palette=None, seed=0):
    """Criaturas redondas: slime, fantasma, hongo, pájaro."""
    q = dict(kind="slime", cx=0.5, hue="leaf")
    q.update(p or {})
    sc = _scene("blob", q, palette)
    cx, gy = q["cx"], 0.86
    k = q["kind"]
    if k == "slime":
        sc.add("body", {"type": "union", "items": [{"type": "ellipse", "c": (cx, gy - 0.17), "r": (0.27, 0.19)}, {"type": "ellipse", "c": (cx - 0.1, gy - 0.3), "r": (0.13, 0.1)},
                                                   {"type": "rbox", "c": (cx, gy - 0.07), "size": (0.5, 0.1), "round": 0.05}], "k": 0.08}, q["hue"], z=0, inflate=0.2, spec=0.5, group="body")
        sc.add("shine", {"type": "ellipse", "c": (cx - 0.12, gy - 0.3), "r": (0.045, 0.025), "rot": -25}, "white", z=5, inflate=0, shade=0, alpha=0.7, group="body")
        for sgn in (-1, 1):
            sc.add(f"eye_{sgn}", {"type": "ellipse", "c": (cx + sgn * 0.09, gy - 0.18), "r": (0.032, 0.05)}, "eye", z=6, inflate=0, shade=0, group="face")
            sc.add(f"eye_hl_{sgn}", {"type": "circle", "c": (cx + sgn * 0.09 - 0.01, gy - 0.2), "r": 0.012}, "white", z=7, inflate=0, shade=0, group="face")
        sc.add("mouth", {"type": "bezier_ribbon", "ctrl": [(cx - 0.04, gy - 0.11), (cx, gy - 0.085), (cx + 0.04, gy - 0.11)], "widths": [0.008, 0.01, 0.008]}, "eye", z=6, inflate=0, shade=0, group="face")
    elif k == "ghost":
        pts = [(cx - 0.2, gy - 0.5)]
        n = 6
        for i in range(n + 1):
            x = cx - 0.2 + 0.4 * i / n
            pts.append((x, gy - 0.05 + (0.05 if i % 2 else 0.0)))
        pts.append((cx + 0.2, gy - 0.5))
        sc.add("body", {"type": "union", "items": [{"type": "ellipse", "c": (cx, gy - 0.5), "r": (0.2, 0.2)}, {"type": "poly", "pts": pts, "round": 0.01}], "k": 0.02}, "white", z=0, inflate=0.18, spec=0.2, group="body")
        for sgn in (-1, 1):
            sc.add(f"eye_{sgn}", {"type": "ellipse", "c": (cx + sgn * 0.07, gy - 0.5), "r": (0.025, 0.04)}, "eye", z=6, inflate=0, shade=0, group="face")
        sc.add("mouth", {"type": "ellipse", "c": (cx, gy - 0.4), "r": (0.03, 0.036)}, "eye", z=6, inflate=0, shade=0, group="face")
    elif k == "mushroom":
        sc.add("stem", {"type": "rbox", "c": (cx, gy - 0.18), "size": (0.2, 0.32), "round": 0.07}, "fur_light", z=0, inflate=0.1, group="body")
        sc.add("cap", {"type": "inter", "a": {"type": "ellipse", "c": (cx, gy - 0.34), "r": (0.33, 0.26)}, "b": {"type": "rbox", "c": (cx, gy - 0.5), "size": (1.0, 0.28), "round": 0}}, "accent", z=3, inflate=0.16, spec=0.3, group="cap")
        for i, (dx, dy, r) in enumerate([(-0.15, -0.5, 0.04), (0.1, -0.56, 0.05), (0.2, -0.44, 0.03), (-0.04, -0.44, 0.028)]):
            sc.add(f"spot{i}", {"type": "circle", "c": (cx + dx, gy + dy), "r": r}, "white", z=4, inflate=0.02, group="cap")
        for sgn in (-1, 1):
            sc.add(f"eye_{sgn}", {"type": "ellipse", "c": (cx + sgn * 0.045, gy - 0.22), "r": (0.014, 0.024)}, "eye", z=6, inflate=0, shade=0, group="face")
        sc.add("mouth", {"type": "bezier_ribbon", "ctrl": [(cx - 0.025, gy - 0.16), (cx, gy - 0.14), (cx + 0.025, gy - 0.16)], "widths": [0.005, 0.006, 0.005]}, "eye", z=6, inflate=0, shade=0, group="face")
    elif k == "bird":
        sc.add("tail", {"type": "poly", "pts": [(cx - 0.18, gy - 0.3), (cx - 0.36, gy - 0.38), (cx - 0.3, gy - 0.26)], "round": 0.01}, "cloth_a", z=-2, inflate=0.02, group="tail")
        sc.add("body", {"type": "ellipse", "c": (cx, gy - 0.28), "r": (0.22, 0.2), "rot": -15}, "cloth_a", z=2, inflate=0.18, group="body")
        sc.add("belly", {"type": "ellipse", "c": (cx + 0.03, gy - 0.2), "r": (0.14, 0.12)}, "white", z=3, inflate=0.06, group="body")
        sc.add("wing", {"type": "ellipse", "c": (cx - 0.05, gy - 0.3), "r": (0.13, 0.08), "rot": -25}, "cloth_b", z=5, inflate=0.04, group="wing")
        sc.add("beak", {"type": "poly", "pts": [(cx + 0.17, gy - 0.36), (cx + 0.3, gy - 0.32), (cx + 0.17, gy - 0.28)], "round": 0.008}, "gold", z=6, inflate=0.02, group="head")
        sc.add("eye", {"type": "circle", "c": (cx + 0.1, gy - 0.38), "r": 0.022}, "eye", z=7, inflate=0, shade=0, group="face")
        sc.add("eye_hl", {"type": "circle", "c": (cx + 0.103, gy - 0.388), "r": 0.007}, "white", z=8, inflate=0, shade=0, group="face")
        for sgn in (-1, 1):
            sc.add(f"leg_{sgn}", {"type": "capsule", "a": (cx + sgn * 0.05, gy - 0.12), "b": (cx + sgn * 0.05, gy - 0.02), "r0": 0.008}, "gold", z=0, inflate=0.008, group="legs")
            sc.add(f"foot_{sgn}", {"type": "ellipse", "c": (cx + sgn * 0.05 + 0.02, gy - 0.014), "r": (0.03, 0.01)}, "gold", z=0, inflate=0.008, group="legs")
    return sc


# ------------------------------------------------------------------------------------------ objetos
def prop(p=None, palette=None, seed=0):
    q = dict(kind="tree", cx=0.5, gy=0.86)
    q.update(p or {})
    sc = _scene("prop", q, palette)
    cx, gy, k = q["cx"], q["gy"], q["kind"]
    r = rng(seed, "prop", k)
    if k == "tree":
        sc.add("trunk", {"type": "bezier_ribbon", "ctrl": [(cx, gy), (cx - 0.02, gy - 0.2), (cx + 0.01, gy - 0.42)], "widths": [0.1, 0.07, 0.05]}, "wood", z=0, inflate=0.04, group="trunk")
        for i, (dx, dy, rr) in enumerate([(-0.15, -0.48, 0.19), (0.15, -0.5, 0.18), (0.0, -0.62, 0.22), (-0.05, -0.4, 0.17), (0.12, -0.36, 0.14)]):
            sc.add(f"leaf{i}", {"type": "circle", "c": (cx + dx, gy + dy), "r": rr}, "leaf" if i % 2 == 0 else "leaf_dark", z=3 + i, inflate=rr * 0.95, group="canopy")
    elif k == "pine":
        sc.add("trunk", {"type": "rbox", "c": (cx, gy - 0.05), "size": (0.07, 0.12), "round": 0.01}, "wood", z=0, inflate=0.03, group="trunk")
        for i, (w, y0) in enumerate([(0.34, 0.1), (0.28, 0.26), (0.2, 0.42)]):
            sc.add(f"tier{i}", {"type": "poly", "pts": [(cx - w, gy - y0), (cx + w, gy - y0), (cx, gy - y0 - 0.26)], "round": 0.02}, "leaf_dark" if i % 2 == 0 else "leaf", z=2 + i, inflate=0.06, group="canopy")
    elif k == "bush":
        for i, (dx, dy, rr) in enumerate([(-0.14, -0.1, 0.12), (0.0, -0.15, 0.15), (0.15, -0.1, 0.12), (0.0, -0.06, 0.13)]):
            sc.add(f"b{i}", {"type": "circle", "c": (cx + dx, gy + dy), "r": rr}, "leaf" if i % 2 == 0 else "leaf_dark", z=i, inflate=rr * 0.95, group="bush")
    elif k == "rock":
        sc.add("rock", {"type": "poly", "pts": [(cx - 0.22, gy), (cx - 0.2, gy - 0.12), (cx - 0.08, gy - 0.22), (cx + 0.1, gy - 0.2), (cx + 0.22, gy - 0.08), (cx + 0.2, gy)], "round": 0.04}, "stone", z=0, inflate=0.1, group="rock")
        sc.add("rock2", {"type": "poly", "pts": [(cx + 0.14, gy), (cx + 0.16, gy - 0.09), (cx + 0.27, gy - 0.1), (cx + 0.3, gy)], "round": 0.025}, "stone", z=1, inflate=0.05, group="rock")
    elif k == "house":
        sc.add("walls", {"type": "rbox", "c": (cx, gy - 0.16), "size": (0.5, 0.32), "round": 0.01}, "fur_light", z=0, inflate=0.04, group="house")
        sc.add("roof", {"type": "poly", "pts": [(cx - 0.34, gy - 0.31), (cx + 0.34, gy - 0.31), (cx + 0.2, gy - 0.5), (cx - 0.2, gy - 0.5)], "round": 0.012}, "accent", z=2, inflate=0.05, group="house")
        sc.add("door", {"type": "rbox", "c": (cx, gy - 0.09), "size": (0.1, 0.18), "round": 0.03}, "wood", z=3, inflate=0.02, group="house")
        for i, dx in enumerate((-0.15, 0.15)):
            sc.add(f"win{i}", {"type": "rbox", "c": (cx + dx, gy - 0.19), "size": (0.09, 0.09), "round": 0.012}, "sky", z=3, inflate=0.015, spec=0.6, group="house")
            sc.add(f"winf{i}", {"type": "rbox", "c": (cx + dx, gy - 0.19), "size": (0.012, 0.09), "round": 0.002}, "wood", z=4, inflate=0, shade=0, group="house")
        sc.add("chimney", {"type": "rbox", "c": (cx + 0.14, gy - 0.5), "size": (0.06, 0.12), "round": 0.006}, "stone", z=-1, inflate=0.02, group="house")
    elif k == "chest":
        sc.add("base", {"type": "rbox", "c": (cx, gy - 0.1), "size": (0.38, 0.2), "round": 0.02}, "wood", z=0, inflate=0.05, group="chest")
        sc.add("lid", {"type": "inter", "a": {"type": "ellipse", "c": (cx, gy - 0.2), "r": (0.19, 0.14)}, "b": {"type": "rbox", "c": (cx, gy - 0.3), "size": (0.6, 0.2), "round": 0}}, "wood", z=1, inflate=0.06, group="chest")
        sc.add("band", {"type": "rbox", "c": (cx, gy - 0.18), "size": (0.4, 0.03), "round": 0.004}, "gold", z=2, inflate=0.01, spec=0.6, group="chest")
        sc.add("lock", {"type": "rbox", "c": (cx, gy - 0.18), "size": (0.05, 0.06), "round": 0.01}, "gold", z=3, inflate=0.02, spec=0.8, group="chest")
    elif k == "potion":
        sc.add("bottle", {"type": "union", "items": [{"type": "circle", "c": (cx, gy - 0.18), "r": 0.15}, {"type": "rbox", "c": (cx, gy - 0.4), "size": (0.09, 0.14), "round": 0.02}], "k": 0.04}, "sky", z=0, inflate=0.12, spec=0.9, alpha=0.9, group="bottle")
        sc.add("liquid", {"type": "inter", "a": {"type": "circle", "c": (cx, gy - 0.18), "r": 0.125}, "b": {"type": "rbox", "c": (cx, gy - 0.1), "size": (0.5, 0.17), "round": 0}}, q.get("liquid", "accent"), z=1, inflate=0.1, spec=0.5, group="bottle")
        sc.add("cork", {"type": "rbox", "c": (cx, gy - 0.48), "size": (0.09, 0.05), "round": 0.012}, "wood", z=2, inflate=0.02, group="bottle")
    elif k == "coin":
        sc.add("coin", {"type": "circle", "c": (cx, gy - 0.2), "r": 0.17}, "gold", z=0, inflate=0.06, spec=0.8, group="coin")
        sc.add("rim", {"type": "sub", "a": {"type": "circle", "c": (cx, gy - 0.2), "r": 0.135}, "b": {"type": "circle", "c": (cx, gy - 0.2), "r": 0.115}}, "#c9a02a", z=1, inflate=0.01, group="coin")
        sc.add("star", {"type": "poly", "pts": [(cx + 0.075 * math.sin(math.radians(a)) * (1 if i % 2 == 0 else 0.45), gy - 0.2 - 0.075 * math.cos(math.radians(a)) * (1 if i % 2 == 0 else 0.45)) for i, a in enumerate(range(0, 360, 36))], "round": 0.004}, "#c9a02a", z=1, inflate=0.01, group="coin")
    elif k == "gem":
        sc.add("gem", {"type": "poly", "pts": [(cx - 0.17, gy - 0.28), (cx - 0.09, gy - 0.4), (cx + 0.09, gy - 0.4), (cx + 0.17, gy - 0.28), (cx, gy - 0.06)], "round": 0.01}, "gem", z=0, inflate=0.08, spec=0.9, group="gem")
        sc.add("facet", {"type": "poly", "pts": [(cx - 0.09, gy - 0.4), (cx + 0.09, gy - 0.4), (cx + 0.04, gy - 0.28), (cx - 0.04, gy - 0.28)], "round": 0.004}, "white", z=1, inflate=0.01, shade=0.2, alpha=0.4, group="gem")
    elif k == "crate":
        sc.add("box", {"type": "rbox", "c": (cx, gy - 0.15), "size": (0.3, 0.3), "round": 0.012}, "wood", z=0, inflate=0.04, group="crate")
        for i, a in enumerate((-0.12, 0.12)):
            sc.add(f"plank{i}", {"type": "rbox", "c": (cx + a, gy - 0.15), "size": (0.03, 0.3), "round": 0.004}, "#6d4528", z=1, inflate=0.01, group="crate")
    elif k == "flower":
        sc.add("stem", {"type": "bezier_ribbon", "ctrl": [(cx, gy), (cx - 0.03, gy - 0.18), (cx, gy - 0.34)], "widths": [0.02, 0.018, 0.016]}, "leaf", z=0, inflate=0.01, group="flower")
        sc.add("leafL", {"type": "ellipse", "c": (cx + 0.06, gy - 0.12), "r": (0.06, 0.025), "rot": -30}, "leaf", z=1, inflate=0.01, group="flower")
        for i in range(6):
            a = math.radians(60 * i)
            sc.add(f"petal{i}", {"type": "circle", "c": (cx + math.cos(a) * 0.065, gy - 0.36 + math.sin(a) * 0.065), "r": 0.05}, "blush" if q.get("petal") is None else q["petal"], z=3, inflate=0.04, group="flower")
        sc.add("center", {"type": "circle", "c": (cx, gy - 0.36), "r": 0.04}, "gold", z=4, inflate=0.03, group="flower")
    elif k == "cloud":
        for i, (dx, dy, rr) in enumerate([(-0.16, 0, 0.1), (0.0, -0.05, 0.14), (0.17, 0.0, 0.1), (0.0, 0.03, 0.1)]):
            sc.add(f"c{i}", {"type": "circle", "c": (cx + dx, 0.4 + dy), "r": rr}, "white", z=i, inflate=rr, group="cloud")
    elif k == "sword":
        sc.add("blade", {"type": "poly", "pts": [(cx - 0.035, gy - 0.3), (cx + 0.035, gy - 0.3), (cx + 0.025, gy - 0.78), (cx, gy - 0.86), (cx - 0.025, gy - 0.78)], "round": 0.004}, "metal", z=0, inflate=0.03, spec=0.8, group="sword")
        sc.add("guard", {"type": "rbox", "c": (cx, gy - 0.27), "size": (0.2, 0.035), "round": 0.012}, "gold", z=1, inflate=0.015, spec=0.6, group="sword")
        sc.add("grip", {"type": "rbox", "c": (cx, gy - 0.17), "size": (0.04, 0.17), "round": 0.012}, "boots", z=0, inflate=0.015, group="sword")
        sc.add("pommel", {"type": "circle", "c": (cx, gy - 0.07), "r": 0.03}, "gold", z=1, inflate=0.025, spec=0.7, group="sword")
    else:
        raise ValueError(f"objeto desconocido: {k}")
    return sc


PROPS = ["tree", "pine", "bush", "rock", "house", "chest", "potion", "coin", "gem", "crate", "flower", "cloud", "sword"]
CREATURES = ["fox", "cat", "dog", "rabbit", "bear"]
BLOBS = ["slime", "ghost", "mushroom", "bird"]


# ------------------------------------------------------------------------------------------ escenarios
def ground(palette=None, level=0.82, hills=True, seed=0):
    """Suelo y colinas lejanas (partes planas, sin sombreado fuerte)."""
    sc = _scene("ground", {"level": level}, palette)
    r = rng(seed, "ground")
    if hills:
        for i, (cx, ry, rx, role) in enumerate([(0.2, 0.18, 0.5, "leaf_dark"), (0.78, 0.22, 0.55, "leaf"), (0.5, 0.12, 0.7, "grass")]):
            sc.add(f"hill{i}", {"type": "ellipse", "c": (cx, level + 0.02), "r": (rx, ry)}, role, z=-100 + i, inflate=0.1, shade=0.35, group="ground")
    sc.add("floor", {"type": "rbox", "c": (0.5, level + 0.2), "size": (1.4, 0.4), "round": 0.0}, "grass", z=-90, inflate=0.0, shade=0.0, group="ground")
    sc.add("path", {"type": "ellipse", "c": (0.5, level + 0.09), "r": (0.32, 0.05)}, "earth", z=-89, inflate=0.0, shade=0.0, alpha=0.8, group="ground")
    return sc


def sky(size_w, size_h, top="#7fc4f0", bottom="#e9f6ff"):
    """Fondo en degradado vertical como arreglo RGB (el cielo no es una parte SDF)."""
    from ..vision import color
    a, b = color.hex_to_rgb(top), color.hex_to_rgb(bottom)
    t = np.linspace(0, 1, size_h, dtype=np.float32)[:, None, None]
    return np.broadcast_to(a * (1 - t) + b * t, (size_h, size_w, 3)).copy()
