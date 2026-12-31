extends "base.gd"
## Un segundo salto en el aire; se recarga al tocar el suelo.
var usado := false


func player_step(p: CharacterBody2D, _delta: float) -> void:
	if p.is_on_floor():
		usado = false
	elif p.control and not usado and p.coyote <= 0.0 and Input.is_action_just_pressed("jump"):
		usado = true
		p.velocity.y = -float(p.P.jump_v)
		p.jumping = true
		Sfx.play("jump", 1.25)
