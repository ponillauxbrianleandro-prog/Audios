extends "base.gd"
## Agua: con la mecánica se flota y se puede salir saltando. Sin ella, el agua es una caída.
var agua: Sprite2D


func build() -> void:
	agua = art("water", float(d.x), float(d.y), float(d.w), float(d.h), 4)
	agua.modulate.a = 0.82


func player_step(p: CharacterBody2D, delta: float) -> void:
	var y := p.global_position.y
	if p.global_position.x < float(d.x) or p.global_position.x > float(d.x) + float(d.w) or y < float(d.y) + 4.0:
		return
	var flota := float(d.y) + 46.0
	p.velocity.y = lerpf(p.velocity.y, clampf((flota - y) * 6.0, -260.0, 160.0), minf(1.0, 10.0 * delta))
	p.velocity.x = clampf(p.velocity.x, -240.0, 240.0)
	if p.control and Input.is_action_just_pressed("jump") and y < flota + 30.0:
		p.velocity.y = -float(p.P.jump_v)
		Sfx.play("jump", 0.85)
