extends Node
## Sonido: efectos con varias voces a la vez, música en bucle y buses «Music»/«SFX» con el volumen de los ajustes.

const NAMES := ["jump", "coin", "gem", "hurt", "stomp", "win", "lose", "click", "spring"]
var streams: Dictionary = {}
var music: AudioStreamPlayer
var pool: Array[AudioStreamPlayer] = []


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	for bus in ["Music", "SFX"]:
		if AudioServer.get_bus_index(bus) == -1:
			AudioServer.add_bus()
			AudioServer.set_bus_name(AudioServer.bus_count - 1, bus)
	for n in NAMES:
		var p := "res://audio/%s.wav" % n
		if ResourceLoader.exists(p):
			streams[n] = load(p)
	if ResourceLoader.exists("res://audio/music.wav"):
		var m: AudioStreamWAV = load("res://audio/music.wav")
		m.loop_mode = AudioStreamWAV.LOOP_FORWARD
		m.loop_begin = 0
		m.loop_end = int(round(m.get_length() * m.mix_rate))      # en muestras (vale también si Godot comprimió el audio)
		music = AudioStreamPlayer.new()
		music.stream = m
		music.bus = "Music"
		music.volume_db = -4.0
		add_child(music)
	for i in 10:
		var p2 := AudioStreamPlayer.new()
		p2.bus = "SFX"
		add_child(p2)
		pool.append(p2)
	Game.settings_changed.connect(apply_volumes)
	apply_volumes()


func apply_volumes() -> void:
	var s: Dictionary = Game.save["settings"]
	AudioServer.set_bus_volume_db(AudioServer.get_bus_index("Music"), linear_to_db(maxf(0.0001, float(s.get("music", 0.7)))))
	AudioServer.set_bus_volume_db(AudioServer.get_bus_index("SFX"), linear_to_db(maxf(0.0001, float(s.get("sfx", 0.9)))))


func play(name: String, pitch: float = 1.0) -> void:
	if not streams.has(name):
		return
	for p in pool:
		if not p.playing:
			p.stream = streams[name]
			p.pitch_scale = pitch
			p.play()
			return


func play_music() -> void:
	if music != null and not music.playing and not Game.has_arg("selftest"):
		music.play()


func stop_music() -> void:
	if music != null:
		music.stop()
