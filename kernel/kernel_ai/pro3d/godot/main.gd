extends Node3D
## Carga la escena exportada (GLB + JSON de lo observado/aprendido), pone materiales, luces y la cámara del dibujo y mide el cuadro.
## Uso: godot --path ESTA_CARPETA -- <escena.glb> <escena.json> <medidas.json>

const NOMBRES := {"piel": "piel", "esclera": "esclera", "iris": "iris", "pestanas": "pestana", "pelo": "pelo", "mecha0": "pelo", "mecha1": "pelo_luz",
	"mecha2": "pelo_sombra", "tela": "vestido", "costura": "costura", "cuello": "cuello", "aro": "oro", "piedra": "piedra", "acero": "acero",
	"acero_oscuro": "acero_oscuro", "cacha": "cacha", "pared": "pared", "junta": "junta", "azulejo0": "azulejo", "azulejo1": "azulejo",
	"azulejo2": "azulejo", "azulejo3": "azulejo", "moldura": "moldura", "marco": "marco", "vidrio": "espejo", "loza": "loza", "bronce": "canilla"}
# aspereza, metal, grano de color, relieve, escala del grano
const ACABADO := {"piel": [0.5, 0.0, 0.04, 0.15, 2.0], "tela": [0.9, 0.0, 0.16, 0.8, 1.2], "pared": [0.92, 0.0, 0.5, 0.6, 0.12], "azulejo0": [0.25, 0.0, 0.2, 0.1, 0.3],
	"azulejo1": [0.3, 0.0, 0.25, 0.1, 0.4], "azulejo2": [0.35, 0.0, 0.3, 0.1, 0.5], "azulejo3": [0.4, 0.0, 0.35, 0.1, 0.6], "acero": [0.28, 0.95, 0.3, 0.1, 1.0],
	"acero_oscuro": [0.38, 0.9, 0.3, 0.1, 1.0], "marco": [0.35, 0.55, 0.45, 0.2, 0.8], "vidrio": [0.07, 0.85, 0.25, 0.0, 0.1], "loza": [0.2, 0.0, 0.1, 0.0, 0.3]}

var _medidas := ""
var _n := 0
var _tiempos: Array[float] = []

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() < 2:
		push_error("faltan el GLB y el JSON")
		get_tree().quit(2)
		return
	_medidas = args[2] if args.size() > 2 else ""
	var s: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args[1]))
	var doc := GLTFDocument.new()
	var st := GLTFState.new()
	if doc.append_from_file(args[0], st) != OK:
		push_error("no pude leer el GLB")
		get_tree().quit(3)
		return
	var raiz := doc.generate_scene(st)
	add_child(raiz)
	_materiales(raiz, s["material"])
	_camara(s)
	_luces(s)

func _ruido(escala: float, amplitud: float, normal: bool) -> NoiseTexture2D:
	var n := FastNoiseLite.new()
	n.seed = 3
	n.frequency = 0.02
	n.fractal_octaves = 5
	var t := NoiseTexture2D.new()
	t.width = 512
	t.height = 512
	t.seamless = true
	t.noise = n
	if normal:
		t.as_normal_map = true
		t.bump_strength = amplitud * 6.0
	else:
		var g := Gradient.new()
		g.set_color(0, Color(1.0 - amplitud, 1.0 - amplitud, 1.0 - amplitud))
		g.set_color(1, Color(1, 1, 1))
		t.color_ramp = g
	return t

func _materiales(nodo: Node, colores: Dictionary) -> void:
	if nodo is MeshInstance3D:
		var mi := nodo as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			var original := mi.mesh.surface_get_material(i)
			var nombre := original.resource_name if original else ""
			var m := StandardMaterial3D.new()
			var a: Array = ACABADO.get(nombre, [0.6, 0.0, 0.0, 0.0, 1.0])
			m.roughness = a[0]
			m.metallic = a[1]
			if NOMBRES.has(nombre) and colores.has(NOMBRES[nombre]):
				m.albedo_color = Color(colores[NOMBRES[nombre]])
			if nombre == "piel":                                   # labios, cejas y rubor van pintados por vértice
				m.albedo_color = Color.WHITE
				m.vertex_color_use_as_albedo = true
				m.subsurf_scatter_enabled = true
				m.subsurf_scatter_strength = 0.25
				m.subsurf_scatter_skin_mode = true
			elif nombre == "pupila":
				m.albedo_color = Color(0.01, 0.01, 0.01)
			elif nombre == "dientes":
				m.albedo_color = Color("#b7a894")
			elif nombre == "brillo" or nombre == "lente":
				m.emission_enabled = true
				m.emission = Color(1, 0.96, 0.85)
				m.emission_energy_multiplier = 1.5
			elif nombre == "grieta":
				m.albedo_color = Color(0.05, 0.05, 0.04)
			m.cull_mode = BaseMaterial3D.CULL_DISABLED
			if a[2] > 0.0 and nombre != "piel":
				m.albedo_texture = _ruido(a[4], a[2], false)
				m.uv1_triplanar = true
				m.uv1_scale = Vector3.ONE * a[4]
			if a[3] > 0.0 and nombre != "piel":
				m.normal_enabled = true
				m.normal_texture = _ruido(a[4], a[3], true)
				m.uv1_triplanar = true
				m.uv1_scale = Vector3.ONE * a[4]
			mi.set_surface_override_material(i, m)
	for h in nodo.get_children():
		_materiales(h, colores)

