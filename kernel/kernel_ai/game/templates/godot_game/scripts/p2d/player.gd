extends CharacterBody2D
## Jugador 2D. Carrera con aceleración, salto variable (soltar el botón lo corta), «coyote time», salto con búfer, rebote al pisar y golpe con empujón.
## Las cifras viven en data/game.json (`phys`): el generador de niveles usa las mismas para calcular saltos y brechas.

var P: Dictionary = {}
var visual: Node2D
var sprite: AnimatedSprite2D
var coyote := 0.0
var buffer := 0.0
var invuln := 0.0
var jumping := false
var control := true
var face := 1
var was_floor := false
var mods: Array = []
var squash_tw: Tween
var sq := Vector2.ONE
signal landed
signal jumped


func setup(phys: Dictionary) -> void:
	P = phys
	var col := CollisionShape2D.new()
	var rs := RectangleShape2D.new()
	rs.size = Vector2(float(P.w), float(P.h))
	col.shape = rs
	col.position = Vector2(0.0, -float(P.h) / 2.0)
	add_child(col)
	floor_snap_length = 6.0
	floor_stop_on_slope = false
	motion_mode = CharacterBody2D.MOTION_MODE_GROUNDED
	visual = Node2D.new()
	add_child(visual)
	var info: Dictionary = Ui.sprite_info("hero")
	var frames := SpriteFrames.new()
	frames.remove_animation("default")
	var f: Dictionary = info["frames"]
	_anim(frames, "idle", [f["idle"]], 4.0, true)
	_anim(frames, "run", [f["walk"], f["run"], f["walk_m"], f["run_m"]], 11.0, true)
	_anim(frames, "jump", [f["jump"]], 4.0, false)
	_anim(frames, "cheer", [f["cheer"]], 4.0, true)
	sprite = AnimatedSprite2D.new()
	sprite.sprite_frames = frames
	sprite.centered = false
	var s := float(info["scale"])
	sprite.scale = Vector2(s, s)
	sprite.offset = Vector2(-float(info["w"]) / 2.0, -float(info["h"]))
	sprite.texture_filter = Ui.filter()
	visual.add_child(sprite)
	sprite.play("idle")


func _anim(frames: SpriteFrames, name: String, paths: Array, fps: float, loop: bool) -> void:
	frames.add_animation(name)
	frames.set_animation_speed(name, fps)
	frames.set_animation_loop(name, loop)
	for p in paths:
		frames.add_frame(name, Ui.texture(str(p)))


func _physics_process(delta: float) -> void:
	var dirx := (Input.get_axis("move_left", "move_right") if control else 0.0)
	var target: float = dirx * float(P.run_speed)
	var floor_now := is_on_floor()
	var acc: float = float(P.accel) if floor_now else float(P.air_accel)
	if velocity.x < target:
		velocity.x = minf(target, velocity.x + acc * delta)
	elif velocity.x > target:
		velocity.x = maxf(target, velocity.x - (float(P.friction) if floor_now else float(P.air_accel)) * delta)
	coyote = float(P.coyote) if floor_now else maxf(0.0, coyote - delta)
	buffer = float(P.buffer) if (control and Input.is_action_just_pressed("jump")) else maxf(0.0, buffer - delta)
	if buffer > 0.0 and coyote > 0.0:
		velocity.y = -float(P.jump_v)
		buffer = 0.0
		coyote = 0.0
		jumping = true
		Sfx.play("jump")
		jumped.emit()
		_squash(Vector2(0.86, 1.16))
	if jumping and velocity.y < 0.0 and not Input.is_action_pressed("jump"):
		velocity.y *= float(P.jump_cut)
		jumping = false
	if velocity.y >= 0.0:
		jumping = false
	velocity.y = minf(float(P.max_fall), velocity.y + float(P.gravity) * delta)
	for m in mods:
		m.player_step(self, delta)
	move_and_slide()
	if is_on_floor() and not was_floor:
		landed.emit()
		_squash(Vector2(1.14, 0.88))
	was_floor = is_on_floor()
	invuln = maxf(0.0, invuln - delta)
	_animate()


func _animate() -> void:
	if absf(velocity.x) > 24.0:
		face = 1 if velocity.x > 0.0 else -1
	visual.scale = Vector2(sq.x * face, sq.y)
	var want := "idle"
	if not control:
		want = "cheer"
	elif not is_on_floor():
		want = "jump"
	elif absf(velocity.x) > 30.0:
		want = "run"
	if sprite.animation != want:
		sprite.play(want)
	sprite.speed_scale = clampf(absf(velocity.x) / float(P.run_speed), 0.5, 1.3) if want == "run" else 1.0
	visual.modulate.a = 0.45 + 0.4 * (0.5 + 0.5 * sin(Time.get_ticks_msec() * 0.03)) if invuln > 0.0 else 1.0


func _squash(v: Vector2) -> void:
	if squash_tw != null:
		squash_tw.kill()
	sq = v
	squash_tw = create_tween()
	squash_tw.tween_property(self, "sq", Vector2.ONE, 0.16).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


func bounce() -> void:
	velocity.y = -float(P.stomp_v)
	jumping = false
	_squash(Vector2(0.9, 1.12))


func hurt(from_x: float) -> void:
	invuln = float(P.hurt_s)
	var dir: float = signf(global_position.x - from_x)
	if dir == 0.0:
		dir = -float(face)
	velocity = Vector2(dir * float(P.knock_v), -float(P.knock_up))
	jumping = false


func respawn(pos: Vector2) -> void:
	global_position = pos
	velocity = Vector2.ZERO
	invuln = float(P.hurt_s)
	coyote = 0.0


func rect() -> Rect2:
	return Rect2(global_position.x - float(P.w) / 2.0, global_position.y - float(P.h), float(P.w), float(P.h))
