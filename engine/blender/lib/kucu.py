"""kucu: envoltorio de Ucupaint (extensión de Blender, GPL-3.0-or-later; se usa como proceso aparte) para capas y horneado.

El operador de nodo (wm.y_add_new_ypaint_node) exige un editor de nodos con UI, así que se replica con las funciones
internas del add-on. El horneado necesita un área 3D real: se ejecuta con Blender con UI bajo Xvfb (blender.run_script(ui=True)).
"""
import importlib

import bpy

EXT = "bl_ext.user_default.ucupaint"


def enable():
    bpy.ops.preferences.addon_enable(module=EXT)
    return importlib.import_module(EXT)


def _m(name):
    return importlib.import_module(f"{EXT}.{name}")


def new_node(obj, mat, channel="Color", link_to_bsdf=True):
    """Crea un nodo Ucupaint con un canal en el material y lo conecta a Base Color del Principled BSDF."""
    Root, cc, io, LI, common = _m("Root"), _m("channel_common"), _m("input_outputs"), _m("ListItem"), _m("common")
    bpy.context.view_layer.objects.active = obj
    tree = mat.node_tree
    group = Root.create_new_group_tree(mat)
    yp = group.yp
    ch = cc.create_new_yp_channel(group, channel, "RGB", non_color=False)
    io.check_all_channel_ios(yp)
    node = tree.nodes.new(type="ShaderNodeGroup")
    node.node_tree = group
    tree.nodes.active = node
    cc.set_input_default_value(node, ch)
    yp.use_linear_blending = True
    yp.bake_target_global_settings.uv_map = common.get_default_uv_name()
    LI.refresh_list_items(yp, repoint_active=True)
    if link_to_bsdf and "Principled BSDF" in tree.nodes:
        tree.links.new(node.outputs[0], tree.nodes["Principled BSDF"].inputs["Base Color"])
    return yp, node


def color_layer(name, rgb):
    return bpy.ops.wm.y_new_layer(type="COLOR", name=name, solid_color=tuple(rgb[:3]), add_mask=False)


def image_layer(name, size=256, mask=True):
    return bpy.ops.wm.y_new_layer(type="IMAGE", name=name, width=size, height=size, add_mask=mask,
                                  mask_type="IMAGE", mask_width=size, mask_height=size)


def ui_override(kind="VIEW_3D"):
    """Contexto de editor real (solo hay ventanas con Blender con UI, no en -b)."""
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == kind:
                region = next(r for r in area.regions if r.type == "WINDOW")
                return bpy.context.temp_override(window=win, area=area, region=region, space_data=area.spaces.active)
    raise RuntimeError("no hay editor %s: ejecutar Blender con UI (xvfb), no en -b" % kind)


def bake_all(engine_samples=4):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = engine_samples
    with ui_override("VIEW_3D"):
        return bpy.ops.wm.y_bake_all_targets()
