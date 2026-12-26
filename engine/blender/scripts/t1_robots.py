"""T1 · centinelas: construye el corpulento («brute»), el flaco con bastón («rusher») y el dron; los posa y exporta.
Uso: engine blender run engine/blender/scripts/t1_robots.py OUT_DIR [lab]"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import bpy
import kb
import kcast
import kfig
from kfig import aim

OUT = kb.args()[0]
LAB = "lab" in kb.args()[1:]
os.makedirs(OUT, exist_ok=True)


# ---------------------------------------------------------------------------- brute: recibe el golpe (sale despedido hacia atrás = +Y)
def brute_start(a):
    aim(a, "hips", (0, -0.2, 0.98))
    aim(a, "spine", (0, -0.28, 0.96))
    aim(a, "chest", (0, -0.2, 0.98), -10)
    aim(a, "neck", (0, -0.1, 0.99))
    aim(a, "head", (0, -0.3, 0.95))
    aim(a, "upper_arm.R", (-0.35, -0.7, 0.2))
    aim(a, "forearm.R", (-0.2, -0.85, 0.35))
    aim(a, "hand.R", (-0.1, -0.9, 0.3))
    aim(a, "upper_arm.L", (0.45, -0.6, 0.0))
    aim(a, "forearm.L", (0.3, -0.9, 0.2))
    aim(a, "hand.L", (0.2, -0.9, 0.2))
    aim(a, "thigh.R", (-0.1, -0.6, -0.8))
    aim(a, "shin.R", (-0.05, 0.25, -0.95))
    aim(a, "foot.R", (-0.05, -0.8, -0.3))
    aim(a, "thigh.L", (0.12, 0.3, -0.95))
    aim(a, "shin.L", (0.08, 0.5, -0.85))
    aim(a, "foot.L", (0.05, -0.5, -0.8))


def brute_final(a):
    # golpeado en el peto: el torso se arquea ~45° hacia atrás, los brazos salen despedidos y las piernas quedan en el aire
    aim(a, "hips", (0.0, 0.58, 0.81))
    aim(a, "spine", (0.0, 0.68, 0.73))
    aim(a, "chest", (-0.04, 0.72, 0.69), -14)
    aim(a, "neck", (0.0, 0.5, 0.86))
    aim(a, "head", (0.1, 0.55, 0.83))
    aim(a, "upper_arm.R", (-0.82, 0.28, 0.5))
    aim(a, "forearm.R", (-0.78, 0.2, 0.6))
    aim(a, "hand.R", (-0.6, 0.3, 0.74))
    aim(a, "upper_arm.L", (0.8, 0.12, 0.58))
    aim(a, "forearm.L", (0.86, 0.3, 0.42))
    aim(a, "hand.L", (0.9, 0.3, 0.3))
    aim(a, "thigh.R", (-0.16, -0.9, -0.15))
    aim(a, "shin.R", (-0.1, -0.2, -0.97))
    aim(a, "foot.R", (-0.1, -0.75, -0.55))
    aim(a, "thigh.L", (0.25, -0.78, 0.2))
    aim(a, "shin.L", (0.22, 0.35, -0.9))
    aim(a, "foot.L", (0.1, -0.5, -0.8))


# ---------------------------------------------------------------------------- rusher: salta sobre la heroína con el bastón en alto
def rusher_start(a):
    aim(a, "hips", (0.0, -0.3, 0.95))
    aim(a, "spine", (0.0, -0.4, 0.92))
    aim(a, "chest", (0.05, -0.38, 0.92), 10)
    aim(a, "neck", (0, -0.2, 0.98))
    aim(a, "head", (0, -0.35, 0.94))
    aim(a, "upper_arm.R", (-0.2, 0.2, 0.96))
    aim(a, "forearm.R", (-0.05, 0.3, 0.95))
    aim(a, "hand.R", (0.0, -0.1, 1.0))
    aim(a, "upper_arm.L", (0.4, -0.75, 0.2))
    aim(a, "forearm.L", (0.3, -0.9, 0.25))
    aim(a, "hand.L", (0.3, -0.9, 0.3))
    aim(a, "thigh.R", (-0.1, -0.78, -0.55))
    aim(a, "shin.R", (-0.05, 0.1, -1.0))
    aim(a, "foot.R", (-0.05, -0.8, -0.4))
    aim(a, "thigh.L", (0.1, 0.4, -0.9))
    aim(a, "shin.L", (0.1, 0.7, -0.7))
    aim(a, "foot.L", (0.05, -0.6, -0.7))


def rusher_final(a):
    aim(a, "hips", (0.04, -0.42, 0.9))
    aim(a, "spine", (0.05, -0.52, 0.85))
    aim(a, "chest", (0.08, -0.5, 0.86), 22)
    aim(a, "neck", (0, -0.25, 0.97))
    aim(a, "head", (-0.1, -0.45, 0.89))
    aim(a, "upper_arm.R", (-0.25, -0.05, 0.97))
    aim(a, "forearm.R", (-0.1, -0.5, 0.86))
    aim(a, "hand.R", (0.0, -0.75, 0.66))
    aim(a, "upper_arm.L", (0.55, -0.7, 0.35))
    aim(a, "forearm.L", (0.4, -0.9, 0.15))
    aim(a, "hand.L", (0.3, -0.9, 0.2))
    aim(a, "thigh.R", (-0.12, -0.82, -0.3))
    aim(a, "shin.R", (-0.05, 0.2, -0.98))
    aim(a, "foot.R", (-0.05, -0.8, -0.5))
    aim(a, "thigh.L", (0.1, 0.62, -0.78))
    aim(a, "shin.L", (0.12, 0.92, -0.2))
    aim(a, "foot.L", (0.05, 0.5, -0.8))


def drone_start(a):
    aim(a, "body", (0.0, 0.0, 1.0))


def drone_final(a):
    aim(a, "body", (-0.12, -0.2, 0.97), 10)


def animate(arm, ps, pf, name="act"):
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.frame_start, sc.frame_end = 1, 14
    kb.clear_pose(arm)
    ps(arm)
    kb.key_pose(arm, 1)
    kb.clear_pose(arm)
    pf(arm)
    kb.key_pose(arm, 14)
    kb.set_action_name(arm, name)


def lab(tag, frames=(1, 14)):
    views = {"frente": ((0, -4.2, 1.0), (0, 0, 0.85)), "tres": ((3.0, -3.4, 1.4), (0, 0, 0.85)), "lado": ((4.2, 0, 1.0), (0, 0, 0.85))}
    sc = bpy.context.scene
    for fr in frames:
        sc.frame_set(fr)
        bpy.context.view_layer.update()
        for vn, (loc, tgt) in views.items():
            kb.camera(loc, tgt, lens=50)
            kb.render(os.path.join(OUT, f"lab_{tag}_{'s' if fr == 1 else 'f'}_{vn}.png"), res=(400, 560))
            for o in [o for o in bpy.data.objects if o.type == "CAMERA"]:
                bpy.data.objects.remove(o, do_unlink=True)


def build(kind, name, ps, pf, pal=None):
    kb.reset()
    kb.world_color((0.46, 0.5, 0.58))
    kb.sun((55, 0, 35), 3.0)
    r = kcast.build_robot(kind, name, pal) if kind != "drone" else kcast.build_drone(name, pal)
    animate(r["arm"], ps, pf)
    print("STATS", name, kb.stats(r["body"]))
    if LAB:
        lab(name)
    kb.export_glb(os.path.join(OUT, f"{name.lower()}.glb"))
    kb.save_blend(os.path.join(OUT, f"{name.lower()}.blend"))


build("brute", "Brute", brute_start, brute_final, {"body": "#4a5c96", "plate": "#93a8dc", "dark": "#232842"})
build("rusher", "Rusher", rusher_start, rusher_final, {"body": "#555ca3", "plate": "#b3a6ea", "trim": "#ff5aa5", "dark": "#262a48"})
build("drone", "Drone", drone_start, drone_final, {"body": "#58609c", "dark": "#232842"})
print("ROBOTS_OK")
