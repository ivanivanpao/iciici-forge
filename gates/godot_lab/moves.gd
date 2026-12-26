extends Node
## 檢視器裡的動作：選動作播放（每個有動作的模型都有），和像遊戲那樣操作（controls.json 標明是玩家角色才有）。
## 只給人看時用，審查用的截圖不會經過這裡。controls.json 的寫法在 docs/conventions.md 的「玩家操作的角色」。

const SPEEDS := [0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0]
const DIRECTIONS := ["move_left", "move_right", "move_up", "move_down"]
const AIMS := ["aim_left", "aim_right", "aim_up", "aim_down"]
const SPARE := [[MOUSE_BUTTON_LEFT, JOY_BUTTON_X], [KEY_SPACE, JOY_BUTTON_A], [KEY_E, JOY_BUTTON_Y], [KEY_Q, JOY_BUTTON_B], [KEY_F, JOY_BUTTON_RIGHT_SHOULDER], [KEY_C, JOY_BUTTON_LEFT_SHOULDER]]      # 遊戲裡還沒有這個按鍵時，照順序用這些
const SPARE_NAMES := ["left", "space", "e", "q", "f", "c"]      # controls.json 的 key：自己選 SPARE 的哪一個
const START_STOP := 0.1            # 起步、停下各要幾秒

var lab: Node3D
var player: AnimationPlayer
var clips: Array[String] = []

# 選動作播放
var clip := ""                     # 空的是靜止姿勢
var at := 0.0                      # 播到第幾秒
var loop := true
var paused := false
var speed := 1.0

# 像遊戲那樣操作
var ready_ := false                # 可不可以操作
var why := ""                      # 標明是玩家角色、卻不能操作的原因
var playing := false               # 現在是操作（true）還是選動作（false）
var setup_: Dictionary             # controls.json
var buttons: Array[Dictionary] = []      # [{name, clips, action, travel, distance, cooldown, next, wait}]
var tree: AnimationTree
var graph: AnimationNodeBlendTree
var velocity := Vector3.ZERO
var facing := 0.0
var aim_stick := false
var dash := Vector3.ZERO           # 這次動作帶著走的速度
var busy := 0.0                    # 這個動作還有幾秒
var queued := -1                   # 動作還沒做完就按了下一個
var ground_y := 0.0

func setup(owner_: Node3D, ground: float) -> void:
	lab = owner_
	player = lab.player
	ground_y = ground
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL      # 時間自己算，才能暫停、倒退、調速度
	clips.assign(player.get_animation_list())
	if FileAccess.file_exists("res://controls.json"):
		_read_controls()
	if ready_:
		_build_tree()
		play_mode(true)

# ---------- 選動作播放 ----------
func pick(name_: String) -> void:
	lab._rest()
	clip = name_
	at = 0.0
	paused = false
	if clip != "":
		player.play(clip)
		player.seek(0.0, true)
	lab.hud.refresh()

func length() -> float:
	return maxf(player.get_animation(clip).length, 0.001) if clip != "" else 0.0

func seek(to: float) -> void:
	at = clampf(to, 0.0, length())
	player.seek(minf(at, length() - 0.0001), true)

func toggle_pause() -> void:
	if clip == "":
		return
	if not paused and not loop and at >= length():       # 播完了再按，就從頭播
		at = 0.0
	else:
		paused = not paused
	lab.hud.refresh()

func toggle_loop() -> void:
	loop = not loop
	lab.hud.refresh()

func change_speed(step: int) -> void:
	speed = SPEEDS[clampi(SPEEDS.find(speed) + step, 0, SPEEDS.size() - 1)]
	lab.hud.refresh()

# ---------- 像遊戲那樣操作 ----------
func play_mode(on: bool) -> void:
	playing = on and ready_
	if tree:
		tree.active = false
	lab._rest()
	velocity = Vector3.ZERO
	busy = 0.0
	queued = -1
	facing = lab.home[lab.model].basis.get_euler().y
	clip = ""
	if playing:
		player.stop()
		tree.active = true
	if lab.hud:
		lab.hud.refresh()

