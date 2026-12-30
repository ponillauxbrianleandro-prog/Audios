extends GdUnitTestSuite
## Revisa en Godot el personaje entregado por Kernel: esqueleto, animaciones, enchufes, colisiones, máquina de estados, pies y versión 2D.
## Los datos esperados vienen en res://personaje.json (metros).

var datos: Dictionary
var escena: Node3D
var esqueleto: Skeleton3D
var player: AnimationPlayer
var reposo: Array = []


func before() -> void:
	datos = JSON.parse_string(FileAccess.get_file_as_string("res://personaje.json"))
	var doc := GLTFDocument.new()
	var st := GLTFState.new()
	assert_int(doc.append_from_file(ProjectSettings.globalize_path("res://personaje.glb"), st)).is_equal(OK)
	escena = doc.generate_scene(st)
	add_child(escena)
	esqueleto = escena.find_children("*", "Skeleton3D", true, false)[0]
	var p := escena.find_children("*", "AnimationPlayer", true, false)
	player = p[0] if p.size() > 0 else null


func after() -> void:
	escena.free()


func _hueso(nombre: String) -> int:
	var i := esqueleto.find_bone(nombre)
	return i if i >= 0 else esqueleto.find_bone(nombre.replace(".", "_"))


func _nodo(nombre: String) -> Node3D:
	var n := escena.find_child(nombre, true, false)
	return n as Node3D


func _en_tiempo(animacion: String, t: float) -> void:
	player.play(animacion)
	player.seek(t, true)
	player.pause()
	await get_tree().process_frame


func _hueso_en_mundo(i: int) -> Transform3D:
	return esqueleto.global_transform * esqueleto.get_bone_global_pose(i)


func _reposar() -> void:
	if player != null:
		player.stop()
	esqueleto.reset_bone_poses()
	await get_tree().process_frame


func test_esqueleto_completo() -> void:
	assert_int(esqueleto.get_bone_count()).is_equal(datos["huesos"].size())
	for b in datos["huesos"]:
		assert_int(_hueso(b)).is_greater_equal(0)


func test_animaciones_presentes_y_con_su_duracion() -> void:
	assert_object(player).is_not_null()
	for a in datos["animaciones"]:
		assert_bool(player.has_animation(a["nombre"])).is_true()
		assert_float(player.get_animation(a["nombre"]).length).is_equal_approx((float(a["cuadros"]) - 1.0) / float(a["fps"]), 0.01)


func test_enchufes_en_su_sitio_y_siguen_a_su_hueso() -> void:
	await _reposar()
	for e in datos["enchufes"]:
		var n := _nodo(e["nombre"])
		assert_object(n).is_not_null()
		var p := Vector3(e["posicion"][0], e["posicion"][1], e["posicion"][2])
		assert_vector(n.global_position).is_equal_approx(p, Vector3.ONE * 0.002)
		var h := _hueso(e["hueso"])
		var d0 := n.global_position.distance_to(_hueso_en_mundo(h).origin)
		for a in datos["animaciones"]:
			await _en_tiempo(a["nombre"], player.get_animation(a["nombre"]).length * 0.5)
			assert_float(n.global_position.distance_to(_hueso_en_mundo(h).origin)).is_equal_approx(d0, 0.002)
		await _reposar()


func test_se_apoya_en_el_piso_con_fisica() -> void:
	var piso_y: float = datos["piso"]
	var piso := StaticBody3D.new()
	piso.collision_layer = 1
	var forma_piso := CollisionShape3D.new()
	var caja := BoxShape3D.new()
	caja.size = Vector3(20, 0.4, 20)
	forma_piso.shape = caja
	piso.add_child(forma_piso)
	add_child(piso)
	piso.global_position = Vector3(0, piso_y - 0.2, 0)
	var cuerpo := CharacterBody3D.new()
	cuerpo.collision_layer = 2
	cuerpo.collision_mask = 1
	var forma := CollisionShape3D.new()
	var capsula := CapsuleShape3D.new()
	capsula.height = datos["altura"]
	capsula.radius = datos["radio_cuerpo"]
	forma.shape = capsula
	cuerpo.add_child(forma)
	add_child(cuerpo)
	cuerpo.global_position = Vector3(0, piso_y + datos["altura"] * 0.5 + 0.25, 0)
	for i in 90:
		await get_tree().physics_frame
		if not cuerpo.is_on_floor():
			cuerpo.velocity.y -= 9.8 / Engine.physics_ticks_per_second
		cuerpo.move_and_slide()
	assert_bool(cuerpo.is_on_floor()).is_true()
	assert_float(cuerpo.global_position.y - datos["altura"] * 0.5).is_equal_approx(piso_y, 0.02)
	cuerpo.free()
	piso.free()


