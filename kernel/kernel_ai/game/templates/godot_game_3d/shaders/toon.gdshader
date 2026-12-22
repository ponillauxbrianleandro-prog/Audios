shader_type spatial;
render_mode cull_back, specular_disabled;

// Sombreado de dibujo animado de Kernel: bandas de luz duras, sombra con relleno de cielo y luz de contorno.
// Con `vertex_color` el color sale de los vértices (mallas combinadas: un bosque entero en una sola llamada de dibujo).
uniform vec4 albedo : source_color = vec4(1.0);
uniform bool vertex_color = false;
uniform vec3 emission_color : source_color = vec3(0.0);
uniform float emission_energy = 0.0;
uniform float band_edge = 0.14;
uniform float band_soft = 0.03;
uniform float band_shadow = 0.0;
uniform float band_mid = 0.62;
uniform float band_hi_edge = 0.8;
uniform float band_hi = 1.0;
uniform vec3 rim_color : source_color = vec3(1.0, 0.95, 0.85);
uniform float rim_power = 2.8;
uniform float rim_strength = 0.2;
uniform float shadow_lift = 0.16;
uniform vec3 lift_tint : source_color = vec3(0.62, 0.72, 1.0);

varying vec3 vcol;

vec3 srgb_to_linear(vec3 c) {
	return mix(pow((c + vec3(0.055)) / 1.055, vec3(2.4)), c / 12.92, vec3(lessThan(c, vec3(0.04045))));
}

void vertex() {
	vcol = srgb_to_linear(COLOR.rgb);
}

void fragment() {
	vec3 c = albedo.rgb * (vertex_color ? vcol : vec3(1.0));
	ALBEDO = c;
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), rim_power);
	EMISSION = emission_color * emission_energy + c * lift_tint * shadow_lift + rim_color * fres * rim_strength;
	ROUGHNESS = 1.0;
	METALLIC = 0.0;
}

void light() {
	float t = dot(NORMAL, LIGHT) * ATTENUATION;
	float b1 = smoothstep(band_edge - band_soft, band_edge + band_soft, t);
	float b2 = smoothstep(band_hi_edge - band_soft, band_hi_edge + band_soft, t);
	float v = mix(band_shadow, band_mid, b1);
	v = mix(v, band_hi, b2);
	DIFFUSE_LIGHT += LIGHT_COLOR * (v / PI);
}
