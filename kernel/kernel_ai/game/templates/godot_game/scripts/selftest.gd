extends Node
## Autoprueba: un robot juega cada nivel con la física REAL del motor, apretando las mismas acciones que una persona.
## Incluye controles negativos (el robot quieto y el robot que no salta NO deben terminar el nivel: una prueba que no puede fallar no prueba nada),
## un recorrido por la interfaz (menú, opciones, pausa, resultado) y una prueba de los controles táctiles con eventos de pantalla sintéticos.

var main: Node
var report := {"schema": 1, "mode": "", "levels": [], "controls": {}, "ui": {}, "touch": {}, "errors": []}


func _ready() -> void:
	call_deferred("_run")


func _play(i: int, policy: String, max_t: float) -> Dictionary:
	var lv: Node = main.start_level(i, policy, false)
	var box := {}                                  # (las lambdas de GDScript capturan por valor: se escribe en un Dictionary, que es una referencia)
	lv.finished.connect(func(r: Dictionary) -> void: box["r"] = r)
	while not box.has("r") and lv.t < max_t:
		await get_tree().physics_frame
	if not box.has("r"):
		var r: Dictionary = lv._result(false, "timeout", lv.t, 0)
		r["timeout"] = true
		return r
	return box["r"]


func _slim(r: Dictionary) -> Dictionary:
	var keys := ["level", "won", "reason", "hits", "hearts", "motes", "motes_total", "gems", "gems_total", "stomps", "stars", "score", "t", "x"]
	var o := {}
	for k in keys:
		if r.has(k):
			o[k] = snappedf(float(r[k]), 0.01) if r[k] is float else r[k]
	return o


func _run() -> void:
	report["mode"] = str(Game.cfg.get("mode", ""))
	var n := int(Game.cfg.get("levels", 1))
	var which: Array = []
	if Game.has_arg("levels"):
		for s in Game.arg("levels").split(","):
			which.append(int(s))
	else:
		for i in range(1, n + 1):
			which.append(i)
	var all_ok := true
	for i in which:
		var lim := float(Game.read_json("res://data/level_%d.json" % i).get("time_limit", 120)) * 1.4
		var r: Dictionary = await _play(i, "bot", lim)
		report["levels"].append(_slim(r))
		if not r.won:
			all_ok = false
	# controles negativos sobre el primer nivel
	var first: int = which[0]
	var idle: Dictionary = await _play(first, "idle", 8.0)
	var nj: Dictionary = await _play(first, "no_jump", float(Game.read_json("res://data/level_%d.json" % first).get("time_limit", 120)))
	report["controls"] = {"idle": _slim(idle), "no_jump": _slim(nj)}
	var controls_ok: bool = (not idle.won) and (not nj.won)
	# interfaz
	report["ui"] = await _ui_smoke()
	# táctil
	report["touch"] = await _touch_test()
	var ui_ok: bool = bool(report["ui"].get("ok", false)) and bool(report["touch"].get("ok", false))
	report["ok"] = all_ok and controls_ok and ui_ok
	report["summary"] = {"levels_won": which.size() - report["levels"].filter(func(x: Dictionary) -> bool: return not x.get("won", false)).size(), "levels": which.size(),
		"controls_ok": controls_ok, "ui_ok": ui_ok}
	print("KGAME_SELFTEST ", JSON.stringify(report))
	get_tree().quit(0 if report["ok"] else 1)


func _ui_smoke() -> Dictionary:
	var out := {"ok": true, "steps": []}
	main.show_menu()
	await get_tree().process_frame
	var m: Node = main.menu
	for step in ["_levels_page", "_options_page", "_main_page"]:
		m.call(step)
		await get_tree().process_frame
		out["steps"].append(step)
	var lv: Node = main.start_level(1, "", true)
	await get_tree().process_frame
	var h: CanvasLayer = main.hud
	h.show_pause(true)
	h.toast("prueba")
	h.show_result({"won": true, "stars": 2, "motes": 3, "motes_total": 4, "gems": 1, "gems_total": 1, "time": 12.0, "score": 345, "record": true}, true)
	h.show_result({"won": false, "reason": "time", "stars": 0, "motes": 0, "motes_total": 4, "gems": 0, "gems_total": 1, "time": 99.0, "score": 0}, false)
	await get_tree().process_frame
	out["steps"].append("hud")
	if lv == null or h == null:
		out["ok"] = false
	main.show_menu()
	await get_tree().process_frame
	return out


func _touch_test() -> Dictionary:
	## Con --touch se muestran los botones; se simula un dedo sobre cada uno y se comprueba que la acción se activa y se suelta.
	var out := {"ok": true, "tested": [], "skipped": ""}
	var tl: CanvasLayer = main.touch
	if not tl.visible:
		out["skipped"] = "los controles táctiles están ocultos en esta plataforma; se prueban con --touch"
		return out
	main.show_menu()
	await get_tree().process_frame
	await get_tree().process_frame
	var idx := 0
	for action in tl.buttons.keys():
		var b: TouchScreenButton = tl.buttons[action]
		var canvas_pos: Vector2 = b.global_position + Vector2(72, 72)
		var pos: Vector2 = get_window().get_final_transform() * canvas_pos        # de coordenadas del lienzo a las de la ventana (que es lo que llega en un evento real)
		var press := InputEventScreenTouch.new()
		press.index = idx
		press.position = pos
		press.pressed = true
		Input.parse_input_event(press)
		await get_tree().process_frame
		await get_tree().process_frame
		var on := Input.is_action_pressed(action)
		var rel := InputEventScreenTouch.new()
		rel.index = idx
		rel.position = pos
		rel.pressed = false
		Input.parse_input_event(rel)
		await get_tree().process_frame
		await get_tree().process_frame
		var off := not Input.is_action_pressed(action)
		out["tested"].append({"action": action, "pressed": on, "released": off, "button_pressed": bool(b.is_pressed()), "pos": [snappedf(pos.x, 0.1), snappedf(pos.y, 0.1)], "visible": b.is_visible_in_tree()})
		if not (on and off):
			out["ok"] = false
	# control negativo: un toque lejos de todos los botones NO debe activar ninguna acción
	var far := InputEventScreenTouch.new()
	far.index = 9
	far.position = get_window().get_final_transform() * Vector2(640, 90)
	far.pressed = true
	Input.parse_input_event(far)
	await get_tree().process_frame
	await get_tree().process_frame
	var stray := false
	for action in tl.buttons.keys():
		stray = stray or Input.is_action_pressed(action)
	var far_rel := InputEventScreenTouch.new()
	far_rel.index = 9
	far_rel.position = far.position
	far_rel.pressed = false
	Input.parse_input_event(far_rel)
	await get_tree().process_frame
	out["miss_activates_nothing"] = not stray
	if stray:
		out["ok"] = false
	return out
