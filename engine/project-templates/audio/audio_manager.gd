extends Node
## Gestor de audio del motor: buses Master / Voice / Music / Ambient / SFX / UI (ver default_bus_layout.tres).
## La música baja sola cuando habla la voz (compresor con sidechain desde el bus Voice).
const BUSES := [&"Voice", &"Music", &"Ambient", &"SFX", &"UI"]
var _music: AudioStreamPlayer

func _ready() -> void:
	_music = AudioStreamPlayer.new()
	_music.bus = &"Music"
	add_child(_music)

func play_oneshot(stream: AudioStream, bus: StringName = &"SFX", volume_db: float = 0.0) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	p.stream = stream
	p.bus = bus
	p.volume_db = volume_db
	add_child(p)
	p.finished.connect(p.queue_free)
	p.play()
	return p

func play_voice(stream: AudioStream) -> AudioStreamPlayer:
	return play_oneshot(stream, &"Voice")

func play_music(stream: AudioStream, fade_s: float = 1.0) -> void:
	if _music.playing and fade_s > 0.0:
		var old := _music
		var tw := create_tween()
		tw.tween_property(old, "volume_db", -60.0, fade_s)
		tw.tween_callback(old.queue_free)
		_music = AudioStreamPlayer.new()
		_music.bus = &"Music"
		add_child(_music)
	_music.stream = stream
	_music.volume_db = 0.0
	_music.play()

func set_bus_linear(bus: StringName, linear: float) -> void:
	AudioServer.set_bus_volume_db(AudioServer.get_bus_index(bus), linear_to_db(maxf(linear, 0.0001)))

func get_bus_linear(bus: StringName) -> float:
	return db_to_linear(AudioServer.get_bus_volume_db(AudioServer.get_bus_index(bus)))
