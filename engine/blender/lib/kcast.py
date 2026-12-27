"""kcast: reparto de la prueba T1 «tiempo detenido» (se ejecuta DENTRO de Blender, headless).

* `build_hero`  : protagonista (espadachina) con esqueleto, espada, pelo/bufanda/faldones que se mueven
                  (malla `flow` con forma clave «freeze»), cara con ojos expresivos.
* `build_robot` : centinelas (corpulento / flaco con bastón).
* `build_drone` : dron tirador.
Las poses se escriben con `kfig.aim` (direcciones del mundo, el personaje mira a -Y).
Nombres de material = «<Personaje>_<rol>»: el visor de Godot decide el sombreado por el rol (glow_*, metal, ...).
"""
import math

import bpy
from mathutils import Matrix, Vector

import kb
import kfig
from kfig import Soup, aim, tube_data

V = Vector


# ----------------------------------------------------------------------------- paletas
HERO = {
    "skin": "#f3c9a8", "hair": "#1d2147", "hair2": "#34408a", "jacket": "#eee7d6", "cloth": "#eee7d6", "jacket2": "#2b3150", "scarf": "#ff7a2e",
    "scarf2": "#ffb03a", "pants": "#1e212d", "boots": "#2c2233", "sole": "#ff6a2b", "glove": "#2b3150",
    "eye": "#f8f6ff", "iris": "#27d9c9", "pupil": "#0b1020", "blade": "#d6ecf2", "glow": "#38f2de", "guard": "#d9a441",
    "handle": "#262b3d", "blush": "#ff9a8b", "mouth": "#7a1f2e",
}


def _m(prefix, pal, role, rough=0.7, metal=0.0, emit=None, strength=1.0):
    c = kb.hex2rgb(pal[role])
    return kb.mat(f"{prefix}_{role}", c, rough=rough, metal=metal, emit=(c if emit else None), emit_strength=strength)


# ----------------------------------------------------------------------------- flujos (pelo, tela): trayectorias
def flow_path(base, d0, length, wind, droop=0.0, wave=0.0, waves=1.5, side=(1, 0, 0), n=7, phase=0.0, curl=0.0):
    """Trayectoria de un mechón/faldón: sale de `base` hacia d0, el viento lo empuja hacia `wind` (mundo),
    cuelga un poco (droop) y ondula (wave) a lo largo del lado `side`."""
    base, d0, wind, side = V(base), V(d0).normalized(), V(wind), V(side).normalized()
    pts = []
    for k in range(n + 1):
        u = k / n
        p = base + d0 * (length * 0.45 * (1 - (1 - u) ** 2)) + wind * (length * u ** 1.4)
        p += V((0, 0, -1)) * (droop * length * u * u)
        p += side * (wave * length * math.sin(u * waves * math.pi + phase) * u)
        if curl:
            p += d0.cross(side).normalized() * (curl * length * math.sin(u * math.pi) * u)
        pts.append(p)
    return pts


# ----------------------------------------------------------------------------- protagonista
def hero_joints():
    return kfig.humanoid_joints({"scale": 1.0, "head_r": 0.18, "head": 1.56})


