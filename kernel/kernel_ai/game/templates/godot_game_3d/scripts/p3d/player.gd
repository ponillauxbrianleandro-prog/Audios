extends CharacterBody3D
## Jugador 3D. Mueve respecto a la cámara con aceleración, salto variable (soltar el botón lo corta), «coyote time», salto con búfer, rebote al pisar y golpe con empujón.
## Las cifras viven en data/game.json (`phys`): el generador de mundos usa las mismas para calcular tiempos y alcances.

var P: Dictionary = {}
var level: Node
var visual: Node3D
var model: Node3D
var sprite: AnimatedSprite3D
var hero: Node3D                    # el protagonista dibujado por Kernel (art/hero.glb), con esqueleto y animaciones
var anim: AnimationPlayer
const HERO := "res://art/hero.glb"
var hybrid := false
var coyote := 0.0
var buffer := 0.0
var invuln := 0.0
var jumping := false
var control := true
var was_floor := false
var face := 0.0
var phase := 0.0
var sq := 0.0
var shadow: MeshInstance3D
signal landed
signal jumped


func setup(phys: Dictionary, is_hybrid: bool) -> void:
	P = phys
	hybrid = is_hybrid
	collision_layer = 2
	collision_mask = 1
	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = float(P.r)
	cap.height = float(P.h)
	cs.shape = cap
	cs.position = Vector3(0, float(P.h) / 2.0, 0)
	add_child(cs)
	motion_mode = CharacterBody3D.MOTION_MODE_GROUNDED
	floor_max_angle = deg_to_rad(float(P.floor_angle))
	floor_snap_length = 0.45
	floor_stop_on_slope = true
	floor_constant_speed = true
	floor_block_on_wall = false
	max_slides = 6
	safe_margin = 0.01
	visual = Node3D.new()
	add_child(visual)
	if ResourceLoader.exists(HERO):
		_make_hero()
	elif hybrid and not Ui.sprite_info("hero").is_empty():
		_make_sprite()
	else:
		model = Props3D.hero_model()
		visual.add_child(model)
	shadow = _blob_shadow()
	visual.add_child(shadow)


func _blob_shadow() -> MeshInstance3D:
	## Sombra redonda bajo los pies (siempre se ve, aunque el sol esté de frente).
	var q := QuadMesh.new()
	q.size = Vector2(1.1, 1.1)
	q.orientation = PlaneMesh.FACE_Y
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_texture = Props3D.glow_tex(Color(0, 0, 0))
	m.albedo_color = Color(1, 1, 1, 0.7)
	m.render_priority = -1
	var mi := MeshInstance3D.new()
	mi.mesh = q
	mi.material_override = m
	mi.position = Vector3(0, 0.05, 0)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mi


func _make_sprite() -> void:
	var info: Dictionary = Ui.sprite_info("hero")
	var frames := SpriteFrames.new()
	frames.remove_animation("default")
	var f: Dictionary = info["frames"]
	_anim(frames, "idle", [f["idle"]], 4.0, true)
	_anim(frames, "run", [f["walk"], f["run"], f["walk_m"], f["run_m"]], 11.0, true)
	_anim(frames, "jump", [f["jump"]], 4.0, false)
	_anim(frames, "cheer", [f["cheer"]], 4.0, true)
	sprite = AnimatedSprite3D.new()
	sprite.sprite_frames = frames
	sprite.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
	sprite.shaded = false
	sprite.double_sided = true
	sprite.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD if Game.art.get("pixel", false) else SpriteBase3D.ALPHA_CUT_OPAQUE_PREPASS
	sprite.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS if Game.art.get("pixel", false) else BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	var tex0: Texture2D = Ui.texture(str(f["idle"]))
	sprite.pixel_size = 1.8 / float(tex0.get_height())              # 1,8 m de alto
	sprite.centered = false
	sprite.offset = Vector2(-float(tex0.get_width()) / 2.0, 0)
	sprite.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	visual.add_child(sprite)
	sprite.play("idle")


func _make_hero() -> void:
	hero = (load(HERO) as PackedScene).instantiate()
	visual.add_child(hero)
	anim = hero.find_children("*", "AnimationPlayer", true, false)[0]
	_hero_materials()
	_hero_springs()
	for n in ["reposo", "caminar", "correr"]:
		anim.get_animation(n).loop_mode = Animation.LOOP_LINEAR
	anim.play("reposo")


