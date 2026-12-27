shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_opaque, shadows_disabled, fog_disabled;

// Agua opaca de dibujo animado: más oscura donde se mira de frente, más clara de canto, con destellos suaves que se desvanecen con la distancia.
// La niebla del cielo se mezcla a mano (así el horizonte del mar se funde con el cielo sin depender del modo de render).
uniform vec4 shallow : source_color = vec4(0.3, 0.7, 0.8, 1.0);
uniform vec4 deep : source_color = vec4(0.05, 0.2, 0.4, 1.0);
uniform vec3 fog_color : source_color = vec3(0.8, 0.85, 0.9);
uniform float fog_density = 0.0026;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float f = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 2.0);
	vec2 p = wpos.xz + 2.2 * sin(wpos.zx * 0.13 + TIME * 0.08);       // deformación suave: sin esto las olas forman una cuadrícula visible de lejos
	float w = sin(p.x * 0.9 + TIME * 0.9) * sin(p.y * 0.8 - TIME * 0.7) + sin((p.x + p.y) * 0.45 + TIME * 0.5) + 0.6 * sin(p.x * 0.31 - p.y * 0.27 + TIME * 0.35);
	float dist = length(VERTEX);
	float near = clamp(1.0 - dist / 70.0, 0.0, 1.0);
	float sparkle = smoothstep(1.7, 2.1, w) * near;
	vec3 col = mix(deep.rgb, shallow.rgb, clamp(f * 0.8 + 0.14 * (0.5 + 0.5 * w) * (0.3 + 0.7 * near), 0.0, 1.0));
	col += vec3(sparkle * 0.22);
	float fog = 1.0 - exp(-fog_density * dist);
	ALBEDO = mix(col, fog_color, fog);
	ROUGHNESS = 1.0;
	METALLIC = 0.0;
}
