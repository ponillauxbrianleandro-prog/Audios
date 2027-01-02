extends Node3D
## El Valle del Salado: terreno, cielo y niebla del momento del día, estructuras armadas por módulos (refugio, corral, molino, estación), vegetación
## sembrada con MultiMesh, objetos que se recogen y los efectos (trazos y chispas).

const TAM := 120.0
const CELDAS := 120
const CASA_MOLINO := Vector2(10.0, 5.0)          # lejos de las cajas del molino: una quedaba dentro de la pared

var juego: Node
var _ruido := FastNoiseLite.new()
var _hecho: Array = []
var _sol: DirectionalLight3D
var _env: Environment
var _llanos: Array = []
var _objetos: Array = []


func _ready() -> void:
	_ruido.seed = int(juego.historia.get("semilla", 11))
	_ruido.frequency = 0.022
	_ruido.fractal_octaves = 4
	for l in juego.historia["lugares"].values():
		_llanos.append(Vector2(l[0], l[1]))
	var we := WorldEnvironment.new()
	_env = Environment.new()
	_env.background_mode = Environment.BG_SKY
	var cielo := Sky.new()
	cielo.sky_material = ProceduralSkyMaterial.new()
	_env.sky = cielo
	_env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	_env.tonemap_mode = Environment.TONE_MAPPER_AGX
	_env.fog_enabled = true
	_env.glow_enabled = true
	_env.glow_intensity = 0.5
	if RenderingServer.get_current_rendering_method() == "forward_plus":
		_env.ssao_enabled = true
		_env.ssil_enabled = true
		_env.volumetric_fog_enabled = true
		_env.volumetric_fog_density = 0.018
	we.environment = _env
	add_child(we)
	_sol = DirectionalLight3D.new()
	_sol.shadow_enabled = true
	_sol.directional_shadow_max_distance = 60.0
	add_child(_sol)
	_terreno()
	_vegetacion()
	_estructuras()


func punto(nombre) -> Vector3:
	var p: Array = juego.historia["lugares"][nombre]
	return Vector3(p[0], altura(p[0], p[1]), p[1])


func altura(x: float, z: float) -> float:
	var h := _ruido.get_noise_2d(x, z) * 4.5
	var borde := clampf((maxf(absf(x), absf(z)) - TAM * 0.40) / (TAM * 0.10), 0.0, 1.0)
	h += borde * borde * 9.0                                          # los cerros cierran el valle
	for l in _llanos:
		var d: float = Vector2(x, z).distance_to(l)
		if d < 13.0:
			h = lerpf(_ruido.get_noise_2d(l.x, l.y) * 4.5, h, smoothstep(6.0, 13.0, d))
	return h


func preparar(cap: Dictionary) -> void:
	for o in _objetos:
		if is_instance_valid(o):
			o.queue_free()
	_objetos.clear()
	var momento := String(cap.get("momento", "tarde"))
	var ajustes: Array = {
		"tarde": [Vector3(-22, 38, 0), Color(1.0, 0.78, 0.55), 1.5, Color(0.28, 0.36, 0.52), Color(0.86, 0.63, 0.44), 0.012, 0.75],
		"niebla": [Vector3(-48, -30, 0), Color(0.80, 0.84, 0.88), 0.85, Color(0.46, 0.50, 0.54), Color(0.66, 0.68, 0.68), 0.045, 0.9],
		"noche": [Vector3(-55, 150, 0), Color(0.55, 0.66, 0.98), 0.90, Color(0.03, 0.05, 0.11), Color(0.11, 0.14, 0.23), 0.022, 0.95],
	}[momento]
	_sol.rotation_degrees = ajustes[0]
	_sol.light_color = ajustes[1]
	_sol.light_energy = ajustes[2]
	var mat: ProceduralSkyMaterial = _env.sky.sky_material
	mat.sky_top_color = ajustes[3]
	mat.sky_horizon_color = ajustes[4]
	mat.ground_horizon_color = ajustes[4]
	mat.ground_bottom_color = Color(ajustes[4]).darkened(0.6)
	_env.fog_light_color = ajustes[4]
	_env.fog_density = ajustes[5]
	_env.fog_sky_affect = 0.35
	_env.ambient_light_energy = ajustes[6]
	for o in cap.get("objetos", []):
		var p := punto(o["en"])
		soltar(p + Vector3(o.get("dx", 0.0), 0, o.get("dz", 0.0)), o["que"])


