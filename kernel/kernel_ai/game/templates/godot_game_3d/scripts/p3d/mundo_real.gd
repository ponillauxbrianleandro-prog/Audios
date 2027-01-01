class_name MundoReal
extends RefCounted
## El mundo realista: cielo, sol, terreno, agua, bosque, rocas, pasto y vida. Usa lo que Kernel preparó en res://art/mundo/.

const BASE := "res://art/mundo/"
const SECTOR := 22.0
static var _mallas := {}
static var _materiales := {}


static func disponible() -> bool:
	return FileAccess.file_exists(BASE + "catalogo.json")


static func catalogo() -> Dictionary:
	return JSON.parse_string(FileAccess.get_file_as_string(BASE + "catalogo.json"))


static func rico() -> bool:
	return RenderingServer.get_current_rendering_method() != "gl_compatibility"


static func build(root: Node3D, data: Dictionary) -> Dictionary:
	var cat := catalogo()
	environment(root, cat)
	var terrain := terreno(data)
	root.add_child(terrain)
	agua(root, data)
	vegetacion(root, data, cat)
	vida(root, data)
	sonido(root)
	var ciclo := CicloLuz.new()
	ciclo.name = "CicloLuz"
	ciclo.sol = root.get_node("Sun")
	ciclo.env = (root.get_node("Env") as WorldEnvironment).environment
	root.add_child(ciclo)
	return {"terrain": terrain}


static func sonido(root: Node3D) -> void:
	if not ResourceLoader.exists(BASE + "ambiente.wav"):
		return
	var onda := (load(BASE + "ambiente.wav") as AudioStreamWAV).duplicate() as AudioStreamWAV
	onda.loop_mode = AudioStreamWAV.LOOP_FORWARD
	onda.loop_begin = 0
	onda.loop_end = int(onda.get_length() * onda.mix_rate)
	var p := AudioStreamPlayer.new()
	p.name = "Ambiente"
	p.stream = onda
	p.bus = "SFX"
	p.volume_db = -6.0
	p.autoplay = true
	root.add_child(p)


static func environment(root: Node3D, cat: Dictionary) -> void:
	var env := Environment.new()
	var sky := Sky.new()
	var extra: Dictionary = cat.get("_", {})
	var sol := Vector3(0.45, 0.62, 0.35)
	var color_sol := Color(1.0, 0.95, 0.86)
	if extra.has("cielo"):
		var m := PanoramaSkyMaterial.new()
		m.panorama = load(BASE + str(extra.cielo.archivo))
		sky.sky_material = m
		var d: Array = extra.cielo.direccion
		sol = Vector3(d[0], maxf(d[1], 0.3), d[2])
		color_sol = Color(extra.cielo.color[0], extra.cielo.color[1], extra.cielo.color[2]).lerp(Color.WHITE, 0.35)
	else:
		var p := PhysicalSkyMaterial.new()
		p.turbidity = 6.0
		sky.sky_material = p
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.9
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 1.15
	env.adjustment_enabled = true
	env.adjustment_saturation = 1.18
	env.adjustment_contrast = 1.06
	env.fog_enabled = true
	env.fog_light_color = Color(0.62, 0.71, 0.82)
	env.fog_density = 0.0032
	env.fog_aerial_perspective = 0.65
	env.fog_sky_affect = 0.0
	env.fog_sun_scatter = 0.25
	var metodo := RenderingServer.get_current_rendering_method()
	if metodo != "gl_compatibility":
		env.glow_enabled = true
		env.glow_intensity = 0.5
		env.glow_bloom = 0.05
		env.glow_hdr_threshold = 1.1
	if metodo == "forward_plus":
		env.ssao_enabled = true
		env.ssao_radius = 1.2
		env.ssao_intensity = 2.2
		env.ssil_enabled = true
		env.ssr_enabled = true
		env.volumetric_fog_enabled = true
		env.volumetric_fog_density = 0.006
		env.volumetric_fog_albedo = Color(0.85, 0.9, 1.0)
		env.volumetric_fog_anisotropy = 0.7
		env.volumetric_fog_length = 80.0
	var we := WorldEnvironment.new()
	we.name = "Env"
	we.environment = env
	root.add_child(we)
	var luz := DirectionalLight3D.new()
	luz.name = "Sun"
	luz.light_color = color_sol
	luz.light_energy = 1.7
	luz.light_angular_distance = 0.5
	luz.shadow_enabled = true
	luz.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	luz.directional_shadow_max_distance = 90.0
	luz.directional_shadow_blend_splits = true
	luz.shadow_bias = 0.06
	luz.shadow_normal_bias = 1.4
	root.add_child(luz)
	luz.look_at_from_position(Vector3.ZERO, -sol.normalized(), Vector3.UP)


