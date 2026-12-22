extends Node2D
## Menú principal. Escena de título: el héroe corre en el lugar mientras pasan colinas y bosque con paralaje; la interfaz va en una capa aparte.

signal play_level(index: int)
signal quit_game

const GROUND_Y := 560.0
var ui: CanvasLayer
var page: Control
var cam: Camera2D
var hero: AnimatedSprite2D
var t := 0.0


func _ready() -> void:
	_scene()
	ui = CanvasLayer.new()
	ui.layer = 5
	add_child(ui)
	_main_page()


func _scene() -> void:
	if Game.cfg.get("mode", "platformer2d") == "explore3d":
		add_child(load("res://scripts/p3d/backdrop.gd").new())
	else:
		_scene2d()
	_vignette()


func _scene2d() -> void:
	var sky_info: Dictionary = Game.art.get("layers", {}).get("sky", {})
	var sky_cl := CanvasLayer.new()
	sky_cl.layer = -30
	add_child(sky_cl)
	if not sky_info.is_empty():
		var sky := TextureRect.new()
		sky.texture = Ui.texture(str(sky_info["file"]))
		sky.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		sky.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		sky.stretch_mode = TextureRect.STRETCH_SCALE
		sky.texture_filter = Ui.filter()
		sky_cl.add_child(sky)
	cam = Camera2D.new()
	cam.position = Vector2(640, GROUND_Y - 200.0)
	add_child(cam)
	cam.make_current()
	load("res://scripts/p2d/band.gd").build_all(self, cam, Vector2(cam.position.x, GROUND_Y - 90.0), Color.WHITE)       # mismas posiciones relativas al suelo que en el juego
	Ui.ground_strip(self, -1000.0, GROUND_Y, 30000.0, 1400.0)
	var info: Dictionary = Ui.sprite_info("hero")
	if not info.is_empty():
		var frames := SpriteFrames.new()
		frames.remove_animation("default")
		frames.add_animation("run")
		frames.set_animation_speed("run", 9.0)
		for k in ["walk", "run", "walk_m", "run_m"]:
			frames.add_frame("run", Ui.texture(str(info["frames"][k])))
		hero = AnimatedSprite2D.new()
		hero.sprite_frames = frames
		hero.centered = false
		var s := float(info["scale"]) * 2.0
		hero.scale = Vector2(s, s)
		hero.offset = Vector2(-float(info["w"]) / 2.0, -float(info["h"]) + 5.0)
		hero.texture_filter = Ui.filter()
		hero.z_index = 3
		add_child(hero)
		hero.play("run")


func _vignette() -> void:
	var vignette := CanvasLayer.new()                  # velo oscuro a la izquierda: el texto se lee sobre cualquier estilo
	vignette.layer = 4
	add_child(vignette)
	var g := Gradient.new()
	g.colors = PackedColorArray([Color(0, 0, 0, 0.55), Color(0, 0, 0, 0.0)])
	g.offsets = PackedFloat32Array([0.0, 1.0])
	var gt := GradientTexture2D.new()
	gt.gradient = g
	gt.fill_from = Vector2(0, 0.5)
	gt.fill_to = Vector2(1, 0.5)
	gt.width = 256
	gt.height = 8
	var v := TextureRect.new()
	v.texture = gt
	v.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	v.anchor_right = 0.62
	v.offset_right = 0
	v.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	v.stretch_mode = TextureRect.STRETCH_SCALE
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vignette.add_child(v)


func _process(delta: float) -> void:
	t += delta
	if cam == null:
		return
	cam.position.x = 640.0 + fmod(t * 70.0, 20000.0)
	if hero != null:
		hero.position = Vector2(cam.position.x + 330.0, GROUND_Y)


func _set_page(p: Control) -> void:
	if page != null:
		page.queue_free()
	page = p
	ui.add_child(p)
	call_deferred("_focus_first")             # recién cuando quien armó la página terminó de agregarle los botones: con el teclado hay que poder usar el menú sin tocar el mouse


func _focus_first() -> void:
	if page == null or not is_instance_valid(page):
		return
	var first := _first_button(page)
	if first != null:
		first.grab_focus()


func _first_button(n: Node) -> Button:
	if n is Button and not (n as Button).disabled:
		return n
	for c in n.get_children():
		var b := _first_button(c)
		if b != null:
			return b
	return null


