extends Node
## Pruebas unitarias sin pantalla (`--unittest`): todos los scripts compilan, la fórmula de los enemigos coincide con la que calculó Kernel,
## los textos están completos en los dos idiomas, el guardado conserva lo que ya había, y los datos y el arte están completos y cargan.

var main: Node
var results: Array = []


func check(name: String, cond: bool, detail: String = "") -> void:
	results.append({"name": name, "ok": cond, "detail": detail})


func _ready() -> void:
	call_deferred("_run")


func _scripts_in(dir: String, out: Array) -> void:
	var d := DirAccess.open(dir)
	if d == null:
		return
	for f in d.get_files():
		if f.ends_with(".gd"):
			out.append(dir.path_join(f))
	for sub in d.get_directories():
		_scripts_in(dir.path_join(sub), out)


func _run() -> void:
	_scripts_compile()
	_enemy_formula()
	_i18n()
	_save()
	_data()
	_ui()
	_audio()
	await _menu()
	var failed := results.filter(func(r: Dictionary) -> bool: return not r.ok)
	var rep := {"ok": failed.is_empty(), "n": results.size(), "failed": failed}
	print("KGAME_UNITTEST ", JSON.stringify(rep))
	get_tree().quit(0 if failed.is_empty() else 1)


func _scripts_compile() -> void:
	var list: Array = []
	_scripts_in("res://scripts", list)
	var bad: Array = []
	for p in list:
		var s := load(p) as GDScript
		if s == null or not s.can_instantiate():
			bad.append(p)
	check("scripts_compilan", bad.is_empty() and list.size() > 8, "%d scripts; con error: %s" % [list.size(), str(bad)])


func _enemy_formula() -> void:
	var gold := Game.read_json("res://tests/golden.json")
	if gold.has("enemy_pos3"):
		_formulas3d(gold)
		return
	if not gold.has("enemy_pos"):
		return
	var lv: Node = load("res://scripts/p2d/level.gd").new()
	var worst := 0.0
	var n := 0
	for g in gold["enemy_pos"]:
		var p: Vector2 = lv.enemy_pos(g["e"], float(g["t"]))
		worst = maxf(worst, maxf(absf(p.x - float(g["x"])), absf(p.y - float(g["y"]))))
		n += 1
	lv.free()
	check("enemigos_igual_que_kernel", n > 0 and worst < 0.01, "%d posiciones, error máximo %.5f px" % [n, worst])


func _formulas3d(gold: Dictionary) -> void:
	## Las dos fórmulas que el generador y el juego tienen que compartir: la posición de las babosas y la altura del suelo (triángulos de la malla).
	var lv: Node = load("res://scripts/p3d/level.gd").new()
	var terrain = load("res://scripts/p3d/terrain3d.gd")        # por `load` (Variant), no por el nombre de clase: este archivo también se compila en los proyectos 2D, que no tienen Terrain3D
	var worst := 0.0
	var n := 0
	for g in gold["enemy_pos3"]:
		var p: Vector2 = lv.enemy_xz(g["e"], float(g["t"]))
		worst = maxf(worst, maxf(absf(p.x - float(g["x"])), absf(p.y - float(g["z"]))))
		n += 1
	lv.free()
	check("enemigos_igual_que_kernel", n > 0 and worst < 0.01, "%d posiciones, error máximo %.5f m" % [n, worst])
	var worst_h := 0.0
	var nh := 0
	var cache := {}
	for g in gold["height_at"]:
		var li := int(g["level"])
		if not cache.has(li):
			var d := Game.read_json("res://data/level_%d.json" % li)
			cache[li] = [PackedFloat32Array(d["heights"]), int(d["res"]), float(d["cell"])]
		var c: Array = cache[li]
		var y: float = terrain.height_at(c[0], c[1], c[2], float(g["x"]), float(g["z"]))
		worst_h = maxf(worst_h, absf(y - float(g["y"])))
		nh += 1
	check("suelo_igual_que_kernel", nh > 0 and worst_h < 0.005, "%d puntos, error máximo %.5f m" % [nh, worst_h])
	# control negativo: con el triángulo equivocado el resultado cambia (la prueba puede fallar)
	var swapped := 0.0
	for g in gold["height_at"].slice(0, 60):
		var d2 := Game.read_json("res://data/level_%d.json" % int(g["level"]))
		var h2 := PackedFloat32Array(d2["heights"])
		var r2 := int(d2["res"])
		var cl := float(d2["cell"])
		var half := float(r2 - 1) * cl / 2.0
		var fx := (clampf(float(g["x"]), -half, half - 1e-6) + half) / cl
		var fz := (clampf(float(g["z"]), -half, half - 1e-6) + half) / cl
		var i0 := int(fx)
		var j0 := int(fz)
		var u := fx - float(i0)
		var v := fz - float(j0)
		var other := h2[j0 * r2 + i0] + u * (h2[j0 * r2 + i0 + 1] - h2[j0 * r2 + i0]) + v * (h2[(j0 + 1) * r2 + i0] - h2[j0 * r2 + i0])   # siempre el triángulo de arriba
		swapped = maxf(swapped, absf(other - float(g["y"])))
	check("suelo_prueba_puede_fallar", swapped > 0.02, "diferencia con el triángulo equivocado: %.3f m" % swapped)