static func _suelo(nombre: String) -> Texture2D:
	return load(BASE + "suelos/" + nombre + ".jpg")


static func terreno(data: Dictionary) -> StaticBody3D:
	var body := Terrain3D.build(data, false)
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/suelo_real.gdshader")
	for k in ["pasto", "bosque", "arena", "roca"]:
		mat.set_shader_parameter(k + "_c", _suelo(k + "_color"))
		mat.set_shader_parameter(k + "_n", _suelo(k + "_normal"))
	mat.set_shader_parameter("water_y", float(data.get("water_y", 0.0)))
	for mi in body.find_children("*", "MeshInstance3D", false, false):
		mi.material_override = mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	return body


static func agua(root: Node3D, data: Dictionary) -> void:
	var extent := float(int(data.res) - 1) * float(data.cell)
	var pm := PlaneMesh.new()
	pm.size = Vector2(extent * 8.0, extent * 8.0)
	pm.subdivide_width = 180
	pm.subdivide_depth = 180
	var ruido := FastNoiseLite.new()
	ruido.frequency = 0.02
	ruido.fractal_octaves = 4
	var tex := NoiseTexture2D.new()
	tex.noise = ruido
	tex.seamless = true
	tex.as_normal_map = true
	tex.bump_strength = 7.0
	tex.generate_mipmaps = true
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/agua_real.gdshader")
	mat.set_shader_parameter("olas", tex)
	var mi := MeshInstance3D.new()
	mi.name = "Water"
	mi.mesh = pm
	mi.material_override = mat
	mi.position.y = float(data.get("water_y", 0.0))
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(mi)


static func _material(origen: BaseMaterial3D, alto: float) -> Material:
	var nombre := origen.resource_name
	var tex := origen.albedo_texture
	var clave := "%s|%s|%.1f" % [nombre, tex.get_rid().get_id() if tex else 0, alto]
	if _materiales.has(clave):
		return _materiales[clave]
	var out: Material
	if nombre.begins_with("hoja") or nombre.begins_with("pasto"):
		var m := ShaderMaterial.new()
		m.shader = load("res://shaders/follaje.gdshader")
		m.set_shader_parameter("albedo_tex", tex)
		m.set_shader_parameter("altura", alto)
		m.set_shader_parameter("viento", 0.22 if alto > 2.0 else 0.09)
		if origen.normal_enabled and origen.normal_texture:
			m.set_shader_parameter("normal_tex", origen.normal_texture)
			m.set_shader_parameter("use_normal", true)
		out = m
	else:
		var s := origen.duplicate() as BaseMaterial3D
		s.roughness = 0.9
		s.cull_mode = BaseMaterial3D.CULL_DISABLED
		s.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
		s.distance_fade_mode = BaseMaterial3D.DISTANCE_FADE_PIXEL_DITHER
		s.distance_fade_min_distance = 0.8
		s.distance_fade_max_distance = 2.5
		out = s
	_materiales[clave] = out
	return out


static func _malla(pieza: Dictionary, archivo: String) -> Mesh:
	if _mallas.has(archivo):
		return _mallas[archivo]
	var escena: Node = (load(BASE + archivo) as PackedScene).instantiate()
	var mi: MeshInstance3D = escena.find_children("*", "MeshInstance3D", true, false)[0]
	var mesh: Mesh = mi.mesh.duplicate()
	for i in mesh.get_surface_count():
		var m := mi.mesh.surface_get_material(i) as BaseMaterial3D
		if m != null:
			mesh.surface_set_material(i, _material(m, float(pieza.alto)))
	escena.free()
	_mallas[archivo] = mesh
	return mesh


