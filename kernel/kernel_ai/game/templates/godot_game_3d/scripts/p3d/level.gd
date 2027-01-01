extends Node3D
## Un nivel del juego de exploración 3D: una isla (data/level_N.json) con orbes de luz que recoger, cristales que cuelgan alto (hay que saltar), corazones,
## puntos de control, babosas que patrullan círculos y una baliza que se enciende al juntar suficientes orbes.
## Los contactos con orbes, cristales, corazones y babosas se resuelven con distancias a un punto del cuerpo (igual que el generador): el robot de la autoprueba y la física coinciden.

signal finished(result: Dictionary)
signal stats_changed(d: Dictionary)
signal toast(text: String)
signal paused_changed(on: bool)

const MOTE_R := 1.0
const GEM_R := 1.15
const HEART_R := 1.1
const MOTE_LIFT := 0.85
const GEM_LIFT := 2.5
const HEART_LIFT := 0.9
const ENEMY_R := 0.95            # radio horizontal del contacto con una babosa
const ENEMY_H := 1.0

var index := 1
var policy := ""
var data: Dictionary = {}
var P: Dictionary = {}
var hybrid := false
var res := 0
var cell := 2.0
var water_y := 0.0
var H := PackedFloat32Array()
var player: CharacterBody3D
var cam: Node3D
var bot: Node
var world: Dictionary = {}
var state := "play"
var t := 0.0
var hearts := 3
var max_hearts := 3
var score := 0
var motes := 0
var gems := 0
var stomps := 0
var hits := 0
var time_left := 0.0
var spawn := Vector3.ZERO
var spawn_yaw := 0.0
var checkpoint := Vector3.ZERO
var cp_ri := 0
var mote_pos := PackedVector3Array()
var mote_taken := PackedByteArray()
var mote_mm: MultiMesh
var glow_mm: MultiMesh
var items: Array = []        # gemas y corazones: {kind, pos, node, taken, phase}
var enemies: Array = []      # {d, node, dead, model, base}
var flags: Array = []        # {d, pos, node, on, mat}
var beacon: Dictionary = {}
var beacon_pos := Vector3.ZERO
var beacon_open := false
var need_count := 0
var motes_total := 0
var end_timer := -1.0
var end_result: Dictionary = {}
var hint_shown := false
var lock_toast := 0.0


func setup(i: int, bot_policy: String = "") -> void:
	index = i
	policy = bot_policy


func _ready() -> void:
	data = Game.read_json("res://data/level_%d.json" % index)
	P = Game.cfg.get("phys", {})
	hybrid = str(Game.cfg.get("dimension", "3d")) == "hybrid"
	max_hearts = int(Game.cfg.get("hearts", 3))
	hearts = max_hearts
	time_left = float(data.get("time_limit", 300))
	process_physics_priority = 10
	res = int(data.res)
	cell = float(data.cell)
	water_y = float(data.water_y)
	H = PackedFloat32Array(data.heights)
	motes_total = int(data.stats.motes)
	need_count = int(ceil(float(data.goal.need) * float(motes_total)))
	world = Island.build(self, data, hybrid)
	spawn = Vector3(float(data.spawn[0]), 0.0, float(data.spawn[1]))
	spawn.y = ground(spawn.x, spawn.z) + 0.06
	spawn_yaw = float(data.spawn_yaw)
	checkpoint = spawn
	beacon_pos = Vector3(float(data.goal.x), ground(float(data.goal.x), float(data.goal.z)), float(data.goal.z))
	_build_motes()
	_build_items()
	_build_enemies()
	_build_flags_beacon()
	_build_player()
	if policy != "":
		bot = load("res://scripts/p3d/bot.gd").new()
		bot.level = self
		bot.player = player
		bot.policy = policy
		add_child(bot)
	Sfx.play_music()
	_emit_stats()
	toast.emit(str(data.get("name", "")))


func ground(x: float, z: float) -> float:
	return Terrain3D.height_at(H, res, cell, x, z)