func _hero_materials() -> void:
	## Lo que el GLB no puede decir: la piel deja pasar la luz, el pelo tiene brillo alargado y los ojos una córnea brillante.
	for mi in hero.find_children("*", "MeshInstance3D", true, false):
		for i in mi.mesh.get_surface_count():
			var m := mi.mesh.surface_get_material(i) as BaseMaterial3D
			if m == null:
				continue
			m.vertex_color_use_as_albedo = true
			var nombre := m.resource_name
			if nombre == "piel":
				m.subsurf_scatter_enabled = true
				m.subsurf_scatter_strength = 0.35
				m.subsurf_scatter_skin_mode = true
				m.rim_enabled = true
				m.rim = 0.15
			elif nombre == "pelo":
				m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
				m.alpha_scissor_threshold = 0.42
				m.alpha_antialiasing_mode = BaseMaterial3D.ALPHA_ANTIALIASING_ALPHA_TO_COVERAGE
				m.cull_mode = BaseMaterial3D.CULL_DISABLED
				m.backlight_enabled = true
				m.backlight = Color(0.25, 0.18, 0.12)
				m.roughness = 0.62                 # sin este freno la coronilla refleja el cielo como plástico
				m.metallic_specular = 0.22
			elif nombre.begins_with("iris") or nombre.begins_with("esclera"):
				m.clearcoat_enabled = true
				m.clearcoat_roughness = 0.05
			else:
				m.rim_enabled = true
				m.rim = 0.25
				m.rim_tint = 0.6


func _hero_springs() -> void:
	## La melena y el vuelo del abrigo se mueven con física de resorte al correr, girar y saltar.
	var esq := hero.find_children("*", "Skeleton3D", true, false)
	if esq.is_empty() or esq[0].find_bone("melena_a") < 0:
		return
	var sim := SpringBoneSimulator3D.new()
	esq[0].add_child(sim)
	var cadenas := [["melena_a", "melena_b", 1.6, 0.35], ["faldon_a", "faldon_b", 2.4, 0.45]]
	sim.setting_count = cadenas.size()
	for i in cadenas.size():
		sim.set_root_bone_name(i, cadenas[i][0])
		sim.set_end_bone_name(i, cadenas[i][1])
		sim.set_extend_end_bone(i, true)
		sim.set_end_bone_length(i, 0.18)
		sim.set_stiffness(i, cadenas[i][2])
		sim.set_drag(i, cadenas[i][3])
		sim.set_gravity(i, 0.4)


func _animate_hero(sp: float, air: bool) -> void:
	hero.rotation.y = face
	var want := "saltar" if air else ("correr" if sp > float(P.speed) * 0.55 else ("caminar" if sp > 0.35 else "reposo"))
	if anim.current_animation != want:
		anim.play(want, 0.18)
	anim.speed_scale = clampf(sp / float(P.speed), 0.6, 1.2) if want == "correr" else (clampf(sp / 2.2, 0.6, 1.8) if want == "caminar" else 1.0)
	hero.visible = invuln <= 0.0 or int(Time.get_ticks_msec() / 70) % 2 == 0


func _anim(frames: SpriteFrames, name: String, paths: Array, fps: float, loop: bool) -> void:
	frames.add_animation(name)
	frames.set_animation_speed(name, fps)
	frames.set_animation_loop(name, loop)
	for p in paths:
		frames.add_frame(name, Ui.texture(str(p)))


func core() -> Vector3:
	## Punto del cuerpo con el que se tocan las colecciones y los enemigos.
	return global_position + Vector3(0, 0.9, 0)


