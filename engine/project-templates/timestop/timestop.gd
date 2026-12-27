extends Node3D
## Plantilla «timestop»: escena cinematográfica estilizada del motor (dibujo animado + contorno, niebla volumétrica, reflejos).
## Carga GLB generados con Blender (engine/blender/scripts/t1_*.py) EN TIEMPO DE EJECUCIÓN (sin paso de importación),
## les pone sombreado de dibujo animado con contorno según el ROL del material (sufijo del nombre: Hero_skin → «skin»)
## y arma la escena. Argumentos de usuario (después de --):
##   --mode=lab|scene     lab: escenario neutro para mirar un personaje; scene: la escena completa (t1_scene.gd)
##   --assets=hero,...    (lab) archivos assets/<nombre>.glb a cargar
##   --pose=final|start|rest|T   instante de la animación «act» (T en segundos)
##   --views="nombre=cx,cy,cz>lx,ly,lz@fov;..."   una toma por fotograma grabado (los primeros --warm se descartan)
##   --warm=N   --bg=#rrggbb   --yaw=GRADOS (giro del personaje)   --report=ABS.json
##   (scene) --t=stop|SEGUNDOS toma fija en ese instante · --clip=1 el tiempo avanza con los fotogramas (--fps) · --height=1080 --fog=1 --rain=2600
var args := {}
var report := {"ok": false}
var views: Array = []
var warm := 3
var cam: Camera3D
var frame_i := 0
var tag: Label = null
var scene_script = null          # mode=scene: t1_scene.gd
var scene_state := {}
var scene_t := -1.0              # tiempo fijo (toma fija); <0 = clip (según el fotograma)
var fps := 30.0

const TOON := preload("res://shaders/toon.gdshader")
const TOON_CLOTH := preload("res://shaders/toon_cloth.gdshader")
const OUTLINE := preload("res://shaders/outline.gdshader")

# preajustes por rol de material (sufijo después del último «_» en el nombre)
const ROLES := {
	"hair": {"gloss": 0.85, "gloss_size": 0.962, "gloss_color": Color(0.75, 0.85, 1.0), "outline_k": 0.7},
	"hair2": {"gloss": 0.9, "gloss_size": 0.955, "gloss_color": Color(0.8, 0.9, 1.0), "outline_k": 0.7},
	"scarf": {"cloth": true, "wrap": 0.45, "outline": false, "lift_k": 1.0},
	"scarf2": {"cloth": true, "wrap": 0.45, "outline": false, "lift_k": 1.0},
	"cloth": {"cloth": true, "wrap": 0.45, "outline": false, "lift_k": 1.0},
	"blade": {"gloss": 1.2, "gloss_size": 0.93, "gloss_color": Color(0.8, 1.0, 1.0)},
	"guard": {"gloss": 1.0, "gloss_size": 0.94, "gloss_color": Color(1.0, 0.95, 0.7)},
	"eye": {"flat_amount": 0.55},
	"iris": {"flat_amount": 0.35},
	"pupil": {"flat_amount": 1.0, "outline": false},
	"spark": {"flat_amount": 1.0, "outline": false},
	"glow": {"flat_amount": 1.0, "outline": false},
	"visor": {"flat_amount": 1.0, "outline": false},
	"lamp": {"flat_amount": 1.0, "outline": false},
	"mouth": {"flat_amount": 0.4},
	"blush": {"flat_amount": 0.8, "outline": false},
	"metal": {"gloss": 0.9, "gloss_size": 0.95},
	"steel": {"gloss": 0.9, "gloss_size": 0.95},
	"paint": {"gloss": 0.5, "gloss_size": 0.965},
}


