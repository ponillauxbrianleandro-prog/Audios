class_name MeshKit
extends RefCounted
## Malla combinada: se agregan piezas (esferas, cilindros, cajas…) con su transformación y su color y al final todo es UNA malla con colores de vértice
## (un bosque entero se dibuja en una sola llamada). Las primitivas se reutilizan: se piden con `sphere()`, `cone()`, `cylinder()` y `box()`.

static var _prims: Dictionary = {}

var verts := PackedVector3Array()
var norms := PackedVector3Array()
var cols := PackedColorArray()
var idx := PackedInt32Array()


static func sphere(segments: int = 8, rings: int = 5) -> Mesh:
	var key := "s%d_%d" % [segments, rings]
	if not _prims.has(key):
		var m := SphereMesh.new()
		m.radius = 1.0
		m.height = 2.0
		m.radial_segments = segments
		m.rings = rings
		_prims[key] = m
	return _prims[key]


static func cylinder(segments: int = 8, top: float = 1.0) -> Mesh:
	## Cilindro de radio 1 (abajo) y altura 1, centrado en el origen. `top` < 1 lo vuelve tronco de cono; 0 = cono.
	var key := "c%d_%.2f" % [segments, top]
	if not _prims.has(key):
		var m := CylinderMesh.new()
		m.bottom_radius = 1.0
		m.top_radius = top
		m.height = 1.0
		m.radial_segments = segments
		m.rings = 1
		_prims[key] = m
	return _prims[key]


static func box() -> Mesh:
	if not _prims.has("box"):
		var m := BoxMesh.new()
		m.size = Vector3.ONE
		_prims["box"] = m
	return _prims["box"]


static func xf(pos: Vector3, scale_: Vector3 = Vector3.ONE, yaw: float = 0.0, tilt: Vector3 = Vector3.ZERO) -> Transform3D:
	var b := Basis.from_euler(Vector3(tilt.x, yaw + tilt.y, tilt.z))
	b = b.scaled(scale_)
	return Transform3D(b, pos)


func add(mesh: Mesh, t: Transform3D, color: Color) -> void:
	var arr: Array = mesh.get_mesh_arrays()
	var v: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
	var n: PackedVector3Array = arr[Mesh.ARRAY_NORMAL]
	var ix: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
	var base := verts.size()
	var bn := t.basis.inverse().transposed()
	for i in v.size():
		verts.append(t * v[i])
		norms.append((bn * n[i]).normalized())
		cols.append(color)
	for k in ix:
		idx.append(base + k)


func build() -> ArrayMesh:
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	arrays[Mesh.ARRAY_COLOR] = cols
	arrays[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return m
