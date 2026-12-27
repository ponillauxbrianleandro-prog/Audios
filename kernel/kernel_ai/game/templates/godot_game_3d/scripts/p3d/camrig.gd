extends Node3D
## Cámara en tercera persona: un pivote que sigue al personaje y un brazo con resorte que acerca la cámara si algo (el terreno, un árbol) se interpone.
## Q/E (o el palo derecho, o arrastrar con el botón derecho / un dedo) giran la cámara alrededor del personaje.

const TURN := 2.1
var target: Node3D
var yaw := 0.0
var pitch := -0.42
var arm: SpringArm3D
var cam: Camera3D
var shake := 0.0


func setup(tgt: Node3D, start_yaw: float, length: float = 8.5, fov: float = 62.0) -> void:
	target = tgt
	yaw = start_yaw
	process_priority = 100
	arm = SpringArm3D.new()
	arm.spring_length = length
	arm.margin = 0.35
	arm.collision_mask = 1
	var s := SphereShape3D.new()
	s.radius = 0.3
	arm.shape = s
	add_child(arm)
	cam = Camera3D.new()
	cam.fov = fov
	cam.near = 0.12
	cam.far = 700.0
	arm.add_child(cam)
	cam.make_current()
	global_position = target.global_position + Vector3(0, 1.4, 0)
	rotation = Vector3(pitch, yaw, 0)


func turn(dx: float, dy: float) -> void:
	yaw -= dx
	pitch = clampf(pitch - dy, -1.15, -0.12)


func _process(delta: float) -> void:
	if target == null or not is_instance_valid(target):
		return
	yaw -= Input.get_axis("cam_left", "cam_right") * TURN * delta
	var want := target.global_position + Vector3(0, 1.4, 0)
	global_position = global_position.lerp(want, 1.0 - exp(-16.0 * delta))
	rotation = Vector3(pitch, yaw, 0)
	if shake > 0.0:
		shake = maxf(0.0, shake - delta)
		cam.h_offset = randf_range(-1.0, 1.0) * shake * 0.5
		cam.v_offset = randf_range(-1.0, 1.0) * shake * 0.5
	elif cam.h_offset != 0.0:
		cam.h_offset = 0.0
		cam.v_offset = 0.0
