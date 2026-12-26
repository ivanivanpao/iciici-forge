extends CanvasLayer
## 檢視器給人看時的操作介面：左上角切換畫面，右上角尺寸，左下角操作說明，右下角方向標。
## 顏色、切角跟工具的介面同一套（docs/ui-design.md）。審查用的截圖不會有這些。

const PANEL := Color("161b23e0")
const LINE := Color("414d5d")
const TEXT := Color("edf2f5")
const MUTED := Color("a5b0bd")
const ACCENT := Color("37d296")
const ON_ACCENT := Color("04170f")
const AXIS := [Color("f0938a"), Color("8fd98a"), Color("7db4f5")]      # X、Y、Z
const FONTS := ["Microsoft JhengHei UI", "Microsoft JhengHei", "Noto Sans TC", "Noto Sans CJK TC"]
const EDGE := 16.0                 # 離視窗邊緣
const DISC := 40.0                 # 方向標的半徑

var lab: Node3D
var font: Font
var tabs: Array[Button] = []
var info := GridContainer.new()
var info_box := PanelContainer.new()
var hints := HFlowContainer.new()
var marks := Control.new()         # 方向標，和貼著模型走的字

func setup(owner_: Node3D) -> void:
	lab = owner_
	var system := SystemFont.new()
	system.font_names = PackedStringArray(FONTS)
	font = FontVariation.new()                                   # 深色底上的細字會更細，加粗一點點
	font.base_font = system
	font.variation_embolden = 0.35
	if ResourceLoader.exists("res://ui.woff2"):                  # 英文和數字用工具的字型，沒有的字用系統的
		var own := FontVariation.new()
		own.base_font = load("res://ui.woff2")
		own.variation_opentype = {TextServerManager.get_primary_interface().name_to_tag("wght"): 500}
		own.fallbacks = [font]
		font = own
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.theme = Theme.new()
	root.theme.default_font = font
	root.theme.default_font_size = 15
	add_child(root)
	marks.set_anchors_preset(Control.PRESET_FULL_RECT)
	marks.mouse_filter = Control.MOUSE_FILTER_IGNORE
	marks.draw.connect(_draw_marks)
	root.add_child(marks)
	_build_tabs(root)
	info_box.add_theme_stylebox_override("panel", box(PANEL, 12, 8))
	info_box.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT, Control.PRESET_MODE_MINSIZE, int(EDGE))
	info_box.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	info_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	info.columns = 2
	info.add_theme_constant_override("h_separation", 14)
	info.add_theme_constant_override("v_separation", 2)
	info_box.add_child(info)
	root.add_child(info_box)
	hints.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE, Control.PRESET_MODE_MINSIZE, int(EDGE))
	hints.grow_vertical = Control.GROW_DIRECTION_BEGIN
	hints.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hints.add_theme_constant_override("h_separation", 8)
	hints.add_theme_constant_override("v_separation", 8)
	root.add_child(hints)

## 切掉右上和左下角的底色，跟工具的卡片一樣
func box(color: Color, side := 10, top := 4, cut := 8, border := Color.TRANSPARENT) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = color
	s.corner_radius_top_right = cut
	s.corner_radius_bottom_left = cut
	s.corner_detail = 1
	s.content_margin_left = side
	s.content_margin_right = side
	s.content_margin_top = top
	s.content_margin_bottom = top
	if border.a > 0.0:
		s.border_color = border
		s.set_border_width_all(1)
	return s

func label(text: String, color := TEXT, size := 15) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_color_override("font_color", color)
	l.add_theme_font_size_override("font_size", size)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l

## 畫成鍵盤按鍵的樣子
func keycap(text: String) -> PanelContainer:
	var p := PanelContainer.new()
	var s := box(Color("323c4a"), 7, 1, 0)
	s.set_corner_radius_all(3)
	s.corner_detail = 4
	s.border_color = Color("0a0d12")
	s.border_width_bottom = 2
	p.add_theme_stylebox_override("panel", s)
	p.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_child(label(text, TEXT, 13))
	return p

func button(text: String, pressed: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE                            # 不搶鍵盤：Tab、數字鍵照樣是檢視器在用
	b.pressed.connect(pressed)
	return b

## 按鈕亮起來（現在選的這一個）或平常的樣子
func light(b: Button, on: bool) -> void:
	var normal := box(ACCENT if on else Color.TRANSPARENT, 14, 4, 7)
	b.add_theme_stylebox_override("normal", normal)
	b.add_theme_stylebox_override("hover", normal if on else box(Color("323c4a"), 14, 4, 7))
	b.add_theme_stylebox_override("pressed", normal if on else box(Color("28303c"), 14, 4, 7))
	for state in ["font_color", "font_hover_color", "font_pressed_color"]:
		b.add_theme_color_override(state, ON_ACCENT if on else MUTED if state == "font_color" else TEXT)

func _build_tabs(root: Control) -> void:
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", box(PANEL, 5, 5, 10))
	p.position = Vector2(EDGE, EDGE)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 4)
	for on in [true, false]:
		tabs.append(button(lab._t("展示畫面") if on else lab._t("檢查畫面"), lab._show.bind(on)))
		row.add_child(tabs[-1])
	var gap := MarginContainer.new()
	gap.add_theme_constant_override("margin_left", 4)
	gap.add_theme_constant_override("margin_right", 5)
	gap.add_child(keycap("Tab"))
	row.add_child(gap)
	p.add_child(row)
	root.add_child(p)

