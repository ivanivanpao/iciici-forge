extends RefCounted
## 暫停選單只用手把就能操作：Start 打開、十字鍵選、A 確認、B 關掉；鍵盤的 Esc、P 都能打開和關掉。按鍵事件從 Godot 的輸入入口送進去，跟真的按一樣。

func run(t) -> void:
	var tree: SceneTree = t.get_tree()
	var menu: CanvasLayer = t.scene().get_node("PauseMenu")
	t.check(not menu.visible and not tree.paused, "一開始不能是暫停")
	await _press(t, JOY_BUTTON_START)
	t.check(menu.visible and tree.paused, "按 Start 要暫停並打開選單")
	t.check(_focus(t) == "Resume", "打開時第一個按鈕要拿到焦點")
	await _press(t, JOY_BUTTON_DPAD_DOWN)
	t.check(_focus(t) == "Language", "十字鍵往下要選到下一個按鈕，現在是 " + _focus(t))
	var before := TranslationServer.get_locale()
	await _press(t, JOY_BUTTON_A)
	t.check(TranslationServer.get_locale() != before, "按 A 要換成下一種語言")
	var names := Texts.languages()
	t.check(str(names[TranslationServer.get_locale()]) in (menu.get_node("%Language") as Button).text, "按鈕上要顯示現在的語言")
	for i in names.size() - 1:
		await _press(t, JOY_BUTTON_A)
	t.check(TranslationServer.get_locale() == before, "一直按要輪回原本的語言")
	await _press(t, JOY_BUTTON_B)
	t.check(not menu.visible and not tree.paused, "按 B 要關掉選單、繼續遊戲")
	for key: Key in [KEY_ESCAPE, KEY_P]:
		for on: bool in [true, false]:
			await _tap(t, key)
			t.check(menu.visible == on and tree.paused == on, "按 %s 要%s選單，一下只能動一次" % [OS.get_keycode_string(key), "打開" if on else "關掉"])

func _focus(t) -> String:
	var c: Control = t.get_viewport().gui_get_focus_owner()
	return "" if c == null else str(c.name)

func _tap(t, key: Key) -> void:
	for down: bool in [true, false]:
		var event := InputEventKey.new()
		event.keycode = key
		event.physical_keycode = key
		event.pressed = down
		Input.parse_input_event(event)
		await t.frames(3)

func _press(t, index: JoyButton) -> void:
	for down: bool in [true, false]:
		var event := InputEventJoypadButton.new()
		event.button_index = index
		event.pressed = down
		Input.parse_input_event(event)
		await t.frames(3)
