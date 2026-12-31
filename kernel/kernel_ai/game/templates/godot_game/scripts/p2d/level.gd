extends Node2D
## Un nivel del plataformas 2D, armado por código desde data/level_N.json: suelo, plataformas, motas, enemigos, púas, puntos de control y meta.
## Las colisiones con motas, enemigos y púas se resuelven con rectángulos (igual que el simulador del generador), no con áreas: así el robot de la autoprueba y la física coinciden.

signal finished(result: Dictionary)
signal stats_changed(d: Dictionary)
signal toast(text: String)
signal paused_changed(on: bool)

const T := 64.0
const MOTE_R := 22.0
const SPIKE_H := 34.0
const TINTS := {"meadow": Color(1, 1, 1), "caves": Color(0.72, 0.64, 0.92), "peaks": Color(0.82, 0.92, 1.08), "isles": Color(1.08, 0.95, 0.82)}

var index := 1
var policy := ""
var data: Dictionary = {}
var P: Dictionary = {}
var player: CharacterBody2D
var bot: Node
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
var spawn := Vector2.ZERO
var checkpoint := Vector2.ZERO
var pickups: Array = []     # {kind, pos, node, glow, taken}
var enemies: Array = []     # {d, node, dead, face}
var hazards: Array = []     # Rect2
var flags: Array = []       # {d, node, on}
var goal_x := 0.0
var end_timer := -1.0
var end_result: Dictionary = {}
var glow_gold: GradientTexture2D
var camera: Camera2D
var hint_shown := false
var mods: Array = []        # mecánicas del nivel (scripts/mech/<tipo>.gd)


func setup(i: int, bot_policy: String = "") -> void:
	index = i
	policy = bot_policy


func _ready() -> void:
	data = Game.read_json("res://data/level_%d.json" % index)
	P = Game.cfg.get("phys", {})
	max_hearts = int(Game.cfg.get("hearts", 3))
	hearts = max_hearts
	time_left = float(data.get("time_limit", 120))
	process_physics_priority = 10
	glow_gold = Ui.glow_texture(Ui.col("gold", "#f3c93e"))
	spawn = Vector2(float(data.spawn[0]), float(data.spawn[1]))
	checkpoint = spawn
	goal_x = float(data.goal.x)
	var tint: Color = TINTS.get(str(data.get("tint", "meadow")), Color.WHITE)
	var cm := CanvasModulate.new()
	cm.color = tint
	add_child(cm)
	_build_background(tint)
	_build_ground()
	_build_platforms()
	_build_decor()
	_build_hazards()
	_build_pickups()
	_build_enemies()
	_build_flags_goal()
	_build_player()
	_build_mechanics()
	_build_bands(tint)
	if policy != "":
		bot = load("res://scripts/p2d/bot.gd").new()
		bot.level = self
		bot.player = player
		bot.policy = policy
		add_child(bot)
	Sfx.play_music()
	_emit_stats()
	toast.emit(str(data.get("name", "")))
	var pista := str(data.get("pista", {}).get(Game.lang, ""))
	if pista != "" and policy == "":
		get_tree().create_timer(2.6).timeout.connect(func() -> void: toast.emit(pista))


# ------------------------------------------------------------------ construcción
func _sprite(path: String, scale_: float, centered := false) -> Sprite2D:
	var s := Sprite2D.new()
	s.texture = Ui.texture(path)
	s.centered = centered
	s.scale = Vector2(scale_, scale_)
	s.texture_filter = Ui.filter()
	return s


func _anchored(name: String, frame: String = "a") -> Sprite2D:
	## Sprite anclado en los pies (abajo al centro) en el origen del nodo.
	var info := Ui.sprite_info(name)
	var s := _sprite(str(info["frames"][frame]), float(info["scale"]))
	s.offset = Vector2(-float(info["w"]) / 2.0, -float(info["h"]))
	return s


