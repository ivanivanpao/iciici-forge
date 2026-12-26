shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
// 1.8 公尺高的人的剪影，用來比大小。永遠面向你，擋到模型時由 lab.gd 調淡

uniform vec3 color : source_color = vec3(0.72, 0.79, 0.87);
uniform float strength = 1.0;

float limb(vec2 p, vec2 a, vec2 b, float ra, float rb) {      // 兩端粗細不同的圓頭棒子
	vec2 ab = b - a;
	float t = clamp(dot(p - a, ab) / dot(ab, ab), 0.0, 1.0);
	return length(p - a - ab * t) - mix(ra, rb, t);
}

float join(float a, float b, float k) {                       // 接起來的地方是圓的
	float h = clamp(0.5 + 0.5 * (b - a) / k, 0.0, 1.0);
	return mix(b, a, h) - k * h * (1.0 - h);
}

void fragment() {
	vec2 p = vec2(abs(UV.x - 0.5) * 0.9, (1.0 - UV.y) * 1.8);  // 公尺，左右對稱
	float body = limb(p, vec2(0.0, 1.3), vec2(0.0, 0.98), 0.155, 0.135);
	body = join(body, limb(p, vec2(0.0, 1.38), vec2(0.13, 1.36), 0.07, 0.065), 0.04);
	body = join(body, limb(p, vec2(0.0, 1.4), vec2(0.0, 1.52), 0.055, 0.05), 0.03);
	body = join(body, limb(p, vec2(0.075, 0.92), vec2(0.085, 0.07), 0.085, 0.05), 0.03);
	body = min(body, limb(p, vec2(0.185, 1.36), vec2(0.245, 0.84), 0.055, 0.038));
	body = min(body, limb(p, vec2(0.085, 0.035), vec2(0.115, 0.035), 0.035, 0.03));
	body = min(body, length((p - vec2(0.0, 1.675)) * vec2(1.15, 1.0)) - 0.122);
	float w = max(fwidth(p.y), 1e-5);
	ALBEDO = color;
	ALPHA = (1.0 - smoothstep(-w, w, body)) * mix(0.3, 0.5, p.y / 1.8) * strength;
}