static func _sembrar(root: Node3D, pieza: Dictionary, xforms: Array, archivo: String, desde: float, hasta: float, sombra: bool) -> void:
	## Una MultiMesh por sector: lo lejano no se dibuja (o se cambia por la versión liviana).
	var sectores := {}
	for t in xforms:
		var k := Vector2i(floori(t.origin.x / SECTOR), floori(t.origin.z / SECTOR))
		if not sectores.has(k):
			sectores[k] = []
		sectores[k].append(t)
	var mesh := _malla(pieza, archivo)
	for k in sectores:
		var lista: Array = sectores[k]
		var centro := Vector3((k.x + 0.5) * SECTOR, lista[0].origin.y, (k.y + 0.5) * SECTOR)
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = mesh
		mm.instance_count = lista.size()
		for i in lista.size():
			var t: Transform3D = lista[i]
			t.origin -= centro
			mm.set_instance_transform(i, t)
		var mmi := MultiMeshInstance3D.new()
		mmi.multimesh = mm
		mmi.position = centro
		mmi.visibility_range_begin = desde
		mmi.visibility_range_end = hasta
		mmi.visibility_range_begin_margin = 3.0 if desde > 0.0 else 0.0
		mmi.visibility_range_end_margin = 3.0 if hasta > 0.0 else 0.0
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if sombra else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		root.add_child(mmi)


static func _poner(grupos: Dictionary, piezas: Array, idx: int, pos: Vector3, escala: float, giro: float, inclina: float = 0.0) -> void:
	var i := idx % piezas.size()
	var b := Basis(Vector3.UP, giro) * Basis(Vector3.RIGHT, inclina)
	var glb := str(piezas[i].glb)
	if not grupos.has(glb):
		grupos[glb] = {"pieza": piezas[i], "t": []}
	grupos[glb].t.append(Transform3D(b.scaled(Vector3.ONE * escala), pos))


