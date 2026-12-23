extends GutTest
## 單元測試的最小範例。AI 每做一個新功能，要在 test/unit/ 或 test/scenarios/ 加測試。

func test_main_scene_can_be_created() -> void:
	var scene := load("res://main.tscn") as PackedScene
	assert_not_null(scene, "main.tscn 載入失敗")
	assert_true(scene.can_instantiate(), "main.tscn 不能建立")
