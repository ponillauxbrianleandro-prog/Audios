extends RefCounted
## T1 · escena «tiempo detenido»: una calle mojada de noche, la espadachina corta a un robot corpulento mientras otro salta
## desde atrás y un dron dispara; todo queda congelado en el aire (lluvia, esquirlas, chispas, estela del tajo).
## build(host, args, report) arma la escena; update(st, t) la pone en el instante t del clip (t = T_STOP → la imagen fija).

const TS := preload("res://timestop.gd")
const POST := preload("res://shaders/post.gdshader")
const TRAIL := preload("res://shaders/trail.gdshader")
const RING := preload("res://shaders/ring.gdshader")
const TOWER := preload("res://shaders/tower.gdshader")

# ----------------------------------------------------------------------------- línea de tiempo del clip (segundos)
const T_STOP := 3.2        # el golpe llega al contacto y el tiempo se detiene
const T_ORBIT := 4.6       # duración de la cámara de «bullet time» tras la detención
const T_FADE := 0.8
const T_STILL := T_STOP + 0.35   # instante de la imagen fija: el fogonazo ya se apagó, la onda apenas empieza
const T_END := T_STOP + T_ORBIT + T_FADE

# ----------------------------------------------------------------------------- composición (coordenadas de Godot, metros)
const HERO_POS := Vector3(2.5, 0.6, 1.1)
const HERO_YAW := -76.0                                # mira hacia -X (izquierda de cuadro); su costado izquierdo da a la cámara
const HERO_BACK := Vector3(1.25, -0.42, -0.55)         # de dónde viene (desfase al inicio del clip)
const BRUTE_YAW := 74.0
const BRUTE_BACK := Vector3(0.55, 0.0, 0.0)
const RUSHER_POS := Vector3(4.2, 0.45, -3.0)
const RUSHER_YAW := -70.0
const RUSHER_BACK := Vector3(2.2, -0.9, -0.3)
const DRONE_POS := Vector3(4.4, 3.05, -2.2)
const DRONE_BACK := Vector3(-1.6, 0.5, -1.0)

# cámara de la imagen fija: coordenadas esféricas alrededor del héroe
const CAM_AZ := 16.0       # grados desde +Z hacia +X
const CAM_EL := -2.5
const CAM_DIST := 4.4
const CAM_FOV := 46.0
const CAM_ROLL := -3.0
const LOOK_BIAS := Vector3(-0.35, 0.12, 0.0)


# ----------------------------------------------------------------------------- utilidades
static func _rng(seed_: int) -> RandomNumberGenerator:
	var r := RandomNumberGenerator.new()
	r.seed = seed_
	return r


static func _json(path: String) -> Dictionary:
	var d = JSON.parse_string(FileAccess.get_file_as_string(path))
	return d if d is Dictionary else {}


static func _v3(a) -> Vector3:
	return Vector3(a[0], a[1], a[2])


static func _std(col: Color, rough := 0.6, metal := 0.0, emit := Color(0, 0, 0), emit_e := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.roughness = rough
	m.metallic = metal
	if emit_e > 0.0:
		m.emission_enabled = true
		m.emission = emit
		m.emission_energy_multiplier = emit_e
	return m


static func _unshaded(col: Color, energy := 1.0, additive := true) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color(col.r * energy, col.g * energy, col.b * energy, col.a)
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	if additive:
		m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.vertex_color_use_as_albedo = true
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	return m


static func _find(root: Node, cls: String) -> Node:
	var a := root.find_children("*", cls, true, false)
	return a[0] if not a.is_empty() else null


## punto de reposo (espacio del esqueleto) llevado a la pose actual del hueso
static func _posed(sk: Skeleton3D, bone: String, p_rest: Vector3) -> Vector3:
	var i := sk.find_bone(bone)
	var g := sk.get_bone_global_pose(i) * sk.get_bone_global_rest(i).affine_inverse()
	return sk.global_transform * (g * p_rest)


# ----------------------------------------------------------------------------- entorno, luces, cámara
static func _environment(host: Node3D, fog_k: float) -> Environment:
	var e := Environment.new()
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color(0.02, 0.03, 0.10)
	sm.sky_horizon_color = Color(0.36, 0.17, 0.40)
	sm.sky_curve = 0.14
	sm.ground_horizon_color = Color(0.20, 0.10, 0.28)
	sm.ground_bottom_color = Color(0.02, 0.02, 0.05)
	sm.sun_angle_max = 0.0
	sky.sky_material = sm
	e.background_mode = Environment.BG_SKY
	e.sky = sky
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.22, 0.27, 0.52)
	e.ambient_light_energy = 0.5
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.tonemap_exposure = 1.0
	e.tonemap_white = 6.0
	e.glow_enabled = true
	e.glow_intensity = 1.0
	e.glow_strength = 1.0
	e.glow_bloom = 0.04
	e.glow_hdr_threshold = 0.9
	e.glow_hdr_scale = 2.0
	e.glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN
	e.ssao_enabled = true
	e.ssao_radius = 0.9
	e.ssao_intensity = 1.6
	e.ssr_enabled = true
	e.ssr_max_steps = 96
	e.ssr_fade_in = 0.1
	e.ssr_fade_out = 1.6
	e.ssr_depth_tolerance = 0.25
	e.fog_enabled = true
	e.fog_light_color = Color(0.20, 0.15, 0.34)
	e.fog_density = 0.010 * fog_k
	e.fog_aerial_perspective = 0.5
	e.fog_sky_affect = 0.35
	e.volumetric_fog_enabled = true
	e.volumetric_fog_density = 0.018 * fog_k
	e.volumetric_fog_albedo = Color(0.75, 0.8, 1.0)
	e.volumetric_fog_emission = Color(0.05, 0.04, 0.10)
	e.volumetric_fog_emission_energy = 1.0
	e.volumetric_fog_anisotropy = 0.35
	e.volumetric_fog_length = 48.0
	e.volumetric_fog_detail_spread = 2.0
	e.adjustment_enabled = true
	e.adjustment_contrast = 1.05
	e.adjustment_saturation = 1.12
	var we := WorldEnvironment.new()
	we.environment = e
	host.add_child(we)
	return e


