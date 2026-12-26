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
var actions := VBoxContainer.new()  # 左邊的動作面板，模型有動作才有
var bar: HSlider                   # 播到哪裡
var clock: Label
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
	if lab.moves:
		var panel := PanelContainer.new()
		panel.add_theme_stylebox_override("panel", box(PANEL, 8, 8, 10))
		panel.position = Vector2(EDGE, EDGE + 46.0)
		panel.custom_minimum_size.x = 216.0
		actions.add_theme_constant_override("separation", 6)
		panel.add_child(actions)
		root.add_child(panel)
		Input.joy_connection_changed.connect(func(_device: int, _on: bool) -> void: refresh.call_deferred())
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
	b.pressed.connect(pressed, CONNECT_DEFERRED)                 # 按了會重排按鈕，等這一下處理完再排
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
	var size: Vector3 = lab.start_box.size
	var small := size[size.max_axis_index()] < 0.995             # 小東西全部用公分，其他全部用公尺，才好比
	for row in [[lab._t("寬度"), length_text(size.x, small)], [lab._t("高度"), length_text(size.y, small)], [lab._t("深度"), length_text(size.z, small)], [lab._t("地板一格"), length_text(lab.look_cell, small)]]:
		info.add_child(label(row[0], MUTED, 14))
		var value := label(row[1], TEXT, 14)
		value.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		value.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		info.add_child(value)
	if lab.moves:
		_fill_actions(lab.moves)
	_clear(hints)
	hints.offset_right = -EDGE if display else -(DISC * 2.0 + EDGE * 2.0)
	var mouse_used: bool = lab.moves != null and lab.moves.uses_mouse(MOUSE_BUTTON_LEFT)
	var arrows_used: bool = lab.moves != null and lab.moves.uses_arrows()
	_hint([lab._t("右鍵拖曳") if mouse_used else lab._t("左鍵拖曳")], lab._t("旋轉"))
	_hint([lab._t("滾輪")], lab._t("縮放"))
	if display:
		var sun_keys := ([] if mouse_used else [lab._t("右鍵拖曳")]) + ([] if arrows_used else ["←", "→"])
		if not sun_keys.is_empty():
			_hint(sun_keys, lab._t("轉動陽光"))
		if not arrows_used:
			_hint(["↑", "↓"], lab._t("亮度 %d%%") % roundi(lab.brightness * 100))
		if lab.moves == null or not lab.moves.playing:
			_hint(["R"], lab._t("陽光和亮度還原"))
	else:
		_hint(["H"], lab._t("隱藏比大小的人") if lab.person_on else lab._t("放一個人來比大小"))

