extends SceneTree
## Comprobación SIN render (godot --headless --script res://check_timeline.gd) de la línea de tiempo de t1_scene.gd.
## Construye la escena completa (GLB, animaciones, lluvia, chispas, esquirlas), la evalúa a varios instantes y escribe una línea
## «T1CHECK {json}» con medidas numéricas; engine/core/kengine/checks_cinematic.py las interpreta (con controles negativos).

class Host extends Node3D:
	var cam: Camera3D


func _snap(st: Dictionary) -> Dictionary:
	var o := {}
	for nm in ["hero", "brute", "rusher", "drone"]:
		var c: Dictionary = st[nm]
		var sk := c["sk"] as Skeleton3D
		var tip_bone := sk.find_bone("hand.R")
		var p := (sk.global_transform * sk.get_bone_global_pose(tip_bone)).origin if tip_bone >= 0 else Vector3.ZERO
		o[nm] = [p.x, p.y, p.z, (c["root"] as Node3D).global_position.x, (c["root"] as Node3D).global_position.z]
	o["rain_clock"] = float(st["rain_clock"])
	var cp := (st["cam"] as Camera3D).global_position
	o["cam"] = [cp.x, cp.y, cp.z]
	var shards_vis := 0
	for sd in st["shards"]:
		if (sd["node"] as Node3D).visible:
			shards_vis += 1
	o["shards_visible"] = shards_vis
	o["sparks_visible"] = (st["sparks"]["node"] as Node3D).visible if st.has("sparks") else false
	var pm: ShaderMaterial = st["post"]
	o["fade"] = float(pm.get_shader_parameter("fade"))
	o["flash"] = float(pm.get_shader_parameter("flash"))
	o["desat"] = float(pm.get_shader_parameter("desat"))
	o["trail_progress"] = float((st["trail_mat"] as ShaderMaterial).get_shader_parameter("progress"))
	return o


func _initialize() -> void:
	await process_frame                   # el árbol ya está vivo (to_global y global_transform necesitan nodos dentro del árbol)
	var host := Host.new()
	root.add_child(host)
	var report := {}
	var S = load("res://t1_scene.gd")
	var st: Dictionary = S.build(host, {"height": "270", "rain": "300"}, report)
	var out := {"consts": {"T_STOP": S.T_STOP, "T_ORBIT": S.T_ORBIT, "T_FADE": S.T_FADE, "T_STILL": S.T_STILL}, "ok_build": bool(report.get("ok", false))}
	for t in [0.0, 1.0, 1.0, 2.0, 2.6, 3.0, 3.2, 3.4, 6.0, 7.5, 8.6]:
		S.update(st, t)
		out["t=%s#%d" % [str(t), out.size()]] = _snap(st)
	print("T1CHECK " + JSON.stringify(out))
	quit()
