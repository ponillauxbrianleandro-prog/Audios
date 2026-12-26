"""Poses y acciones. Ángulos absolutos en grados en la pantalla: 0 = hacia abajo, +90 = hacia la derecha, ±180 = hacia arriba.
L/R = lado de la IMAGEN. `scale` acorta un hueso (brazo o pierna que viene hacia adelante); `root` mueve todo (fracción de la altura, − = arriba)."""
from __future__ import annotations

import math

from .rig import BONES, body_height

_BASE = {"upperarm_L": -12, "forearm_L": -7, "upperarm_R": 12, "forearm_R": 7, "thigh_L": -4, "shin_L": -1, "thigh_R": 4, "shin_R": 1}


def _p(expr="neutral", lean=0.0, head=0.0, root=(0.0, 0.0), scale=None, **angles):
    a = dict(_BASE)
    a.update(angles)
    return {"angles": a, "lean": lean, "head": head, "root": root, "scale": dict(scale or {}), "expr": expr}


POSES = {
    "natural": _p(),
    "saludar": _p("feliz", head=6, upperarm_R=112, forearm_R=170),
    "festejar": _p("feliz", root=(0, -0.02), upperarm_L=-148, forearm_L=-168, upperarm_R=148, forearm_R=168, thigh_L=-9, thigh_R=9),
    "caminar": _p(upperarm_L=-20, forearm_L=-28, upperarm_R=6, forearm_R=14, thigh_L=-3, shin_L=4, thigh_R=5, shin_R=-3,
                  scale={"thigh_L": 0.86, "shin_L": 0.92}),
    "correr": _p("decidido", lean=6, root=(0, -0.02), upperarm_L=-48, forearm_L=-105, upperarm_R=38, forearm_R=92, thigh_L=-14, shin_L=22,
                 thigh_R=15, shin_R=12, scale={"thigh_L": 0.74, "shin_L": 0.86}),
    "saltar": _p("feliz", root=(0, -0.13), upperarm_L=-135, forearm_L=-158, upperarm_R=135, forearm_R=158, thigh_L=-30, shin_L=18,
                 thigh_R=30, shin_R=-18, scale={"thigh_L": 0.9, "thigh_R": 0.9}),
    "atacar": _p("enojado", lean=9, upperarm_R=108, forearm_R=92, upperarm_L=-32, forearm_L=-62, thigh_L=-20, shin_L=-8, thigh_R=24, shin_R=8),
    "señalar": _p(head=3, upperarm_R=94, forearm_R=91),
    "pensar": _p("pensativo", head=-8, upperarm_R=22, forearm_R=-152, upperarm_L=-18, forearm_L=62),
    "triste": _p("triste", lean=3, head=10, root=(0, 0.008), upperarm_L=-5, forearm_L=-1, upperarm_R=5, forearm_R=1),
    "agacharse": _p("decidido", root=(0, 0.13), upperarm_L=-32, forearm_L=8, upperarm_R=32, forearm_R=-8, thigh_L=-52, shin_L=14,
                    thigh_R=52, shin_R=-14, scale={"thigh_L": 0.72, "thigh_R": 0.72}),
    "jarra": _p("decidido", upperarm_L=-46, forearm_L=42, upperarm_R=46, forearm_R=-42, thigh_L=-9, thigh_R=9),
    "cruzar": _p("pensativo", upperarm_L=-14, forearm_L=78, upperarm_R=14, forearm_R=-78),
    "defender": _p("decidido", root=(0, 0.02), upperarm_L=-36, forearm_L=148, upperarm_R=36, forearm_R=-148, thigh_L=-16, thigh_R=16),
    "bailar": _p("feliz", lean=-9, head=8, upperarm_L=-122, forearm_L=-164, upperarm_R=68, forearm_R=108, thigh_L=-17, shin_L=-6,
                 thigh_R=5, shin_R=1),
}

EXPRESSIONS = ("neutral", "feliz", "sorprendido", "enojado", "triste", "pensativo", "decidido", "cerrados", "gritando")


