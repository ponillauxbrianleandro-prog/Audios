extends Node3D
## Carga el GLB de la Academia (con su esqueleto y animaciones), pone la cámara del dibujo y mide: piezas, triángulos, huesos, órdenes de dibujo.
## Uso: godot --path ESTA_CARPETA -- <escena.glb> <camara.json> <medidas.json> [animacion]

var _medidas := ""
var _n := 0
var _anim: AnimationPlayer = null
var _info := {}

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() < 3:
		push_error("faltan el GLB, la cámara y la salida")
		get_tree().quit(2)
		return
	_medidas = args[2]
	var cam_info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args[1]))
	var doc := GLTFDocument.new()
	var st := GLTFState.new()
	if doc.append_from_file(args[0], st) != OK:
		push_error("no pude leer el GLB")
		get_tree().quit(3)
		return
	var raiz := doc.generate_scene(st)
	add_child(raiz)
	_info = {"mallas": 0, "triangulos": 0, "huesos": 0, "animaciones": []}
	_contar(raiz)
	for n in raiz.find_children("*", "AnimationPlayer", true, false):
		_anim = n
		_info["animaciones"] = Array(_anim.get_animation_list())
	if _anim != null and args.size() > 3 and _anim.has_animation(args[3]):
		var a := _anim.get_animation(args[3])
		a.loop_mode = Animation.LOOP_LINEAR
		_anim.play(args[3])
	var c := Camera3D.new()
	add_child(c)
	c.position = Vector3(cam_info["x"], cam_info["y"], cam_info["dist"]) * 0.1
	c.fov = rad_to_deg(2.0 * atan(float(cam_info["size"][1]) / 2.0 / float(cam_info["f"])))
	c.near = 0.05
	c.far = 200.0
	c.current = true
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color(0.2, 0.2, 0.24)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color.WHITE
	e.ambient_light_energy = 0.55
	e.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	var we := WorldEnvironment.new()
	we.environment = e
	add_child(we)
	var sol := DirectionalLight3D.new()
	add_child(sol)
	sol.look_at_from_position(Vector3(-0.4, 0.8, 1.0), Vector3.ZERO, Vector3.UP)
	sol.light_energy = 0.7

func _contar(n: Node) -> void:
	if n is MeshInstance3D:
		_info["mallas"] += 1
		var m: Mesh = n.mesh
		for i in m.get_surface_count():
			var arr := m.surface_get_arrays(i)
			var idx = arr[Mesh.ARRAY_INDEX]
			_info["triangulos"] += (idx.size() if idx != null else arr[Mesh.ARRAY_VERTEX].size()) / 3
	if n is Skeleton3D:
		_info["huesos"] = n.get_bone_count()
	for h in n.get_children():
		_contar(h)

func _process(_delta: float) -> void:
	_n += 1
	if _n == 6 and _medidas != "":
		_info["metodo"] = RenderingServer.get_current_rendering_method()
		_info["adaptador"] = RenderingServer.get_video_adapter_name()
		_info["ordenes_de_dibujo"] = Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)
		_info["primitivas"] = Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)
		var f := FileAccess.open(_medidas, FileAccess.WRITE)
		f.store_string(JSON.stringify(_info))
