class_name Island
extends RefCounted
## El escenario de un nivel 3D (cielo, luz, terreno, agua, árboles, rocas y matas). Lo usan el nivel y el fondo del menú, así que se ven igual.
## Modo 3D: todo son mallas simples con sombreado de dibujo animado y los colores de la paleta del estilo.
## Modo híbrido: el terreno se pinta con las texturas que Kernel pintó con la cápsula y los árboles, rocas y matas son carteles con el arte pintado.

const TINTS := {"meadow": Color(1, 1, 1), "caves": Color(0.9, 0.82, 1.0), "peaks": Color(0.9, 0.96, 1.06), "isles": Color(1.06, 0.97, 0.86)}


static func tint_of(data: Dictionary) -> Color:
	return TINTS.get(str(data.get("tint", "meadow")), Color.WHITE)


static func build(root: Node3D, data: Dictionary, hybrid: bool) -> Dictionary:
	if not hybrid and MundoReal.disponible():
		return MundoReal.build(root, data)
	var tint := tint_of(data)
	environment(root, tint)
	var textures := {}
	if hybrid:
		for pair in [["tex_grass", "meadow"], ["tex_rock", "rock"], ["tex_sand", "sand"]]:
			var info: Dictionary = Game.art.get("tiles", {}).get(pair[1], {})
			if not info.is_empty():
				textures[pair[0]] = Ui.texture(str(info["file"]))
		if textures.size() == 3:
			var g: Dictionary = Game.art["tiles"]["meadow"]
			textures["tex_scale"] = 1.0 / maxf(2.0, float(g.get("meters", 6.0)))
	var terrain := Terrain3D.build(data, hybrid, textures)
	root.add_child(terrain)
	water(root, data)
	scenery(root, data, hybrid)
	return {"terrain": terrain}


static func environment(root: Node3D, tint: Color) -> void:
	var pal: Dictionary = Game.palette
	var sky_c := Color(str(pal.get("sky", "#87a8c8")))
	var haze := sky_c.lerp(Color(1, 1, 1), 0.55)
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = sky_c.darkened(0.12) * tint
	sky_mat.sky_horizon_color = haze * tint
	sky_mat.ground_horizon_color = haze * tint
	sky_mat.ground_bottom_color = haze.darkened(0.25) * tint
	sky_mat.sky_curve = 0.18
	sky_mat.ground_curve = 0.05
	sky_mat.sun_angle_max = 8.0
	sky_mat.sun_curve = 0.05
	var sky := Sky.new()
	sky.sky_material = sky_mat
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = haze.lerp(Color.WHITE, 0.25) * tint
	env.ambient_light_energy = 0.56
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	env.fog_enabled = true
	env.fog_light_color = haze * tint
	env.fog_density = 0.0026
	env.fog_sky_affect = 0.0
	rich_look(env)
	var we := WorldEnvironment.new()
	we.name = "Env"
	we.environment = env
	root.add_child(we)
	var sun := DirectionalLight3D.new()
	sun.name = "Sun"
	sun.rotation_degrees = Vector3(-58.0, -36.0, 0.0)
	sun.light_color = Color(1.0, 0.96, 0.88) * tint
	sun.light_energy = 1.0
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS        # el modo ortogonal de un solo mapa dejaba bordes aserrados y poca resolución cerca del personaje
	sun.directional_shadow_max_distance = 56.0
	sun.directional_shadow_split_1 = 0.22
	sun.shadow_blur = 1.0
	sun.shadow_bias = 0.08
	sun.shadow_normal_bias = 1.8
	root.add_child(sun)


## Lo que ofrece cada renderizador, sin techo: Forward+ (PC) suma oclusión ambiental y brillo; Mobile suma brillo; Compatibilidad se queda con lo básico.
## La calibración de color (--probe) mide el sombreado puro y lo apaga (ver probe.gd).
static func rich_look(env: Environment) -> void:
	var method := RenderingServer.get_current_rendering_method()
	if method == "forward_plus":
		env.ssao_enabled = true
		env.ssao_radius = 1.6
		env.ssao_intensity = 1.2
		env.ssil_enabled = false
	if method != "gl_compatibility":
		env.glow_enabled = true
		env.glow_intensity = 0.35
		env.glow_bloom = 0.04
		env.glow_hdr_threshold = 1.2


