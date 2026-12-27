class_name Ui
extends RefCounted
## Ayudas de interfaz: colores de la paleta del estilo, tema y componentes sueltos.


static func col(key: String, fallback: String = "#ffffff") -> Color:
	return Color(str(Game.palette.get(key, fallback)))


static func panel_color() -> Color:
	var p := col("dark", "#2b2a33")
	if p.get_luminance() > 0.10:
		p = p.darkened(0.65)
	return Color(p.r, p.g, p.b, 0.86)


static func text_color() -> Color:
	var c := col("white", "#fbf8f0")
	return c if c.get_luminance() > 0.7 else c.lightened(0.6)


static func accent() -> Color:
	var a := col("accent", "#e0a030")
	return a if a.get_luminance() > 0.25 else a.lightened(0.45)


static func box(bg: Color, border: Color, bw: int = 3, radius: int = 14, pad: int = 14) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = bg
	s.border_color = border
	s.set_border_width_all(bw)
	s.set_corner_radius_all(radius)
	s.content_margin_left = pad + 8
	s.content_margin_right = pad + 8
	s.content_margin_top = pad
	s.content_margin_bottom = pad
	return s


static func make_theme() -> Theme:
	var th := Theme.new()
	var panel := panel_color()
	var acc := accent()
	var txt := text_color()
	th.set_stylebox("normal", "Button", box(panel, acc.darkened(0.25)))
	th.set_stylebox("hover", "Button", box(panel.lightened(0.18), acc))
	th.set_stylebox("pressed", "Button", box(acc.darkened(0.35), acc.lightened(0.2)))
	th.set_stylebox("focus", "Button", box(panel.lightened(0.12), acc.lightened(0.35), 4))
	th.set_stylebox("disabled", "Button", box(panel.darkened(0.2), Color(0.4, 0.4, 0.4, 0.6)))
	th.set_color("font_color", "Button", txt)
	th.set_color("font_hover_color", "Button", txt)
	th.set_color("font_pressed_color", "Button", txt)
	th.set_color("font_focus_color", "Button", txt)
	th.set_color("font_disabled_color", "Button", Color(0.65, 0.65, 0.65))
	th.set_font_size("font_size", "Button", 30)
	th.set_font_size("font_size", "Label", 28)
	th.set_color("font_color", "Label", txt)
	th.set_color("font_outline_color", "Label", Color(0, 0, 0, 0.75))
	th.set_constant("outline_size", "Label", 6)
	th.set_stylebox("panel", "PanelContainer", box(panel, acc.darkened(0.3), 3, 18, 20))
	th.set_font_size("font_size", "CheckBox", 28)
	th.set_color("font_color", "CheckBox", txt)
	return th


static func label(text: String, size: int = 28, color: Color = Color(0, 0, 0, 0), align: int = HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var l := Label.new()
	l.text = text
	l.horizontal_alignment = align
	l.add_theme_font_size_override("font_size", size)
	if color.a > 0.0:
		l.add_theme_color_override("font_color", color)
	return l


static func button(text: String, cb: Callable = Callable(), min_size: Vector2 = Vector2(320, 64)) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = min_size
	b.focus_mode = Control.FOCUS_ALL
	if cb.is_valid():
		b.pressed.connect(func() -> void:
			Sfx.play("click")
			cb.call())
	return b


static func texture(path: String) -> Texture2D:
	return load("res://" + path) as Texture2D if ResourceLoader.exists("res://" + path) else null


static func sprite_info(name: String) -> Dictionary:
	return Game.art.get("sprites", {}).get(name, {})


static func filter() -> int:
	return CanvasItem.TEXTURE_FILTER_NEAREST if Game.art.get("pixel", false) else CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS


static func icon(name: String, frame: String, px: int) -> TextureRect:
	## Ícono cuadrado de `px` de lado con una de las imágenes del arte (corazón, moneda…).
	var info := sprite_info(name)
	var r := TextureRect.new()
	if not info.is_empty():
		r.texture = texture(str(info["frames"][frame]))
	r.custom_minimum_size = Vector2(px, px)
	r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	r.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	r.texture_filter = filter()
	return r


static func glow_texture(color: Color) -> GradientTexture2D:
	var g := Gradient.new()
	g.colors = PackedColorArray([Color(color.r, color.g, color.b, 0.32), Color(color.r, color.g, color.b, 0.0)])
	g.offsets = PackedFloat32Array([0.0, 1.0])
	var t := GradientTexture2D.new()
	t.gradient = g
	t.fill = GradientTexture2D.FILL_RADIAL
	t.fill_from = Vector2(0.5, 0.5)
	t.fill_to = Vector2(1.0, 0.5)
	t.width = 128
	t.height = 128
	return t


static func fmt_time(s: float) -> String:
	var n := maxi(0, int(ceil(s)))
	return "%d:%02d" % [n / 60, n % 60]


static func ground_strip(parent: Node2D, x: float, y: float, w: float, depth: float) -> void:
	## Suelo pintado: hierba arriba y tierra debajo, repitiendo los tiles del arte. (x, y) = esquina superior izquierda de la superficie.
	var tiles: Dictionary = Game.art.get("tiles", {})
	var earth: Dictionary = tiles.get("earth", {})
	var grass: Dictionary = tiles.get("grass", {})
	var sg := float(grass.get("scale", 1.0))
	var surf := float(grass.get("surface", 0.0)) * sg
	var strip_h := float(grass.get("h", 0.0)) * sg
	if not earth.is_empty():
		var se := Sprite2D.new()
		se.texture = texture(str(earth["file"]))
		se.centered = false
		se.scale = Vector2(float(earth["scale"]), float(earth["scale"]))
		se.texture_filter = filter()
		se.texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
		se.region_enabled = true
		var top := strip_h - surf - 2.0
		se.region_rect = Rect2(0, 0, w / float(earth["scale"]), maxf(8.0, depth - top) / float(earth["scale"]))
		se.position = Vector2(x, y + top)
		se.z_index = -1
		parent.add_child(se)
	if not grass.is_empty():
		var sgr := Sprite2D.new()
		sgr.texture = texture(str(grass["file"]))
		sgr.centered = false
		sgr.scale = Vector2(sg, sg)
		sgr.texture_filter = filter()
		sgr.texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
		sgr.region_enabled = true
		sgr.region_rect = Rect2(0, 0, w / sg, float(grass["h"]))
		sgr.position = Vector2(x, y - surf)
		parent.add_child(sgr)
