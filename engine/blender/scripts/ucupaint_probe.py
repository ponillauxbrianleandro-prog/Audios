"""Sonda Ucupaint (con UI bajo Xvfb): nodo yp + capa de color + capa de imagen con máscara pintada -> horneado -> PNG.
Uso: blender --python ucupaint_probe.py -- OUT_DIR [mask|nomask]   (nomask = control negativo: máscara negra, la capa no debe verse)"""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import kb
import kucu

a = kb.args()
out, mode = a[0], (a[1] if len(a) > 1 else "mask")
os.makedirs(out, exist_ok=True)
kb.reset()
kucu.enable()
ob = kb.plane("Panel", (1, 1))
kb.unwrap(ob, margin=0.0)
mat = bpy.data.materials.new("UcuMat")
mat.use_nodes = True
ob.data.materials.append(mat)
yp, node = kucu.new_node(ob, mat)
print("canales:", [c.name for c in yp.channels])
print(kucu.color_layer("Base", (0.12, 0.35, 0.2)), kucu.image_layer("Paint", 256, mask=True))
print("capas:", [(l.name, l.type) for l in yp.layers])
n = 256
yy, xx = np.mgrid[0:n, 0:n]
inside = (xx - 128) ** 2 + (yy - 128) ** 2 < 70 ** 2
px = np.zeros((n, n, 4), dtype=np.float32)
px[:] = (0.9, 0.2, 0.1, 1.0)
bpy.data.images["Paint"].pixels.foreach_set(px.ravel())
mpx = np.zeros((n, n, 4), dtype=np.float32)
mpx[..., 3] = 1.0
if mode == "mask":
    mpx[inside, :3] = 1.0
bpy.data.images["Mask (Paint)"].pixels.foreach_set(mpx.ravel())
print("bake:", kucu.bake_all())
img = bpy.data.images.get("UcuMat Color")
img.filepath_raw = os.path.join(out, f"ucu_{mode}.png")
img.file_format = "PNG"
img.save()
print("UCU_PROBE_DONE", img.size[:])
if not bpy.app.background:
    bpy.ops.wm.quit_blender()
