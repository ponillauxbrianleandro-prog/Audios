extends Node3D
# Escena de humo del motor: cubo giratorio + luz + cámara. Sirve para verificar render, captura y Movie Maker.
var frames := 0
var shot_path := ""
var cube: MeshInstance3D

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shot="):
			shot_path = a.substr(7)
	var cam := Camera3D.new()
	cam.position = Vector3(2.5, 2.0, 3.5)
	cam.name = "Camera"
	add_child(cam)
	cam.look_at(Vector3.ZERO)
	var light := DirectionalLight3D.new()
	light.rotation_degrees = Vector3(-50, -30, 0)
	light.name = "Sun"
	add_child(light)
	var mi := MeshInstance3D.new()
	mi.mesh = BoxMesh.new()
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.9, 0.35, 0.2)
	mi.material_override = mat
	mi.name = "Cube"
	add_child(mi)
	cube = mi
	var we := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.10, 0.12, 0.18)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.4, 0.4, 0.5)
	we.environment = env
	we.name = "Env"
	add_child(we)

func _process(delta: float) -> void:
	frames += 1
	cube.rotate_y(delta * 2.0)
	if shot_path != "" and frames == 6:  # captura propia (sirve también dentro de un binario exportado)
		get_viewport().get_texture().get_image().save_png(shot_path)
		get_tree().quit()
	if shot_path != "" and frames == 8:
		var img := get_viewport().get_texture().get_image()
		img.save_png(shot_path)
		print("SHOT_SAVED ", shot_path, " ", img.get_size())
		get_tree().quit()