func _read_controls() -> void:
	var file := FileAccess.get_file_as_string("res://controls.json")
	var json := JSON.new()
	if json.parse(file) != OK or not json.data is Dictionary:
		why = lab._t("controls.json 的格式不對")
		return
	setup_ = json.data
	if setup_.get("player") != true:
		return
	for key in ["idle", "forward"]:
		if not clips.has(str(setup_.get(key, ""))):
			why = lab._t("還不能像遊戲那樣操作：沒有選「站著」和「往前走」，或模型裡沒有那個動作")
			return
	ready_ = true
	var game := ConfigFile.new()
	if FileAccess.file_exists("res://game_input.cfg"):
		game.load("res://game_input.cfg")
	var normal := [[[KEY_A, KEY_LEFT], JOY_BUTTON_DPAD_LEFT, JOY_AXIS_LEFT_X, -1.0], [[KEY_D, KEY_RIGHT], JOY_BUTTON_DPAD_RIGHT, JOY_AXIS_LEFT_X, 1.0],
		[[KEY_W, KEY_UP], JOY_BUTTON_DPAD_UP, JOY_AXIS_LEFT_Y, -1.0], [[KEY_S, KEY_DOWN], JOY_BUTTON_DPAD_DOWN, JOY_AXIS_LEFT_Y, 1.0]]
	for i in 4:
		var events: Array = normal[i][0].map(func(k: Key) -> InputEvent: return _key(k))
		_bind(DIRECTIONS[i], _from_game(game, DIRECTIONS[i]), events + [_pad(normal[i][1]), _axis(normal[i][2], normal[i][3])], 0.2)
		_bind(AIMS[i], _from_game(game, AIMS[i]), [_axis([JOY_AXIS_RIGHT_X, JOY_AXIS_RIGHT_Y][i / 2], [-1.0, 1.0][i % 2])], 0.3)
	var rows: Array = setup_.get("buttons", []) if setup_.get("buttons") is Array else []
	var spare := SPARE.duplicate()
	for row in rows:                                         # 先看遊戲和你選的用掉哪些按鍵，剩下的才拿來補
		if row is Dictionary and _from_game(game, str(row.get("input", ""))).is_empty() and SPARE_NAMES.has(str(row.get("key", ""))):
			spare.erase(SPARE[SPARE_NAMES.find(row["key"])])
		for e in _from_game(game, str(row.get("input", ""))) if row is Dictionary else []:
			spare = spare.filter(func(s: Array) -> bool: return not (e is InputEventMouseButton and e.button_index == s[0] and s[0] < 16 or e is InputEventKey and _code(e) == s[0] or e is InputEventJoypadButton and e.button_index == s[1]))
	for row in rows:
		if not row is Dictionary:
			continue
		var use: Array = (row["clips"] if row.get("clips") is Array else []).filter(func(c: Variant) -> bool: return clips.has(str(c)))
		if use.is_empty():
			continue                                             # 模型裡沒有這個動作：這一個不能按，其他照常
		var action := "view_%d" % buttons.size()
		var events := _from_game(game, str(row.get("input", "")))
		if events.is_empty():
			var mine := SPARE_NAMES.find(str(row.get("key", "")))
			if mine < 0 and spare.is_empty():
				continue
			var s: Array = SPARE[mine] if mine >= 0 else spare.pop_front()
			events = [_mouse(s[0]) if s[0] < 16 else _key(s[0]), _pad(s[1])]
		_bind(action, events, [], 0.5)
		buttons.append({"name": str(row.get("name", use[0])), "clips": use, "action": action, "travel": str(row.get("travel", "")), "distance": _number(row, "distance", lab.start_box.get_longest_axis_size() * 1.5),
			"cooldown": _number(row, "cooldown", 0.0), "next": 0, "wait": 0.0})

func _number(from: Dictionary, key: String, other: float) -> float:
	return float(from[key]) if from.get(key) is float or from.get(key) is int else other

func _from_game(game: ConfigFile, action: String) -> Array:
	var found: Variant = game.get_value("input", action, {}) if action != "" else {}
	return found.get("events", []).filter(func(e: Variant) -> bool: return e is InputEvent) if found is Dictionary else []

