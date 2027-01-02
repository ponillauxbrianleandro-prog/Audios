extends CharacterBody3D
## Una criatura: ve en un cono, oye tiros, caza en manada (rodea por los costados), ataca con anticipación legible y, si es herbívoro
## infectado, se transforma al ser herido.

enum {REPOSO, ALERTA, CAZA, ATAQUE, DOLOR, MUERTA}

var juego: Node
var especie := ""
var datos: Dictionary
var patrulla := false
var origen := Vector3.ZERO
var vida := 50.0
var estado := REPOSO
var transformada := false
var modelo: Node3D
var anim: AnimationPlayer
var _anim_actual := ""
var _reloj := 0.0
var _destino := Vector3.ZERO
var _golpeado := false
var _lado := 1.0
var _quieta := false
var _col: CollisionShape3D


func _ready() -> void:
	collision_layer = 4
	collision_mask = 1 | 4
	vida = float(datos["vida"])
	_lado = 1.0 if randf() < 0.5 else -1.0
	_col = CollisionShape3D.new()
	var capsula := CapsuleShape3D.new()
	capsula.radius = float(datos["radio"])
	capsula.height = maxf(float(datos["largo"]), capsula.radius * 2.0 + 0.01)
	_col.shape = capsula
	_col.rotation.x = PI / 2
	_col.position.y = maxf(capsula.radius, float(datos["alto"]) * 0.55)
	add_child(_col)
	modelo = load("res://art/%s.glb" % especie).instantiate()
	add_child(modelo)
	anim = modelo.find_child("AnimationPlayer", true, false)
	for n in ["reposo", "caminar", "trotar", "galopar"]:
		if anim and anim.has_animation(n):
			anim.get_animation(n).loop_mode = Animation.LOOP_LINEAR
	_animar("reposo")
	rotation.y = randf() * TAU
	if datos.get("herbivoro", false):
		_ocultar_rareza(true)


func _ocultar_rareza(si: bool) -> void:
	# los tentáculos de un herbívoro infectado todavía no salieron
	for n in modelo.find_children("*", "MeshInstance3D", true, false):
		var m: Mesh = n.mesh
		for i in m.get_surface_count():
			var mat := m.surface_get_material(i)
			if mat and mat.resource_name.begins_with("tentaculos"):
				var copia: StandardMaterial3D = mat.duplicate()
				copia.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA if si else BaseMaterial3D.TRANSPARENCY_DISABLED
				copia.albedo_color.a = 0.0 if si else 1.0
				n.set_surface_override_material(i, copia)


func alto() -> float:
	return float(datos["alto"])


func alerta() -> bool:
	return estado == CAZA or estado == ATAQUE or estado == ALERTA


func punto_debil() -> Vector3:
	return global_position + global_transform.basis.z * float(datos["largo"]) * 0.55 + Vector3(0, alto() * 0.78, 0)


func radio_debil() -> float:
	return maxf(0.22, alto() * 0.22)


func congelar(mirando: Vector3) -> void:
	_quieta = true
	var d := mirando - global_position
	rotation.y = atan2(d.x, d.z)
	_animar("galopar" if randf() < 0.6 else "atacar")
	if anim:
		anim.seek(randf() * 0.4, true)
		anim.pause()


func oir(donde: Vector3, alcance: float) -> void:
	if estado <= ALERTA and global_position.distance_to(donde) < alcance * float(datos.get("oido", 1.0)):
		_destino = donde
		estado = ALERTA
		_reloj = 6.0


func ve() -> bool:
	var j: Node3D = juego.jugadora
	var d := j.global_position - global_position
	var lejos: float = float(datos.get("vista", 16.0))
	if d.length() > lejos:
		return false
	if d.length() > 3.0 and d.normalized().dot(global_transform.basis.z) < 0.25:
		return false
	var q := PhysicsRayQueryParameters3D.create(global_position + Vector3(0, alto() * 0.8, 0), j.global_position + Vector3(0, 1.2, 0), 1)
	return get_world_3d().direct_space_state.intersect_ray(q).is_empty()


func herir(cuanto: float, desde: Vector3, critico: bool) -> void:
	if estado == MUERTA:
		return
	vida -= cuanto
	juego.mundo.chispas(global_position + Vector3(0, alto() * 0.65, 0), Color(0.45, 0.02, 0.02), 26 if critico else 12)
	if vida <= 0:
		estado = MUERTA
		_animar("morir")
		juego.sonido.tocar("muere_" + String(datos["voz"]), global_position)
		collision_layer = 0
		_reloj = 12.0
		juego.criatura_murio(self)
		return
	if datos.get("herbivoro", false) and not transformada:
		_transformar()
	_destino = desde
	if critico or cuanto >= vida * 0.35:
		estado = DOLOR
		_reloj = 0.4
		_animar("herido", true)
	else:
		estado = CAZA
	juego.sonido.tocar("voz_" + String(datos["voz"]), global_position)


