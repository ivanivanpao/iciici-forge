extends SceneTree
## 印出 Godot 和它用到的第三方元件的授權文字，匯出時寫進 CREDITS.txt。Godot 要求遊戲要附上這些。

func _init() -> void:
	print("LICENSE_BEGIN")
	print("Godot Engine ", Engine.get_version_info()["string"], " — https://godotengine.org/license\n")
	print(Engine.get_license_text())
	print("\n---- Third-party components used by Godot Engine ----\n")
	for c: Dictionary in Engine.get_copyright_info():
		print(c["name"])
		for p: Dictionary in c["parts"]:
			for line: String in p["copyright"]:
				print("  (c) ", line)
			print("  License: ", p["license"])
	print("\n---- License texts ----\n")
	var texts := Engine.get_license_info()
	for k: String in texts:
		print("== ", k, " ==\n", texts[k], "\n")
	print("LICENSE_END")
	quit()
