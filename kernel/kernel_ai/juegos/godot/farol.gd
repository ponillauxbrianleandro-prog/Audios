extends "base.gd"
## El farol vuelve reales las piedras que ilumina: apagado se ven como un reflejo y se atraviesan.
var encendido := false
var cuerpo: StaticBody2D
var piedras: Sprite2D
var luz: Sprite2D


func build() -> void:
	cuerpo = solid(float(d.x), float(d.y), float(d.w), 24.0)
	cuerpo.process_mode = Node.PROCESS_MODE_INHERIT
	piedras = art("ghost", float(d.x), float(d.y), float(d.w), 24.0, 1)
	_aplicar()


func _aplicar() -> void:
	for c in cuerpo.get_children():
		(c as CollisionShape2D).set_deferred("disabled", not encendido)
	piedras.modulate.a = 1.0 if encendido else 0.2
	if luz != null:
		luz.visible = encendido


func player_step(p: CharacterBody2D, _delta: float) -> void:
	if luz == null:
		luz = Sprite2D.new()
		luz.texture = Ui.glow_texture(Ui.col("gold", "#f3c93e"))
		luz.scale = Vector2(3.0, 3.0)
		var mat := CanvasItemMaterial.new()
		mat.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
		luz.material = mat
		luz.position = Vector2(0, -50)
		luz.visible = encendido
		p.add_child(luz)
	if p.control and Input.is_action_just_pressed("act") and p.global_position.x > float(d.x) - 500.0 and p.global_position.x < float(d.x) + float(d.w) + 500.0:
		encendido = not encendido
		Sfx.play("gem", 1.3)
		_aplicar()