func test_capsulas_de_contacto_siguen_al_cuerpo() -> void:
	await _reposar()
	var areas: Dictionary = {}
	for c in datos["capsulas"]:
		var h := _hueso(c["hueso"])
		var a := Vector3(c["a"][0], c["a"][1], c["a"][2])
		var b := Vector3(c["b"][0], c["b"][1], c["b"][2])
		var area := Area3D.new()
		area.name = "contacto_" + c["tramo"]
		area.collision_layer = 8
		var forma := CollisionShape3D.new()
		var cap := CapsuleShape3D.new()
		cap.radius = c["radio"]
		cap.height = max(a.distance_to(b) + 2.0 * float(c["radio"]), 2.0 * float(c["radio"]) + 0.001)
		forma.shape = cap
		area.add_child(forma)
		var atado := BoneAttachment3D.new()
		esqueleto.add_child(atado)
		atado.bone_idx = h
		atado.add_child(area)
		var eje := (b - a).normalized()
		var lado := eje.cross(Vector3.FORWARD if absf(eje.dot(Vector3.FORWARD)) < 0.9 else Vector3.RIGHT).normalized()
		var mundo := Transform3D(Basis(lado, eje, lado.cross(eje)), (a + b) * 0.5)
		area.transform = _hueso_en_mundo(h).affine_inverse() * mundo
		areas[c["tramo"]] = [area, h, atado]
	for i in 3:
		await get_tree().physics_frame
	for tramo in areas:
		var area: Area3D = areas[tramo][0]
		var consulta := PhysicsPointQueryParameters3D.new()
		consulta.position = area.global_position
		consulta.collide_with_areas = true
		consulta.collision_mask = 8
		var tocados := get_viewport().world_3d.direct_space_state.intersect_point(consulta)
		assert_bool(tocados.any(func(r): return r["collider"] == area)).is_true()
	if player != null and player.has_animation("saludar") and areas.has("antebrazo_d"):
		var area: Area3D = areas["antebrazo_d"][0]
		var antes := area.global_position
		await _en_tiempo("saludar", player.get_animation("saludar").length * 0.5)
		assert_float(area.global_position.distance_to(antes)).is_greater(0.15)
		await _reposar()
	for tramo in areas:
		areas[tramo][2].free()


func test_maquina_de_estados() -> void:
	assert_object(player).is_not_null()
	var nombres: Array = datos["animaciones"].map(func(a): return a["nombre"])
	if not nombres.has("respirar"):
		return
	var sm := AnimationNodeStateMachine.new()
	for n in nombres:
		var nodo := AnimationNodeAnimation.new()
		nodo.animation = n
		sm.add_node(n, nodo)
	var inicio := AnimationNodeStateMachineTransition.new()
	inicio.advance_mode = AnimationNodeStateMachineTransition.ADVANCE_MODE_AUTO
	sm.add_transition("Start", "respirar", inicio)
	for t in datos["estados"]["transiciones"]:
		if nombres.has(t[0]) and nombres.has(t[1]):
			var tr := AnimationNodeStateMachineTransition.new()
			tr.xfade_time = 0.1
			sm.add_transition(t[0], t[1], tr)
	var tree := AnimationTree.new()
	tree.tree_root = sm
	escena.add_child(tree)
	tree.anim_player = tree.get_path_to(player)
	tree.active = true
	var playback: AnimationNodeStateMachinePlayback = tree.get("parameters/playback")
	for i in 4:
		tree.advance(1.0 / 24.0)
	assert_str(String(playback.get_current_node())).is_equal("respirar")
	for destino in ["caminar", "saludar", "respirar"]:
		if not nombres.has(destino):
			continue
		playback.travel(destino)
		var llego := false
		for i in 200:
			tree.advance(1.0 / 24.0)
			if String(playback.get_current_node()) == destino:
				llego = true
				break
		assert_bool(llego).is_true()
	tree.free()
	await _reposar()