def build_hero(poses, name="Hero", pal=None):
    """poses: {'start': fn(arm), 'final': fn(arm), 'flow': {...}} (ver t1_hero). Devuelve dict de objetos y matrices."""
    pal = {**HERO, **(pal or {})}
    J = hero_joints()
    arm = kfig.humanoid_rig(name + "_Rig", J, extra=[("sword", "hand.R", (-J["sx"], 0, J["wrist"] - 0.05), (-J["sx"], 0, J["wrist"] - 0.30))])
    M = {r: _m(name, pal, r, rough=0.78) for r in ("skin", "hair", "hair2", "jacket", "cloth", "jacket2", "scarf", "scarf2", "pants", "boots", "sole", "glove", "blush", "mouth", "handle")}
    M["eye"] = _m(name, pal, "eye", rough=0.35)
    M["iris"] = _m(name, pal, "iris", rough=0.3, emit=True, strength=0.6)
    M["pupil"] = _m(name, pal, "pupil", rough=0.3)
    M["blade"] = _m(name, pal, "blade", rough=0.25, metal=0.85)
    M["guard"] = _m(name, pal, "guard", rough=0.4, metal=0.8)
    M["glow"] = kb.mat(f"{name}_glow", kb.hex2rgb(pal["glow"]), rough=0.4, emit=kb.hex2rgb(pal["glow"]), emit_strength=6.0)
    M["spark"] = kb.mat(f"{name}_spark", (1, 1, 1), rough=0.3, emit=(1, 1, 1), emit_strength=4.0)

    # --- poses de referencia: matrices de piel (pose · reposo⁻¹) por hueso, para escribir tela y pelo en el MUNDO
    skin = {}
    for tag in ("start", "final"):
        kb.clear_pose(arm)
        poses[tag](arm)
        skin[tag] = {b.name: arm.pose.bones[b.name].matrix.copy() @ arm.data.bones[b.name].matrix_local.inverted() for b in arm.data.bones}
        if tag == "final":
            key_world = {"hand.R": kfig.head_pos(arm, "hand.R"), "head": kfig.head_pos(arm, "head")}
    kb.clear_pose(arm)

    P = []  # (objeto, hueso)

    def add(ob, bone):
        P.append((ob, bone))
        return ob

    s = J["s"]
    sx, hx = J["sx"], J["hx"]
    H = J["head"]
    hr = J["head_r"]
    # ----- pelvis, cinturón, chaqueta
    add(kb.ellipsoid("pelvis", (0.165, 0.118, 0.105), (0, 0, J["hip"] + 0.035), material=M["pants"]), "hips")
    add(kb.cylinder("belt", 0.158, 0.158, 0.055, (0, 0, J["waist"] - 0.025), material=M["jacket2"], segments=18), "spine")
    add(kb.box("buckle", (0.06, 0.028, 0.05), (0, -0.158, J["waist"] - 0.025), bevel=0.01, material=M["scarf"], smooth=True), "spine")
    add(kb.box("pouch.L", (0.07, 0.06, 0.085), (0.165, -0.02, J["hip"] + 0.02), bevel=0.016, material=M["jacket2"], smooth=True, seg=3), "hips")
    add(kb.cylinder("jacket_hem", 0.168, 0.2, 0.17, (0, 0, J["waist"] - 0.1), material=M["jacket"], segments=20), "hips")
    add(kb.ellipsoid("waist", (0.158, 0.115, 0.115), (0, 0, J["waist"] + 0.03), material=M["jacket"]), "spine")
    add(kb.ellipsoid("chest", (0.195, 0.135, 0.165), (0, 0, J["chest"] + 0.02), material=M["jacket"]), "chest")
    add(kb.box("chest_stripe", (0.30, 0.018, 0.028), (0, -0.131, J["chest"] + 0.03), bevel=0.008, material=M["jacket2"], smooth=True), "chest")
    add(kb.cylinder("collar", 0.095, 0.13, 0.075, (0, 0, J["neck"] + 0.005), material=M["jacket2"], segments=18), "chest")
    add(kb.cylinder("neck", 0.05, 0.055, 0.1, (0, 0, J["neck"] + 0.045), material=M["skin"], segments=12), "neck")
    # ----- bufanda (anillo al cuello; las colas van en `flow`)
    v, f = kfig.torus_data(0.118, 0.036, 30, 8, (0, 0.006, J["neck"] + 0.035), (0, 0, 1))
    add(kfig.object_from("scarf_ring", v, f, M["scarf"]), "chest")
    # ----- cabeza y cara
    add(kb.ellipsoid("head", (hr * 0.99, hr * 0.95, hr * 1.0), (0, 0, H), material=M["skin"], seg=(24, 14)), "head")
    add(kb.ellipsoid("jaw", (hr * 0.72, hr * 0.62, hr * 0.5), (0, -0.03, H - hr * 0.58), material=M["skin"], seg=(16, 10)), "head")
    for sg in (1, -1):
        ex, ez = sg * 0.071, H - 0.012
        add(kb.ellipsoid(f"eye_w{sg}", (0.049, 0.026, 0.06), (ex, -0.148, ez), material=M["eye"], seg=(14, 10)), "head")
        add(kb.ellipsoid(f"iris{sg}", (0.037, 0.016, 0.05), (ex - sg * 0.002, -0.166, ez - 0.004), material=M["iris"], seg=(14, 10)), "head")
        add(kb.ellipsoid(f"pupil{sg}", (0.019, 0.01, 0.031), (ex - sg * 0.002, -0.176, ez - 0.006), material=M["pupil"], seg=(12, 8)), "head")
        add(kb.ellipsoid(f"hl{sg}", (0.0125, 0.008, 0.0125), (ex + sg * 0.012, -0.18, ez + 0.022), material=M["spark"], seg=(8, 6)), "head")
        add(kb.ellipsoid(f"hl2{sg}", (0.007, 0.006, 0.007), (ex - sg * 0.014, -0.18, ez - 0.02), material=M["spark"], seg=(8, 6)), "head")
        # párpado/pestaña superior y ceja (más agresiva hacia el centro)
        v, f = tube_data([(ex + sg * 0.052, -0.152, ez + 0.03), (ex + sg * 0.03, -0.16, ez + 0.062), (ex - sg * 0.012, -0.162, ez + 0.062), (ex - sg * 0.05, -0.152, ez + 0.03)],
                         [0.004, 0.0075, 0.0075, 0.0035], sides=6, hint=(0, -1, 0))
        add(kfig.object_from(f"lash{sg}", v, f, M["pupil"]), "head")
        v, f = tube_data([(ex + sg * 0.05, -0.145, ez + 0.1), (ex + sg * 0.01, -0.15, ez + 0.086), (ex - sg * 0.04, -0.15, ez + 0.07)],
                         [0.0035, 0.0065, 0.003], sides=6, hint=(0, -1, 0))
        add(kfig.object_from(f"brow{sg}", v, f, M["hair"]), "head")
        add(kb.ellipsoid(f"blush{sg}", (0.026, 0.006, 0.014), (sg * 0.105, -0.133, H - 0.062), material=M["blush"], seg=(10, 6)), "head")
    add(kb.ellipsoid("mouth", (0.028, 0.009, 0.017), (0, -0.162, H - 0.088), material=M["mouth"], seg=(12, 8)), "head")
    add(kb.ellipsoid("nose", (0.011, 0.01, 0.009), (0, -0.168, H - 0.048), material=M["skin"], seg=(8, 6)), "head")
    for sg in (1, -1):
        add(kb.ellipsoid(f"ear{sg}", (0.018, 0.02, 0.032), (sg * 0.172, 0.0, H - 0.015), material=M["skin"], seg=(8, 6)), "head")
    # ----- pelo: casquete + mechones del flequillo y laterales
    add(kb.ellipsoid("hair_cap", (hr * 1.07, hr * 1.06, hr * 1.04), (0, 0.032, H + 0.034), material=M["hair"], seg=(24, 14)), "head")
    fringe = [(-0.12, 0.17), (-0.07, 0.2), (-0.02, 0.215), (0.03, 0.22), (0.08, 0.2), (0.125, 0.165)]
    for i, (fx, fl) in enumerate(fringe):
        crown = V((fx * 0.35, 0.02, H + hr * 1.02))
        brow = V((fx, -hr * 0.93, H + hr * 0.46))
        tip = V((fx * 1.25 + (0.012 if i % 2 else -0.01), -hr * 0.86, H + hr * 0.1 + (0.03 if i % 2 else -0.0)))
        mid = (brow + crown) * 0.5 + V((0, -0.02, 0.03))
        v, f = tube_data(kfig.spline([crown, mid, brow, tip], 5), [0.024, 0.03, 0.027, 0.018, 0.0], sides=7, hint=(0, -1, 0))
        add(kfig.object_from(f"fringe{i}", v, f, M["hair2" if i == 2 else "hair"]), "head")
    for sg in (1, -1):
        v, f = tube_data(kfig.spline([(sg * 0.1, -0.04, H + hr * 0.95), (sg * 0.17, -0.07, H + 0.06), (sg * 0.185, -0.08, H - 0.07), (sg * 0.172, -0.09, H - 0.17)], 5),
                         [0.03, 0.033, 0.028, 0.0], sides=7, hint=(0, -1, 0))
        add(kfig.object_from(f"sidelock{sg}", v, f, M["hair"]), "head")
    add(kb.ellipsoid("hair_tie", (0.04, 0.04, 0.034), (0, 0.158, H + 0.105), material=M["scarf"], seg=(10, 8)), "head")
    # ----- brazos
    for side, sg in ((".L", 1), (".R", -1)):
        ax = sg * sx
        add(kb.ellipsoid("shoulder" + side, (0.07, 0.07, 0.075), (ax, 0, J["shoulder"] - 0.005), material=M["jacket"]), "chest")
        add(kb.limb("uarm" + side, (ax, 0, J["shoulder"] - 0.01), (ax, 0, J["elbow"]), 0.058, 0.049, M["jacket"], segments=12), "upper_arm" + side)
        add(kb.ellipsoid("elbow" + side, (0.052, 0.052, 0.052), (ax, 0, J["elbow"]), material=M["jacket"]), "forearm" + side)
        add(kb.limb("farm" + side, (ax, 0, J["elbow"]), (ax, 0, J["wrist"] + 0.02), 0.048, 0.04, M["jacket"], segments=12), "forearm" + side)
        add(kb.cylinder("cuff" + side, 0.047, 0.047, 0.05, (ax, 0, J["wrist"] + 0.03), material=M["jacket2"], segments=12), "forearm" + side)
        add(kb.ellipsoid("hand" + side, (0.052, 0.058, 0.062), (ax, 0, J["wrist"] - 0.04), material=M["glove"]), "hand" + side)
        add(kb.ellipsoid("thumb" + side, (0.02, 0.026, 0.034), (ax - sg * 0.002, -0.05, J["wrist"] - 0.03), material=M["glove"], seg=(8, 6)), "hand" + side)
        # piernas
        px = sg * hx
        add(kb.limb("thigh" + side, (px, 0, J["hip"] + 0.02), (px, 0, J["knee"]), 0.085, 0.064, M["pants"], segments=12), "thigh" + side)
        add(kb.ellipsoid("knee" + side, (0.066, 0.066, 0.066), (px, 0, J["knee"]), material=M["pants"]), "shin" + side)
        add(kb.limb("shin" + side, (px, 0, J["knee"]), (px, 0, J["ankle"] + 0.04), 0.064, 0.05, M["pants"], segments=12), "shin" + side)
        add(kb.cylinder("boot" + side, 0.066, 0.058, 0.2, (px, 0, J["ankle"] + 0.12), material=M["boots"], segments=14), "shin" + side)
        add(kb.cylinder("boot_top" + side, 0.07, 0.07, 0.03, (px, 0, J["ankle"] + 0.225), material=M["sole"], segments=14), "shin" + side)
        add(kb.box("foot" + side, (0.115, 0.265, 0.09), (px, -0.06, J["ankle"] * 0.55), bevel=0.04, material=M["boots"], smooth=True, seg=3), "foot" + side)
        add(kb.box("sole" + side, (0.12, 0.275, 0.026), (px, -0.062, 0.013), bevel=0.01, material=M["sole"], smooth=True), "foot" + side)
        add(kb.ellipsoid("toecap" + side, (0.062, 0.07, 0.05), (px, -0.17, J["ankle"] * 0.52), material=M["boots"], seg=(10, 8)), "foot" + side)
    # ----- espada (mano derecha): eje a lo largo del hueso de la mano (muñeca → puntas de los dedos = «hacia abajo» en reposo)
    wx, wz = -sx, J["wrist"] - 0.035
    A = V((0, 0, -1))
    C = V((wx, 0, wz))

    def along(d, dx=0.0, dy=0.0):
        return C + A * d + V((dx, dy, 0))

    add(kb.limb("handle", along(-0.095), along(0.1), 0.017, 0.017, M["handle"], segments=10), "hand.R")
    add(kb.ellipsoid("pommel", (0.024, 0.024, 0.018), along(-0.105), material=M["guard"], seg=(10, 8)), "hand.R")
    add(kb.cylinder("tsuba", 0.05, 0.05, 0.014, along(0.108), material=M["guard"], segments=18), "hand.R")
    bl = 0.86
    n = 9
    pts = [along(0.115 + bl * i / n, dx=0.0, dy=-0.0) for i in range(n + 1)]
    # curvatura suave de la hoja (hacia -Y: el lado del filo)
    pts = [p + V((0, -0.018 * (i / n) ** 2 * (bl / 0.86), 0)) for i, p in enumerate(pts)]
    rw = [0.0195] * 8 + [0.014, 0.0]
    rt = [0.0045] * 8 + [0.0035, 0.0]
    v, f = tube_data(pts, rw, rt, sides=6, hint=(1, 0, 0))
    add(kfig.object_from("blade", v, f, M["blade"], smooth=True), "hand.R")
    edge = [p + V((0, -0.0185, 0)) * 0 + V((0, 0, 0)) for p in pts]
    v, f = tube_data([p + V((0, 0, 0)) for p in pts[:-1]], [0.0] + [0.0055] * 7 + [0.0], [0.0] + [0.0055] * 7 + [0.0], sides=6, hint=(1, 0, 0))
    edge_ob = kfig.object_from("edge", [q + V((0, 0, 0)) + V((0, -0.0, 0)) for q in v], f, M["glow"], smooth=True)
    # el filo brillante va sobre el lado del filo: se corre en la dirección del ancho (hint=(1,0,0) => B = T × N ...)
    add(edge_ob, "hand.R")
    body = kb.skin_rigid(arm, P, name + "_Body")

    # ----- malla de movimiento: pelo, bufanda, faldones (forma clave «freeze»)
    flow = poses["flow"](J, skin, M)
    flow_ob = None
    if flow is not None:
        flow_ob = flow.build(name + "_Flow", flow.materials, smooth=True)
        for bone, idx in flow.groups.items():
            vg = flow_ob.vertex_groups.new(name=bone)
            vg.add(idx, 1.0, "REPLACE")
        flow_ob.parent = arm
        mod = flow_ob.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
    return {"arm": arm, "body": body, "flow": flow_ob, "J": J, "pal": pal, "M": M, "skin": skin}


