extends CanvasLayer
## Interfaz durante el juego: corazones, motas, gemas, tiempo, avisos, pausa y pantalla de resultado.

signal resume_pressed
signal restart_pressed
signal menu_pressed
signal next_pressed

var root: Control
var hearts_box: HBoxContainer
var motes_l: Label
var gems_l: Label
var time_l: Label
var score_l: Label
var toast_l: Label
var pause_panel: Control
var result_panel: Control
var shown_hearts := -1
var shown_max := -1
var toast_tween: Tween


func _ready() -> void:
	layer = 10
	process_mode = Node.PROCESS_MODE_ALWAYS
	root = Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.theme = Ui.make_theme()
	add_child(root)
	var bar := MarginContainer.new()
	bar.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)
	bar.add_theme_constant_override("margin_left", 28)
	bar.add_theme_constant_override("margin_right", 28)
	bar.add_theme_constant_override("margin_top", 18)
	bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(bar)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 26)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bar.add_child(row)
	hearts_box = HBoxContainer.new()
	hearts_box.add_theme_constant_override("separation", 4)
	row.add_child(hearts_box)
	var m := HBoxContainer.new()
	m.add_child(Ui.icon("coin", "a", 38))
	motes_l = Ui.label("0/0", 30)
	m.add_child(motes_l)
	row.add_child(m)
	var g := HBoxContainer.new()
	g.add_child(Ui.icon("gem", "a", 38))
	gems_l = Ui.label("0", 30)
	g.add_child(gems_l)
	row.add_child(g)
	var sp := Control.new()
	sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	sp.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(sp)
	score_l = Ui.label("0", 30, Ui.accent().lightened(0.2), HORIZONTAL_ALIGNMENT_RIGHT)
	row.add_child(score_l)
	time_l = Ui.label("0:00", 30, Color.WHITE, HORIZONTAL_ALIGNMENT_RIGHT)
	time_l.custom_minimum_size = Vector2(96, 0)
	row.add_child(time_l)
	if Game.touch:
		var pb := Button.new()
		pb.text = "II"
		pb.custom_minimum_size = Vector2(64, 56)
		pb.pressed.connect(func() -> void: Input.action_press("pause"); Input.action_release("pause"))
		row.add_child(pb)
	toast_l = Ui.label("", 40, Ui.text_color(), HORIZONTAL_ALIGNMENT_CENTER)
	toast_l.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	toast_l.anchor_left = 0.0
	toast_l.anchor_right = 1.0
	toast_l.offset_top = 96
	toast_l.offset_left = 48                                           # con márgenes y corte de línea: un aviso largo (los controles) no se sale de la pantalla en celulares ni en ventanas angostas
	toast_l.offset_right = -48
	toast_l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	toast_l.add_theme_constant_override("outline_size", 10)
	toast_l.modulate.a = 0.0
	toast_l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(toast_l)
	_build_pause()


func _centered_panel(title: String) -> Array:
	var wrap := CenterContainer.new()
	wrap.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var back := ColorRect.new()
	back.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	back.color = Color(0, 0, 0, 0.5)
	var holder := Control.new()
	holder.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	holder.add_child(back)
	holder.add_child(wrap)
	var panel := PanelContainer.new()
	wrap.add_child(panel)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 8)
	panel.add_child(v)
	var t := Ui.label(title, 46, Ui.accent().lightened(0.25), HORIZONTAL_ALIGNMENT_CENTER)
	t.add_theme_constant_override("outline_size", 10)
	v.add_child(t)
	holder.visible = false
	root.add_child(holder)
	return [holder, v]


func _build_pause() -> void:
	var p := _centered_panel(Game.t("paused"))
	pause_panel = p[0]
	var v: VBoxContainer = p[1]
	v.add_child(Ui.button(Game.t("resume"), func() -> void: resume_pressed.emit()))
	v.add_child(Ui.button(Game.t("restart"), func() -> void: restart_pressed.emit()))
	v.add_child(Ui.button(Game.t("to_menu"), func() -> void: menu_pressed.emit()))


