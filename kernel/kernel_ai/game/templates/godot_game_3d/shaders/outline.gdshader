shader_type spatial;
render_mode unshaded, cull_front, depth_draw_opaque, shadows_disabled;

// Contorno por casco invertido: la malla se infla a lo largo de la normal y solo se dibujan las caras traseras.
// El ancho se da en PÍXELES de pantalla (constante con la distancia).
uniform vec4 color : source_color = vec4(0.05, 0.04, 0.08, 1.0);
uniform float width_px = 2.0;
// Escenario (árboles, rocas, matas): si la cámara se acerca, se «puntea» y deja ver al personaje en vez de taparlo. 0 = desactivado.
uniform float near_fade_min = 0.0;     // a menos de esta distancia de la cámara (m) no se ve
uniform float near_fade_max = 0.0;     // a más de esta distancia se ve entero

void vertex() {
	vec4 vv = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	float dist = max(-vv.z, 0.05);
	float per_px = 2.0 * dist / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);
	VERTEX += NORMAL * width_px * per_px;
}

void fragment() {
	if (near_fade_max > 0.0) {
		// Punteado (sin transparencia): descarta píxeles según una trama fija, más cuanto más cerca está la cámara.
		float fade = smoothstep(near_fade_min, near_fade_max, -VERTEX.z);
		if (fade < 0.001 || fade < fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715))))) {
			discard;
		}
	}
	ALBEDO = color.rgb;
}