func _build_background(tint: Color) -> void:
	var layers: Dictionary = Game.art.get("layers", {})
	var sky_cl := CanvasLayer.new()
	sky_cl.layer = -30
	add_child(sky_cl)
	if layers.has("sky"):
		var sky := TextureRect.new()
		sky.texture = Ui.texture(str(layers["sky"]["file"]))
		sky.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		sky.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		sky.stretch_mode = TextureRect.STRETCH_SCALE
		sky.texture_filter = Ui.filter()
		sky.modulate = tint
		sky_cl.add_child(sky)


func _build_bands(tint: Color) -> void:
	load("res://scripts/p2d/band.gd").build_all(self, camera, spawn + Vector2(0, -90), tint)


func _tile_info(kind: String) -> Dictionary:
	return Game.art.get("tiles", {}).get(kind, {})


func _build_ground() -> void:
	for g in data.ground:
		var x := float(g.x)
		var y := float(g.y)
		var w := float(g.w)
		var h := float(g.h)
		var body := StaticBody2D.new()
		body.position = Vector2(x, y)
		var cs := CollisionShape2D.new()
		var rs := RectangleShape2D.new()
		rs.size = Vector2(w, h)
		cs.shape = rs
		cs.position = Vector2(w / 2.0, h / 2.0)
		body.add_child(cs)
		add_child(body)
		Ui.ground_strip(self, x, y, w, h + 700.0)       # la tierra se ve más profunda que el colisionador


func _build_platforms() -> void:
	var plank := _tile_info("plank")
	for p in data.platforms:
		var x := float(p.x)
		var y := float(p.y)
		var w := float(p.w)
		var body := StaticBody2D.new()
		body.position = Vector2(x, y)
		var cs := CollisionShape2D.new()
		var rs := RectangleShape2D.new()
		rs.size = Vector2(w, 28.0)
		cs.shape = rs
		cs.position = Vector2(w / 2.0, 14.0)
		cs.one_way_collision = true
		body.add_child(cs)
		add_child(body)
		if not plank.is_empty():
			var sc := float(plank["scale"])
			var s := _sprite(str(plank["file"]), sc)
			s.texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
			s.region_enabled = true
			s.region_rect = Rect2(0, 0, w / sc, float(plank["h"]))
			s.position = Vector2(x, y - float(plank.get("surface", 0.0)) * sc)
			add_child(s)


func _build_decor() -> void:
	for d in data.decor:
		var name := str(d.kind)
		if Ui.sprite_info(name).is_empty():
			continue
		var s := _anchored(name)
		s.position = Vector2(float(d.x), float(d.y) + 4.0)
		var back: bool = d.get("back", true)
		s.z_index = -3 if back else -2
		s.modulate = Color(0.84, 0.86, 0.94) if back else Color.WHITE
		s.scale *= 0.9 if back else 1.0
		add_child(s)


func _build_hazards() -> void:
	var info := Ui.sprite_info("spikes")
	for s in data.spikes:
		var x := float(s.x)
		var y := float(s.y)
		var w := float(s.w)
		hazards.append(Rect2(x, y - SPIKE_H, w, SPIKE_H))
		if info.is_empty():
			continue
		var sc := float(info["scale"])
		var sp := _sprite(str(info["frames"]["a"]), sc)
		sp.texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
		sp.region_enabled = true
		sp.region_rect = Rect2(0, 0, w / sc, float(info["h"]))
		sp.position = Vector2(x, y - float(info["h"]) * sc + 3.0)
		add_child(sp)


