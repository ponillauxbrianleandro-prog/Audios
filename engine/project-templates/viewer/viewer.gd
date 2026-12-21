extends Node3D
## Visor de modelos glTF/GLB del motor. Carga en tiempo de ejecución (GLTFDocument), encuadra por AABB,
## posa la animación en un instante y escribe un informe JSON verificable.
## Argumentos de usuario (después de --):
##   --model=ABS.glb  --anim=NOMBRE  --t=SEG  --yaw=GRADOS  --pitch=GRADOS  --zoom=1.0  --report=ABS.json
##   --bg=#rrggbb  --floor=1|0   (yaw 0 = vista frontal: el personaje mira a +Z)
var args := {}
var root: Node
var report := {"ok": false}

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--") and a.contains("="):
			var kv := a.substr(2).split("=", true, 1)
			args[kv[0]] = kv[1]
	_stage()
	var path: String = args.get("model", "")
	report["model"] = path
	if path != "":
		var doc := GLTFDocument.new()
		var st := GLTFState.new()
		var err := doc.append_from_file(path, st)
		report["load_error"] = err
		if err == OK:
			root = doc.generate_scene(st)
			add_child(root)
			_inspect()
			_pose()
			_frame()
	if args.has("report"):
		var f := FileAccess.open(args["report"], FileAccess.WRITE)
		f.store_string(JSON.stringify(report, "  "))
		f.close()

func _stage() -> void:
	var we := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color(args.get("bg", "#8c9db3"))
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.72, 0.76, 0.85)
	e.ambient_light_energy = 0.55
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	we.environment = e
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-48, -32, 0)
	sun.light_energy = 1.05
	sun.shadow_enabled = true
	add_child(sun)
	if args.get("floor", "1") == "1":
		var fl := MeshInstance3D.new()
		var pm := PlaneMesh.new()
		pm.size = Vector2(12, 12)
		fl.mesh = pm
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(0.36, 0.4, 0.37)
		fl.material_override = m
		add_child(fl)

func _meshes(n: Node, out: Array) -> void:
	if n is MeshInstance3D:
		out.append(n)
	for c in n.get_children():
		_meshes(c, out)

func _inspect() -> void:
	var ms := []
	_meshes(root, ms)
	var aabb := AABB()
	var first := true
	var surf := 0
	for mi in ms:
		var a: AABB = mi.global_transform * mi.get_aabb()
		aabb = a if first else aabb.merge(a)
		first = false
		surf += mi.mesh.get_surface_count()
	report["mesh_instances"] = ms.size()
	report["surfaces"] = surf
	report["aabb_size"] = [aabb.size.x, aabb.size.y, aabb.size.z]
	report["aabb_center"] = [aabb.get_center().x, aabb.get_center().y, aabb.get_center().z]
	var sks := root.find_children("*", "Skeleton3D", true, false)
	report["skeletons"] = sks.size()
	report["bones"] = sks[0].get_bone_count() if sks.size() > 0 else 0
	var aps := root.find_children("*", "AnimationPlayer", true, false)
	var anims := {}
	for ap in aps:
		for n in ap.get_animation_list():
			anims[n] = ap.get_animation(n).length
	report["animations"] = anims
	report["ok"] = ms.size() > 0

func _pose() -> void:
	var aps := root.find_children("*", "AnimationPlayer", true, false)
	if aps.size() == 0 or not args.has("anim"):
		return
	var ap: AnimationPlayer = aps[0]
	var nm: String = args["anim"]
	if ap.has_animation(nm):
		ap.play(nm)
		ap.seek(float(args.get("t", "0")), true)
		ap.pause()
		report["posed"] = {"anim": nm, "t": float(args.get("t", "0"))}

func _frame() -> void:
	var c := Vector3(report["aabb_center"][0], report["aabb_center"][1], report["aabb_center"][2])
	var sz := Vector3(report["aabb_size"][0], report["aabb_size"][1], report["aabb_size"][2])
	var r := sz.length() * 0.5
	var cam := Camera3D.new()
	cam.fov = 32.0
	var dist := r / sin(deg_to_rad(cam.fov * 0.5)) * 1.08 / float(args.get("zoom", "1.0"))
	var yaw := deg_to_rad(float(args.get("yaw", "0")))
	var pitch := deg_to_rad(float(args.get("pitch", "8")))
	var dir := Vector3(sin(yaw) * cos(pitch), sin(pitch), cos(yaw) * cos(pitch))
	add_child(cam)
	cam.current = true
	cam.look_at_from_position(c + dir * dist, c)
