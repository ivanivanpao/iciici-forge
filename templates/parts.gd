extends RefCounted
## 拿別的部分來用的地方（工具放的，AI 不能改）。遊戲分成好幾個計畫、而且計畫之間有約定時才有這個檔案。
##   const Parts := preload("res://core/parts.gd")
##   var tower := Parts.create("stack.tower")
## 名稱是「計畫代號.約定代號」。平常拿到真的；工具打開試玩場、加上 --stand-ins=<代號> 時，拿到那個試玩場自己的替身。
## 只有試玩場、主場景和測試可以用它；其他程式要的東西，由它們交進去（setup()、@export 或 signal）。

const LIST := "res://core/parts.json"

static func create(part: String) -> Node:
	var path := scene_of(part)
	var scene := load(path) as PackedScene if path != "" and ResourceLoader.exists(path) else null
	if scene == null:
		push_error("拿不到「%s」：%s" % [part, path if path != "" else "約定裡沒有這一項"])
		return Node.new()
	return scene.instantiate()

## 這次會拿到哪一個場景。--stand-ins=foe 是全部用 foe 的替身；--stand-ins=foe:stack.tower,body.hero 是只有列出來的用替身
static func scene_of(part: String) -> String:
	var all: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(LIST))
	if not all.has(part):
		return ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--stand-ins="):
			var want := a.trim_prefix("--stand-ins=").split(":")
			if want.size() == 1 or part in want[1].split(","):
				return "res://playgrounds/%s/stand_ins/%s.tscn" % [want[0], part.replace(".", "_")]
	return "res://" + str(all[part]["scene"])