func _column(title: String = "") -> VBoxContainer:
	var m := MarginContainer.new()
	m.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	m.theme = Ui.make_theme()
	m.add_theme_constant_override("margin_left", 80)
	m.add_theme_constant_override("margin_top", 48)
	m.add_theme_constant_override("margin_right", 40)
	m.add_theme_constant_override("margin_bottom", 36)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 12)
	v.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	v.custom_minimum_size = Vector2(540, 0)
	m.add_child(v)
	if title != "":
		var tl := Ui.label(title, 54, Ui.accent().lightened(0.25))
		tl.add_theme_constant_override("outline_size", 10)
		v.add_child(tl)
	_set_page(m)
	return v


func _main_page() -> void:
	var v := _column(str(Game.cfg.get("title", "")))
	v.add_child(Ui.label(Game.t("subtitle", {"style": str(Game.art.get("style", ""))}), 22, Ui.text_color().darkened(0.1)))
	var gap := Control.new()
	gap.custom_minimum_size = Vector2(0, 22)
	v.add_child(gap)
	var unlocked := int(Game.save["unlocked"])
	var cont := unlocked > 1
	v.add_child(Ui.button(Game.t("continue", {"n": unlocked}) if cont else Game.t("play"), func() -> void: play_level.emit(unlocked if cont else 1)))
	if cont:
		v.add_child(Ui.button(Game.t("new_game"), func() -> void: play_level.emit(1)))
	v.add_child(Ui.button(Game.t("levels"), _levels_page))
	v.add_child(Ui.button(Game.t("options"), _options_page))
	if not OS.has_feature("web") and not OS.has_feature("mobile"):
		v.add_child(Ui.button(Game.t("quit"), func() -> void: quit_game.emit()))
	var foot := Ui.label(Game.t("credits"), 18, Ui.text_color().darkened(0.2))
	foot.size_flags_vertical = Control.SIZE_EXPAND | Control.SIZE_SHRINK_END
	foot.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	foot.custom_minimum_size = Vector2(540, 0)
	v.add_child(foot)


func _levels_page() -> void:
	var v := _column(Game.t("levels"))
	var unlocked := int(Game.save["unlocked"])
	var zones: Array = Game.cfg.get("zones", [])
	for i in range(1, int(Game.cfg.get("levels", 1)) + 1):
		var stars := int(Game.save["stars"].get(str(i), 0))
		var name_ := str(zones[i - 1]) if i - 1 < zones.size() else "%d" % i
		var b := Ui.button("%d · %s   %s" % [i, name_, "★".repeat(stars) + "☆".repeat(3 - stars)], func() -> void: play_level.emit(i), Vector2(540, 60))
		b.disabled = i > unlocked
		v.add_child(b)
	v.add_child(Ui.button(Game.t("back"), _main_page, Vector2(240, 56)))


func _options_page() -> void:
	var v := _column(Game.t("options"))
	for k in ["music", "sfx"]:
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 16)
		var l := Ui.label(Game.t(k), 26)
		l.custom_minimum_size = Vector2(170, 0)
		row.add_child(l)
		var s := HSlider.new()
		s.min_value = 0.0
		s.max_value = 1.0
		s.step = 0.05
		s.value = float(Game.save["settings"].get(k, 0.7))
		s.custom_minimum_size = Vector2(340, 40)
		s.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		s.value_changed.connect(func(val: float) -> void:
			Game.save["settings"][k] = val
			Game.write_save()
			Game.settings_changed.emit()
			if k == "sfx":
				Sfx.play("coin"))
		row.add_child(s)
		v.add_child(row)
	v.add_child(Ui.button(Game.t("language") + ": " + ("Español" if Game.lang == "es" else "English"), func() -> void:
		Game.toggle_language()
		_options_page(), Vector2(540, 60)))
	if not OS.has_feature("web") and not OS.has_feature("mobile"):
		var cb := CheckBox.new()
		cb.text = Game.t("fullscreen")
		cb.button_pressed = bool(Game.save["settings"].get("fullscreen", false))
		cb.toggled.connect(func(on: bool) -> void:
			Game.save["settings"]["fullscreen"] = on
			Game.write_save()
			Game.apply_settings())
		v.add_child(cb)
	v.add_child(Ui.button(Game.t("back"), _main_page, Vector2(240, 56)))