# ------------------------------------------------------------------ construcción
func _build_motes() -> void:
	var list: Array = data.motes
	var gold := Ui.col("gold", "#f3c93e")
	mote_pos.resize(list.size())
	mote_taken.resize(list.size())
	for i in list.size():
		var x := float(list[i][0])
		var z := float(list[i][1])
		mote_pos[i] = Vector3(x, ground(x, z) + MOTE_LIFT, z)
	var mesh: Mesh
	var mat: Material
	var realista := not hybrid and MundoReal.disponible()     # cuentas de oro pulido con un halo chico, no discos planos
	if hybrid and not Ui.sprite_info("coin").is_empty():
		var q := QuadMesh.new()
		q.size = Vector2(0.62, 0.62)
		mesh = q
		mat = Island.sprite_material("coin", BaseMaterial3D.BILLBOARD_ENABLED)
	elif realista:
		mesh = Props3D.sphere_mesh(0.12, 20, 10)
		var om := StandardMaterial3D.new()
		om.albedo_color = gold
		om.metallic = 0.9
		om.roughness = 0.25
		om.emission_enabled = true
		om.emission = gold
		om.emission_energy_multiplier = 0.6
		mat = om
	else:
		mesh = Props3D.sphere_mesh(0.23, 12, 7)
		var sm := StandardMaterial3D.new()
		sm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		sm.albedo_color = gold.lightened(0.25)
		mat = sm
	mote_mm = MultiMesh.new()
	mote_mm.transform_format = MultiMesh.TRANSFORM_3D
	mote_mm.mesh = mesh
	mote_mm.instance_count = list.size()
	var mi := MultiMeshInstance3D.new()
	mi.name = "Motes"
	mi.multimesh = mote_mm
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	var gq := QuadMesh.new()
	gq.size = Vector2(0.5, 0.5) if realista else Vector2(1.5, 1.5)
	var gm := StandardMaterial3D.new()
	gm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	gm.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	gm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	gm.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	gm.billboard_keep_scale = true
	gm.albedo_texture = Props3D.glow_tex(gold)
	if realista:
		gm.albedo_color = Color(1, 1, 1, 0.45)
	gm.disable_receive_shadows = true
	glow_mm = MultiMesh.new()
	glow_mm.transform_format = MultiMesh.TRANSFORM_3D
	glow_mm.mesh = gq
	glow_mm.instance_count = list.size()
	var gi := MultiMeshInstance3D.new()
	gi.name = "MoteGlow"
	gi.multimesh = glow_mm
	gi.material_override = gm
	gi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(gi)
	_animate_motes(0.0)


func _animate_motes(ms: float) -> void:
	for i in mote_pos.size():
		if mote_taken[i] == 1:
			continue
		var p := mote_pos[i] + Vector3(0, sin(ms * 3.2 + float(i) * 0.7) * 0.1, 0)
		var b := Basis(Vector3.UP, ms * 2.0 + float(i))
		mote_mm.set_instance_transform(i, Transform3D(b, p))
		glow_mm.set_instance_transform(i, Transform3D(Basis.IDENTITY, p))


func _hide_mote(i: int) -> void:
	var z := Transform3D(Basis.from_scale(Vector3.ZERO), mote_pos[i])
	mote_mm.set_instance_transform(i, z)
	glow_mm.set_instance_transform(i, z)


func _build_items() -> void:
	for kind in ["gems", "hearts"]:
		for m in data.get(kind, []):
			var x := float(m[0])
			var z := float(m[1])
			var lift := GEM_LIFT if kind == "gems" else HEART_LIFT
			var node := Props3D.gem(hybrid) if kind == "gems" else Props3D.heart(hybrid)
			var pos := Vector3(x, ground(x, z) + lift, z)
			node.position = pos
			add_child(node)
			items.append({"kind": kind, "pos": pos, "node": node, "taken": false, "phase": float(items.size()) * 1.3})


