shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;

// Anillo / onda de choque sobre un plano (UV 0..1): banda de radio `radius`, con estrías radiales. `fade` lo apaga.
uniform vec3 color : source_color = vec3(1.0, 0.8, 0.5);
uniform float radius = 0.7;
uniform float width = 0.09;
uniform float energy = 2.5;
uniform float fade = 1.0;
uniform float streaks = 28.0;
uniform float streak_amount = 0.35;
uniform float fill = 0.0;

void fragment() {
	vec2 p = (UV - 0.5) * 2.0;
	float r = length(p);
	float a = atan(p.y, p.x);
	float band = smoothstep(radius - width, radius, r) * (1.0 - smoothstep(radius, radius + width * 0.35, r));
	float st = 1.0 - streak_amount + streak_amount * (0.5 + 0.5 * sin(a * streaks + r * 9.0));
	float inner = smoothstep(0.0, radius, r) * fill * (1.0 - smoothstep(radius - width, radius, r));
	ALBEDO = color * energy;
	ALPHA = clamp((band * st + inner) * fade, 0.0, 1.0);
}
