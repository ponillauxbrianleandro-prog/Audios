shader_type canvas_item;

// Posproceso de pantalla completa: aberración cromática radial, viñeta, grano de película, tinte y los dos controles del
// «tiempo detenido» (desaturación y fogonazo blanco). Se aplica sobre la imagen 3D ya con mapeo de tonos.
uniform sampler2D screen_tex : hint_screen_texture, filter_linear_mipmap;
uniform float vignette = 0.42;
uniform float ca = 0.0016;
uniform float grain = 0.022;
uniform float desat = 0.0;
uniform float flash = 0.0;
uniform float fade = 0.0;          // 0 = imagen, 1 = negro
uniform vec3 tint = vec3(1.0, 1.0, 1.0);
uniform float seed = 0.0;
uniform float contrast = 1.06;

float hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

void fragment() {
	vec2 uv = SCREEN_UV;
	vec2 d = uv - 0.5;
	float r2 = dot(d, d);
	vec2 off = d * ca * (0.4 + r2 * 5.0);
	vec3 col;
	col.r = textureLod(screen_tex, uv + off, 0.0).r;
	col.g = textureLod(screen_tex, uv, 0.0).g;
	col.b = textureLod(screen_tex, uv - off, 0.0).b;
	float l = dot(col, vec3(0.299, 0.587, 0.114));
	col = mix(col, vec3(l), desat);
	col = (col - 0.5) * contrast + 0.5;
	col *= tint;
	col *= 1.0 - vignette * smoothstep(0.10, 0.62, r2 * 1.6);
	col += (hash(uv * vec2(1920.0, 1080.0) + seed) - 0.5) * grain;
	col = mix(col, vec3(1.0), flash);
	col = mix(col, vec3(0.0), fade);
	COLOR = vec4(max(col, vec3(0.0)), 1.0);
}
