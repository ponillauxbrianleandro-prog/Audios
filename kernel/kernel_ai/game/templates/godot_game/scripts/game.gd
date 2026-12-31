extends Node
## Estado global: datos del juego, idioma, ajustes, guardado y argumentos de la línea de comandos.
## Generado por Kernel. Los datos del jugador (user://save.json) llevan `schema_version`: una versión nueva del juego completa lo que falte y nunca borra lo que ya hay.

signal settings_changed

const SAVE_PATH := "user://save.json"
const SAVE_SCHEMA := 1

var cfg: Dictionary = {}
var art: Dictionary = {}
var strings: Dictionary = {}
var palette: Dictionary = {}
var lang := "es"
var save: Dictionary = {}
var args: Dictionary = {}
var touch := false


func _ready() -> void:
	cfg = read_json("res://data/game.json")
	art = read_json("res://data/art.json")
	strings = read_json("res://data/strings.json")
	palette = art.get("palette", {})
	_parse_args()
	_setup_input()
	_load_save()
	lang = str(args.get("lang", save["settings"].get("lang", ""))) if str(args.get("lang", save["settings"].get("lang", ""))) != "" else str(cfg.get("lang", "es"))
	touch = args.has("touch") or DisplayServer.is_touchscreen_available() or OS.has_feature("mobile") or OS.has_feature("web_android") or OS.has_feature("web_ios")
	if str(cfg.get("mode", "")) == "explore3d":                              # sombras del sol: más resolución en PC, la justa en celulares y web
		RenderingServer.directional_shadow_atlas_set_size(2048 if (OS.has_feature("mobile") or OS.has_feature("web")) else 4096, true)
	apply_settings()