func _bind(action: String, events: Array, other: Array, deadzone: float) -> void:
	InputMap.add_action(action, deadzone)
	for e: InputEvent in events if not events.is_empty() else other:
		InputMap.action_add_event(action, e)

func _key(code: Key) -> InputEventKey:
	var e := InputEventKey.new()
	e.physical_keycode = code
	return e

func _mouse(button: MouseButton) -> InputEventMouseButton:
	var e := InputEventMouseButton.new()
	e.button_index = button
	return e

func _pad(button: JoyButton) -> InputEventJoypadButton:
	var e := InputEventJoypadButton.new()
	e.button_index = button
	e.device = -1
	return e

func _axis(axis: JoyAxis, value: float) -> InputEventJoypadMotion:
	var e := InputEventJoypadMotion.new()
	e.axis = axis
	e.axis_value = value
	e.device = -1
	return e

func _code(e: InputEventKey) -> Key:
	return e.physical_keycode if e.physical_keycode else e.keycode

## 往前走、往旁邊走、站著混在一起，再疊上一次性的動作（揮、滑）
func _build_tree() -> void:
	graph = AnimationNodeBlendTree.new()
	var side: String = setup_.get("side", "") if clips.has(str(setup_.get("side", ""))) else setup_["forward"]
	for pair: Array in [["idle", setup_["idle"]], ["forward", setup_["forward"]], ["side", side], ["act", buttons[0]["clips"][0] if buttons else setup_["idle"]]]:
		var n := AnimationNodeAnimation.new()
		n.animation = pair[1]
		graph.add_node(pair[0], n)
	for n in ["forward", "side"]:
		graph.add_node(n + "_speed", AnimationNodeTimeScale.new())
		graph.connect_node(n + "_speed", 0, n)
	graph.add_node("turn", AnimationNodeBlend2.new())
	graph.add_node("walk", AnimationNodeBlend2.new())
	var shot := AnimationNodeOneShot.new()
	shot.fadein_time = 0.04
	shot.fadeout_time = 0.08
	graph.add_node("shot", shot)
	graph.connect_node("turn", 0, "forward_speed")
	graph.connect_node("turn", 1, "side_speed")
	graph.connect_node("walk", 0, "idle")
	graph.connect_node("walk", 1, "turn")
	graph.connect_node("shot", 0, "walk")
	graph.connect_node("shot", 1, "act")
	graph.connect_node("output", 0, "shot")
	tree = AnimationTree.new()
	tree.tree_root = graph
	tree.active = false
	player.get_parent().add_child(tree)
	tree.root_node = tree.get_path_to(player.get_node(player.root_node))
	tree.anim_player = tree.get_path_to(player)

## 走路時揮，腳要繼續走：哪個零件在哪個動作裡動得比較多，就聽那個動作的
func _mask(name_: String) -> void:
	var shot: AnimationNodeOneShot = graph.get_node("shot")
	var walking := velocity.length() > 0.05 and dash == Vector3.ZERO
	shot.filter_enabled = walking
	if not walking:
		return
	var act := player.get_animation(name_)
	var walks: Array = [player.get_animation(graph.get_node("forward").animation), player.get_animation(graph.get_node("side").animation)]
	var paths := {}
	for t in act.get_track_count():
		var path := act.track_get_path(t)
		var more: float = _travel(act, t) - walks.map(func(w: Animation) -> float: return _travel(w, w.find_track(path, act.track_get_type(t)))).max()
		paths[path] = maxf(paths.get(path, -INF), more)
	for path: NodePath in paths:
		shot.set_filter_path(path, paths[path] > 0.001)

## 這一條軌道離開頭最遠動了多少
func _travel(a: Animation, t: int) -> float:
	var most := 0.0
	for k in a.track_get_key_count(t) if t >= 0 else 0:
		var first: Variant = a.track_get_key_value(t, 0)
		var now: Variant = a.track_get_key_value(t, k)
		if now is Quaternion:
			most = maxf(most, first.angle_to(now))
		elif now is Vector3:
			most = maxf(most, first.distance_to(now))
	return most

