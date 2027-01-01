class_name Props3D
extends RefCounted
## Materiales de dibujo animado, personajes y objetos del mundo 3D. Todo se arma con primitivas y los colores de la paleta que aprendió Kernel
## (en el modo híbrido, los objetos son carteles con el arte que Kernel pintó con la cápsula).

static var _toon: Shader
static var _outline: Shader
static var _beam: Shader
static var _glow_tex: Dictionary = {}


static func shader(name: String) -> Shader:
	match name:
		"toon":
			if _toon == null:
				_toon = load("res://shaders/toon.gdshader")
			return _toon
		"outline":
			if _outline == null:
				_outline = load("res://shaders/outline.gdshader")
			return _outline
		_:
			if _beam == null:
				_beam = load("res://shaders/beam.gdshader")
			return _beam


static func toon(color: Color, glow: float = 0.0, outline: bool = true, vertex_color: bool = false) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = shader("toon")
	m.set_shader_parameter("albedo", color)
	m.set_shader_parameter("vertex_color", vertex_color)
	if glow > 0.0:
		m.set_shader_parameter("emission_color", Vector3(color.r, color.g, color.b))
		m.set_shader_parameter("emission_energy", glow)
	if outline:
		m.next_pass = outline_material(Color(0.06, 0.05, 0.09), 2.0)
	return m


const NEAR_FADE_MIN := 1.5     # a menos de esta distancia (m) de la cámara, el escenario desaparece
const NEAR_FADE_MAX := 4.5     # a más, se ve entero; en el medio se «puntea» para no tapar al personaje


static func near_fade(m: Material) -> Material:
	## Desvanece el escenario (árboles, rocas, matas) cuando la cámara se le acerca. Es un punteado, no una transparencia: no cambia el orden de dibujo.
	var sm := m as StandardMaterial3D
	if sm != null:
		sm.distance_fade_mode = BaseMaterial3D.DISTANCE_FADE_PIXEL_DITHER
		sm.distance_fade_min_distance = NEAR_FADE_MIN
		sm.distance_fade_max_distance = NEAR_FADE_MAX
	var shm := m as ShaderMaterial
	if shm != null:
		shm.set_shader_parameter("near_fade_min", NEAR_FADE_MIN)
		shm.set_shader_parameter("near_fade_max", NEAR_FADE_MAX)
		if shm.next_pass != null:
			near_fade(shm.next_pass)
	return m


static func outline_material(color: Color, width_px: float) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = shader("outline")
	m.set_shader_parameter("color", color)
	m.set_shader_parameter("width_px", width_px)
	return m


static func glow_tex(color: Color) -> GradientTexture2D:
	var key := color.to_html()
	if _glow_tex.has(key):
		return _glow_tex[key]
	var g := Gradient.new()
	g.colors = PackedColorArray([Color(color.r, color.g, color.b, 0.6), Color(color.r, color.g, color.b, 0.16), Color(color.r, color.g, color.b, 0.0)])
	g.offsets = PackedFloat32Array([0.0, 0.42, 1.0])
	var t := GradientTexture2D.new()
	t.gradient = g
	t.fill = GradientTexture2D.FILL_RADIAL
	t.fill_from = Vector2(0.5, 0.5)
	t.fill_to = Vector2(1.0, 0.5)
	t.width = 96
	t.height = 96
	_glow_tex[key] = t
	return t


static func glow(color: Color, size: float) -> MeshInstance3D:
	## Halo aditivo que mira siempre a la cámara.
	var q := QuadMesh.new()
	q.size = Vector2(size, size)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.albedo_texture = glow_tex(color)
	m.albedo_color = Color(1, 1, 1, 1)
	m.disable_receive_shadows = true
	m.no_depth_test = false
	var mi := MeshInstance3D.new()
	mi.mesh = q
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mi


static func beam(color: Color, radius: float, height: float, energy: float = 1.4) -> MeshInstance3D:
	var c := CylinderMesh.new()
	c.top_radius = radius * 0.55
	c.bottom_radius = radius
	c.height = height
	c.radial_segments = 16
	c.rings = 1
	c.cap_top = false
	c.cap_bottom = false
	var m := ShaderMaterial.new()
	m.shader = shader("beam")
	m.set_shader_parameter("color", color)
	m.set_shader_parameter("energy", energy)
	var mi := MeshInstance3D.new()
	mi.mesh = c
	mi.material_override = m
	mi.position.y = height / 2.0
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mi


static func mesh_node(mesh: Mesh, mat: Material, pos: Vector3 = Vector3.ZERO, scale_: Vector3 = Vector3.ONE) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = mat
	mi.position = pos
	mi.scale = scale_
	return mi


static func sphere_mesh(r: float, seg: int = 12, rings: int = 7) -> SphereMesh:
	var s := SphereMesh.new()
	s.radius = r
	s.height = r * 2.0
	s.radial_segments = seg
	s.rings = rings
	return s


static func capsule_mesh(r: float, h: float, seg: int = 10) -> CapsuleMesh:
	var c := CapsuleMesh.new()
	c.radius = r
	c.height = h
	c.radial_segments = seg
	c.rings = 4
	return c


