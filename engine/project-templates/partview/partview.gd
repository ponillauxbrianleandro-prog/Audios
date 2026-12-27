extends Node3D
## Visor de piezas primitivas (bloques, esferas, cilindros) a partir de un JSON «kernel-world-dump/1».
## Dibuja una vista previa del mundo de un juego de Roblox (o de cualquier escena hecha de primitivas) con el motor. NO es una captura de Roblox:
## respeta posiciones, tamaños, giros y colores del proyecto; materiales y luz son una aproximación con el renderizador de Godot.
## Argumentos de usuario (después de --):
##   --data=ABS.json  --cam=x,y,z  --look=x,y,z  --fov=45
##   --only=prefijo1,prefijo2   solo las piezas cuya ruta empieza así      --exclude=prefijo1,...   las que se omiten
##   --sun=1.0 (multiplicador de luz solar)  --fog=1.0 (multiplicador de niebla)  --report=ABS.json
var args := {}
var report := {"ok": false}
var _mats := {}
var _meshes := {}

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--") and a.contains("="):
			var kv := a.substr(2).split("=", true, 1)
			args[kv[0]] = kv[1]
	var path: String = args.get("data", "")
	var data = JSON.parse_string(FileAccess.get_file_as_string(path)) if path != "" and FileAccess.file_exists(path) else null
	report["data"] = path
	if typeof(data) != TYPE_DICTIONARY:
		report["error"] = "no se pudo leer el JSON"
		_write_report()
		return
	_stage(data.get("lighting", {}))
	_build(data)
	_camera()
	_write_report()

func _col(a, k := 1.0) -> Color:
	return Color(clampf(a[0] / 255.0 * k, 0.0, 1.0), clampf(a[1] / 255.0 * k, 0.0, 1.0), clampf(a[2] / 255.0 * k, 0.0, 1.0))

func _vec(s: String, d := Vector3.ZERO) -> Vector3:
	var p := s.split(",")
	return Vector3(float(p[0]), float(p[1]), float(p[2])) if p.size() == 3 else d

func _stage(L: Dictionary) -> void:
	var atm: Dictionary = L.get("Atmosphere", {})
	var haze := _col(atm.get("Color", [190, 200, 215]))
	var decay := _col(atm.get("Decay", [150, 170, 200]))
	var we := WorldEnvironment.new()
	var e := Environment.new()
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = decay.lerp(Color(0.26, 0.46, 0.86), 0.72)
	sm.sky_curve = 0.22
	sm.sky_horizon_color = haze
	sm.ground_horizon_color = haze
	sm.ground_bottom_color = haze.darkened(0.35)
	sm.sun_angle_max = 18.0
	sky.sky_material = sm
	e.background_mode = Environment.BG_SKY
	e.sky = sky
	var amb: Array = L.get("OutdoorAmbient", [140, 140, 140])
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = _col(amb).lerp(haze, 0.35)
	e.ambient_light_energy = 0.8
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.fog_enabled = true
	e.fog_light_color = haze
	e.fog_density = 0.00032 * float(atm.get("Density", 0.3)) / 0.32 * float(args.get("fog", "1"))
	e.fog_sky_affect = 0.15
	var bloom: Dictionary = L.get("Bloom", {})
	e.glow_enabled = true
	e.glow_intensity = clampf(float(bloom.get("Intensity", 0.4)) * 1.1, 0.2, 1.0)
	e.glow_hdr_threshold = 1.1
	e.glow_bloom = 0.04
	var cc: Dictionary = L.get("ColorCorrection", {})
	e.adjustment_enabled = true
	e.adjustment_contrast = 1.0 + float(cc.get("Contrast", 0.0))
	e.adjustment_saturation = 1.0 + float(cc.get("Saturation", 0.0))
	e.adjustment_brightness = 1.0 + float(cc.get("Brightness", 0.0))
	we.environment = e
	add_child(we)
	# sol: la hora del día (ClockTime) fija la altura y el lado; sale por el este a las 6 y se pone por el oeste a las 18
	var t := float(L.get("ClockTime", 14.0))
	var ang := clampf((t - 6.0) / 12.0, 0.02, 0.98) * PI
	var elev := sin(ang) * deg_to_rad(66.0)
	var to_sun := Vector3(cos(ang) * cos(elev), sin(elev), 0.35 * cos(elev)).normalized()
	var sun := DirectionalLight3D.new()
	add_child(sun)
	sun.look_at_from_position(to_sun * 200.0, Vector3.ZERO, Vector3.UP)
	sun.light_energy = clampf(float(L.get("Brightness", 2.0)) / 2.6, 0.5, 1.6) * float(args.get("sun", "1"))
	sun.light_color = Color.WHITE.lerp(_col(L.get("ColorShift_Top", [255, 255, 255])), 0.4)
	sun.shadow_enabled = true
	sun.shadow_opacity = 0.6      # sombras que se leen como sombra, no como un agujero negro
	sun.shadow_blur = 1.5
	sun.directional_shadow_max_distance = 700.0
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL

