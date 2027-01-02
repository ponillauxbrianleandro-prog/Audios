extends Node
## Sonidos sintetizados por Kernel (res://sfx): audio posicional con variación de tono, y música en dos capas según la tensión.

var _memo := {}
var _calma: AudioStreamPlayer
var _tensa: AudioStreamPlayer


func _stream(nombre: String, bucle := false) -> AudioStream:
	if not _memo.has(nombre):
		var ruta := "res://sfx/%s.wav" % nombre
		var s: AudioStreamWAV = load(ruta) if ResourceLoader.exists(ruta) else null
		if s and bucle:
			s.loop_mode = AudioStreamWAV.LOOP_FORWARD
			s.loop_end = int(s.get_length() * s.mix_rate)
		_memo[nombre] = s
	return _memo[nombre]


func _ready() -> void:
	_calma = _capa("ambiente", -8.0)
	_tensa = _capa("tension", -60.0)


func _capa(nombre: String, db: float) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	p.stream = _stream(nombre, true)
	p.volume_db = db
	add_child(p)
	if p.stream and DisplayServer.get_name() != "headless":
		p.play()
	return p


func musica(tension: float) -> void:
	_tensa.volume_db = lerpf(-60.0, -6.0, tension)
	_calma.volume_db = lerpf(-8.0, -18.0, tension)


func tocar(nombre: String, en: Vector3) -> void:
	var s := _stream(nombre)
	if s == null or DisplayServer.get_name() == "headless":
		return
	var p := AudioStreamPlayer3D.new()
	p.stream = s
	p.unit_size = 9.0
	p.max_distance = 70.0
	p.pitch_scale = randf_range(0.93, 1.07)
	add_child(p)
	p.global_position = en
	p.play()
	p.finished.connect(p.queue_free)