# ----------------------------------------------------------------------------- tela y pelo del héroe
def hero_flow(J, skin, M, wind_f, wind_s, name="HeroFlow"):
    """Construye la malla con forma base = pose de salida y forma clave = pose congelada. Trayectorias en el MUNDO
    (como se verían con cada pose) y se llevan al espacio de reposo con la inversa de la matriz de piel del hueso."""
    sp = Soup()
    mats = [M["hair"], M["scarf"], M["scarf2"], M["cloth"], M["hair2"]]
    sp.materials = mats

    def to_rest(tag, bone, pts):
        inv = skin[tag][bone].inverted()
        return [inv @ V(p) for p in pts]

    def world_from_rest(tag, bone, pts):
        return [skin[tag][bone] @ V(p) for p in pts]

    H = J["head"]
    hr = J["head_r"]

    def item(bone, rest_base, d0s, d0f, length, radii, mat, sides=8, thickness=None, hint=(0, 0, 1), **kw):
        # base en reposo → mundo con cada pose; luego la trayectoria fluye según el viento de cada pose
        base = V(rest_base)
        bs = skin["start"][bone] @ base
        bf = skin["final"][bone] @ base
        ps = flow_path(bs, d0s, length, wind_s, **kw)
        pf = flow_path(bf, d0f, length, wind_f, **kw)
        rs = to_rest("start", bone, ps)
        rf = to_rest("final", bone, pf)
        hs = [skin["start"][bone].to_3x3().inverted() @ V(hint)] * len(rs)
        hf = [skin["final"][bone].to_3x3().inverted() @ V(hint)] * len(rf)
        v0, f0 = tube_data(rs, radii, thickness, sides=sides, hints=hs)
        v1, f1 = tube_data(rf, radii, thickness, sides=sides, hints=hf)
        sp.add(v0, f0, mat, group=bone, alt=v1)

    return sp, item


