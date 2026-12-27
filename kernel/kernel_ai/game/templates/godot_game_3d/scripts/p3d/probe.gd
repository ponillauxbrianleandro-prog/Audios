extends Node3D
## Calibración de color y luz (`--probe=RUTA.png`, solo 3D). Dos suelos planos con los sombreadores reales (toon y terreno) bajo el sol y el
## ambiente reales del juego: uno al sol y otro bajo la sombra de un cubo flotante. Se mide el color que sale en pantalla y se compara con el
## de la paleta. Detecta regresiones del manejo de color (conversión doble a lineal, cambios en la energía de las luces, el sol con sombras que el
## renderizador de compatibilidad suma en otra pasada, ya en sRGB) sin depender del encuadre de un nivel.
##
## También mide el desvanecido del escenario cerca de la cámara (árboles, rocas y matas se «puntean» en vez de tapar al personaje): cuatro cuadrados chicos,
## uno pegado a la cámara con el desvanecido del sombreador de dibujo animado (tiene que desaparecer), uno lejos con el mismo desvanecido (tiene que verse),
## uno pegado a la cámara SIN desvanecido (control: prueba que la medición distingue «dibujado» de «descartado») y uno pegado a la cámara con el material
## de los carteles del modo híbrido (tiene que desaparecer).
##
## Imprime `KGAME_PROBE {json}`: la paleta (hierba) y, por sombreador, el color medio de la zona soleada y de la zona en sombra, en sRGB 0–255,
## y `fade`: cuánto se distingue del fondo cada cartel (0 = no se ve, 1 = se ve del todo).

const GROUND_Y := 5.0
const CENTERS := {"toon": -5.0, "terrain": 5.0}
const BOX_H := 3.0
const CAM_Y := 25.0
# Los cuadrados quedan casi sobre el eje de la cámara: el material de los carteles mide la distancia en línea recta (no en profundidad), y de lado cuenta.
const FADE_X := {"near": -0.8, "far": 0.0, "plain": 0.8, "sprite": 0.0}
const FADE_Z := {"near": 0.0, "far": 1.4, "plain": 0.0, "sprite": 0.0}
const FADE_DIST := {"near": 1.0, "far": 8.0, "plain": 1.0, "sprite": 1.0}       # profundidad de cada cuadrado respecto de la cámara (m)

var shot_path := ""
var frames := 0
var cam: Camera3D
var sun: DirectionalLight3D
var grass := Color()
var points := {}


func _ready() -> void:
	shot_path = Game.arg("probe")
	Island.environment(self, Color(1, 1, 1))
	sun = get_node("Sun") as DirectionalLight3D
	var probe_env := (get_node("Env") as WorldEnvironment).environment as Environment
	probe_env.fog_enabled = false        # se mide el sombreado, no la bruma
	probe_env.ssao_enabled = false       # ni la oclusión ambiental ni el brillo de Forward+/Mobile: la calibración compara el color directo con la paleta
	probe_env.glow_enabled = false
	grass = Color(str(Game.palette.get("grass", "#6bb04a")))
	cam = Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.size = 12.0
	add_child(cam)
	cam.look_at_from_position(Vector3(0, CAM_Y, 0), Vector3(0, GROUND_Y, 0), Vector3(0, 0, -1))
	cam.make_current()
	var ldir := -sun.global_transform.basis.z                   # hacia dónde viaja la luz
	var flat := Vector3(ldir.x, 0.0, ldir.z).normalized()
	for kind in CENTERS:
		var x: float = CENTERS[kind]
		_ground(str(kind), x)
		var box := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(2, 2, 2)
		box.mesh = bm
		var mat := StandardMaterial3D.new()
		mat.albedo_color = Color(0.25, 0.25, 0.25)
		box.material_override = mat
		box.position = Vector3(x, GROUND_Y + BOX_H, 0)
		add_child(box)
		var top := box.position
		var shadow_c := top + ldir * (BOX_H / -ldir.y)             # donde cae el centro de la sombra del cubo
		points[str(kind)] = {"lit": Vector3(x, GROUND_Y, 0) - flat * 2.0, "shadow": shadow_c}
	_fade_quads()


