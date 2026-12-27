extends GdUnitTestSuite
# Suite de humo del motor: estructura de escena, movimiento y (con pantalla virtual) píxeles reales.

func test_scene_has_expected_nodes() -> void:
	var runner := scene_runner("res://main.tscn")
	await runner.simulate_frames(2)
	var root: Node = runner.scene()
	assert_object(root.find_child("Cube", false, false)).is_instanceof(MeshInstance3D)
	assert_object(root.find_child("Sun", false, false)).is_instanceof(DirectionalLight3D)
	var cam := root.find_child("Camera", false, false) as Camera3D
	assert_object(cam).is_not_null()
	assert_bool(cam.current).is_true()

func test_cube_rotates_over_time() -> void:
	var runner := scene_runner("res://main.tscn")
	var cube := runner.scene().find_child("Cube", false, false) as Node3D
	var before := cube.rotation.y
	await runner.simulate_frames(10)
	assert_float(cube.rotation.y).is_not_equal(before)

func test_rendered_frame_is_not_blank(_do_skip := DisplayServer.get_name() == "headless", _skip_reason := "Necesita render (usar --render)") -> void:
	var runner := scene_runner("res://main.tscn")
	await runner.simulate_frames(4)
	await get_tree().process_frame
	var img := runner.scene().get_viewport().get_texture().get_image()
	assert_bool(img != null and not img.is_empty()).is_true()
	var colors := {}
	for x in range(0, img.get_width(), 16):
		for y in range(0, img.get_height(), 16):
			colors[img.get_pixel(x, y).to_html()] = true
	assert_int(colors.size()).is_greater(2)
