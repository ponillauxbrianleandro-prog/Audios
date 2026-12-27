// Sombreado de dibujo animado del motor: bandas de luz duras, sombra teñida por el ambiente, luz de contorno de dos colores
// y brillo estilizado. El color de la sombra sale de la luz AMBIENTE del entorno (se tiñe ahí, no aquí).
uniform vec4 albedo : source_color = vec4(1.0);
uniform vec3 emission_color : source_color = vec3(0.0);
uniform float emission_energy = 0.0;
uniform float band_edge = 0.12;
uniform float band_soft = 0.035;
uniform float band_shadow = 0.0;     // luz que queda en la banda oscura (0 = solo ambiente)
uniform float band_mid = 0.62;
uniform float band_hi_edge = 0.78;
uniform float band_hi = 1.0;
uniform float hi_extra = 0.08;       // refuerzo de la banda más clara
uniform vec3 rim_color_a : source_color = vec3(1.0, 0.25, 0.7);
uniform vec3 rim_dir_a = vec3(-0.6, 0.3, -0.7);
uniform vec3 rim_color_b : source_color = vec3(0.2, 0.9, 1.0);
uniform vec3 rim_dir_b = vec3(0.7, 0.3, -0.6);
uniform float rim_power = 2.6;
uniform float rim_strength = 0.6;
uniform float gloss = 0.0;           // brillo estilizado (pelo, ojos, metal)
uniform float gloss_size = 0.965;
uniform vec3 gloss_color : source_color = vec3(1.0);
uniform float flat_amount = 0.0;     // 1 = sin sombreado (ojos, brillos)
uniform float unlit = 0.0;           // 1 = ignora las luces de la escena (ventanas, neón: solo emisión)
uniform float shadow_lift = 0.0;     // relleno de cielo en las sombras (conserva el color de la pieza)
uniform vec3 lift_tint : source_color = vec3(0.62, 0.72, 1.0);
uniform float wrap = 0.0;            // luz envolvente (telas): sube la luz en las caras de canto o en contraluz

void fragment() {
	ALBEDO = albedo.rgb;
	EMISSION = emission_color * emission_energy + albedo.rgb * lift_tint * shadow_lift;
	ROUGHNESS = 1.0;
	METALLIC = 0.0;
	vec3 nw = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), rim_power);
	float ra = clamp(dot(nw, normalize(rim_dir_a)) * 0.5 + 0.5, 0.0, 1.0);
	float rb = clamp(dot(nw, normalize(rim_dir_b)) * 0.5 + 0.5, 0.0, 1.0);
	EMISSION += (rim_color_a * ra * ra + rim_color_b * rb * rb) * fres * rim_strength * (1.0 - flat_amount);
}

void light() {
	float t = ((dot(NORMAL, LIGHT) + wrap) / (1.0 + wrap)) * ATTENUATION;
	float b1 = smoothstep(band_edge - band_soft, band_edge + band_soft, t);
	float b2 = smoothstep(band_hi_edge - band_soft, band_hi_edge + band_soft, t);
	float v = mix(band_shadow, band_mid, b1);
	v = mix(v, band_hi + hi_extra, b2);
	v = mix(v, 1.0, flat_amount);
	DIFFUSE_LIGHT += LIGHT_COLOR * (v / PI) * max(ATTENUATION, flat_amount) * (1.0 - unlit);
	if (gloss > 0.0) {
		vec3 h = normalize(LIGHT + VIEW);
		float s = smoothstep(gloss_size - 0.012, gloss_size + 0.012, dot(NORMAL, h)) * step(0.0, dot(NORMAL, LIGHT)) * ATTENUATION;
		SPECULAR_LIGHT += gloss_color * s * gloss * LIGHT_COLOR / PI;
	}
}