# ----------------------------------------------------------------------------- centinelas (robots)
ROBOT = {
    "body": "#34406a", "plate": "#6577a8", "trim": "#ff8a2b", "dark": "#171b2b", "visor": "#ff3b3b", "core": "#42f0ff",
    "hazard": "#ffc928", "steel": "#aab4cc",
}


def _robot_mats(prefix, pal):
    M = {r: _m(prefix, pal, r, rough=0.6, metal=0.25) for r in ("body", "plate", "trim", "dark", "hazard")}
    M["steel"] = _m(prefix, pal, "steel", rough=0.35, metal=0.8)
    M["visor"] = kb.mat(f"{prefix}_visor", kb.hex2rgb(pal["visor"]), rough=0.4, emit=kb.hex2rgb(pal["visor"]), emit_strength=7.0)
    M["core"] = kb.mat(f"{prefix}_glow", kb.hex2rgb(pal["core"]), rough=0.4, emit=kb.hex2rgb(pal["core"]), emit_strength=6.0)
    M["lamp"] = kb.mat(f"{prefix}_lamp", kb.hex2rgb(pal["trim"]), rough=0.4, emit=kb.hex2rgb(pal["trim"]), emit_strength=6.0)
    return M


def build_robot(kind, name, pal=None):
    """kind: 'brute' (corpulento) | 'rusher' (flaco, con bastón). Misma jerarquía de huesos que el héroe."""
    pal = {**ROBOT, **(pal or {})}
    brute = kind == "brute"
    if brute:
        J = kfig.humanoid_joints({"scale": 1.0, "ankle": 0.09, "knee": 0.43, "hip": 0.80, "waist": 0.93, "chest": 1.13, "shoulder": 1.29, "neck": 1.36,
                                  "head": 1.52, "head_r": 0.17, "shoulder_x": 0.33, "hip_x": 0.14, "uarm": 0.31, "farm": 0.28, "hand": 0.12, "toe": 0.2})
    else:
        J = kfig.humanoid_joints({"scale": 1.0, "ankle": 0.08, "knee": 0.5, "hip": 0.93, "waist": 1.05, "chest": 1.22, "shoulder": 1.38, "neck": 1.46,
                                  "head": 1.62, "head_r": 0.15, "shoulder_x": 0.2, "hip_x": 0.1, "uarm": 0.3, "farm": 0.29, "hand": 0.12, "toe": 0.17})
    arm = kfig.humanoid_rig(name + "_Rig", J, extra=[("baton", "hand.R", (-J["sx"], 0, J["wrist"] - 0.05), (-J["sx"], 0, J["wrist"] - 0.3))] if not brute else ())
    M = _robot_mats(name, pal)
    P = []

    def add(ob, bone):
        P.append((ob, bone))
        return ob

    sx, hx, H, hr = J["sx"], J["hx"], J["head"], J["head_r"]
    if brute:
        add(kb.ellipsoid("pelvis", (0.25, 0.18, 0.14), (0, 0, J["hip"] + 0.04), material=M["dark"]), "hips")
        for i in range(3):
            add(kb.cylinder(f"ab{i}", 0.19, 0.19, 0.045, (0, 0, J["hip"] + 0.12 + i * 0.055), material=M["dark"] if i % 2 == 0 else M["steel"], segments=16), "spine")
        add(kb.ellipsoid("chest", (0.37, 0.27, 0.29), (0, 0, J["chest"] + 0.01), material=M["body"], seg=(20, 12)), "chest")
        add(kb.ellipsoid("chest_plate", (0.27, 0.085, 0.21), (0, -0.215, J["chest"] + 0.03), material=M["plate"], seg=(16, 10)), "chest")
        add(kb.box("hazard1", (0.3, 0.02, 0.03), (0, -0.285, J["chest"] - 0.1), (0.0, 0.0, 0), bevel=0.006, material=M["hazard"], smooth=True), "chest")
        add(kb.ellipsoid("core", (0.07, 0.04, 0.07), (0, -0.285, J["chest"] + 0.07), material=M["core"], seg=(12, 8)), "chest")
        add(kb.cylinder("neckjoint", 0.09, 0.1, 0.1, (0, 0, J["neck"] + 0.01), material=M["dark"], segments=12), "neck")
        add(kb.box("backpack", (0.4, 0.17, 0.38), (0, 0.27, J["chest"] + 0.02), bevel=0.04, material=M["dark"], smooth=True, seg=3), "chest")
        for sg in (1, -1):
            add(kb.cylinder(f"vent{sg}", 0.05, 0.065, 0.12, (sg * 0.11, 0.37, J["chest"] + 0.2), (math.pi / 2, 0, 0), material=M["lamp"], segments=10), "chest")
        # cabeza: cúpula con visor
        add(kb.ellipsoid("head", (hr * 1.05, hr * 0.95, hr * 0.85), (0, 0, H), material=M["body"], seg=(18, 12)), "head")
        add(kb.box("visor", (hr * 1.25, 0.045, 0.06), (0, -hr * 0.88, H + 0.01), bevel=0.016, material=M["visor"], smooth=True, seg=3), "head")
        add(kb.box("faceplate", (hr * 1.5, 0.05, 0.1), (0, -hr * 0.82, H + 0.01), bevel=0.02, material=M["dark"], smooth=True, seg=3), "head")
        for sg in (1, -1):
            add(kb.cylinder(f"ear{sg}", 0.05, 0.05, 0.06, (sg * hr * 1.0, 0, H - 0.01), (0, math.pi / 2, 0), material=M["trim"], segments=12), "head")
        add(kb.cylinder("antenna", 0.008, 0.008, 0.2, (0.06, 0.02, H + hr * 0.9 + 0.08), material=M["steel"], segments=6), "head")
        add(kb.ellipsoid("antenna_tip", (0.022, 0.022, 0.022), (0.06, 0.02, H + hr * 0.9 + 0.18), material=M["lamp"], seg=(8, 6)), "head")
        for side, sg in ((".L", 1), (".R", -1)):
            ax = sg * sx
            add(kb.ellipsoid("shoulder" + side, (0.17, 0.16, 0.15), (ax * 1.05, 0, J["shoulder"] + 0.005), material=M["trim"]), "chest")
            add(kb.limb("uarm" + side, (ax, 0, J["shoulder"] - 0.02), (ax, 0, J["elbow"]), 0.1, 0.085, M["body"], segments=12), "upper_arm" + side)
            add(kb.ellipsoid("elbow" + side, (0.09, 0.09, 0.09), (ax, 0, J["elbow"]), material=M["dark"]), "forearm" + side)
            add(kb.limb("farm" + side, (ax, 0, J["elbow"]), (ax, 0, J["wrist"] + 0.03), 0.085, 0.11, M["plate"], segments=12), "forearm" + side)
            add(kb.ellipsoid("fist" + side, (0.125, 0.125, 0.13), (ax, 0, J["wrist"] - 0.05), material=M["dark"]), "hand" + side)
            add(kb.cylinder("fistring" + side, 0.115, 0.115, 0.03, (ax, 0, J["wrist"] + 0.02), material=M["trim"], segments=12), "forearm" + side)
            px = sg * hx
            add(kb.limb("thigh" + side, (px, 0, J["hip"] + 0.03), (px, 0, J["knee"]), 0.125, 0.1, M["body"], segments=12), "thigh" + side)
            add(kb.ellipsoid("knee" + side, (0.11, 0.11, 0.11), (px, 0, J["knee"]), material=M["dark"]), "shin" + side)
            add(kb.limb("shin" + side, (px, 0, J["knee"]), (px, 0, J["ankle"] + 0.05), 0.1, 0.085, M["plate"], segments=12), "shin" + side)
            add(kb.box("foot" + side, (0.2, 0.36, 0.12), (px, -0.09, J["ankle"] * 0.6), bevel=0.05, material=M["dark"], smooth=True, seg=3), "foot" + side)
            add(kb.box("toe" + side, (0.2, 0.1, 0.07), (px, -0.25, J["ankle"] * 0.5), bevel=0.03, material=M["trim"], smooth=True, seg=3), "foot" + side)
    else:
        add(kb.ellipsoid("pelvis", (0.16, 0.12, 0.1), (0, 0, J["hip"] + 0.03), material=M["dark"]), "hips")
        add(kb.cylinder("waistc", 0.1, 0.1, 0.16, (0, 0, J["waist"] - 0.03), material=M["steel"], segments=12), "spine")
        add(kb.ellipsoid("chest", (0.21, 0.15, 0.2), (0, 0, J["chest"] + 0.02), material=M["body"], seg=(18, 12)), "chest")
        add(kb.ellipsoid("chest_plate", (0.16, 0.05, 0.14), (0, -0.125, J["chest"] + 0.03), material=M["plate"], seg=(14, 8)), "chest")
        add(kb.ellipsoid("core", (0.045, 0.03, 0.045), (0, -0.165, J["chest"] + 0.04), material=M["core"], seg=(10, 8)), "chest")
        add(kb.cylinder("neckjoint", 0.045, 0.05, 0.1, (0, 0, J["neck"] + 0.01), material=M["dark"], segments=10), "neck")
        add(kb.ellipsoid("head", (hr * 1.05, hr * 1.0, hr * 1.05), (0, 0, H), material=M["body"], seg=(18, 12)), "head")
        add(kb.box("faceplate", (hr * 1.55, 0.05, hr * 1.2), (0, -hr * 0.82, H - 0.005), bevel=0.02, material=M["dark"], smooth=True, seg=3), "head")
        for sg in (1, -1):
            add(kb.ellipsoid(f"eye{sg}", (0.038, 0.022, 0.05), (sg * 0.055, -hr * 0.88 - 0.02, H + 0.005), material=M["visor"], seg=(10, 8)), "head")
        add(kb.box("crest", (0.03, 0.2, 0.09), (0, 0.01, H + hr * 0.95), bevel=0.012, material=M["trim"], smooth=True, seg=3), "head")
        add(kb.cylinder("antenna", 0.007, 0.007, 0.25, (-0.07, 0.03, H + hr * 0.95 + 0.1), material=M["steel"], segments=6), "head")
        for side, sg in ((".L", 1), (".R", -1)):
            ax = sg * sx
            add(kb.ellipsoid("shoulder" + side, (0.085, 0.085, 0.085), (ax, 0, J["shoulder"] - 0.005), material=M["trim"]), "chest")
            add(kb.limb("uarm" + side, (ax, 0, J["shoulder"] - 0.01), (ax, 0, J["elbow"]), 0.05, 0.042, M["steel"], segments=10), "upper_arm" + side)
            add(kb.ellipsoid("elbow" + side, (0.05, 0.05, 0.05), (ax, 0, J["elbow"]), material=M["dark"]), "forearm" + side)
            add(kb.limb("farm" + side, (ax, 0, J["elbow"]), (ax, 0, J["wrist"] + 0.03), 0.042, 0.05, M["body"], segments=10), "forearm" + side)
            add(kb.ellipsoid("hand" + side, (0.062, 0.07, 0.075), (ax, 0, J["wrist"] - 0.04), material=M["dark"]), "hand" + side)
            px = sg * hx
            add(kb.limb("thigh" + side, (px, 0, J["hip"] + 0.02), (px, 0, J["knee"]), 0.065, 0.05, M["body"], segments=10), "thigh" + side)
            add(kb.ellipsoid("knee" + side, (0.055, 0.055, 0.055), (px, 0, J["knee"]), material=M["dark"]), "shin" + side)
            add(kb.limb("shin" + side, (px, 0, J["knee"]), (px, 0, J["ankle"] + 0.04), 0.05, 0.04, M["plate"], segments=10), "shin" + side)
            add(kb.box("foot" + side, (0.1, 0.27, 0.08), (px, -0.07, J["ankle"] * 0.55), bevel=0.035, material=M["dark"], smooth=True, seg=3), "foot" + side)
            add(kb.box("toe" + side, (0.1, 0.08, 0.05), (px, -0.19, J["ankle"] * 0.5), bevel=0.02, material=M["trim"], smooth=True, seg=3), "foot" + side)
        # bastón aturdidor en la mano derecha (eje a lo largo del hueso de la mano, como la espada)
        wx, wz = -sx, J["wrist"] - 0.04
        C = V((wx, 0, wz))
        A = V((0, 0, -1))
        add(kb.limb("baton_grip", C - A * 0.1, C + A * 0.12, 0.024, 0.024, M["dark"], segments=10), "hand.R")
        add(kb.limb("baton_shaft", C + A * 0.12, C + A * 0.62, 0.021, 0.021, M["steel"], segments=10), "hand.R")
        for i, (a, b) in enumerate(((0.2, 0.26), (0.34, 0.4), (0.48, 0.54))):
            add(kb.limb(f"baton_stripe{i}", C + A * a, C + A * b, 0.0235, 0.0235, M["hazard"], segments=10), "hand.R")
        add(kb.limb("baton_tip", C + A * 0.62, C + A * 0.82, 0.03, 0.026, M["lamp"], segments=10), "hand.R")
        add(kb.ellipsoid("baton_cap", (0.026, 0.026, 0.026), C + A * 0.82, material=M["lamp"], seg=(10, 8)), "hand.R")
    body = kb.skin_rigid(arm, P, name + "_Body")
    return {"arm": arm, "body": body, "J": J, "M": M, "pal": pal}


