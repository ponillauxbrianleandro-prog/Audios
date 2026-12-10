"""Blender (bpy) sanity check: relight a depth/normal-less object with a rim + key and write a small PNG. Final-varnish use only."""
import sys, time
import bpy
out = sys.argv[1] if len(sys.argv) > 1 else "cache/bpy_test.png"
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
try:
    sc.cycles.device = "CPU"; sc.cycles.samples = 16
except Exception:
    pass
sc.render.resolution_x = sc.render.resolution_y = 256
bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=48, ring_count=24)
ob = bpy.context.object
bpy.ops.object.shade_smooth()
m = bpy.data.materials.new("m"); m.use_nodes = True
m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.8, 0.35, 0.5, 1)
ob.data.materials.append(m)
for name, loc, e, col in (("key", (3, -3, 4), 800, (1, 0.8, 0.6)), ("rim", (-3, 3, 2), 500, (0.4, 0.7, 1.0))):
    ld = bpy.data.lights.new(name, "AREA"); ld.energy = e; ld.color = col
    lo = bpy.data.objects.new(name, ld); lo.location = loc; sc.collection.objects.link(lo)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); cam.location = (0, -5, 0.5); cam.rotation_euler = (1.5, 0, 0)
sc.collection.objects.link(cam); sc.camera = cam
sc.render.filepath = out
t = time.time(); bpy.ops.render.render(write_still=True)
print("bpy", bpy.app.version_string, "engine", sc.render.engine, "render s", round(time.time() - t, 2), "->", out)