static func vegetacion(root: Node3D, data: Dictionary, cat: Dictionary) -> void:
	var nodo := Node3D.new()
	nodo.name = "Vegetacion"
	root.add_child(nodo)
	var rng := RandomNumberGenerator.new()
	rng.seed = int(data.get("seed", 1)) * 977 + int(data.get("index", 1))
	var res := int(data.res)
	var cell := float(data.cell)
	var h := PackedFloat32Array(data.heights)
	var half := (res - 1) * cell / 2.0
	var agua_y := float(data.get("water_y", 0.0))
	var liviano := not rico() or OS.has_feature("mobile")
	var body := StaticBody3D.new()
	body.name = "Obstacles"
	body.collision_layer = 1
	body.collision_mask = 0
	var grupos := {}
	var pinos: Array = cat.get("pino", cat.get("frondoso", []))
	var frondosos: Array = cat.get("frondoso", pinos)
	for t in data.get("trees", []):
		var es_pino: bool = t.kind == "pine"
		var lista := pinos if es_pino else frondosos
		var idx := rng.randi() % lista.size()
		var pos := Vector3(float(t.x), float(t.y) - 0.08, float(t.z))
		_poner(grupos, lista, idx, pos, float(t.h) * 1.35 / float(lista[idx].alto), rng.randf() * TAU)
		var cs := CollisionShape3D.new()
		var cy := CylinderShape3D.new()
		cy.radius = float(t.trunk)
		cy.height = 3.0
		cs.shape = cy
		cs.position = pos + Vector3(0, 1.5, 0)
		body.add_child(cs)
		var matas: Array = cat.get("mata", [])
		for k in (0 if matas.is_empty() else 4):                      # sotobosque al pie de cada árbol
			var a := rng.randf() * TAU
			var x := pos.x + cos(a) * rng.randf_range(0.6, 2.4)
			var z := pos.z + sin(a) * rng.randf_range(0.6, 2.4)
			var m := rng.randi() % matas.size()
			_poner(grupos, matas, m, Vector3(x, Terrain3D.height_at(h, res, cell, x, z) - 0.04, z), rng.randf_range(0.45, 0.9) / maxf(0.15, float(matas[m].alto)), rng.randf() * TAU)
	var rocas: Array = cat.get("roca", [])
	for o in data.get("rocks", []):
		var r := float(o.r)
		var pos := Vector3(float(o.x), float(o.y) + r * 0.1, float(o.z))
		if not rocas.is_empty():
			var i := rng.randi() % rocas.size()
			_poner(grupos, rocas, i, pos, r * 1.15 / maxf(0.2, float(rocas[i].radio)), rng.randf() * TAU, rng.randf_range(-0.15, 0.15))
		var cs := CollisionShape3D.new()
		var sp := SphereShape3D.new()
		sp.radius = r * 0.9
		cs.shape = sp
		cs.position = Vector3(float(o.x), float(o.y) + r * 0.35, float(o.z))
		body.add_child(cs)
	root.add_child(body)
	var flores: Array = cat.get("flor", [])
	var helechos: Array = cat.get("mata", [])
	for f in data.get("tufts", []):
		var lista := flores if f.kind == "flower" else helechos
		if lista.is_empty():
			continue
		for k in (3 if f.kind == "flower" else 1):
			var i := rng.randi() % lista.size()
			var x := float(f.x) + rng.randf_range(-0.5, 0.5)
			var z := float(f.z) + rng.randf_range(-0.5, 0.5)
			var alto := rng.randf_range(0.28, 0.45) if f.kind == "flower" else rng.randf_range(0.4, 0.75)
			_poner(grupos, lista, i, Vector3(x, Terrain3D.height_at(h, res, cell, x, z) - 0.02, z), alto / maxf(0.08, float(lista[i].alto)), rng.randf() * TAU)
	var cesped: Array = cat.get("cesped", [])
	var pastizal: Array = cat.get("pastizal", [])
	var piedritas: Array = cat.get("roca", [])
	var paso := 1.1 if liviano else 0.5
	var z := -half + 0.3
	while z < half - 0.3:
		var x := -half + 0.3
		while x < half - 0.3:
			var px := x + rng.randf_range(-0.4, 0.4) * paso
			var pz := z + rng.randf_range(-0.4, 0.4) * paso
			x += paso
			var y := Terrain3D.height_at(h, res, cell, px, pz)
			if y - agua_y < 0.8:
				continue
			var dx := Terrain3D.height_at(h, res, cell, px + 0.5, pz) - y
			var dz := Terrain3D.height_at(h, res, cell, px, pz + 0.5) - y
			if sqrt(dx * dx + dz * dz) / 0.5 > 0.75:
				continue
			var mancha := 0.5 + 0.5 * sin(px * 0.21 + sin(pz * 0.13) * 2.0) * sin(pz * 0.19 - 0.6)
			if not cesped.is_empty() and rng.randf() < 0.45 + 0.55 * mancha:
				_poner(grupos, cesped, rng.randi(), Vector3(px, y - 0.03, pz), rng.randf_range(0.55, 0.9) + 0.4 * mancha, rng.randf() * TAU)
			if not pastizal.is_empty() and rng.randf() < 0.012:
				var i := rng.randi() % pastizal.size()
				_poner(grupos, pastizal, i, Vector3(px, y - 0.03, pz), rng.randf_range(0.35, 0.6) / maxf(0.1, float(pastizal[i].alto)), rng.randf() * TAU)
			if not piedritas.is_empty() and rng.randf() < 0.006:
				var i := rng.randi() % piedritas.size()
				_poner(grupos, piedritas, i, Vector3(px, y, pz), rng.randf_range(0.08, 0.28) / maxf(0.1, float(piedritas[i].radio)), rng.randf() * TAU)
		z += paso
	for glb in grupos:
		var p: Dictionary = grupos[glb].pieza
		var lista: Array = grupos[glb].t
		var bajo: bool = str(glb).begins_with("cesped") or str(glb).begins_with("pasto") or str(glb).begins_with("flor") or str(glb).begins_with("diente")
		if p.has("lejos"):
			var corte := 24.0 if liviano else 45.0
			_sembrar(nodo, p, lista, glb, 0.0, corte, true)
			_sembrar(nodo, p, lista, str(p.lejos), corte, 0.0, false)
		elif bajo:
			_sembrar(nodo, p, lista, glb, 0.0, 28.0 if liviano else 55.0, false)
		else:
			_sembrar(nodo, p, lista, glb, 0.0, 70.0, true)


