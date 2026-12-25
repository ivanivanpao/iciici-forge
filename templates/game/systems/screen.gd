extends Node
## 全螢幕和視窗的切換：F11 切換、Esc 離開全螢幕、按最大化也直接變成全螢幕（不會留下 Windows 的標題列）。
## 介面要顯示現在的狀態，就聽 switched；要做切換按鈕，就呼叫 toggle()。

signal switched(full: bool)                   # 視窗狀態可能變了；full 是現在是不是全螢幕

## exported：匯出的遊戲一打開就是全螢幕；用編輯器執行、試玩、檢查、截圖時先維持視窗
func start(exported: bool) -> void:
	# 等視窗自己的變化處理完再看狀態，不在通知途中又改一次視窗
	get_window().size_changed.connect(func() -> void: refresh.call_deferred())
	if exported:
		enter()

func is_full() -> bool:
	return _read_mode() in [Window.MODE_FULLSCREEN, Window.MODE_EXCLUSIVE_FULLSCREEN]

func toggle() -> void:
	if is_full():
		leave()
	else:
		enter()

func enter() -> void:
	# 先從最大化還原，系統才不會記成「離開全螢幕要回到最大化」，又跳回全螢幕
	if _read_mode() == Window.MODE_MAXIMIZED:
		_write_mode(Window.MODE_WINDOWED)
	_write_mode(Window.MODE_EXCLUSIVE_FULLSCREEN)      # MODE_FULLSCREEN 在 Windows 會留一條 1 像素的邊
	switched.emit(is_full())

func leave() -> void:
	if not is_full():
		return
	_write_mode(Window.MODE_WINDOWED)
	_center_window()
	switched.emit(is_full())

## 視窗大小變了：玩家按了最大化就改成全螢幕，其他情況只通知現在的狀態
func refresh() -> void:
	if _read_mode() == Window.MODE_MAXIMIZED:
		enter()
	else:
		switched.emit(is_full())

func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("fullscreen"):
		toggle()
	elif event is InputEventKey and event.is_action_pressed("ui_cancel"):      # 只認鍵盤的 Esc：手把的取消鍵（B）玩的時候常用，不能一按就離開全螢幕
		leave()

# 下面三個是唯一碰到真正視窗的地方；單元測試沒有視窗，會換成假的

func _read_mode() -> Window.Mode:
	return get_window().mode

func _write_mode(mode: Window.Mode) -> void:
	get_window().mode = mode

## 回到 project.godot 設定的視窗大小，放在螢幕中間
func _center_window() -> void:
	get_window().size = Vector2i(ProjectSettings.get_setting("display/window/size/viewport_width"), ProjectSettings.get_setting("display/window/size/viewport_height"))
	get_window().move_to_center()