static func role(name: String, fallback: String) -> Color:
	return Ui.col(name, fallback)


# ---------------------------------------------------------------------------------------------- personajes
static func hero_model() -> Node3D:
	## Aventurero de mallas simples con los colores del héroe pintado (ropa, capa, pelo, piel, botas): cuerpo, cabeza, pelo, capa, brazos y piernas que se balancean.
	var skin := role("skin", "#e8aa77")
	var cloth := role("cloth_a", "#697ea2")
	var cape := role("cloth_b", "#e6a661")
	var hair_c := role("hair", "#4c3335")
	var pants := role("pants", "#697ea2")
	var boots := role("boots", "#493135")
	var root := Node3D.new()
	root.name = "Model"
	var body := mesh_node(capsule_mesh(0.3, 0.95), toon(cloth), Vector3(0, 0.78, 0))
	body.name = "Body"
	root.add_child(body)
	var head := mesh_node(sphere_mesh(0.27), toon(skin), Vector3(0, 1.4, 0))
	head.name = "Head"
	root.add_child(head)
	var hair := mesh_node(sphere_mesh(0.285, 12, 6), toon(hair_c), Vector3(0, 1.46, -0.05), Vector3(1.0, 0.82, 1.0))
	hair.name = "Hair"
	root.add_child(hair)
	for sx in [-1.0, 1.0]:
		root.add_child(mesh_node(sphere_mesh(0.045, 8, 4), toon(Color(0.07, 0.06, 0.1), 0.0, false), Vector3(sx * 0.1, 1.38, 0.245)))
	var cape_pivot := Node3D.new()
	cape_pivot.name = "CapePivot"
	cape_pivot.position = Vector3(0, 1.12, -0.26)
	var pack := mesh_node(MeshKit.box(), toon(cape), Vector3(0, -0.3, -0.05), Vector3(0.44, 0.62, 0.08))
	pack.name = "Cape"
	cape_pivot.add_child(pack)
	root.add_child(cape_pivot)
	for side in [["ArmL", -1.0], ["ArmR", 1.0]]:
		var pivot := Node3D.new()
		pivot.name = side[0]
		pivot.position = Vector3(float(side[1]) * 0.38, 1.05, 0)
		pivot.add_child(mesh_node(capsule_mesh(0.09, 0.5, 8), toon(skin), Vector3(0, -0.2, 0)))
		root.add_child(pivot)
	for side in [["LegL", -1.0], ["LegR", 1.0]]:
		var pivot := Node3D.new()
		pivot.name = side[0]
		pivot.position = Vector3(float(side[1]) * 0.14, 0.42, 0)
		pivot.add_child(mesh_node(capsule_mesh(0.11, 0.56, 8), toon(pants), Vector3(0, -0.18, 0)))
		pivot.add_child(mesh_node(sphere_mesh(0.13, 8, 5), toon(boots), Vector3(0, -0.4, 0.04), Vector3(1.0, 0.7, 1.35)))
		root.add_child(pivot)
	return root


static func animate_hero(model: Node3D, phase: float, speed01: float, air: bool, squash: float) -> void:
	var swing := sin(phase) * 0.9 * speed01
	var al: Node3D = model.get_node("ArmL")
	var ar: Node3D = model.get_node("ArmR")
	var ll: Node3D = model.get_node("LegL")
	var lr: Node3D = model.get_node("LegR")
	if air:
		al.rotation.x = -2.4
		ar.rotation.x = -2.4
		ll.rotation.x = 0.5
		lr.rotation.x = -0.4
	else:
		al.rotation.x = swing
		ar.rotation.x = -swing
		ll.rotation.x = -swing
		lr.rotation.x = swing
	var cp: Node3D = model.get_node_or_null("CapePivot")
	if cp != null:
		cp.rotation.x = 0.06 + 0.5 * speed01 + (0.45 if air else 0.0) + 0.05 * sin(phase * 2.0) * speed01
	model.scale = Vector3(1.0 + squash * 0.18, 1.0 - squash * 0.22, 1.0 + squash * 0.18)


static func slime_model(color: Color) -> Node3D:
	var root := Node3D.new()
	var body := mesh_node(sphere_mesh(0.55, 14, 8), toon(color, 0.15), Vector3(0, 0.42, 0), Vector3(1.0, 0.78, 1.0))
	body.name = "Body"
	root.add_child(body)
	for sx in [-1.0, 1.0]:
		var eye := mesh_node(sphere_mesh(0.11, 8, 5), toon(Color(1, 1, 1), 0.0, false), Vector3(sx * 0.2, 0.55, 0.42))
		root.add_child(eye)
		root.add_child(mesh_node(sphere_mesh(0.055, 6, 4), toon(Color(0.05, 0.04, 0.08), 0.0, false), Vector3(sx * 0.2, 0.55, 0.52)))
	return root


