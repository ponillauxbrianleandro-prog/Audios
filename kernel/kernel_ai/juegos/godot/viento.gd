extends "base.gd"
## Columna de viento: empuja hacia arriba mientras se está adentro.


func build() -> void:
	art("wind", float(d.x), float(d.y), float(d.w), float(d.h), -1).modulate.a = 0.55


func player_step(p: CharacterBody2D, delta: float) -> void:
	if p.control and rect().has_point(p.global_position) and not p.is_on_floor():
		p.velocity.y = maxf(p.velocity.y - float(d.valor) * delta, -220.0)