func _build_enemies() -> void:
	var color := Ui.col("accent", "#e0556e")
	for e in data.enemies:
		var node := Node3D.new()
		var model: Node3D = null
		if hybrid and not Ui.sprite_info("walker").is_empty():
			var s := Props3D.sprite("walker", "a", 1.15)
			node.add_child(s)
		else:
			model = Props3D.slime_model(color)
			node.add_child(model)
		var sh := Props3D.glow(Color(0, 0, 0), 1.6)
		var mat: StandardMaterial3D = sh.material_override
		mat.blend_mode = BaseMaterial3D.BLEND_MODE_MIX
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mat.billboard_mode = BaseMaterial3D.BILLBOARD_DISABLED
		mat.albedo_color = Color(1, 1, 1, 0.55)
		sh.rotation.x = -PI / 2.0
		sh.position.y = 0.06
		node.add_child(sh)
		add_child(node)
		enemies.append({"d": e, "node": node, "model": model, "dead": false, "face": 0.0})
	_update_enemies()


func _build_flags_beacon() -> void:
	for c in data.checkpoints:
		var f := Props3D.flag(hybrid)
		var node: Node3D = f["node"]
		var x := float(c.x)
		var z := float(c.z)
		node.position = Vector3(x, ground(x, z), z)
		add_child(node)
		flags.append({"d": c, "pos": node.position, "f": f, "on": false})
	beacon = Props3D.beacon(hybrid)
	var bn: Node3D = beacon["node"]
	bn.position = beacon_pos
	add_child(bn)


func _build_player() -> void:
	player = load("res://scripts/p3d/player.gd").new()
	player.level = self
	add_child(player)
	player.setup(P, hybrid)
	player.global_position = spawn
	player.face = spawn_yaw
	cam = load("res://scripts/p3d/camrig.gd").new()
	add_child(cam)
	if player.hero != null:                        # protagonista modelado: cámara de aventura, más cerca y más baja
		cam.pitch = -0.24
		cam.setup(player, spawn_yaw + PI, 4.6, 58.0)
	else:
		cam.setup(player, spawn_yaw + PI)
	if Game.has_arg("aerial"):
		cam.arm.spring_length = float(Game.arg("aerial", "110"))
		cam.pitch = -1.0
		cam.cam.far = 900.0
		var we := get_node_or_null("Env")
		if we != null:
			(we as WorldEnvironment).environment.fog_enabled = false


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause") and state == "play":
		set_paused(not get_tree().paused)
	elif event is InputEventScreenDrag and state == "play":
		if (event as InputEventScreenDrag).position.y < get_viewport().get_visible_rect().size.y * 0.6:
			cam.turn((event as InputEventScreenDrag).relative.x * 0.006, (event as InputEventScreenDrag).relative.y * 0.004)
	elif event is InputEventMouseMotion and state == "play" and ((event as InputEventMouseMotion).button_mask & MOUSE_BUTTON_MASK_RIGHT) != 0:
		cam.turn((event as InputEventMouseMotion).relative.x * 0.006, (event as InputEventMouseMotion).relative.y * 0.004)


func set_paused(on: bool) -> void:
	get_tree().paused = on
	paused_changed.emit(on)


# ------------------------------------------------------------------ enemigos (por tiempo: misma fórmula que el generador)
func enemy_xz(d: Dictionary, tt: float) -> Vector2:
	var a := float(d.phase) + float(d.w) * tt
	return Vector2(float(d.cx) + float(d.r) * cos(a), float(d.cz) + float(d.r) * sin(a))


func _update_enemies() -> void:
	for e in enemies:
		if e.dead:
			continue
		var p := enemy_xz(e.d, t)
		var q := enemy_xz(e.d, t + 0.05)
		e.node.position = Vector3(p.x, ground(p.x, p.y), p.y)
		var want := atan2(q.x - p.x, q.y - p.y)
		e.face = lerp_angle(float(e.face), want, 0.25)
		if e.model != null:
			e.model.rotation.y = e.face
			var bob := 1.0 + 0.07 * sin(t * 9.0 + float(e.d.phase))
			e.model.scale = Vector3(1.0 / sqrt(bob), bob, 1.0 / sqrt(bob))