static func _omni(host: Node3D, pos: Vector3, col: Color, energy: float, rng_: float, vol := 1.0, shadow := false) -> OmniLight3D:
	var l := OmniLight3D.new()
	l.position = pos
	l.light_color = col
	l.light_energy = energy
	l.omni_range = rng_
	l.omni_attenuation = 1.3
	l.light_volumetric_fog_energy = vol
	l.shadow_enabled = shadow
	host.add_child(l)
	return l


static func _lights(host: Node3D, st: Dictionary, world: Dictionary) -> void:
	# luna fría desde atrás-izquierda (contraluz) y llave rosada/fría desde el lado de la cámara
	var moon := DirectionalLight3D.new()
	moon.rotation_degrees = Vector3(-38, 210, 0)
	moon.light_color = Color(0.55, 0.70, 1.0)
	moon.light_energy = 0.55
	moon.shadow_enabled = true
	moon.directional_shadow_max_distance = 30.0
	moon.light_volumetric_fog_energy = 0.6
	host.add_child(moon)
	var key := DirectionalLight3D.new()
	key.rotation_degrees = Vector3(-30, 24, 0)
	key.light_color = Color(1.0, 0.78, 0.92)
	key.light_energy = 0.75
	key.shadow_enabled = true
	key.directional_shadow_max_distance = 26.0
	key.light_volumetric_fog_energy = 0.3
	host.add_child(key)
	st["key"] = key
	var sign_p := _v3(world.get("sign", [2.9, 4.5, -5.9]))
	st["lights"] = {}
	st["lights"]["sign"] = _omni(host, sign_p + Vector3(0, -0.4, 1.6), Color(1.0, 0.22, 0.62), 3.2, 10.0)
	st["lights"]["alley"] = _omni(host, Vector3(-4.6, 3.2, -3.0), Color(0.15, 0.85, 1.0), 2.4, 10.0)
	var lamp_p := _v3(world.get("lamp_head", [4.7, 5.4, -3.7])) + Vector3(0, 0.16, 0)
	var sp := SpotLight3D.new()
	sp.position = lamp_p
	sp.rotation_degrees = Vector3(-90, 0, 0)
	sp.light_color = Color(1.0, 0.80, 0.52)
	sp.light_energy = 6.0
	sp.spot_range = 13.0
	sp.spot_angle = 48.0
	sp.spot_attenuation = 0.8
	sp.shadow_enabled = true
	sp.light_volumetric_fog_energy = 1.4
	host.add_child(sp)
	st["lights"]["lamp"] = sp


# ----------------------------------------------------------------------------- materiales del escenario
static func _wet_normal(size := 256) -> ImageTexture:
	var n := FastNoiseLite.new()
	n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	n.frequency = 0.035
	n.fractal_octaves = 4
	var img := n.get_seamless_image(size, size, false, false, 0.1, true)
	img.bump_map_to_normal_map(3.0)
	return ImageTexture.create_from_image(img)


static func _env_role(mat_name: String) -> String:
	return mat_name.substr(mat_name.find("_") + 1) if mat_name.contains("_") else mat_name


const FLAT_ROLES := ["win_warm", "win_cool", "neon_pink", "neon_cyan", "lamp", "glow_panel", "glow_panel2", "moon"]


