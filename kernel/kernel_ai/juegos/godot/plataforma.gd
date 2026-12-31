extends "base.gd"
## Plataforma que va y viene sobre el foso. Lleva encima a quien se suba.
const ANCHO := 192.0
var cuerpo: AnimatableBody2D
var reloj := 0.0


func build() -> void:
	cuerpo = AnimatableBody2D.new()
	cuerpo.sync_to_physics = false
	cuerpo.position = Vector2(float(d.x), float(d.y))
	art("bridge", 0.0, -4.0, ANCHO, 30.0, 0).reparent(cuerpo, false)
	add_child(cuerpo)


func step(delta: float) -> void:
	if cuerpo.get_child_count() == 1:                       # apagada: nunca llega a ser sólida ni se mueve
		var cs := CollisionShape2D.new()
		var rs := RectangleShape2D.new()
		rs.size = Vector2(ANCHO, 24.0)
		cs.shape = rs
		cs.position = rs.size / 2.0
		cs.one_way_collision = true
		cuerpo.add_child(cs)
	reloj += delta
	var largo := float(d.w) - ANCHO
	cuerpo.position.x = float(d.x) + pingpong(reloj * float(d.valor), largo)


func izquierda() -> float:
	return cuerpo.position.x


func reset() -> void:
	reloj = 0.0
