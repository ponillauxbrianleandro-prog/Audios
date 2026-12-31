extends "base.gd"
## Portal: entrar por uno es salir por el otro.


func build() -> void:
	art("portal", float(d.x), float(d.y) - 120.0, 80.0, 120.0, 1)
	art("portal", float(d.tx) - 40.0, float(d.ty) - 120.0, 80.0, 120.0, -1).modulate.a = 0.7


func player_step(p: CharacterBody2D, _delta: float) -> void:
	var at := p.global_position
	if at.x > float(d.x) + 24.0 and at.x < float(d.x) + 72.0 and at.y > float(d.y) - 120.0 and at.y <= float(d.y) + 4.0:
		p.global_position = Vector2(float(d.tx), float(d.ty) - 2.0)
		Sfx.play("gem")