func test_pies_al_caminar() -> void:
	if player == null or not player.has_animation("caminar"):
		return
	var piso_y: float = datos["piso"]
	var a: Dictionary = datos["animaciones"].filter(func(x): return x["nombre"] == "caminar")[0]
	var fps: float = a["fps"]
	var pies := [_nodo("socket_apoyo_i"), _nodo("socket_apoyo_d")]
	var previos := [null, null]
	var peor_hundido := 0.0
	var peor_patina := 0.0
	var apoyos := 0
	for k in int(a["cuadros"]):
		await _en_tiempo("caminar", float(k) / fps)
		for j in 2:
			var p: Vector3 = pies[j].global_position
			peor_hundido = max(peor_hundido, piso_y - p.y)
			if p.y < piso_y + 0.005:
				apoyos += 1
				if previos[j] != null:
					peor_patina = max(peor_patina, Vector2(p.x - previos[j].x, p.z - previos[j].z).length())
				previos[j] = p
			else:
				previos[j] = null
	assert_float(peor_hundido).is_less_equal(0.03)
	assert_float(peor_patina).is_less_equal(0.02)
	assert_int(apoyos).is_greater(int(a["cuadros"]) / 2)
	await _reposar()


func test_avance_de_la_caminata() -> void:
	if player == null or not player.has_animation("caminar"):
		return
	var a: Dictionary = datos["animaciones"].filter(func(x): return x["nombre"] == "caminar")[0]
	var raiz := _hueso("root")
	await _en_tiempo("caminar", 0.0)
	var p0 := _hueso_en_mundo(raiz).origin
	await _en_tiempo("caminar", player.get_animation("caminar").length)
	var p1 := _hueso_en_mundo(raiz).origin
	assert_float(p1.z - p0.z).is_equal_approx(float(a["avance"]), 0.03)
	await _reposar()


func test_sin_saltos_entre_cuadros() -> void:
	for a in datos["animaciones"]:
		var fps: float = a["fps"]
		var previas: Array = []
		for k in int(a["cuadros"]):
			await _en_tiempo(a["nombre"], float(k) / fps)
			var ahora: Array = []
			for i in esqueleto.get_bone_count():
				ahora.append(_hueso_en_mundo(i).origin)
			if previas.size() > 0:
				for i in ahora.size():
					assert_float(ahora[i].distance_to(previas[i])).is_less(0.35)
			previas = ahora
	await _reposar()


func test_version_2d_con_sprites() -> void:
	if not datos.has("hoja_2d"):
		return
	var h: Dictionary = datos["hoja_2d"]
	var imagen := Image.load_from_file(ProjectSettings.globalize_path("res://" + h["archivo"]))
	assert_object(imagen).is_not_null()
	var textura := ImageTexture.create_from_image(imagen)
	var cuadros := SpriteFrames.new()
	for nombre in h["animaciones"]:
		var an: Dictionary = h["animaciones"][nombre]
		cuadros.add_animation(nombre)
		cuadros.set_animation_speed(nombre, an["fps"])
		for c in an["cuadros"]:
			var parte := AtlasTexture.new()
			parte.atlas = textura
			parte.region = Rect2(c[0], c[1], c[2], c[3])
			cuadros.add_frame(nombre, parte, c[4])
		assert_int(cuadros.get_frame_count(nombre)).is_equal(an["cuadros"].size())
	var sprite := AnimatedSprite2D.new()
	sprite.sprite_frames = cuadros
	sprite.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST if h.get("pixel", false) else CanvasItem.TEXTURE_FILTER_LINEAR
	add_child(sprite)
	for nombre in h["animaciones"]:
		sprite.play(nombre)
		assert_str(String(sprite.animation)).is_equal(nombre)
	# el cuerpo 2D cae y se apoya en el piso con la caja de su silueta
	var s: Array = h["silueta"]
	var piso := StaticBody2D.new()
	var forma_piso := CollisionShape2D.new()
	var caja_piso := RectangleShape2D.new()
	caja_piso.size = Vector2(2000, 40)
	forma_piso.shape = caja_piso
	piso.add_child(forma_piso)
	add_child(piso)
	piso.global_position = Vector2(0, 20)
	var cuerpo := CharacterBody2D.new()
	var forma := CollisionShape2D.new()
	var caja := RectangleShape2D.new()
	caja.size = Vector2(s[2], s[3])
	forma.shape = caja
	cuerpo.add_child(forma)
	cuerpo.add_child(sprite.duplicate())
	add_child(cuerpo)
	cuerpo.global_position = Vector2(0, -s[3] * 0.5 - 60)
	for i in 120:
		await get_tree().physics_frame
		if not cuerpo.is_on_floor():
			cuerpo.velocity.y += 980.0 / Engine.physics_ticks_per_second
		cuerpo.move_and_slide()
	assert_bool(cuerpo.is_on_floor()).is_true()
	assert_float(cuerpo.global_position.y + s[3] * 0.5).is_equal_approx(0.0, 1.0)
	cuerpo.free()
	piso.free()
	sprite.free()
