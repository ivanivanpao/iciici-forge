extends Node3D
## 模型檢視器：只有燈光、方格地板、座標軸、1.8 公尺人形和一個模型。
## 自訂參數：--spec=<spec.json> --out=<輸出資料夾>。沒給 --out 就停在畫面上讓人看（左鍵拖曳旋轉、滾輪縮放）。

var model: Node3D
var camera := Camera3D.new()
var axes := Node3D.new()
var human := Node3D.new()
var orbit := Vector2(0.8, 0.4)
var orbit_dist := 5.0
var interactive := false
var grid_cell := 1.0        # 地板每格幾公尺（給審查者看截圖時換算尺寸）

func _ready() -> void:
	var args := {}
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--") and "=" in a:
			args[a.get_slice("=", 0).trim_prefix("--")] = a.substr(a.find("=") + 1)
	var spec: Dictionary = {}
	if args.has("spec"):
		spec = JSON.parse_string(FileAccess.get_file_as_string(args["spec"]))
	var packed := load("res://incoming/model.glb") as PackedScene
	if packed == null:
		push_error("模型載入失敗")
		get_tree().quit(1)
		return
	model = packed.instantiate()
	add_child(model)
	_build_stage(float(spec.get("ground_y", 0.0)))
	var st := _stats()
	if not args.has("out"):
		interactive = true
		orbit_dist = maxf(_aabb().get_longest_axis_size() * 1.9, 0.5)
		return
	var shots: Array = []
	var views: Array = spec.get("views", [])
	if spec.get("steps") is Dictionary and spec["steps"].has("uv"):
		views = views + [{"name": "uv-checker", "dir": [1, 0.6, 1], "dist": _aabb().size.length() * 1.5, "checker": true,
			"describe": "檢查 UV 用：整個模型換成棋盤格，不是真正的顏色。格子應該接近正方形、大小差不多；拉長、歪斜、忽大忽小代表展得不好"}]
	for v in views:
		_set_view(v)
		_checker(v.get("checker", false))
		for i in 3:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var file: String = v["name"] + ".png"
		if get_viewport().get_texture().get_image().save_png(args["out"].path_join(file)) != OK:
			push_error("截圖存檔失敗：" + file)
		shots.append({"name": v["name"], "file": file, "describe": v.get("describe", "")})
	var f := FileAccess.open(args["out"].path_join("lab.json"), FileAccess.WRITE)
	f.store_string(JSON.stringify({"stats": st, "shots": shots, "textures": _textures(args["out"].path_join("textures.json"))}))
	f.close()
	print("LAB_OK shots=%d" % shots.size())
	get_tree().quit()

func _process(_d: float) -> void:
	if interactive:
		var c := _aabb().get_center()
		var dir := Vector3(cos(orbit.x) * cos(orbit.y), sin(orbit.y), sin(orbit.x) * cos(orbit.y))
		camera.look_at_from_position(c + dir * orbit_dist, c)

func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventMouseMotion and e.button_mask & MOUSE_BUTTON_MASK_LEFT:
		orbit += Vector2(e.relative.x, e.relative.y) * 0.01
		orbit.y = clampf(orbit.y, -1.5, 1.5)
	elif e is InputEventMouseButton and e.pressed:
		if e.button_index == MOUSE_BUTTON_WHEEL_UP: orbit_dist *= 0.9
		if e.button_index == MOUSE_BUTTON_WHEEL_DOWN: orbit_dist *= 1.1

func _meshes() -> Array[Node]:
	return model.find_children("*", "MeshInstance3D", true, false)

func _aabb() -> AABB:
	var out := AABB()
	var first := true
	for m: MeshInstance3D in _meshes():
		var b := m.global_transform * m.get_aabb()
		out = b if first else out.merge(b)
		first = false
	return out

func _stats() -> Dictionary:
	var tris := 0
	var nan_meshes := 0
	var mats := {}
	for m: MeshInstance3D in _meshes():
		var has_nan := false
		for s in m.mesh.get_surface_count():
			var arr := m.mesh.surface_get_arrays(s)
			var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
			var idx = arr[Mesh.ARRAY_INDEX]
			tris += int((idx.size() if idx != null and idx.size() > 0 else verts.size()) / 3.0)
			for p in verts:
				if not p.is_finite():
					has_nan = true
					break
			mats[m.get_active_material(s)] = true
		nan_meshes += int(has_nan)
	var b := _aabb()
	return {
		"size": _v(b.size), "bbox_min": _v(b.position), "bbox_max": _v(b.end),
		"triangles": tris, "meshes": _meshes().size(), "materials": mats.size(), "nan_meshes": nan_meshes, "grid_cell": grid_cell,
		"collision_shapes": model.find_children("*", "CollisionShape3D", true, false).size(),
	}

