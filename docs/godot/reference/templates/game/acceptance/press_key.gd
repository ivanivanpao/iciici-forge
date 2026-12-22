extends RefCounted
## 驗收情境（人類擁有，AI 不能改）：按一次鍵只加一次；模型在正確位置而且有碰撞。

func run(t) -> void:
	Input.action_press("interact")
	await t.frames(10)
	Input.action_release("interact")
	t.check(t.scene().get_node("UI/Label").text == "count: 1", "按一次鍵，次數應該是 1")
	var tower: Node3D = t.scene().get_node("Tower")
	t.check(tower.find_children("*", "MeshInstance3D", true, false).size() > 0, "看不到模型")
	var q := PhysicsRayQueryParameters3D.create(Vector3(10, 1, 0), Vector3(-10, 1, 0))
	var hit: Dictionary = tower.get_world_3d().direct_space_state.intersect_ray(q)
	t.check(not hit.is_empty(), "模型沒有碰撞")
	if not hit.is_empty():
		t.check(absf(hit["position"].x - 1.0) < 0.1, "碰撞面位置不對：x = %.2f，應該是 1" % hit["position"].x)
