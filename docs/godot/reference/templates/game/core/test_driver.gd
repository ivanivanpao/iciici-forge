extends Node
## 情境測試驅動（Autoload 名稱：TestDriver）。沒有 --scenario 參數時什麼都不做；正式版也不會啟動。
## 情境檔：extends RefCounted，並有 func run(t) -> void，用 t.check(條件, 說明) 檢查。

var checks_run := 0
var failures: Array[String] = []

func _ready() -> void:
	if not OS.is_debug_build():
		return
	var scenario := ""
	var shot := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--scenario="): scenario = a.trim_prefix("--scenario=")
		if a.begins_with("--shot="): shot = a.trim_prefix("--shot=")
	if scenario != "":
		_run(scenario, shot)

func check(ok: bool, msg: String) -> void:
	checks_run += 1
	if not ok:
		failures.append(msg)

func frames(n: int) -> void:
	for i in n:
		await get_tree().physics_frame

func scene() -> Node:
	return get_tree().current_scene

func _run(scenario: String, shot: String) -> void:
	await frames(5)
	if scenario == "__compile_all__":
		_compile_all("res://")
	else:
		await _run_file(scenario)
	if shot != "":
		await RenderingServer.frame_post_draw
		check(get_viewport().get_texture().get_image().save_png(shot) == OK, "截圖存檔失敗")
	print("RESULT checks=%d failures=%d" % [checks_run, failures.size()])
	for f in failures:
		print("FAIL: ", f)
	get_tree().quit(1 if failures.size() > 0 or checks_run == 0 else 0)

func _run_file(scenario: String) -> void:
	for dir: String in ["res://acceptance/", "res://test/scenarios/"]:
		if ResourceLoader.exists(dir + scenario + ".gd"):
			var script := load(dir + scenario + ".gd") as GDScript
			if script == null or not script.can_instantiate():
				failures.append("情境檔無法編譯：" + scenario)
				return
			await script.new().run(self)
			return
	failures.append("找不到情境：" + scenario)

func _compile_all(dir: String) -> void:
	for f in DirAccess.get_files_at(dir):
		if f.ends_with(".gd"):
			var s := load(dir.path_join(f)) as GDScript
			check(s != null and s.can_instantiate(), "腳本無法編譯：" + dir.path_join(f))
	for d in DirAccess.get_directories_at(dir):
		if d != "addons" and not d.begins_with("."):
			_compile_all(dir.path_join(d))
