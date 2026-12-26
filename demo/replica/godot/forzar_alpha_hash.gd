# Workaround para Godot Mobile (medido SOLO en lavapipe, sin GPU real): el GLB de Kernel trae alphaMode MASK y,
# con una luz, el sombreado sale roto. Forzar ALPHA_HASH (o ALPHA_DEPTH_PRE_PASS) a cada material al instanciar el modelo.
static func forzar_alpha_hash(raiz: Node) -> void:
	for n in raiz.find_children("*", "MeshInstance3D", true, false):
		for i in n.mesh.get_surface_count():
			var m := n.mesh.surface_get_material(i) as BaseMaterial3D
			if m == null:
				continue
			m = m.duplicate()
			m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_HASH
			n.set_surface_override_material(i, m)