func _i18n() -> void:
	var es: Dictionary = Game.strings.get("es", {})
	var en: Dictionary = Game.strings.get("en", {})
	var missing: Array = []
	for k in es:
		if not en.has(k):
			missing.append("en:" + k)
	for k in en:
		if not es.has(k):
			missing.append("es:" + k)
	check("textos_es_en_completos", missing.is_empty() and es.size() > 20, str(missing))
	var keep := Game.lang
	Game.lang = "en"
	var a := Game.t("continue", {"n": 3})
	Game.lang = "es"
	var b := Game.t("continue", {"n": 3})
	Game.lang = keep
	check("textos_con_parametros", a.contains("3") and b.contains("3") and not a.contains("{") and a != b, a + " | " + b)
	check("texto_desconocido_devuelve_la_clave", Game.t("__no_existe__") == "__no_existe__")


func _save() -> void:
	var keep: Dictionary = Game.save
	Game.save = Game._default_save()
	var rec := Game.record_result(1, 100, 2)
	var rec2 := Game.record_result(1, 50, 1)
	check("guardado_record", rec and not rec2 and int(Game.save["best"]["1"]) == 100, str(Game.save["best"]))
	check("guardado_estrellas_no_bajan", int(Game.save["stars"]["1"]) == 2, str(Game.save["stars"]))
	check("guardado_desbloquea", int(Game.save["unlocked"]) == mini(2, int(Game.cfg.get("levels", 1))), str(Game.save["unlocked"]))
	check("guardado_version", int(Game.save["schema_version"]) == Game.SAVE_SCHEMA)
	var d := {"a": {"b": 1}, "k": 1}
	Game._merge(d, {"a": {"c": 2}, "z": 3, "k": 9})
	check("guardado_fusion_no_borra", d["a"]["b"] == 1 and d["a"]["c"] == 2 and d["z"] == 3 and d["k"] == 9, str(d))
	Game.save = keep