func _fade_quads() -> void:
	for kind in FADE_X:
		var mi := MeshInstance3D.new()
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var pm := PlaneMesh.new()
		pm.size = Vector2(0.6, 0.6)
		mi.mesh = pm
		var mat: Material
		if kind == "sprite":
			var sm := StandardMaterial3D.new()                   # como los carteles del modo híbrido: sin luz, con distancia de desvanecido del material
			sm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			sm.albedo_color = Color(0.9, 0.1, 0.6)
			mat = Props3D.near_fade(sm)
		else:
			mat = Props3D.toon(Color(0.9, 0.1, 0.6), 0.0, false)
			if kind != "plain":
				Props3D.near_fade(mat)
		mi.material_override = mat
		mi.position = Vector3(FADE_X[kind], CAM_Y - FADE_DIST[kind], FADE_Z[kind])
		add_child(mi)


func _fade_diff(img: Image, kind: String) -> float:
	## Cuánto se distingue el centro del cuadrado del fondo (mayor diferencia entre canales, 0–1).
	var bg := img.get_pixelv(Vector2i(cam.unproject_position(Vector3(0, GROUND_Y, 4.5))))
	var c := img.get_pixelv(Vector2i(cam.unproject_position(Vector3(FADE_X[kind], GROUND_Y, FADE_Z[kind]))))
	return snappedf(maxf(absf(c.r - bg.r), maxf(absf(c.g - bg.g), absf(c.b - bg.b))), 0.001)


func _ground(kind: String, x: float) -> void:
	var mi := MeshInstance3D.new()
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat := ShaderMaterial.new()
	if kind == "toon":
		var pm := PlaneMesh.new()
		pm.size = Vector2(6, 6)
		mi.mesh = pm
		mat.shader = load("res://shaders/toon.gdshader")
		mat.set_shader_parameter("albedo", grass)
	else:
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for p: Vector3 in [Vector3(-3, 0, -3), Vector3(3, 0, -3), Vector3(-3, 0, 3), Vector3(3, 0, -3), Vector3(3, 0, 3), Vector3(-3, 0, 3)]:
			st.set_normal(Vector3.UP)
			st.set_color(Color(grass.r, grass.g, grass.b, 0.0))
			st.add_vertex(p)
		mi.mesh = st.commit()
		mat.shader = load("res://shaders/terrain.gdshader")
		mat.set_shader_parameter("water_y", -100.0)
	mi.material_override = mat
	mi.position = Vector3(x, GROUND_Y, 0)
	add_child(mi)


func _region(img: Image, c: Vector3) -> Array:
	var sum := Vector3.ZERO
	var n := 0
	for i in 6:
		for j in 6:
			var w := c + Vector3((float(i) - 2.5) * 0.3, 0.0, (float(j) - 2.5) * 0.3)
			var px := Vector2i(cam.unproject_position(w))
			var col := img.get_pixelv(px)
			sum += Vector3(col.r, col.g, col.b)
			n += 1
	sum = sum / float(n) * 255.0
	return [snappedf(sum.x, 0.1), snappedf(sum.y, 0.1), snappedf(sum.z, 0.1)]


func _process(_delta: float) -> void:
	frames += 1
	if frames < 8:
		return
	var img := get_viewport().get_texture().get_image()
	img.save_png(shot_path)
	var res := {"palette": [snappedf(grass.r * 255.0, 0.1), snappedf(grass.g * 255.0, 0.1), snappedf(grass.b * 255.0, 0.1)]}
	for kind in points:
		res[kind] = {"lit": _region(img, points[kind]["lit"]), "shadow": _region(img, points[kind]["shadow"])}
	res["fade"] = {"near": _fade_diff(img, "near"), "far": _fade_diff(img, "far"), "plain": _fade_diff(img, "plain"), "sprite": _fade_diff(img, "sprite")}
	print("KGAME_PROBE ", JSON.stringify(res))
	get_tree().quit()
