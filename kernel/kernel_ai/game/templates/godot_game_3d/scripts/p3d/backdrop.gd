extends Node3D
## Fondo 3D del menú: la primera isla del juego con el héroe parado en la salida y una cámara que gira despacio alrededor.

var cam: Camera3D
var center := Vector3.ZERO
var t := 0.0
var model: Node3D
var sprite: AnimatedSprite3D


func _ready() -> void:
	var data := Game.read_json("res://data/level_1.json")
	var hybrid := str(Game.cfg.get("dimension", "3d")) == "hybrid"
	Island.build(self, data, hybrid)
	var h := PackedFloat32Array(data.heights)
	var sx := float(data.spawn[0])
	var sz := float(data.spawn[1])
	center = Vector3(sx, Terrain3D.height_at(h, int(data.res), float(data.cell), sx, sz), sz)
	if hybrid and not Ui.sprite_info("hero").is_empty():
		var info := Ui.sprite_info("hero")
		var frames := SpriteFrames.new()
		frames.remove_animation("default")
		frames.add_animation("idle")
		frames.set_animation_speed("idle", 4.0)
		frames.add_frame("idle", Ui.texture(str(info["frames"]["idle"])))
		sprite = AnimatedSprite3D.new()
		sprite.sprite_frames = frames
		sprite.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
		sprite.shaded = false
		sprite.double_sided = true
		sprite.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD if Game.art.get("pixel", false) else SpriteBase3D.ALPHA_CUT_OPAQUE_PREPASS
		sprite.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS if Game.art.get("pixel", false) else BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		var tex0: Texture2D = Ui.texture(str(info["frames"]["idle"]))
		sprite.pixel_size = 1.8 / float(tex0.get_height())
		sprite.centered = false
		sprite.offset = Vector2(-float(tex0.get_width()) / 2.0, 0)
		sprite.position = center
		add_child(sprite)
		sprite.play("idle")
	else:
		model = Props3D.hero_model()
		model.position = center
		model.rotation.y = float(data.get("spawn_yaw", 0.0)) + 0.5
		add_child(model)
	cam = Camera3D.new()
	cam.fov = 52.0
	cam.near = 0.12
	cam.far = 700.0
	cam.h_offset = -2.3
	add_child(cam)
	cam.make_current()
	_orbit()


func _orbit() -> void:
	var a := 0.55 + t * 0.09
	var r := 8.4
	cam.position = center + Vector3(sin(a) * r, 3.0 + 0.5 * sin(t * 0.3), cos(a) * r)
	cam.look_at(center + Vector3(0, 1.25, 0), Vector3.UP)


func _process(delta: float) -> void:
	t += delta
	_orbit()
	if model != null:
		Props3D.animate_hero(model, t * 1.2, 0.0, false, 0.5 * sin(t * 2.0) * 0.2)
