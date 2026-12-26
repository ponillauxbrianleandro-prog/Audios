shader_type spatial;
render_mode cull_back, specular_disabled;

// Sombreado de dibujo animado de Kernel: bandas de luz duras, sombra con relleno de cielo y luz de contorno.
// Con `vertex_color` el color sale de los vértices (mallas combinadas: un bosque entero en una sola llamada de dibujo).
//
// Color: en el renderizador de compatibilidad ALBEDO y EMISSION se escriben en sRGB (el motor los pasa a lineal antes de iluminar
// y vuelve a sRGB al final). Los colores de paleta y de vértice ya están en sRGB, así que NO se convierten aquí: convertirlos
// dos veces los oscurecía (y había que compensarlo con una luz ambiente exagerada). Solo el relleno de sombra y el brillo,
// que son cantidades de luz, se calculan en lineal y se devuelven a sRGB.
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
uniform float sun_gain = 0.45;
uniform vec3 rim_color : source_color = vec3(1.0, 0.95, 0.85);
uniform float rim_power = 2.8;
uniform float rim_strength = 0.06;
uniform float shadow_lift = 0.05;
uniform vec3 lift_tint : source_color = vec3(0.62, 0.72, 1.0);
// Escenario (árboles, rocas, matas): si la cámara se acerca, se «puntea» y deja ver al personaje en vez de taparlo. 0 = desactivado.
uniform float near_fade_min = 0.0;     // a menos de esta distancia de la cámara (m) no se ve
uniform float near_fade_max = 0.0;     // a más de esta distancia se ve entero

varying vec3 vcol;

// Dos renderizadores, un mismo aspecto. Compatibilidad trabaja con ALBEDO/EMISSION en sRGB y los `source_color` llegan sin convertir;
// Forward+ y Mobile trabajan en lineal y convierten solos los `source_color`, pero NO los colores de vértice (esos van en sRGB).
const float SUN_LINEAR = 0.8;

vec3 to_lin(vec3 c) {
	return mix(pow((max(c, vec3(0.0)) + vec3(0.055)) / 1.055, vec3(2.4)), c / 12.92, vec3(lessThan(c, vec3(0.04045))));
}

vec3 to_srgb(vec3 c) {
	return mix(vec3(1.055) * pow(max(c, vec3(0.0)), vec3(1.0 / 2.4)) - vec3(0.055), c * 12.92, vec3(lessThan(c, vec3(0.0031308))));
}

void vertex() {
	vcol = COLOR.rgb;
}

void fragment() {
	if (near_fade_max > 0.0) {
		// Punteado (sin transparencia): descarta píxeles según una trama fija, más cuanto más cerca está la cámara.
		float fade = smoothstep(near_fade_min, near_fade_max, -VERTEX.z);
		if (fade < 0.001 || fade < fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715))))) {
			discard;
		}
	}
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), rim_power);
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	vec3 c = albedo.rgb * (vertex_color ? vcol : vec3(1.0));
	ALBEDO = c;
	vec3 glow = to_lin(emission_color) * emission_energy + to_lin(c) * to_lin(lift_tint) * shadow_lift + to_lin(rim_color) * (fres * rim_strength);
	EMISSION = to_srgb(glow);
#else
	vec3 c = albedo.rgb * (vertex_color ? to_lin(vcol) : vec3(1.0));
	ALBEDO = c;
	EMISSION = emission_color * emission_energy + c * lift_tint * shadow_lift + rim_color * (fres * rim_strength);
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