static func _style_env(root: Node, nrm: ImageTexture) -> Dictionary:
	var counts := {"pbr": 0, "toon": 0, "tower": 0}
	for mi in root.find_children("*", "MeshInstance3D", true, false):
		var mesh: Mesh = mi.mesh
		if mesh == null:
			continue
		for i in mesh.get_surface_count():
			var src: Material = mi.get_active_material(i)
			if src == null or not (src is BaseMaterial3D):
				continue
			var role := _env_role(String(src.resource_name))
			var b: BaseMaterial3D = src
			var m: Material = null
			match role:
				"asphalt", "sidewalk", "curb", "paint", "puddle":
					var s := StandardMaterial3D.new()
					s.albedo_color = b.albedo_color
					s.metallic_specular = 0.9
					s.roughness = {"asphalt": 0.34, "sidewalk": 0.42, "curb": 0.5, "paint": 0.4, "puddle": 0.03}[role]
					s.metallic = {"asphalt": 0.25, "sidewalk": 0.1, "curb": 0.0, "paint": 0.0, "puddle": 0.0}[role]
					if role == "puddle":
						s.albedo_color = Color(0.07, 0.08, 0.15)
						s.metallic = 0.0
					if role == "asphalt" or role == "sidewalk":
						s.normal_enabled = true
						s.normal_texture = nrm
						s.normal_scale = 0.3 if role == "asphalt" else 0.2
						s.uv1_triplanar = true
						s.uv1_world_triplanar = true
						s.uv1_scale = Vector3(0.22, 0.22, 0.22)
					m = s
					counts["pbr"] += 1
				_:
					var t := ShaderMaterial.new()
					if role == "tower":
						t.shader = TOWER
						counts["tower"] += 1
					else:
						t.shader = TS.TOON
						t.set_shader_parameter("albedo", b.albedo_color)
						t.set_shader_parameter("rim_strength", 0.0)
						if b.emission_enabled:
							t.set_shader_parameter("emission_color", b.emission)
							t.set_shader_parameter("emission_energy", b.emission_energy_multiplier)
						if role in FLAT_ROLES or b.emission_enabled:
							t.set_shader_parameter("flat_amount", 1.0)
							t.set_shader_parameter("unlit", 1.0)
						if role == "metal" or role == "pipe" or role == "shutter":
							t.set_shader_parameter("gloss", 0.7)
							t.set_shader_parameter("gloss_size", 0.96)
						counts["toon"] += 1
					m = t
			mi.set_surface_override_material(i, m)
	return counts


# ----------------------------------------------------------------------------- personajes
static func _char(host: Node3D, nm: String, pos: Vector3, yaw: float, outline: float) -> Dictionary:
	var root: Node3D = TS.load_glb("res://assets/%s.glb" % nm)
	host.add_child(root)
	root.position = pos
	root.rotation_degrees.y = yaw
	var n: int = TS.toonify(root, outline, {}, 0.2)
	var info: Dictionary = TS.animate(root, "start")
	return {"root": root, "ap": _find(root, "AnimationPlayer"), "sk": _find(root, "Skeleton3D"), "len": float(info.get("length", 0.5833)), "surfaces": n}


static func _set_act(c: Dictionary, p: float) -> void:
	var ap: AnimationPlayer = c["ap"]
	if ap == null:
		return
	ap.seek(clampf(p, 0.0, 1.0) * float(c["len"]), true)
	ap.advance(0.0)


# ----------------------------------------------------------------------------- efectos
static func _star_texture() -> ImageTexture:
	var n := 256
	var img := Image.create(n, n, false, Image.FORMAT_RGBA8)
	for y in n:
		for x in n:
			var p := Vector2((x + 0.5) / n - 0.5, (y + 0.5) / n - 0.5) * 2.0
			var r := p.length()
			var a := atan2(p.y, p.x)
			var spikes := pow(absf(cos(a * 4.0 + 0.35)), 24.0) * 0.9 + pow(absf(cos(a * 9.0 + 1.1)), 60.0) * 0.45
			var fall := exp(-r * 4.2)
			var v := clampf(fall * (0.55 + spikes * 2.4) + exp(-r * r * 38.0) * 1.2, 0.0, 1.0)
			v *= 1.0 - smoothstep(0.82, 1.0, r)
			img.set_pixel(x, y, Color(1.0, 0.9 - 0.25 * r, 0.65 - 0.4 * r, v))
	return ImageTexture.create_from_image(img)


## cinta barrida por la hoja entre t0 y t1 del tajo (posiciones del héroe ya en el mundo)
static func _trail_mesh(keys: Dictionary, st: Dictionary, t0: float, t1: float, inner: float) -> ArrayMesh:
	var samples: Array = keys["samples"]
	var tips: Array[Vector3] = []
	var inns: Array[Vector3] = []
	var hero_yaw := deg_to_rad(HERO_YAW)
	var basis := Basis(Vector3.UP, hero_yaw)
	for s in samples:
		var t := float(s["t"])
		if t < t0 or t > t1:
			continue
		var q := clampf(t / float(keys.get("length", 0.5833)), 0.0, 1.0)
		var origin: Vector3 = HERO_POS + HERO_BACK * (1.0 - q)
		var tip: Vector3 = origin + basis * _v3(s["tip"])
		var base: Vector3 = origin + basis * _v3(s["base"])
		tips.append(tip)
		inns.append(base.lerp(tip, 1.0 - inner))
	# Catmull-Rom ×4 para suavizar el arco
	var pts_t: Array[Vector3] = []
	var pts_i: Array[Vector3] = []
	var n := tips.size()
	for i in range(n - 1):
		for k in 4:
			var w := float(k) / 4.0
			var a: Vector3 = tips[maxi(i - 1, 0)]
			var d: Vector3 = tips[mini(i + 2, n - 1)]
			pts_t.append(tips[i].cubic_interpolate(tips[i + 1], a, d, w))
			var a2: Vector3 = inns[maxi(i - 1, 0)]
			var d2: Vector3 = inns[mini(i + 2, n - 1)]
			pts_i.append(inns[i].cubic_interpolate(inns[i + 1], a2, d2, w))
	pts_t.append(tips[n - 1])
	pts_i.append(inns[n - 1])
	var verts := PackedVector3Array()
	var uvs := PackedVector2Array()
	var idx := PackedInt32Array()
	var m := pts_t.size()
	for i in m:
		var u := float(i) / float(m - 1)
		verts.append(pts_t[i])
		uvs.append(Vector2(u, 0.0))
		verts.append(pts_i[i])
		uvs.append(Vector2(u, 1.0))
	for i in range(m - 1):
		var a := i * 2
		idx.append_array([a, a + 1, a + 2, a + 1, a + 3, a + 2])
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = verts
	arr[Mesh.ARRAY_TEX_UV] = uvs
	arr[Mesh.ARRAY_INDEX] = idx
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return mesh


