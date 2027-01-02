extends Node3D
## La Raíz: estado de la partida, capítulos (días), director de tensión, guardado y el robot que la prueba.

const Mundo := preload("res://scripts/mundo.gd")
const Jugadora := preload("res://scripts/jugadora.gd")
const Criatura := preload("res://scripts/criatura.gd")
const Hud := preload("res://scripts/hud.gd")
const Sonido := preload("res://scripts/sonido.gd")

var historia: Dictionary = {}
var especies: Dictionary = {}
var mundo: Node3D
var jugadora: CharacterBody3D
var hud: CanvasLayer
var sonido: Node
var criaturas: Array = []
var capitulo := 0
var objetivos_hechos := 0
var muertes := 0
var tiempo := 0.0
var tension := 0.0
var en_dialogo := false
var terminado := ""                      # "" | "victoria" | "derrota"
var robot := false
var sin_municion := false
var captura := ""
var clip := 0.0                          # segundos de partida jugada sola, para grabar (--write-movie)
var ruta_guardado := "user://partida.json"


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	robot = args.has("--robot")
	sin_municion = args.has("--sin-municion")
	for a in args:
		if a.begins_with("--captura="):
			captura = a.substr(10)
		if a.begins_with("--clip="):
			clip = float(a.substr(7))
		if a.begins_with("--guardado="):
			ruta_guardado = a.substr(11)
	historia = JSON.parse_string(FileAccess.get_file_as_string("res://datos/historia.json"))
	especies = JSON.parse_string(FileAccess.get_file_as_string("res://datos/especies.json"))
	sonido = Sonido.new()
	add_child(sonido)
	mundo = Mundo.new()
	mundo.juego = self
	add_child(mundo)
	jugadora = Jugadora.new()
	jugadora.juego = self
	add_child(jugadora)
	hud = Hud.new()
	hud.juego = self
	add_child(hud)
	var guardada := {} if robot or captura != "" or clip > 0.0 else cargar()
	empezar_capitulo(int(guardada.get("capitulo", 0)))
	if not guardada.is_empty():
		jugadora.restaurar(guardada.get("jugadora", {}))
	if captura != "":
		_capturar.call_deferred()
	elif robot:
		_robot.call_deferred()
	elif clip > 0.0:
		_grabar.call_deferred()


func datos_capitulo() -> Dictionary:
	return historia["capitulos"][capitulo]


func empezar_capitulo(n: int) -> void:
	capitulo = clampi(n, 0, historia["capitulos"].size() - 1)
	objetivos_hechos = 0
	for c in criaturas:
		if is_instance_valid(c):
			c.queue_free()
	criaturas.clear()
	var d := datos_capitulo()
	mundo.preparar(d)
	jugadora.ubicar(mundo.punto(d["inicio"]))
	for g in d["enemigos"]:
		var centro: Vector3 = mundo.punto(g["en"])
		for i in int(g["cuantos"]):
			var a := TAU * i / maxf(1.0, g["cuantos"])
			nueva_criatura(g["especie"], centro + Vector3(cos(a), 0, sin(a)) * (2.0 if int(g["cuantos"]) > 1 else 0.0), g.get("ronda", false))
	hud.capitulo(d)
	if not robot and captura == "" and clip <= 0.0:
		dialogo(d["entrada"])


func nueva_criatura(especie: String, en: Vector3, ronda := false) -> Node:
	var c := Criatura.new()
	c.juego = self
	c.especie = especie
	c.datos = especies[especie]
	c.patrulla = ronda
	add_child(c)
	c.global_position = Vector3(en.x, mundo.altura(en.x, en.z) + 0.1, en.z)
	c.origen = c.global_position
	criaturas.append(c)
	return c


func vivas() -> Array:
	return criaturas.filter(func(c): return is_instance_valid(c) and c.vida > 0)


func criatura_murio(c: Node) -> void:
	muertes += 1
	mundo.soltar(c.global_position, "chatarra" if muertes % 2 == 0 else "municion")
	if c.datos.get("jefe", false):
		sonido.tocar("victoria", c.global_position)


func avisar_ruido(donde: Vector3, alcance: float) -> void:
	for c in vivas():
		c.oir(donde, alcance)


func objetivo_actual() -> Vector3:
	return mundo.punto(datos_capitulo()["meta"])


func meta_abierta() -> bool:
	if datos_capitulo().get("matar_jefe", false):
		return vivas().filter(func(c): return c.datos.get("jefe", false)).is_empty()
	return true


func _process(delta: float) -> void:
	if terminado != "" or jugadora == null:
		return
	tiempo += delta
	# director de tensión: sube con enemigos cerca y daño reciente, baja en calma; manda la música
	var cerca := 0.0
	for c in vivas():
		cerca += clampf(1.0 - c.global_position.distance_to(jugadora.global_position) / 22.0, 0.0, 1.0) * (2.0 if c.alerta() else 0.4)
	tension = move_toward(tension, clampf(cerca * 0.4, 0.0, 1.0), delta * 0.35)
	sonido.musica(tension)
	if jugadora.vida <= 0:
		terminado = "derrota"
		hud.final_("Lena cayó. El valle no perdona.")
		return
	if meta_abierta() and jugadora.global_position.distance_to(objetivo_actual()) < 3.2:
		completar_capitulo()


