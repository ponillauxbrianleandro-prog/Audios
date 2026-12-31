extends "base.gd"
## Impulso horizontal corto, sin gravedad mientras dura. Uno por salto.
const DUR := 0.24
const VEL := 900.0
var resta := 0.0
var usado := false


func player_step(p: CharacterBody2D, delta: float) -> void:
	if p.is_on_floor() and resta <= 0.0:
		usado = false
	if p.control and not usado and Input.is_action_just_pressed("dash"):
		usado = true
		resta = DUR
		Sfx.play("jump", 0.7)
	if resta > 0.0:
		resta -= delta
		p.velocity = Vector2(float(p.face) * VEL, 0.0)
		if resta <= 0.0:
			p.velocity.x = float(p.face) * float(p.P.run_speed)