func update_stats(d: Dictionary) -> void:
	if int(d.hearts) != shown_hearts or int(d.max_hearts) != shown_max:
		shown_hearts = int(d.hearts)
		shown_max = int(d.max_hearts)
		for c in hearts_box.get_children():
			c.queue_free()
		for i in range(shown_max):
			var ic := Ui.icon("heart", "a", 40)
			ic.modulate = Color.WHITE if i < shown_hearts else Color(0.25, 0.25, 0.3, 0.6)
			hearts_box.add_child(ic)
	motes_l.text = "%d/%d" % [d.motes, d.motes_total]
	gems_l.text = str(d.gems)
	score_l.text = str(d.score)
	time_l.text = Ui.fmt_time(float(d.time_left))
	time_l.add_theme_color_override("font_color", Color(1.0, 0.45, 0.4) if float(d.time_left) < 15.0 else Color.WHITE)


func toast(text: String, secs: float = 1.8) -> void:
	toast_l.text = text
	if toast_tween != null:
		toast_tween.kill()
	toast_l.modulate.a = 1.0
	toast_tween = create_tween()
	toast_tween.tween_interval(secs)
	toast_tween.tween_property(toast_l, "modulate:a", 0.0, 0.5)


func show_pause(on: bool) -> void:
	pause_panel.visible = on
	if on:
		var b := _first_button(pause_panel)
		if b != null:
			b.call_deferred("grab_focus")


func _first_button(n: Node) -> Button:
	if n is Button:
		return n
	for c in n.get_children():
		var b := _first_button(c)
		if b != null:
			return b
	return null


func show_result(r: Dictionary, has_next: bool) -> void:
	if result_panel != null:
		result_panel.queue_free()
	var title: String = Game.t("level_complete") if r.won else (Game.t("time_out") if r.get("reason", "") == "time" else Game.t("game_over"))
	if r.won and not has_next:
		title = Game.t("ending_title")
	var p := _centered_panel(title)
	result_panel = p[0]
	var v: VBoxContainer = p[1]
	var stars_s := "★".repeat(int(r.stars)) + "☆".repeat(3 - int(r.stars))
	if r.won:
		v.add_child(Ui.label(stars_s, 52, Color(1.0, 0.85, 0.3), HORIZONTAL_ALIGNMENT_CENTER))
	var lines := [Game.t("res_motes", {"a": r.motes, "b": r.motes_total}), Game.t("res_gems", {"a": r.gems, "b": r.gems_total}),
		Game.t("res_time", {"t": Ui.fmt_time(float(r.time))}), Game.t("res_score", {"n": r.score})]
	for s in lines:
		v.add_child(Ui.label(s, 26, Color.WHITE, HORIZONTAL_ALIGNMENT_CENTER))
	if r.get("record", false):
		v.add_child(Ui.label(Game.t("new_record"), 26, Ui.accent().lightened(0.3), HORIZONTAL_ALIGNMENT_CENTER))
	if r.won and not has_next:
		var et := Ui.label(Game.t("ending_text"), 22, Color.WHITE, HORIZONTAL_ALIGNMENT_CENTER)
		et.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		et.custom_minimum_size = Vector2(460, 0)
		v.add_child(et)
	if r.won and has_next:
		v.add_child(Ui.button(Game.t("next_level"), func() -> void: next_pressed.emit(), Vector2(420, 54)))
	v.add_child(Ui.button(Game.t("retry") if not r.won else Game.t("replay"), func() -> void: restart_pressed.emit(), Vector2(420, 54)))
	v.add_child(Ui.button(Game.t("to_menu"), func() -> void: menu_pressed.emit(), Vector2(420, 54)))
	result_panel.visible = true
	var b := _first_button(result_panel)
	if b != null:
		b.call_deferred("grab_focus")
