extends CanvasLayer
## Vida, aliento, munición, objetivo, mira, diálogos y controles táctiles.

var juego: Node
var _vida: ProgressBar
var _aliento: ProgressBar
var _arma: Label
var _objetivo: Label
var _aviso: Label
var _mira: Label
var _caja: PanelContainer
var _texto: Label
var _rojo: ColorRect
var _lineas: Array = []
var _despues: Callable
var _aviso_hasta := 0.0
var _palanca := -1
var _centro := Vector2.ZERO


func _etiqueta(tam: int, padre: Node = null) -> Label:
	var l := Label.new()
	l.add_theme_font_size_override("font_size", tam)
	l.add_theme_constant_override("outline_size", 6)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	(padre if padre else self).add_child(l)
	return l


func _barra(color: Color, y: float) -> ProgressBar:
	var b := ProgressBar.new()
	b.show_percentage = false
	b.size = Vector2(260, 12)
	b.position = Vector2(24, y)
	var s := StyleBoxFlat.new()
	s.bg_color = color
	b.add_theme_stylebox_override("fill", s)
	var f := StyleBoxFlat.new()
	f.bg_color = Color(0, 0, 0, 0.5)
	b.add_theme_stylebox_override("background", f)
	add_child(b)
	return b


func _ready() -> void:
	_rojo = ColorRect.new()
	_rojo.color = Color(0.55, 0.0, 0.0, 0.0)
	_rojo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_rojo.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(_rojo)
	_vida = _barra(Color(0.75, 0.13, 0.12), 24)
	_aliento = _barra(Color(0.85, 0.75, 0.35), 42)
	_arma = _etiqueta(22)
	_arma.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT)
	_arma.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_arma.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_arma.offset_right = -24
	_arma.offset_bottom = -20
	_arma.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_objetivo = _etiqueta(20)
	_objetivo.position = Vector2(24, 62)
	_aviso = _etiqueta(24)
	_aviso.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	_aviso.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_aviso.offset_top = 110
	_mira = _etiqueta(26)
	_mira.text = "+"
	_mira.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	_mira.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_mira.grow_vertical = Control.GROW_DIRECTION_BOTH
	_caja = PanelContainer.new()
	var s := StyleBoxFlat.new()
	s.bg_color = Color(0.05, 0.04, 0.035, 0.88)
	s.set_content_margin_all(18)
	s.set_corner_radius_all(10)
	_caja.add_theme_stylebox_override("panel", s)
	_caja.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	_caja.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_caja.offset_left = 120
	_caja.offset_right = -120
	_caja.offset_bottom = -90
	_caja.visible = false
	add_child(_caja)
	_texto = _etiqueta(22, _caja)
	_texto.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	if DisplayServer.is_touchscreen_available():
		_botones()


func _botones() -> void:
	var i := 0
	for d in [["FUEGO", "disparar"], ["MIRA", "apuntar"], ["CARGA", "recargar"], ["VENDA", "curar"], ["ARMA", "arma_siguiente"], ["CORRER", "correr"]]:
		var b := Button.new()
		b.text = d[0]
		b.custom_minimum_size = Vector2(104, 74)
		b.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT)
		b.position = Vector2(get_viewport().get_visible_rect().size.x - 120 - 114 * (i % 2), get_viewport().get_visible_rect().size.y - 170 - 84 * (i / 2))
		b.modulate.a = 0.75
		var accion: String = d[1]
		b.button_down.connect(func():
			Input.action_press(accion)
			if accion == "disparar":
				juego.jugadora.disparar()
			elif accion == "recargar":
				juego.jugadora.arma().recargar()
			elif accion == "curar":
				juego.jugadora.curar()
			elif accion == "arma_siguiente":
				juego.jugadora.elegir((juego.jugadora.actual + 1) % juego.jugadora.armas.size()))
		b.button_up.connect(func(): Input.action_release(accion))
		add_child(b)
		i += 1


func _input(e: InputEvent) -> void:
	if _caja.visible and (e.is_action_pressed("ui_accept") or (e is InputEventMouseButton and e.pressed) or (e is InputEventScreenTouch and e.pressed)):
		_siguiente()
		return
	var medio := get_viewport().get_visible_rect().size.x * 0.4
	if e is InputEventScreenTouch:
		if e.pressed and e.position.x < medio:
			_palanca = e.index
			_centro = e.position
		elif e.index == _palanca:
			_palanca = -1
			juego.jugadora.tactil_mover = Vector2.ZERO
	elif e is InputEventScreenDrag and e.index == _palanca:
		juego.jugadora.tactil_mover = ((e.position - _centro) / 90.0).limit_length(1.0)


func dialogo(lineas: Array, despues: Callable) -> void:
	_lineas = lineas.duplicate()
	_despues = despues
	_caja.visible = true
	_siguiente()


func _siguiente() -> void:
	if _lineas.is_empty():
		_caja.visible = false
		if _despues.is_valid():
			_despues.call()
		return
	var l: Dictionary = _lineas.pop_front()
	_texto.text = "%s: %s\n(clic o toque para seguir)" % [l["quien"], l["dice"]]


func limpiar() -> void:
	_caja.visible = false
	_lineas = []
	_rojo.color.a = 0.0


func capitulo(d: Dictionary) -> void:
	_objetivo.text = "%s · %s" % [d["titulo"], d["objetivo"]]
	aviso(d["titulo"], 5.0)


func aviso(texto: String, segundos := 3.0) -> void:
	_aviso.text = texto
	_aviso_hasta = juego.tiempo + segundos


func golpe(_desde: Vector3) -> void:
	_rojo.color.a = 0.45


func final_(texto: String) -> void:
	_caja.visible = true
	_texto.text = texto
	_lineas = []
	_despues = Callable()


func _process(delta: float) -> void:
	var j: Node = juego.jugadora
	_vida.value = j.vida
	_aliento.value = j.aliento
	var a: Node = j.arma()
	_arma.text = "%s  %s\n%d / %d   ·   vendas %d   ·   chatarra %d" % [a.datos["nombre"], "★".repeat(a.nivel), a.en_cargador, a.reserva, j.vendas, j.chatarra]
	_rojo.color.a = maxf(0.18 if j.vida < 30 else 0.0, _rojo.color.a - delta * 0.9)
	_mira.visible = not _caja.visible
	_aviso.visible = juego.tiempo < _aviso_hasta
