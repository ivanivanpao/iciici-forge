extends SceneTree
## 測試用：開檢視器給人看的那一種畫面，用假的鍵盤和手把操作動作，把每一步的狀態記下來。
## 時間由這裡一步一步推（_run），不管電腦快慢，結果都一樣。自訂參數：--shots=<輸出資料夾>

const GAME := """[input]
wave={
"deadzone": 0.5,
"events": [Object(InputEventKey,"resource_local_to_scene":false,"resource_name":"","device":-1,"window_id":0,"alt_pressed":false,"shift_pressed":false,"ctrl_pressed":false,"meta_pressed":false,"pressed":false,"keycode":0,"physical_keycode":75,"key_label":0,"unicode":0,"location":0,"echo":false,"script":null)
, Object(InputEventJoypadButton,"resource_local_to_scene":false,"resource_name":"","device":-1,"button_index":2,"pressure":0.0,"pressed":true,"script":null)
]
}
"""

var lab: Node3D
var log := {}
var folder := ""

func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shots="):
			folder = a.trim_prefix("--shots=")
	await _open(null)
	await _note("list")
	await _tap(KEY_2)
	await _run(0.3)
	await _note("walk")
	await _tap(KEY_SPACE)
	await _run(0.3)
	await _note("paused")
	await _tap(KEY_SPACE)
	await _tap(KEY_MINUS)
	await _run(0.3)
	await _note("slow")
	await _run(5.0)
	await _note("looped")
	await _tap(KEY_L)
	await _run(5.0)
	await _note("ended")
	await _tap(KEY_0)
	await _note("rest")
	await _open("{")
	await _note("broken")
	await _open(JSON.stringify({"player": true, "idle": "idle", "forward": "run"}))
	await _note("missing")
	_write("game_input.cfg", GAME)
	await _open(JSON.stringify({"player": true, "idle": "idle", "forward": "walk", "speed": 2, "buttons": [
		{"name": "飛", "clips": ["fly"]}, {"name": "揮手", "clips": ["wave"], "input": "wave", "travel": "forward", "distance": 2, "cooldown": 30}, {"name": "指定", "clips": ["wave"], "key": "left"}, {"name": "自動", "clips": ["wave"]}]}))
	lab.orbit = Vector2(PI / 2.0, 0.3)                     # 鏡頭在正面：畫面上方就是 -Z
	await _note("start")
	_key(KEY_W, true)
	await _run(0.5)
	await _note("up")
	_key(KEY_W, false)
	await _run(1.0)
	await _note("stop")
	await _run(0.5)
	await _note("stop2")
	await _tap(KEY_K)
	await _run(0.2)
	await _note("wave")
	await _run(3.0)
	await _note("waved")
	await _tap(KEY_K)
	await _run(0.1)
	await _note("again")
	await _tap(KEY_R)
	lab.moves.buttons[0]["wait"] = 0.0
	var stick := InputEventJoypadMotion.new()
	stick.axis = JOY_AXIS_LEFT_X
	stick.axis_value = 1.0
	Input.parse_input_event(stick)
	await _run(0.5)
	await _note("pad")
	stick = stick.duplicate()
	stick.axis_value = 0.0
	Input.parse_input_event(stick)
	for down in [true, false]:
		var e := InputEventJoypadButton.new()
		e.button_index = JOY_BUTTON_X
		e.pressed = down
		Input.parse_input_event(e)
	await _run(0.2)
	await _note("padwave")
	await _run(3.0)
	await _tap(KEY_R)
	await _note("back")
	_key(KEY_W, true)
	await _run(0.3)
	_key(KEY_W, false)
	lab.moves.play_mode(false)
	await _note("listed")
	_write_to(folder.path_join("probe.json"), JSON.stringify(log))
	print("PROBE_OK")
	quit()

## 重開檢視器。controls 是 controls.json 的內容，null 是沒有這個檔案
func _open(controls: Variant) -> void:
	if lab:
		lab.queue_free()
		await process_frame
	if controls != null:
		_write("controls.json", controls)
	lab = load("res://lab.tscn").instantiate()
	lab.settings_file = folder.path_join("show.cfg")
	root.add_child(lab)
	await process_frame                                    # 第一次開的時候，檢視器要等一格才準備好
	lab.moves.set_process(false)
	if lab.moves.tree:
		lab.moves.tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	await process_frame

func _write(name_: String, text: String) -> void:
	_write_to("res://" + name_, text)

func _write_to(path: String, text: String) -> void:
	var f := FileAccess.open(path, FileAccess.WRITE)
	f.store_string(text)
	f.close()

func _run(seconds: float) -> void:
	await process_frame                                    # 先讓按鍵送到
	await process_frame
	for i in roundi(seconds * 50.0):
		lab.moves._process(0.02)
		if lab.moves.playing:
			lab.moves.tree.advance(0.02)

func _tap(code: Key) -> void:
	_key(code, true)
	_key(code, false)
	await process_frame
	await process_frame

func _key(code: Key, down: bool) -> void:
	var e := InputEventKey.new()
	e.keycode = code
	e.physical_keycode = code
	e.pressed = down
	Input.parse_input_event(e)

func _note(name_: String) -> void:
	await process_frame
	var m: Node = lab.moves
	var skeleton: Skeleton3D = lab.model.find_children("*", "Skeleton3D", true, false)[0]
	var pose := []
	for b in skeleton.get_bone_count():
		pose.append(str(skeleton.get_bone_pose_rotation(b)))
	var p: Vector3 = lab.model.position
	log[name_] = {"clips": m.clips, "clip": m.clip, "at": m.at, "length": m.length(), "ready": m.ready_, "why": m.why, "playing": m.playing, "busy": m.busy, "facing": m.facing,
		"position": [snappedf(p.x, 0.0001), snappedf(p.y, 0.0001), snappedf(p.z, 0.0001)], "pose": "|".join(pose), "walk": m.tree.get("parameters/walk/blend_amount") if m.tree else 0.0,
		"buttons": m.buttons.map(func(b: Dictionary) -> Array: return [b["name"], m.keys(b["action"])])}
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(folder.path_join(name_ + ".png"))
