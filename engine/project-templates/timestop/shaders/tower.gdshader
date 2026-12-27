shader_type spatial;
render_mode cull_back, specular_disabled;

// Torres del horizonte: silueta oscura con ventanas encendidas al azar (rejilla en coordenadas de mundo).
uniform vec3 base_color : source_color = vec3(0.045, 0.05, 0.11);
uniform vec3 warm : source_color = vec3(1.0, 0.72, 0.4);
uniform vec3 cool : source_color = vec3(0.55, 0.85, 1.0);
uniform float lit_ratio = 0.22;
uniform float energy = 2.2;
uniform vec2 cell = vec2(1.5, 2.1);

varying vec3 wpos;
varying vec3 wnrm;

float hash(vec2 p) {
	p = fract(p * vec2(443.897, 441.423));
	p += dot(p, p.yx + 19.19);
	return fract((p.x + p.y) * p.x);
}

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec2 g = abs(wnrm.z) > 0.5 ? vec2(wpos.x, wpos.y) : vec2(wpos.z, wpos.y);
	vec2 c = g / cell;
	vec2 id = floor(c);
	vec2 f = fract(c);
	float win = step(0.18, f.x) * step(f.x, 0.78) * step(0.2, f.y) * step(f.y, 0.72);
	float h = hash(id);
	float on = win * step(1.0 - lit_ratio, h) * step(wpos.y, 120.0);
	vec3 wc = mix(warm, cool, step(0.6, hash(id + 7.0)));
	ALBEDO = base_color;
	ROUGHNESS = 1.0;
	EMISSION = wc * on * energy;
}
