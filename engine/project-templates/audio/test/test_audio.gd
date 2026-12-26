extends GdUnitTestSuite
## Contrato del trazado de audio: buses, envíos, limitador maestro, sidechain de la música y API de volumen.

func test_buses_exist_in_order() -> void:
	var expected := ["Master", "Voice", "Music", "Ambient", "SFX", "UI"]
	for i in expected.size():
		assert_str(AudioServer.get_bus_name(i)).is_equal(expected[i])

func test_all_buses_route_to_master() -> void:
	for n in ["Voice", "Music", "Ambient", "SFX", "UI"]:
		assert_str(str(AudioServer.get_bus_send(AudioServer.get_bus_index(n)))).is_equal("Master")

func test_master_has_hard_limiter_at_minus_one_db() -> void:
	var e := AudioServer.get_bus_effect(0, 0)
	assert_bool(e is AudioEffectHardLimiter).is_true()
	assert_float((e as AudioEffectHardLimiter).ceiling_db).is_less_equal(-1.0)

func test_music_ducks_from_voice_via_sidechain() -> void:
	var c := AudioServer.get_bus_effect(AudioServer.get_bus_index("Music"), 0)
	assert_bool(c is AudioEffectCompressor).is_true()
	assert_str(str((c as AudioEffectCompressor).sidechain)).is_equal("Voice")

func test_volume_api_is_linear() -> void:
	Audio.set_bus_linear(&"SFX", 0.5)
	assert_float(AudioServer.get_bus_volume_db(AudioServer.get_bus_index("SFX"))).is_equal_approx(-6.02, 0.05)
	assert_float(Audio.get_bus_linear(&"SFX")).is_equal_approx(0.5, 0.001)
	Audio.set_bus_linear(&"SFX", 1.0)