static func water(root: Node3D, data: Dictionary) -> void:
	var extent := float(int(data.res) - 1) * float(data.cell)
	var pm := PlaneMesh.new()
	pm.size = Vector2(extent * 6.0, extent * 6.0)
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/water.gdshader")
	var w := Color(str(Game.palette.get("water", "#4a90c8")))
	mat.set_shader_parameter("shallow", w.lightened(0.1))
	mat.set_shader_parameter("deep", w.darkened(0.45))
	var env_node := root.get_node_or_null("Env")
	if env_node != null and (env_node as WorldEnvironment).environment != null:
		var e: Environment = (env_node as WorldEnvironment).environment
		mat.set_shader_parameter("fog_color", e.fog_light_color)
		mat.set_shader_parameter("fog_density", e.fog_density if e.fog_enabled else 0.0)
	var mi := MeshInstance3D.new()
	mi.name = "Water"
	mi.mesh = pm
	mi.material_override = mat
	mi.position.y = float(data.get("water_y", 0.0))
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(mi)


static func scenery(root: Node3D, data: Dictionary, hybrid: bool) -> void:
	var trees: Array = data.get("trees", [])
	var rocks: Array = data.get("rocks", [])
	var tufts: Array = data.get("tufts", [])
	var body := StaticBody3D.new()                                   # colisionadores: troncos y rocas
	body.name = "Obstacles"
	body.collision_layer = 1
	body.collision_mask = 0
	for t in trees:
		var cs := CollisionShape3D.new()
		var cy := CylinderShape3D.new()
		cy.radius = float(t.trunk)
		cy.height = 3.0
		cs.shape = cy
		cs.position = Vector3(float(t.x), float(t.y) + 1.5, float(t.z))
		body.add_child(cs)
	for o in rocks:
		var cs := CollisionShape3D.new()
		var sp := SphereShape3D.new()
		sp.radius = float(o.r) * 0.9
		cs.shape = sp
		cs.position = Vector3(float(o.x), float(o.y) + float(o.r) * 0.35, float(o.z))
		body.add_child(cs)
	root.add_child(body)
	if hybrid and not Ui.sprite_info("tree").is_empty():
		_scenery_sprites(root, trees, rocks, tufts)
	else:
		_scenery_meshes(root, int(data.get("seed", 1)) * 977 + int(data.get("index", 1)), trees, rocks, tufts)


