extends Node3D
## Visor de modelos glTF/GLB del motor. Carga en tiempo de ejecución (GLTFDocument), encuadra por AABB,
## posa la animación en un instante y escribe un informe JSON verificable.
## Argumentos de usuario (después de --):
##   --model=ABS.glb  --anim=NOMBRE  --t=SEG  --yaw=GRADOS  --pitch=GRADOS  --zoom=1.0  --report=ABS.json
##   --bg=#rrggbb  --floor=1|0   (yaw 0 = vista frontal: el personaje mira a +Z)
##   --mode=beauty|clay|silhouette|normals   --ortho=1 (cámara ortogonal: las vistas opuestas son espejos exactos)
##   --clones=N (copias del modelo en cuadrícula: prueba de carga para el motor de rendimiento)
var args := {}
var root: Node
var roots: Array = []
var mode := "beauty"
var report := {"ok": false}

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--") and a.contains("="):
			var kv := a.substr(2).split("=", true, 1)
			args[kv[0]] = kv[1]
	mode = args.get("mode", "beauty")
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
			roots = [root]
			_clones(int(args.get("clones", "1")))
			_inspect()
			_apply_mode()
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
	var flat := mode == "silhouette" or mode == "normals"
	e.background_color = Color(args.get("bg", "#000000" if flat else "#8c9db3"))
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.72, 0.76, 0.85)
	e.ambient_light_energy = 0.55
	e.tonemap_mode = Environment.TONE_MAPPER_LINEAR if flat else Environment.TONE_MAPPER_FILMIC
	we.environment = e
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-48, -32, 0)
	sun.light_energy = 1.05
	sun.shadow_enabled = not flat
	add_child(sun)
	if args.get("floor", "0" if flat else "1") == "1":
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

func _clones(n: int) -> void:
	if n <= 1:
		return
	var ms := []
	_meshes(root, ms)
	var aabb := AABB()
	var first := true
	for mi in ms:
		var a: AABB = mi.global_transform * mi.get_aabb()
		aabb = a if first else aabb.merge(a)
		first = false
	var step: float = max(aabb.size.x, aabb.size.z) * 1.25
	var side := int(ceil(sqrt(float(n))))
	for i in range(1, n):
		var c := root.duplicate()
		add_child(c)
		c.position += Vector3((i % side) * step, 0, floor(float(i) / side) * step)
		roots.append(c)

func _inspect() -> void:
	var ms := []
	for r in roots:
		_meshes(r, ms)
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

func _apply_mode() -> void:
	if mode == "beauty":
		return
	var mat: Material
	if mode == "silhouette":
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.albedo_color = Color.WHITE
		mat = m
	elif mode == "normals":
		var sh := Shader.new()
		sh.code = "shader_type spatial;\nrender_mode unshaded;\nvoid fragment() { ALBEDO = NORMAL * 0.5 + 0.5; }\n"
		var sm := ShaderMaterial.new()
		sm.shader = sh
		mat = sm
	else:   # clay: gris mate iluminado (forma sin textura)
		var m2 := StandardMaterial3D.new()
		m2.albedo_color = Color(0.46, 0.46, 0.47)
		m2.roughness = 1.0
		mat = m2
	var ms := []
	for r in roots:
		_meshes(r, ms)
	for mi in ms:
		mi.material_override = mat
	report["mode"] = mode

func _pose() -> void:
	if not args.has("anim"):
		return
	var nm: String = args["anim"]
	for r in roots:
		var aps: Array = r.find_children("*", "AnimationPlayer", true, false)
		if aps.size() == 0:
			continue
		var ap: AnimationPlayer = aps[0]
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
	if args.get("ortho", "0") == "1":
		cam.projection = Camera3D.PROJECTION_ORTHOGONAL
		cam.size = r * 2.1 / float(args.get("zoom", "1.0"))
		cam.far = dist + r * 4.0
		report["ortho_size"] = cam.size
	add_child(cam)
	cam.current = true
	cam.look_at_from_position(c + dir * dist, c)
