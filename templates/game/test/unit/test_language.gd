extends GutTest
## 語言：選哪一種、換了記得住、每種語言的字型顯示得出表裡的字。

const Language := preload("res://systems/language.gd")
const Settings := preload("res://systems/settings.gd")

var _language: Language
var _before := ""

func before_each() -> void:
	_before = TranslationServer.get_locale()
	_language = Language.new()
	add_child_autofree(_language)

func after_each() -> void:
	_language.start(_before)

func test_picks_the_closest_language() -> void:
	assert_eq(_language.closest("zh_HK"), "zh_TW")
	assert_eq(_language.closest("en_GB"), "en")
	assert_eq(_language.closest("fr"), "en", "沒有的語言用英文")

func test_starts_with_what_the_player_chose() -> void:
	TranslationServer.set_locale("zh_TW")
	_language.start("en")
	assert_eq(tr("MENU_RESUME"), "Resume")
	_language.start("")
	assert_eq(tr("MENU_RESUME"), "Resume", "沒選過就不變")

func test_next_goes_through_every_language() -> void:
	var all: Array = Texts.languages().keys()
	assert_has(all, "zh_TW")
	assert_has(all, "en")
	_language.start(all[0])
	watch_signals(_language)
	for i in all.size():
		_language.next()
		assert_eq(_language.current(), all[(i + 1) % all.size()])
	assert_signal_emit_count(_language, "changed", all.size())

func test_choice_is_remembered() -> void:
	var a := Settings.new()
	a.path = "user://test-settings-%d.json" % Time.get_ticks_usec()
	a.start()
	assert_eq(a.value("locale", ""), "")
	a.change("locale", "en")
	var b := Settings.new()
	b.path = a.path
	b.start()
	assert_eq(b.value("locale", ""), "en")
	DirAccess.remove_absolute(a.path)
	a.free()
	b.free()

## 範本預留的五種語言都要試，包括還沒翻的：用各地常用的字和標點
func test_fonts_can_show_all_five_languages() -> void:
	var samples := {"zh_TW": "繁體中文讓螃蟹撿垃圾，「開始」！", "zh_CN": "简体中文让螃蟹捡垃圾，“开始”！", "en": "The quick brown fox – “OK”!", "ja": "日本語のゴミ拾い、はじめる！", "ko": "한국어 쓰레기 줍기, 시작!"}
	for locale: String in samples:
		_language._apply(locale)
		assert_eq(_missing(samples[locale]), "", "%s 的字型缺字" % locale)

## 換語言時，畫面上的字真的要換成那一套字型
func test_text_on_screen_uses_the_font_of_the_language() -> void:
	var label := Label.new()
	add_child_autofree(label)
	for locale: String in Language.FONTS:
		_language._apply(locale)
		var used := label.get_theme_font("font")
		assert_eq(used.base_font, Language.FONTS[locale], locale)
		assert_eq(used.get_font_name(), Language.FONTS[locale].get_font_name(), locale)

func test_fonts_can_show_the_language_table() -> void:
	for locale: String in Texts.languages():
		_language.start(locale)
		for key in TranslationServer.get_translation_object(locale).get_message_list():
			assert_eq(_missing(tr(key)), "", "%s 的 %s 缺字" % [locale, key])

func _missing(text: String) -> String:
	var out := ""
	for i in text.length():
		if text.unicode_at(i) > 32 and not _language.font.has_char(text.unicode_at(i)):
			out += text[i]
	return out