## 看圖片貼到模型上的部分：spread 是顏色的變化範圍（0 是整片同一色），missing 是沒有烤到（全黑或透明）的比例
func _textures(path: String) -> Dictionary:
	var out := {}
	if not FileAccess.file_exists(path):
		return out
	var todo: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path))
	for n: String in todo:
		var img := Image.load_from_file(todo[n]["file"])
		if img == null:
			push_error("圖片讀不出來：" + todo[n]["file"])
			continue
		var lo := Color(1, 1, 1)
		var hi := Color(0, 0, 0)
		var empty := 0
		for p: Array in todo[n]["points"]:
			var c := img.get_pixel(int(p[0] * img.get_width()), int(p[1] * img.get_height()))
			lo = Color(minf(lo.r, c.r), minf(lo.g, c.g), minf(lo.b, c.b))
			hi = Color(maxf(hi.r, c.r), maxf(hi.g, c.g), maxf(hi.b, c.b))
			empty += int(c.a == 0.0 or c.r + c.g + c.b == 0.0)
		out[n] = {"spread": maxf(hi.r - lo.r, maxf(hi.g - lo.g, hi.b - lo.b)), "missing": float(empty) / maxi(todo[n]["points"].size(), 1)}
	return out

## 把整個模型換成棋盤格材質，看 UV 有沒有歪；false 就換回原本的
func _checker(on: bool) -> void:
	var mat: StandardMaterial3D = null
	if on:
		var img := Image.create(256, 256, false, Image.FORMAT_RGB8)
		for y in 256:
			for x in 256:
				img.set_pixel(x, y, Color("f2f2f2") if (x / 16 + y / 16) % 2 == 0 else Color("3a6ea5"))
		mat = StandardMaterial3D.new()
		mat.albedo_texture = ImageTexture.create_from_image(img)
		mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	for m: MeshInstance3D in _meshes():
		m.material_override = mat

func _v(v: Vector3) -> Array:
	return [snappedf(v.x, 0.0001), snappedf(v.y, 0.0001), snappedf(v.z, 0.0001)]

func _set_view(v: Dictionary) -> void:
	var b := _aabb()
	var target := b.get_center()
	if v.get("target") is Array:
		target = Vector3(v["target"][0], v["target"][1], v["target"][2])
	var dist: float = b.get_longest_axis_size() * 1.9
	if v.get("dist") is float:
		dist = v["dist"]
	var dir := Vector3(v["dir"][0], v["dir"][1], v["dir"][2]).normalized()
	var up := Vector3.UP if absf(dir.y) < 0.99 else Vector3.FORWARD
	if v.get("up") is Array:
		up = Vector3(v["up"][0], v["up"][1], v["up"][2])
	camera.far = maxf(100.0, (dist + b.size.length()) * 2.0)
	camera.look_at_from_position(target + dir * dist, target, up)
	axes.visible = v.get("axes", true)
	human.visible = v.get("human", true)

func _box(parent: Node3D, size: Vector3, pos: Vector3, color: Color) -> void:
	var m := MeshInstance3D.new()
	var mesh := BoxMesh.new()
	mesh.size = size
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mesh.material = mat
	m.mesh = mesh
	m.position = pos
	parent.add_child(m)

func _build_stage(ground_y: float) -> void:
	add_child(camera)
	camera.fov = 40
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color("b9c2cc")
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color.WHITE
	env.environment.ambient_light_energy = 0.5
	add_child(env)
	for r: Vector3 in [Vector3(-50, 35, 0), Vector3(-25, -140, 0)]:
		var l := DirectionalLight3D.new()
		l.rotation_degrees = r
		l.light_energy = 1.0 if r.x == -50.0 else 0.35
		add_child(l)
	var b := _aabb()
	var span := maxf(5.0, maxf(b.position.abs()[b.position.abs().max_axis_index()], b.end.abs()[b.end.abs().max_axis_index()]) * 1.2)
	var cell := pow(10.0, floorf(log(span / 5.0) / log(10.0)))
	grid_cell = cell
	for i in range(-int(ceilf(span / cell)), int(ceilf(span / cell)) + 1):
		_box(self, Vector3(span * 2, 0.005 * cell, 0.02 * cell), Vector3(0, ground_y, i * cell), Color("8b96a1"))
		_box(self, Vector3(0.02 * cell, 0.005 * cell, span * 2), Vector3(i * cell, ground_y, 0), Color("8b96a1"))
	add_child(axes)
	# 三條軸都從原點伸到模型外面，尾端寫 +X、+Y、+Z：太短的話會整個藏在模型裡。粗細和字的大小跟著模型調整
	var big := b.get_longest_axis_size()
	for i in 3:
		var color: Color = [Color.RED, Color.GREEN, Color.BLUE][i]
		var length := maxf(b.end[i], 0.0) + big * 0.07
		var size := Vector3.ONE * big * 0.006
		var pos := Vector3.ZERO
		size[i] = length
		pos[i] = length / 2.0
		_box(axes, size, pos, color)
		var label := Label3D.new()
		label.text = ["+X", "+Y", "+Z"][i]
		label.font_size = 64
		label.pixel_size = big * 0.05 / 64.0
		label.modulate = color
		label.outline_modulate = Color.BLACK
		label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		label.position[i] = length + big * 0.03
		axes.add_child(label)
	add_child(human)
	var hx := b.position.x - 0.8
	_box(human, Vector3(0.45, 1.5, 0.25), Vector3(hx, ground_y + 0.75, 0), Color("6d7782"))
	_box(human, Vector3(0.24, 0.3, 0.24), Vector3(hx, ground_y + 1.65, 0), Color("6d7782"))