def build_drone(name, pal=None):
    pal = {**ROBOT, **(pal or {})}
    M = _robot_mats(name, pal)
    arm = kb.make_armature(name + "_Rig", [("root", None, (0, 0, 0), (0, 0, 0.1)), ("body", "root", (0, 0, 0), (0, 0, 0.2)), ("ring", "body", (0, 0, 0), (0, 0.2, 0))])
    P = []

    def add(ob, bone):
        P.append((ob, bone))

    add(kb.ellipsoid("shell", (0.23, 0.26, 0.19), (0, 0, 0), material=M["body"], seg=(20, 12)), "body")
    add(kb.ellipsoid("belly", (0.18, 0.2, 0.1), (0, 0, -0.13), material=M["dark"], seg=(14, 8)), "body")
    add(kb.ellipsoid("eye_housing", (0.12, 0.07, 0.12), (0, -0.23, 0.02), material=M["dark"], seg=(14, 10)), "body")
    add(kb.ellipsoid("eye", (0.085, 0.05, 0.085), (0, -0.265, 0.02), material=M["visor"], seg=(14, 10)), "body")
    v, f = kfig.torus_data(0.36, 0.035, 36, 10, (0, 0, 0), (0, 0, 1))
    add(kfig.object_from("ring", v, f, M["trim"]), "ring")
    for sg in (1, -1):
        add(kb.cylinder(f"thruster{sg}", 0.05, 0.075, 0.16, (sg * 0.3, 0.05, -0.04), material=M["dark"], segments=12), "body")
        add(kb.cylinder(f"flame{sg}", 0.06, 0.0, 0.26, (sg * 0.3, 0.05, -0.25), material=M["core"], segments=10), "body")
        add(kb.limb(f"strut{sg}", (sg * 0.2, 0.02, 0.0), (sg * 0.28, 0.05, -0.02), 0.025, 0.025, M["steel"], segments=8), "body")
    add(kb.limb("barrel", (0.0, -0.1, -0.16), (0.0, -0.5, -0.12), 0.04, 0.03, M["dark"], segments=10), "body")
    add(kb.cylinder("muzzle", 0.045, 0.045, 0.05, (0.0, -0.52, -0.12), (math.pi / 2, 0, 0), material=M["lamp"], segments=10), "body")
    add(kb.cylinder("antenna", 0.008, 0.008, 0.3, (-0.1, 0.1, 0.28), (0.15, 0.2, 0), material=M["steel"], segments=6), "body")
    add(kb.ellipsoid("antenna_tip", (0.022, 0.022, 0.022), (-0.115, 0.115, 0.43), material=M["lamp"], seg=(8, 6)), "body")
    body = kb.skin_rigid(arm, P, name + "_Body")
    return {"arm": arm, "body": body, "M": M, "pal": pal}