func _build_pickups() -> void:
	for kind in ["motes", "gems", "hearts"]:
		var name: String = {"motes": "coin", "gems": "gem", "hearts": "heart"}[kind]
		for m in data.get(kind, []):
			var node := Node2D.new()
			node.position = Vector2(float(m[0]), float(m[1]))
			var glow := Sprite2D.new()
			glow.texture = glow_gold
			glow.scale = Vector2(0.62, 0.62) if kind == "motes" else Vector2(1.2, 1.2)
			var mat := CanvasItemMaterial.new()
			mat.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
			glow.material = mat
			glow.z_index = 1
			node.add_child(glow)
			var info := Ui.sprite_info(name)
			var s := _sprite(str(info["frames"]["a"]), float(info["scale"]), true)
			s.z_index = 2
			node.add_child(s)
			add_child(node)
			pickups.append({"kind": kind, "pos": node.position, "node": node, "taken": false, "phase": float(pickups.size()) * 0.7})


func _build_enemies() -> void:
	for e in data.enemies:
		var name := "walker" if e.kind == "walker" else "flyer"
		var node := Node2D.new()
		var s := _anchored(name)
		if e.kind == "flyer":
			var info := Ui.sprite_info("flyer")
			s.offset.y += float(info["h"]) * float(info["scale"]) * 0.5 / float(info["scale"])
		node.add_child(s)
		node.z_index = 1
		add_child(node)
		enemies.append({"d": e, "node": node, "sprite": s, "dead": false, "face": 1})
	_update_enemies()


func _build_flags_goal() -> void:
	for c in data.checkpoints:
		var s := _anchored("flag", "off")
		s.position = Vector2(float(c.x), float(c.y) + 2.0)
		s.z_index = -1
		add_child(s)
		flags.append({"d": c, "node": s, "on": false})
	var g := _anchored("goal")
	g.position = Vector2(float(data.goal.x), float(data.goal.y) + 2.0)
	g.z_index = -1
	add_child(g)
	var glow := Sprite2D.new()
	glow.texture = Ui.glow_texture(Ui.col("gem", "#4de0d0"))
	glow.scale = Vector2(2.2, 2.2)
	var mat := CanvasItemMaterial.new()
	mat.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	glow.material = mat
	glow.position = Vector2(float(data.goal.x), float(data.goal.y) - 100.0)
	add_child(glow)


func _build_player() -> void:
	player = load("res://scripts/p2d/player.gd").new()
	add_child(player)
	player.setup(P)
	player.position = spawn
	player.z_index = 3
	player.jumped.connect(func() -> void: pass)
	camera = Camera2D.new()
	camera.position_smoothing_enabled = true
	camera.position_smoothing_speed = 9.0
	camera.limit_left = 0
	camera.limit_right = int(float(data.width))
	camera.limit_bottom = int(float(data.kill_y)) + 120
	camera.limit_top = -700
	camera.offset = Vector2(0, -90)
	player.add_child(camera)
	camera.make_current()


func _build_mechanics() -> void:
	for s in data.get("solids", []):
		var body := StaticBody2D.new()
		body.position = Vector2(float(s.x), float(s.y))
		var cs := CollisionShape2D.new()
		var rs := RectangleShape2D.new()
		rs.size = Vector2(float(s.w), float(s.h))
		cs.shape = rs
		cs.position = rs.size / 2.0
		body.add_child(cs)
		add_child(body)
		var rock: Dictionary = Game.art.get("mech", {}).get("rock", {})
		if not rock.is_empty():
			var k := float(rock["scale"])
			var sp := _sprite(str(rock["file"]), k)
			sp.texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
			sp.region_enabled = true
			sp.region_rect = Rect2(0, 0, float(s.w) / k, float(s.h) / k)
			sp.position = Vector2(float(s.x), float(s.y))
			add_child(sp)
		var drip: Dictionary = Game.art.get("mech", {}).get("drip", {})
		if not drip.is_empty() and float(s.y) < 0.0:                 # es un techo: borde irregular
			var kd := float(drip["scale"])
			var ds := _sprite(str(drip["file"]), kd)
			ds.texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
			ds.region_enabled = true
			ds.region_rect = Rect2(0, 0, float(s.w) / kd, float(drip["h"]))
			ds.position = Vector2(float(s.x), float(s.y) + float(s.h) - 6.0)
			add_child(ds)
	var off := Game.arg("sin").split(",")
	var seen := {}
	for d in data.get("mech", []):
		var kind := str(d.type)
		if kind in off or (not d.has("x") and seen.has(kind)):
			if d.has("x"):                  # apagada: la geometría (puerta, agua) queda, sin su efecto
				var dead: Node2D = load("res://scripts/mech/%s.gd" % kind).new()
				dead.level = self
				dead.d = d
				add_child(dead)
				dead.build()
			continue
		seen[kind] = true
		var m: Node2D = load("res://scripts/mech/%s.gd" % kind).new()
		m.level = self
		m.d = d
		add_child(m)
		m.build()
		mods.append(m)
	player.mods = mods


