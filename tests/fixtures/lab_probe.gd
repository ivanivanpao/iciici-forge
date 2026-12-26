extends SceneTree
## 測試用：開檢視器給人看的那一種畫面，用假的按鍵和滑鼠操作，每一步存一張截圖，並記下看得到什麼。
## 自訂參數：--shots=<輸出資料夾>（故意不叫 --out，不然檢視器會以為是審查用的截圖）

var lab: Node3D
var log := []
var folder := ""

func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shots="):
			folder = a.trim_prefix("--shots=")
	lab = load("res://lab.tscn").instantiate()
	lab.settings_file = folder.path_join("show.cfg")       # 不要動到你自己調的亮度
	root.add_child(lab)
	await _shot("open")
	_key(KEY_RIGHT)
	_drag(MOUSE_BUTTON_MASK_RIGHT, Vector2(60, 0))
	await _shot("sun")
	_drag(MOUSE_BUTTON_MASK_RIGHT, Vector2(0, 5000))
	await _shot("low")
	_key(KEY_TAB)
	_key(KEY_RIGHT)
	_drag(MOUSE_BUTTON_MASK_RIGHT, Vector2(60, 0))
	await _shot("check")
	_key(KEY_H)
	await _shot("person")
	_key(KEY_H)
	_key(KEY_TAB)
	_drag(MOUSE_BUTTON_MASK_LEFT, Vector2(40, 20))
	await _shot("back")
	for i in 5:
		_key(KEY_DOWN)
	await _shot("dark")
	_key(KEY_TAB)
	_key(KEY_UP)
	await _shot("check2")
	lab.queue_free()                                       # 關掉再開：要記得上次的亮度
	await process_frame
	lab = load("res://lab.tscn").instantiate()
	lab.settings_file = folder.path_join("show.cfg")
	root.add_child(lab)
	await _shot("again")
	for i in 30:
		_key(KEY_UP)
	await _shot("bright")
	_key(KEY_R)
	await _shot("reset")
	var metal := StandardMaterial3D.new()                  # 純金屬：兩種畫面都要有東西可以反射，不能是黑的
	metal.metallic = 1.0
	metal.roughness = 0.3
	for m: MeshInstance3D in lab._meshes():
		m.material_override = metal
	await _shot("metal")
	_key(KEY_TAB)
	await _shot("metal-check")
	lab.interactive = false                                # 換成審查用截圖的那一種燈光和背景
	lab.hud.hide()
	lab.look_stage.hide()
	lab.remove_child(lab.camera)
	lab.camera.environment = null
	lab._build_stage(0.0)
	lab._set_view({"dir": [0.8, 0.4, 0.8]})
	await _shot("metal-audit")
	FileAccess.open(folder.path_join("probe.json"), FileAccess.WRITE).store_string(JSON.stringify(log))
	print("PROBE_OK")
	quit()

func _key(code: Key) -> void:
	for down in [true, false]:
		var e := InputEventKey.new()
		e.keycode = code
		e.pressed = down
		Input.parse_input_event(e)

func _drag(button: MouseButtonMask, by: Vector2) -> void:
	var e := InputEventMouseMotion.new()
	e.button_mask = button
	e.relative = by
	Input.parse_input_event(e)

func _shot(n: String) -> void:
	for i in 5:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(folder.path_join(n + ".png"))
	log.append({"name": n, "look": lab.look_stage.is_visible_in_tree(), "front": lab.front.is_visible_in_tree(), "person": lab.person_on and lab.person.is_visible_in_tree(), "audit": lab.check_stage != null,
		"ground": lab.show_stage.is_visible_in_tree(), "sky": lab.camera.environment == lab.show_env, "sun": [lab.sun_angle.x, lab.sun_angle.y], "orbit": [lab.orbit.x, lab.orbit.y], "brightness": lab.brightness, "caption": lab.hud.words()})