# ------------------------------------------------------------------ bucle
func _physics_process(delta: float) -> void:
	if state == "play":
		time_left -= delta
		_pickups_step()
		_enemies_step()
		_flags_step()
		var pp := player.global_position
		if pp.y < water_y - 0.6:
			_fall()
		elif beacon_open and Vector2(pp.x - beacon_pos.x, pp.z - beacon_pos.z).length() < 1.7 and absf(pp.y - beacon_pos.y) < 3.0:
			_win()
		elif time_left <= 0.0:
			_lose("time")
		_emit_stats()
	elif end_timer >= 0.0:
		end_timer -= delta
		if end_timer < 0.0:
			finished.emit(end_result)
	t += delta
	_update_enemies()
	if not hint_shown and t > 0.8 and index == 1:
		hint_shown = true
		toast.emit(Game.t("hint_touch3d") if Game.touch else Game.t("hint_keys3d"))


func _process(delta: float) -> void:
	var ms := Time.get_ticks_msec() * 0.001
	_animate_motes(ms)
	for it in items:
		if it.taken:
			continue
		var n: Node3D = it.node
		n.position = Vector3(it.pos.x, it.pos.y + sin(ms * 3.0 + float(it.phase)) * 0.12, it.pos.z)
		n.rotation.y = ms * 1.6 + float(it.phase)
	if not beacon.is_empty():
		var ring: Node3D = beacon["ring"]
		ring.rotation.y += delta * (2.4 if beacon_open else 0.5)
		ring.rotation.x = 0.35 * sin(ms * 1.3)
	lock_toast = maxf(0.0, lock_toast - delta)


func _pickups_step() -> void:
	var c: Vector3 = player.core()
	for i in mote_pos.size():
		if mote_taken[i] == 1:
			continue
		var d := mote_pos[i] - c
		if absf(d.x) > MOTE_R or absf(d.z) > MOTE_R:
			continue
		if d.length_squared() < MOTE_R * MOTE_R:
			mote_taken[i] = 1
			_hide_mote(i)
			motes += 1
			score += 10
			Sfx.play("coin", 1.0 + 0.02 * float(motes % 10))
	for it in items:
		if it.taken:
			continue
		var r := GEM_R if it.kind == "gems" else HEART_R
		if (it.pos - c).length() < r:
			if it.kind == "hearts" and hearts >= max_hearts:
				continue
			it.taken = true
			it.node.queue_free()
			if it.kind == "gems":
				gems += 1
				score += 100
				Sfx.play("gem")
				toast.emit(Game.t("gem_found"))
			else:
				hearts += 1
				Sfx.play("spring")
				toast.emit(Game.t("heart_found"))
	if not beacon_open and motes >= need_count:
		beacon_open = true
		_light_beacon()
		Sfx.play("spring")
		toast.emit(Game.t("beacon_open"))


func _light_beacon() -> void:
	var core: MeshInstance3D = beacon["core"]
	var gold: Color = beacon["gold"]
	var cm := ShaderMaterial.new()
	cm.shader = Props3D.shader("toon")
	cm.set_shader_parameter("albedo", gold.lightened(0.2))
	cm.set_shader_parameter("emission_color", Vector3(gold.r, gold.g, gold.b))
	cm.set_shader_parameter("emission_energy", 1.4)
	cm.next_pass = Props3D.outline_material(Color(0.06, 0.05, 0.09), 2.0)
	core.material_override = cm
	(beacon["light"] as OmniLight3D).light_energy = 2.2
	(beacon["beam"] as Node3D).visible = true


