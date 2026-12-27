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
	Input.action_press("move_right")
	if policy == "no_jump":
		return
	var x := player.global_position.x
	var on_floor: bool = player.is_on_floor() or player.coyote > 0.0
	while mi < marks.size() and x >= float(marks[mi]["x"]):
		if on_floor:
			_jump(t, float(marks[mi]["hold"]))
		mi += 1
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


func _jump(t: float, hold: float) -> void:
	Input.action_press("jump")
	holding = true
	hold_until = t + hold


func _release_all() -> void:
	for a in ["move_right", "jump"]:
		Input.action_release(a)
	holding = false


func rewind_to(x: float) -> void:
	## Tras reaparecer en un punto de control, las marcas que quedan atrás ya no cuentan.
	mi = 0
	while mi < marks.size() and float(marks[mi]["x"]) <= x:
		mi += 1