# ---------------------------------------------------------------------------------------------- objetos
static func sprite(name: String, frame: String, height_m: float, y_off: float = 0.0) -> Sprite3D:
	## Cartel con el arte pintado (modo híbrido): apoyado en el suelo, mira a la cámara girando solo alrededor del eje vertical.
	var info := Ui.sprite_info(name)
	var s := Sprite3D.new()
	if info.is_empty():
		return s
	var tex := Ui.texture(str(info["frames"].get(frame, info["frames"].values()[0])))
	s.texture = tex
	s.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
	s.pixel_size = height_m / float(maxi(1, tex.get_height()))
	s.centered = true
	s.offset = Vector2(0, tex.get_height() / 2.0)
	s.position.y = y_off
	s.shaded = false
	s.double_sided = true
	s.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD if Game.art.get("pixel", false) else SpriteBase3D.ALPHA_CUT_OPAQUE_PREPASS
	s.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS if Game.art.get("pixel", false) else BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	s.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return s


static func orb(hybrid: bool) -> Node3D:
	var gold := role("gold", "#f2c94c")
	var n := Node3D.new()
	if hybrid:
		var s := sprite("coin", "a", 0.62)
		s.offset = Vector2(0, -s.texture.get_height() / 2.0) if s.texture != null else Vector2.ZERO
		s.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		n.add_child(s)
	elif MundoReal.disponible():
		# en el mundo realista el orbe es una cuenta de oro pulido con un halo chico, no un disco plano
		var m := StandardMaterial3D.new()
		m.albedo_color = gold
		m.metallic = 0.9
		m.roughness = 0.22
		m.emission_enabled = true
		m.emission = gold
		m.emission_energy_multiplier = 0.55
		n.add_child(mesh_node(sphere_mesh(0.15, 24, 12), m))
		n.add_child(glow(gold, 0.55))
		return n
	else:
		n.add_child(mesh_node(sphere_mesh(0.26, 10, 6), toon(gold.lightened(0.1), 0.9, true)))
	n.add_child(glow(gold, 1.15))
	return n


static func gem(hybrid: bool) -> Node3D:
	var c := role("gem", "#5fd0e8")
	var n := Node3D.new()
	if hybrid:
		var s := sprite("gem", "a", 0.95)
		s.offset = Vector2(0, -s.texture.get_height() / 2.0) if s.texture != null else Vector2.ZERO
		s.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		n.add_child(s)
	else:
		var kit := MeshKit.new()
		kit.add(MeshKit.sphere(4, 2), MeshKit.xf(Vector3.ZERO, Vector3(0.36, 0.55, 0.36)), c.lightened(0.15))
		n.add_child(mesh_node(kit.build(), toon(c, 0.7, true, true)))
	n.add_child(glow(c, 2.2))
	return n


static func heart(hybrid: bool) -> Node3D:
	var c := role("accent", "#e0556e")
	var n := Node3D.new()
	var s := sprite("heart", "a", 0.85)
	s.offset = Vector2(0, -s.texture.get_height() / 2.0) if s.texture != null else Vector2.ZERO
	s.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	n.add_child(s)
	n.add_child(glow(c, 1.8))
	return n


static func flag(hybrid: bool) -> Dictionary:
	## Devuelve {node, on}: `on` enciende el banderín.
	var n := Node3D.new()
	var wood := role("wood", "#8a5a34")
	var cloth_off := role("stone", "#8a8a92")
	var cloth_on := role("accent", "#e0556e")
	var cloth: MeshInstance3D = null
	if hybrid and not Ui.sprite_info("flag").is_empty():
		var s := sprite("flag", "off", 3.0)
		n.add_child(s)
		return {"node": n, "sprite": s}
	n.add_child(mesh_node(MeshKit.cylinder(8, 1.0), toon(wood), Vector3(0, 1.4, 0), Vector3(0.07, 2.8, 0.07)))
	cloth = mesh_node(MeshKit.box(), toon(cloth_off, 0.0, true), Vector3(0.45, 2.45, 0), Vector3(0.9, 0.6, 0.05))
	n.add_child(cloth)
	return {"node": n, "cloth": cloth, "on_color": cloth_on}


static func beacon(hybrid: bool) -> Dictionary:
	var n := Node3D.new()
	var gold := role("gold", "#f2c94c")
	var stone := role("stone", "#8a8a92")
	var base := mesh_node(MeshKit.cylinder(10, 0.8), toon(stone), Vector3(0, 0.35, 0), Vector3(1.5, 0.7, 1.5))
	n.add_child(base)
	var core := mesh_node(sphere_mesh(0.55, 14, 8), toon(stone.lerp(gold, 0.15), 0.2), Vector3(0, 1.5, 0))
	n.add_child(core)
	var ring := TorusMesh.new()
	ring.inner_radius = 0.9
	ring.outer_radius = 1.02
	var rm := mesh_node(ring, toon(gold, 0.4, false), Vector3(0, 1.5, 0))
	n.add_child(rm)
	var light := OmniLight3D.new()
	light.position = Vector3(0, 2.0, 0)
	light.light_color = gold
	light.omni_range = 9.0
	light.light_energy = 0.0
	n.add_child(light)
	var beam_ := beam(gold, 1.1, 34.0, 1.6)
	beam_.visible = false
	n.add_child(beam_)
	return {"node": n, "core": core, "ring": rm, "light": light, "beam": beam_, "gold": gold, "stone": stone}