func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--") and a.contains("="):
			var kv := a.substr(2).split("=", true, 1)
			args[kv[0]] = kv[1]
	warm = int(args.get("warm", "3"))
	_parse_views(args.get("views", ""))
	var mode: String = args.get("mode", "lab")
	fps = float(args.get("fps", "30"))
	if mode == "scene":
		scene_script = load("res://t1_scene.gd")
		scene_state = scene_script.build(self, args, report)
		var ts: String = args.get("t", "stop")
		if args.get("clip", "0") != "1":
			scene_t = scene_script.T_STILL if ts == "stop" else float(ts)
	else:
		_lab()
	if args.has("report"):
		var f := FileAccess.open(args["report"], FileAccess.WRITE)
		f.store_string(JSON.stringify(report, "  "))
		f.close()


func _parse_views(s: String) -> void:
	# "nombre=cx,cy,cz>lx,ly,lz@fov;otro=..."
	for part in s.split(";", false):
		var nm := part.get_slice("=", 0)
		var rest := part.get_slice("=", 1)
		var fov := 40.0
		if rest.contains("@"):
			fov = float(rest.get_slice("@", 1))
			rest = rest.get_slice("@", 0)
		var c := rest.get_slice(">", 0).split_floats(",")
		var l := rest.get_slice(">", 1).split_floats(",")
		views.append({"name": nm, "pos": Vector3(c[0], c[1], c[2]), "look": Vector3(l[0], l[1], l[2]), "fov": fov})


# ----------------------------------------------------------------------------- carga y sombreado
static func load_glb(path: String) -> Node:
	var doc := GLTFDocument.new()
	var st := GLTFState.new()
	var err := doc.append_from_file(ProjectSettings.globalize_path(path), st)
	if err != OK:
		push_error("no se pudo cargar " + path + " (" + str(err) + ")")
		return null
	return doc.generate_scene(st)


static func role_of(mat_name: String) -> String:
	return mat_name.get_slice("_", mat_name.get_slice_count("_") - 1) if mat_name.contains("_") else mat_name


static func toonify(root: Node, outline_px := 2.0, tweak: Dictionary = {}, lift := 0.0) -> int:
	var n := 0
	for mi in root.find_children("*", "MeshInstance3D", true, false):
		var mesh: Mesh = mi.mesh
		if mesh == null:
			continue
		for i in mesh.get_surface_count():
			var src: Material = mi.get_active_material(i)
			if src == null or not (src is BaseMaterial3D):
				continue
			var role := role_of(String(src.resource_name))
			var m := ShaderMaterial.new()
			var preset: Dictionary = ROLES.get(role, {})
			m.shader = TOON_CLOTH if bool(preset.get("cloth", false)) else TOON
			m.set_shader_parameter("albedo", (src as BaseMaterial3D).albedo_color)
			var base: BaseMaterial3D = src
			if base.emission_enabled:
				m.set_shader_parameter("emission_color", base.emission)
				m.set_shader_parameter("emission_energy", base.emission_energy_multiplier)
			var want_outline := outline_px > 0.0
			var o_px := outline_px * float(preset.get("outline_k", 1.0))
			var lift_here := lift * float(preset.get("lift_k", 1.0))
			for k in preset:
				if k == "outline":
					want_outline = want_outline and bool(preset[k])
				elif k != "outline_k" and k != "lift_k" and k != "cloth":
					m.set_shader_parameter(k, preset[k])
			for k in tweak.get(role, {}):
				m.set_shader_parameter(k, tweak[role][k])
			if lift_here > 0.0:
				m.set_shader_parameter("shadow_lift", lift_here)
			if want_outline:
				var o := ShaderMaterial.new()
				o.shader = OUTLINE
				var c: Color = base.albedo_color
				o.set_shader_parameter("color", Color(c.r * 0.2 + 0.012, c.g * 0.18 + 0.01, c.b * 0.25 + 0.03, 1.0))
				o.set_shader_parameter("width_px", o_px)
				m.next_pass = o
			mi.set_surface_override_material(i, m)
			n += 1
	return n


