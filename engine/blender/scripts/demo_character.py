"""Demo: personaje modular -> vistas Workbench + clip 'walk' + GLB. Uso: blender -b --python demo_character.py -- OUT_DIR"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import kb
import kchar

out = kb.args()[0]
os.makedirs(out, exist_ok=True)
kb.reset()
kb.world_color((0.55, 0.62, 0.7))
kb.sun((55, 0, 35), 3.0)
c = kchar.build_humanoid({"helmet": "visor", "weapon": "sword"}, "Hero")
arm = c["armature"]
print("STATS", kb.stats(c["body"]))
# vistas de inspección (frente, 3/4, lado)
for nm, loc in (("front", (0, -3.2, 0.7)), ("three_quarter", (2.2, -2.4, 1.0)), ("side", (3.2, 0, 0.7))):
    kb.camera(loc, (0, 0, 0.65), lens=50)
    kb.render(os.path.join(out, f"{nm}.png"), res=(480, 640))
# clip de caminata (8 cuadros por ciclo, bucle)
sc = bpy_scene = kb.bpy.context.scene
sc.render.fps = 24
for i in range(9):
    kchar.pose_walk(arm, 2 * math.pi * i / 8)
    kb.key_pose(arm, 1 + i * 3)
kb.set_action_name(arm, "walk")
sc.frame_start, sc.frame_end = 1, 25
kb.export_glb(os.path.join(out, "hero.glb"))
kb.save_blend(os.path.join(out, "hero.blend"))
print("DEMO_OK")
