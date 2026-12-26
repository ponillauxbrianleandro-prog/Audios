"""kb: biblioteca de producción 3D del motor Kernel (se ejecuta DENTRO de Blender, en headless).

Convenciones: metros, +Z arriba, el personaje MIRA HACIA -Y (vista frontal de Blender) -> en glTF/Godot mira a +Z.
Cada parte se crea con su transformación ya horneada en la malla (objeto con transformación identidad).
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

# ----------------------------------------------------------------------------- escena
_MATS = {}


def reset():
    """Escena vacía. En -b recarga ajustes de fábrica; con UI (Xvfb) vacía los datos sin tocar ventanas/áreas."""
    if bpy.app.background:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    else:
        for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.armatures, bpy.data.actions,
                     bpy.data.images, bpy.data.cameras, bpy.data.lights, bpy.data.node_groups):
            for it in list(coll):
                coll.remove(it)
    _MATS.clear()
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    return sc


def mat(name, color, rough=0.7, metal=0.0, emit=None, emit_strength=1.0, image=None):
    """Material Principled BSDF (se exporta bien a glTF). `image`: ruta de textura para Base Color."""
    if name in _MATS and _MATS[name].name in bpy.data.materials:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color[:3], 1.0)  # color de vista (Workbench): las hojas de inspección salen coloreadas
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color[:3], 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit[:3], 1.0)
        b.inputs["Emission Strength"].default_value = emit_strength
    if image:
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(image)
        m.node_tree.links.new(t.outputs["Color"], b.inputs["Base Color"])
    _MATS[name] = m
    return m


def hex2rgb(h):
    h = h.lstrip("#")
    lin = lambda c: (c / 12.92) if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))


# ----------------------------------------------------------------------------- primitivas (geometría limpia)
def _finish(name, bm, material, loc, rot, smooth):
    me = bpy.data.meshes.new(name)
    M = Matrix.Translation(loc) @ Euler(tuple(rot), "XYZ").to_matrix().to_4x4()
    bm.transform(M)  # transformación horneada: el objeto queda en identidad
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    if material:
        me.materials.append(material)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def box(name, size, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, material=None, smooth=False, seg=2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, calc_uvs=True)
    for v in bm.verts:
        v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), offset=bevel, offset_type="OFFSET",
                        segments=seg, profile=0.5, affect="EDGES")
    return _finish(name, bm, material, loc, rot, smooth)


def plane(name, size=(1.0, 1.0), loc=(0, 0, 0), rot=(0, 0, 0), material=None):
    """Un solo cuadrilátero con UV que llenan [0,1]² (ideal para texturas y pruebas de horneado)."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5, calc_uvs=True)
    for v in bm.verts:
        v.co.x *= size[0]; v.co.y *= size[1]
    return _finish(name, bm, material, loc, rot, False)


def ellipsoid(name, radii, loc=(0, 0, 0), rot=(0, 0, 0), material=None, seg=(14, 9), smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg[0], v_segments=seg[1], radius=1.0, calc_uvs=True)
    for v in bm.verts:
        v.co.x *= radii[0]; v.co.y *= radii[1]; v.co.z *= radii[2]
    return _finish(name, bm, material, loc, rot, smooth)


def cylinder(name, r1, r2, depth, loc=(0, 0, 0), rot=(0, 0, 0), material=None, segments=12, smooth=True, caps=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=caps, cap_tris=False, segments=segments, radius1=r1, radius2=r2, depth=depth, calc_uvs=True)
    return _finish(name, bm, material, loc, rot, smooth)