static func animate(root: Node, which: String) -> Dictionary:
	var info := {}
	var aps := root.find_children("*", "AnimationPlayer", true, false)
	if aps.is_empty():
		return info
	var ap: AnimationPlayer = aps[0]
	info["animations"] = Array(ap.get_animation_list())
	if which == "rest" or not ap.has_animation("act"):
		return info
	# Blender exporta una animación por acción («act» = huesos, «act_flow» = forma clave del pelo/tela): se funden en una sola
	var act: Animation = ap.get_animation("act")
	for nm in ap.get_animation_list():
		if nm != "act" and String(nm).begins_with("act"):
			var other: Animation = ap.get_animation(nm)
			for i in other.get_track_count():
				other.copy_track(i, act)
	var len := act.length
	var t := len if which == "final" else (0.0 if which == "start" else float(which))
	ap.play("act")
	ap.seek(t, true)
	ap.pause()
	info["t"] = t
	info["length"] = len
	return info


# ----------------------------------------------------------------------------- escenario de laboratorio
func _lab() -> void:
	var we := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color(args.get("bg", "#2a3350"))
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.42, 0.44, 0.72)
	e.ambient_light_energy = 0.75
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.glow_enabled = true
	e.glow_intensity = 0.5
	e.glow_bloom = 0.05
	e.glow_hdr_threshold = 1.0
	e.ssao_enabled = true
	we.environment = e
	add_child(we)
	var key := DirectionalLight3D.new()
	key.rotation_degrees = Vector3(-38, -35, 0)
	key.light_color = Color(1.0, 0.93, 0.82)
	key.light_energy = 1.7
	key.shadow_enabled = true
	add_child(key)
	var fill := DirectionalLight3D.new()
	fill.rotation_degrees = Vector3(-15, 140, 0)
	fill.light_color = Color(0.55, 0.7, 1.0)
	fill.light_energy = 0.35
	add_child(fill)
	var floor_mi := MeshInstance3D.new()
	var pm := CylinderMesh.new()
	pm.top_radius = 3.0
	pm.bottom_radius = 3.0
	pm.height = 0.04
	floor_mi.mesh = pm
	floor_mi.position.y = -0.02
	var fm := StandardMaterial3D.new()
	fm.albedo_color = Color(0.16, 0.18, 0.28)
	fm.roughness = 0.5
	floor_mi.material_override = fm
	add_child(floor_mi)
	cam = Camera3D.new()
	cam.current = true
	add_child(cam)
	if args.get("label", "0") == "1":
		var cl := CanvasLayer.new()
		tag = Label.new()
		tag.position = Vector2(12, 8)
		cl.add_child(tag)
		add_child(cl)
	report["nodes"] = {}
	for nm in String(args.get("assets", "hero")).split(",", false):
		var root := load_glb("res://assets/%s.glb" % nm)
		if root == null:
			continue
		add_child(root)
		root.rotation_degrees.y = float(args.get("yaw", "0"))
		var px := float(args.get("px_" + nm, "0"))
		root.position.x = px
		var surfaces := toonify(root, float(args.get("outline", "2.0")))
		var anim := animate(root, args.get("pose_" + nm, args.get("pose", "final")))
		report["nodes"][nm] = {"toon_surfaces": surfaces, "anim": anim}
	report["ok"] = true
	_set_view(0)


func _set_view(i: int) -> void:
	if views.is_empty() or cam == null:
		return
	var v: Dictionary = views[clampi(i, 0, views.size() - 1)]
	cam.fov = v["fov"]
	cam.look_at_from_position(v["pos"], v["look"], Vector3.UP)


func _process(_dt: float) -> void:
	frame_i += 1
	if scene_script != null:
		var t := scene_t if scene_t >= 0.0 else maxf(float(frame_i - warm), 0.0) / fps
		scene_script.update(scene_state, t)
	if cam != null and not views.is_empty():
		_set_view(frame_i - warm)
		if tag != null:
			tag.text = "f%d v%d %s" % [frame_i, clampi(frame_i - warm, 0, views.size() - 1), views[clampi(frame_i - warm, 0, views.size() - 1)]["name"]]