func _physics_process(delta: float) -> void:
	var inp := Input.get_vector("move_left", "move_right", "move_up", "move_down") if control else Vector2.ZERO
	var yaw: float = level.cam.yaw if level != null and level.cam != null else 0.0
	var want := Basis(Vector3.UP, yaw) * Vector3(inp.x, 0.0, inp.y) * float(P.speed)
	var floor_now := is_on_floor()
	var hv := Vector3(velocity.x, 0.0, velocity.z)
	if inp.length() > 0.01:
		hv = hv.move_toward(want, (float(P.accel) if floor_now else float(P.air_accel)) * delta)
	else:
		hv = hv.move_toward(Vector3.ZERO, (float(P.friction) if floor_now else float(P.air_accel) * 0.35) * delta)
	velocity.x = hv.x
	velocity.z = hv.z
	coyote = float(P.coyote) if floor_now else maxf(0.0, coyote - delta)
	buffer = float(P.buffer) if (control and Input.is_action_just_pressed("jump")) else maxf(0.0, buffer - delta)
	if buffer > 0.0 and coyote > 0.0:
		velocity.y = float(P.jump_v)
		buffer = 0.0
		coyote = 0.0
		jumping = true
		Sfx.play("jump")
		jumped.emit()
		sq = -0.8
	if jumping and velocity.y > 0.0 and not Input.is_action_pressed("jump"):
		velocity.y *= float(P.jump_cut)
		jumping = false
	if velocity.y <= 0.0:
		jumping = false
	velocity.y = maxf(-float(P.max_fall), velocity.y - float(P.gravity) * delta)
	move_and_slide()
	if is_on_floor() and not was_floor:
		landed.emit()
		sq = 1.0
	was_floor = is_on_floor()
	invuln = maxf(0.0, invuln - delta)
	_animate(delta, hv)


func _animate(delta: float, hv: Vector3) -> void:
	var sp := hv.length()
	if sp > 0.6 and control:
		face = lerp_angle(face, atan2(hv.x, hv.z), 1.0 - exp(-float(P.turn) * delta))
	sq = move_toward(sq, 0.0, delta * 6.0)
	phase += sp * delta * 1.7
	var air := not is_on_floor()
	if hero != null:
		RenderingServer.global_shader_parameter_set("pisada", global_position)
		_animate_hero(sp, air)
	if model != null:
		model.rotation.y = face
		Props3D.animate_hero(model, phase, clampf(sp / float(P.speed), 0.0, 1.0), air, sq if not air else -0.4 * clampf(velocity.y / float(P.jump_v), -1.0, 1.0))
		if not control:
			model.get_node("ArmL").rotation.x = -2.6 + 0.3 * sin(Time.get_ticks_msec() * 0.012)
			model.get_node("ArmR").rotation.x = -2.6 - 0.3 * sin(Time.get_ticks_msec() * 0.012)
		model.visible = invuln <= 0.0 or int(Time.get_ticks_msec() / 70) % 2 == 0
	if sprite != null:
		var want := "idle"
		if not control:
			want = "cheer"
		elif air:
			want = "jump"
		elif sp > 0.8:
			want = "run"
		if sprite.animation != want:
			sprite.play(want)
		sprite.speed_scale = clampf(sp / float(P.speed), 0.5, 1.3) if want == "run" else 1.0
		var right := Vector3.RIGHT
		if level != null and level.cam != null:
			right = level.cam.cam.global_transform.basis.x
		if absf(hv.dot(right)) > 0.4:
			sprite.flip_h = hv.dot(right) < 0.0
		sprite.modulate.a = 1.0 if invuln <= 0.0 else (0.35 + 0.4 * (0.5 + 0.5 * sin(Time.get_ticks_msec() * 0.03)))
		sprite.scale = Vector3(1.0 - sq * 0.08, 1.0 + sq * 0.1, 1.0)
	if shadow != null:
		var hgt := 0.0
		if air and level != null:
			hgt = maxf(0.0, global_position.y - level.ground(global_position.x, global_position.z))
		var k := clampf(1.0 - hgt * 0.18, 0.4, 1.0)
		shadow.scale = Vector3(k, 1.0, k)
		shadow.position.y = 0.05 - hgt if air and level != null else 0.05


func bounce() -> void:
	velocity.y = float(P.stomp_v)
	jumping = false
	sq = -0.7


func hurt(from: Vector3) -> void:
	invuln = float(P.hurt_s)
	var away := global_position - from
	away.y = 0.0
	if away.length() < 0.05:
		away = -Vector3(sin(face), 0.0, cos(face))
	away = away.normalized()
	velocity = Vector3(away.x * float(P.knock_v), float(P.knock_up), away.z * float(P.knock_v))
	jumping = false


func respawn(pos: Vector3) -> void:
	global_position = pos
	velocity = Vector3.ZERO
	invuln = float(P.hurt_s)
	coyote = 0.0
	was_floor = false
