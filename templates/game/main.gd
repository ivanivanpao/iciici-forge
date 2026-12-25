extends Node3D
## 主場景：只做組裝，把各個物件和系統接起來。遊戲規則請放 systems/，遊戲物件放 entities/，介面放 ui/。

const GameScreen := preload("res://systems/screen.gd")
const Language := preload("res://systems/language.gd")
const Pause := preload("res://systems/pause.gd")
const PauseMenu := preload("res://ui/pause_menu.gd")
const Settings := preload("res://systems/settings.gd")

@onready var _screen: GameScreen = $Screen
@onready var _settings: Settings = $Settings
@onready var _language: Language = $Language
@onready var _pause: Pause = $Pause
@onready var _menu: PauseMenu = $PauseMenu

func _ready() -> void:
	_settings.start()
	_language.start(_settings.value("locale", ""))
	_language.changed.connect(func(locale: String) -> void: _settings.change("locale", locale))
	_pause.changed.connect(_menu.open)
	_menu.resume_pressed.connect(func() -> void: _pause.set_paused(false))
	_menu.language_pressed.connect(_language.next)
	_menu.fullscreen_pressed.connect(_screen.toggle)
	_menu.quit_pressed.connect(func() -> void: get_tree().quit())
	_screen.switched.connect(_menu.show_fullscreen)
	_screen.start(OS.has_feature("template"))      # template：匯出的遊戲才有，一打開就是全螢幕
	print("BOOT_OK")      # 啟動完成的標記，關卡靠它判斷遊戲有沒有開起來