func _data() -> void:
	var n := int(Game.cfg.get("levels", 0))
	check("hay_niveles", n >= 1, str(n))
	var bad: Array = []
	for i in range(1, n + 1):
		var lv := Game.read_json("res://data/level_%d.json" % i)
		if lv.is_empty():
			bad.append("nivel %d vacío" % i)
			continue
		if Game.cfg.get("mode", "") == "explore3d":
			var res := int(lv["res"])
			if lv["heights"].size() != res * res or int(lv["stats"]["motes"]) != lv["motes"].size() or lv["route"].size() < 8 or float(lv["time_limit"]) <= 0.0 \
					or lv["enemies"].size() != int(lv["stats"]["slimes"]) or lv["checkpoints"].size() != 3:
				bad.append("nivel %d inconsistente" % i)
			var last: Array = lv["route"][lv["route"].size() - 1]
			if Vector2(float(last[0]) - float(lv["goal"]["x"]), float(last[1]) - float(lv["goal"]["z"])).length() > 0.6:
				bad.append("nivel %d: la ruta no termina en la baliza" % i)
		if Game.cfg.get("mode", "") == "platformer2d":
			if lv["ground"].is_empty() or float(lv["goal"]["x"]) >= float(lv["width"]) or float(lv["time_limit"]) <= 0.0 or int(lv["stats"]["motes"]) != lv["motes"].size():
				bad.append("nivel %d inconsistente" % i)
			var xs: Array = lv["marks"].map(func(m: Dictionary) -> float: return float(m["x"]))
			for j in range(1, xs.size()):
				if xs[j] < xs[j - 1]:
					bad.append("nivel %d: marcas desordenadas" % i)
					break
	check("niveles_consistentes", bad.is_empty(), str(bad))
	var missing: Array = []
	for name in Game.art.get("sprites", {}):
		for fr in Game.art["sprites"][name]["frames"].values():
			if not ResourceLoader.exists("res://" + str(fr)):
				missing.append(fr)
	for k in Game.art.get("tiles", {}):
		if not ResourceLoader.exists("res://" + str(Game.art["tiles"][k]["file"])):
			missing.append(Game.art["tiles"][k]["file"])
	for k in Game.art.get("layers", {}):
		if not ResourceLoader.exists("res://" + str(Game.art["layers"][k]["file"])):
			missing.append(Game.art["layers"][k]["file"])
	check("arte_completo", missing.is_empty() and Game.art.get("sprites", {}).has("hero"), str(missing))


func _ui() -> void:
	check("tiempo_formato", Ui.fmt_time(75.0) == "1:15" and Ui.fmt_time(0.2) == "0:01" and Ui.fmt_time(-5.0) == "0:00", Ui.fmt_time(75.0))
	check("tema_ui", Ui.make_theme() != null and Ui.text_color().get_luminance() > 0.5)
	check("paleta_del_estilo", Game.palette.has("gold") and Game.palette.has("dark"))


func _menu() -> void:
	## El teclado tiene que poder usar el menú sin tocar el mouse: la página inicial y cada página a la que se llega dejan el foco en un botón
	## (antes el foco se pedía antes de que existieran los botones y nadie lo tenía hasta el primer clic; en la web eso dejaba el menú inutilizable con teclado).
	var m: Node = load("res://scripts/menu.gd").new()
	main.add_child(m)
	await get_tree().process_frame
	await get_tree().process_frame
	var f1 := get_viewport().gui_get_focus_owner()
	check("menu_foco_inicial", f1 is Button and (f1 as Button).text != "", str(f1))
	m._levels_page()
	await get_tree().process_frame
	await get_tree().process_frame
	var f2 := get_viewport().gui_get_focus_owner()
	check("menu_foco_en_niveles", f2 is Button and f2 != f1 and not (f2 as Button).disabled, str(f2))
	m.queue_free()
	await get_tree().process_frame


func _audio() -> void:
	var names_ok := true
	for n in Sfx.NAMES:
		names_ok = names_ok and Sfx.streams.has(n)
	check("efectos_cargados", names_ok, str(Sfx.streams.keys()))
	var m: AudioStreamWAV = Sfx.music.stream if Sfx.music != null else null
	check("musica_en_bucle", m != null and m.loop_mode == AudioStreamWAV.LOOP_FORWARD and m.loop_end > 22050 * 10, "" if m == null else "loop_end=%d" % m.loop_end)
