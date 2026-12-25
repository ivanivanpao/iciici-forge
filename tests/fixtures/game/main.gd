extends Node3D
## 流程測試用的最小場景：按空白鍵，標籤的次數加一。

const Counter = preload("res://counter.gd")
var counter := Counter.new()

func _ready() -> void:
	$Camera.look_at(Vector3(0, 2, 0))
	_show()
	print("BOOT_OK")

func _physics_process(_d: float) -> void:
	if Input.is_action_just_pressed("interact"):
		counter.add()
		_show()

func _show() -> void:
	$UI/Label.text = "count: %d" % counter.value      # 不翻：測試用的小遊戲
