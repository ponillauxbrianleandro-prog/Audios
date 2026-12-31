extends "base.gd"
## Enredadera: manteniendo el salto apoyado en ella, se sube.
const VEL := 230.0


func build() -> void:
	art("vine", float(d.x), float(d.y), float(d.w), float(d.h), 1)


func player_step(p: CharacterBody2D, _delta: float) -> void:
	if p.control and Input.is_action_pressed("jump") and p.rect().intersects(rect().grow(6.0)):
		p.velocity.y = -VEL
		p.jumping = false