# ------------------------------------------------------------------ enemigos (por tiempo: misma fórmula que el generador)
func enemy_pos(d: Dictionary, tt: float) -> Vector2:
	var x := float(d.x0) + pingpong(float(d.phase) + float(d.speed) * tt, float(d.x1) - float(d.x0))
	var y := float(d.y)
	if d.kind == "flyer":
		y += float(d.get("bob", 22.0)) * sin(TAU * tt / float(d.get("period", 2.4)))
	return Vector2(x, y)


func enemy_rect(e: Dictionary, tt: float) -> Rect2:
	var p := enemy_pos(e.d, tt)
	if e.d.kind == "walker":
		return Rect2(p.x - 23.0, p.y - 40.0, 46.0, 40.0)
	return Rect2(p.x - 24.0, p.y - 18.0, 48.0, 36.0)


func _update_enemies() -> void:
	for e in enemies:
		if e.dead:
			continue
		var p := enemy_pos(e.d, t)
		var q := enemy_pos(e.d, t + 0.02)
		e.node.position = p
		var f: int = 1 if q.x >= p.x else -1
		e.sprite.scale.x = absf(e.sprite.scale.x) * f
		if f != e.face:
			e.face = f
		if e.d.kind == "walker":
			e.sprite.scale.y = float(Ui.sprite_info("walker")["scale"]) * (1.0 + 0.06 * sin(t * 9.0))


# ------------------------------------------------------------------ bucle
func _physics_process(delta: float) -> void:
	if state == "play":
		time_left -= delta
		_pickups_step()
		_enemies_step()
		_hazards_step()
		_flags_step()
		for m in mods:
			m.step(delta)
		var pp := player.global_position
		if pp.y > float(data.kill_y):
			_fall()
		elif pp.x >= goal_x - 20.0:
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
		toast.emit(Game.t("hint_touch") if Game.touch else Game.t("hint_keys"))


func _process(_delta: float) -> void:
	var ms := Time.get_ticks_msec() * 0.001
	var cx := camera.get_screen_center_position().x if camera != null else 0.0
	for p in pickups:
		if p.taken:
			continue
		var near: bool = absf(float(p.pos.x) - cx) < 900.0
		p.node.visible = near
		if near:
			p.node.position.y = float(p.pos.y) + sin(ms * 3.2 + float(p.phase)) * 4.0


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause") and state == "play":
		set_paused(not get_tree().paused)


func set_paused(on: bool) -> void:
	get_tree().paused = on
	paused_changed.emit(on)


