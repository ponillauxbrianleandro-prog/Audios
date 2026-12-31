extends "base.gd"
## Franja turbo: da un envión que dura un momento, también en el aire.
var queda := 0.0


func build() -> void:
	art("boost", float(d.x), float(d.y) - 14.0, float(d.w), 14.0, 1)


func player_step(p: CharacterBody2D, delta: float) -> void:
	var at := p.global_position
	queda = maxf(0.0, queda - delta)
	if p.is_on_floor() and at.x > float(d.x) and at.x < float(d.x) + float(d.w) and absf(at.y - float(d.y)) < 8.0:
		queda = 1.1
	if queda > 0.0 and p.control and absf(p.velocity.x) > 40.0:
		p.velocity.x = signf(p.velocity.x) * float(p.P.run_speed) * float(d.valor)


func reset() -> void:
	queda = 0.0
