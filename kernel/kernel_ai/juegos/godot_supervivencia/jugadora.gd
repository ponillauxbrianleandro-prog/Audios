extends CharacterBody3D
## Lena: tercera persona con cámara al hombro. Correr gasta aliento; apuntar acerca la cámara y cierra la dispersión.

const Armas := preload("res://scripts/armas.gd")

var juego: Node
var vida := 100.0
var aliento := 100.0
var vendas := 2
var chatarra := 0
var armas: Array = []
var actual := 0
var apuntando := false
var automatica := false
var modelo: Node3D
var anim: AnimationPlayer
var eje: Node3D
var brazo: SpringArm3D
var camara: Camera3D
var mano: Node3D
var giro := 0.0
var inclina := -0.08
var quieta_hasta := 0.0
var tactil_mover := Vector2.ZERO
var _anim_actual := ""
var _linterna: SpotLight3D
var _espera := 0.0


func _ready() -> void:
	collision_layer = 2
	collision_mask = 1
	var col := CollisionShape3D.new()
	var capsula := CapsuleShape3D.new()
	capsula.radius = 0.32
	capsula.height = 1.65
	col.shape = capsula
	col.position.y = 0.83
	add_child(col)
	modelo = Node3D.new()
	add_child(modelo)
	var escena: Node3D = load("res://art/lena.glb").instantiate()
	modelo.add_child(escena)
	anim = escena.find_child("AnimationPlayer", true, false)
	for n in ["reposo", "caminar", "correr", "apuntar"]:
		if anim and anim.has_animation(n):
			anim.get_animation(n).loop_mode = Animation.LOOP_LINEAR
	mano = Node3D.new()
	var esqueleto: Skeleton3D = escena.find_child("Skeleton3D", true, false)
	if esqueleto and esqueleto.find_bone("mano_R") >= 0:
		var atado := BoneAttachment3D.new()
		esqueleto.add_child(atado)
		atado.bone_name = "mano_R"
		atado.add_child(mano)
	else:
		mano.position = Vector3(-0.25, 1.2, 0.3)
		modelo.add_child(mano)
	eje = Node3D.new()
	eje.position.y = 1.55
	add_child(eje)
	brazo = SpringArm3D.new()
	brazo.spring_length = 3.0
	brazo.collision_mask = 1
	brazo.margin = 0.2
	eje.add_child(brazo)
	camara = Camera3D.new()
	camara.fov = 62.0
	camara.h_offset = 0.55
	brazo.add_child(camara)
	camara.current = true
	_linterna = SpotLight3D.new()
	_linterna.spot_range = 22.0
	_linterna.spot_angle = 28.0
	_linterna.light_energy = 6.0
	_linterna.light_color = Color(1.0, 0.93, 0.80)
	_linterna.shadow_enabled = true
	_linterna.position = Vector3(0.2, 1.4, 0.35)
	_linterna.rotation.y = PI
	modelo.add_child(_linterna)
	for datos in juego.historia["armas"]:
		var a := Armas.new()
		a.datos = datos
		a.juego = juego
		mano.add_child(a)
		armas.append(a)
	elegir(0)
	if not DisplayServer.is_touchscreen_available() and not automatica and juego.captura == "" and not juego.robot:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func arma() -> Node:
	return armas[actual]


func elegir(n: int) -> void:
	actual = clampi(n, 0, armas.size() - 1)
	for i in armas.size():
		armas[i].visible = i == actual


func ubicar(p: Vector3) -> void:
	global_position = p + Vector3(0, 0.15, 0)
	velocity = Vector3.ZERO


func encarar(hacia: Vector3) -> void:
	var d := hacia - global_position
	giro = atan2(d.x, d.z) + PI
	modelo.rotation.y = atan2(d.x, d.z)
	eje.rotation = Vector3(inclina, giro, 0)


func refugio() -> void:
	# el refugio entre días: curar, reponer y mejorar el arma en la mano con la chatarra juntada
	vida = 100.0
	vendas = maxi(vendas, 3)
	for a in armas:
		a.reponer()
	while chatarra >= 3 and arma().mejorar():
		chatarra -= 3


func vaciar() -> void:
	for a in armas:
		a.en_cargador = 0
		a.reserva = 0


func estado() -> Dictionary:
	return {"vida": vida, "vendas": vendas, "chatarra": chatarra, "actual": actual, "armas": armas.map(func(a): return a.estado())}


func restaurar(d: Dictionary) -> void:
	vida = float(d.get("vida", 100.0))
	vendas = int(d.get("vendas", 2))
	chatarra = int(d.get("chatarra", 0))
	var lista: Array = d.get("armas", [])
	for i in mini(lista.size(), armas.size()):
		armas[i].restaurar(lista[i])
	elegir(int(d.get("actual", 0)))