def lerp_pose(a: dict, b: dict, t: float) -> dict:
    def mix(x, y):
        d = (y - x + 180) % 360 - 180
        return x + d * t

    out = {"angles": {k: mix(a["angles"][k], b["angles"][k]) for k in _BASE},
           "lean": a["lean"] + (b["lean"] - a["lean"]) * t, "head": a["head"] + (b["head"] - a["head"]) * t,
           "root": tuple(a["root"][i] + (b["root"][i] - a["root"][i]) * t for i in range(2)),
           "scale": {k: a["scale"].get(k, 1.0) + (b["scale"].get(k, 1.0) - a["scale"].get(k, 1.0)) * t for k in set(a["scale"]) | set(b["scale"])},
           "expr": a["expr"] if t < 0.5 else b["expr"]}
    return out


def _with(base, **kw):
    p = {"angles": dict(base["angles"]), "lean": base["lean"], "head": base["head"], "root": base["root"], "scale": dict(base["scale"]),
         "expr": base["expr"]}
    for k, v in kw.items():
        if k in p["angles"]:
            p["angles"][k] = v
        elif k.startswith("s_"):
            p["scale"][k[2:]] = v
        else:
            p[k] = v
    return p


def _add(p, **deltas):
    q = _with(p)
    for k, v in deltas.items():
        if k in q["angles"]:
            q["angles"][k] += v
        elif k == "root_y":
            q["root"] = (q["root"][0], q["root"][1] + v)
        elif k == "root_x":
            q["root"] = (q["root"][0] + v, q["root"][1])
        else:
            q[k] += v
    return q


def _smooth(t):
    return t * t * (3 - 2 * t)


def action_pose(action: str, t: float) -> dict:
    """Pose de la acción en la fase t ∈ [0, 1) (la animación es un bucle)."""
    s, c = math.sin(2 * math.pi * t), math.cos(2 * math.pi * t)
    if action in ("caminar", "correr"):
        run = action == "correr"
        lift_l, lift_r = max(0.0, s), max(0.0, -s)
        base = _p("decidido" if run else "neutral", lean=6 if run else 1)
        k = 0.3 if run else 0.15
        p = _with(base, s_thigh_L=1 - k * lift_l, s_shin_L=1 - 0.55 * k * lift_l, s_thigh_R=1 - k * lift_r, s_shin_R=1 - 0.55 * k * lift_r,
                  shin_L=-1 + (16 if run else 7) * lift_l, shin_R=1 - (16 if run else 7) * lift_r,
                  thigh_L=-4 - (8 if run else 3) * lift_l, thigh_R=4 + (8 if run else 3) * lift_r)
        amp = 30 if run else 11
        if run:
            p = _with(p, upperarm_L=-30 - amp * s, forearm_L=-88 - 1.4 * amp * s, upperarm_R=30 - amp * s, forearm_R=88 - 1.4 * amp * s)
        else:
            p = _with(p, upperarm_L=-13 - amp * s, forearm_L=-10 - 1.6 * amp * s, upperarm_R=13 - amp * s, forearm_R=10 - 1.6 * amp * s)
        return _add(p, root_y=-(0.028 if run else 0.012) * abs(c), head=1.5 * s)
    if action == "saltar":
        ground, crouch, air = POSES["natural"], POSES["agacharse"], POSES["saltar"]
        if t < 0.22:
            return lerp_pose(ground, lerp_pose(ground, crouch, 0.55), _smooth(t / 0.22))
        if t < 0.42:
            return lerp_pose(lerp_pose(ground, crouch, 0.55), air, _smooth((t - 0.22) / 0.2))
        if t < 0.62:
            return _add(air, root_y=-0.02 * math.sin(math.pi * (t - 0.42) / 0.2))
        if t < 0.8:
            return lerp_pose(air, lerp_pose(ground, crouch, 0.45), _smooth((t - 0.62) / 0.18))
        return lerp_pose(lerp_pose(ground, crouch, 0.45), ground, _smooth((t - 0.8) / 0.2))
    if action == "saludar":
        base = POSES["saludar"]
        return _add(base, forearm_R=24 * math.sin(4 * math.pi * t), head=2 * s, root_y=-0.004 * abs(s))
    if action == "festejar":
        base = POSES["festejar"]
        hop = abs(math.sin(2 * math.pi * t))
        return _add(base, root_y=-0.05 * hop, upperarm_L=12 * s, upperarm_R=-12 * s, forearm_L=14 * s, forearm_R=-14 * s)
    if action == "atacar":
        ready = _p("decidido", lean=-6, upperarm_R=158, forearm_R=196, upperarm_L=-40, forearm_L=-95, thigh_L=-16, thigh_R=18)
        hit = POSES["atacar"]
        if t < 0.35:
            return lerp_pose(POSES["natural"], ready, _smooth(t / 0.35))
        if t < 0.5:
            return lerp_pose(ready, hit, _smooth((t - 0.35) / 0.15))
        if t < 0.75:
            return hit
        return lerp_pose(hit, POSES["natural"], _smooth((t - 0.75) / 0.25))
    if action == "bailar":
        a = POSES["bailar"]
        b = _p("feliz", lean=9, head=-8, upperarm_L=-68, forearm_L=-108, upperarm_R=122, forearm_R=164, thigh_L=-5, thigh_R=17, shin_R=6)
        return _add(lerp_pose(a, b, _smooth(0.5 - 0.5 * c)), root_y=-0.02 * abs(math.sin(4 * math.pi * t)))
    base = POSES.get(action, POSES["natural"])
    breathe = 0.5 - 0.5 * c
    q = _add(base, upperarm_L=-2.2 * breathe, upperarm_R=2.2 * breathe, forearm_L=-2.5 * breathe, forearm_R=2.5 * breathe, head=1.2 * s)
    q = _with(q, s_torso=1 + 0.014 * breathe)
    return q


