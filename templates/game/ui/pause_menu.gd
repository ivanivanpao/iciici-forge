extends CanvasLayer
## 暫停選單：只負責顯示和回報按了什麼，實際的動作由 main.gd 接到各個系統。
## 鍵盤、滑鼠、手把都能操作：打開時要有一個按鈕拿到焦點（grab_focus），方向鍵和手把才有東西可以選。新的選單也要這樣做。

signal resume_pressed
signal language_pressed
signal fullscreen_pressed
signal quit_pressed

@onready var _resume: Button = %Resume
@onready var _language: Button = %Language
@onready var _fullscreen: Button = %Fullscreen

func _ready() -> void:
	_resume.pressed.connect(resume_pressed.emit)
	_language.pressed.connect(language_pressed.emit)
	_fullscreen.pressed.connect(fullscreen_pressed.emit)
	(%Quit as Button).pressed.connect(quit_pressed.emit)
	_refresh()

func open(on: bool) -> void:
	visible = on
	if on:
		_resume.grab_focus()

func show_fullscreen(full: bool) -> void:
	_fullscreen.text = "MENU_WINDOWED" if full else "MENU_FULLSCREEN"

func _notification(what: int) -> void:
	if what == NOTIFICATION_TRANSLATION_CHANGED and is_node_ready():
		_refresh()

## 只填代號的文字，換語言時 Godot 會自己換；用 tr() 組出來的要自己重組
func _refresh() -> void:
	_language.text = tr("MENU_LANGUAGE").format({"name": tr(Texts.NAME_KEY)})

func _unhandled_input(event: InputEvent) -> void:
	if visible and event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()      # Esc 也是暫停鍵：不攔下來，同一下又會把選單打開
		resume_pressed.emit()