func _camara(s: Dictionary) -> void:
	var c: Dictionary = s["camara_mundo"]
	var cam := Camera3D.new()
	add_child(cam)
	cam.position = Vector3(c["x"], c["y"], c["dist"])
	cam.fov = rad_to_deg(2.0 * atan(float(c["size"][1]) / 2.0 / float(c["f"])))
	cam.near = 1.0
	cam.far = 400.0
	cam.current = true

func _luces(s: Dictionary) -> void:
	var l: Dictionary = s["luz"]
	var cara := Vector3(s["cara"][0], s["cara"][1], s["cara"][2])
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color.BLACK
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(l["ambiente_color"])
	e.ambient_light_energy = float(l["ambiente"]) * float(s.get("energia", 1.0))
	e.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	e.tonemap_exposure = pow(2.0, float(l.get("exposicion", 0.0)))
	e.ssao_enabled = true
	e.ssao_radius = 1.0
	var we := WorldEnvironment.new()
	we.environment = e
	add_child(we)
	# Blender mide la luz de área en vatios; a la distancia r ilumina como P/(π r²). Van como focos lejanos sin caída y no como luces direccionales:
	# con Vulkan por software el renderizador Mobile deja todo negro con más de una direccional o con su sombra (medido, Godot 4.8).
	var k := float(s.get("energia", 1.0))
	for d in [["principal", Vector3(-13, 4, 9), Vector3(0, -2, 0)], ["contra", Vector3(10, 1, -3.5), Vector3(0, -4, 0)], ["relleno", Vector3(2, -3, 16), Vector3(0, -5, 0)]]:
		var desde: Vector3 = cara + d[1]
		var hacia: Vector3 = cara + d[2]
		var lejos := hacia + (desde - hacia).normalized() * 60.0
		_foco(lejos, hacia, Color(l[d[0] + "_color"]), float(l[d[0]]) / (PI * desde.distance_squared_to(hacia)) * k, 32.0, d[0] != "relleno")
	for d in [["haz_energia", "haz_color", s["haz_desde"], s["haz_hasta"], 24.0], ["fondo", "fondo_color", s["fondo_desde"], s["fondo_hasta"], 45.0]]:
		var desde := Vector3(d[2][0], d[2][1], d[2][2])
		var hacia := Vector3(d[3][0], d[3][1], d[3][2])
		_foco(desde, hacia, Color(l[d[1]]), float(l[d[0]]) / (PI * desde.distance_squared_to(hacia)) * k, d[4], true)

func _foco(desde: Vector3, hacia: Vector3, color: Color, energia: float, angulo: float, sombra: bool) -> void:
	var f := SpotLight3D.new()
	add_child(f)
	f.look_at_from_position(desde, hacia, Vector3.UP)
	f.light_color = color
	f.light_energy = energia
	f.spot_angle = angulo
	f.spot_angle_attenuation = 0.5
	f.spot_range = 400.0
	f.spot_attenuation = 0.0
	f.shadow_enabled = sombra
	f.shadow_blur = 2.0

func _process(delta: float) -> void:
	_n += 1
	if _n > 2:
		_tiempos.append(Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0)
	if _n == 8 and _medidas != "":
		var f := FileAccess.open(_medidas, FileAccess.WRITE)
		f.store_string(JSON.stringify({
			"metodo": RenderingServer.get_current_rendering_method(),
			"adaptador": RenderingServer.get_video_adapter_name(),
			"objetos": Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME),
			"primitivas": Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME),
			"ordenes_de_dibujo": Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
			"memoria_video_mb": Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0,
		}))
