extends "base.gd"
## Tocar la palanca tiende un puente.
var puesto := false
var palanca: Sprite2D


func build() -> void:
	palanca = art("lever", float(d.lx) - 24.0, float(d.ly) - 64.0, 48.0, 64.0, 1)


func step(_delta: float) -> void:
	if puesto or not level.player.rect().intersects(Rect2(float(d.lx) - 24.0, float(d.ly) - 64.0, 48.0, 64.0)):
		return
	puesto = true
	palanca.flip_h = true
	solid(float(d.x), float(d.y), float(d.w), 24.0)
	art("bridge", float(d.x), float(d.y), float(d.w), 24.0)
	Sfx.play("spring")