func completar_capitulo() -> void:
	objetivos_hechos += 1
	if capitulo + 1 >= historia["capitulos"].size():
		terminado = "victoria"
		hud.final_(historia["final"])
		return
	var n := capitulo + 1
	jugadora.refugio()
	if sin_municion:
		jugadora.vaciar()
	empezar_capitulo(n)
	guardar()


func dialogo(lineas: Array) -> void:
	en_dialogo = true
	hud.dialogo(lineas, func(): en_dialogo = false)


# ------------------------------------------------------------------ guardado
func guardar() -> bool:
	var f := FileAccess.open(ruta_guardado, FileAccess.WRITE)
	if f == null:
		return false
	f.store_string(JSON.stringify({"version": 1, "capitulo": capitulo, "jugadora": jugadora.estado()}))
	return true


func cargar() -> Dictionary:
	if not FileAccess.file_exists(ruta_guardado):
		return {}
	var d = JSON.parse_string(FileAccess.get_file_as_string(ruta_guardado))
	return d if d is Dictionary and int(d.get("version", 0)) == 1 else {}


# ------------------------------------------------------------------ robot: juega la partida entera y dice qué pasó
func _robot() -> void:
	Engine.time_scale = 4.0
	Engine.physics_ticks_per_second = 240
	Engine.max_physics_steps_per_frame = 16
	jugadora.automatica = true
	if sin_municion:
		jugadora.vaciar()
	var disparos := 0
	var danio_recibido := 0.0
	var vida_antes: float = jugadora.vida
	var reloj := 0.0
	var visto := {}
	while terminado == "" and reloj < 420.0:
		await get_tree().physics_frame
		var dt := get_physics_process_delta_time()
		reloj += dt
		visto[capitulo] = true
		if jugadora.vida < vida_antes:
			danio_recibido += vida_antes - jugadora.vida
		vida_antes = jugadora.vida
		disparos += jugadora.conducir(dt)
	var ok_guardado := guardar() and int(cargar().get("capitulo", -1)) == capitulo
	var quedan: Array = vivas().map(func(c): return "%s %d" % [c.especie, c.vida])
	var balas: Array = jugadora.armas.map(func(a): return a.en_cargador + a.reserva)
	var donde := "%d,%d dia %d" % [jugadora.global_position.x, jugadora.global_position.z, capitulo + 1]
	var r := {"donde": donde, "quedan": quedan, "balas": balas, "resultado": terminado if terminado != "" else "sin terminar", "capitulos_vistos": visto.size(), "bajas": muertes, "disparos": disparos,
		"danio_recibido": snappedf(danio_recibido, 0.1), "segundos_de_juego": snappedf(reloj, 0.1), "guardado": ok_guardado, "vida_final": snappedf(jugadora.vida, 0.1)}
	print("ROBOT " + JSON.stringify(r))
	get_tree().quit()


func _capturar() -> void:
	DirAccess.make_dir_recursive_absolute(captura)
	jugadora.automatica = true
	var escenas: Array = historia["capturas"]
	RenderingServer.render_loop_enabled = false               # solo se dibujan los cuadros que se guardan (con --fixed-fps 60)
	for i in escenas.size():
		var e: Dictionary = escenas[i]
		terminado = ""
		jugadora.vida = 100.0
		hud.limpiar()
		empezar_capitulo(int(e["capitulo"]))
		for c in vivas():
			c.congelar(jugadora.global_position)
		jugadora.ubicar(mundo.punto(e["jugadora"]))
		var enfrente: Vector3 = mundo.punto(e["mira"])
		jugadora.encarar(enfrente)
		var vistas: Array = vivas()
		var primero: Array = e.get("primero", [])                 # a quién muestra la foto
		vistas.sort_custom(func(x, y): return int(x.especie in primero) > int(y.especie in primero))
		for k in mini(vistas.size(), int(e.get("criaturas", 0))):
			var a := jugadora.global_position.direction_to(enfrente)
			var p: Vector3 = jugadora.global_position + a * (4.0 + k * 2.2) + a.cross(Vector3.UP) * (k - 1) * 1.8
			vistas[k].global_position = Vector3(p.x, mundo.altura(p.x, p.z) + 0.05, p.z)
			vistas[k].congelar(jugadora.global_position)
		jugadora.apuntando = bool(e.get("apunta", false))
		jugadora.elegir(int(e.get("arma", 0)))
		for f in 50:
			RenderingServer.render_loop_enabled = f >= 45
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/%02d_%s.png" % [captura, i + 1, e["nombre"]])
		print("CAPTURA " + e["nombre"])
	get_tree().quit()


func _grabar() -> void:
	jugadora.automatica = true
	# arranca a la vista de la jauría: el clip muestra el juego, no la caminata
	jugadora.ubicar(mundo.punto("camino") + Vector3(0, 0, 9))
	jugadora.encarar(mundo.punto("camino"))
	var t := 0.0
	while t < clip and terminado == "":
		await get_tree().physics_frame
		var dt := get_physics_process_delta_time()
		t += dt
		jugadora.conducir(dt)
	get_tree().quit()
