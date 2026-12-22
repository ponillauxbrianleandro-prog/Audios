shader_type spatial;
render_mode unshaded, cull_front, depth_draw_opaque, shadows_disabled;

// Contorno por casco invertido: el modelo se infla a lo largo de la normal y solo se dibujan las caras traseras.
// El ancho se da en PÍXELES de pantalla (constante con la distancia).
uniform vec4 color : source_color = vec4(0.03, 0.025, 0.06, 1.0);
uniform float width_px = 2.2;

void vertex() {
	vec4 vv = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	float dist = max(-vv.z, 0.05);
	float per_px = 2.0 * dist / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);
	VERTEX += NORMAL * width_px * per_px;
}

void fragment() {
	ALBEDO = color.rgb;
}
