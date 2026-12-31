extends "base.gd"
## Trampolín: al tocarlo sale disparado hacia arriba con la fuerza que Kernel aprendió.


func build() -> void:
	art("pad", float(d.x), float(d.y) - 26.0, 64.0, 26.0, 1)


func player_step(p: CharacterBody2D, _delta: float) -> void:
	var at := p.global_position
	if at.x > float(d.x) - 12.0 and at.x < float(d.x) + 76.0 and at.y > float(d.y) - 30.0 and at.y < float(d.y) + 8.0 and p.velocity.y >= 0.0:
		p.velocity.y = -float(d.valor)
		p.jumping = false
		p.coyote = 0.0
		Sfx.play("spring")
