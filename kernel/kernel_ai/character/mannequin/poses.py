"""Poses con nombre y ciclos de movimiento del maniquí (caminar, correr, saltar, agacharse, apuntar, saludar…).

Una pose es un diccionario de ángulos y objetivos (ver `skeleton.REST_POSE`). Los pies se apoyan en el piso con cinemática inversa: en el ciclo de
marcha el pie de apoyo se mueve hacia atrás a la misma velocidad con que avanza el cuerpo (no patina) y los largos de hueso no cambian."""
from __future__ import annotations

import math

import numpy as np

from .props import HELD, TWO_HAND, held_item

TAU = 2 * math.pi
ACTIONS = ("idle", "walk", "run", "jump", "crouch", "aim", "shoot", "wave", "celebrate", "dance", "hit", "punch", "ready", "sit")
STATIC = ("idle", "crouch", "aim", "ready", "wave", "celebrate", "hit", "punch", "sit", "shoot", "dance", "walk", "run", "jump")


def sm(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def _grip_for(card, side):
    i, it = held_item(card) if card else (None, None)
    if it is None or (side == "r") != (it["slot"] == "hand_r"):
        return None
    return {"pistol": "pistol", "revolver": "pistol", "rifle": "rifle", "shotgun": "rifle", "knife": "fist", "sword": "fist", "staff": "fist",
            "torch": "fist", "bow": "hold", "shield": "fist", "bottle": "hold"}.get(it["kind"], "hold")


def _hold(card, pose, aim_dir=None, two=None):
    """Agrega a la pose el arma que lleva la ficha: orientación (aim) y agarre de la mano principal."""
    i, it = held_item(card) if card else (None, None)
    if it is None:
        return pose
    side = "r" if it["slot"] == "hand_r" else "l"
    pose["aim"] = {"dir": list(aim_dir or (0.0, 0.0, 1.0)), "roll": 0.0}
    pose["grip_" + side] = _grip_for(card, side)
    other = "l" if side == "r" else "r"
    if it["kind"] in TWO_HAND or two:
        pose["grip_" + other] = "hold" if it["kind"] in TWO_HAND else "pistol"
    pose["two_hand"] = bool(two) or it["kind"] in TWO_HAND
    return pose


def idle(t=0.0, card=None):
    b = math.sin(t * TAU)
    p = {"root": [0.006 * math.sin(t * TAU * 0.5), -0.002 + 0.0025 * b, 0.0], "pelvis": {"roll": 1.6 * math.sin(t * TAU * 0.5)},
         "spine": {"pitch": 1.0 * b, "roll": -1.4 * math.sin(t * TAU * 0.5)}, "neck": {"pitch": -0.8 * b, "yaw": 3 * math.sin(t * TAU * 0.5 + 1.0)},
         "arm_l": {"d": [0.0, 0.004 * b, 0.0], "out": 5.0}, "arm_r": {"d": [0.0, 0.004 * b, 0.0], "out": 5.0}}
    return _hold(card, p, (0.0, -0.55, 0.85), False) if card and held_item(card)[0] is not None else p


def ready(t=0.0, card=None):
    """Guardia baja con el arma en las dos manos (o brazos algo adelantados si no lleva)."""
    b = math.sin(t * TAU)
    p = {"root": [0.0, -0.025 + 0.002 * b, -0.01], "pelvis": {"yaw": -8.0}, "spine": {"pitch": 5.0 + b, "yaw": 8.0}, "neck": {"pitch": -3.0, "yaw": 4.0},
         "arm_r": {"d": [-0.05, 0.14, 0.16], "out": 20.0}, "arm_l": {"d": [-0.075, 0.13, 0.20], "out": 20.0},
         "leg_l": {"d": [0.01, 0.0, -0.10], "yaw": 14.0}, "leg_r": {"d": [0.04, 0.0, 0.07], "yaw": -8.0}}
    return _hold(card, p, (0.0, -0.40, 0.92), True)


def aim(t=0.0, card=None):
    b = math.sin(t * TAU)
    two = True
    p = {"root": [0.0, -0.035 + 0.0015 * b, -0.012], "pelvis": {"yaw": -10.0}, "spine": {"pitch": 4.0 + 0.5 * b, "yaw": 10.0}, "neck": {"pitch": -2.0, "yaw": 4.0},
         "arm_r": {"d": [-0.030, 0.265, 0.30], "out": 10.0}, "arm_l": {"d": [-0.08, 0.235, 0.27], "out": 10.0},
         "leg_l": {"d": [0.025, 0.0, -0.12], "yaw": 18.0}, "leg_r": {"d": [0.03, 0.0, 0.10], "yaw": -6.0}}
    i, it = held_item(card) if card else (None, None)
    if it is not None and it["kind"] in ("rifle", "shotgun"):           # culata al hombro
        p["arm_r"] = {"d": [-0.045, 0.20, 0.145], "out": 30.0}
        p["arm_l"] = {"d": [-0.04, 0.215, 0.30], "out": 25.0}
        p["spine"]["pitch"] = 2.0
        p["neck"] = {"pitch": -1.0, "yaw": 7.0, "roll": -6.0}
    return _hold(card, p, (0.0, 0.02, 1.0), two)


def shoot(t=0.0, card=None):
    k = math.exp(-6 * (t % 1.0))                                        # retroceso que decae
    p = aim(0.0, card)
    p["spine"]["pitch"] -= 3.0 * k
    p["root"][2] -= 0.012 * k
    p["arm_r"]["d"][2] -= 0.025 * k
    p["arm_r"]["d"][1] += 0.015 * k
    if p.get("aim"):
        p["aim"]["dir"] = [0.0, 0.02 + 0.10 * k, 1.0]
    return p


def crouch(t=0.0, card=None):
    p = {"root": [0.0, -0.215, -0.045], "pelvis": {"pitch": 6.0}, "spine": {"pitch": 24.0}, "neck": {"pitch": -14.0},
         "arm_l": {"d": [0.0, 0.14, 0.12], "out": 25.0}, "arm_r": {"d": [0.0, 0.14, 0.12], "out": 25.0},
         "leg_l": {"d": [0.03, 0.0, 0.05], "yaw": 14.0}, "leg_r": {"d": [-0.01, 0.0, -0.07], "yaw": -10.0}}
    return _hold(card, p, (0.0, -0.1, 1.0), True) if card and held_item(card)[0] is not None else p


def sit(t=0.0, card=None):
    p = {"root": [0.0, -0.245, -0.07], "pelvis": {"pitch": -4.0}, "spine": {"pitch": 6.0}, "arm_l": {"d": [0.0, 0.17, 0.15]}, "arm_r": {"d": [0.0, 0.17, 0.15]},
         "leg_l": {"d": [0.03, 0.17, 0.22]}, "leg_r": {"d": [-0.03, 0.17, 0.22]}}
    return p


def wave(t=0.0, card=None):
    w = math.sin(t * TAU * 2)
    p = idle(0.0, None)
    p["arm_r"] = {"d": [0.06 + 0.035 * w, 0.58, 0.03], "out": 55.0}
    p["neck"] = {"roll": 6.0, "yaw": -6.0 + 3 * w}
    p["spine"] = {"roll": 3.0}
    p["grip_r"] = "open"
    return p


def celebrate(t=0.0, card=None):
    j = abs(math.sin(t * TAU))
    p = {"root": [0.0, 0.06 * j - 0.01, 0.0], "spine": {"pitch": -6.0}, "neck": {"pitch": 10.0},
         "arm_l": {"d": [0.05, 0.62 + 0.03 * math.sin(t * TAU * 2), 0.04], "out": 40.0}, "arm_r": {"d": [-0.05, 0.62 + 0.03 * math.sin(t * TAU * 2 + 1.5), 0.04], "out": 40.0},
         "leg_l": {"d": [0.03, 0.05 * j, 0.0], "yaw": 10.0}, "leg_r": {"d": [-0.03, 0.05 * j, 0.0], "yaw": -10.0}, "grip_l": "fist", "grip_r": "fist"}
    return p


def dance(t=0.0, card=None):
    a, b = math.sin(t * TAU), math.sin(t * TAU * 2)
    return {"root": [0.025 * a, -0.03 - 0.018 * abs(b), 0.0], "pelvis": {"roll": 9 * a, "yaw": 14 * a}, "spine": {"roll": -7 * a, "yaw": -10 * a},
            "neck": {"roll": 6 * a, "yaw": 8 * a},
            "arm_l": {"d": [0.07 + 0.05 * a, 0.40 + 0.18 * b, 0.05], "out": 45.0}, "arm_r": {"d": [-0.07 + 0.05 * a, 0.40 - 0.18 * b, 0.05], "out": 45.0},
            "leg_l": {"d": [0.04, 0.03 * max(0, a), 0.0], "yaw": 12.0}, "leg_r": {"d": [-0.04, 0.03 * max(0, -a), 0.0], "yaw": -12.0}}


def hit(t=0.0, card=None):
    k = sm(min(t, 0.35) / 0.35) * (1 - sm((t - 0.55) / 0.45))
    return {"root": [0.0, -0.04 * k, -0.045 * k], "spine": {"pitch": -14.0 * k, "roll": 7.0 * k}, "neck": {"pitch": -12.0 * k, "roll": -8.0 * k},
            "pelvis": {"pitch": -6 * k}, "arm_l": {"d": [0.10 * k, 0.30 * k, -0.08 * k], "out": 40.0 * k}, "arm_r": {"d": [-0.12 * k, 0.22 * k, -0.06 * k], "out": 40.0 * k},
            "leg_l": {"d": [0.02, 0.0, 0.07 * k]}, "leg_r": {"d": [-0.02, 0.0, -0.09 * k]}, "expr": "scared"}


def punch(t=0.0, card=None):
    k = sm(min(t, 0.4) / 0.4) * (1 - sm((t - 0.6) / 0.4))
    return {"root": [0.0, -0.03, 0.02 * k], "pelvis": {"yaw": 22.0 * k - 8}, "spine": {"yaw": -26.0 * k + 6, "pitch": 5.0},
            "arm_r": {"d": [0.00, 0.28 * k + 0.12 * (1 - k), 0.40 * k + 0.05 * (1 - k)], "out": 10.0}, "arm_l": {"d": [-0.05, 0.16, 0.10 * (1 - k) + 0.05], "out": 30.0},
            "leg_l": {"d": [0.03, 0.0, -0.12], "yaw": 24.0}, "leg_r": {"d": [0.03, 0.0, 0.11], "yaw": -8.0}, "grip_r": "fist", "grip_l": "fist"}


def _foot(ph, L, lift, stance, pitch_hs, pitch_to):
    """Pie en un ciclo: ph ∈ [0,1). Apoyo (0..stance): retrocede de +L a -L; vuelo: avanza con arco. Devuelve (dz, dy, pitch)."""
    if ph < stance:
        s = ph / stance
        z = L - 2 * L * s
        pitch = pitch_hs * (1 - s) + pitch_to * s ** 2
        dy = max(0.0, -pitch) * 0.0009 * (1.0 if s > 0.7 else 0.0) * (s - 0.7) / 0.3 if s > 0.7 else 0.0
        return z, dy + (0.0), pitch
    s = (ph - stance) / (1 - stance)
    z = -L + 2 * L * sm(s)
    dy = lift * math.sin(math.pi * min(max(s * 1.05, 0), 1)) ** 0.9
    pitch = pitch_to * (1 - sm(s * 1.6)) + (pitch_hs * 0.5) * sm(s * 1.6) - 6 * math.sin(math.pi * s)
    return z, dy + max(0.0, -pitch_to) * 0.0005 * (1 - s), pitch


def walk(t=0.0, card=None, speed=1.0):
    """t ∈ [0,1): un ciclo de marcha completo (dos pasos). `speed` 0.6..1.4 escala zancada y balanceo."""
    sp = min(max(speed, 0.5), 1.5)
    L = 0.185 * sp ** 0.7
    arm = 0.115 * sp
    p = {"root": [0.012 * math.sin(TAU * t), -0.018 - 0.017 * math.cos(2 * TAU * t) * sp, 0.0],
         "pelvis": {"yaw": -6.0 * sp * math.cos(TAU * t), "roll": 2.5 * math.sin(TAU * t)}, "spine": {"yaw": 5.0 * sp * math.cos(TAU * t), "roll": -2.0 * math.sin(TAU * t), "pitch": 2.0},
         "neck": {"yaw": -2.0 * sp * math.cos(TAU * t), "pitch": -1.0}}
    for side, ph in (("l", t % 1.0), ("r", (t + 0.5) % 1.0)):
        z, dy, pitch = _foot(ph, L, 0.060 * sp, 0.60, 16.0, -26.0)
        zz = z
        p["leg_" + side] = {"d": [0.0, dy, zz], "pitch": pitch, "yaw": 6.0 if side == "l" else -6.0}
        other = "r" if side == "l" else "l"
        arm_ph = math.cos(TAU * ((t + (0.0 if side == "r" else 0.5)) % 1.0))             # el brazo va contrario a la pierna del mismo lado
        fwd = arm_ph
        p["arm_" + side] = {"d": [0.0, 0.020 + 0.050 * max(0.0, fwd) * sp, arm * fwd], "out": 6.0}
    p["grip_l"] = p["grip_r"] = "relaxed"
    if card and held_item(card)[0] is not None:
        i, it = held_item(card)
        side = "r" if it["slot"] == "hand_r" else "l"
        low = {"arm_r": {"d": [-0.04, 0.12, 0.13], "out": 25.0}, "arm_l": {"d": [-0.06, 0.10, 0.17], "out": 25.0}}
        if it["kind"] in TWO_HAND:
            p["arm_r"], p["arm_l"] = low["arm_r"], low["arm_l"]
            p["arm_r"]["d"][1] += 0.012 * math.cos(2 * TAU * t)
            p["arm_l"]["d"][1] += 0.012 * math.cos(2 * TAU * t)
        else:
            p["arm_" + side] = {"d": [-0.02, 0.06, 0.10], "out": 20.0}
        _hold(card, p, (0.0, -0.45, 0.89), it["kind"] in TWO_HAND)
    return p


def run(t=0.0, card=None, speed=1.0):
    sp = min(max(speed, 0.6), 1.5)
    L = 0.255 * sp ** 0.8
    p = {"root": [0.010 * math.sin(TAU * t), -0.045 + 0.050 * abs(math.sin(TAU * t * 2 + 0.2)) * 0 - 0.018 * math.cos(2 * TAU * t + 3.0) * sp, 0.012],
         "pelvis": {"yaw": -9.0 * sp * math.cos(TAU * t), "roll": 2.0 * math.sin(TAU * t), "pitch": 4.0}, "spine": {"pitch": 13.0 * sp, "yaw": 10.0 * sp * math.cos(TAU * t)},
         "neck": {"pitch": -9.0 * sp, "yaw": -4.0 * sp * math.cos(TAU * t)}}
    for side, ph in (("l", t % 1.0), ("r", (t + 0.5) % 1.0)):
        z, dy, pitch = _foot(ph, L, 0.21 * sp, 0.38, 20.0, -38.0)
        p["leg_" + side] = {"d": [0.0, dy, z], "pitch": pitch, "yaw": 4.0 if side == "l" else -4.0}
        fwd = math.cos(TAU * ((t + (0.0 if side == "r" else 0.5)) % 1.0))
        p["arm_" + side] = {"d": [-0.015, 0.215 + 0.075 * max(0.0, fwd), 0.20 * fwd + 0.02], "out": 18.0}
    p["grip_l"] = p["grip_r"] = "fist"
    if card and held_item(card)[0] is not None:
        i, it = held_item(card)
        if it["kind"] in TWO_HAND:
            p["arm_r"] = {"d": [-0.05, 0.14, 0.15], "out": 24.0}
            p["arm_l"] = {"d": [-0.07, 0.12, 0.20], "out": 24.0}
        else:
            side = "r" if it["slot"] == "hand_r" else "l"
            p["arm_" + side] = {"d": [-0.02, 0.17, 0.12], "out": 22.0}
        _hold(card, p, (0.0, -0.35, 0.93), it["kind"] in TWO_HAND)
    return p


def jump(t=0.0, card=None):
    """0..0.22 agacharse, 0.22..0.32 impulso, 0.32..0.72 vuelo, 0.72..1.0 aterrizaje."""
    if t < 0.22:
        k = sm(t / 0.22)
        h, tuck, arm = -0.16 * k, 0.0, -0.10 * k
        pit = 18 * k
    elif t < 0.32:
        k = sm((t - 0.22) / 0.10)
        h, tuck, arm, pit = -0.16 * (1 - k) + 0.02 * k, 0.0, -0.10 * (1 - k) + 0.35 * k, 18 * (1 - k)
    elif t < 0.72:
        k = (t - 0.32) / 0.40
        h, tuck, arm, pit = 0.02 + 0.22 * math.sin(math.pi * k), 0.5 * math.sin(math.pi * k) ** 0.8, 0.35 * (1 - k) + 0.1 * k, -4.0
    else:
        k = sm((t - 0.72) / 0.28)
        h, tuck, arm, pit = -0.14 * math.sin(math.pi * min(1.0, k * 1.0)) * (1 - k * 0.3), 0.0, 0.1 * (1 - k), 14 * math.sin(math.pi * min(1.0, k))
    air = max(0.0, h)
    p = {"root": [0.0, h, 0.0], "spine": {"pitch": pit}, "neck": {"pitch": -pit * 0.6},
         "arm_l": {"d": [0.05, arm + 0.05, 0.05 * (1 + tuck)], "out": 30.0}, "arm_r": {"d": [-0.05, arm + 0.05, 0.05 * (1 + tuck)], "out": 30.0},
         "leg_l": {"d": [0.01, air * 0.9 + 0.16 * tuck, 0.02 + 0.14 * tuck], "yaw": 8.0, "pitch": -12 * tuck}, "leg_r": {"d": [-0.01, air * 0.9 + 0.12 * tuck, -0.03 + 0.08 * tuck], "yaw": -8.0, "pitch": -12 * tuck}}
    return p


POSES = {"idle": idle, "ready": ready, "aim": aim, "shoot": shoot, "crouch": crouch, "sit": sit, "wave": wave, "celebrate": celebrate, "dance": dance, "hit": hit,
         "punch": punch, "walk": walk, "run": run, "jump": jump}
LOOPS = {"idle": 1.2, "walk": 1.0, "run": 0.7, "dance": 1.6, "wave": 1.2, "celebrate": 1.0, "jump": 1.0, "hit": 0.8, "punch": 0.7, "shoot": 0.9}
ALIASES = {"caminar": "walk", "correr": "run", "saltar": "jump", "agacharse": "crouch", "apuntar": "aim", "disparar": "shoot", "saludar": "wave", "festejar": "celebrate",
           "bailar": "dance", "golpear": "punch", "atacar": "punch", "recibir golpe": "hit", "quieto": "idle", "natural": "idle", "guardia": "ready", "sentarse": "sit",
           "parado": "idle", "reposo": "idle"}


def pose(name: str, t: float = 0.0, card: dict | None = None, **kw) -> dict:
    n = ALIASES.get(name, name)
    if n not in POSES:
        raise KeyError(f"pose desconocida: {name}")
    return POSES[n](t, card, **kw) if n in ("walk", "run") else POSES[n](t, card)


def clip(name: str, frames: int = 16, card: dict | None = None, **kw) -> list:
    """Cuadros de una acción: los que se repiten (caminar, correr, bailar…) cierran el ciclo; los demás recorren el gesto una vez."""
    n = ALIASES.get(name, name)
    loop = n in ("idle", "walk", "run", "dance", "wave", "celebrate", "ready", "aim")
    ts = [i / frames for i in range(frames)] if loop else [i / max(1, frames - 1) for i in range(frames)]
    return [pose(n, t, card, **kw) for t in ts]
