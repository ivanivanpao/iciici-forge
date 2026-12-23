extends Node
## 遊戲唯一拿模型的地方（Autoload 名稱：Models）。
## 平常用已發布的 .glb；加上 --models=placeholder 就改用接合規格產生的方塊，所以模型還沒做好也能寫程式。

const DIR := "res://assets/models/"
var contracts: Dictionary = {}
var placeholder := false

func _init() -> void:
	placeholder = "--models=placeholder" in OS.get_cmdline_user_args()
	contracts = JSON.parse_string(FileAccess.get_file_as_string(DIR + "contracts.json"))

func create(model: String) -> Node3D:
	if not contracts.has(model):
		push_error("接合規格裡沒有這個模型：" + model)
		return Node3D.new()
	if placeholder:
		return _placeholder(contracts[model])
	var scene := load(DIR + model + "/model.glb") as PackedScene
	if scene == null:
		push_error("模型還沒發布或載入失敗：" + model)
		return Node3D.new()
	return scene.instantiate()

func _placeholder(c: Dictionary) -> Node3D:
	var root := Node3D.new()
	var lo := Vector3(c["bbox_min"][0], c["bbox_min"][1], c["bbox_min"][2])
	var hi := Vector3(c["bbox_max"][0], c["bbox_max"][1], c["bbox_max"][2])
	var mesh := MeshInstance3D.new()
	mesh.mesh = BoxMesh.new()
	mesh.mesh.size = hi - lo
	mesh.mesh.material = StandardMaterial3D.new()
	mesh.mesh.material.albedo_color = Color(0.9, 0.4, 0.8)
	mesh.position = (lo + hi) / 2.0
	root.add_child(mesh)
	if c.get("collision", false):
		var body := StaticBody3D.new()
		var shape := CollisionShape3D.new()
		shape.shape = BoxShape3D.new()
		shape.shape.size = hi - lo
		body.position = mesh.position
		body.add_child(shape)
		root.add_child(body)
	return root