static func _plane_ring(host: Node3D, pos: Vector3, normal: Vector3, size: float, col: Color, radius: float, width: float, energy: float) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(size, size)
	mi.mesh = pm
	var m := ShaderMaterial.new()
	m.shader = RING
	m.set_shader_parameter("color", col)
	m.set_shader_parameter("radius", radius)
	m.set_shader_parameter("width", width)
	m.set_shader_parameter("energy", energy)
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF   # un plano translúcido NO debe proyectar sombra opaca
	host.add_child(mi)
	mi.position = pos
	# el plano mira a +Y: se gira para que su normal sea `normal`
	mi.basis = Basis(Quaternion(Vector3.UP, normal.normalized()))
	return mi


static func _rain(host: Node3D, count: int, vol_min: Vector3, vol_max: Vector3, seed_: int) -> Dictionary:
	var r := _rng(seed_)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	var bm := BoxMesh.new()
	bm.size = Vector3(0.0045, 0.34, 0.0045)
	mm.mesh = bm
	mm.instance_count = count
	var base: Array[Vector3] = []
	var scl: Array[float] = []
	var tilt := deg_to_rad(9.0)
	var fall := Vector3(sin(tilt), -cos(tilt), 0.08).normalized()
	var cols := [Color(0.70, 0.84, 1.0), Color(0.70, 0.84, 1.0), Color(0.70, 0.84, 1.0), Color(1.0, 0.55, 0.85), Color(0.5, 0.95, 1.0), Color(1.0, 0.8, 0.55)]
	for i in count:
		var p := Vector3(r.randf_range(vol_min.x, vol_max.x), r.randf_range(vol_min.y, vol_max.y), r.randf_range(vol_min.z, vol_max.z))
		base.append(p)
		var s := r.randf_range(0.5, 1.6)
		scl.append(s)
		var b := Basis(Quaternion(Vector3.UP, -fall)).scaled(Vector3(1.0, s, 1.0))
		mm.set_instance_transform(i, Transform3D(b, p))
		var c: Color = cols[r.randi() % cols.size()]
		c.a = r.randf_range(0.2, 0.55)
		mm.set_instance_color(i, c)
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.material_override = _unshaded(Color(1, 1, 1, 1), 1.15, true)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	host.add_child(mi)
	return {"mm": mm, "base": base, "scale": scl, "fall": fall, "ymin": vol_min.y, "ymax": vol_max.y}


static func _sparks(host: Node3D, center: Vector3, face: Vector3, count: int, seed_: int) -> Dictionary:
	var r := _rng(seed_)
	var xf: Array = []
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	var bm := BoxMesh.new()
	bm.size = Vector3(0.011, 0.22, 0.011)
	mm.mesh = bm
	mm.instance_count = count
	for i in count:
		# direcciones en un cono centrado en `face` (hacia donde sale la energía del golpe) con dispersión grande
		var d := (face + Vector3(r.randfn(0, 0.85), r.randfn(0, 0.65), r.randfn(0, 0.85))).normalized()
		var rad := r.randf_range(0.25, 2.1)
		var p := center + d * rad
		var len_ := r.randf_range(0.5, 2.2) * (0.4 + 0.6 * (1.0 - rad / 2.4))
		var b := Basis(Quaternion(Vector3.UP, d)).scaled(Vector3(1.0, len_, 1.0))
		mm.set_instance_transform(i, Transform3D(b, p))
		xf.append(Transform3D(b, p))
		var hot := r.randf()
		mm.set_instance_color(i, Color(1.0, 0.55 + 0.4 * hot, 0.2 + 0.5 * hot * hot, 1.0))
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.material_override = _unshaded(Color(1, 1, 1, 1), 1.7, true)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	host.add_child(mi)
	return {"node": mi, "mm": mm, "xf": xf}