func _mat(color: Color, rugoso := 0.9, metal := 0.0, escala := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = rugoso
	m.metallic = metal
	if escala > 0.0:
		var t := NoiseTexture2D.new()
		var n := FastNoiseLite.new()
		n.frequency = 0.045
		n.fractal_octaves = 5
		t.noise = n
		t.seamless = true
		var rampa := Gradient.new()
		rampa.set_color(0, Color(0.62, 0.62, 0.62))
		rampa.set_color(1, Color(1.15, 1.15, 1.15))
		t.color_ramp = rampa
		var r := NoiseTexture2D.new()
		r.noise = n
		r.seamless = true
		r.as_normal_map = true
		r.bump_strength = 5.0
		m.albedo_texture = t
		m.normal_enabled = true
		m.normal_texture = r
		m.uv1_triplanar = true
		m.uv1_world_triplanar = true
		m.uv1_scale = Vector3.ONE * escala
	return m


func _terreno() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var paso := TAM / CELDAS
	for j in CELDAS + 1:
		for i in CELDAS + 1:
			var x := -TAM / 2 + i * paso
			var z := -TAM / 2 + j * paso
			var h := altura(x, z)
			var k := clampf(_ruido.get_noise_2d(x * 3.1, z * 3.1) * 1.6 + 0.5, 0.0, 1.0)
			var color := Color(0.19, 0.22, 0.08).lerp(Color(0.42, 0.33, 0.17), k)
			for l in _llanos:
				var d: float = Vector2(x, z).distance_to(l)
				color = color.lerp(Color(0.30, 0.22, 0.14), clampf(1.0 - d / 9.0, 0.0, 1.0))
			color = color.lerp(Color(0.33, 0.30, 0.27), clampf((h - 4.0) / 4.0, 0.0, 1.0))
			st.set_color(color)
			st.set_uv(Vector2(x, z) * 0.12)
			st.add_vertex(Vector3(x, h, z))
	for j in CELDAS:
		for i in CELDAS:
			var a := j * (CELDAS + 1) + i
			for v in [a, a + 1, a + CELDAS + 1, a + 1, a + CELDAS + 2, a + CELDAS + 1]:
				st.add_index(v)
	st.generate_normals()
	st.generate_tangents()
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	var m := _mat(Color.WHITE, 0.95, 0.0, 0.33)
	m.vertex_color_use_as_albedo = true
	mi.material_override = m
	add_child(mi)
	mi.create_trimesh_collision()


func _mata(hojas: int, alto: float, ancho: float, base: Color, punta: Color) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var r := RandomNumberGenerator.new()
	r.seed = hojas
	for i in hojas:
		var a := r.randf() * TAU
		var pie := Vector3(cos(a), 0, sin(a)) * r.randf() * alto * 0.5
		var lado := Vector3(-sin(a), 0, cos(a)) * ancho
		var cae := Vector3(cos(a), 0, sin(a)) * alto * r.randf_range(0.2, 0.7)
		var cima := pie + cae + Vector3(0, alto * r.randf_range(0.6, 1.2), 0)
		for v in [[pie - lado, base], [pie + lado, base], [cima, punta]]:
			st.set_color(v[1])
			st.set_normal(Vector3.UP)
			st.add_vertex(v[0])
	var m := _mat(Color.WHITE, 0.85)
	m.vertex_color_use_as_albedo = true
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	var malla := st.commit()
	malla.surface_set_material(0, m)
	return malla


func _sembrar(malla: Mesh, cuantos: int, semilla: int, escala: Vector2, lejos_de := 5.0, solido := 0.0) -> void:
	var r := RandomNumberGenerator.new()
	r.seed = semilla
	var lugares: Array = []
	var intentos := 0
	while lugares.size() < cuantos and intentos < cuantos * 4:
		intentos += 1
		var x := r.randf_range(-TAM * 0.48, TAM * 0.48)
		var z := r.randf_range(-TAM * 0.48, TAM * 0.48)
		if _llanos.any(func(l): return Vector2(x, z).distance_to(l) < lejos_de):
			continue
		var s := r.randf_range(escala.x, escala.y)
		lugares.append(Transform3D(Basis(Vector3.UP, r.randf() * TAU).scaled(Vector3.ONE * s), Vector3(x, altura(x, z), z)))
		if solido > 0.0:
			_colision_cilindro(Vector3(x, altura(x, z), z), solido * s, 3.0)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = malla
	mm.instance_count = lugares.size()
	for i in lugares.size():
		mm.set_instance_transform(i, lugares[i])
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	add_child(mmi)


func _colision_cilindro(en: Vector3, radio: float, alto_: float) -> void:
	var s := StaticBody3D.new()
	var c := CollisionShape3D.new()
	var f := CylinderShape3D.new()
	f.radius = radio
	f.height = alto_
	c.shape = f
	s.add_child(c)
	add_child(s)
	s.position = en + Vector3(0, alto_ / 2, 0)


func _de_glb(ruta: String) -> Mesh:
	if not ResourceLoader.exists(ruta):
		return null
	var n: Node = load(ruta).instantiate()
	var mallas := n.find_children("*", "MeshInstance3D", true, false)
	var m: Mesh = mallas[0].mesh if mallas.size() else null
	n.free()
	return m


func _vegetacion() -> void:
	var arbol := _de_glb("res://art/mundo/arbol_1.glb")
	var roca := _de_glb("res://art/mundo/roca_1.glb")
	if arbol:
		_sembrar(arbol, 260, 3, Vector2(0.8, 1.5), 11.0, 0.22)
	if roca:
		_sembrar(roca, 120, 5, Vector2(0.5, 1.8), 8.0, 0.55)
	_sembrar(_mata(14, 0.42, 0.018, Color(0.10, 0.13, 0.04), Color(0.52, 0.45, 0.20)), 7000, 7, Vector2(0.6, 1.4), 2.5)
	_sembrar(_mata(9, 0.70, 0.030, Color(0.08, 0.12, 0.05), Color(0.24, 0.30, 0.11)), 900, 9, Vector2(0.7, 1.6), 6.0)


func _bloque(en: Vector3, tam: Vector3, mat: Material, giro := 0.0, solido := true) -> Node3D:
	var base: Node3D = StaticBody3D.new() if solido else Node3D.new()
	var mi := MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = tam
	mi.mesh = b
	mi.material_override = mat
	base.add_child(mi)
	if solido:
		var c := CollisionShape3D.new()
		var f := BoxShape3D.new()
		f.size = tam
		c.shape = f
		base.add_child(c)
	add_child(base)
	base.position = en
	base.rotation.y = giro
	return base


func _casa(en: Vector3, ancho: float, fondo: float, alto_: float, pared: Material, techo: Material, luz: Color) -> void:
	# módulo de casa: tres paredes, frente con puerta, techo a dos aguas y una luz adentro que sirve de faro
	var madera := _mat(Color(0.22, 0.15, 0.09), 0.85, 0.0, 0.8)
	_bloque(en + Vector3(0, alto_ / 2, fondo / 2), Vector3(ancho, alto_, 0.25), pared)
	for s in [-1.0, 1.0]:
		_bloque(en + Vector3(s * ancho / 2, alto_ / 2, 0), Vector3(0.25, alto_, fondo), pared)
		_bloque(en + Vector3(s * (ancho / 2 - ancho * 0.17), alto_ / 2, -fondo / 2), Vector3(ancho * 0.34, alto_, 0.25), pared)
		var agua := _bloque(en + Vector3(s * ancho * 0.28, alto_ + ancho * 0.17, 0), Vector3(ancho * 0.68, 0.14, fondo + 0.7), techo, 0.0, false)
		agua.rotation.z = -s * 0.52
		for k in [-1.0, 1.0]:
			_bloque(en + Vector3(s * ancho / 2, alto_ / 2, k * fondo / 2), Vector3(0.34, alto_ + 0.1, 0.34), madera)
	_bloque(en + Vector3(0, alto_ - 0.2, -fondo / 2), Vector3(ancho * 0.34, 0.4, 0.3), madera, 0.0, false)
	var o := OmniLight3D.new()
	o.light_color = luz
	o.light_energy = 2.5
	o.omni_range = 9.0
	o.shadow_enabled = true
	o.position = en + Vector3(0, alto_ * 0.75, 0)
	add_child(o)


func _cerco(centro: Vector3, lado: float) -> void:
	var madera := _mat(Color(0.28, 0.20, 0.12), 0.9, 0.0, 0.9)
	var r := RandomNumberGenerator.new()
	r.seed = 77
	for cara in 4:
		var g := cara * PI / 2
		for i in int(lado / 2.0):
			var t := -lado / 2 + 1.0 + i * 2.0
			var p := centro + Vector3(cos(g) * t - sin(g) * lado / 2, 0, sin(g) * t + cos(g) * lado / 2)
			p.y = altura(p.x, p.z)
			if cara == 0 and absf(t) < 2.5:
				continue                                          # el portón que quedó abierto
			_bloque(p + Vector3(0, 0.6, 0), Vector3(0.14, 1.2, 0.14), madera)
			for h in [0.45, 0.9]:
				if r.randf() > 0.12:
					var tabla := _bloque(p + Vector3(cos(g), 0, sin(g)) + Vector3(0, h, 0), Vector3(2.0, 0.11, 0.05), madera, -g, false)
					tabla.rotation.z = r.randf_range(-0.07, 0.07)


func _estructuras() -> void:
	var chapa := _mat(Color(0.36, 0.22, 0.17), 0.55, 0.65, 0.5)
	var tablas := _mat(Color(0.34, 0.25, 0.16), 0.9, 0.0, 0.7)
	var revoque := _mat(Color(0.55, 0.52, 0.44), 0.95, 0.0, 0.4)
	var hierro := _mat(Color(0.24, 0.21, 0.20), 0.5, 0.8, 0.6)
	_casa(punto("refugio"), 5.0, 4.0, 2.6, tablas, chapa, Color(1.0, 0.72, 0.4))
	_cerco(punto("corral"), 14.0)
	var m := punto("molino")
	for s in [-1.0, 1.0]:
		for k in [-1.0, 1.0]:
			var pata := _bloque(m + Vector3(s * 1.0, 3.5, k * 1.0), Vector3(0.14, 7.2, 0.14), hierro)
			pata.rotation = Vector3(k * 0.11, 0, -s * 0.11)
	for i in 10:
		var aspa := _bloque(m + Vector3(0, 7.3, -0.3), Vector3(0.28, 1.7, 0.04), chapa, 0.0, false)
		aspa.rotation.z = TAU * i / 10.0
		aspa.translate_object_local(Vector3(0, 1.0, 0))
	_casa(m + Vector3(CASA_MOLINO.x, 0, CASA_MOLINO.y), 4.0, 5.0, 2.8, revoque, chapa, Color(0.8, 0.85, 1.0))
	var e := punto("estacion")
	_casa(e + Vector3(0, 0, 8.0), 11.0, 6.0, 3.4, revoque, chapa, Color(0.55, 1.0, 0.6))
	for i in 6:
		var a := TAU * i / 6.0
		var p := e + Vector3(cos(a) * 9.0, 0, sin(a) * 6.0 - 1.0)
		p.y = altura(p.x, p.z)
		_bloque(p + Vector3(0, 0.55, 0), Vector3(1.3, 1.1, 0.9), hierro if i % 2 == 0 else tablas, a)


func soltar(en: Vector3, que: String) -> void:
	if que == "municion" and juego.sin_municion:
		return                                                        # control: en esta corrida no existe ni una bala
	var a := Area3D.new()
	a.collision_mask = 2
	var c := CollisionShape3D.new()
	var s := SphereShape3D.new()
	s.radius = 0.9
	c.shape = s
	a.add_child(c)
	var color: Color = {"municion": Color(0.9, 0.7, 0.2), "venda": Color(0.9, 0.25, 0.22), "chatarra": Color(0.45, 0.7, 0.85)}.get(que, Color.WHITE)
	var mi := MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = Vector3(0.28, 0.18, 0.2)
	mi.mesh = b
	var m := _mat(color, 0.4, 0.3)
	m.emission_enabled = true
	m.emission = color
	m.emission_energy_multiplier = 0.6
	mi.material_override = m
	a.add_child(mi)
	add_child(a)
	a.position = Vector3(en.x, altura(en.x, en.z) + 0.35, en.z)
	a.body_entered.connect(func(cuerpo):
		if cuerpo == juego.jugadora:
			juego.jugadora.tomar(que)
			a.queue_free())
	_objetos.append(a)


func objeto_cerca(de: Vector3, alcance: float, salvo: Array = []) -> Variant:
	var mejor: Variant = null
	for o in _objetos:
		if is_instance_valid(o) and not o.is_queued_for_deletion() and not o.position in salvo and o.position.distance_to(de) < alcance:
			alcance = o.position.distance_to(de)
			mejor = o.position
	return mejor


func trazo(a: Vector3, b: Vector3, color: Color, grosor: float) -> void:
	var largo := a.distance_to(b)
	if largo < 0.1:
		return
	var mi := MeshInstance3D.new()
	var c := BoxMesh.new()
	c.size = Vector3(grosor, grosor, largo)
	mi.mesh = c
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = color
	m.emission_enabled = true
	m.emission = color
	m.emission_energy_multiplier = 3.0
	mi.material_override = m
	add_child(mi)
	mi.look_at_from_position((a + b) / 2, b, Vector3.UP if absf(a.direction_to(b).y) < 0.98 else Vector3.RIGHT)
	get_tree().create_timer(0.07).timeout.connect(mi.queue_free)


func chispas(en: Vector3, color: Color, cuantas := 10) -> void:
	var p := CPUParticles3D.new()
	p.amount = cuantas
	p.one_shot = true
	p.explosiveness = 0.95
	p.lifetime = 0.5
	p.direction = Vector3.UP
	p.spread = 80.0
	p.initial_velocity_min = 1.0
	p.initial_velocity_max = 3.5
	p.gravity = Vector3(0, -9, 0)
	var m := SphereMesh.new()
	m.radius = 0.025
	m.height = 0.05
	m.material = _mat(color, 0.35)
	p.mesh = m
	add_child(p)
	p.position = en
	p.emitting = true
	get_tree().create_timer(1.0).timeout.connect(p.queue_free)