static func read_json(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var v = JSON.parse_string(FileAccess.get_file_as_string(path))
	return v if v is Dictionary else {}


func _parse_args() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--"):
			var kv := a.substr(2).split("=", true, 1)
			args[kv[0]] = kv[1] if kv.size() > 1 else true


func has_arg(k: String) -> bool:
	return args.has(k)


func arg(k: String, default = "") -> String:
	return str(args.get(k, default))


# ------------------------------------------------------------------ textos
func t(key: String, params: Dictionary = {}) -> String:
	var table: Dictionary = strings.get(lang, strings.get("es", {}))
	var s: String = str(table.get(key, strings.get("es", {}).get(key, key)))
	return s.format(params) if not params.is_empty() else s


func toggle_language() -> void:
	lang = "en" if lang == "es" else "es"
	save["settings"]["lang"] = lang
	write_save()
	settings_changed.emit()


# ------------------------------------------------------------------ entrada (por código: así el mismo juego sirve para teclado, mando y pantalla táctil)
func _setup_input() -> void:
	var is2d: bool = cfg.get("mode", "platformer2d") == "platformer2d"
	_action("move_left", [KEY_A, KEY_LEFT], [JOY_BUTTON_DPAD_LEFT], [[JOY_AXIS_LEFT_X, -1.0]])
	_action("move_right", [KEY_D, KEY_RIGHT], [JOY_BUTTON_DPAD_RIGHT], [[JOY_AXIS_LEFT_X, 1.0]])
	_action("move_up", [] if is2d else [KEY_W, KEY_UP], [] if is2d else [JOY_BUTTON_DPAD_UP], [] if is2d else [[JOY_AXIS_LEFT_Y, -1.0]])
	_action("move_down", [] if is2d else [KEY_S, KEY_DOWN], [] if is2d else [JOY_BUTTON_DPAD_DOWN], [] if is2d else [[JOY_AXIS_LEFT_Y, 1.0]])
	_action("jump", [KEY_SPACE, KEY_W, KEY_UP, KEY_Z] if is2d else [KEY_SPACE], [JOY_BUTTON_A], [])
	_action("dash", [KEY_SHIFT, KEY_K], [JOY_BUTTON_X], [])
	_action("act", [KEY_J, KEY_E] if is2d else [KEY_J], [JOY_BUTTON_Y], [])
	_action("cam_left", [KEY_Q], [], [[JOY_AXIS_RIGHT_X, -1.0]])
	_action("cam_right", [KEY_E], [], [[JOY_AXIS_RIGHT_X, 1.0]])
	_action("pause", [KEY_ESCAPE, KEY_P], [JOY_BUTTON_START], [])
	_action("accept", [KEY_ENTER, KEY_KP_ENTER], [JOY_BUTTON_A], [])


func _action(action: String, keys: Array, buttons: Array, axes: Array) -> void:
	if not InputMap.has_action(action):
		InputMap.add_action(action, 0.5)
	for k in keys:
		var e := InputEventKey.new()
		e.physical_keycode = k
		InputMap.action_add_event(action, e)
	for b in buttons:
		var e2 := InputEventJoypadButton.new()
		e2.button_index = b
		InputMap.action_add_event(action, e2)
	for a in axes:
		var e3 := InputEventJoypadMotion.new()
		e3.axis = a[0]
		e3.axis_value = a[1]
		InputMap.action_add_event(action, e3)


# ------------------------------------------------------------------ guardado
func _default_save() -> Dictionary:
	return {"schema_version": SAVE_SCHEMA, "unlocked": 1, "best": {}, "stars": {}, "plays": 0,
		"settings": {"music": 0.7, "sfx": 0.9, "lang": "", "fullscreen": false}}


func _load_save() -> void:
	save = _default_save()
	if FileAccess.file_exists(SAVE_PATH):
		var v = JSON.parse_string(FileAccess.get_file_as_string(SAVE_PATH))
		if v is Dictionary:
			var have := int(v.get("schema_version", 0))
			if have > SAVE_SCHEMA:
				push_warning("El guardado es de una versión más nueva del juego: se usa tal cual, sin escribirlo.")
				save = v
				save["__readonly"] = true
			else:
				_merge(save, v)           # completa lo que falte; nunca borra
				save["schema_version"] = SAVE_SCHEMA
	if has_arg("fresh") or has_arg("selftest") or has_arg("unittest"):
		save = _default_save()           # las pruebas no tocan ni leen el guardado real


func _merge(dst: Dictionary, src: Dictionary) -> void:
	for k in src:
		if dst.has(k) and dst[k] is Dictionary and src[k] is Dictionary:
			_merge(dst[k], src[k])
		else:
			dst[k] = src[k]


func write_save() -> void:
	if has_arg("selftest") or has_arg("unittest") or save.get("__readonly", false):
		return
	var tmp := SAVE_PATH + ".tmp"
	var f := FileAccess.open(tmp, FileAccess.WRITE)
	if f == null:
		push_warning("No se pudo guardar: %s" % error_string(FileAccess.get_open_error()))
		return
	f.store_string(JSON.stringify(save, "\t"))
	f.close()
	DirAccess.rename_absolute(ProjectSettings.globalize_path(tmp), ProjectSettings.globalize_path(SAVE_PATH))


func record_result(level: int, score: int, stars: int) -> bool:
	## Guarda el mejor puntaje y desbloquea el nivel siguiente. -> true si es un récord nuevo.
	var k := str(level)
	var record: bool = score > int(save["best"].get(k, 0))
	if record:
		save["best"][k] = score
	save["stars"][k] = maxi(stars, int(save["stars"].get(k, 0)))
	save["unlocked"] = maxi(int(save["unlocked"]), mini(level + 1, int(cfg.get("levels", 1))))
	write_save()
	return record


func apply_settings() -> void:
	var s: Dictionary = save["settings"]
	if not (has_arg("selftest") or has_arg("shot") or has_arg("unittest") or has_arg("probe")):
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN if s.get("fullscreen", false) else DisplayServer.WINDOW_MODE_WINDOWED)
	settings_changed.emit()