# ----------------------------------------------------------------------------- construcción
static func build(host: Node3D, args: Dictionary, report: Dictionary) -> Dictionary:
	var st := {}
	var H: float = float(args.get("height", "1080"))
	var outline := 3.0 * (H / 1080.0) if args.has("height") else float(args.get("outline", "3.0"))
	var fog_k := float(args.get("fog", "1.0"))
	var world := _json("res://assets/world.json")
	var keys := _json("res://assets/hero_keys.json")
	keys["length"] = float(keys.get("frames", 14) - 1) / float(keys.get("fps", 24))
	st["keys"] = keys
	_environment(host, fog_k)
	_lights(host, st, world)

	# --- escenario
	var env_root: Node = TS.load_glb("res://assets/env.glb")
	host.add_child(env_root)
	report["env"] = _style_env(env_root, _wet_normal())
	var sky_root: Node = TS.load_glb("res://assets/skyline.glb")
	host.add_child(sky_root)
	for mi in sky_root.find_children("*", "MeshInstance3D", true, false):
		var mesh: Mesh = mi.mesh
		for i in mesh.get_surface_count():
			var src: Material = mi.get_active_material(i)
			var role := _env_role(String(src.resource_name))
			var t := ShaderMaterial.new()
			if role == "moon":
				t.shader = TS.TOON
				t.set_shader_parameter("albedo", Color(1.0, 0.96, 0.85))
				t.set_shader_parameter("emission_color", Color(1.0, 0.95, 0.8))
				t.set_shader_parameter("emission_energy", 2.0)
				t.set_shader_parameter("flat_amount", 1.0)
				t.set_shader_parameter("rim_strength", 0.0)
			else:
				t.shader = TOWER
			mi.set_surface_override_material(i, t)

	# --- personajes (pose final = instante del contacto)
	var hero := _char(host, "hero", HERO_POS, HERO_YAW, outline)
	var brute := _char(host, "brute", Vector3.ZERO, BRUTE_YAW, outline)
	var rusher := _char(host, "rusher", RUSHER_POS, RUSHER_YAW, outline)
	var drone := _char(host, "drone", DRONE_POS, 0.0, outline)
	st["hero"] = hero
	st["brute"] = brute
	st["rusher"] = rusher
	st["drone"] = drone
	for c in [hero, brute, rusher, drone]:
		_set_act(c, 1.0)
	# el robot corpulento se coloca para que la punta de la hoja toque su peto
	var hr: Node3D = hero["root"]
	var tip_w: Vector3 = hr.to_global(_v3(keys["final"]["tip"]))
	var br: Node3D = brute["root"]
	var brute_sk: Skeleton3D = brute["sk"]
	var plate_rest := Vector3(0.0, 1.16, 0.215)    # centro del peto en reposo (espacio del esqueleto)
	br.position = Vector3.ZERO
	var plate_w := _posed(brute_sk, "chest", plate_rest)
	var face_dir := (br.global_transform.basis * Vector3(0, 0, 1)).normalized()
	br.position = tip_w - plate_w + face_dir * 0.03
	var base_pos := {"hero": HERO_POS, "brute": br.position, "rusher": RUSHER_POS, "drone": DRONE_POS}
	var back := {"hero": HERO_BACK, "brute": BRUTE_BACK, "rusher": RUSHER_BACK, "drone": DRONE_BACK}
	st["base_pos"] = base_pos
	st["back"] = back
	# el dron mira al héroe
	var dr: Node3D = drone["root"]
	var hero_head := hr.to_global(_v3(keys["final"]["head"]))
	var to_hero := (hero_head - DRONE_POS).normalized()
	dr.basis = Basis.looking_at(-to_hero, Vector3.UP).scaled(Vector3.ONE * 1.5)
	var rs: Node3D = rusher["root"]
	report["placement"] = {"tip": tip_w, "brute": br.position, "hero_head": hero_head}

	# --- luces vinculadas a la acción
	var mid_w: Vector3 = hr.to_global(_v3(keys["final"]["mid"]))
	var sword_l := _omni(host, mid_w, Color(0.25, 1.0, 0.92), 1.1, 3.5, 1.0)
	var flash_l := _omni(host, tip_w, Color(1.0, 0.68, 0.32), 3.0, 5.0, 1.0)
	var drone_l := _omni(host, DRONE_POS + to_hero * 0.5, Color(1.0, 0.25, 0.18), 1.6, 3.5, 1.0)
	var face_l := _omni(host, HERO_POS + Vector3(-1.2, 2.5, 3.0), Color(1.0, 0.88, 0.8), 1.7, 6.5, 0.4)
	st["lights"]["face"] = face_l
	st["face_pos"] = HERO_POS + Vector3(-1.2, 2.5, 3.0)
	st["lights"]["sword"] = sword_l
	st["lights"]["flash"] = flash_l
	st["lights"]["drone"] = drone_l
	st["hero_mid_local"] = _v3(keys["final"]["mid"])

	# --- estela del tajo
	var trail := MeshInstance3D.new()
	trail.mesh = _trail_mesh(keys, st, 0.2, float(keys["length"]), 0.2)
	var tm := ShaderMaterial.new()
	tm.shader = TRAIL
	trail.material_override = tm
	trail.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	host.add_child(trail)
	st["trail_mat"] = tm
	st["trail"] = trail

	# --- impacto: destello en estrella (quad con billboard aditivo), onda de choque y esquirlas
	var fx_on: bool = str(args.get("fx", "1")) == "1"
	var star := MeshInstance3D.new()
	var qm := QuadMesh.new()
	qm.size = Vector2(1.0, 1.0)
	star.mesh = qm
	var smat := StandardMaterial3D.new()
	smat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	smat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	smat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	smat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	smat.albedo_texture = _star_texture()
	smat.albedo_color = Color(1.5, 1.2, 0.9, 1.0)
	smat.cull_mode = BaseMaterial3D.CULL_DISABLED
	star.material_override = smat
	star.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	star.position = tip_w
	star.scale = Vector3.ONE * 1.5
	star.visible = fx_on
	host.add_child(star)
	st["star"] = star
	st["star_mat"] = smat
	var slash_dir := (tip_w - hr.to_global(_v3(keys["final"]["base"]))).normalized()
	var ring_a := _plane_ring(host, tip_w, face_dir, 3.2, Color(1.0, 0.85, 0.6), 0.5, 0.06, 3.0)
	var ring_b := _plane_ring(host, tip_w, face_dir, 3.2, Color(1.0, 0.5, 0.25), 0.7, 0.045, 2.0)
	var ring_g := _plane_ring(host, Vector3(tip_w.x, 0.03, tip_w.z), Vector3.UP, 7.0, Color(1.0, 0.7, 0.4), 0.45, 0.06, 2.2)
	st["rings"] = [ring_a, ring_b, ring_g]
	ring_g.visible = fx_on
	st["fx_on"] = fx_on
	ring_a.visible = fx_on
	ring_b.visible = fx_on
	st["tip_w"] = tip_w
	if fx_on:
		st["sparks"] = _sparks(host, tip_w, -face_dir, 70, 11)

	var fx_root: Node = TS.load_glb("res://assets/fx.glb")
	var shards: Array = []
	var splash_src: Mesh = null
	for mi in fx_root.find_children("*", "MeshInstance3D", true, false):
		var nm := String(mi.name)
		if nm.begins_with("Shard"):
			shards.append(mi)
		elif nm.begins_with("Splash"):
			splash_src = mi.mesh
	var r := _rng(5)
	var shard_list: Array = []
	for i in 22:
		var sh: MeshInstance3D = shards[i % shards.size()]
		var inst := MeshInstance3D.new()
		inst.mesh = sh.mesh
		var src: Material = sh.mesh.surface_get_material(0)
		var role := _env_role(String(src.resource_name)) if src != null else ""
		var mt := ShaderMaterial.new()
		mt.shader = TS.TOON
		var bm: BaseMaterial3D = src
		mt.set_shader_parameter("albedo", bm.albedo_color)
		if bm.emission_enabled:
			mt.set_shader_parameter("emission_color", bm.emission)
			mt.set_shader_parameter("emission_energy", bm.emission_energy_multiplier)
			mt.set_shader_parameter("flat_amount", 0.8)
		else:
			mt.set_shader_parameter("gloss", 0.8)
		inst.set_surface_override_material(0, mt)
		var d := (-face_dir + Vector3(r.randfn(0, 0.6), r.randfn(0.1, 0.5), r.randfn(0, 0.6))).normalized()
		inst.position = tip_w + d * r.randf_range(0.4, 2.3)
		inst.basis = Basis.from_euler(Vector3(r.randf() * TAU, r.randf() * TAU, r.randf() * TAU)).scaled(Vector3.ONE * r.randf_range(0.7, 2.4))
		host.add_child(inst)
		shard_list.append({"node": inst, "pos": inst.position, "basis": inst.basis})
	st["shards"] = shard_list

	# --- salpicaduras congeladas sobre el asfalto
	if splash_src != null:
		var wm := _std(Color(0.78, 0.9, 1.0, 0.4), 0.1, 0.0, Color(0.45, 0.75, 1.0), 0.45)
		wm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		for i in 11:
			var sp := MeshInstance3D.new()
			sp.mesh = splash_src
			sp.material_override = wm
			sp.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			var px := r.randf_range(-5.5, 6.5)
			var pz := r.randf_range(-2.2, 4.6)
			sp.position = Vector3(px, 0.012, pz)
			sp.rotation.y = r.randf() * TAU
			sp.scale = Vector3.ONE * r.randf_range(0.12, 0.26)
			host.add_child(sp)
			if i < 9:
				_plane_ring(host, Vector3(px, 0.02, pz), Vector3.UP, 7.5 * sp.scale.x, Color(0.6, 0.8, 1.0), 0.62, 0.1, 1.1)

	# --- bala del dron (congelada a medio camino)
	var bolt_pos := DRONE_POS.lerp(hero_head, 0.42)
	var bolt := Node3D.new()
	host.add_child(bolt)
	bolt.global_transform = Transform3D(Basis.looking_at(-to_hero, Vector3.UP), bolt_pos)
	for mi in fx_root.find_children("*", "MeshInstance3D", true, false):
		var nm := String(mi.name)
		if nm.begins_with("Bolt"):
			var c := MeshInstance3D.new()
			c.mesh = mi.mesh
			var b0: Material = mi.mesh.surface_get_material(0)
			var ub := _unshaded(Color(1, 1, 1, 1), 1.0, false)
			ub.albedo_color = (b0 as BaseMaterial3D).albedo_color if nm == "Bolt" else Color(1.0, 0.45, 0.28, 0.9)
			ub.albedo_color = Color(ub.albedo_color.r * 3.0, ub.albedo_color.g * 3.0, ub.albedo_color.b * 3.0, ub.albedo_color.a)
			ub.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED if nm == "Bolt" else BaseMaterial3D.TRANSPARENCY_ALPHA
			c.material_override = ub
			c.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			bolt.add_child(c)
	st["bolt"] = bolt

	# --- lluvia congelada
	st["rain"] = _rain(host, int(args.get("rain", "900")), Vector3(-9.0, 0.05, -5.5), Vector3(10.0, 8.6, 9.0), 3)
	st["rain_clock"] = 0.0

	# --- cámara y posproceso
	var cam := Camera3D.new()
	cam.current = true
	cam.near = 0.08
	cam.far = 400.0
	var attr := CameraAttributesPractical.new()
	attr.dof_blur_far_enabled = true
	attr.dof_blur_far_distance = 11.0
	attr.dof_blur_far_transition = 9.0
	attr.dof_blur_near_enabled = true
	attr.dof_blur_near_distance = 2.4
	attr.dof_blur_near_transition = 1.6
	attr.dof_blur_amount = 0.05
	cam.attributes = attr
	host.add_child(cam)
	host.cam = cam
	st["cam"] = cam
	st["attr"] = attr
	var cl := CanvasLayer.new()
	cl.layer = 10
	var rect := ColorRect.new()
	rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var pm := ShaderMaterial.new()
	pm.shader = POST
	rect.material = pm
	cl.add_child(rect)
	host.add_child(cl)
	st["post"] = pm
	st["focus"] = hr.to_global(_v3(keys["final"]["chest"]))
	# depuración: --hide=trail,bolt,sword,flash,lamp,sign,alley,drone,star,env,sky  (oculta elementos para aislar un defecto)
	for h in String(args.get("hide", "")).split(",", false):
		match h:
			"trail": (st["trail"] as Node3D).visible = false
			"bolt": (st["bolt"] as Node3D).visible = false
			"env": env_root.visible = false
			"sky": sky_root.visible = false
			"hero": (st["hero"]["root"] as Node3D).visible = false
			"flow", "body":
				for mi in (st["hero"]["root"] as Node3D).find_children("*", "MeshInstance3D", true, false):
					if String(mi.name).to_lower().contains("flow") == (h == "flow"):
						(mi as Node3D).visible = false
			"brute": (st["brute"]["root"] as Node3D).visible = false
			"rusher": (st["rusher"]["root"] as Node3D).visible = false
			"drone": (st["drone"]["root"] as Node3D).visible = false
			_:
				if st["lights"].has(h):
					(st["lights"][h] as Light3D).visible = false
	report["ok"] = true
	update(st, T_STILL)
	report["cam"] = {"pos": (st["cam"] as Camera3D).global_position, "focus": st["focus"], "fov": CAM_FOV}
	var scr := {}
	var cm := st["cam"] as Camera3D
	for nm in ["hero", "brute", "rusher", "drone"]:
		var rt: Node3D = st[nm]["root"]
		scr[nm] = cm.unproject_position(rt.global_position + Vector3(0, 0.9, 0))
	report["screen"] = scr
	return st


