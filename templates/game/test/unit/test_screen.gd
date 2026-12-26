extends GutTest
## 全螢幕：F11、最大化各自會變成哪種視窗狀態。
## 檢查時沒有真的視窗，所以把碰視窗的三個函式換成假的，按鍵事件和規則是真的。

const FULL := Window.MODE_EXCLUSIVE_FULLSCREEN
const WINDOWED := Window.MODE_WINDOWED

class FakeScreen extends "res://systems/screen.gd":
	var now: Window.Mode = Window.MODE_WINDOWED
	var written: Array[Window.Mode] = []
	var centered := 0

	func _read_mode() -> Window.Mode:
		return now

	func _write_mode(mode: Window.Mode) -> void:
		now = mode
		written.append(mode)

	func _center_window() -> void:
		centered += 1

var _screen: FakeScreen

func before_each() -> void:
	_screen = FakeScreen.new()
	add_child_autofree(_screen)
	watch_signals(_screen)

func _key(code: Key, echo := false) -> void:
	var event := InputEventKey.new()
	event.keycode = code
	event.physical_keycode = code
	event.pressed = true
	event.echo = echo
	_screen._unhandled_input(event)

func test_f11_switches_back_and_forth() -> void:
	_key(KEY_F11)
	assert_eq(_screen.now, FULL)
	assert_signal_emitted_with_parameters(_screen, "switched", [true])
	_key(KEY_F11, true)
	assert_eq(_screen.now, FULL, "按住 F11 不放不能一直切換")
	_key(KEY_F11)
	assert_eq(_screen.now, WINDOWED)
	assert_eq(_screen.centered, 1, "回到視窗時要還原大小並置中")
	assert_signal_emitted_with_parameters(_screen, "switched", [false])

func test_esc_does_not_change_the_window() -> void:
	_key(KEY_ESCAPE)
	assert_eq(_screen.written.size(), 0, "視窗時按 Esc 沒有作用")
	_key(KEY_F11)
	_key(KEY_ESCAPE)
	assert_eq(_screen.now, FULL, "Esc 是暫停，不能離開全螢幕")
	_key(KEY_F11)
	assert_eq(_screen.now, WINDOWED)
	assert_eq(_screen.centered, 1)

func test_maximize_becomes_fullscreen_and_does_not_bounce_back() -> void:
	_screen.now = Window.MODE_MAXIMIZED
	_screen.refresh()
	assert_eq(_screen.written, [WINDOWED, FULL] as Array[Window.Mode], "要先還原再全螢幕，系統才不會記住最大化")
	_key(KEY_F11)
	_screen.refresh()
	assert_eq(_screen.now, WINDOWED, "離開全螢幕後不能又跳回去")

func test_window_size_change_is_noticed() -> void:
	_screen.start(false)
	_screen.now = Window.MODE_MAXIMIZED
	get_window().size_changed.emit()
	await wait_physics_frames(2)
	assert_eq(_screen.now, FULL, "視窗大小一變，就要發現玩家按了最大化")

func test_only_the_exported_game_starts_in_fullscreen() -> void:
	_screen.start(false)
	assert_eq(_screen.written.size(), 0, "用編輯器執行、檢查、截圖時維持視窗")
	_screen.start(true)
	assert_eq(_screen.now, FULL)
