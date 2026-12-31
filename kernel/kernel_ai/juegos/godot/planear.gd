extends "base.gd"
## Mantener el salto mientras se cae abre las alas: se baja despacio.
const CAIDA := 110.0


func player_step(p: CharacterBody2D, _delta: float) -> void:
	if p.control and not p.is_on_floor() and p.velocity.y > CAIDA and Input.is_action_pressed("jump"):
		p.velocity.y = CAIDA
