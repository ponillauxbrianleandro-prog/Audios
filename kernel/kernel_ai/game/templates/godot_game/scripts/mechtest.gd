extends Node
## Cada mecánica en su tramo: el robot lo pasa con ella y NO lo pasa sin ella (si pasara igual, la prueba no probaría nada).

var main: Node


func _ready() -> void:
	call_deferred("_run")


func _play(i: int, off: String) -> Dictionary:
	Game.args["sin"] = off
	var lv: Node = main.start_level(i, "bot", false)
	var box := {}
	lv.finished.connect(func(r: Dictionary) -> void: box["r"] = r)
	var lim := float(lv.data.get("time_limit", 60))
	while not box.has("r") and lv.t < lim:
		await get_tree().physics_frame
	var res: Dictionary = box.get("r", {"won": false, "reason": "timeout"})
	return {"won": bool(res.get("won", false)), "reason": str(res.get("reason", "")), "x": snappedf(lv.player.global_position.x, 1.0), "t": snappedf(lv.t, 0.1)}


func _run() -> void:
	var report := {}
	var ok := true
	var ensayos: Array = []
	for i in range(1, int(Game.cfg.get("levels", 1)) + 1):
		var kind := str(Game.read_json("res://data/level_%d.json" % i).get("prueba", ""))
		if kind == "":
			continue
		var con: Dictionary = await _play(i, "")
		var sin: Dictionary = await _play(i, kind)
		report[kind] = {"con": con, "sin": sin, "ok": con.won and not sin.won}
		ok = ok and report[kind]["ok"]
		ensayos.append({"mecanica": kind, "con": con, "sin": sin})
	Game.args.erase("sin")
	print("KGAME_MECH ", JSON.stringify({"ok": ok and not report.is_empty(), "mechanics": report, "ensayos": ensayos}))
	get_tree().quit(0 if ok and not report.is_empty() else 1)