func recibir(cuanto: float, desde: Vector3) -> void:
	if vida <= 0:
		return
	vida = maxf(0.0, vida - cuanto)
	juego.sonido.tocar("herida", global_position)
	juego.hud.golpe(desde)
	quieta_hasta = juego.tiempo + 0.25
	_animar("morir" if vida <= 0 else "herida", true)


func curar() -> void:
	if vendas > 0 and vida < 100.0:
		vendas -= 1
		vida = minf(100.0, vida + 55.0)
		juego.sonido.tocar("venda", global_position)


func tomar(que: String) -> void:
	if que == "chatarra":
		chatarra += 1
	elif que == "venda":
		vendas += 1
	else:
		for a in armas:
			a.reserva += int(a.datos["por_caja"])
	juego.sonido.tocar("tomar", global_position)


func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		giro -= e.relative.x * 0.0028
		inclina = clampf(inclina - e.relative.y * 0.0022, -1.0, 0.7)
	elif e is InputEventScreenDrag and e.position.x > get_viewport().get_visible_rect().size.x * 0.45:
		giro -= e.relative.x * 0.004
		inclina = clampf(inclina - e.relative.y * 0.003, -1.0, 0.7)
	elif e.is_action_pressed("recargar"):
		arma().recargar()
	elif e.is_action_pressed("curar"):
		curar()
	elif e.is_action_pressed("arma_siguiente"):
		elegir((actual + 1) % armas.size())
	elif e.is_action_pressed("arma_1"):
		elegir(0)
	elif e.is_action_pressed("arma_2"):
		elegir(1)
	elif e.is_action_pressed("arma_3"):
		elegir(2)
	elif e.is_action_pressed("linterna"):
		_linterna.visible = not _linterna.visible
	elif e.is_action_pressed("ui_cancel"):
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


func disparar() -> bool:
	var desde := camara.global_position
	var dir := -camara.global_transform.basis.z
	# lo que está bajo la mira (desde la cámara) y el tiro sale de la mano hacia ahí
	var q := PhysicsRayQueryParameters3D.create(desde, desde + dir * 80.0, 1 | 4)
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	var punto: Vector3 = hit.position if hit else desde + dir * 80.0
	var dispersion: float = arma().datos["dispersion"] * (0.3 if apuntando else 1.0) * (1.0 + velocity.length() * 0.18)
	if arma().disparar(mano.global_position + Vector3(0, 0.05, 0), punto, dispersion):
		inclina += float(arma().datos["retroceso"])
		_animar("disparar", true)
		_espera = juego.tiempo + 0.22
		return true
	return false


func _physics_process(delta: float) -> void:
	if vida <= 0 or juego.terminado != "":
		velocity = Vector3(0, velocity.y - 20.0 * delta, 0)
		move_and_slide()
		return
	var dir := Vector3.ZERO
	var corre := false
	if not automatica and not juego.en_dialogo:
		var v := Input.get_vector("izquierda", "derecha", "adelante", "atras")
		if tactil_mover != Vector2.ZERO:
			v = tactil_mover
		dir = Basis(Vector3.UP, giro) * Vector3(v.x, 0, v.y)
		corre = Input.is_action_pressed("correr") and aliento > 5.0 and v.y < 0
		apuntando = Input.is_action_pressed("apuntar")
		if Input.is_action_pressed("disparar") and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
			disparar()
	elif automatica:
		dir = _mover_auto
		corre = _corre_auto and aliento > 5.0
	_mover(delta, dir, corre)


var _mover_auto := Vector3.ZERO
var _corre_auto := false


func _mover(delta: float, dir: Vector3, corre: bool) -> void:
	var rapidez := 5.2 if corre else (1.7 if apuntando else 2.9)
	if juego.tiempo < quieta_hasta:
		rapidez *= 0.4
	aliento = clampf(aliento + (-22.0 if corre else 14.0) * delta, 0.0, 100.0)
	velocity.x = move_toward(velocity.x, dir.x * rapidez, delta * 30.0)
	velocity.z = move_toward(velocity.z, dir.z * rapidez, delta * 30.0)
	velocity.y = velocity.y - 20.0 * delta if not is_on_floor() else -0.5
	move_and_slide()
	var suelo: float = juego.mundo.altura(global_position.x, global_position.z)
	if global_position.y < suelo - 0.5:
		global_position.y = suelo + 0.2
	eje.rotation = Vector3(inclina, giro, 0)
	brazo.spring_length = lerpf(brazo.spring_length, 1.35 if apuntando else 3.0, minf(1.0, delta * 9.0))
	camara.fov = lerpf(camara.fov, 46.0 if apuntando else 62.0, minf(1.0, delta * 9.0))
	var plano := Vector2(velocity.x, velocity.z)
	if apuntando:
		modelo.rotation.y = lerp_angle(modelo.rotation.y, giro + PI, minf(1.0, delta * 14.0))
	elif plano.length() > 0.4:
		modelo.rotation.y = lerp_angle(modelo.rotation.y, atan2(velocity.x, velocity.z), minf(1.0, delta * 10.0))
	if juego.tiempo >= _espera and juego.tiempo >= quieta_hasta:
		_animar("apuntar" if apuntando else ("correr" if plano.length() > 3.8 else ("caminar" if plano.length() > 0.4 else "reposo")))
	arma().animar(delta, mano)