func _enemies_step() -> void:
	var pp := player.global_position
	for e in enemies:
		if e.dead:
			continue
		var p := enemy_xz(e.d, t)
		var ey := ground(p.x, p.y)
		var dh := Vector2(pp.x - p.x, pp.z - p.y).length()
		if dh > ENEMY_R:
			continue
		if pp.y > ey + ENEMY_H or pp.y + float(P.h) < ey:
			continue
		if player.velocity.y < 0.0 and pp.y > ey + ENEMY_H * 0.45:
			e.dead = true
			stomps += 1
			score += 50
			player.bounce()
			Sfx.play("stomp")
			var tw := create_tween()
			tw.tween_property(e.node, "scale", Vector3(1.4, 0.08, 1.4), 0.12)
			tw.tween_callback(e.node.queue_free)
		elif player.invuln <= 0.0:
			_hurt(Vector3(p.x, ey, p.y))


func _flags_step() -> void:
	var pp := player.global_position
	for k in flags.size():
		var f: Dictionary = flags[k]
		if f.on:
			continue
		if Vector2(pp.x - f.pos.x, pp.z - f.pos.z).length() < 2.2 and absf(pp.y - f.pos.y) < 3.0:
			f.on = true
			_flag_on(f)
			checkpoint = Vector3(f.pos.x, f.pos.y + 0.06, f.pos.z)
			cp_ri = int(f.d.get("ri", cp_ri))
			Sfx.play("spring")
			toast.emit(Game.t("checkpoint"))
	if not beacon_open and need_count > 0 and lock_toast <= 0.0:
		if Vector2(pp.x - beacon_pos.x, pp.z - beacon_pos.z).length() < 3.2:
			lock_toast = 3.0
			toast.emit(Game.t("beacon_locked", {"n": need_count - motes}))


func _flag_on(f: Dictionary) -> void:
	var fd: Dictionary = f.f
	if fd.has("cloth"):
		var cloth: MeshInstance3D = fd["cloth"]
		cloth.material_override = Props3D.toon(fd["on_color"], 0.5, true)
	elif fd.has("sprite"):
		var s: Sprite3D = fd["sprite"]
		s.texture = Ui.texture(str(Ui.sprite_info("flag")["frames"]["on"]))


func _hurt(from: Vector3) -> void:
	if state != "play" or player.invuln > 0.0:
		return
	hearts -= 1
	hits += 1
	player.hurt(from)
	cam.shake = 0.25
	Sfx.play("hurt")
	_emit_stats()
	if hearts <= 0:
		_lose("dead")


func _fall() -> void:
	hearts -= 1
	hits += 1
	Sfx.play("hurt")
	if hearts <= 0:
		_lose("dead")
		return
	player.respawn(checkpoint)
	if bot != null:
		bot.rewind_to(cp_ri)
	_emit_stats()


func _win() -> void:
	state = "won"
	player.control = false
	player.velocity.x = 0.0
	player.velocity.z = 0.0
	Sfx.play("win")
	var used := float(data.time_limit) - time_left
	var pct := float(motes) / float(maxi(1, motes_total))
	score += hearts * 100 + int(maxf(0.0, time_left)) * 5
	var stars := 1 + (1 if pct >= 0.75 else 0) + (1 if pct >= 0.95 else 0)
	end_result = _result(true, "goal", used, stars)
	end_timer = 0.0 if Game.has_arg("selftest") else 1.6


func _lose(reason: String) -> void:
	state = "lost"
	player.control = false
	Sfx.play("lose")
	end_result = _result(false, reason, float(data.time_limit) - time_left, 0)
	end_timer = 0.0 if Game.has_arg("selftest") else 1.0


func _result(won: bool, reason: String, used: float, stars: int) -> Dictionary:
	return {"won": won, "reason": reason, "level": index, "score": score, "motes": motes, "motes_total": motes_total, "gems": gems,
		"gems_total": int(data.stats.gems), "time": used, "hearts": hearts, "stars": stars, "stomps": stomps, "hits": hits, "t": t,
		"x": player.global_position.x, "z": player.global_position.z, "stuck": bot.stuck_events if bot != null else 0, "skips": bot.skips if bot != null else 0}


func _emit_stats() -> void:
	stats_changed.emit({"hearts": hearts, "max_hearts": max_hearts, "score": score, "motes": motes, "motes_total": motes_total,
		"gems": gems, "time_left": time_left})
