extends Node
## Autoload "PerfMonitor" (motor Kernel): mide fotogramas reales de CUALQUIER proyecto Godot sin modificarlo.
## kengine.perf lo inyecta con un override.cfg temporal. Argumentos de usuario (después de --):
##   --perf-report=ABS.json  --perf-frames=120  --perf-warmup=20  --quality=LOW|MEDIUM|HIGH|CINEMATIC
## Mide en esta máquina (render por software sin GPU): son una línea base comparativa, no requisitos de hardware.
const PROFILES := {
	"LOW": {"msaa": 0, "scale": 0.6, "shadows": false, "atlas": 1024, "dir": 1024},
	"MEDIUM": {"msaa": 1, "scale": 0.8, "shadows": true, "atlas": 2048, "dir": 2048},
	"HIGH": {"msaa": 2, "scale": 1.0, "shadows": true, "atlas": 4096, "dir": 4096},
	"CINEMATIC": {"msaa": 3, "scale": 1.0, "shadows": true, "atlas": 8192, "dir": 8192},
}
var args := {}
var out_path := ""
var quality := "HIGH"
var frames_target := 120
var warmup := 20
var frame := 0
var last_us := 0
var times_us: Array = []
var samples := {"draw_calls": [], "objects": [], "primitives": []}

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--") and a.contains("="):
			var kv := a.substr(2).split("=", true, 1)
			args[kv[0]] = kv[1]
	out_path = args.get("perf-report", "")
	if out_path == "":
		set_process(false)
		return
	quality = args.get("quality", "HIGH")
	frames_target = int(args.get("perf-frames", "120"))
	warmup = int(args.get("perf-warmup", "20"))
	_apply_quality.call_deferred()

func _apply_quality() -> void:
	var p: Dictionary = PROFILES.get(quality, PROFILES["HIGH"])
	var vp := get_viewport()
	vp.msaa_3d = p["msaa"]
	vp.scaling_3d_scale = p["scale"]
	vp.positional_shadow_atlas_size = p["atlas"]
	RenderingServer.directional_shadow_atlas_set_size(p["dir"], true)
	if not p["shadows"]:
		for l in get_tree().root.find_children("*", "Light3D", true, false):
			l.shadow_enabled = false

func _process(_d: float) -> void:
	var now := Time.get_ticks_usec()
	if last_us != 0 and frame > warmup:
		times_us.append(now - last_us)
		samples["draw_calls"].append(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))
		samples["objects"].append(Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME))
		samples["primitives"].append(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME))
	last_us = now
	frame += 1
	if times_us.size() >= frames_target:
		_finish()

func _median(a: Array) -> float:
	if a.is_empty():
		return 0.0
	var s := a.duplicate()
	s.sort()
	return float(s[s.size() / 2])

func _rss_peak_mb() -> float:
	var f := FileAccess.open("/proc/self/status", FileAccess.READ)
	if f == null:
		return -1.0
	while not f.eof_reached():
		var line := f.get_line()
		if line.begins_with("VmHWM:"):
			return float(line.split(" ", false)[1]) / 1024.0
	return -1.0

func _finish() -> void:
	set_process(false)
	var s := times_us.duplicate()
	s.sort()
	var n := s.size()
	var avg := 0.0
	for v in s:
		avg += float(v)
	avg /= max(1, n)
	var vs := get_viewport().get_visible_rect().size
	var rep := {
		"ok": n > 0, "profile": quality, "frames": n, "warmup": warmup,
		"frame_ms": {"avg": avg / 1000.0, "p50": float(s[n / 2]) / 1000.0, "p95": float(s[int(n * 0.95)]) / 1000.0,
			"p99": float(s[min(n - 1, int(n * 0.99))]) / 1000.0, "max": float(s[n - 1]) / 1000.0},
		"fps_avg": 1000000.0 / avg if avg > 0 else 0.0,
		"draw_calls": _median(samples["draw_calls"]), "objects_in_frame": _median(samples["objects"]), "primitives": _median(samples["primitives"]),
		"video_mem_mb": Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0,
		"static_mem_mb": Performance.get_monitor(Performance.MEMORY_STATIC) / 1048576.0,
		"rss_peak_mb": _rss_peak_mb(),
		"object_count": Performance.get_monitor(Performance.OBJECT_COUNT), "node_count": Performance.get_monitor(Performance.OBJECT_NODE_COUNT),
		"renderer": RenderingServer.get_current_rendering_method(), "driver": RenderingServer.get_current_rendering_driver_name(),
		"device": RenderingServer.get_video_adapter_name(), "viewport": [vs.x, vs.y], "godot": Engine.get_version_info()["string"],
		"software_render_baseline": true,
	}
	var f := FileAccess.open(out_path, FileAccess.WRITE)
	f.store_string(JSON.stringify(rep, "  "))
	f.close()
	get_tree().quit()
