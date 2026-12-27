extends Node3D
func _ready():
	var modo := OS.get_environment("LUZ")
	var e := WorldEnvironment.new(); var env := Environment.new()
	env.background_mode = Environment.BG_COLOR; env.background_color = Color(0.2,0.22,0.25)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color(0.5,0.5,0.55)
	e.environment = env; add_child(e)
	if modo != "ninguna":
		var l := DirectionalLight3D.new(); l.rotation_degrees = Vector3(-35,-40,0); l.light_energy = 1.4
		l.shadow_enabled = (modo != "sin_sombra"); add_child(l)
	var c := Camera3D.new(); add_child(c); c.position = Vector3(1.5,1.0,2.2); c.look_at_from_position(c.position, Vector3(0,0.85,0)); c.current = true
	if OS.get_environment("CAJA") == "1":
		var m := MeshInstance3D.new(); m.mesh = BoxMesh.new(); var mt := StandardMaterial3D.new(); mt.albedo_color = Color(0.8,0.3,0.2); m.material_override = mt; m.position = Vector3(0,0.85,0); add_child(m)
	var modo2 := OS.get_environment("MAT")
	if modo2 != "":
		for n in find_children("*", "MeshInstance3D", true, false):
			for i in n.mesh.get_surface_count():
				var m: BaseMaterial3D = n.mesh.surface_get_material(i)
				if m == null: continue
				m = m.duplicate()
				if modo2 == "opaco": m.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
				if modo2 == "hash": m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_HASH
				if modo2 == "prepass": m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS
				if modo2 == "cull": m.cull_mode = BaseMaterial3D.CULL_BACK
				if modo2 == "sinnormal": m.normal_enabled = false
				if modo2 == "sinrough": m.roughness = 1.0; m.metallic = 0.0; m.metallic_specular = 0.0
				n.set_surface_override_material(i, m)
