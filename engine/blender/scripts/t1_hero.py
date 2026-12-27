"""T1 · protagonista: construye la espadachina, la posa (salida y congelado), anima y exporta.
Uso: engine blender run engine/blender/scripts/t1_hero.py OUT_DIR [lab]
  lab  -> además de exportar, renderiza vistas de inspección (Workbench, con color) de reposo / salida / congelado."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import bpy
import kb
import kcast
import kfig
from kfig import aim
from mathutils import Vector as V

OUT = kb.args()[0]
LAB = "lab" in kb.args()[1:]
HEAD_ROLL = float(next((a.split("=")[1] for a in kb.args()[1:] if a.startswith("roll=")), "0"))   # giro de la cabeza hacia su derecha (mirar a cámara)
os.makedirs(OUT, exist_ok=True)

# ----------------------------------------------------------------------------- poses (el personaje mira a -Y; +X = su izquierda)
WIND_F = V((0.15, 1.0, 0.55))   # congelado: el aire corre hacia atrás/arriba (cae hacia delante)
WIND_S = V((0.0, 0.55, -0.15))  # salida: casi colgando


def pose_final(a):
    aim(a, "hips", (0.04, -0.30, 0.95), 12)
    aim(a, "spine", (0.05, -0.40, 0.91), 8)
    aim(a, "chest", (0.10, -0.38, 0.92), 28)
    aim(a, "neck", (-0.04, -0.30, 0.95))
    aim(a, "head", (-0.20, -0.50, 0.84), HEAD_ROLL)
    aim(a, "upper_arm.R", (-0.50, -0.75, -0.30))
    aim(a, "forearm.R", (-0.30, -0.90, -0.12))
    aim(a, "hand.R", (-0.22, -0.78, -0.58))
    aim(a, "upper_arm.L", (0.75, 0.40, 0.42))
    aim(a, "forearm.L", (0.90, 0.30, 0.18))
    aim(a, "hand.L", (0.90, 0.25, 0.10))
    aim(a, "thigh.R", (-0.10, -0.75, -0.55))
    aim(a, "shin.R", (-0.06, -0.22, -0.95))
    aim(a, "foot.R", (-0.05, -0.85, -0.35))
    aim(a, "thigh.L", (0.15, 0.60, -0.75))
    aim(a, "shin.L", (0.10, 0.85, 0.30))
    aim(a, "foot.L", (0.10, 0.60, -0.70))


def pose_start(a):
    aim(a, "hips", (0.0, -0.12, 0.99))
    aim(a, "spine", (0.0, -0.15, 0.98))
    aim(a, "chest", (-0.05, -0.10, 0.99), -22)
    aim(a, "neck", (0, -0.1, 0.99))
    aim(a, "head", (0.04, -0.45, 0.89))
    aim(a, "upper_arm.R", (-0.25, 0.50, 0.82))
    aim(a, "forearm.R", (-0.05, 0.75, 0.62))
    aim(a, "hand.R", (0.0, 0.85, 0.50))
    aim(a, "upper_arm.L", (0.50, -0.70, 0.10))
    aim(a, "forearm.L", (0.35, -0.90, 0.15))
    aim(a, "hand.L", (0.30, -0.9, 0.2))
    aim(a, "thigh.R", (-0.10, -0.50, -0.85))
    aim(a, "shin.R", (-0.10, 0.20, -0.95))
    aim(a, "foot.R", (-0.05, -0.7, -0.5))
    aim(a, "thigh.L", (0.10, -0.15, -0.98))
    aim(a, "shin.L", (0.08, 0.45, -0.88))
    aim(a, "foot.L", (0.05, -0.5, -0.8))


def flow(J, skin, M):
    sp, item = kcast.hero_flow(J, skin, M, WIND_F, WIND_S)
    H, hr = J["head"], J["head_r"]
    # coleta: cinco mechones de largos distintos (cara ancha vertical: se lee de costado)
    for k, (dx, ln, ph, mat, w) in enumerate(((0.0, 0.62, 0.0, 0, 0.062), (0.04, 0.52, 1.2, 4, 0.055), (-0.04, 0.5, 2.1, 0, 0.055),
                                              (0.075, 0.38, 0.7, 4, 0.045), (-0.075, 0.36, 2.8, 0, 0.045))):
        item("head", (dx, 0.168, H + 0.1), (dx * 2, 1.0, 0.25), (dx * 3, 1.0, 0.35), ln, [w * 0.8, w, w * 0.9, w * 0.62, w * 0.3, 0.0], mat, sides=8,
             thickness=[w * 0.55, w * 0.6, w * 0.55, w * 0.4, w * 0.2, 0.0], hint=(1, 0, 0),
             droop=0.18, wave=0.10, waves=1.6, side=(1, 0, 0), phase=ph, n=7)
    # mechones traseros cortos
    for k, (dx, ph) in enumerate(((0.09, 0.4), (-0.09, 1.6))):
        item("head", (dx, 0.15, H + 0.0), (dx * 3, 0.9, 0.0), (dx * 3, 1.0, 0.1), 0.28, [0.036, 0.04, 0.032, 0.016, 0.0], 4, sides=7,
             thickness=[0.022, 0.024, 0.02, 0.01, 0.0], hint=(1, 0, 0), droop=0.12, wave=0.1, waves=1.3, side=(1, 0, 0), phase=ph, n=5)
    # bufanda: dos colas largas (cintas anchas, cara vertical)
    for k, (dx, ln, ph, mat) in enumerate(((0.045, 0.95, 0.0, 1), (-0.05, 0.72, 1.7, 2))):
        item("chest", (dx, 0.1, J["neck"] + 0.01), (dx * 2, 1.0, 0.1), (dx * 2, 1.0, 0.35), ln, [0.085, 0.09, 0.088, 0.078, 0.055, 0.0], mat, sides=8,
             thickness=[0.012, 0.012, 0.011, 0.01, 0.008, 0.0], hint=(1, 0, 0), droop=0.12, wave=0.16, waves=2.2, side=(1, 0, 0), phase=ph, n=9)
    # faldones de la chaqueta
    for k, (dx, ln, ph) in enumerate(((0.085, 0.3, 0.3), (-0.085, 0.3, 1.0))):
        item("hips", (dx, 0.17, J["waist"] - 0.1), (dx, 1.0, -0.2), (dx * 2, 1.0, 0.1), ln, [0.075, 0.078, 0.07, 0.05, 0.0], 3, sides=7,
             thickness=[0.013, 0.013, 0.012, 0.009, 0.0], hint=(1, 0, 0), droop=0.1, wave=0.09, waves=1.5, side=(1, 0, 0), phase=ph, n=5)
    return sp


# ----------------------------------------------------------------------------- construcción
kb.reset()
kb.world_color((0.46, 0.5, 0.58))
kb.sun((55, 0, 35), 3.0)
hero = kcast.build_hero({"start": pose_start, "final": pose_final, "flow": flow}, "Hero")
arm, body, flow_ob = hero["arm"], hero["body"], hero["flow"]
print("STATS body", kb.stats(body))
print("STATS flow", kb.stats(flow_ob))

# ----------------------------------------------------------------------------- animación: salida (f1) -> medio (f8) -> congelado (f14)
sc = bpy.context.scene
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, 14
kb.clear_pose(arm)
pose_start(arm)
kb.key_pose(arm, 1)
kb.clear_pose(arm)
pose_final(arm)
kb.key_pose(arm, 14)
kb.set_action_name(arm, "act")
if arm.animation_data and arm.animation_data.action:
    for fc in arm.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
sk = flow_ob.data.shape_keys.key_blocks["freeze"]
sk.value = 0.0
sk.keyframe_insert("value", frame=1)
sk.value = 1.0
sk.keyframe_insert("value", frame=14)
if flow_ob.data.shape_keys.animation_data and flow_ob.data.shape_keys.animation_data.action:
    flow_ob.data.shape_keys.animation_data.action.name = "act_flow"

if LAB:
    views = {"frente": ((0, -4.2, 1.0), (0, 0, 0.9)), "tres_cuartos": ((3.0, -3.4, 1.3), (0, 0, 0.9)), "lado": ((4.2, 0, 1.0), (0, 0, 0.9)), "espalda": ((-0.6, 4.2, 1.3), (0, 0, 0.9))}
    for tag, fr in (("salida", 1), ("congelado", 14)):
        sc.frame_set(fr)
        bpy.context.view_layer.update()
        for vn, (loc, tgt) in views.items():
            kb.camera(loc, tgt, lens=50)
            kb.render(os.path.join(OUT, f"lab_{tag}_{vn}.png"), res=(480, 640))
            for o in [o for o in bpy.data.objects if o.type == "CAMERA"]:
                bpy.data.objects.remove(o, do_unlink=True)
def to_godot(v):
    return [round(v.x, 4), round(v.z, 4), round(-v.y, 4)]


def key_points():
    pb = arm.pose.bones["sword"]
    mw = arm.matrix_world
    head = mw @ pb.head
    d = (mw.to_3x3() @ (pb.tail - pb.head)).normalized()
    pts = {"base": to_godot(head + d * 0.10), "tip": to_godot(head + d * 0.96), "mid": to_godot(head + d * 0.55)}
    for bn in ("hips", "chest", "head", "hand.R", "hand.L", "foot.R", "foot.L"):
        b = arm.pose.bones[bn]
        pts[bn] = to_godot(mw @ b.head)
        pts[bn + ".tail"] = to_godot(mw @ b.tail)
    return pts


keys = {"fps": 24, "frames": 14, "samples": []}
for i in range(27):          # cada medio cuadro de f1 a f14
    f = 1 + i * 0.5
    sc.frame_set(int(f), subframe=f - int(f))
    bpy.context.view_layer.update()
    keys["samples"].append({"t": round((f - 1) / 24, 5), **key_points()})
sc.frame_set(14)
bpy.context.view_layer.update()
keys["final"] = key_points()
sc.frame_set(1)
bpy.context.view_layer.update()
keys["start"] = key_points()
import json
json.dump(keys, open(os.path.join(OUT, "hero_keys.json"), "w"), indent=1)
kb.export_glb(os.path.join(OUT, "hero.glb"))
kb.save_blend(os.path.join(OUT, "hero.blend"))
print("HERO_OK")
