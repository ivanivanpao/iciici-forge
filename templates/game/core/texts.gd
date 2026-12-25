class_name Texts
extends RefCounted
## 語言表 texts/texts.csv：把表裡的字交給 Godot 的翻譯系統，之後照 Godot 的方式用 tr("代號")，介面的 text 直接填代號也會自動翻。
## 一列一句：第一欄是代號，後面一欄一種語言，可以用 Excel 打開。{name} 這種括號會換成實際內容，每種語言都要有。
## 整欄空白的語言代表還沒翻，遊戲裡選不到；要加一種語言，就把那一欄從 LANGUAGE_NAME 開始填滿。
## 為什麼不用 Godot 的 CSV 匯入：它產生的翻譯檔不進版控，專案第一次打開時找不到，會印出錯誤訊息。

const TABLE := "res://texts/texts.csv"
const NAME_KEY := "LANGUAGE_NAME"                # 這種語言自己的名稱，例如 English

static var _names: Dictionary = {}               # 選得到的語言：{"zh_TW": "繁體中文"}，順序照表

## 把語言表交給 Godot。重複呼叫沒關係，只會讀一次
static func install() -> void:
	if not _names.is_empty():
		return
	var file := FileAccess.open(TABLE, FileAccess.READ)
	if file == null:
		push_error("讀不到語言表：" + TABLE)
		return
	var head := file.get_csv_line()
	var made: Array[Translation] = []
	for i in range(1, head.size()):
		var t := Translation.new()
		t.locale = head[i].strip_edges()
		made.append(t)
	while not file.eof_reached():
		var row := file.get_csv_line()
		for i in range(1, mini(row.size(), head.size())):
			if row[i] != "":
				made[i - 1].add_message(row[0], row[i].c_unescape())
	for t in made:
		if t.get_message_count() > 0:
			TranslationServer.add_translation(t)
			_names[t.locale] = String(t.get_message(NAME_KEY))

## 選得到的語言和它的名稱：{"zh_TW": "繁體中文", "en": "English"}
static func languages() -> Dictionary:
	install()
	return _names