func press(i: int) -> void:
	var b := buttons[i]
	if busy > 0.0:
		queued = i
		return
	if b["wait"] > 0.0:
		return
	var left: Vector3 = lab.model.global_basis.x.normalized()         # 正面是 +Z，所以自己的左手邊是 +X
	var steer := _steer()
	var to_left := steer.dot(left) > 0.01
	var name_: String = b["clips"][b["next"] % b["clips"].size()]
	dash = Vector3.ZERO
	if b["travel"] == "side":                                # 第一個動作是往左，第二個是往右。沒有按方向就往右
		name_ = b["clips"][0 if to_left else -1]
	else:
		b["next"] += 1
	busy = maxf(player.get_animation(name_).length, 0.001)
	if b["distance"] > 0.0 and b["travel"] != "":
		var way: Vector3 = (left if to_left else -left) if b["travel"] == "side" else steer.normalized() if b["travel"] == "steer" and steer != Vector3.ZERO else lab.model.global_basis.z.normalized()
		dash = way * b["distance"] / busy
	b["wait"] = b["cooldown"]
	_mask(name_)
	(graph.get_node("act") as AnimationNodeAnimation).animation = name_
	tree.set("parameters/shot/request", AnimationNodeOneShot.ONE_SHOT_REQUEST_FIRE)

## 推的方向換成世界的方向，長度 0～1。畫面上方就是離鏡頭遠的那邊
func _steer() -> Vector3:
	var push := Vector2(Input.get_action_raw_strength("move_right") - Input.get_action_raw_strength("move_left"), Input.get_action_raw_strength("move_down") - Input.get_action_raw_strength("move_up"))
	if push.length() < InputMap.action_get_deadzone("move_right"):
		return Vector3.ZERO
	push = push.limit_length(1.0)
	return Basis(Vector3.UP, PI / 2.0 - lab.orbit.x) * Vector3(push.x, 0, push.y)

func _process(delta: float) -> void:
	if playing:
		_play(delta)
	elif clip != "" and not paused:
		at += delta * speed
		if loop:
			at = fmod(at, length())
		at = minf(at, length())
		player.seek(minf(at, length() - 0.0001), true)

func _play(delta: float) -> void:
	var steer := _steer()
	var top := _number(setup_, "speed", lab.start_box.get_longest_axis_size() * 1.5)
	velocity = velocity.move_toward(steer * top, top / START_STOP * delta)
	_face(steer, delta)
	lab.model.position += (dash if busy > 0.0 and dash != Vector3.ZERO else velocity) * delta
	for b in buttons:
		b["wait"] = maxf(b["wait"] - delta, 0.0)
	if busy > 0.0:
		busy = maxf(busy - delta, 0.0)
		if busy == 0.0:
			dash = Vector3.ZERO
			if queued >= 0:
				var i := queued
				queued = -1
				press(i)
	# 用哪個走路動作：看是往自己的前後走，還是往左右走。往後、往右就倒著播
	var local: Vector3 = lab.model.global_basis.orthonormalized().inverse() * velocity
	var sideways := absf(local.x) > absf(local.z)
	var ease_ := 1.0 - exp(-delta * 14.0)
	var has_side: bool = clips.has(str(setup_.get("side", "")))
	tree.set("parameters/turn/blend_amount", lerpf(tree.get("parameters/turn/blend_amount"), 1.0 if sideways and has_side else 0.0, ease_))
	tree.set("parameters/walk/blend_amount", lerpf(tree.get("parameters/walk/blend_amount"), minf(velocity.length() / maxf(top * 0.3, 0.001), 1.0), ease_))
	tree.set("parameters/forward_speed/scale", _pace("forward", velocity.length(), top) * (-1.0 if (not sideways or not has_side) and local.z < -0.01 else 1.0))
	tree.set("parameters/side_speed/scale", _pace("side", velocity.length(), top) * (-1.0 if local.x < 0.0 else 1.0))

## 走得多快，動作就播多快，腳才不會滑。forward_pace：這個動作照原速播，等於每秒走幾公尺；沒寫就當成全速剛好是原速
func _pace(which: String, now: float, top: float) -> float:
	return clampf(now / maxf(_number(setup_, which + "_pace", top), 0.01), 0.3, 3.0)