func _animar(nombre: String, de_nuevo := false) -> void:
	if anim and anim.has_animation(nombre) and (de_nuevo or _anim_actual != nombre):
		_anim_actual = nombre
		anim.stop()
		anim.play(nombre, 0.18)


# ------------------------------------------------------------------ piloto del robot
var _tumbo := 0.0
var _antes := Vector3.ZERO
var _desvio := 0.0
var _buscada := Vector3.ZERO
var _buscando := 0.0
var _inalcanzables: Array = []


func _a_la_vista(c: Node) -> bool:
	var q := PhysicsRayQueryParameters3D.create(global_position + Vector3(0, 1.55, 0), c.global_position + Vector3(0, c.alto() * 0.55, 0), 1)
	return get_world_3d().direct_space_state.intersect_ray(q).is_empty()


func conducir(delta: float) -> int:
	var tiros := 0
	var cerca: Node = null
	var mejor := 18.0
	for c in juego.vivas():
		var d: float = global_position.distance_to(c.global_position)
		# como una persona: solo le tira a lo que ve, y a los mansos recién cuando están encima
		if d < mejor and _a_la_vista(c) and (d < 9.0 or not c.datos.get("herbivoro", false) or c.transformada):
			mejor = d
			cerca = c
	if vida < 45.0:
		curar()
	_mover_auto = Vector3.ZERO
	_corre_auto = false
	var con_municion := armas.any(func(a): return a.en_cargador > 0 or a.reserva > 0)
	if cerca != null and con_municion:
		var blanco: Vector3 = cerca.global_position + Vector3(0, cerca.alto() * 0.55, 0)
		var d := blanco - (global_position + Vector3(0, 1.55, 0))
		giro = atan2(d.x, d.z) + PI
		inclina = atan2(d.y, Vector2(d.x, d.z).length())
		apuntando = true
		eje.rotation = Vector3(inclina, giro, 0)
		var preferida := 1 if cerca.vida > 60.0 else (2 if mejor < 4.5 else 0)
		for k in 3:
			var i: int = (preferida + k) % 3
			if (armas[i].en_cargador > 0 or armas[i].reserva > 0) and mejor < float(armas[i].datos["alcance"]):
				elegir(i)
				break
		if arma().en_cargador <= 0:
			arma().recargar()
		else:
			# la cámara va corrida al hombro: se corrige apuntando el rayo de la cámara al blanco
			var dc := blanco - camara.global_position
			giro = atan2(dc.x, dc.z) + PI
			inclina = atan2(dc.y, Vector2(dc.x, dc.z).length())
			if disparar():
				tiros += 1
		if mejor < 6.0:
			_mover_auto = (global_position - cerca.global_position).normalized().rotated(Vector3.UP, 0.7)
			_corre_auto = mejor < 3.0
	else:
		apuntando = false
		var meta: Vector3 = juego.objetivo_actual()
		var jefes: Array = juego.vivas().filter(func(c): return c.datos.get("jefe", false))
		if jefes.size():
			meta = jefes[0].global_position
		# si hay algo para juntar cerca, o se quedó sin balas, va a buscarlo
		var caja: Variant = juego.mundo.objeto_cerca(global_position, 60.0 if not con_municion else 14.0, _inalcanzables)
		if caja != null:
			if caja != _buscada:
				_buscada = caja
				_buscando = 0.0
			_buscando += delta
			if _buscando > 8.0:                   # está detrás de una pared: camina en línea recta y no va a llegar
				_inalcanzables.append(caja)
			meta = caja
		var d: Vector3 = meta - global_position
		d.y = 0
		_mover_auto = d.normalized().rotated(Vector3.UP, _desvio)
		_corre_auto = true
		giro = atan2(_mover_auto.x, _mover_auto.z) + PI
		inclina = -0.1
		_tumbo += delta
		if _tumbo > 1.2:                      # trabada contra algo: rodea
			if global_position.distance_to(_antes) < 1.0:
				# cambia de lado y de ángulo: con un giro fijo podía quedar dando vueltas contra la misma pared
				_desvio = randf_range(0.9, 2.5) * (1.0 if _desvio <= 0.0 else -1.0)
			else:
				_desvio = 0.0
			_antes = global_position
			_tumbo = 0.0
	return tiros
