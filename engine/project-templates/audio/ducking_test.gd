extends Node
## Escena de prueba grabada con Movie Maker: música (pad de 220 Hz) + voz sintética (2 s a 5 s) + moneda (6 s).
## Argumentos de usuario: --duck=0|1 (0 desactiva el compresor con sidechain de Music)  --dir=ABS (carpeta con pad.wav, voice.wav, coin.wav)
var frames := 0
var fps := 30.0
var pad: AudioStream
var voice: AudioStream
var coin: AudioStream
var args := {}

func _load_wav(path: String) -> AudioStreamWAV:
	var f := FileAccess.open(path, FileAccess.READ)
	var b := f.get_buffer(f.get_length())
	# WAV PCM16 mono simple: cabecera de 44 bytes
	var w := AudioStreamWAV.new()
	w.format = AudioStreamWAV.FORMAT_16_BITS
	w.mix_rate = b.decode_u32(24)
	w.stereo = b.decode_u16(22) == 2
	w.data = b.slice(44)
	return w

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--") and a.contains("="):
			var kv := a.substr(2).split("=", true, 1)
			args[kv[0]] = kv[1]
	var d: String = args.get("dir", "res://assets")
	pad = _load_wav(d + "/pad.wav")
	(pad as AudioStreamWAV).loop_mode = AudioStreamWAV.LOOP_FORWARD
	(pad as AudioStreamWAV).loop_end = (pad as AudioStreamWAV).data.size() / 2
	voice = _load_wav(d + "/voice.wav")
	coin = _load_wav(d + "/coin.wav")
	if args.get("duck", "1") == "0":
		var mi := AudioServer.get_bus_index("Music")
		AudioServer.set_bus_effect_enabled(mi, 0, false)
	Audio.play_music(pad, 0.0)

func _process(_delta: float) -> void:
	frames += 1
	var t := frames / fps
	if frames == int(2.0 * fps):
		Audio.play_voice(voice)
	if frames == int(6.0 * fps):
		Audio.play_oneshot(coin, &"SFX")
