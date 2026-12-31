extends "base.gd"
## Zona de gravedad baja: el mismo salto llega mucho más lejos.


func build() -> void:
	art("moon", float(d.x), float(d.y), float(d.w), float(d.h), -1).modulate.a = 0.5


func player_step(p: CharacterBody2D, delta: float) -> void:
	if rect().has_point(p.global_position) and not p.is_on_floor():
		p.velocity.y -= float(p.P.gravity) * (1.0 - float(d.valor)) * delta
