shader_type spatial;
render_mode cull_disabled, depth_prepass_alpha, diffuse_burley, specular_schlick_ggx;

// Hojas, matas y pasto: recorte por alfa, viento en ráfagas, se apartan al paso del personaje y dejan pasar la luz.
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform bool use_normal = false;
uniform float alpha_cut = 0.35;
uniform float viento = 0.12;
uniform float altura = 1.0;
uniform float rugosidad = 0.75;
uniform float traslucidez = 0.35;
uniform vec3 tinte : source_color = vec3(1.0);
global uniform vec3 pisada;

varying float azar;

float ruido(vec2 p) {
	return sin(p.x * 1.7 + sin(p.y * 1.3)) * sin(p.y * 2.1 + sin(p.x * 0.9));
}

void vertex() {
	vec3 origen = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	azar = fract(sin(dot(origen.xz, vec2(12.9898, 78.233))) * 43758.5453);
	float k = clamp(VERTEX.y / max(altura, 0.01), 0.0, 1.0);
	float rafaga = ruido(w.xz * 0.11 + vec2(TIME * 0.45, TIME * 0.21));
	float temblor = sin(TIME * 2.6 + w.x * 2.3 + w.z * 1.9 + w.y * 1.4);
	vec3 empuje = vec3(0.8, 0.0, 0.45) * (rafaga * viento + temblor * viento * 0.22) * k * k;
	vec2 lejos = w.xz - pisada.xz;
	float d = length(lejos);
	if (altura < 1.5 && d < 0.9 && abs(w.y - pisada.y) < 1.5) {
		float a = (1.0 - d / 0.9) * k;
		empuje += vec3(lejos.x / (d + 0.001), -0.35, lejos.y / (d + 0.001)) * a * 0.45;
	}
	VERTEX += (inverse(MODEL_MATRIX) * vec4(empuje, 0.0)).xyz;
}

void fragment() {
	vec4 t = texture(albedo_tex, UV);
	if (t.a < alpha_cut) {
		discard;
	}
	vec3 c = t.rgb * tinte * mix(0.82, 1.18, azar);
	c = mix(c, c * vec3(1.14, 1.06, 0.72), smoothstep(0.6, 1.0, azar) * 0.5);
	ALBEDO = c;
	if (use_normal) {
		NORMAL_MAP = texture(normal_tex, UV).rgb;
	}
	ROUGHNESS = rugosidad;
	SPECULAR = 0.3;
	BACKLIGHT = c * traslucidez;
}
