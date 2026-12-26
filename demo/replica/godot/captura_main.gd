extends Node3D
func _ready():
	var e := WorldEnvironment.new(); var env := Environment.new()
	env.background_mode = Environment.BG_COLOR; env.background_color = Color(0.2,0.22,0.25)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color(0.5,0.5,0.55)
	e.environment = env; add_child(e)
	var l := DirectionalLight3D.new(); l.rotation_degrees = Vector3(-35,-40,0); l.light_energy = 1.4; add_child(l)
	var c := Camera3D.new(); add_child(c); c.position = Vector3(1.5,1.0,2.2); c.look_at_from_position(c.position, Vector3(0,0.85,0)); c.current = true
