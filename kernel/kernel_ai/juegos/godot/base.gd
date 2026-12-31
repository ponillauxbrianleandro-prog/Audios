extends Node2D
## Base de una mecánica. `level` y `d` (datos del objeto) se asignan antes de `build`. Con la mecánica apagada (`--sin=…`) la geometría queda pero no actúa.

var level: Node2D
var d: Dictionary = {}


func build() -> void:
	pass


func player_step(_p: CharacterBody2D, _delta: float) -> void:
	pass


func step(_delta: float) -> void:
	pass


func reset() -> void:
	pass


func art(name: String, x: float, y: float, w: float, h: float, z := 0) -> Sprite2D:
	## Pinta la textura `name` del arte del juego cubriendo el rectángulo (repitiéndola).
	var info: Dictionary = Game.art.get("mech", {}).get(name, {})
	var s := Sprite2D.new()
	s.centered = false
	s.z_index = z
	if not info.is_empty():
		var k := float(info["scale"])
		s.texture = Ui.texture(str(info["file"]))
		s.scale = Vector2(k, k)
		s.texture_filter = Ui.filter()
		s.texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
		s.region_enabled = true
		s.region_rect = Rect2(0, 0, w / k, h / k)
	s.position = Vector2(x, y)
	add_child(s)
	return s


func solid(x: float, y: float, w: float, h: float) -> StaticBody2D:
	var body := StaticBody2D.new()
	body.position = Vector2(x, y)
	var cs := CollisionShape2D.new()
	var rs := RectangleShape2D.new()
	rs.size = Vector2(w, h)
	cs.shape = rs
	cs.position = Vector2(w / 2.0, h / 2.0)
	body.add_child(cs)
	add_child(body)
	return body


func rect() -> Rect2:
	return Rect2(float(d.x), float(d.y), float(d.get("w", 64.0)), float(d.get("h", 64.0)))
