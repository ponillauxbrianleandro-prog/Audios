extends "base.gd"
## Una puerta de piso a techo y su llave.
var puerta: StaticBody2D
var hoja: Sprite2D
var llave: Sprite2D
var tiene := false


func build() -> void:
	puerta = solid(float(d.x), float(d.y), float(d.w), float(d.h))
	hoja = art("door", float(d.x), float(d.y), float(d.w), float(d.h), 1)
	llave = art("key", float(d.kx) - 24.0, float(d.ky) - 24.0, 48.0, 48.0, 2)


func step(_delta: float) -> void:
	if not tiene and level.player.rect().intersects(Rect2(float(d.kx) - 28.0, float(d.ky) - 28.0, 56.0, 56.0)):
		tiene = true
		llave.visible = false
		Sfx.play("gem")
	if tiene and puerta != null and absf(level.player.global_position.x - float(d.x)) < 90.0:
		puerta.queue_free()
		puerta = null
		hoja.modulate.a = 0.18
		Sfx.play("spring")
