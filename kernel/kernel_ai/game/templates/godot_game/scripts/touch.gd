extends CanvasLayer
## Controles en pantalla (Android/iOS/web táctil). Usa TouchScreenButton: varios dedos a la vez y «deslizar» de un botón a otro; cada botón dispara una acción de entrada.

const R := 72.0
var buttons: Dictionary = {}       # acción -> TouchScreenButton
var base_tex: GradientTexture2D


func _ready() -> void:
	layer = 20
	process_mode = Node.PROCESS_MODE_ALWAYS
	var g := Gradient.new()
	g.colors = PackedColorArray([Color(1, 1, 1, 0.42), Color(1, 1, 1, 0.30), Color(1, 1, 1, 0.0)])
	g.offsets = PackedFloat32Array([0.0, 0.82, 1.0])
	base_tex = GradientTexture2D.new()
	base_tex.gradient = g
	base_tex.fill = GradientTexture2D.FILL_RADIAL
	base_tex.fill_from = Vector2(0.5, 0.5)
	base_tex.fill_to = Vector2(1.0, 0.5)
	base_tex.width = int(R * 2)
	base_tex.height = int(R * 2)
	if Game.cfg.get("mode", "platformer2d") == "platformer2d":
		_make("move_left", "◀")
		_make("move_right", "▶")
		_make("jump", "▲")
		for extra in Game.cfg.get("actions", []):
			_make(str(extra), "➜" if str(extra) == "dash" else "✦")
	else:
		_make("move_up", "▲")
		_make("move_down", "▼")
		_make("move_left", "◀")
		_make("move_right", "▶")
		_make("jump", "●")
	visible = Game.touch
	get_viewport().size_changed.connect(_layout)
	_layout()


func _make(action: String, glyph: String) -> void:
	var b := TouchScreenButton.new()
	b.texture_normal = base_tex
	b.texture_pressed = base_tex
	b.shape = CircleShape2D.new()
	(b.shape as CircleShape2D).radius = R
	b.shape_centered = true
	b.action = action
	b.passby_press = true
	var l := Label.new()
	l.text = glyph
	l.add_theme_font_size_override("font_size", 52)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.6))
	l.add_theme_constant_override("outline_size", 8)
	l.size = Vector2(R * 2, R * 2)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b.add_child(l)
	b.pressed.connect(func() -> void: b.modulate = Color(1, 1, 1, 1.0))
	b.released.connect(func() -> void: b.modulate = Color(1, 1, 1, 0.8))
	b.modulate = Color(1, 1, 1, 0.8)
	add_child(b)
	buttons[action] = b


func _layout() -> void:
	var s := get_viewport().get_visible_rect().size
	var m := 40.0
	var is2d: bool = Game.cfg.get("mode", "platformer2d") == "platformer2d"
	if is2d:
		_place("move_left", Vector2(m + R, s.y - m - R))
		_place("move_right", Vector2(m + R * 3.2, s.y - m - R))
		_place("jump", Vector2(s.x - m - R, s.y - m - R))
		_place("dash", Vector2(s.x - m - R * 3.2, s.y - m - R))
		_place("act", Vector2(s.x - m - R, s.y - m - R * 3.2))
	else:
		var c := Vector2(m + R * 2.1, s.y - m - R * 2.1)
		_place("move_up", c + Vector2(0, -R * 1.15))
		_place("move_down", c + Vector2(0, R * 1.15))
		_place("move_left", c + Vector2(-R * 1.15, 0))
		_place("move_right", c + Vector2(R * 1.15, 0))
		_place("jump", Vector2(s.x - m - R, s.y - m - R))


func _place(action: String, center: Vector2) -> void:
	if buttons.has(action):
		(buttons[action] as TouchScreenButton).position = center - Vector2(R, R)
