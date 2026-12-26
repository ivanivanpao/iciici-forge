shader_type spatial;
render_mode cull_back, diffuse_lambert, specular_disabled;
// 給人看的兩種畫面的地面：會接住影子，離模型越遠越淡，融進後面的背景，看不到一條硬邊

uniform vec3 color : source_color = vec3(0.4);
uniform vec2 center = vec2(0.0);
uniform float reach = 10.0;

varying vec3 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	ALBEDO = color;
	ALPHA = 1.0 - smoothstep(0.25, 1.0, distance(world.xz, center) / reach);
}