## 換畫面、調亮度之後，把字換成現在的樣子
func refresh() -> void:
	var display: bool = lab.show_stage.visible
	light(tabs[0], display)
	light(tabs[1], not display)
	info_box.visible = not display
	_clear(info)
	var size: Vector3 = lab._aabb().size
	var small := size[size.max_axis_index()] < 0.995             # 小東西全部用公分，其他全部用公尺，才好比
	for row in [[lab._t("寬度"), length_text(size.x, small)], [lab._t("高度"), length_text(size.y, small)], [lab._t("深度"), length_text(size.z, small)], [lab._t("地板一格"), length_text(lab.look_cell, small)]]:
		info.add_child(label(row[0], MUTED, 14))
		var value := label(row[1], TEXT, 14)
		value.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		value.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		info.add_child(value)
	_clear(hints)
	hints.offset_right = -EDGE if display else -(DISC * 2.0 + EDGE * 2.0)
	_hint([lab._t("左鍵拖曳")], lab._t("旋轉"))
	_hint([lab._t("滾輪")], lab._t("縮放"))
	if display:
		_hint([lab._t("右鍵拖曳"), "←", "→"], lab._t("轉動陽光"))
		_hint(["↑", "↓"], lab._t("亮度 %d%%") % roundi(lab.brightness * 100))
		_hint(["R"], lab._t("陽光和亮度還原"))
	else:
		_hint(["H"], lab._t("隱藏比大小的人") if lab.person_on else lab._t("放一個人來比大小"))

func _hint(keys: Array, text: String) -> void:
	var chip := PanelContainer.new()
	chip.add_theme_stylebox_override("panel", box(PANEL, 9, 5))
	chip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 5)
	for k in keys:
		row.add_child(keycap(k))
	row.add_child(label(text, TEXT, 14))
	chip.add_child(row)
	hints.add_child(chip)

func _clear(parent: Node) -> void:
	for c in parent.get_children():
		parent.remove_child(c)
		c.queue_free()

func length_text(meters: float, small: bool) -> String:
	var number := String.num(meters * 100.0, 1 if meters < 0.1 else 0) if small else String.num(meters, 2 if meters < 100.0 else 0)
	return (lab._t("%s 公分") if small else lab._t("%s 公尺")) % number.trim_suffix(".0")

## 畫面上看得到的所有字（測試用）
func words() -> String:
	var out := PackedStringArray()
	for l in find_children("*", "Label", true, false) + find_children("*", "Button", true, false):
		if l.is_visible_in_tree():
			out.append(l.text)
	return "\n".join(out)

func _process(_d: float) -> void:
	marks.queue_redraw()

func _draw_marks() -> void:
	if lab.show_stage.visible:
		return
	if lab.person_seen > 0.05:
		var at: Vector3 = lab.person.global_position + Vector3.UP * 0.25
		var away: float = signf(lab.camera.to_local(at).x - lab.camera.to_local(lab._aabb().get_center()).x)      # 寫在遠離模型的那一邊，不會疊在一起
		_tag(at + lab.camera.global_transform.basis.x * away * 0.36, lab._t("1.8 公尺的人"), Color("c3d0de"), lab.person_seen, 0.0, away)
	_tag(lab.front.global_position, lab._t("正面"), Color("b9d7fb"), 1.0, 28.0)
	_draw_compass(marks.size - Vector2.ONE * (DISC + EDGE))

## 把一小段字放在 3D 裡某個點旁邊。down：往下移幾個像素；side：-1 寫在左邊、1 寫在右邊、0 置中
func _tag(at: Vector3, text: String, color: Color, alpha: float, down := 0.0, side := 0.0) -> void:
	if lab.camera.is_position_behind(at):
		return
	var wide := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, 13).x
	var p: Vector2 = lab.camera.unproject_position(at) + Vector2(wide * (side - 1.0) / 2.0, down - 4.0)
	p.x = clampf(p.x, minf(EDGE, p.x + wide), maxf(marks.size.x - wide - EDGE, p.x - wide))      # 有一點超出邊緣時往裡面推，字不會被切掉
	marks.draw_string_outline(font, p, text, HORIZONTAL_ALIGNMENT_LEFT, -1, 13, 5, Color(0.08, 0.1, 0.13, 0.55 * alpha))
	marks.draw_string(font, p, text, HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color(color, alpha))

## 角落的方向標：跟著你的視角轉。遠的先畫，近的蓋在上面
func _draw_compass(c: Vector2) -> void:
	marks.draw_circle(c, DISC, Color(PANEL, 0.75), true, -1.0, true)
	var view: Basis = lab.camera.global_transform.basis.inverse()
	var tips := []
	for i in 3:
		tips.append([i, view * Vector3(int(i == 0), int(i == 1), int(i == 2))])
	tips.sort_custom(func(a: Array, b: Array) -> bool: return a[1].z < b[1].z)
	for t in tips:
		var to := c + Vector2(t[1].x, -t[1].y) * (DISC - 13.0)
		var color: Color = AXIS[t[0]].darkened(clampf(-t[1].z, 0.0, 1.0) * 0.35)      # 朝裡面的暗一點
		marks.draw_line(c, to, color, 2.0, true)
		marks.draw_circle(to, 8.5, color, true, -1.0, true)
		var letter: String = "XYZ"[t[0]]
		var wide := font.get_string_size(letter, HORIZONTAL_ALIGNMENT_LEFT, -1, 12).x
		marks.draw_string(font, to + Vector2(-wide / 2.0, 4.5), letter, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, ON_ACCENT)
