extends Node
## Jugador-robot de la autoprueba 3D: aprieta las MISMAS acciones de entrada que una persona (mover en cuatro direcciones con fuerza proporcional, saltar)
## y sigue la ruta que trazó el generador (puntos de paso; los marcados con 1 piden un salto para tomar un cristal). Esquiva a las babosas prediciendo dónde estarán.
## policy: "bot" (juega) · "idle" (no toca nada) · "no_jump" (sigue la ruta pero nunca salta) · "straight" (va derecho a la baliza ignorando la ruta) · "chase" (persigue a una babosa).
## Los cuatro últimos son CONTROLES NEGATIVOS: ninguno debe terminar el nivel (y "chase" debe recibir golpes, "no_jump" no puede tomar cristales).

const SAFE := 1.95
var level: Node3D
var player: CharacterBody3D
var policy := "bot"
var route: Array = []
var wi := 1
var hold_until := -1.0
var holding := false
var stuck_t := 0.0
var stuck_events := 0
var skips := 0
var waited := 0.0
var trace := false
var next_trace := 0.0
var applied: Dictionary = {}


func _ready() -> void:
	process_physics_priority = -20
	route = level.data.get("route", [])
	trace = Game.has_arg("trace")


func _physics_process(delta: float) -> void:
	if level.state != "play":
		_release_all()
		return
	var t: float = level.t
	if holding and t >= hold_until:
		Input.action_release("jump")
		holding = false
	if policy == "idle":
		return
	var pos: Vector3 = player.global_position
	var p2 := Vector2(pos.x, pos.z)
	var dir := Vector2.ZERO
	match policy:
		"straight":
			var g := Vector2(float(level.data.goal.x), float(level.data.goal.z)) - p2
			dir = g.normalized() if g.length() > 0.6 else Vector2.ZERO
		"chase":
			dir = _chase(p2, t)
		_:
			dir = _route_dir(p2, t, delta)
	_steer(dir)
	# atascado: caminar sin avanzar → saltar (escalones chicos); si sigue, saltear el punto
	var hs := Vector2(player.velocity.x, player.velocity.z).length()
	if dir.length() > 0.1 and hs < 1.2 and player.is_on_floor():
		stuck_t += delta
		if stuck_t > 0.7 and not holding and policy != "no_jump":
			_jump(t, 0.5)
			stuck_events += 1
			stuck_t = 0.3
		if stuck_t > 4.0 and policy in ["bot", "no_jump"] and wi < route.size() - 1:
			wi += 1
			skips += 1
			stuck_t = 0.0
	else:
		stuck_t = 0.0
	if trace and t >= next_trace:
		next_trace = t + 1.0
		print("BOT_TRACE t=%.1f pos=(%.1f,%.1f,%.1f) wi=%d/%d hs=%.1f floor=%s hearts=%d motes=%d gems=%d" % [t, pos.x, pos.y, pos.z, wi, route.size(), hs, player.is_on_floor(), level.hearts, level.motes, level.gems])


func _route_dir(p2: Vector2, t: float, delta: float) -> Vector2:
	while wi < route.size():
		var w: Array = route[wi]
		var wp := Vector2(float(w[0]), float(w[1]))
		var d := p2.distance_to(wp)
		var jump_here: bool = w.size() > 2 and policy != "no_jump"
		if jump_here and d < 1.5 and player.is_on_floor() and not holding:
			_jump(t, 0.6)
		var reach := 0.55 if (jump_here or wi == route.size() - 1) else 1.0
		if d <= reach:
			wi += 1
			continue
		var dir := (wp - p2) / d
		return _avoid(p2, dir, d, t, delta)
	return Vector2.ZERO


func _avoid(p2: Vector2, dir: Vector2, d: float, t: float, delta: float) -> Vector2:
	## Predice a las babosas: si en el próximo segundo y medio alguna estaría a menos de SAFE del personaje, espera (o se aleja si ya la tiene encima).
	var near_now: Vector2 = Vector2.ZERO
	var near_d := 1e9
	for e in level.enemies:
		if e.dead:
			continue
		var q: Vector2 = level.enemy_xz(e.d, t)
		var dn := q.distance_to(p2)
		if dn < near_d:
			near_d = dn
			near_now = q
	if near_d > 12.0:
		return dir
	var danger := false
	var tau := 0.1
	while tau <= 1.5:
		var mine := p2 + dir * minf(d, float(level.P.speed) * tau)
		for e in level.enemies:
			if e.dead:
				continue
			if level.enemy_xz(e.d, t + tau).distance_to(mine) < SAFE:
				danger = true
				break
		if danger:
			break
		tau += 0.1
	if not danger:
		waited = 0.0
		return dir
	waited += delta
	if waited > 12.0:                         # esperó demasiado: se arriesga
		return dir
	if near_d < SAFE + 0.6:
		return (p2 - near_now).normalized()
	return Vector2.ZERO


func _chase(p2: Vector2, t: float) -> Vector2:
	var best := Vector2.ZERO
	var bd := 1e9
	for e in level.enemies:
		if e.dead:
			continue
		var q: Vector2 = level.enemy_xz(e.d, t + 0.4)
		var d := q.distance_to(p2)
		if d < bd:
			bd = d
			best = q
	return (best - p2).normalized() if bd < 1e8 else Vector2.ZERO


func _steer(dir: Vector2) -> void:
	## Convierte la dirección del mundo en las acciones de entrada relativas a la cámara (con fuerza proporcional: la mezcla de dos teclas da la diagonal).
	var yaw: float = level.cam.yaw
	var loc := Basis(Vector3.UP, -yaw) * Vector3(dir.x, 0.0, dir.y)
	_press("move_right", maxf(loc.x, 0.0))
	_press("move_left", maxf(-loc.x, 0.0))
	_press("move_down", maxf(loc.z, 0.0))
	_press("move_up", maxf(-loc.z, 0.0))


func _press(action: String, strength: float) -> void:
	if strength > 0.02:
		Input.action_press(action, strength)
		applied[action] = true
	elif applied.get(action, false):
		Input.action_release(action)
		applied[action] = false


func _jump(t: float, hold: float) -> void:
	Input.action_press("jump")
	holding = true
	hold_until = t + hold


func _release_all() -> void:
	for a in ["move_left", "move_right", "move_up", "move_down", "jump"]:
		Input.action_release(a)
	applied.clear()
	holding = false


func rewind_to(route_index: int) -> void:
	## Tras reaparecer en un punto de control, la ruta sigue desde ahí.
	wi = clampi(route_index, 1, maxi(1, route.size() - 1))
	waited = 0.0
	stuck_t = 0.0
