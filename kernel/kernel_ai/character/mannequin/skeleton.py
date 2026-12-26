"""Esqueleto 3D del maniquí: medidas desde la ficha de diseño, pose (ángulos + objetivos de manos y pies) y cinemática inversa de dos huesos.

Ejes del personaje (antes de la vista): +x = SU izquierda, +y = arriba, +z = hacia donde mira. Unidad: altura total del personaje = 1.
La vista (giro y cabeceo de cámara) se aplica al final a todos los puntos y marcos: la cámara mira hacia -z."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

F = np.float32
UP = np.array([0.0, 1.0, 0.0], F)


def Rx(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], F)


def Ry(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], F)


def Rz(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], F)


def unit(v):
    v = np.asarray(v, F)
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-9 else v


def frame_from(y_axis, z_hint=(0.0, 0.0, 1.0)):
    """Marco ortonormal cuyo eje y es `y_axis` y cuyo z se parece lo más posible a `z_hint` (columnas = x, y, z)."""
    y = unit(y_axis)
    z = np.asarray(z_hint, F) - y * float(np.dot(z_hint, y))
    if np.linalg.norm(z) < 1e-4:
        z = np.array([1.0, 0.0, 0.0], F) - y * y[0]
    z = unit(z)
    x = np.cross(y, z)
    return np.stack([unit(x), y, z], 1).astype(F)


def ik2(root, target, l1, l2, pole):
    """Codo/rodilla de un brazo o pierna de dos huesos: largos constantes; si el objetivo no llega, la punta queda en el máximo alcance."""
    root, target = np.asarray(root, F), np.asarray(target, F)
    v = target - root
    d = float(np.linalg.norm(v))
    dmax, dmin = (l1 + l2) * 0.9995, abs(l1 - l2) * 1.0005 + 1e-4
    u = unit(v) if d > 1e-9 else UP
    dc = min(max(d, dmin), dmax)
    a = (l1 * l1 - l2 * l2 + dc * dc) / (2 * dc)
    h = math.sqrt(max(l1 * l1 - a * a, 0.0))
    w = np.asarray(pole, F)
    w = w - u * float(np.dot(w, u))
    if np.linalg.norm(w) < 1e-5:
        w = np.cross(u, np.array([1.0, 0.0, 0.0], F))
    w = unit(w)
    mid = root + u * a + w * h
    end = root + u * dc
    return mid.astype(F), end.astype(F)


# ------------------------------------------------------------------------------------------------------------ medidas
@dataclass
class Dims:
    H: float = 1.0
    head_h: float = 0.13
    head_w: float = 0.095
    head_d: float = 0.115
    neck_len: float = 0.045
    y_chin: float = 0.87
    y_sh: float = 0.82
    y_hip: float = 0.53
    y_pelvis: float = 0.555          # centro de la pelvis
    ankle_h: float = 0.045
    sh_sep: float = 0.21             # separación de las articulaciones de los hombros
    hip_sep: float = 0.115
    sh_w: float = 0.23               # ancho de hombros (superficie)
    waist_w: float = 0.16
    hip_w: float = 0.19
    chest_d: float = 0.118
    waist_d: float = 0.10
    hip_d: float = 0.112
    upper: float = 0.186
    fore: float = 0.146
    hand: float = 0.108
    thigh: float = 0.245
    shin: float = 0.246
    foot: float = 0.152
    foot_w: float = 0.062
    build: float = 1.0
    bust: float = 0.0
    torso: float = 0.29              # de la cadera a la línea de hombros


def dims_from_card(card: dict) -> Dims:
    b = card.get("body", {})
    heads = float(b.get("heads", 7.4))
    d = Dims()
    d.build = float(b.get("build", 1.0))
    d.bust = float(b.get("bust", 0.0))
    d.head_h = 1.0 / heads
    kb = (1.0 - d.head_h) / (1.0 - 0.13)                 # una cabeza más grande acorta el resto del cuerpo
    d.head_w = d.head_h * 0.73 * float(b.get("head_w", 1.0))
    d.head_d = d.head_h * 0.88
    d.y_chin = 1.0 - d.head_h
    d.neck_len = 0.33 * d.head_h * float(b.get("neck", 1.0))
    d.y_sh = d.y_chin - d.neck_len * 0.85
    d.y_hip = float(b.get("legs", 0.53))
    d.y_pelvis = d.y_hip + 0.025 * kb
    d.torso = d.y_sh - d.y_hip
    al = float(b.get("arm_len", 1.0)) * kb
    d.upper, d.fore, d.hand = 0.186 * al, 0.146 * al, 0.108 * kb * float(b.get("hand", 1.0))
    leg = d.y_hip - d.ankle_h
    d.thigh, d.shin = leg * 0.499, leg * 0.501
    d.foot, d.foot_w = 0.152 * kb * float(b.get("foot", 1.0)), 0.062 * kb * float(b.get("foot", 1.0))
    d.sh_w = float(b.get("shoulders", 0.23))
    d.sh_sep = d.sh_w * 0.90
    d.waist_w = float(b.get("waist", 0.16))
    d.hip_w = float(b.get("hips", 0.19))
    d.hip_sep = d.hip_w * 0.62
    d.chest_d = 0.118 * d.build ** 0.6
    d.waist_d = 0.100 * d.build ** 0.6
    d.hip_d = 0.112 * d.build ** 0.6
    return d


# ------------------------------------------------------------------------------------------------------------ pose
REACH_TOL = 0.008          # una mano o un pie que se queda a menos de 0,8 % de la altura de su objetivo «llegó» (menos que un píxel a 120 px de alto)

REST_POSE = {
    "yaw": 0.0, "root": [0.0, 0.0, 0.0], "pelvis": {"pitch": 0.0, "roll": 0.0, "yaw": 0.0}, "spine": {"pitch": 0.0, "roll": 0.0, "yaw": 0.0},
    "neck": {"pitch": 0.0, "roll": 0.0, "yaw": 0.0},
    "arm_l": {"d": [0.0, 0.0, 0.0], "out": 0.0}, "arm_r": {"d": [0.0, 0.0, 0.0], "out": 0.0},
    "leg_l": {"d": [0.0, 0.0, 0.0], "yaw": 6.0, "pitch": 0.0}, "leg_r": {"d": [0.0, 0.0, 0.0], "yaw": -6.0, "pitch": 0.0},
    "grip_l": "relaxed", "grip_r": "relaxed", "aim": None, "expr": None,
}


def merge_pose(base: dict, over: dict | None) -> dict:
    out = {k: (dict(v) if isinstance(v, dict) else (list(v) if isinstance(v, list) else v)) for k, v in base.items()}
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k].update(v)
        else:
            out[k] = v
    return out


@dataclass
class Rig:
    dims: Dims
    pose: dict
    J: dict = field(default_factory=dict)       # nombre -> punto (3,)
    Fm: dict = field(default_factory=dict)      # nombre -> marco 3×3 (columnas x, y, z)
    reach_ok: dict = field(default_factory=dict)
    reach_gap: dict = field(default_factory=dict)   # cuánto le falta a la mano o al pie para llegar a donde la pose lo pedía (unidades de altura)

    def bone_lengths(self):
        pairs = {"upper_l": ("sh_l", "el_l"), "fore_l": ("el_l", "wr_l"), "upper_r": ("sh_r", "el_r"), "fore_r": ("el_r", "wr_r"),
                 "thigh_l": ("hip_l", "kn_l"), "shin_l": ("kn_l", "an_l"), "thigh_r": ("hip_r", "kn_r"), "shin_r": ("kn_r", "an_r")}
        return {k: float(np.linalg.norm(self.J[b] - self.J[a])) for k, (a, b) in pairs.items()}

    def transform(self, R):
        """Aplica una rotación rígida (la vista) a todos los puntos y marcos."""
        R = np.asarray(R, F)
        for k in self.J:
            self.J[k] = (R @ self.J[k]).astype(F)
        for k in self.Fm:
            self.Fm[k] = (R @ self.Fm[k]).astype(F)
        return self


def solve(card: dict, pose: dict | None = None, dims: Dims | None = None, _pass: int = 0) -> Rig:
    d = dims or dims_from_card(card)
    P = merge_pose(REST_POSE, pose)
    rig = Rig(d, P)
    J, Fm = rig.J, rig.Fm
    Rb = Ry(P["yaw"])
    pv, sp, nk = P["pelvis"], P["spine"], P["neck"]
    Rp = Rb @ Ry(pv["yaw"]) @ Rz(pv["roll"]) @ Rx(pv["pitch"])
    root = Rb @ np.asarray(P["root"], F)
    pelvis_c = np.array([0.0, d.y_pelvis, 0.0], F) + root
    J["pelvis"], Fm["pelvis"] = pelvis_c, Rp
    # columna: la inclinación se reparte entre la cintura (35 %) y el pecho (65 %)
    lum = pelvis_c + Rp[:, 1] * (d.torso * 0.30)
    Rw = Rp @ Rx(sp["pitch"] * 0.35) @ Rz(sp["roll"] * 0.35) @ Ry(sp["yaw"] * 0.4)
    J["waist"], Fm["waist"] = lum, Rw
    Rc = Rw @ Rx(sp["pitch"] * 0.65) @ Rz(sp["roll"] * 0.65) @ Ry(sp["yaw"] * 0.6)
    chest_o = lum + Rw[:, 1] * (d.torso * 0.28)
    J["chest"], Fm["chest"] = chest_o, Rc
    sh_c = chest_o + Rc[:, 1] * (d.y_sh - (d.y_pelvis + d.torso * 0.58))             # línea de hombros, sobre el pecho
    J["shoulder_c"] = J["neck_base"] = sh_c
    Rh = Rc @ Ry(nk["yaw"]) @ Rz(nk["roll"]) @ Rx(nk["pitch"])
    Rn = Rc @ Ry(nk["yaw"] * 0.4) @ Rz(nk["roll"] * 0.4) @ Rx(nk["pitch"] * 0.4)      # el cuello acompaña un poco el giro de la cabeza
    head_base = sh_c + Rn[:, 1] * (d.neck_len * 0.85)
    J["head_base"] = head_base
    pivot = head_base + Rn[:, 1] * (d.head_h * 0.30)                                  # la cabeza gira cerca de la base del cráneo
    J["head"] = pivot + Rh[:, 1] * (d.head_h * 0.20)
    Fm["head"], Fm["neck"] = Rh, Rn
    # hombros y brazos
    for side, sx in (("l", 1.0), ("r", -1.0)):
        sh = sh_c + Rc @ np.array([sx * d.sh_sep / 2, -0.014, 0.0], F)
        J["sh_" + side] = sh
        a = P["arm_" + side]
        reach = d.upper + d.fore
        rest = sh + Rc @ np.array([sx * 0.022, -reach * 0.93, 0.004], F)
        tgt = rest + Rc @ np.asarray(a.get("d", [0, 0, 0]), F)
        if a.get("world") is not None:                      # objetivo absoluto (para sostener algo en el mundo)
            tgt = np.asarray(a["world"], F)
        pole = Rc @ unit(np.array([sx * (0.45 + float(a.get("out", 0.0)) / 90.0), -0.25, -0.85], F))
        el, wr = ik2(sh, tgt, d.upper, d.fore, pole)
        J["el_" + side], J["wr_" + side] = el, wr
        gap = max(0.0, float(np.linalg.norm(tgt - sh)) - reach)
        rig.reach_gap["arm_" + side] = gap
        # un brazo libre que se estira al máximo hacia su objetivo es un gesto válido (puño, brazos arriba); si agarra algo (objetivo en el mundo), tiene que llegar
        rig.reach_ok["arm_" + side] = gap <= REACH_TOL or a.get("world") is None
        J["hand_" + side] = wr + unit(wr - el) * d.hand * 0.92
    # caderas y piernas
    drop = 0.0
    for side, sx in (("l", 1.0), ("r", -1.0)):
        hip = pelvis_c + Rp @ np.array([sx * d.hip_sep / 2, d.y_hip - d.y_pelvis, 0.0], F)
        J["hip_" + side] = hip
        a = P["leg_" + side]
        base = np.array([sx * (d.hip_sep / 2 + 0.03), d.ankle_h, 0.0], F)
        tgt = Rb @ (base + np.asarray(a.get("d", [0, 0, 0]), F))
        if a.get("world") is not None:
            tgt = np.asarray(a["world"], F)
        fy = float(a.get("yaw", 0.0))
        fwd = Rb @ Ry(fy) @ np.array([0.0, 0.0, 1.0], F)
        pole = unit(fwd + Rb @ np.array([sx * 0.10, 0.0, 0.0], F))
        kn, an = ik2(hip, tgt, d.thigh, d.shin, pole)
        J["kn_" + side], J["an_" + side] = kn, an
        gap = max(0.0, float(np.linalg.norm(tgt - hip)) - (d.thigh + d.shin))
        rig.reach_gap["leg_" + side] = gap
        planted = float(tgt[1]) <= d.ankle_h + 0.012                                # un pie que pisa el suelo tiene que llegar a él; uno en el aire puede quedarse corto
        rig.reach_ok["leg_" + side] = gap <= REACH_TOL or not planted
        if planted and gap > 1e-4:
            drop = max(drop, gap / max(0.35, abs(float(unit(tgt - hip)[1]))))       # cuánto hay que bajar la cadera para que el pie llegue al suelo
        Rf = Rb @ Ry(fy) @ Rx(-float(a.get("pitch", 0.0)))                            # pitch > 0: puntas hacia arriba
        Fm["foot_" + side] = Rf
        J["toe_" + side] = an + Rf @ np.array([0.0, -d.ankle_h * 0.55, d.foot * 0.78], F)
    if drop > 1e-4 and _pass < 3:
        # zancada más larga que la pierna: el cuerpo baja lo que falta (rodillas más flexionadas) y los pies siguen pisando el suelo
        root_p = list(P["root"])
        root_p[1] = float(root_p[1]) - drop * 1.02
        return solve(card, merge_pose(pose or {}, {"root": root_p}), d, _pass + 1)
    return rig


def apply_view(rig: Rig, yaw: float = 0.0, pitch: float = 0.0, roll: float = 0.0) -> Rig:
    """Vista de la cámara: giro (yaw) alrededor de la vertical que pasa por los pies, y cabeceo (pitch) hacia arriba/abajo."""
    return rig.transform(Rz(roll) @ Rx(pitch) @ Ry(yaw))