static func _scenery_meshes(root: Node3D, seed_: int, trees: Array, rocks: Array, tufts: Array) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_
	var pal: Dictionary = Game.palette
	var leaf := Color(str(pal.get("leaf", "#4f9a3e")))
	var leaf_dark := Color(str(pal.get("leaf_dark", "#356b30")))
	var wood := Color(str(pal.get("wood", "#7a5232")))
	var stone := Color(str(pal.get("stone", "#8a8a92")))
	var metal := Color(str(pal.get("metal", "#a0a0a8")))
	var accent := Color(str(pal.get("accent", "#e0556e")))
	var gold := Color(str(pal.get("gold", "#f2c94c")))
	var tk := MeshKit.new()
	for t in trees:
		var x := float(t.x)
		var y := float(t.y)
		var z := float(t.z)
		var h := float(t.h)
		var r := float(t.r)
		var trunk_h := h * (0.42 if t.kind == "pine" else 0.5)
		var tr := float(t.trunk)
		tk.add(MeshKit.cylinder(7, 0.75), MeshKit.xf(Vector3(x, y + trunk_h / 2.0 - 0.1, z), Vector3(tr * 1.1, trunk_h + 0.2, tr * 1.1)), wood.lerp(wood.darkened(0.3), rng.randf()))
		var lc := leaf.lerp(leaf_dark, rng.randf() * 0.7).lightened(rng.randf() * 0.08)
		if t.kind == "pine":
			for k in 3:
				var rad := r * (1.35 - 0.3 * k)
				var ch := h * (0.34 - 0.03 * k)
				tk.add(MeshKit.cylinder(9, 0.0), MeshKit.xf(Vector3(x, y + trunk_h * 0.8 + float(k) * h * 0.19 + ch / 2.0, z), Vector3(rad, ch, rad), rng.randf() * TAU), lc.lerp(leaf_dark, 0.12 * k))
		else:
			var big := r * 1.3
			tk.add(MeshKit.sphere(9, 6), MeshKit.xf(Vector3(x, y + trunk_h + big * 0.55, z), Vector3(big, big * 0.9, big)), lc)
			var side := rng.randf() * TAU
			tk.add(MeshKit.sphere(8, 5), MeshKit.xf(Vector3(x + cos(side) * big * 0.6, y + trunk_h + big * 0.35, z + sin(side) * big * 0.6), Vector3(big * 0.7, big * 0.62, big * 0.7)), lc.lightened(0.1))
			tk.add(MeshKit.sphere(8, 5), MeshKit.xf(Vector3(x - cos(side) * big * 0.45, y + trunk_h + big * 0.95, z - sin(side) * big * 0.45), Vector3(big * 0.6, big * 0.55, big * 0.6)), lc.lerp(leaf_dark, 0.2))
	if tk.verts.size() > 0:
		var mi := Props3D.mesh_node(tk.build(), Props3D.near_fade(Props3D.toon(Color.WHITE, 0.0, true, true)))
		mi.name = "Trees"
		root.add_child(mi)
	var rk := MeshKit.new()
	for o in rocks:
		var r := float(o.r)
		var sq := float(o.sq)
		var c := stone.lerp(metal, rng.randf() * 0.5).darkened(rng.randf() * 0.15)
		rk.add(MeshKit.sphere(7, 4), MeshKit.xf(Vector3(float(o.x), float(o.y) + r * sq * 0.45, float(o.z)), Vector3(r, r * sq, r * rng.randf_range(0.8, 1.1)), rng.randf() * TAU, Vector3(0, 0, rng.randf_range(-0.12, 0.12))), c)
		if r > 1.0:
			rk.add(MeshKit.sphere(6, 4), MeshKit.xf(Vector3(float(o.x) + r * 0.7, float(o.y) + r * 0.2, float(o.z) - r * 0.3), Vector3(r * 0.5, r * 0.4, r * 0.5)), c.lightened(0.08))
	if rk.verts.size() > 0:
		var mi2 := Props3D.mesh_node(rk.build(), Props3D.near_fade(Props3D.toon(Color.WHITE, 0.0, true, true)))
		mi2.name = "Rocks"
		root.add_child(mi2)
	var bk := MeshKit.new()
	for f in tufts:
		var x := float(f.x)
		var y := float(f.y)
		var z := float(f.z)
		if f.kind == "flower":
			var fc := accent if rng.randf() < 0.5 else gold
			bk.add(MeshKit.cylinder(5, 1.0), MeshKit.xf(Vector3(x, y + 0.22, z), Vector3(0.03, 0.44, 0.03)), leaf_dark)
			bk.add(MeshKit.sphere(6, 4), MeshKit.xf(Vector3(x, y + 0.48, z), Vector3(0.15, 0.1, 0.15)), fc)
		else:
			for k in 3:
				var a := rng.randf() * TAU
				bk.add(MeshKit.sphere(6, 4), MeshKit.xf(Vector3(x + cos(a) * 0.2, y + 0.2, z + sin(a) * 0.2), Vector3(0.32, 0.28, 0.32)), leaf.lerp(leaf_dark, rng.randf() * 0.5))
	if bk.verts.size() > 0:
		var mi3 := Props3D.mesh_node(bk.build(), Props3D.near_fade(Props3D.toon(Color.WHITE, 0.0, false, true)))
		mi3.name = "Tufts"
		root.add_child(mi3)


