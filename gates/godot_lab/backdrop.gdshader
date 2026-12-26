shader_type sky;
// 給人看的檢查畫面的背景：中間亮、四周暗，淺色和深色的模型放上去都看得清楚。
// 反射另外用一個灰白的攝影棚，不然純金屬照到這個暗背景會變成黑的。

uniform vec3 middle : source_color = vec3(0.4, 0.46, 0.53);
uniform vec3 edge : source_color = vec3(0.15, 0.18, 0.22);

void sky() {
	if (AT_CUBEMAP_PASS) {
		COLOR = mix(vec3(0.16), vec3(0.75), smoothstep(-0.4, 0.9, EYEDIR.y));
	} else {
		COLOR = mix(middle, edge, smoothstep(0.05, 0.75, distance(SCREEN_UV, vec2(0.5, 0.52))));
	}
}
