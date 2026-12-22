class_name ModelSlot
extends Node3D
## 場景裡放模型的插槽：在 .tscn 放這個節點並填 model_name，不要直接引用 .glb。

@export var model_name := ""

func _ready() -> void:
	add_child(Models.create(model_name))