## 動作面板：操作時列出按鍵，選動作時列出所有動作和播放的按鈕
func _fill_actions(moves: Node) -> void:
	_clear(actions)
	bar = null
	if moves.ready_:
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 4)
		for on in [true, false]:
			var b := button(lab._t("像遊戲那樣操作") if on else lab._t("選動作播放"), moves.play_mode.bind(on))
			b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			light(b, moves.playing == on)
			row.add_child(b)
		actions.add_child(row)
	elif moves.why != "":
		var note := label(moves.why, Color("ffc552"), 13)
		note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		actions.add_child(note)
	if moves.playing:
		var walk: Array[String] = []
		for d in ["move_up", "move_left", "move_down", "move_right"]:
			walk.append(moves.keys(d)[0])
		_key_row(walk, lab._t("走路"))
		if moves.has_pad():
			_key_row([lab._t("左搖桿")], lab._t("走路"))
		if moves.setup_.get("face") == "mouse":
			_key_row([lab._t("滑鼠")] + ([lab._t("右搖桿")] if moves.has_pad() else []), lab._t("轉方向"))
		for b in moves.buttons:
			_key_row(moves.keys(b["action"]), b["name"])
		_key_row(["R"], lab._t("回到原位"))
		return
	var list := VBoxContainer.new()
	list.add_theme_constant_override("separation", 2)
	for i in moves.clips.size() + 1:
		var name_: String = "" if i == 0 else moves.clips[i - 1]
		var b := button(("%d   " % i if i < 10 else "     ") + (lab._t("靜止姿勢") if i == 0 else name_), moves.pick.bind(name_))
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.clip_text = true
		light(b, moves.clip == name_)
		list.add_child(b)
	if moves.clips.size() > 9:                                   # 動作很多時捲動，不會蓋掉整個畫面
		var scroll := ScrollContainer.new()
		scroll.custom_minimum_size.y = 320.0
		scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
		scroll.focus_mode = Control.FOCUS_NONE
		list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		scroll.add_child(list)
		actions.add_child(scroll)
	else:
		actions.add_child(list)
	if moves.clip == "":
		return
	bar = HSlider.new()
	bar.max_value = moves.length()
	bar.step = 0.001
	bar.focus_mode = Control.FOCUS_NONE
	var rail := box(Color("323c4a"), 0, 2, 0)
	bar.add_theme_stylebox_override("slider", rail)
	bar.add_theme_stylebox_override("grabber_area", box(ACCENT, 0, 2, 0))
	bar.add_theme_stylebox_override("grabber_area_highlight", box(ACCENT, 0, 2, 0))
	bar.value_changed.connect(func(to: float) -> void: moves.seek(to))
	bar.drag_started.connect(func() -> void: moves.paused = true)
	bar.drag_ended.connect(func(_changed: bool) -> void: refresh.call_deferred())
	actions.add_child(bar)
	clock = label("", MUTED, 13)
	actions.add_child(clock)
	var row2 := HBoxContainer.new()
	row2.add_theme_constant_override("separation", 4)
	for b: Array in [[lab._t("播放") if moves.paused else lab._t("暫停"), lab._t("空白鍵"), moves.toggle_pause, false], [lab._t("循環"), "L", moves.toggle_loop, moves.loop]]:
		row2.add_child(_with_key(b[0], b[1], b[2], b[3]))
	actions.add_child(row2)
	var row3 := HBoxContainer.new()
	row3.add_theme_constant_override("separation", 6)
	row3.add_child(label(lab._t("速度"), MUTED, 14))
	var slower := button("－", moves.change_speed.bind(-1))
	var faster := button("＋", moves.change_speed.bind(1))
	var now := label("%s×" % String.num(moves.speed, 2).trim_suffix(".0"), TEXT, 15)
	now.custom_minimum_size.x = 50.0
	now.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	for c: Control in [slower, now, faster]:
		if c is Button:
			light(c, false)
		row3.add_child(c)
	actions.add_child(row3)

func _with_key(text: String, key: String, pressed: Callable, on: bool) -> Button:
	var b := button("%s  %s" % [text, key], pressed)
	light(b, on)
	return b

func _key_row(keys: Array, text: String) -> void:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 4)
	for k in keys:
		row.add_child(keycap(k))
	row.add_child(label(text, TEXT, 14))
	actions.add_child(row)

## 左邊被動作面板蓋住多寬（像素）。視窗很窄時不讓，不然模型會跑出去
func covered() -> float:
	return minf((actions.get_parent() as Control).get_rect().end.x, marks.size.x * 0.35) if lab.moves else 0.0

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
	if bar and lab.moves.clip != "":
		bar.set_value_no_signal(lab.moves.at)
		clock.text = lab._t("%s／%s 秒") % [String.num(lab.moves.at, 2).pad_decimals(2), String.num(lab.moves.length(), 2).pad_decimals(2)]

func _draw_marks() -> void:
	if lab.show_stage.visible:
		return
	if lab.person_seen > 0.05:
		var at: Vector3 = lab.person.global_position + Vector3.UP * 0.25
		var away: float = signf(lab.camera.to_local(at).x - lab.camera.to_local(lab.start_box.get_center()).x)      # 寫在遠離模型的那一邊，不會疊在一起
		_tag(at + lab.camera.global_transform.basis.x * away * 0.36, lab._t("1.8 公尺的人"), Color("c3d0de"), lab.person_seen, 0.0, away)
	_tag(lab.front.global_position, lab._t("正面"), Color("b9d7fb"), 1.0, 28.0)
	_draw_compass(marks.size - Vector2.ONE * (DISC + EDGE))

## 把一小段字放在 3D 裡某個點旁邊。down：往下移幾個像素；side：-1 寫在左邊、1 寫在右邊、0 置中
func _tag(at: Vector3, text: String, color: Color, alpha: float, down := 0.0, side := 0.0) -> void:
	if lab.camera.is_position_behind(at):
		return
	var wide := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, 13).x
	var p: Vector2 = lab.camera.unproject_position(at) + Vector2(wide * (side - 1.0) / 2.0, down - 4.0)
	p.x = clampf(p.x, minf(maxf(covered() + 8.0, EDGE), p.x + wide), maxf(marks.size.x - wide - EDGE, p.x - wide))      # 有一點超出邊緣時往裡面推，字不會被切掉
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