func _face(steer: Vector3, delta: float) -> void:
	var to := steer
	if setup_.get("face") == "mouse":
		var stick := Input.get_vector("aim_left", "aim_right", "aim_up", "aim_down")
		if stick != Vector2.ZERO:
			aim_stick = true
			to = Basis(Vector3.UP, PI / 2.0 - lab.orbit.x) * Vector3(stick.x, 0, stick.y)
		elif aim_stick or Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT):      # 正在轉視角：滑鼠不是在指方向
			return
		else:
			var mouse := get_viewport().get_mouse_position()
			var hit: Variant = Plane(Vector3.UP, ground_y).intersects_ray(lab.camera.project_ray_origin(mouse), lab.camera.project_ray_normal(mouse))
			to = Vector3.ZERO if hit == null else (hit - lab.model.global_position) * Vector3(1, 0, 1)
			if to.length() < lab.start_box.get_longest_axis_size() * 0.15:
				return
	if to == Vector3.ZERO:
		return
	facing = lerp_angle(facing, atan2(to.x, to.z), 1.0 - exp(-delta * 18.0))
	lab.model.basis = Basis(Vector3.UP, facing).scaled(lab.home[lab.model].basis.get_scale())

## 回到一開始的地方
func back() -> void:
	velocity = Vector3.ZERO
	lab.model.transform = lab.home[lab.model]
	facing = lab.home[lab.model].basis.get_euler().y

## 操作時先看是不是遊戲的按鍵，是就不要再當成檢視器的快速鍵。回傳有沒有用掉
func handle(e: InputEvent) -> bool:
	if e is InputEventMouseMotion:
		aim_stick = false
		return false
	if not playing:
		if e is InputEventKey and e.pressed and not e.echo:
			match e.keycode:
				KEY_SPACE: toggle_pause()
				KEY_L: toggle_loop()
				KEY_MINUS, KEY_KP_SUBTRACT: change_speed(-1)
				KEY_EQUAL, KEY_KP_ADD: change_speed(1)
				_:
					var n: int = e.keycode - KEY_0
					if n < 0 or n > mini(clips.size(), 9):
						return false
					pick("" if n == 0 else clips[n - 1])
			return true
		return false
	for i in buttons.size():
		if e.is_action(buttons[i]["action"]):
			if e.is_action_pressed(buttons[i]["action"]):
				press(i)
			return not e is InputEventMouseButton or e.button_index < 4
	for action in DIRECTIONS:
		if e.is_action(action):
			return true
	return false

func uses_mouse(button: MouseButton) -> bool:
	return playing and buttons.any(func(b: Dictionary) -> bool: return InputMap.action_has_event(b["action"], _mouse(button)))

func uses_arrows() -> bool:
	return playing and InputMap.action_get_events("move_up").any(func(e: InputEvent) -> bool: return e is InputEventKey and _code(e) == KEY_UP)

## 一個操作的按鍵名稱：第一個鍵盤或滑鼠的鍵；接了手把再加上手把的
func keys(action: String) -> Array[String]:
	var out: Array[String] = []
	var pad := ""
	for e in InputMap.action_get_events(action):
		if e is InputEventJoypadButton and pad == "":
			pad = {0: "A", 1: "B", 2: "X", 3: "Y", 4: "Back", 6: "Start", 9: "LB", 10: "RB"}.get(e.button_index, str(e.button_index))
		elif e is InputEventJoypadMotion and pad == "":
			pad = {4: "LT", 5: "RT"}.get(e.axis, "")
		elif out.is_empty() and e is InputEventKey:
			out.append({KEY_SPACE: lab._t("空白鍵"), KEY_LEFT: "←", KEY_RIGHT: "→", KEY_UP: "↑", KEY_DOWN: "↓"}.get(_code(e), OS.get_keycode_string(_code(e))))
		elif out.is_empty() and e is InputEventMouseButton:
			out.append({1: lab._t("左鍵"), 2: lab._t("右鍵"), 3: lab._t("中鍵"), 4: lab._t("滾輪"), 5: lab._t("滾輪")}.get(e.button_index, str(e.button_index)))
	if pad != "" and has_pad():
		out.append(lab._t("手把 %s") % pad)
	return out

func has_pad() -> bool:
	return not Input.get_connected_joypads().is_empty()
