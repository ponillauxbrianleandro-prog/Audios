extends Node
## Jugador-robot de la autoprueba: aprieta las MISMAS acciones de entrada que una persona (mover, saltar) con una política simple:
## correr a la derecha, saltar en las marcas del nivel (con el tiempo de salto que calculó el generador) y saltar ante un caminante cercano.
## policy: "bot" (juega) · "idle" (no toca nada) · "no_jump" (solo corre a la derecha). Los dos últimos son CONTROLES NEGATIVOS: nunca deben terminar el nivel.

var level: Node2D
var player: CharacterBody2D
var policy := "bot"
var marks: Array = []
var mi := 0
var hold_until := -1.0
var holding := false
var trace := false
var next_trace := 0.0
var act := {}                    # maniobra en curso: la marca, con su fase y su reloj


func _ready() -> void:
	process_physics_priority = -20
	marks = level.data.get("marks", [])
	trace = Game.has_arg("trace")


func _physics_process(_delta: float) -> void:
	if level.state != "play":
		_release_all()
		return
	var t: float = level.t
	if trace and t >= next_trace:
		next_trace = t + 0.5
		print("BOT_TRACE t=%.2f x=%.0f y=%.0f vx=%.0f vy=%.0f floor=%s mi=%d/%d hearts=%d" % [t, player.global_position.x, player.global_position.y, player.velocity.x, player.velocity.y, player.is_on_floor(), mi, marks.size(), level.hearts])
	if holding and t >= hold_until:
		Input.action_release("jump")
		holding = false
	if policy == "idle":
		return
	if not (str(act.get("do", "")) == "ride" and int(act.get("phase", 0)) in [0, 2]):
		Input.action_press("move_right")
	if policy == "no_jump":
		return
	var x := player.global_position.x
	var on_floor: bool = player.is_on_floor() or player.coyote > 0.0
	if not act.is_empty():
		_maneuver(t)
		return
	while mi < marks.size() and x >= float(marks[mi]["x"]) and act.is_empty():
		var mk: Dictionary = marks[mi]
		var kind := str(mk.get("do", "jump"))
		if not on_floor and kind in ["double", "dash", "glide", "climb", "ride"]:
			break                                  # la maniobra espera a tocar el piso; no se saltea
		if on_floor or kind in ["swim_out", "lamp"]:
			if kind == "jump":
				_jump(t, float(mk["hold"]))
			elif kind == "lamp":
				Input.action_press("act")
				act = {"do": "lamp", "t0": t}
			elif kind == "ride":
				act = {"do": "ride", "t0": t, "x": float(mk["x"]), "fin": float(mk["fin"]), "phase": 0}
			elif kind == "swim_out":
				act = {"do": "swim_out", "t0": t, "x": float(mk["x"])}
			else:
				_jump(t, 9.0)
				act = {"do": kind, "t0": t, "phase": 0, "top": float(mk.get("top", 0.0))}
		mi += 1
	if not act.is_empty():
		return
	if player.is_on_floor() and not holding:
		var pr: Rect2 = player.rect()
		for i in level.enemies.size():
			var e: Dictionary = level.enemies[i]
			if e.dead or e.d.kind != "walker":
				continue
			var b: Rect2 = level.enemy_rect(e, t)
			var d := b.position.x - pr.end.x
			if d > 0.0 and d < 150.0 and absf(b.get_center().y - pr.get_center().y) < 120.0:
				_jump(t, 0.45)
				break


func _maneuver(t: float) -> void:
	var dt: float = t - float(act.t0)
	var floor_now: bool = player.is_on_floor()
	match str(act.do):
		"lamp":
			if dt > 0.05:
				Input.action_release("act")
				act = {}
		"double":
			if int(act.phase) == 0 and dt > 0.1 and player.velocity.y > -60.0:
				Input.action_release("jump")
				act.phase = 1
			elif int(act.phase) == 1:
				_jump(t, 0.42)
				act = {}
		"dash":
			if int(act.phase) == 0 and dt > 0.08:
				Input.action_press("dash")
				act.phase = 1
			elif dt > 0.2:
				Input.action_release("dash")
				_stop_jump()
				act = {}
		"glide":
			if dt > 0.3 and floor_now:
				_stop_jump()
				act = {}
		"climb":
			if player.global_position.y < float(act.top) - 14.0 or dt > 5.0:
				_stop_jump()
				act = {}
		"ride":
			_ride(dt)
		"swim_out":
			if int(act.phase if act.has("phase") else 0) == 0:
				Input.action_press("jump")
				act.phase = 1
			else:
				Input.action_release("jump")
				act.phase = 0
			if (floor_now and player.global_position.x > float(act.x) + 30.0) or dt > 5.0:
				_stop_jump()
				act = {}


func _ride(dt: float) -> void:
	## Esperar la plataforma en la orilla, subirse, quedarse quieto y bajar del otro lado.
	var balsa: Node2D = null
	for m in level.mods:
		if m.has_method("izquierda") and m.reloj > 0.0 and float(m.d.x) >= float(act.x) and float(m.d.x) < float(act.x) + 120.0:
			balsa = m
	if balsa == null:                       # sin la mecánica no hay en qué subirse: seguir y caer
		if dt > 8.0:
			act = {}
		return
	var x := player.global_position.x
	var izq: float = balsa.izquierda()
	match int(act.phase):
		0:
			Input.action_release("move_right")
			if izq <= float(balsa.d.x) + 10.0 and player.is_on_floor():
				act.phase = 1
		1:
			if x > izq + 96.0:
				Input.action_release("move_right")
				act.phase = 2
		2:
			if x < izq + 70.0:
				Input.action_press("move_right")
			elif x > izq + 120.0:
				Input.action_release("move_right")
			else:
				Input.action_release("move_right")
			if izq + 192.0 >= float(act.fin) - 8.0:
				act.phase = 3
		3:
			if x > float(act.fin) + 40.0:
				act = {}
	if dt > 20.0:
		act = {}


func _stop_jump() -> void:
	Input.action_release("jump")
	holding = false


func _jump(t: float, hold: float) -> void:
	Input.action_press("jump")
	holding = true
	hold_until = t + hold


func _release_all() -> void:
	for a in ["move_right", "jump", "dash", "act"]:
		Input.action_release(a)
	holding = false
	act = {}


func rewind_to(x: float) -> void:
	## Tras reaparecer en un punto de control, las marcas que quedan atrás ya no cuentan.
	_release_all()
	mi = 0
	while mi < marks.size() and float(marks[mi]["x"]) <= x:
		mi += 1