# ----------------------------------------------------------------------------- tiempo
static func _cam_pose(st: Dictionary, t: float) -> Dictionary:
	var focus: Vector3 = st["focus"]
	var k := clampf((t - T_STOP) / T_ORBIT, 0.0, 1.0)
	var e := k * k * (3.0 - 2.0 * k)                     # entrada y salida suaves
	var lead := clampf(t / T_STOP, 0.0, 1.0)             # empuje previo (dolly) hacia la toma fija
	var dist := CAM_DIST + (1.0 - lead) * 1.5 - e * 1.5
	var az := deg_to_rad(CAM_AZ + (1.0 - lead) * 10.0 - e * 66.0)
	var el := deg_to_rad(CAM_EL + (1.0 - lead) * 3.0 + e * 7.0)
	var pos := focus + dist * Vector3(sin(az) * cos(el), sin(el), cos(az) * cos(el))
	var look := focus + LOOK_BIAS * (1.0 - e * 0.55)
	return {"pos": pos, "look": look, "roll": CAM_ROLL * (1.0 - e), "dist": (pos - focus).length()}


static func update(st: Dictionary, t: float) -> void:
	var p := clampf(t / T_STOP, 0.0, 1.0)
	var after := maxf(t - T_STOP, 0.0)
	for nm in ["hero", "brute", "rusher", "drone"]:
		var c: Dictionary = st[nm]
		_set_act(c, p)
		var root: Node3D = c["root"]
		root.position = Vector3(st["base_pos"][nm]) + Vector3(st["back"][nm]) * (1.0 - p)
	# chispas y esquirlas nacen del punto de impacto en los últimos instantes (y quedan congeladas en la detención)
	var burst := pow(clampf((p - 0.9) / 0.1, 0.0, 1.0), 0.6)
	var tip: Vector3 = st["tip_w"]
	var cam_pos: Vector3 = _cam_pose(st, t)["pos"]
	if st.has("sparks"):
		var spd: Dictionary = st["sparks"]
		var sn := spd["node"] as Node3D
		sn.visible = burst > 0.001
		var smm: MultiMesh = spd["mm"]
		var sxf: Array = spd["xf"]
		for i in sxf.size():
			var bx: Transform3D = sxf[i]
			var wp: Vector3 = tip + (bx.origin - tip) * burst
			var kf := smoothstep(0.9, 2.2, wp.distance_to(cam_pos)) * burst
			smm.set_instance_transform(i, Transform3D(bx.basis.scaled(Vector3(kf, kf, kf)), tip + (bx.origin - tip) * burst))
	for sd in st["shards"]:
		var n3 := sd["node"] as Node3D
		n3.visible = burst > 0.01
		n3.position = tip + (Vector3(sd["pos"]) - tip) * burst
		n3.basis = (sd["basis"] as Basis).scaled(Vector3.ONE * maxf(burst, 0.001))
	# estela: se revela con el golpe
	(st["trail_mat"] as ShaderMaterial).set_shader_parameter("progress", clampf(p * 1.02, 0.0, 1.0))
	# luces de la acción
	var hr: Node3D = st["hero"]["root"]
	(st["lights"]["sword"] as OmniLight3D).global_position = hr.to_global(st["hero_mid_local"])
	var flash := exp(-after * 5.0) if t >= T_STOP else 0.0
	(st["lights"]["flash"] as OmniLight3D).light_energy = (3.0 if (t >= T_STOP - 0.02 and st["fx_on"]) else 0.0) * (0.45 + 0.55 * exp(-after * 2.2))
	var star := st["star"] as MeshInstance3D
	star.visible = st["fx_on"] and t >= T_STOP - 0.02
	var k_star := 0.35 + 0.65 * exp(-after * 2.6)
	(st["star_mat"] as StandardMaterial3D).albedo_color = Color(1.5 * k_star, 1.2 * k_star, 0.9 * k_star, 1.0)
	star.scale = Vector3.ONE * (1.1 + 0.5 * minf(after, 1.0))
	var spread := 1.0 + after * 0.9
	var fade_r := clampf(exp(-after * 1.6), 0.0, 1.0) if t >= T_STOP else 0.0
	var rings: Array = st["rings"]
	for i in rings.size():
		var m: ShaderMaterial = (rings[i] as MeshInstance3D).material_override
		m.set_shader_parameter("radius", (0.5 + 0.22 * i) * minf(spread, 1.5))
		m.set_shader_parameter("fade", fade_r if t >= T_STOP else 0.0)
	# cámara
	var cp := _cam_pose(st, t)
	var cam: Camera3D = st["cam"]
	cam.fov = CAM_FOV
	cam.look_at_from_position(cp["pos"], cp["look"], Vector3.UP)
	cam.rotate_object_local(Vector3(0, 0, 1), deg_to_rad(float(cp["roll"])))
	# luz de relleno de la cara: fija durante la acción; en la órbita viaja con la cámara (la cara del héroe nunca queda a oscuras)
	var e_orb := smoothstep(0.0, 1.0, clampf((t - T_STOP) / T_ORBIT, 0.0, 1.0))
	var face_l := st["lights"]["face"] as OmniLight3D
	face_l.global_position = (st["face_pos"] as Vector3).lerp(Vector3(cp["pos"]) + Vector3(0, 0.55, 0) - cam.global_transform.basis.x * 0.5, e_orb)
	face_l.light_energy = lerpf(1.7, 2.4, e_orb)
	# lluvia: cae mientras corre el tiempo; se detiene en T_STOP
	var rain: Dictionary = st["rain"]
	var clock := minf(t, T_STOP)
	st["rain_clock"] = clock                  # expuesto para las pruebas: la lluvia se congela en T_STOP
	var mm: MultiMesh = rain["mm"]
	var fall: Vector3 = rain["fall"]
	var span: float = float(rain["ymax"]) - float(rain["ymin"])
	var speed := 2.4          # cámara lenta: la lluvia cae despacio
	var base: Array = rain["base"]
	var base_s: Array = rain["scale"]
	var cam_now: Vector3 = (st["cam"] as Camera3D).global_position
	for i in mm.instance_count:
		var tr := mm.get_instance_transform(i)
		var b: Vector3 = base[i]
		var d := fmod(clock * speed + float(i % 17) * 0.37, span)
		tr.origin = b + fall * d
		if tr.origin.y < float(rain["ymin"]):
			tr.origin.y += span
		# las gotas pegadas a la lente se esconden (de otro modo serían rayas gigantes)
		var kf := smoothstep(1.3, 2.6, tr.origin.distance_to(cam_now))      # se desvanecen al acercarse a la lente
		tr.basis = tr.basis.orthonormalized().scaled(Vector3(kf, base_s[i] * kf, kf))
		mm.set_instance_transform(i, tr)
	var attr: CameraAttributesPractical = st["attr"]
	var dist := float(cp["dist"])
	attr.dof_blur_far_distance = dist + 4.5
	attr.dof_blur_near_distance = maxf(dist - 3.6, 0.6)
	# posproceso: destello y desaturación en la detención; fundido final
	var pm: ShaderMaterial = st["post"]
	var fl := 0.0
	var ds := 0.0
	if t >= T_STOP:
		fl = 0.7 * exp(-after * 18.0)
		ds = 0.42 * exp(-after * 0.9) + 0.0
	pm.set_shader_parameter("flash", fl)
	pm.set_shader_parameter("desat", ds)
	pm.set_shader_parameter("fade", clampf((t - (T_STOP + T_ORBIT)) / T_FADE, 0.0, 1.0))
	pm.set_shader_parameter("seed", fmod(t * 31.7, 97.0))
