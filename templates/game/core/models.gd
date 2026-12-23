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

## 播放模型的動作，例如 Models.play($Hero, "walk")。node 是 create() 的結果，或場景裡的 ModelSlot。
## 名稱照接合規格的 animations；循環的會一直播，播過的動作再叫一次不會從頭開始。
## 回傳 AnimationPlayer：等它播完可以寫 await Models.play($Hero, "wave").animation_finished
func play(node: Node, clip: String, blend := 0.2) -> AnimationPlayer:
	var p := player(node)
	if p == null:
		push_error("這個模型沒有動作：" + str(node.name))
	elif not p.has_animation(clip):
		push_error("模型 %s 沒有動作「%s」，有的是：%s" % [node.name, clip, ", ".join(p.get_animation_list())])
	else:
		p.play(clip, blend)
	return p

## 模型的 AnimationPlayer；沒有動作的模型是 null
func player(node: Node) -> AnimationPlayer:
	if node is AnimationPlayer:
		return node
	var found := node.find_children("*", "AnimationPlayer", true, false)
	return found[0] if found.size() > 0 else null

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
	if c.get("animations", {}):
		root.add_child(_fake_clips(c["animations"]))
	return root

## 方塊用的假動作：名稱、長度、要不要循環跟接合規格一樣，內容是空的，所以「揮手播完才能走路」這種程式可以先寫
func _fake_clips(clips: Dictionary) -> AnimationPlayer:
	var lib := AnimationLibrary.new()
	for n: String in clips:
		var a := Animation.new()
		a.length = (clips[n]["seconds"][0] + clips[n]["seconds"][1]) / 2.0
		a.loop_mode = Animation.LOOP_LINEAR if clips[n]["loop"] else Animation.LOOP_NONE
		lib.add_animation(n, a)
	var p := AnimationPlayer.new()
	p.name = "AnimationPlayer"
	p.add_animation_library("", lib)
	return p
