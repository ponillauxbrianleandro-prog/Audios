"""kchar: personajes humanoides modulares y compactos (hombros anchos, pecho prominente, equipo exagerado).

spec = {scale, palette{armor,cloth,accent,skin,metal,glow}, helmet: visor|mask|cap|none, backpack: bool,
        weapon: sword|staff|none, shoulder: 1.0, chest: 1.0, head: 1.0}
Devuelve {armature, body, bones}. Un solo mesh con piel rígida + 1 armadura = personaje barato en dibujo.
"""
import math

import kb
from mathutils import Vector

DEFAULT_PALETTE = {"armor": "#5d6b5b", "cloth": "#8a6d4b", "accent": "#d9782b", "skin": "#3a3a40", "metal": "#8c9096", "glow": "#3de0c4"}


def _bones(s, shoulder):
    sx, hx = 0.27 * shoulder, 0.10
    B = [("root", None, (0, 0, 0), (0, 0, 0.1 * s)),
         ("hips", "root", (0, 0, 0.58 * s), (0, 0, 0.70 * s)),
         ("spine", "hips", (0, 0, 0.70 * s), (0, 0, 0.84 * s)),
         ("chest", "spine", (0, 0, 0.84 * s), (0, 0, 0.98 * s)),
         ("neck", "chest", (0, 0, 0.98 * s), (0, 0, 1.04 * s)),
         ("head", "neck", (0, 0, 1.04 * s), (0, 0, 1.28 * s))]
    for side, sg in ((".L", 1), (".R", -1)):
        B += [("upper_arm" + side, "chest", (sg * sx * s, 0, 0.93 * s), (sg * sx * s, 0, 0.69 * s)),
              ("forearm" + side, "upper_arm" + side, (sg * sx * s, 0, 0.69 * s), (sg * sx * s, 0, 0.47 * s)),
              ("hand" + side, "forearm" + side, (sg * sx * s, 0, 0.47 * s), (sg * sx * s, 0, 0.38 * s)),
              ("thigh" + side, "hips", (sg * hx * s, 0, 0.58 * s), (sg * hx * s, 0, 0.34 * s)),
              ("shin" + side, "thigh" + side, (sg * hx * s, 0, 0.34 * s), (sg * hx * s, 0, 0.11 * s)),
              ("foot" + side, "shin" + side, (sg * hx * s, 0, 0.11 * s), (sg * hx * s, -0.12 * s, 0.04 * s))]
    return B


