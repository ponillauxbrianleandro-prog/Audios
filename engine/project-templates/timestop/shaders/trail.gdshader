shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;

// Estela de un tajo: cinta barrida por la hoja. UV.x = tiempo (0 antiguo … 1 reciente), UV.y = 0 en el borde de la punta … 1 en el interior.
// `progress` revela la estela a medida que avanza el golpe; `tail` es qué fracción queda visible detrás de la cabeza.
uniform vec3 color_core : source_color = vec3(1.0, 1.0, 1.0);
uniform vec3 color_edge : source_color = vec3(0.15, 0.95, 1.0);
uniform float energy = 3.2;
uniform float progress = 1.0;
uniform float tail = 0.85;

void fragment() {
	float u = UV.x;
	float v = UV.y;
	float age = clamp((progress - u) / tail, 0.0, 1.0);
	float alive = step(u, progress) * (1.0 - age * age);
	float across = pow(clamp(1.0 - v, 0.0, 1.0), 2.2);
	float hot = pow(clamp(1.0 - v, 0.0, 1.0), 7.0) * (1.0 - age);
	vec3 c = mix(color_edge, color_core, hot);
	ALBEDO = c * energy;
	ALPHA = clamp(alive * (across * 0.9 + hot), 0.0, 1.0);
}
