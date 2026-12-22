class_name Terrain3D
extends RefCounted
## Terreno de la isla a partir del mapa de alturas que calculó Kernel (data/level_N.json). Cada celda son dos triángulos con la diagonal de (i+1, j) a (i, j+1):
## EXACTAMENTE los mismos que usa el generador para colocar las colecciones y trazar la ruta del robot, así que lo que Kernel calculó es lo que pisa el personaje.
## La malla visible y el colisionador salen de los mismos triángulos.

static var _shader: Shader


static func height_at(h: PackedFloat32Array, res: int, cell: float, x: float, z: float) -> float:
	var half := (res - 1) * cell / 2.0
	var fx := (clampf(x, -half, half - 1e-6) + half) / cell
	var fz := (clampf(z, -half, half - 1e-6) + half) / cell
	var i := int(fx)
	var j := int(fz)
	var u := fx - float(i)
	var v := fz - float(j)
	var h00 := h[j * res + i]
	var h10 := h[j * res + i + 1]
	var h01 := h[(j + 1) * res + i]
	var h11 := h[(j + 1) * res + i + 1]
	if u + v <= 1.0:
		return h00 + u * (h10 - h00) + v * (h01 - h00)
	return h11 + (1.0 - u) * (h01 - h11) + (1.0 - v) * (h10 - h11)


static func hash2(i: int, j: int) -> float:
	var s := sin(float(i) * 12.9898 + float(j) * 78.233) * 43758.5453
	return s - floorf(s)


static func shader() -> Shader:
	if _shader == null:
		_shader = load("res://shaders/terrain.gdshader")
	return _shader


static func slope_at(h: PackedFloat32Array, res: int, cell: float, i: int, j: int) -> float:
	## Pendiente (Δy/Δx) por diferencias centrales.
	var il := maxi(i - 1, 0)
	var ir := mini(i + 1, res - 1)
	var jl := maxi(j - 1, 0)
	var jr := mini(j + 1, res - 1)
	var dx := (h[j * res + ir] - h[j * res + il]) / (float(ir - il) * cell)
	var dz := (h[jr * res + i] - h[jl * res + i]) / (float(jr - jl) * cell)
	return sqrt(dx * dx + dz * dz)


static func normal_at(h: PackedFloat32Array, res: int, cell: float, i: int, j: int) -> Vector3:
	## Normal suave por núcleo de Sobel 3x3 (promedia las tres filas/columnas vecinas: menos ruido de celda que las diferencias centrales).
	var il := maxi(i - 1, 0)
	var ir := mini(i + 1, res - 1)
	var jl := maxi(j - 1, 0)
	var jr := mini(j + 1, res - 1)
	var dx := 0.0
	var dz := 0.0
	var wsum := 0.0
	for jj in range(jl, jr + 1):
		var wj := 2.0 if jj == j else 1.0
		dx += wj * (h[jj * res + ir] - h[jj * res + il]) / (float(ir - il) * cell)
		wsum += wj
	dx /= wsum
	wsum = 0.0
	for ii in range(il, ir + 1):
		var wi := 2.0 if ii == i else 1.0
		dz += wi * (h[jr * res + ii] - h[jl * res + ii]) / (float(jr - jl) * cell)
		wsum += wi
	dz /= wsum
	return Vector3(-dx, 1.0, -dz).normalized()


static func build(data: Dictionary, hybrid: bool, textures: Dictionary = {}) -> StaticBody3D:
	## Devuelve un StaticBody3D (capa 1) con la malla del terreno y su colisionador de triángulos.
	var res := int(data.res)
	var cell := float(data.cell)
	var h := PackedFloat32Array(data.heights)
	var half := (res - 1) * cell / 2.0
	var tint := str(data.get("tint", "meadow"))
	var maxh := 0.0
	for v in h:
		maxh = maxf(maxh, v)
	var pal: Dictionary = Game.palette
	var grass := Color(str(pal.get("grass", "#6bb04a")))
	var leaf := Color(str(pal.get("leaf", "#4f9a3e")))
	var earth := Color(str(pal.get("earth", "#8a5a34")))
	var stone := Color(str(pal.get("stone", "#8a8a92")))
	var white := Color(str(pal.get("white", "#f2f2f0")))
	var gold := Color(str(pal.get("gold", "#e6c24a")))
	var sand := earth.lerp(gold, 0.3).lightened(0.42)
	var snow := white.lerp(Color(0.92, 0.95, 1.0), 0.7)
	var verts := PackedVector3Array()
	var norms := PackedVector3Array()
	var cols := PackedColorArray()
	verts.resize(res * res)
	norms.resize(res * res)
	cols.resize(res * res)
	for j in res:
		for i in res:
			var k := j * res + i
			var x := float(i) * cell - half
			var z := float(j) * cell - half
			var y := h[k]
			verts[k] = Vector3(x, y, z)
			norms[k] = normal_at(h, res, cell, i, j)
			var sl := slope_at(h, res, cell, i, j)
			var nz := hash2(i, j)
			var patch := 0.5 + 0.5 * sin(x * 0.13 + 1.7) * sin(z * 0.17 - 0.6)
			var rock_f := smoothstep(0.5, 0.95, sl)
			if hybrid:
				var b := 0.9 + 0.16 * nz + 0.06 * patch
				if y < 0.9:
					b *= 0.96
				cols[k] = Color(b, b, b, rock_f)
			else:
				var c := grass.lerp(leaf, 0.2 + 0.55 * patch).lightened(0.07 * (nz - 0.5))
				c = c.lerp(sand, clampf((1.15 - y) / 0.55, 0.0, 1.0))
				c = c.lerp(stone.lerp(stone.darkened(0.25), nz), rock_f)
				if tint == "peaks" and y > maxh * 0.62:
					c = c.lerp(snow, clampf((y - maxh * 0.62) / (maxh * 0.12), 0.0, 1.0) * (1.0 - rock_f * 0.6))
				cols[k] = c
	var idx := PackedInt32Array()
	idx.resize((res - 1) * (res - 1) * 6)
	var faces := PackedVector3Array()
	faces.resize((res - 1) * (res - 1) * 6)
	var n := 0
	for j in res - 1:
		for i in res - 1:
			var a := j * res + i
			var b2 := a + 1
			var c2 := a + res
			var d := c2 + 1
			for q in [a, b2, c2, d, c2, b2]:
				idx[n] = q
				faces[n] = verts[q]
				n += 1
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	arrays[Mesh.ARRAY_COLOR] = cols
	arrays[Mesh.ARRAY_INDEX] = idx
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var mat := ShaderMaterial.new()
	mat.shader = shader()
	mat.set_shader_parameter("use_tex", hybrid and not textures.is_empty())
	mat.set_shader_parameter("water_y", float(data.get("water_y", 0.0)))
	mat.set_shader_parameter("foam_color", Color(str(pal.get("white", "#f2f2f0"))).lerp(Color.WHITE, 0.5))
	for k in textures:
		mat.set_shader_parameter(k, textures[k])
	var body := StaticBody3D.new()
	body.name = "Terrain"
	body.collision_layer = 1
	body.collision_mask = 0
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF      # la ladera no se hace sombra a sí misma (los triángulos grandes dejan dientes de sierra en el borde de la sombra); sí la reciben de árboles, rocas y personaje
	body.add_child(mi)
	var shape := ConcavePolygonShape3D.new()
	shape.set_faces(faces)
	shape.backface_collision = true
	var cs := CollisionShape3D.new()
	cs.shape = shape
	body.add_child(cs)
	return body
