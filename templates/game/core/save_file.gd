class_name SaveFile
extends RefCounted
## 一份存檔。所有要存的東西都經過這裡，存檔才會有版本號、備份，舊的才讀得進來。用法（照 systems/settings.gd 寫）：
##   var file := SaveFile.new("user://progress.json", 2, [_from_1])      # 現在是第 2 版；_from_1 把第 1 版的內容改成第 2 版
##   var data := file.read()                                             # 沒有存檔就是空的 {}；file.state 說明是哪一種情況
##   file.write({"level": 3})                                            # 回傳有沒有存成功
## 內容的格式改了（改名、搬位置、換單位），版本就加 1，並在後面多加一個升級函式；以前的升級函式永遠留著。只是多一個欄位時，讀的時候給預設值就好。
## 內容只能是數字、文字、是非、陣列、用文字當鍵的字典。讀回來的數字都是小數（3 會變成 3.0），要整數就寫 int(…)。
## 旁邊會有的檔案：.bak 上一次存的；.broken 壞掉的那一份；.v1 升級之前的原檔。

enum { EMPTY, LOADED, RECOVERED, LOST, NEWER }   # 沒有存檔、正常、壞了但用備份救回來、壞了也救不回來、比這一版遊戲還新

var state := EMPTY
var _path := ""
var _version := 1
var _upgrades: Array[Callable] = []

func _init(path: String, version := 1, upgrades: Array[Callable] = []) -> void:
	_path = path
	_version = version
	_upgrades = upgrades
	if upgrades.size() != version - 1:
		push_error("存檔 %s 是第 %d 版，要有 %d 個升級函式，現在是 %d 個" % [path, version, version - 1, upgrades.size()])

func read() -> Dictionary:
	state = EMPTY
	for path: String in [_path, _path + ".bak"]:
		if not FileAccess.file_exists(path):
			continue
		var box := _open(path)
		if box.is_empty():
			push_warning("存檔壞了：" + path)
			DirAccess.copy_absolute(path, _path + ".broken")
			state = LOST
			continue
		var from := int(box["schema_version"])
		if from > _version:
			push_warning("存檔 %s 是第 %d 版，這一版遊戲只認得到第 %d 版" % [path, from, _version])
			state = NEWER
			return {}
		var data: Dictionary = box["data"]
		for i in range(from - 1, _version - 1):
			data = _upgrades[i].call(data)
		state = LOADED if path == _path else RECOVERED
		return data
	return {}

## 先寫到旁邊的暫存檔，確認讀得回來才換上去：寫到一半斷電、硬碟滿了，原本的存檔都還在
func write(data: Dictionary) -> bool:
	var bad := problem(data)
	if bad != "":
		push_error("存檔 %s 沒有存：%s" % [_path, bad])
		return false
	var text := JSON.stringify({"schema_version": _version, "data": data}, "\t", false, true)
	var file := FileAccess.open(_path + ".tmp", FileAccess.WRITE)
	if file != null:
		file.store_string(text)
		file.close()
	if FileAccess.get_file_as_string(_path + ".tmp") != text:
		push_warning("存檔寫不進去：" + _path)
		return false
	var old: Dictionary = _open(_path) if FileAccess.file_exists(_path) else {}
	if not old.is_empty():                       # 現在這一份是壞的就不拿去當備份，免得蓋掉好的
		if int(old["schema_version"]) != _version:
			DirAccess.copy_absolute(_path, "%s.v%d" % [_path, int(old["schema_version"])])
		DirAccess.rename_absolute(_path, _path + ".bak")
	return DirAccess.rename_absolute(_path + ".tmp", _path) == OK

## 內容裡不能存的東西；都可以存就是空字串
static func problem(value: Variant, where := "data") -> String:
	match typeof(value):
		TYPE_NIL, TYPE_BOOL, TYPE_STRING, TYPE_STRING_NAME:
			return ""
		TYPE_INT:
			return "" if absi(value) < 1 << 53 else where + " 的整數太大，讀回來會變，請改存成文字"      # 不翻：給開發者看的
		TYPE_FLOAT:
			return "" if is_finite(value) else where + " 不是正常的數字"      # 不翻：給開發者看的
		TYPE_ARRAY:
			for i in (value as Array).size():
				var bad := problem(value[i], "%s[%d]" % [where, i])
				if bad != "":
					return bad
			return ""
		TYPE_DICTIONARY:
			for key: Variant in value:
				if not (key is String or key is StringName):
					return "%s 的鍵 %s 不是文字" % [where, key]      # 不翻：給開發者看的
				var bad := problem(value[key], "%s.%s" % [where, key])
				if bad != "":
					return bad
			return ""
	return "%s 是 %s，不能直接存，請拆成數字或文字" % [where, type_string(typeof(value))]      # 不翻：給開發者看的

## 打開並確認格式對；壞掉就是空的 {}
func _open(path: String) -> Dictionary:
	var json := JSON.new()
	if json.parse(FileAccess.get_file_as_string(path)) != OK or not json.data is Dictionary:
		return {}
	var box: Dictionary = json.data
	var good: bool = box.get("schema_version") is float and box["schema_version"] >= 1.0 and box.get("data") is Dictionary
	return box if good else {}
