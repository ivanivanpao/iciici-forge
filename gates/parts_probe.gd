extends SceneTree
## 約定檢查用：把場景打開，看它有沒有約定寫的方法和訊號，印出 PROBE {json}。由 game_gate.py 放進遊戲的檢查執行，用完拿掉。
## 參數是一個 JSON 檔：[{part, who, scene, methods, signals}]

func _init() -> void:
	var out := []
	for x: Dictionary in JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0])):
		out.append({"part": x["part"], "who": x["who"], "bad": _look(x)})
	print("PROBE ", JSON.stringify(out))
	quit()

func _look(x: Dictionary) -> Array:
	var path := "res://" + str(x["scene"])
	var scene := load(path) as PackedScene if ResourceLoader.exists(path) else null
	if scene == null:
		return [["scene", x["scene"]]]
	var node := scene.instantiate()
	var bad := []
	var have := {}
	for m in node.get_method_list():
		have[m["name"]] = m
	for m: Dictionary in x["methods"]:
		if not have.has(m["name"]):
			bad.append(["method", m["name"]])
			continue
		var h: Dictionary = have[m["name"]]
		var types: Array = h["args"].map(_type)
		if types.size() < m["args"].size() or types.size() - h["default_args"].size() > m["args"].size():
			bad.append(["args", m["name"], m["args"].size(), types.size()])
		elif not _same(m["args"], types):
			bad.append(["arg_types", m["name"], ", ".join(m["args"]), ", ".join(types)])
		if _type(h["return"], true) != m["returns"]:
			bad.append(["returns", m["name"], m["returns"], _type(h["return"], true)])
	var signals := {}
	for s in node.get_signal_list():
		signals[s["name"]] = s["args"].map(_type)
	for s: Dictionary in x["signals"]:
		if not signals.has(s["name"]):
			bad.append(["signal", s["name"]])
		elif signals[s["name"]].size() != s["args"].size():
			bad.append(["signal_args", s["name"], s["args"].size(), signals[s["name"]].size()])
		elif not _same(s["args"], signals[s["name"]]):
			bad.append(["signal_types", s["name"], ", ".join(s["args"]), ", ".join(signals[s["name"]])])
	node.free()
	return bad

func _same(want: Array, types: Array) -> bool:
	for i in want.size():
		if want[i] != types[i]:
			return false
	return true

## 型別的名稱，跟程式裡寫的一樣：int、Vector3、Node3D；沒寫型別的是 Variant，什麼都不回傳是 void
func _type(p: Dictionary, back := false) -> String:
	if p["type"] == TYPE_NIL:
		return "void" if back and not p["usage"] & PROPERTY_USAGE_NIL_IS_VARIANT else "Variant"
	return str(p["class_name"]) if p["type"] == TYPE_OBJECT and str(p["class_name"]) != "" else type_string(p["type"])