def limb(name, p0, p1, r0, r1, material=None, segments=10):
    """Cilindro cónico entre dos puntos 3D (p0 = extremo de radio r0)."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    mid = (p0 + p1) / 2
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    e = q.to_euler("XYZ")
    # create_cone: radius1 en -Z (base), radius2 en +Z: el eje local +Z apunta de p0 a p1
    return cylinder(name, r0, r1, d.length, loc=mid, rot=e, material=material, segments=segments)


def unwrap(ob, margin=0.01, angle=66.0):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")


# ----------------------------------------------------------------------------- armadura y piel rígida
def make_armature(name, bones):
    """bones: lista de (nombre, padre|None, cabeza(xyz), cola(xyz)). Devuelve el objeto armadura."""
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    bpy.context.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = {}
    for n, parent, head, tail in bones:
        b = arm.edit_bones.new(n)
        b.head, b.tail = Vector(head), Vector(tail)
        if parent:
            b.parent = eb[parent]
        eb[n] = b
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def skin_rigid(arm_ob, parts, name):
    """parts: [(objeto, hueso)]. Pesos 1.0 por hueso, une todo en UN mesh con modificador Armature."""
    for ob, bone in parts:
        vg = ob.vertex_groups.new(name=bone)
        vg.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
    bpy.ops.object.select_all(action="DESELECT")
    for ob, _ in parts:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = parts[0][0]
    bpy.ops.object.join()
    body = bpy.context.view_layer.objects.active
    body.name = name
    body.data.name = name
    body.parent = arm_ob
    mod = body.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_ob
    return body


def rotate_bone_world(arm_ob, bone, axis, degrees):
    """Gira un hueso alrededor de un eje del MUNDO que pasa por su cabeza (ordenar de padres a hijos)."""
    pb = arm_ob.pose.bones[bone]
    bpy.context.view_layer.update()
    R = Matrix.Rotation(math.radians(degrees), 4, Vector(axis))
    T = Matrix.Translation(pb.head.copy())
    pb.matrix = T @ R @ T.inverted() @ pb.matrix
    bpy.context.view_layer.update()


def move_bone_world(arm_ob, bone, delta):
    pb = arm_ob.pose.bones[bone]
    bpy.context.view_layer.update()
    pb.matrix = Matrix.Translation(Vector(delta)) @ pb.matrix
    bpy.context.view_layer.update()


def clear_pose(arm_ob):
    for pb in arm_ob.pose.bones:
        pb.location = (0, 0, 0)
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.rotation_euler = (0, 0, 0)
        pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()


def key_pose(arm_ob, frame):
    for pb in arm_ob.pose.bones:
        pb.keyframe_insert("location", frame=frame)
        pb.keyframe_insert("rotation_quaternion", frame=frame)


def set_action_name(arm_ob, name):
    if arm_ob.animation_data and arm_ob.animation_data.action:
        arm_ob.animation_data.action.name = name


# ----------------------------------------------------------------------------- cámara, luz, render, exportación
def camera(loc, target, lens=50.0, ortho=None):
    cam = bpy.data.cameras.new("Cam")
    cam.lens = lens
    if ortho:
        cam.type = "ORTHO"
        cam.ortho_scale = ortho
    ob = bpy.data.objects.new("Cam", cam)
    bpy.context.collection.objects.link(ob)
    ob.location = Vector(loc)
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = ob
    return ob


def sun(rot_deg=(50, 0, 30), energy=3.0, color=(1, 1, 1)):
    l = bpy.data.lights.new("Sun", "SUN")
    l.energy = energy
    l.color = color
    ob = bpy.data.objects.new("Sun", l)
    bpy.context.collection.objects.link(ob)
    ob.rotation_euler = [math.radians(a) for a in rot_deg]
    return ob


def world_color(color=(0.05, 0.06, 0.08)):
    w = bpy.data.worlds.new("W")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (*color, 1)
    bpy.context.scene.world = w


def render(path, res=(960, 540), engine="BLENDER_WORKBENCH", samples=32):
    sc = bpy.context.scene
    sc.render.engine = engine
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.filepath = path
    sc.render.image_settings.file_format = "PNG"
    if engine == "BLENDER_WORKBENCH":
        sh = sc.display.shading
        sh.light, sh.color_type, sh.show_cavity = "STUDIO", "MATERIAL", False
        sc.display.render_aa = "8"
    elif engine == "CYCLES":
        sc.cycles.samples = samples
        sc.cycles.device = "CPU"
        sc.cycles.use_denoising = True
    bpy.ops.render.render(write_still=True)
    return path


def export_glb(path, animations=True, selected=False):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=selected, export_animations=animations,
                              export_apply=False, export_skins=True, export_yup=True, export_materials="EXPORT")
    return path


def save_blend(path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path)
    return path


def stats(ob):
    """Estadísticas de geometría de un objeto malla (evaluado)."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    bm = bmesh.new()
    bm.from_mesh(me)
    nm = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    d = {"name": ob.name, "verts": len(me.vertices), "tris": tris, "non_manifold_edges": nm,
         "uv_layers": len(me.uv_layers), "materials": [m.name for m in ob.data.materials if m],
         "dimensions": [round(x, 4) for x in ob.dimensions]}
    ev.to_mesh_clear()
    return d


def args():
    """Argumentos tras '--' en la línea de comandos de Blender."""
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
