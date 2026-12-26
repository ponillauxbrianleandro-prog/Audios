shader_type spatial;
render_mode cull_back, specular_disabled;

// Terreno de la isla. Modo 3D: el color sale de los vértices (hierba, arena, roca, nieve de la paleta).
// Modo híbrido (`use_tex`): se pinta con las texturas que Kernel pintó con la cápsula; el color del vértice solo aporta brillo y tinte de zona,
// y su alfa dice cuánta roca hay (pendiente).
// Color: ALBEDO/EMISSION van en sRGB en el renderizador de compatibilidad (ver toon.gdshader); los colores de vértice y las
// texturas ya son sRGB, no se convierten.
uniform bool use_tex = false;
uniform sampler2D tex_grass : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D tex_rock : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D tex_sand : source_color, filter_linear_mipmap, repeat_enable;
uniform float tex_scale = 0.2;
uniform float water_y = 0.0;
uniform vec3 foam_color : source_color = vec3(1.0, 1.0, 1.0);
// El terreno se sombrea con transiciones anchas (el suelo plano recibe t≈0,74 del sol: con un corte duro justo ahí, el borde sale aserrado).
uniform float band_edge = 0.14;
uniform float band_soft = 0.2;
uniform float band_shadow = 0.0;
uniform float band_mid = 0.62;
uniform float band_hi_edge = 0.95;
uniform float band_hi = 1.0;
uniform float sun_gain = 0.45;
uniform float shadow_lift = 0.06;
uniform vec3 lift_tint : source_color = vec3(0.62, 0.72, 1.0);

varying vec3 vcol;
varying float vmask;
varying vec3 wpos;

// Compatibilidad: ALBEDO/EMISSION en sRGB y `source_color` sin convertir. Forward+ y Mobile: lineal; convierten solos los `source_color` (uniformes y texturas)
// pero no los colores de vértice (van en sRGB). Ver toon.gdshader.
const float SUN_LINEAR = 0.8;

vec3 to_lin(vec3 c) {
	return mix(pow((max(c, vec3(0.0)) + vec3(0.055)) / 1.055, vec3(2.4)), c / 12.92, vec3(lessThan(c, vec3(0.04045))));
}

vec3 to_srgb(vec3 c) {
	return mix(vec3(1.055) * pow(max(c, vec3(0.0)), vec3(1.0 / 2.4)) - vec3(0.055), c * 12.92, vec3(lessThan(c, vec3(0.0031308))));
}

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash12(i), hash12(i + vec2(1.0, 0.0)), f.x), mix(hash12(i + vec2(0.0, 1.0)), hash12(i + vec2(1.0, 1.0)), f.x), f.y);
}

void vertex() {
	vcol = COLOR.rgb;
	vmask = COLOR.a;
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	vec3 vc = vcol;
#else
	vec3 vc = to_lin(vcol);
#endif
	vec3 c = vc;
	if (use_tex) {
		vec2 uv = wpos.xz * tex_scale;
		vec3 g = texture(tex_grass, uv).rgb;
		vec3 r = texture(tex_rock, uv * 0.85 + vec2(0.37, 0.11)).rgb;
		vec3 s = texture(tex_sand, uv * 0.9 + vec2(0.21, 0.53)).rgb;
		float sand = 1.0 - smoothstep(0.75, 1.5, wpos.y);
		vec3 base = mix(g, s, sand);
		c = mix(base, r, smoothstep(0.35, 0.65, vmask)) * vc;
	} else {
		// manchas de pincel: dos escalas de ruido suave que rompen el color liso de los vértices
		float n = vnoise(wpos.xz * 0.28) * 0.6 + vnoise(wpos.xz * 1.1 + 7.3) * 0.4;
		c *= mix(0.86, 1.12, n);
	}

	// espuma donde el terreno toca el agua (se mueve con el tiempo)
	float foam = smoothstep(0.34, 0.0, abs(wpos.y - water_y - 0.12 - 0.1 * sin(TIME * 1.4 + wpos.x * 0.45 + wpos.z * 0.35)));
	c = mix(c, foam_color, foam * 0.85);
	ALBEDO = c;
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	EMISSION = to_srgb(to_lin(c) * to_lin(lift_tint) * shadow_lift);
#else
	EMISSION = c * lift_tint * shadow_lift;
#endif
	ROUGHNESS = 1.0;
	METALLIC = 0.0;
}

void light() {
	float t = dot(NORMAL, LIGHT) * ATTENUATION;
	float b1 = smoothstep(band_edge - band_soft, band_edge + band_soft, t);
	float b2 = smoothstep(band_hi_edge - band_soft, band_hi_edge + band_soft, t);
	float v = mix(band_shadow, band_mid, b1);
	v = mix(v, band_hi, b2);
	if (LIGHT_IS_DIRECTIONAL) {
		// El sol (con sombras) se dibuja en una pasada aparte que el renderizador de compatibilidad suma DESPUÉS de pasar a sRGB:
		// lo que aporta es una fracción del color tal como se ve en pantalla. `pow(.., 2.2)` hace que la banda sume `sun_gain * v`
		// veces el color de paleta (sombra = ambiente solo, banda media ≈ paleta, banda alta un poco más clara) sin importar el color.
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
		DIFFUSE_LIGHT += pow(vec3(sun_gain * v), vec3(2.2)) * (LIGHT_COLOR / PI);
#else
		// Forward+ y Mobile iluminan en lineal y suman el sol en la misma pasada: la banda aporta `SUN_LINEAR * v` veces el color de la luz
		// (sombra = solo ambiente ≈ 0,5 lineal; banda media ≈ paleta; banda alta un poco más clara). Calibrado con `--probe` en ambos renderizadores.
		DIFFUSE_LIGHT += vec3(SUN_LINEAR * v) * (LIGHT_COLOR / PI);
#endif
	} else {
		DIFFUSE_LIGHT += LIGHT_COLOR * (v / PI);        // luces puntuales (la baliza): pasada base, se suman en lineal
	}
}
