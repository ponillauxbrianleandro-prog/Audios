shader_type spatial;
render_mode blend_mix, depth_draw_always, cull_back, diffuse_burley, specular_schlick_ggx;

uniform sampler2D olas : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D profundidad : hint_depth_texture, filter_linear_mipmap;
uniform vec3 orilla : source_color = vec3(0.16, 0.36, 0.34);
uniform vec3 hondo : source_color = vec3(0.012, 0.075, 0.11);

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	VERTEX.y += 0.045 * sin(wpos.x * 0.7 + TIME * 1.1) + 0.035 * sin(wpos.z * 0.9 - TIME * 0.8);
}

void fragment() {
	float d = texture(profundidad, SCREEN_UV).r;
	vec4 v = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, d, 1.0);
	float hondura = max(0.0, VERTEX.z - v.z / v.w);
	float k = 1.0 - exp(-hondura * 0.55);
	vec2 uv = wpos.xz;
	vec3 n = texture(olas, uv * 0.085 + TIME * vec2(0.014, 0.009)).rgb + texture(olas, uv * 0.23 - TIME * vec2(0.021, 0.017)).rgb - 0.5;
	float espuma = (1.0 - smoothstep(0.02, 0.45, hondura)) * smoothstep(0.35, 0.75, texture(olas, uv * 0.6 + TIME * 0.05).r);
	ALBEDO = mix(mix(orilla, hondo, k), vec3(0.9), espuma);
	ALPHA = clamp(0.35 + k * 0.65 + espuma, 0.0, 1.0);
	NORMAL_MAP = n;
	NORMAL_MAP_DEPTH = 0.55;
	ROUGHNESS = mix(0.06, 0.6, espuma);
	METALLIC = 0.0;
	SPECULAR = 0.6;
}
