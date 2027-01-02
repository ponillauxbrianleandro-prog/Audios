extends Node3D
## Armas ficticias, armadas por piezas como un juguete: cuerpo, boca, carga, empuñadura y mecanismo a la vista que se mueve al tirar y al recargar.
## «clavera» lanza clavos con aire de una bomba; «torno» es un arpón de resorte que se tensa a manivela; «chispa» descarga un condensador en cadena.

var datos: Dictionary
var juego: Node
var en_cargador := 0
var reserva := 0
var nivel := 0
var _listo := 0.0
var _recarga := 0.0
var _patada := 0.0
var _mecanismo: Node3D
var _boca: Marker3D
var _modulos: Array = []
var _brillo: OmniLight3D


func _ready() -> void:
	en_cargador = int(datos["cargador"])
	reserva = int(datos["reserva"])
	_armar()


func _mat(color: Color, metal := 0.0, rugoso := 0.6, emision := Color.BLACK) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.metallic = metal
	m.roughness = rugoso
	if emision != Color.BLACK:
		m.emission_enabled = true
		m.emission = emision
		m.emission_energy_multiplier = 2.5
	return m


func _pieza(malla: Mesh, mat: Material, en: Vector3, padre: Node3D = null, giro := Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = malla
	mi.material_override = mat
	mi.position = en
	mi.rotation = giro
	(padre if padre else self).add_child(mi)
	return mi


func _caja(t: Vector3) -> BoxMesh:
	var b := BoxMesh.new()
	b.size = t
	return b


func _cil(r: float, largo: float, r2 := -1.0) -> CylinderMesh:
	var c := CylinderMesh.new()
	c.bottom_radius = r
	c.top_radius = r if r2 < 0 else r2
	c.height = largo
	c.radial_segments = 16
	return c


func _armar() -> void:
	var color := Color(datos["color"])
	var cuerpo := _mat(color, 0.35, 0.5)
	var acero := _mat(Color(0.42, 0.44, 0.47), 0.9, 0.32)
	var cuero := _mat(Color(0.23, 0.14, 0.09), 0.0, 0.8)
	var laton := _mat(Color(0.72, 0.55, 0.25), 0.9, 0.38)
	var adelante := Vector3(PI / 2, 0, 0)
	_mecanismo = Node3D.new()
	add_child(_mecanismo)
	_boca = Marker3D.new()
	add_child(_boca)
	_pieza(_caja(Vector3(0.035, 0.10, 0.045)), cuero, Vector3(0, -0.055, -0.01), null, Vector3(0.28, 0, 0))
	_pieza(_caja(Vector3(0.008, 0.035, 0.06)), acero, Vector3(0, -0.03, 0.045))
	match String(datos["id"]):
		"clavera":
			_pieza(_caja(Vector3(0.05, 0.06, 0.20)), cuerpo, Vector3(0, 0.01, 0.06))
			_pieza(_cil(0.016, 0.16), acero, Vector3(0, 0.022, 0.23), null, adelante)
			_pieza(_cil(0.022, 0.03), laton, Vector3(0, 0.022, 0.30), null, adelante)
			_pieza(_cil(0.020, 0.15), laton, Vector3(0, -0.028, 0.14), null, adelante)        # depósito de aire
			_pieza(_caja(Vector3(0.028, 0.09, 0.035)), cuerpo, Vector3(0, -0.075, 0.10))        # peine de clavos
			_pieza(_cil(0.012, 0.10), acero, Vector3(0, 0, 0), _mecanismo, adelante)            # émbolo de la bomba
			_pieza(_caja(Vector3(0.05, 0.014, 0.03)), cuero, Vector3(0, 0, -0.055), _mecanismo)
			_mecanismo.position = Vector3(0, 0.05, -0.02)
			_boca.position = Vector3(0, 0.022, 0.32)
		"torno":
			_pieza(_caja(Vector3(0.06, 0.07, 0.34)), cuerpo, Vector3(0, 0.005, 0.10))
			_pieza(_caja(Vector3(0.016, 0.014, 0.46)), acero, Vector3(0, 0.048, 0.18))          # riel
			_pieza(_cil(0.008, 0.52), acero, Vector3(0, 0.065, 0.22), null, adelante)           # arpón
			_pieza(_cil(0.020, 0.06, 0.001), acero, Vector3(0, 0.065, 0.51), null, adelante)
			for s in [-1.0, 1.0]:
				_pieza(_caja(Vector3(0.22, 0.014, 0.025)), laton, Vector3(s * 0.11, 0.035, 0.31), null, Vector3(0, s * 0.42, 0))
			_pieza(_cil(0.05, 0.022), laton, Vector3(0, 0, 0), _mecanismo, Vector3(0, 0, PI / 2))   # tambor de la manivela
			_pieza(_caja(Vector3(0.012, 0.085, 0.012)), acero, Vector3(0.022, 0.035, 0), _mecanismo)
			_pieza(_cil(0.012, 0.05), cuero, Vector3(0.045, 0.075, 0), _mecanismo, Vector3(0, 0, PI / 2))
			_mecanismo.position = Vector3(0.045, 0.0, 0.02)
			_boca.position = Vector3(0, 0.065, 0.54)
		_:
			_pieza(_caja(Vector3(0.065, 0.075, 0.18)), cuerpo, Vector3(0, 0.01, 0.06))
			for i in 4:
				_pieza(_cil(0.042 - i * 0.003, 0.012), laton, Vector3(0, 0.015, 0.17 + i * 0.028), null, adelante)   # bobina
			for s in [-1.0, 1.0]:
				_pieza(_cil(0.006, 0.11), acero, Vector3(s * 0.028, 0.015, 0.30), null, adelante)
			var vidrio := _mat(Color(0.5, 0.85, 1.0, 0.7), 0.0, 0.1, Color(0.25, 0.65, 1.0))
			vidrio.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			_pieza(_cil(0.026, 0.09), vidrio, Vector3(0, 0, 0), _mecanismo, adelante)          # ampolla del condensador
			_mecanismo.position = Vector3(0, 0.072, 0.07)
			_boca.position = Vector3(0, 0.015, 0.37)
	_brillo = OmniLight3D.new()
	_brillo.light_color = Color(datos.get("destello", "#ffd9a0"))
	_brillo.light_energy = 0.0
	_brillo.omni_range = 5.0
	_boca.add_child(_brillo)
	# piezas de mejora: aparecen en el arma al mejorarla
	_modulos = [
		_pieza(_cil(0.018, 0.09), acero, Vector3(0, 0.085, 0.07), null, adelante),       # mira de tubo
		_pieza(_caja(Vector3(0.03, 0.05, 0.08)), laton, Vector3(-0.047, 0.0, 0.08)),     # cargador extra
		_pieza(_cil(0.027, 0.06), cuero, Vector3(0, 0.02, 0.0) + _boca.position - Vector3(0, 0.02, 0.05), null, adelante)]
	for m in _modulos:
		m.visible = false


func mejorar() -> bool:
	if nivel >= _modulos.size():
		return false
	_modulos[nivel].visible = true
	nivel += 1
	return true


func capacidad() -> int:
	return int(ceil(float(datos["cargador"]) * (1.5 if nivel >= 2 else 1.0)))


func danio() -> float:
	return float(datos["danio"]) * (1.25 if nivel >= 3 else 1.0)


func reponer() -> void:
	en_cargador = capacidad()
	reserva = maxi(reserva, int(datos["reserva"]))


func estado() -> Dictionary:
	return {"en_cargador": en_cargador, "reserva": reserva, "nivel": nivel}


func restaurar(d: Dictionary) -> void:
	while nivel < int(d.get("nivel", 0)) and mejorar():
		pass
	en_cargador = int(d.get("en_cargador", en_cargador))
	reserva = int(d.get("reserva", reserva))


func recargar() -> void:
	if _recarga > 0.0 or reserva <= 0 or en_cargador >= capacidad():
		return
	_recarga = float(datos["recarga"])
	juego.sonido.tocar("recarga_" + String(datos["id"]), global_position)


func disparar(desde: Vector3, hacia: Vector3, dispersion: float) -> bool:
	if juego.tiempo < _listo or _recarga > 0.0:
		return false
	if en_cargador <= 0:
		_listo = juego.tiempo + 0.35
		juego.sonido.tocar("vacio", global_position)
		recargar()
		return false
	en_cargador -= 1
	_listo = juego.tiempo + float(datos["cadencia"])
	_patada = 1.0
	_brillo.light_energy = 3.0
	juego.sonido.tocar("tiro_" + String(datos["id"]), desde)
	juego.avisar_ruido(desde, float(datos["ruido"]))
	var dir := desde.direction_to(hacia)
	dir = (dir + Vector3(randf_range(-1, 1), randf_range(-1, 1), randf_range(-1, 1)) * dispersion).normalized()
	var espacio := get_world_3d().direct_space_state
	var q := PhysicsRayQueryParameters3D.create(desde, desde + dir * float(datos["alcance"]), 1 | 4)
	var hit := espacio.intersect_ray(q)
	var fin: Vector3 = hit.position if hit else desde + dir * float(datos["alcance"])
	if hit and hit.collider.has_method("herir"):
		var critico: bool = hit.position.distance_to(hit.collider.punto_debil()) < hit.collider.radio_debil()
		hit.collider.herir(danio() * (2.0 if critico else 1.0), desde, critico)
		if datos.has("cadena"):
			var golpeadas: Array = [hit.collider]
			var origen: Vector3 = hit.position
			for c in juego.vivas():
				if golpeadas.size() > int(datos["cadena"]):
					break
				if c not in golpeadas and c.global_position.distance_to(origen) < 4.5:
					c.herir(danio() * 0.6, origen, false)
					golpeadas.append(c)
					juego.mundo.trazo(origen, c.global_position + Vector3(0, c.alto() * 0.5, 0), Color(datos.get("destello", "#88ccff")), 0.02)
	juego.mundo.trazo(_boca.global_position, fin, Color(datos.get("destello", "#ffd9a0")), 0.006 if String(datos["id"]) != "torno" else 0.012)
	if hit and not hit.collider.has_method("herir"):
		juego.mundo.chispas(fin, Color(0.7, 0.6, 0.45))
	return true


func animar(delta: float, mano: Node3D) -> void:
	# el arma mira hacia donde mira el cuerpo, no hacia donde quede el hueso de la mano
	var modelo: Node3D = juego.jugadora.modelo
	global_transform = Transform3D(modelo.global_transform.basis, mano.global_position)
	if juego.jugadora.apuntando:
		global_transform.basis = juego.jugadora.camara.global_transform.basis.rotated(Vector3.UP, PI)
		global_transform.basis = Basis(global_transform.basis.x, global_transform.basis.y, global_transform.basis.z)
	_brillo.light_energy = move_toward(_brillo.light_energy, 0.0, delta * 25.0)
	_patada = move_toward(_patada, 0.0, delta * 5.0)
	if _recarga > 0.0:
		_recarga -= delta
		if _recarga <= 0.0:
			var n := mini(capacidad() - en_cargador, reserva)
			en_cargador += n
			reserva -= n
	var gira := _recarga > 0.0
	match String(datos["id"]):
		"clavera":
			_mecanismo.position.z = -0.02 - (0.05 * absf(sin(_recarga * 11.0)) if gira else 0.05 * _patada)
		"torno":
			_mecanismo.rotation.x += delta * (14.0 if gira else 0.0) - _patada * delta * 25.0
		_:
			var k := 1.0 if en_cargador > 0 else 0.15
			_mecanismo.scale = Vector3.ONE * (1.0 + 0.08 * sin(juego.tiempo * 18.0) * k)
	position += -transform.basis.z * 0.03 * _patada