func _pickups_step() -> void:
	var pr: Rect2 = player.rect()
	var c := pr.get_center()
	for p in pickups:
		if p.taken:
			continue
		var pos: Vector2 = p.pos
		if absf(pos.x - c.x) > 120.0:
			continue
		var rx := MOTE_R + pr.size.x / 2.0
		var ry := MOTE_R + pr.size.y / 2.0
		if p.kind == "gems":
			rx = 30.0 + pr.size.x / 2.0
			ry = 30.0 + pr.size.y / 2.0
		elif p.kind == "hearts":
			rx = 26.0 + pr.size.x / 2.0
			ry = 26.0 + pr.size.y / 2.0
		if absf(pos.x - c.x) < rx and absf(pos.y - c.y) < ry:
			if p.kind == "hearts" and hearts >= max_hearts:
				continue
			p.taken = true
			p.node.queue_free()
			match p.kind:
				"motes":
					motes += 1
					score += 10
					Sfx.play("coin", 1.0 + 0.02 * float(motes % 10))
				"gems":
					gems += 1
					score += 100
					Sfx.play("gem")
					toast.emit(Game.t("gem_found"))
				"hearts":
					hearts += 1
					Sfx.play("spring")
					toast.emit(Game.t("heart_found"))


func _enemies_step() -> void:
	var pr: Rect2 = player.rect()
	for e in enemies:
		if e.dead:
			continue
		var er: Rect2 = enemy_rect(e, t)
		if pr.intersects(er):
			var prev_bottom: float = pr.end.y - player.velocity.y * get_physics_process_delta_time()
			if player.velocity.y > 0.0 and prev_bottom <= er.position.y + 14.0:
				e.dead = true
				stomps += 1
				score += 50
				player.bounce()
				Sfx.play("stomp")
				var tw := create_tween()
				tw.tween_property(e.node, "scale", Vector2(1.3, 0.1), 0.12)
				tw.tween_callback(e.node.queue_free)
			elif player.invuln <= 0.0:
				_hurt(er.get_center().x)


func _hazards_step() -> void:
	if player.invuln > 0.0:
		return
	var pr: Rect2 = player.rect()
	for h in hazards:
		if pr.intersects(h):
			_hurt(h.get_center().x)
			return


func _flags_step() -> void:
	var x := player.global_position.x
	for f in flags:
		if not f.on and x > float(f.d.x):
			f.on = true
			f.node.texture = Ui.texture(str(Ui.sprite_info("flag")["frames"]["on"]))
			checkpoint = Vector2(float(f.d.x), float(f.d.y))
			Sfx.play("spring")
			toast.emit(Game.t("checkpoint"))
			if bot != null:
				bot.rewind_to(checkpoint.x)


func _hurt(from_x: float) -> void:
	if state != "play" or player.invuln > 0.0:
		return
	hearts -= 1
	hits += 1
	player.hurt(from_x)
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
	for m in mods:
		m.reset()
	if bot != null:
		bot.rewind_to(checkpoint.x)
	_emit_stats()


func _win() -> void:
	state = "won"
	player.control = false
	player.velocity.x = 0.0
	Sfx.play("win")
	var used := float(data.time_limit) - time_left
	var total := maxi(1, int(data.stats.motes))
	var pct := float(motes) / float(total)
	score += hearts * 100 + int(maxf(0.0, time_left)) * 5
	var stars := 1 + (1 if pct >= 0.75 else 0) + (1 if pct >= 0.95 else 0)
	end_result = _result(true, "goal", used, stars)
	end_timer = 0.0 if Game.has_arg("selftest") else 1.4


func _lose(reason: String) -> void:
	state = "lost"
	player.control = false
	Sfx.play("lose")
	end_result = _result(false, reason, float(data.time_limit) - time_left, 0)
	end_timer = 0.0 if Game.has_arg("selftest") else 1.0


func _result(won: bool, reason: String, used: float, stars: int) -> Dictionary:
	return {"won": won, "reason": reason, "level": index, "score": score, "motes": motes, "motes_total": int(data.stats.motes), "gems": gems,
		"gems_total": int(data.stats.gems), "time": used, "hearts": hearts, "stars": stars, "stomps": stomps, "hits": hits, "t": t,
		"x": player.global_position.x}


func _emit_stats() -> void:
	stats_changed.emit({"hearts": hearts, "max_hearts": max_hearts, "score": score, "motes": motes, "motes_total": int(data.stats.motes),
		"gems": gems, "time_left": time_left})
