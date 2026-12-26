shader_type spatial;
render_mode unshaded, depth_draw_never, cull_back;
// 給人看的檢查畫面的地板格線：離模型越遠越淡，最後融進背景。通過原點的兩條線帶一點 X、Z 的顏色，跟角落的方向標一樣。

uniform float cell = 1.0;           // 一格幾公尺
uniform vec2 center = vec2(0.0);    // 模型在哪裡（x、z）
uniform float reach = 5.0;          // 多遠就完全看不到
uniform vec3 line_color : source_color = vec3(0.7, 0.77, 0.85);
uniform vec3 x_color : source_color = vec3(1.0);
uniform vec3 z_color : source_color = vec3(1.0);

varying vec3 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

// 線固定是畫面上的幾個像素寬，遠近都一樣細
float line(float at, float width) {
	return 1.0 - smoothstep(width - 0.5, width + 0.5, abs(at) / max(fwidth(at), 1e-6));
}

void fragment() {
	vec2 p = world.xz / cell;
	vec2 near = fract(p - 0.5) - 0.5;
	vec2 wide = fwidth(p);
	vec2 cells = 1.0 - smoothstep(vec2(0.1), vec2(1.1), abs(near) / max(wide, vec2(1e-6)));
	cells *= 1.0 - smoothstep(vec2(0.15), vec2(0.5), wide);      // 遠到格子擠在一起時直接淡掉，不會閃
	float fade = pow(1.0 - smoothstep(0.1, 1.0, distance(world.xz, center) / reach), 1.4);
	float on_x = line(p.y, 0.9);
	float on_z = line(p.x, 0.9);
	ALBEDO = mix(mix(line_color, x_color, on_x), z_color, on_z);
	ALPHA = max(max(cells.x, cells.y) * 0.3, max(on_x, on_z) * 0.6) * fade;
}
