shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;

// Terreno: pasto, hojarasca, arena y roca mezclados por altura, pendiente y manchas; dos escalas para que no se note la repetición.
uniform sampler2D pasto_c : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D pasto_n : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D bosque_c : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D bosque_n : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D arena_c : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D arena_n : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D roca_c : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D roca_n : hint_normal, filter_linear_mipmap, repeat_enable;
uniform float water_y = 0.0;

varying vec3 wpos;
varying vec3 wnor;

float h21(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float vn(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h21(i), h21(i + vec2(1.0, 0.0)), f.x), mix(h21(i + vec2(0.0, 1.0)), h21(i + vec2(1.0, 1.0)), f.x), f.y);
}

// Dos funciones: Godot no admite pasar a una misma función muestreadores con filtros o pistas distintas.
vec3 doble(sampler2D t, vec2 uv, float k) {
	return mix(texture(t, uv).rgb, texture(t, uv * -0.23 + vec2(0.37, 0.61)).rgb, k);
}

vec3 doble_n(sampler2D t, vec2 uv, float k) {
	return mix(texture(t, uv).rgb, texture(t, uv * -0.23 + vec2(0.37, 0.61)).rgb, k);
}

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnor = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	TANGENT = normalize(cross(vec3(0.0, 0.0, 1.0), NORMAL));
	BINORMAL = normalize(cross(TANGENT, NORMAL));
}

void fragment() {
	vec2 uv = wpos.xz * 0.42;
	float grande = vn(wpos.xz * 0.065) * 0.65 + vn(wpos.xz * 0.23 + 4.0) * 0.35;
	float lejos = 0.25 + 0.35 * vn(wpos.xz * 0.5);
	float w_roca = smoothstep(0.17, 0.36, 1.0 - wnor.y + 0.07 * (vn(wpos.xz * 0.9) - 0.5));
	float w_arena = 1.0 - smoothstep(0.55, 1.35, wpos.y - water_y + 0.45 * (vn(wpos.xz * 0.35) - 0.5));
	float w_bosque = smoothstep(0.52, 0.72, grande);
	vec3 c = doble(pasto_c, uv, lejos) * mix(vec3(0.48, 0.70, 0.34), vec3(0.74, 0.86, 0.44), vn(wpos.xz * 0.11 + 9.0));
	vec3 n = doble_n(pasto_n, uv, lejos);
	c = mix(c, doble(bosque_c, uv * 0.8, lejos), w_bosque);
	n = mix(n, doble_n(bosque_n, uv * 0.8, lejos), w_bosque);
	c = mix(c, doble(roca_c, uv * 0.55, lejos), w_roca);
	n = mix(n, doble_n(roca_n, uv * 0.55, lejos), w_roca);
	c = mix(c, doble(arena_c, uv * 0.9, lejos), w_arena);
	n = mix(n, doble_n(arena_n, uv * 0.9, lejos), w_arena);
	c *= mix(0.82, 1.1, vn(wpos.xz * 0.031 + 2.0));
	float mojado = 1.0 - smoothstep(0.02, 0.35, wpos.y - water_y);
	ALBEDO = c * mix(1.0, 0.55, mojado);
	NORMAL_MAP = n;
	NORMAL_MAP_DEPTH = 1.1;
	ROUGHNESS = mix(0.93, 0.3, mojado);
	SPECULAR = 0.3;
}
