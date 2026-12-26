extends GutTest
## 按鍵：常用的動作鍵盤和手把都能用；取消鍵（Esc、B）不會離開全螢幕。沒有真的手把，用模擬的按鍵事件測。

class FakeScreen extends "res://systems/screen.gd":
	var now: Window.Mode = Window.MODE_EXCLUSIVE_FULLSCREEN

	func _read_mode() -> Window.Mode:
		return now

	func _write_mode(mode: Window.Mode) -> void:
		now = mode

	func _center_window() -> void:
		pass

func _key(code: Key) -> InputEventKey:
	var event := InputEventKey.new()
	event.physical_keycode = code
	event.pressed = true
	return event

func _button(index: JoyButton) -> InputEventJoypadButton:
	var event := InputEventJoypadButton.new()
	event.button_index = index
	event.pressed = true
	return event

func _stick(axis: JoyAxis, value: float) -> InputEventJoypadMotion:
	var event := InputEventJoypadMotion.new()
	event.axis = axis
	event.axis_value = value
	return event

func test_common_actions_work_with_keyboard_and_gamepad() -> void:
	var table := {
		"move_left": [_key(KEY_A), _key(KEY_LEFT), _button(JOY_BUTTON_DPAD_LEFT), _stick(JOY_AXIS_LEFT_X, -1.0)],
		"move_right": [_key(KEY_D), _key(KEY_RIGHT), _button(JOY_BUTTON_DPAD_RIGHT), _stick(JOY_AXIS_LEFT_X, 1.0)],
		"move_up": [_key(KEY_W), _key(KEY_UP), _button(JOY_BUTTON_DPAD_UP), _stick(JOY_AXIS_LEFT_Y, -1.0)],
		"move_down": [_key(KEY_S), _key(KEY_DOWN), _button(JOY_BUTTON_DPAD_DOWN), _stick(JOY_AXIS_LEFT_Y, 1.0)],
		"ui_accept": [_key(KEY_ENTER), _key(KEY_SPACE), _button(JOY_BUTTON_A)],
		"ui_cancel": [_key(KEY_ESCAPE), _button(JOY_BUTTON_B)],
		"pause": [_key(KEY_ESCAPE), _key(KEY_P), _button(JOY_BUTTON_START)],
	}
	for action: String in table:
		for event: InputEvent in table[action]:
			assert_true(event.is_action_pressed(action), "%s 要能用 %s" % [action, event.as_text()])

func test_cancel_does_not_leave_fullscreen() -> void:
	var screen := FakeScreen.new()
	add_child_autofree(screen)
	screen._unhandled_input(_button(JOY_BUTTON_B))
	assert_true(screen.is_full())
	screen._unhandled_input(_key(KEY_ESCAPE))
	assert_true(screen.is_full(), "Esc 是暫停，全螢幕只用 F11 或暫停選單切換")
	screen._unhandled_input(_key(KEY_F11))
	assert_false(screen.is_full())