def build_humanoid(spec=None, name="Char"):
    spec = {**{"scale": 1.0, "helmet": "visor", "backpack": True, "weapon": "sword", "shoulder": 1.0, "chest": 1.0, "head": 1.0}, **(spec or {})}
    s, shoulder, chest, hs = spec["scale"], spec["shoulder"], spec["chest"], spec["head"]
    pal = {**DEFAULT_PALETTE, **spec.get("palette", {})}
    M = {k: kb.mat(f"{name}_{k}", kb.hex2rgb(v), rough=0.55 if k in ("metal",) else 0.8, metal=0.6 if k == "metal" else 0.0,
                   emit=kb.hex2rgb(v) if k == "glow" else None, emit_strength=2.0) for k, v in pal.items()}
    arm = kb.make_armature(name + "_Rig", _bones(s, shoulder))
    P = []  # (objeto, hueso)

    def add(ob, bone):
        P.append((ob, bone))

    # --- pelvis, cinturón y torso (hombros anchos, pecho prominente)
    add(kb.box("pelvis", (0.30 * s, 0.20 * s, 0.14 * s), (0, 0, 0.64 * s), bevel=0.03 * s, material=M["cloth"], smooth=True), "hips")
    add(kb.cylinder("belt", 0.165 * s, 0.165 * s, 0.05 * s, (0, 0, 0.70 * s), material=M["metal"], segments=16), "hips")
    add(kb.box("buckle", (0.07 * s, 0.03 * s, 0.05 * s), (0, -0.165 * s, 0.70 * s), bevel=0.01 * s, material=M["accent"]), "hips")
    add(kb.box("torso", (0.46 * shoulder * s, 0.27 * chest * s, 0.30 * s), (0, 0, 0.84 * s), bevel=0.05 * s, material=M["cloth"], smooth=True, seg=3), "chest")
    add(kb.box("chest_plate", (0.38 * shoulder * s, 0.07 * s, 0.22 * s), (0, -0.15 * chest * s, 0.87 * s), bevel=0.03 * s, material=M["armor"], smooth=True, seg=3), "chest")
    add(kb.box("chest_stripe", (0.30 * shoulder * s, 0.012 * s, 0.035 * s), (0, -0.188 * chest * s, 0.90 * s), material=M["accent"]), "chest")
    add(kb.cylinder("neck", 0.055 * s, 0.06 * s, 0.09 * s, (0, 0, 1.0 * s), material=M["skin"]), "neck")
    # --- cabeza y casco
    hz = 1.12 * s
    add(kb.ellipsoid("head", (0.165 * hs * s,) * 2 + (0.16 * hs * s,), (0, 0, hz), material=M["skin"]), "head")
    if spec["helmet"] == "visor":
        add(kb.ellipsoid("helmet", (0.19 * hs * s, 0.19 * hs * s, 0.15 * hs * s), (0, 0.005 * s, hz + 0.045 * s), material=M["armor"], seg=(16, 10)), "head")
        add(kb.box("visor", (0.20 * hs * s, 0.07 * s, 0.065 * s), (0, -0.155 * hs * s, hz + 0.01 * s), bevel=0.02 * s, material=M["glow"], smooth=True), "head")
        add(kb.box("helmet_crest", (0.035 * s, 0.22 * s, 0.05 * s), (0, 0.0, hz + 0.19 * hs * s), bevel=0.012 * s, material=M["accent"], smooth=True), "head")
    elif spec["helmet"] == "mask":
        add(kb.ellipsoid("hood", (0.185 * hs * s, 0.18 * hs * s, 0.17 * hs * s), (0, 0.01 * s, hz + 0.02 * s), material=M["cloth"]), "head")
        add(kb.box("mask", (0.15 * hs * s, 0.04 * s, 0.11 * s), (0, -0.165 * hs * s, hz - 0.02 * s), bevel=0.015 * s, material=M["metal"], smooth=True), "head")
        add(kb.box("eyes", (0.12 * hs * s, 0.012 * s, 0.025 * s), (0, -0.19 * hs * s, hz + 0.005 * s), material=M["glow"]), "head")
    elif spec["helmet"] == "cap":
        add(kb.ellipsoid("cap", (0.175 * hs * s, 0.175 * hs * s, 0.09 * hs * s), (0, 0, hz + 0.09 * s), material=M["accent"]), "head")
        add(kb.box("brim", (0.18 * hs * s, 0.10 * s, 0.015 * s), (0, -0.19 * hs * s, hz + 0.075 * s), bevel=0.006 * s, material=M["accent"]), "head")
    # --- mochila y equipo
    if spec["backpack"]:
        add(kb.box("backpack", (0.32 * s, 0.15 * s, 0.34 * s), (0, 0.21 * chest * s, 0.84 * s), bevel=0.03 * s, material=M["armor"], smooth=True), "chest")
        add(kb.cylinder("bedroll", 0.06 * s, 0.06 * s, 0.34 * s, (0, 0.20 * chest * s, 1.03 * s), (0, math.pi / 2, 0), material=M["accent"], segments=12), "chest")
    # --- brazos y piernas
    for side, sg in ((".L", 1), (".R", -1)):
        ax = 0.27 * shoulder * s * sg
        add(kb.ellipsoid("shoulder_pad" + side, (0.115 * s, 0.11 * s, 0.075 * s), (ax * 1.04, 0, 0.955 * s), (0, 0.25 * -sg, 0), material=M["armor"], smooth=True), "upper_arm" + side)
        add(kb.limb("uarm" + side, (ax, 0, 0.93 * s), (ax, 0, 0.69 * s), 0.058 * s, 0.05 * s, M["cloth"]), "upper_arm" + side)
        add(kb.ellipsoid("elbow" + side, (0.055 * s,) * 3, (ax, 0, 0.69 * s), material=M["cloth"]), "forearm" + side)
        add(kb.limb("farm" + side, (ax, 0, 0.69 * s), (ax, 0, 0.47 * s), 0.052 * s, 0.045 * s, M["armor"]), "forearm" + side)
        add(kb.ellipsoid("hand" + side, (0.06 * s, 0.06 * s, 0.065 * s), (ax, 0, 0.42 * s), material=M["skin"]), "hand" + side)
        hx = 0.10 * s * sg
        add(kb.limb("thigh" + side, (hx, 0, 0.58 * s), (hx, 0, 0.34 * s), 0.085 * s, 0.07 * s, M["cloth"]), "thigh" + side)
        add(kb.ellipsoid("knee" + side, (0.07 * s,) * 3, (hx, 0, 0.34 * s), material=M["armor"]), "shin" + side)
        add(kb.limb("shin" + side, (hx, 0, 0.34 * s), (hx, 0, 0.12 * s), 0.07 * s, 0.062 * s, M["armor"]), "shin" + side)
        add(kb.box("boot" + side, (0.13 * s, 0.24 * s, 0.11 * s), (hx, -0.045 * s, 0.065 * s), bevel=0.03 * s, material=M["skin"], smooth=True, seg=3), "foot" + side)
        add(kb.box("boot_cap" + side, (0.135 * s, 0.07 * s, 0.07 * s), (hx, -0.14 * s, 0.07 * s), bevel=0.02 * s, material=M["accent"], smooth=True), "foot" + side)
    # --- arma en la mano derecha (-X): la hoja apunta hacia arriba en reposo
    hxr = -0.27 * shoulder * s
    if spec["weapon"] == "sword":
        # empuñadura en la mano; guarda justo encima; hoja hacia arriba (inclinada hacia delante)
        tilt = (math.radians(-12), 0, 0)
        add(kb.cylinder("grip", 0.016 * s, 0.016 * s, 0.11 * s, (hxr, -0.02 * s, 0.425 * s), material=M["cloth"], segments=8), "hand.R")
        add(kb.box("guard", (0.16 * s, 0.03 * s, 0.025 * s), (hxr, -0.02 * s, 0.485 * s), bevel=0.008 * s, material=M["accent"]), "hand.R")
        add(kb.box("blade", (0.05 * s, 0.014 * s, 0.56 * s), (hxr, -0.02 * s - 0.06 * s, 0.78 * s), tilt, bevel=0.004 * s, material=M["metal"], smooth=True), "hand.R")
    elif spec["weapon"] == "staff":
        add(kb.cylinder("staff", 0.022 * s, 0.022 * s, 1.25 * s, (hxr, -0.02 * s, 0.62 * s), material=M["cloth"], segments=8), "hand.R")
        add(kb.ellipsoid("staff_orb", (0.055 * s,) * 3, (hxr, -0.02 * s, 1.27 * s), material=M["glow"]), "hand.R")
    body = kb.skin_rigid(arm, P, name)
    kb.unwrap(body)
    return {"armature": arm, "body": body, "spec": spec}


# --- poses (grados; positivo = hacia delante para extremidades colgantes)
def swing(arm, bone, deg):
    kb.rotate_bone_world(arm, bone, (1, 0, 0), -deg)


def abduct(arm, bone, deg):
    """Separa el brazo/pierna del cuerpo (lado .L hacia +X, lado .R hacia -X)."""
    kb.rotate_bone_world(arm, bone, (0, 1, 0), -deg if bone.endswith(".L") else deg)


def pose_walk(arm, phase):
    """Ciclo de caminata sencillo; phase en radianes (0..2π)."""
    kb.clear_pose(arm)
    a = math.sin(phase)
    for side, sg in ((".L", 1), (".R", -1)):
        swing(arm, "thigh" + side, 28 * a * sg)
        swing(arm, "shin" + side, max(0.0, -26 * a * sg) + 4)
        swing(arm, "upper_arm" + side, -22 * a * sg)
        swing(arm, "forearm" + side, 12 + 10 * max(0.0, a * sg))
    kb.move_bone_world(arm, "hips", (0, 0, 0.012 * abs(math.cos(phase))))
    swing(arm, "spine", 3 * math.cos(phase * 2))