ACTIONS = ("natural", "caminar", "correr", "saltar", "saludar", "festejar", "atacar", "bailar", "señalar", "pensar", "triste", "agacharse",
           "jarra", "cruzar", "defender")


def to_puppet_pose(puppet, pose: dict) -> dict:
    """Convierte la pose (grados, fracciones) a lo que pide `puppet.render` (radianes, píxeles)."""
    H = body_height(puppet.joints)
    lean = math.radians(pose.get("lean", 0.0))
    angles = {k: math.radians(v) for k, v in pose.get("angles", {}).items()}
    angles["torso"] = math.pi - lean
    angles["head"] = math.pi - lean - math.radians(pose.get("head", 0.0))
    rx, ry = pose.get("root", (0.0, 0.0))
    z = {}
    a = pose.get("angles", {})
    # un brazo que cruza por delante de la cabeza o del torso queda adelante; los demás, como siempre
    for side in ("L", "R"):
        if abs(a.get(f"forearm_{side}", 0)) > 140:
            z[f"forearm_{side}"] = 30
    return {"angles": angles, "root": (rx * H, ry * H), "scale": {k: v for k, v in pose.get("scale", {}).items() if k in BONES}, "z": z}


def pose_from_joints(joints: dict) -> dict:
    """Pose observada en OTRA imagen del mismo personaje (para sumarla a lo aprendido)."""
    from .puppet import down_angle

    angles = {b: math.degrees(down_angle(joints[a], joints[c])) for b, (a, c) in BONES.items() if b not in ("torso", "head")}
    lean = math.degrees(math.pi - down_angle(joints["pelvis"], joints["neck"]))
    lean = (lean + 180) % 360 - 180
    head = math.degrees(math.pi - down_angle(joints["neck"], joints["head_top"])) - lean
    head = (head + 180) % 360 - 180
    return {"angles": angles, "lean": lean, "head": head, "root": (0.0, 0.0), "scale": {}, "expr": "neutral"}


def distance(a: dict, b: dict) -> float:
    """Cuánto difieren dos poses (grados medios de las extremidades)."""
    keys = list(_BASE)
    return sum(abs((a["angles"][k] - b["angles"][k] + 180) % 360 - 180) for k in keys) / len(keys)
