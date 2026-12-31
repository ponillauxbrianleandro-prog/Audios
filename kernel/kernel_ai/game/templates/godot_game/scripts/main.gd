extends Node
## Raíz del juego: menú ⇄ nivel, interfaz, controles táctiles y los modos de línea de comandos para pruebas y capturas:
##   --selftest [--levels=1,2] [--touch]      el robot juega los niveles con la física real y se imprime un informe (KGAME_SELFTEST {json}); salida 0/1
##   --shot=RUTA.png [--level=N] [--run=S]    guarda una captura tras S segundos de juego del robot (o del menú con --menu) y sale
##                                            (3D: --aerial=METROS para una vista desde arriba)
##   --panel=pause|won|lost                    (con --shot) muestra ese panel de la interfaz
##   --autoplay [--level=N]                   el robot juega a la vista (para grabar con Movie Maker)
##   --probe=RUTA.png                         (3D) calibración de color y luz: imprime KGAME_PROBE {json} con lo que sale en pantalla frente a la paleta
##   --unittest                               pruebas unitarias (KGAME_UNITTEST {json}); salida 0/1
##   --fresh   no lee el guardado real · --touch   fuerza los controles táctiles · --lang=es|en

var level: Node = null
var menu: Node = null
var hud: CanvasLayer = null
var touch: CanvasLayer = null
var current := 1
var shot_path := ""
var shot_after := 30
var frames := 0


func _start_tool(path: String) -> void:
	## Herramientas de prueba (--unittest, --selftest, --probe). Si el script no compila se sale en el acto con un error claro: sin esto el proceso quedaba colgado hasta el tiempo límite.
	var sc: GDScript = load(path)
	if sc == null or not sc.can_instantiate():
		printerr("KGAME_FATAL no compila: ", path)
		get_tree().quit(3)
		return
	var node: Node = sc.new()
	if "main" in node:
		node.set("main", self)
	add_child(node)


func _ready() -> void:
	if Game.has_arg("unittest"):
		_start_tool("res://scripts/unit_tests.gd")
		return
	if Game.has_arg("probe") and str(Game.cfg.get("mode", "")) == "explore3d":
		_start_tool("res://scripts/p3d/probe.gd")
		return
	touch = load("res://scripts/touch.gd").new()
	add_child(touch)
	if Game.has_arg("selftest"):
		_start_tool("res://scripts/selftest.gd")
		return
	if Game.has_arg("mechtest"):
		_start_tool("res://scripts/mechtest.gd")
		return
	if Game.has_arg("shot"):
		shot_path = Game.arg("shot")
		shot_after = int(float(Game.arg("run", "1.0")) * 60.0) + 8
		if str(Game.cfg.get("mode", "platformer2d")) == "explore3d" and shot_after > 40:
			RenderingServer.render_loop_enabled = false            # el 3D por software es lento: mientras el robot avanza no se dibuja nada y se enciende justo antes de la captura
	if Game.has_arg("menu") or (not Game.has_arg("level") and not Game.has_arg("autoplay")):
		show_menu()
		return
	start_level(int(Game.arg("level", "1")), "bot" if (Game.has_arg("autoplay") or Game.has_arg("shot")) else "")


func _process(_delta: float) -> void:
	if shot_path != "":
		frames += 1
		if frames == shot_after - 5:
			RenderingServer.render_loop_enabled = true
		if frames == shot_after - 3 and hud != null and Game.has_arg("panel"):        # --panel=pause|won|lost: captura de los paneles de la interfaz
			match Game.arg("panel"):
				"pause":
					hud.show_pause(true)
				"won":
					hud.show_result({"won": true, "stars": 2, "motes": 51, "motes_total": 62, "gems": 1, "gems_total": 1, "time": 41.0, "score": 1390, "record": true}, true)
				"lost":
					hud.show_result({"won": false, "reason": "dead", "stars": 0, "motes": 12, "motes_total": 62, "gems": 0, "gems_total": 1, "time": 20.0, "score": 190}, true)
		if frames == shot_after:
			var img := get_viewport().get_texture().get_image()
			img.save_png(shot_path)
			print("SHOT_SAVED ", shot_path, " ", img.get_size())
			get_tree().quit()


func _clear() -> void:
	get_tree().paused = false
	for a in ["move_left", "move_right", "move_up", "move_down", "jump"]:
		Input.action_release(a)
	for n in [level, hud, menu]:
		if n != null and is_instance_valid(n):
			n.queue_free()
	level = null
	hud = null
	menu = null


func show_menu() -> void:
	_clear()
	menu = load("res://scripts/menu.gd").new()
	menu.play_level.connect(func(i: int) -> void: start_level(i))
	menu.quit_game.connect(func() -> void: get_tree().quit())
	add_child(menu)
	Sfx.play_music()
	print("KGAME_READY menu")          # una línea en la consola: las pruebas del navegador (exportación web) esperan esto para saber que el juego arrancó


func start_level(i: int, policy: String = "", with_hud: bool = true) -> Node:
	_clear()
	current = i
	var is2d: bool = Game.cfg.get("mode", "platformer2d") == "platformer2d"
	level = load("res://scripts/p2d/level.gd" if is2d else "res://scripts/p3d/level.gd").new()
	level.setup(i, policy)
	add_child(level)
	print("KGAME_LEVEL ", i)             # una línea en la consola: las pruebas del navegador esperan esto para saber que el nivel arrancó
	if with_hud:
		hud = load("res://scripts/hud.gd").new()
		add_child(hud)
		level.stats_changed.connect(hud.update_stats)
		level.toast.connect(hud.toast)
		level.paused_changed.connect(hud.show_pause)
		level.finished.connect(_on_finished)
		hud.resume_pressed.connect(func() -> void: level.set_paused(false))
		hud.restart_pressed.connect(func() -> void: start_level(current, policy))
		hud.menu_pressed.connect(show_menu)
		hud.next_pressed.connect(func() -> void: start_level(current + 1))
	return level


func _on_finished(res: Dictionary) -> void:
	if res.won:
		res["record"] = Game.record_result(int(res.level), int(res.score), int(res.stars))
	if Game.has_arg("shot") or Game.has_arg("autoplay"):
		return
	hud.show_result(res, current < int(Game.cfg.get("levels", 1)))
