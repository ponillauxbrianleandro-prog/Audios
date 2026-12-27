extends SceneTree
## Genera default_bus_layout.tres desde código (más robusto que escribir el .tres a mano):
##   godot --headless --path <proyecto> -s tools/build_layout.gd
func _init() -> void:
	while AudioServer.bus_count > 1:
		AudioServer.remove_bus(AudioServer.bus_count - 1)
	AudioServer.set_bus_name(0, "Master")
	var lim := AudioEffectHardLimiter.new()
	lim.ceiling_db = -1.0
	lim.pre_gain_db = 0.0
	AudioServer.add_bus_effect(0, lim)
	for n in ["Voice", "Music", "Ambient", "SFX", "UI"]:
		AudioServer.add_bus()
		var i := AudioServer.bus_count - 1
		AudioServer.set_bus_name(i, n)
		AudioServer.set_bus_send(i, "Master")
	var vi := AudioServer.get_bus_index("Voice")
	var hp := AudioEffectHighPassFilter.new()
	hp.cutoff_hz = 70.0
	AudioServer.add_bus_effect(vi, hp)
	var vc := AudioEffectCompressor.new()
	vc.threshold = -18.0
	vc.ratio = 3.0
	vc.attack_us = 5000.0
	vc.release_ms = 150.0
	AudioServer.add_bus_effect(vi, vc)
	var mi := AudioServer.get_bus_index("Music")
	var mc := AudioEffectCompressor.new()       # ducking: la música baja cuando suena la voz
	mc.threshold = -30.0
	mc.ratio = 8.0
	mc.attack_us = 20.0
	mc.release_ms = 300.0
	mc.sidechain = &"Voice"
	AudioServer.add_bus_effect(mi, mc)
	AudioServer.set_bus_volume_db(AudioServer.get_bus_index("Ambient"), -6.0)
	var err := ResourceSaver.save(AudioServer.generate_bus_layout(), "res://default_bus_layout.tres")
	print("LAYOUT_SAVED err=", err, " buses=", AudioServer.bus_count)
	quit(0 if err == OK else 1)