static func vida(root: Node3D, data: Dictionary) -> void:
	## Polen y hojas que flotan, y pájaros que giran sobre la isla.
	var polen := CPUParticles3D.new()
	polen.name = "Polen"
	polen.amount = 220
	polen.lifetime = 9.0
	polen.preprocess = 9.0
	polen.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	polen.emission_box_extents = Vector3(28, 3, 28)
	polen.gravity = Vector3(0.12, -0.03, 0.05)
	polen.initial_velocity_min = 0.05
	polen.initial_velocity_max = 0.25
	polen.spread = 180.0
	var q := QuadMesh.new()
	q.size = Vector2(0.035, 0.035)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_color = Color(1.0, 0.94, 0.7, 0.55)
	m.albedo_texture = Props3D.glow_tex(Color.WHITE)
	q.material = m
	polen.mesh = q
	polen.position.y = 3.0
	root.add_child(polen)
	var aves := Bandada.new()
	aves.name = "Aves"
	aves.radio = float(int(data.res) - 1) * float(data.cell) * 0.32
	root.add_child(aves)


class CicloLuz extends Node:
	## La tarde avanza mientras se juega: el sol baja y se entibia, y la bruma toma su color.
	const DURA := 240.0
	var sol: DirectionalLight3D
	var env: Environment
	var t := 0.0
	var paso := 0.0
	var base: Basis
	var color: Color
	var niebla: Color
	var energia := 1.0

	func _ready() -> void:
		base = sol.basis
		color = sol.light_color
		niebla = env.fog_light_color
		energia = sol.light_energy

	func _process(delta: float) -> void:
		t = minf(DURA, t + delta)
		paso -= delta
		if paso > 0.0:
			return
		paso = 0.5                       # de a medio segundo: las sombras no tiemblan
		var k := smoothstep(0.0, 1.0, t / DURA)
		var horizontal := Vector3(base.z.x, 0.0, base.z.z).normalized()
		var lado := horizontal.cross(Vector3.UP).normalized()
		var altura := asin(clampf(base.z.y, -1.0, 1.0))
		var baja := maxf(0.0, altura - deg_to_rad(16.0)) * k
		sol.basis = Basis(Vector3.UP, 0.45 * k) * Basis(lado, -baja) * base
		sol.light_color = color.lerp(Color(1.0, 0.66, 0.40), k * 0.85)
		sol.light_energy = energia * lerpf(1.0, 0.85, k)
		env.fog_light_color = niebla.lerp(Color(0.86, 0.66, 0.52), k)
		env.ambient_light_energy = lerpf(0.9, 0.7, k)


class Bandada extends Node3D:
	var radio := 30.0
	var t := 0.0
	var aves: Array = []

	func _ready() -> void:
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		# silueta de ave: alas en punta con codo, cuerpo y cola
		var ala := [Vector2(0.0, -0.10), Vector2(0.28, -0.05), Vector2(0.62, 0.10), Vector2(0.30, 0.07), Vector2(0.06, 0.12)]
		for s in [-1.0, 1.0]:
			for i in range(1, ala.size() - 1):
				for p in [ala[0], ala[i], ala[i + 1]]:
					st.set_uv(Vector2(absf(p.x), 0))
					st.add_vertex(Vector3(p.x * s, 0, p.y))
		for p in [Vector2(-0.04, 0.08), Vector2(0.04, 0.08), Vector2(0.0, 0.30)]:
			st.set_uv(Vector2.ZERO)
			st.add_vertex(Vector3(p.x, 0, p.y))
		var mesh := st.commit()
		var sh := Shader.new()
		sh.code = "shader_type spatial; render_mode cull_disabled, unshaded; uniform float fase; void vertex() { VERTEX.y += UV.x * sin(TIME * 7.0 + fase) * 0.45; } void fragment() { ALBEDO = vec3(0.03); }"
		for i in 9:
			var mi := MeshInstance3D.new()
			mi.mesh = mesh
			var mat := ShaderMaterial.new()
			mat.shader = sh
			mat.set_shader_parameter("fase", i * 1.7)
			mi.material_override = mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			add_child(mi)
			aves.append(mi)

	func _process(delta: float) -> void:
		t += delta
		for i in aves.size():
			var a := t * 0.11 + i * 0.23 + sin(i * 3.1) * 0.6
			var r := radio + sin(i * 5.3) * 6.0
			aves[i].position = Vector3(cos(a) * r, 16.0 + sin(t * 0.5 + i) * 1.4 + (i % 3) * 1.3, sin(a) * r)
			aves[i].rotation.y = -a + PI
