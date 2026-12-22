shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;

// Haz de luz (baliza y cristales): cilindro aditivo, brillante al centro y suave en los bordes, que se apaga hacia arriba.
uniform vec4 color : source_color = vec4(1.0, 0.85, 0.4, 1.0);
uniform float energy = 1.4;
uniform float fade = 1.0;

void fragment() {
	float f = pow(clamp(dot(NORMAL, VIEW), 0.0, 1.0), 1.6);
	float h = 1.0 - UV.y;
	ALBEDO = color.rgb * energy;
	ALPHA = clamp(f * (1.0 - h * h * 0.85) * fade, 0.0, 1.0);
}
