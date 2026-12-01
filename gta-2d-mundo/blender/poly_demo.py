"""poly_demo.py -- Demuestra el agregado 'poligonoso': mismo héroe con Subsurf 2 (liso) vs 1 + flat shading + Decimate. Salida: out/v2_tests/poligonoso_demo.png"""
import sys, os, math
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
import bpy
from mathutils import Vector
from blender.common import *
from blender.hero import Hero
from PIL import Image
sc = reset((640, 640), 16)
sky_world(10, 235, 0.8); add_light_sun((62, 0, 235), 4.0)
b = MB('f'); b.box(principled('fl', '#6a6a6e', rough=0.9), (0, 0, -0.05), (40, 40, 0.1)); b.finish()
h = Hero(dict(jacket='#4e2e1a', jacket_rib='#2a2420', jeans='#2a3a56', shirt='#6a3a30', hair_root='#bfa06a', hair_tip='#7a4a30', skin='#c89070', boots='#6a4228'))
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 55
pose = dict(yaw=25, head_yaw=30, amp=0.0, stance_w=10, arm_R=-10, elbow_R=40, arm_L=-8, elbow_L=36)
h.pose(pose, 0, 0)
cam.location = (3.4, -4.6, 1.35); cam.rotation_euler = (Vector((0, 0, 1.0)) - Vector(cam.location)).to_track_quat('-Z', 'Y').to_euler()
sc.cycles.use_denoising = True
def render(path):
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)
sc.render.image_settings.file_format = 'PNG'
render('/tmp/claude-0/b/poly_smooth.png')
# modo poligonoso: subsurf 0, flat shading en todo, bevel suave en cajas
for ob in h.objs:
    for md in ob.modifiers:
        if md.type == 'SUBSURF': md.levels = 1; md.render_levels = 1
    if ob.type == 'MESH' and ob is not h.head:
        for p in ob.data.polygons: p.use_smooth = False
h.head.modifiers.new('dec', 'DECIMATE').ratio = 0.18
for p in h.head.data.polygons: p.use_smooth = False
render('/tmp/claude-0/b/poly_flat.png')
a = Image.open('/tmp/claude-0/b/poly_smooth.png'); c = Image.open('/tmp/claude-0/b/poly_flat.png')
m = Image.new('RGB', (1280, 640)); m.paste(a, (0, 0)); m.paste(c, (640, 0))
os.makedirs(os.path.join(HERE, 'out', 'v2_tests'), exist_ok=True); m.save(os.path.join(HERE, 'out', 'v2_tests', 'poligonoso_demo.png')); print('OK')
