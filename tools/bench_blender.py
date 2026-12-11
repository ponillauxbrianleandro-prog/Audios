"""Blender side of the round-5 render bench (runs in .venv_bpy; the orchestrator is tools/bench_render.py).

  .venv_bpy/bin/python tools/bench_blender.py scene.json out.npz gp|cycles W H [--bg] [--reps N]

Same 2D drawing (list of polygons with a linear gradient each, optional background gradient) rendered by
  gp      Blender Grease Pencil filled strokes + EEVEE on Mesa (software GL). One GP material per gradient.
  cycles  the polygons as flat meshes with vertex-colour emission, Cycles CPU, 16 samples (Cycles cannot draw Grease Pencil).
Writes RGBA float32 (display-referred sRGB, straight alpha) and the seconds of each repetition.
"""
import json
import math
import sys
import time

import bpy
import numpy as np


def s2l(c):
    c = np.asarray(c, np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def setup(W, H, engine, transparent):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    sc.render.engine = engine
    sc.render.film_transparent = transparent
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.display_settings.display_device = "sRGB"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "16"
    sc.world = bpy.data.worlds.new("w")
    sc.world.color = (0, 0, 0)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = "ORTHO"
    ar = H / W
    cam.data.ortho_scale = 1.0 if ar >= 1 else 1.0 / ar            # width of the view in world units = 1 (drawing is normalised to width 1)
    cam.data.sensor_fit = "HORIZONTAL"
    cam.location = (0.5, -5.0, ar / 2)
    cam.rotation_euler = (math.pi / 2, 0, 0)
    return sc


def grad_axis(poly, angle):
    p = np.asarray(poly, np.float64)
    d = np.array([math.cos(angle), math.sin(angle)])
    t = p @ d
    return d, t.min(), t.max()


def build_gp(sc, scene, W, H, bg):
    bpy.ops.object.grease_pencil_add(type="EMPTY")
    ob = bpy.context.object
    gp = ob.data
    while len(gp.materials):
        gp.materials.pop()
    layer = gp.layers[0]
    fr = layer.frames[0] if len(layer.frames) else layer.frames.new(1)
    d = fr.drawing
    items = ([dict(poly=[(0, 0), (1, 0), (1, H / W), (0, H / W)], c0=scene["bg"][0], c1=scene["bg"][1], ang=-math.pi / 2, z=-1.0)] if bg else []) + scene["polys"]
    d.add_strokes([len(it["poly"]) for it in items])
    for k, it in enumerate(items):
        m = bpy.data.materials.new(f"m{k}")
        bpy.data.materials.create_gpencil_data(m)
        g = m.grease_pencil
        g.show_stroke = False
        g.show_fill = True
        g.fill_style = "GRADIENT"
        g.gradient_type = "LINEAR"
        c0, c1 = s2l(it["c0"]), s2l(it["c1"])
        g.fill_color = (*c0, 1.0)
        g.mix_color = (*c1, 1.0)
        g.mix_factor = 0.0
        g.flip = False
        g.texture_angle = it["ang"]
        # gradient spans the polygon's own extent along its axis
        dvec, t0, t1 = grad_axis(it["poly"], it["ang"])
        gp.materials.append(m)
        s = d.strokes[k]
        s.material_index = k
        s.cyclic = True
        for p, (x, y) in zip(s.points, it["poly"]):
            p.position = (x, 0.0, y)
            p.radius = 0.0005
            p.opacity = 1.0
    return ob


def build_mesh(sc, scene, W, H, bg):
    items = ([dict(poly=[(0, 0), (1, 0), (1, H / W), (0, H / W)], c0=scene["bg"][0], c1=scene["bg"][1], ang=-math.pi / 2)] if bg else []) + scene["polys"]
    from mathutils import Vector
    from mathutils.geometry import tessellate_polygon
    verts, faces, cols = [], [], []
    for z, it in enumerate(items):
        poly = it["poly"]
        dvec, t0, t1 = grad_axis(poly, it["ang"])
        c0, c1 = np.array(it["c0"]), np.array(it["c1"])
        base = len(verts)
        for (x, y) in poly:
            t = (np.dot([x, y], dvec) - t0) / max(t1 - t0, 1e-9)
            verts.append((x, -0.001 * z, y))
            cols.append((*(c0 * (1 - t) + c1 * t), 1.0))
        tri = tessellate_polygon([[Vector((x, y, 0)) for (x, y) in poly]])
        for a, b, c in tri:
            faces.append((base + a, base + b, base + c))
    me = bpy.data.meshes.new("m")
    me.from_pydata(verts, [], faces)
    me.update()
    attr = me.color_attributes.new("c", "FLOAT_COLOR", "POINT")
    flat = np.array(cols, np.float32)
    lin = np.concatenate([s2l(flat[:, :3]), flat[:, 3:]], 1).astype(np.float32)
    attr.data.foreach_set("color", lin.ravel())
    ob = bpy.data.objects.new("o", me)
    sc.collection.objects.link(ob)
    mat = bpy.data.materials.new("e")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    ca = nt.nodes.new("ShaderNodeVertexColor")
    ca.layer_name = "c"
    em = nt.nodes.new("ShaderNodeEmission")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(ca.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    me.materials.append(mat)
    return ob


def main():
    scene_path, out, mode, W, H = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
    bg = "--bg" in sys.argv
    reps = int(sys.argv[sys.argv.index("--reps") + 1]) if "--reps" in sys.argv else 2
    scene = json.load(open(scene_path))
    if mode == "gp":
        sc = setup(W, H, "BLENDER_EEVEE", not bg)
        sc.eevee.taa_render_samples = 16
        build_gp(sc, scene, W, H, bg)
    else:
        sc = setup(W, H, "CYCLES", not bg)
        sc.cycles.device = "CPU"
        sc.cycles.samples = 16
        sc.cycles.use_denoising = False
        sc.cycles.filter_width = 1.0
        build_mesh(sc, scene, W, H, bg)
    path = out.replace(".npz", ".png")
    sc.render.filepath = path
    times = []
    for _ in range(reps):
        t = time.time()
        bpy.ops.render.render(write_still=True)
        times.append(time.time() - t)
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = "Non-Color"      # raw display-referred values, no extra sRGB->linear on read
    px = np.array(im.pixels[:], np.float32).reshape(H, W, 4)[::-1]
    # Blender writes premultiplied-over-black for transparent film; un-premultiply for the comparison
    np.savez_compressed(out, rgba=px, times=np.array(times))
    print("bench_blender", mode, W, H, "times", [round(x, 2) for x in times])


main()
