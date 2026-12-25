extends Node
## 遊戲的語言：一開始照玩家的電腦選，玩家換過就照玩家選的。字在 texts/texts.csv，由 core/texts.gd 讀進來。

signal changed(locale: String)                   # 玩家換了語言

## 每種語言用哪一套字型。同一個漢字在各地寫法不同，所以要分開。
## 現在這些 .tres 只寫字型的名稱，用玩家電腦上 Windows 內建的，遊戲裡沒有附字型檔。要附的話，把字型檔放進 assets/fonts/、記下來源和授權，再改這裡的路徑
const FONTS: Dictionary = {
	"zh_TW": preload("res://assets/fonts/zh_TW.tres"),
	"zh_CN": preload("res://assets/fonts/zh_CN.tres"),
	"en": preload("res://assets/fonts/en.tres"),
	"ja": preload("res://assets/fonts/ja.tres"),
	"ko": preload("res://assets/fonts/ko.tres"),
}

## 全遊戲的預設字型（project.godot 的 gui/theme/custom_font），換語言時換掉裡面那一套。
## 要跟 Godot 拿正在用的這一份：自己再 load 一次會拿到另一份，改了畫面不會變
var font: FontVariation = ThemeDB.get_default_theme().default_font

func _init() -> void:
	Texts.install()                              # 要比所有物件的 _ready 早，它們才翻得到字

## saved：玩家以前選的語言；沒選過是空字串，就用跟電腦最接近的
func start(saved: String) -> void:
	_apply(closest(saved if saved != "" else TranslationServer.get_locale()))

## 選得到的語言裡最接近的一種；都不像就用英文
func closest(locale: String) -> String:
	var best := "en"
	var score := 0
	for l: String in Texts.languages():
		var s := TranslationServer.compare_locales(locale, l)
		if s > score:
			best = l
			score = s
	return best

func current() -> String:
	return closest(TranslationServer.get_locale())

func use(locale: String) -> void:
	_apply(locale)
	changed.emit(locale)

## 換成下一種，給選單上的按鈕用
func next() -> void:
	var all: Array = Texts.languages().keys()
	use(all[(all.find(current()) + 1) % all.size()])

func _apply(locale: String) -> void:
	font.base_font = FONTS.get(locale, FONTS["en"])
	TranslationServer.set_locale(locale)