func _mesh(kind: String) -> Mesh:
	if _meshes.has(kind):
		return _meshes[kind]
	var m: Mesh
	if kind == "Block":
		var b := BoxMesh.new()
		b.size = Vector3.ONE
		m = b
	elif kind == "Cylinder":
		var c := CylinderMesh.new()
		c.height = 1.0
		c.top_radius = 0.5
		c.bottom_radius = 0.5
		c.radial_segments = 48
		c.rings = 1
		m = c
	else:
		var s := SphereMesh.new()
		s.radius = 0.5
		s.height = 1.0
		s.radial_segments = 32
		s.rings = 16
		m = s
	_meshes[kind] = m
	return m

func _mat(p: Dictionary) -> Material:
	var key := "%s|%s|%s" % [p["c"], p["m"], p["a"]]
	if _mats.has(key):
		return _mats[key]
	var m := StandardMaterial3D.new()
	var c := _col(p["c"])
	var a := float(p.get("a", 0.0))
	c.a = 1.0 - a
	m.albedo_color = c
	m.roughness = 0.5
	m.metallic = 0.0
	match String(p["m"]):
		"Neon":
			# Neon de Roblox: se ve del color de la pieza (con un poco de brillo propio), no blanco quemado
			m.albedo_color = Color(c.r * 0.35, c.g * 0.35, c.b * 0.35, c.a)
			m.emission_enabled = true
			m.emission = c
			m.emission_energy_multiplier = 1.0
			m.roughness = 0.4
		"SmoothPlastic":
			m.roughness = 0.42
		"Plastic":
			m.roughness = 0.6
		"Grass":
			m.roughness = 1.0
			m.metallic_specular = 0.15
		"Slate":
			m.roughness = 0.95
		"Wood", "WoodPlanks":
			m.roughness = 0.82
		"Marble":
			m.roughness = 0.22
			m.metallic_specular = 0.7
		"Foil":
			m.metallic = 0.92
			m.roughness = 0.22
	if a > 0.001:
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_mats[key] = m
	return m

func _wanted(path: String) -> bool:
	var only: String = args.get("only", "")
	if only != "":
		var ok := false
		for pre in only.split(","):
			if path.begins_with(pre):
				ok = true
				break
		if not ok:
			return false
	for pre in String(args.get("exclude", "")).split(",", false):
		if path.begins_with(pre):
			return false
	return true

func _build(data: Dictionary) -> void:
	var n := 0
	var lo := Vector3(INF, INF, INF)
	var hi := Vector3(-INF, -INF, -INF)
	for p in data.get("parts", []):
		if not _wanted(String(p["p"])):
			continue
		var r: Array = p["r"]
		var rb := Basis(Vector3(r[0], r[3], r[6]), Vector3(r[1], r[4], r[7]), Vector3(r[2], r[5], r[8]))
		var z: Array = p["z"]
		var sz := Vector3(z[0], z[1], z[2])
		var kind := String(p["s"])
		var b: Basis
		if kind == "Cylinder":
			# el cilindro de Roblox tiene el eje en X (largo = Size.X, diámetro = Size.Y/Z); el de Godot, en Y
			b = rb * Basis(Vector3(0, 0, 1), deg_to_rad(90.0)) * Basis.from_scale(Vector3(sz.y, sz.x, sz.z))
		else:
			b = rb * Basis.from_scale(sz)
		var mi := MeshInstance3D.new()
		mi.mesh = _mesh(kind)
		mi.material_override = _mat(p)
		mi.transform = Transform3D(b, Vector3(p["t"][0], p["t"][1], p["t"][2]))
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if float(p.get("a", 0.0)) > 0.3 else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		add_child(mi)
		n += 1
		lo = lo.min(mi.transform.origin)
		hi = hi.max(mi.transform.origin)
	var lights := 0
	for l in data.get("lights", []):
		if not _wanted(String(l["p"])):
			continue
		var o := OmniLight3D.new()
		o.omni_range = float(l["range"])
		o.light_energy = float(l["brightness"]) * 1.6
		o.light_color = _col(l["c"])
		o.position = Vector3(l["t"][0], l["t"][1], l["t"][2])
		add_child(o)
		lights += 1
		if lights >= 8 * 12:
			break
	report["parts"] = n
	report["lights"] = lights
	report["bounds_min"] = [lo.x, lo.y, lo.z]
	report["bounds_max"] = [hi.x, hi.y, hi.z]
	report["ok"] = n > 0

func _camera() -> void:
	var cam := Camera3D.new()
	cam.fov = float(args.get("fov", "45"))
	cam.far = 4000.0
	cam.near = 0.2
	add_child(cam)
	var at := _vec(args.get("cam", "0,60,160"))
	var to := _vec(args.get("look", "0,0,0"))
	cam.look_at_from_position(at, to, Vector3.UP)
	cam.current = true

func _write_report() -> void:
	if args.has("report"):
		var f := FileAccess.open(args["report"], FileAccess.WRITE)
		f.store_string(JSON.stringify(report, "  "))
		f.close()
