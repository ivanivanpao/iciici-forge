extends GutTest
## 存檔：版本號、舊存檔升級、壞掉時用備份。改了存檔的格式，要在這裡加「以前的版本讀得進來」的測試。

var _path := ""

func before_each() -> void:
	_path = "user://test-save-%d.json" % Time.get_ticks_usec()

func after_each() -> void:
	for f in DirAccess.get_files_at("user://"):
		if f.begins_with(_path.get_file()):
			DirAccess.remove_absolute("user://" + f)

## 直接寫檔案，模擬以前的版本或壞掉的存檔
func _put(text: String, more := "") -> void:
	var file := FileAccess.open(_path + more, FileAccess.WRITE)
	file.store_string(text)
	file.close()

func _text(more := "") -> String:
	return FileAccess.get_file_as_string(_path + more) if FileAccess.file_exists(_path + more) else ""

## 測試用的升級：第 1 版只有 gold；第 2 版改名成 coins；第 3 版改成放在 bag 裡
func _from_1(d: Dictionary) -> Dictionary:
	return {"coins": d["gold"]}

func _from_2(d: Dictionary) -> Dictionary:
	return {"bag": {"coins": d["coins"]}}

func test_no_save_yet() -> void:
	var file := SaveFile.new(_path)
	assert_eq(file.read(), {})
	assert_eq(file.state, SaveFile.EMPTY)

func test_what_is_written_comes_back() -> void:
	var data := {"name": "蟹蟹\n\"A\"", "hp": 7, "speed": 0.1, "done": true, "list": [1, {"a": null}]}
	assert_true(SaveFile.new(_path).write(data))
	var file := SaveFile.new(_path)
	assert_eq_deep(file.read(), {"name": "蟹蟹\n\"A\"", "hp": 7.0, "speed": 0.1, "done": true, "list": [1.0, {"a": null}]})
	assert_eq(file.state, SaveFile.LOADED)
	assert_string_contains(_text(), "\"schema_version\": 1")

func test_old_save_is_upgraded_step_by_step() -> void:
	_put('{"schema_version": 1, "data": {"gold": 5}}')
	var file := SaveFile.new(_path, 3, [_from_1, _from_2])
	assert_eq_deep(file.read(), {"bag": {"coins": 5.0}})
	_put('{"schema_version": 2, "data": {"coins": 6}}')
	assert_eq_deep(file.read(), {"bag": {"coins": 6.0}})
	file.write({"bag": {"coins": 6}})
	assert_string_contains(_text(), "\"schema_version\": 3")
	assert_string_contains(_text(".v2"), "\"coins\": 6", "升級之前的原檔要留著")

func test_broken_save_uses_the_backup() -> void:
	var file := SaveFile.new(_path)
	file.write({"level": 1})
	file.write({"level": 2})
	_put('{"schema_version": 1, "data": {"lev')       # 寫到一半就斷電
	assert_eq_deep(file.read(), {"level": 1.0})
	assert_eq(file.state, SaveFile.RECOVERED)
	assert_string_contains(_text(".broken"), "lev", "壞掉的那一份要留著")
	file.write({"level": 3})
	assert_string_contains(_text(".bak"), "\"level\": 1", "壞掉的不能蓋掉好的備份")
	assert_eq_deep(file.read(), {"level": 3.0})

func test_missing_save_with_a_backup_is_recovered() -> void:
	_put('{"schema_version": 1, "data": {"level": 4}}', ".bak")
	var file := SaveFile.new(_path)
	assert_eq_deep(file.read(), {"level": 4.0})
	assert_eq(file.state, SaveFile.RECOVERED)

func test_everything_broken_starts_over_without_crashing() -> void:
	for text: String in ["", "[]", "{}", '{"schema_version": 0, "data": {}}', '{"schema_version": "1", "data": {}}', '{"schema_version": 1, "data": 3}']:
		_put(text)
		_put("x", ".bak")
		var file := SaveFile.new(_path)
		assert_eq(file.read(), {}, text)
		assert_eq(file.state, SaveFile.LOST, text)

func test_save_from_a_newer_game_is_kept() -> void:
	_put('{"schema_version": 9, "data": {"level": 99}}')
	var file := SaveFile.new(_path, 2, [_from_1])
	assert_eq(file.read(), {})
	assert_eq(file.state, SaveFile.NEWER)
	file.write({"level": 1})
	assert_string_contains(_text(".v9"), "99", "玩家換回舊版遊戲，新版的進度不能被蓋掉")

func test_what_cannot_be_saved_is_named() -> void:
	assert_eq(SaveFile.problem({"a": [1, "x", {"b": 2.5}]}), "")
	assert_string_contains(SaveFile.problem({"a": [Vector3.ONE]}), "data.a[0]")
	assert_string_contains(SaveFile.problem({"a": {1: 2}}), "data.a")
	assert_string_contains(SaveFile.problem({"a": NAN}), "data.a")
	assert_string_contains(SaveFile.problem({"seed": 1 << 60}), "data.seed")
