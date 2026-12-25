extends Node
## 玩家的設定（語言…），存在 user://settings.json。遊戲進度請照這個寫法另外開一個系統、另外存一個檔案。

const VERSION := 1                               # 內容的格式改了就加 1，並在 _upgrades 多加一個升級函式（見 core/save_file.gd）

var path := "user://settings.json"
var _upgrades: Array[Callable] = []
var _data: Dictionary = {}

func start() -> void:
	_data = _file().read()

func value(key: String, default: Variant) -> Variant:
	return _data.get(key, default)

func change(key: String, to: Variant) -> void:
	if _data.get(key) != to:
		_data[key] = to
		_file().write(_data)

func _file() -> SaveFile:
	return SaveFile.new(path, VERSION, _upgrades)