static func sprite_material(name: String, billboard: int = BaseMaterial3D.BILLBOARD_FIXED_Y) -> StandardMaterial3D:
	var info := Ui.sprite_info(name)
	var m := StandardMaterial3D.new()
	m.albedo_texture = Ui.texture(str(info["frames"].get("a", info["frames"].values()[0])))
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.billboard_mode = billboard
	m.billboard_keep_scale = true
	if Game.art.get("pixel", false):
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
		m.alpha_scissor_threshold = 0.5
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
	else:
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	return m


static func sprite_multimesh(root: Node3D, name: String, items: Array, node_name: String) -> void:
	## items: [{pos: Vector3, w: float, h: float}] → un MultiMesh de carteles (una llamada de dibujo).
	if items.is_empty() or Ui.sprite_info(name).is_empty():
		return
	var q := QuadMesh.new()
	q.size = Vector2(1, 1)
	q.center_offset = Vector3(0, 0.5, 0)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = q
	mm.instance_count = items.size()
	for i in items.size():
		var it: Dictionary = items[i]
		mm.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3(float(it.w), float(it.h), 1.0)), it.pos))
	var mmi := MultiMeshInstance3D.new()
	mmi.name = node_name
	mmi.multimesh = mm
	mmi.material_override = Props3D.near_fade(sprite_material(name))
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(mmi)


static func blob_shadows(root: Node3D, items: Array) -> void:
	## Sombras redondas bajo los carteles. items: [{pos, r}]
	if items.is_empty():
		return
	var q := QuadMesh.new()
	q.size = Vector2(1, 1)
	q.orientation = PlaneMesh.FACE_Y
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_texture = Props3D.glow_tex(Color(0, 0, 0))
	m.albedo_color = Color(1, 1, 1, 0.6)
	m.render_priority = -1
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = q
	mm.instance_count = items.size()
	for i in items.size():
		var it: Dictionary = items[i]
		var d := float(it.r) * 2.0
		mm.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3(d, 1.0, d)), it.pos + Vector3(0, 0.05, 0)))
	var mmi := MultiMeshInstance3D.new()
	mmi.name = "Shadows"
	mmi.multimesh = mm
	mmi.material_override = m
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(mmi)


static func _scenery_sprites(root: Node3D, trees: Array, rocks: Array, tufts: Array) -> void:
	var ti := Ui.sprite_info("tree")
	var tree_items: Array = []
	var shadow_items: Array = []
	var asp := float(ti.get("w", 60)) / maxf(1.0, float(ti.get("h", 80)))
	for t in trees:
		var h := float(t.h) * 1.18
		tree_items.append({"pos": Vector3(float(t.x), float(t.y) - 0.05, float(t.z)), "w": h * asp, "h": h})
		shadow_items.append({"pos": Vector3(float(t.x), float(t.y), float(t.z)), "r": float(t.r) * 1.15})
	sprite_multimesh(root, "tree", tree_items, "Trees")
	var ri := Ui.sprite_info("rock")
	var rasp := float(ri.get("w", 36)) / maxf(1.0, float(ri.get("h", 19)))
	var rock_items: Array = []
	for o in rocks:
		var h := float(o.r) * 1.25
		rock_items.append({"pos": Vector3(float(o.x), float(o.y) - 0.05, float(o.z)), "w": h * rasp, "h": h})
		shadow_items.append({"pos": Vector3(float(o.x), float(o.y), float(o.z)), "r": float(o.r) * 1.0})
	sprite_multimesh(root, "rock", rock_items, "Rocks")
	for kind in ["bush", "flower"]:
		var info := Ui.sprite_info(kind)
		if info.is_empty():
			continue
		var items: Array = []
		var kasp := float(info.get("w", 20)) / maxf(1.0, float(info.get("h", 20)))
		for f in tufts:
			if f.kind != kind:
				continue
			var h := 0.9 if kind == "bush" else 0.7
			items.append({"pos": Vector3(float(f.x), float(f.y) - 0.03, float(f.z)), "w": h * kasp, "h": h})
		sprite_multimesh(root, kind, items, kind.capitalize() + "s")
	blob_shadows(root, shadow_items)
