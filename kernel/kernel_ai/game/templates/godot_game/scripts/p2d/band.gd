extends Node2D
## Banda de fondo con paralaje. Repite la imagen en horizontal (una de cada dos espejada: el patrón no se nota) y la mueve siguiendo a la cámara.
## follow = fracción del movimiento de la cámara que la banda sigue: 0 = se mueve como el mundo, 1 = queda fija en pantalla (cielo, nubes lejanas).

var cam: Camera2D
var sc := 1.0
var follow := Vector2(0.8, 0.5)
var anchor := Vector2.ZERO        # esquina inferior izquierda de la imagen (mundo), con la cámara en cam0
var cam0 := Vector2.ZERO
var tile_w := 100.0
var sprites: Array[Sprite2D] = []
var fill: TextureRect = null


func setup(texture: Texture2D, scale_: float, follow_: Vector2, bottom_left: Vector2, camera: Camera2D, filter: int, tint: Color, fill_color: Color = Color(0, 0, 0, 0)) -> void:
	sc = scale_
	follow = follow_
	anchor = bottom_left
	cam = camera
	cam0 = camera.global_position + camera.offset
	tile_w = texture.get_width() * sc
	for i in int(ceil(3200.0 / tile_w)) + 3:
		var s := Sprite2D.new()
		s.texture = texture
		s.centered = false
		s.scale = Vector2(sc, sc)
		s.offset = Vector2(0, -texture.get_height())
		s.texture_filter = filter
		s.modulate = tint
		add_child(s)
		sprites.append(s)
	if fill_color.a > 0.0:                                 # debajo de la banda (foso, pantallas altas): degradé hacia un tono más oscuro del color de su borde inferior
		var g := Gradient.new()
		var c := Color(fill_color.r * tint.r, fill_color.g * tint.g, fill_color.b * tint.b, 1.0)
		g.colors = PackedColorArray([c, c.darkened(0.38), c.darkened(0.55)])        # se oscurece rápido: un foso se ve profundo
		g.offsets = PackedFloat32Array([0.0, 0.16, 1.0])
		var gt := GradientTexture2D.new()
		gt.gradient = g
		gt.fill_from = Vector2(0, 0)
		gt.fill_to = Vector2(0, 1)
		gt.width = 4
		gt.height = 256
		fill = TextureRect.new()
		fill.texture = gt
		fill.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		fill.stretch_mode = TextureRect.STRETCH_SCALE
		fill.size = Vector2(4000.0, 1600.0)
		fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(fill)
	_update()


func _process(_delta: float) -> void:
	_update()


func _update() -> void:
	if cam == null:
		return
	var c := cam.get_screen_center_position()
	var px := anchor.x + (c.x - cam0.x) * follow.x
	var py := anchor.y + (c.y - cam0.y) * follow.y
	var half := get_viewport_rect().size.x * 0.5
	var k0 := floori((c.x - half - tile_w - px) / tile_w)
	for i in sprites.size():
		var k := k0 + i
		var s := sprites[i]
		if posmod(k, 2) == 0:
			s.scale.x = sc
			s.position = Vector2(px + k * tile_w, py)
		else:
			s.scale.x = -sc
			s.position = Vector2(px + (k + 1) * tile_w, py)
	if fill != null:
		fill.position = Vector2(c.x - 2000.0, py - 1.0)


static func build_all(parent: Node2D, camera: Camera2D, c0: Vector2, tint: Color) -> void:
	## Nubes, colinas y bosque con paralaje, detrás de todo lo demás. `c0`: centro de la cámara al empezar.
	var layers: Dictionary = Game.art.get("layers", {})
	# (capa, cuánto sigue a la cámara en x/y, borde inferior respecto del centro de la pantalla, orden de dibujo)
	var specs := [["cloud", Vector2(0.97, 1.0), -90.0, -25], ["far", Vector2(0.86, 0.72), 235.0, -20], ["mid", Vector2(0.62, 0.45), 150.0, -10]]
	for sp in specs:
		var info: Dictionary = layers.get(sp[0], {})
		if info.is_empty():
			continue
		var band: Node2D = load("res://scripts/p2d/band.gd").new()
		band.z_index = sp[3]
		parent.add_child(band)
		var fill_c := Color(str(info["fill"])) if info.has("fill") else Color(0, 0, 0, 0)
		band.setup(Ui.texture(str(info["file"])), float(info["scale"]), sp[1], Vector2(c0.x - 640.0, c0.y + float(sp[2])), camera, Ui.filter(), tint, fill_c)