func _transformar() -> void:
	transformada = true
	_ocultar_rareza(false)
	vida *= 1.5
	modelo.scale = Vector3.ONE * 1.12
	juego.sonido.tocar("transforma", global_position)
	juego.hud.aviso("El %s se está transformando" % String(datos["nombre"]).to_lower())


func _animar(nombre: String, de_nuevo := false) -> void:
	if anim and anim.has_animation(nombre) and (de_nuevo or _anim_actual != nombre):
		_anim_actual = nombre
		anim.play(nombre, 0.15)


func _physics_process(delta: float) -> void:
	if _quieta:
		return
	velocity.y = velocity.y - 20.0 * delta if not is_on_floor() else -0.5
	var plano := Vector3.ZERO
	var rapidez := 0.0
	var j: Node3D = juego.jugadora
	var hacia := j.global_position - global_position
	hacia.y = 0
	var dist := hacia.length()
	var agresiva: bool = transformada or not datos.get("herbivoro", false)
	if juego.terminado != "" or juego.en_dialogo:
		_animar("reposo")
	else:
		match estado:
			REPOSO:
				if patrulla:
					var a: float = juego.tiempo * 0.18 + origen.x
					plano = (origen + Vector3(cos(a), 0, sin(a)) * 5.0) - global_position
					rapidez = float(datos["paso"])
				if agresiva and ve():
					estado = CAZA
					juego.sonido.tocar("voz_" + String(datos["voz"]), global_position)
					juego.avisar_ruido(global_position, 14.0)        # el aullido llama a la manada
			ALERTA:
				_reloj -= delta
				plano = _destino - global_position
				rapidez = float(datos["paso"]) * 1.6
				if agresiva and ve():
					estado = CAZA
				elif _reloj <= 0 or plano.length() < 1.5:
					estado = REPOSO
					origen = global_position
			CAZA:
				var flanco := 0.0
				if dist > 4.0 and datos.get("manada", false):
					flanco = _lado * clampf((dist - 4.0) / 8.0, 0.0, 1.0) * 0.75
				plano = hacia.rotated(Vector3.UP, flanco)
				rapidez = float(datos["correr"])
				if not agresiva:
					plano = -hacia
				var alcance: float = float(datos["alcance"])
				if agresiva and dist < alcance:
					estado = ATAQUE
					_reloj = float(datos["ritmo"])
					_golpeado = false
					_animar("atacar", true)
			ATAQUE:
				_reloj -= delta
				var paso_ := float(datos["ritmo"]) - _reloj
				rapidez = float(datos["correr"]) * 0.7 if paso_ > 0.25 and paso_ < 0.45 else 0.0
				plano = hacia
				if not _golpeado and paso_ > 0.42:
					_golpeado = true
					if dist < float(datos["alcance"]) + 0.5:
						j.recibir(float(datos["danio"]), global_position)
				if _reloj <= 0:
					estado = CAZA
			DOLOR:
				_reloj -= delta
				if _reloj <= 0:
					estado = CAZA if agresiva else ALERTA
			MUERTA:
				_reloj -= delta
				if _reloj <= 0:
					queue_free()
	plano.y = 0
	if plano.length() > 0.2 and estado != MUERTA and estado != DOLOR:
		var dir := plano.normalized()
		for otra in juego.vivas():                              # no se amontonan
			if otra != self:
				var s: Vector3 = global_position - otra.global_position
				if s.length() < 1.4:
					dir += s.normalized() * 0.6
		dir = dir.normalized()
		rotation.y = lerp_angle(rotation.y, atan2(dir.x, dir.z), minf(1.0, delta * 8.0))
		velocity.x = dir.x * rapidez
		velocity.z = dir.z * rapidez
		if estado != ATAQUE:
			_animar("galopar" if rapidez > 3.8 else ("trotar" if rapidez > 1.8 else ("caminar" if rapidez > 0.1 else "reposo")))
		if is_on_wall():
			velocity += Vector3(-dir.z, 0, dir.x) * _lado * rapidez
	else:
		velocity.x = 0
		velocity.z = 0
		if estado == REPOSO or estado == ALERTA:
			_animar("reposo")
	move_and_slide()
	var suelo: float = juego.mundo.altura(global_position.x, global_position.z)
	if global_position.y < suelo - 0.4:
		global_position.y = suelo + 0.1
