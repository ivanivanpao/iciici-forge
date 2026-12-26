extends Node3D
## 模型檢視器：只有燈光、方格地板、座標軸、1.8 公尺人形和一個模型。
## 自訂參數：--spec=<spec.json> --out=<輸出資料夾>。沒給 --out 就停在畫面上讓人看（左鍵拖曳旋轉、滾輪縮放、數字鍵播動作）。
## 給人看時有兩種畫面，按 Tab 切換：展示畫面（天空、陽光、影子，預設）、檢查畫面（格線、方向標、比大小的人）。畫面上的字和按鈕在 hud.gd。
## 審查用的截圖是另外一套（_build_stage）：agents/reviewer-model-visual.md 照它的樣子寫，改了會影響 AI 的判斷。要讓給人看的畫面好看，改 _build_look、_build_show 和 hud.gd。
## 只審查動作時（incoming/ 裡另外有通過的外形 shape.glb）：不拍外形的角度，改成逐點比對外形有沒有變。

const GROUND := Color(0.39, 0.44, 0.34)        # 展示畫面的地面
const PERSON := 1.8                            # 比大小的人有多高（公尺）
const HAZE := Color(0.72, 0.8, 0.86)           # 展示畫面的地平線
const SUN_ANGLE := Vector2(1.95, 0.75)         # 展示畫面一開始陽光從哪裡來：水平角、高度角
const TIE_LOOSE := 0.03            # 找「沒有接好、但一起動」的骨頭（見 _ties）：自己的位置要動超過模型最長邊的這個比例
const TIE_SAME := 0.02             # 從它跟著的骨頭看過去，位置最多只能差這個比例。比表面拉長的上限小很多，真的扯開的不會被放過

var model: Node3D
var camera := Camera3D.new()
var axes: Node3D                   # 審查用截圖的座標軸
var human: Node3D                  # 審查用截圖的人形
var orbit := Vector2(0.8, 0.28)
var orbit_dist := 5.0
var interactive := false
var check_stage: Node3D            # 審查用截圖的燈光和方格地板
var look_stage: Node3D             # 給人看的檢查畫面：燈光、格線、比大小的人；只有給人看時才建
var look_env: Environment
var look_cell := 1.0               # 給人看的格線一格幾公尺，跟著模型大小變
var lamps: Node3D                  # 給人看的檢查畫面的燈，跟著你的視角轉，轉到哪一面都看得清楚
var person: MeshInstance3D
var person_on := false             # 你有沒有打開比大小的人
var person_seen := 0.0             # 現在有多清楚：擋到模型時會變淡
var person_back := 0.0             # 打開時為了讓人整個入鏡拉遠了，關掉時回到這個距離
var front: Node3D                  # 地上標「正面」的箭頭
var hud: CanvasLayer
var moves: Node                    # 選動作播放、像遊戲那樣操作（moves.gd）；模型沒有動作就是 null
var start_box: AABB                # 給人看時：模型一開始的範圍。走動、播動作時鏡頭照這個算，才不會晃
var front_home: Transform3D
var floors: Array[MeshInstance3D] = []      # 給人看的兩種畫面的地板
var track: MeshInstance3D          # 展示畫面操作時才看得到的淡淡格線，不然看不出有在走
var show_stage: Node3D             # 展示畫面的太陽和地面；只有給人看時才建
var show_env: Environment
var sun: DirectionalLight3D
var sun_angle := SUN_ANGLE
var brightness := 1.0              # 展示畫面的亮度，1 跟新遊戲的預設畫面一樣
var settings_file := "user://show.cfg"      # 記住你調的亮度。在 Godot 自己的使用者資料夾，不在專案裡
var player: AnimationPlayer        # 模型沒有動作就是 null
var caption: Label                 # 審查用的拼圖左上角的字
var words := {}                    # {中文: 你選的語言}
var edges: Array[Vector2i] = []
var edge_rest := PackedFloat32Array()       # 每條邊靜止時的長度
var edge_points := 0
var stretch := {}                  # {動作: 邊拉長最多幾公尺}
var ties: Array[Array] = []        # [[骨架, 沒接好的骨頭, 它跟著的骨頭], …]
var home := {}                     # 每個零件靜止時的位置，播完動作要放回去
var rest_box := {}                 # {有骨架的網格: [量的時候骨架在哪裡, 靜止時的範圍]}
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
	for p: AnimationPlayer in model.find_children("*", "AnimationPlayer", true, false):
		player = p
		player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL if args.has("out") else AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_IDLE
	for n: Node3D in [model] + model.find_children("*", "Node3D", true, false):
		home[n] = n.transform
	if not args.has("out"):
		interactive = true
		start_box = _aabb()
		add_child(camera)
		camera.fov = 40
		orbit_dist = maxf(_aabb().get_longest_axis_size() * 2.4, 0.2)
		camera.far = maxf(4000.0, orbit_dist * 20.0)
		_build_show(float(spec.get("ground_y", 0.0)))
		_build_look(float(spec.get("ground_y", 0.0)))
		if player:
			moves = load("res://moves.gd").new()
			add_child(moves)
			moves.setup(self, float(spec.get("ground_y", 0.0)))
		hud = load("res://hud.gd").new()
		add_child(hud)
		hud.setup(self)
		get_window().title = "%s - iciici Forge" % spec.get("name", _t("看模型"))
		var saved := ConfigFile.new()
		saved.load(settings_file)                   # 還沒有這個檔案、讀不懂，都是用 100%
		_set_brightness(float(saved.get_value("show", "brightness", 1.0)))
		_show(true)
		return
	_build_stage(float(spec.get("ground_y", 0.0)))
	var st := _stats()
	var shots: Array = []
	var shape_only: Dictionary = _same_shape()
	var views: Array = spec.get("views", []) if shape_only.is_empty() else []
	if shape_only.is_empty() and spec.get("steps") is Dictionary and spec["steps"].has("uv"):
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
	_checker(false)
	var clips := {}
	var joints := {}
	if player or model.find_children("*", "Skeleton3D", true, false).size() > 0:
		var still := _points(model, true)
		edges = _edges()
		edge_points = still.size()
		for e in edges:
			edge_rest.append(still[e.x].distance_to(still[e.y]))
		ties = _ties()
		joints = await _joints(args["out"], shots)
	for n in player.get_animation_list() if player else PackedStringArray():
		clips[n] = _measure(n)
		shots.append(await _sheet(n, args["out"]))
		clips[n]["stretch"] = stretch[n]
	var f := FileAccess.open(args["out"].path_join("lab.json"), FileAccess.WRITE)
	f.store_string(JSON.stringify({"stats": st, "shots": shots, "textures": _textures(args["out"].path_join("textures.json")), "clips": clips, "joints": joints, "shape": shape_only,
		"ties": ties.map(func(t: Array) -> Array: return [t[0].get_bone_name(t[1]), t[0].get_bone_name(t[2])])}))
	f.close()
	print("LAB_OK shots=%d" % shots.size())
	get_tree().quit()

func _process(_d: float) -> void:
	if interactive:
		var gone: Transform3D = model.global_transform * home[model].affine_inverse()      # 從一開始的地方走到哪裡、轉到哪裡
		var c: Vector3 = start_box.get_center() + model.position - home[model].origin
		var dir := Vector3(cos(orbit.x) * cos(orbit.y), sin(orbit.y), sin(orbit.x) * cos(orbit.y))
		camera.look_at_from_position(c + dir * orbit_dist, c)
		# 左邊有動作面板時，模型往右讓一點，不會被蓋住
		camera.h_offset = -hud.covered() / 2.0 / get_viewport().get_visible_rect().size.y * 2.0 * tan(deg_to_rad(camera.fov / 2.0)) * orbit_dist
		sun.directional_shadow_max_distance = orbit_dist + start_box.size.length() * 2.0
		lamps.rotation.y = PI / 2.0 - orbit.x
		(lamps.get_child(0) as DirectionalLight3D).directional_shadow_max_distance = sun.directional_shadow_max_distance
		_place_person(c)
		front.global_transform = gone * front_home
		for m: MeshInstance3D in floors:                      # 地板跟著模型走，格線留在原地
			m.position.x = c.x
			m.position.z = c.z
			m.mesh.material.set_shader_parameter("center", _flat(c))
		track.visible = moves != null and moves.playing

func _unhandled_input(e: InputEvent) -> void:
	if not interactive:          # 截圖時不理鍵盤和滑鼠：你剛好在打字，才不會被誤判沒過
		return
	if moves and moves.handle(e):
		return
	if e is InputEventKey and e.pressed and not e.echo and e.keycode == KEY_TAB:
		_show(not show_stage.visible)
	if e is InputEventKey and e.pressed and not e.echo and e.keycode == KEY_H and look_stage.visible:
		_toggle_person()
	if e is InputEventKey and e.pressed and e.keycode == KEY_R and moves and moves.playing:
		moves.back()
		return
	if e is InputEventKey and e.pressed and e.keycode in [KEY_LEFT, KEY_RIGHT]:
		_turn_sun(Vector2(-0.1 if e.keycode == KEY_LEFT else 0.1, 0))
	if e is InputEventKey and e.pressed and show_stage.visible and e.keycode in [KEY_UP, KEY_DOWN, KEY_R]:
		if e.keycode == KEY_R:
			sun_angle = SUN_ANGLE
			_turn_sun(Vector2.ZERO)
		_set_brightness(1.0 if e.keycode == KEY_R else brightness + (0.1 if e.keycode == KEY_UP else -0.1))
		var save := ConfigFile.new()
		save.set_value("show", "brightness", brightness)
		save.save(settings_file)
		_show(true)
	var left_free: bool = moves == null or not moves.uses_mouse(MOUSE_BUTTON_LEFT)      # 左鍵是遊戲的動作時，改用右鍵轉視角
	if e is InputEventMouseMotion and e.button_mask & (MOUSE_BUTTON_MASK_LEFT if left_free else MOUSE_BUTTON_MASK_RIGHT):
		orbit += Vector2(e.relative.x, e.relative.y) * 0.01
		orbit.y = clampf(orbit.y, -1.5, 1.5)
	elif e is InputEventMouseMotion and e.button_mask & MOUSE_BUTTON_MASK_RIGHT:
		_turn_sun(Vector2(e.relative.x, -e.relative.y) * 0.01)
	elif e is InputEventMouseButton and e.pressed:
		if e.button_index == MOUSE_BUTTON_WHEEL_UP: orbit_dist *= 0.9
		if e.button_index == MOUSE_BUTTON_WHEEL_DOWN: orbit_dist *= 1.1

func _meshes() -> Array[Node]:
	return model.find_children("*", "MeshInstance3D", true, false)

## 包住整個模型的最小方框（世界座標）。有骨架的網格用骨架靜止時的樣子量
func _aabb() -> AABB:
	var out := AABB()
	var first := true
	for m: MeshInstance3D in _meshes():
		var sk := m.get_node_or_null(m.skeleton) as Skeleton3D
		var b := _skin_box(m, sk) if sk and m.skin else m.global_transform * m.get_aabb()
		out = b if first else out.merge(b)
		first = false
	return out

## 有骨架的網格顯示在哪裡由骨頭決定，網格自己的位置不能直接用：骨架物件被移動、轉方向、縮放過，會多算一次。
## 逐點算比較慢，每一格畫面又都會用到，所以只算一次；播動作時骨架物件自己移動了，就跟著搬
func _skin_box(m: MeshInstance3D, sk: Skeleton3D) -> AABB:
	if not rest_box.has(m):
		var points := _mesh_points(m, true)
		var b := AABB(points[0], Vector3.ZERO)
		for p in points:
			b = b.expand(p)
		rest_box[m] = [sk.global_transform, b]
	var at: Transform3D = rest_box[m][0]
	var box: AABB = rest_box[m][1]
	return box if sk.global_transform == at else sk.global_transform * at.affine_inverse() * box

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

## 每個頂點現在的位置（世界座標）。有骨架的照骨頭算；rest 是 true 就算骨架靜止時的位置；every：每幾個點取一個
func _points(root: Node3D, rest := false, every := 1) -> PackedVector3Array:
	var out := PackedVector3Array()
	for m: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
		out.append_array(_mesh_points(m, rest, every))
	return out

func _mesh_points(m: MeshInstance3D, rest := false, every := 1) -> PackedVector3Array:
	var out := PackedVector3Array()
	var sk := m.get_node_or_null(m.skeleton) as Skeleton3D
	var mats: Array[Transform3D] = []
	if sk and m.skin:
		for i in m.skin.get_bind_count():
			var b := m.skin.get_bind_bone(i)
			if b < 0:
				b = sk.find_bone(m.skin.get_bind_name(i))
			mats.append(sk.global_transform * (sk.get_bone_global_rest(b) if rest else sk.get_bone_global_pose(b)) * m.skin.get_bind_pose(i))
	for s in m.mesh.get_surface_count():
		var a := m.mesh.surface_get_arrays(s)
		var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
		if mats.is_empty() or a[Mesh.ARRAY_BONES] == null:
			for i in range(0, v.size(), every):
				out.append(m.global_transform * v[i])
			continue
		var bones: PackedInt32Array = a[Mesh.ARRAY_BONES]
		var weights: PackedFloat32Array = a[Mesh.ARRAY_WEIGHTS]
		var n := bones.size() / v.size()
		for i in range(0, v.size(), every):
			var p := Vector3.ZERO
			for k in range(i * n, i * n + n):
				if weights[k] > 0.0:
					p += (mats[bones[k]] * v[i]) * weights[k]
			out.append(p)
	return out

## 停止播放，每個零件和骨頭回到靜止時的位置
func _rest() -> void:
	if player:
		player.stop()
	for n: Node3D in home:
		n.transform = home[n]
	for sk: Skeleton3D in model.find_children("*", "Skeleton3D", true, false):
		sk.reset_bone_poses()

## 跟通過的外形逐點比對。沒有外形可以比（不是第二段）就回傳空的
func _same_shape() -> Dictionary:
	if not FileAccess.file_exists("res://incoming/shape.glb.import"):
		return {}
	var old := (load("res://incoming/shape.glb") as PackedScene).instantiate() as Node3D
	add_child(old)
	var a := _points(old)
	var b := _points(model, true)
	old.free()
	var moved := absi(a.size() - b.size())
	var most := 0.0
	var same := moved == 0
	for i in a.size() if same else 0:
		var d := a[i].distance_to(b[i])
		most = maxf(most, d)
		moved += int(d > 0.001)
	if moved == 0:
		return {"moved": 0, "most": most}
	# 點的順序不一樣（例如你在 Blender 重新存過）：改成找附近有沒有對應的點，兩邊都要找得到
	moved = 0
	most = 0.0
	for pair: Array in [[a, b], [b, a]]:
		var grid := {}
		for p: Vector3 in pair[1]:
			grid.get_or_add(Vector3i((p / 0.01).floor()), []).append(p)
		for p: Vector3 in pair[0]:
			var c := Vector3i((p / 0.01).floor())
			var best := INF
			for x in range(-1, 2):
				for y in range(-1, 2):
					for z in range(-1, 2):
						for q: Vector3 in grid.get(c + Vector3i(x, y, z), []):
							best = minf(best, p.distance_to(q))
			if best > 0.001:
				moved += 1
				if best == INF:
					for q: Vector3 in pair[1]:
						best = minf(best, p.distance_to(q))
				most = maxf(most, best)
	return {"moved": moved, "most": most}

## 模型所有面的邊 [[點, 點], …]，編號跟 _points() 的順序一樣
func _edges() -> Array[Vector2i]:
	var seen := {}
	var start := 0
	for m: MeshInstance3D in _meshes():
		for s in m.mesh.get_surface_count():
			var a := m.mesh.surface_get_arrays(s)
			var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX] if a[Mesh.ARRAY_INDEX] != null else PackedInt32Array(range(a[Mesh.ARRAY_VERTEX].size()))
			for t in range(0, ix.size(), 3):
				for k in 3:
					var p := start + ix[t + k]
					var q := start + ix[t + (k + 1) % 3]
					seen[Vector2i(mini(p, q), maxi(p, q))] = true
			start += a[Mesh.ARRAY_VERTEX].size()
	var out: Array[Vector2i] = []
	out.assign(seen.keys())
	return out

## 跟靜止時比，被拉長最多的邊拉長了幾公尺。權重刷錯的點會被別的骨頭帶走，邊就會被扯得很長
func _stretch(now: PackedVector3Array) -> float:
	var most := 0.0
	for i in edges.size():
		most = maxf(most, now[edges[i].x].distance_to(now[edges[i].y]) - edge_rest[i])
	return most

## 有些骨架的腳沒有接在小腿底下（用 IK 控制，匯出後只在動作裡跟著小腿走）。只彎小腿的話腳會留在原地，看起來像表面被扯開。
## 這裡從動作裡找出這種骨頭，關節檢查時讓它跟著走。三個條件都要符合，看不出來的（例如沒有動作）就照舊檢查：
## 1. 兩根骨頭的表面連在一起。2. 它自己（或上層）的位置在動作裡會變；接好的骨頭只會轉，位置是固定的。
## 3. 從另一根骨頭看過去，它在每個動作的每一格都待在跟靜止時一樣的位置。
func _ties() -> Array[Array]:
	var out: Array[Array] = []
	if player == null:
		return out
	var size := _aabb().get_longest_axis_size()
	for sk: Skeleton3D in model.find_children("*", "Skeleton3D", true, false):
		var branch := {}                   # 每根骨頭底下（含自己）有幾根
		for b in sk.get_bone_count():
			for up in _bone_chain(sk, b):
				branch[up] = branch.get(up, 0) + 1
		var moves := {}                    # {骨頭: 位置離靜止時最遠多少}，跟上一層骨頭比
		var pairs := {}                    # {[甲, 乙]: 從乙看過去，甲的位置最多差多少}
		for pair: Vector2i in _touching(sk):
			var a := _bone_chain(sk, pair.x)
			var b := _bone_chain(sk, pair.y)
			if not a.has(pair.y) and not b.has(pair.x):          # 一根在另一根底下的，本來就會一起動
				pairs[pair] = 0.0
				pairs[Vector2i(pair.y, pair.x)] = 0.0
		if pairs.is_empty():
			continue
		for clip in player.get_animation_list():
			var length := player.get_animation(clip).length
			player.play(clip)
			for f in int(length * 30) + 1:
				player.seek(minf(f / 30.0, length - 0.0001), true)
				for b in sk.get_bone_count():
					moves[b] = maxf(moves.get(b, 0.0), sk.get_bone_pose_position(b).distance_to(sk.get_bone_rest(b).origin))
				for p: Vector2i in pairs:
					var now := (sk.get_bone_global_pose(p.y).affine_inverse() * sk.get_bone_global_pose(p.x)).origin
					pairs[p] = maxf(pairs[p], now.distance_to((sk.get_bone_global_rest(p.y).affine_inverse() * sk.get_bone_global_rest(p.x)).origin))
		_rest()
		var scale_ := sk.global_transform.basis.get_scale().x      # 骨架物件可能縮放過，換算成公尺
		var best := {}                     # {沒接好的骨頭: [差多少, 它跟著的骨頭]}
		for p: Vector2i in pairs:
			var mine := _bone_chain(sk, p.x).filter(func(b: int) -> bool: return not _bone_chain(sk, p.y).has(b))
			var other := _bone_chain(sk, p.y).filter(func(b: int) -> bool: return not _bone_chain(sk, p.x).has(b))
			var loose := mine.filter(func(b: int) -> bool: return moves[b] * scale_ > TIE_LOOSE * size)
			if loose.is_empty() or pairs[p] * scale_ > TIE_SAME * size or branch[mine[-1]] >= branch[other[-1]]:      # 小的那一邊跟著大的走
				continue
			if not best.has(loose[-1]) or pairs[p] < best[loose[-1]][0]:
				best[loose[-1]] = [pairs[p], p.y]
		for b: int in best:
			out.append([sk, b, best[b][1]])
	return out

## 從這根骨頭一路往上到最上層 [自己, 上一層, …]
func _bone_chain(sk: Skeleton3D, b: int) -> Array[int]:
	var out: Array[int] = []
	while b >= 0:
		out.append(b)
		b = sk.get_bone_parent(b)
	return out

## 哪些骨頭帶動的表面連在一起：同一個三角形的點分別跟著它們。回傳 [Vector2i(小的編號, 大的編號), …]
func _touching(sk: Skeleton3D) -> Array:
	var out := {}
	for m: MeshInstance3D in _meshes():
		if m.skin == null or m.get_node_or_null(m.skeleton) != sk:
			continue
		var real: Array[int] = []
		for i in m.skin.get_bind_count():
			var b := m.skin.get_bind_bone(i)
			real.append(b if b >= 0 else sk.find_bone(m.skin.get_bind_name(i)))
		for s in m.mesh.get_surface_count():
			var a := m.mesh.surface_get_arrays(s)
			if a[Mesh.ARRAY_BONES] == null:
				continue
			var count: int = a[Mesh.ARRAY_VERTEX].size()
			var n: int = a[Mesh.ARRAY_BONES].size() / count
			var main := PackedInt32Array()                       # 每個點主要跟著哪根骨頭
			for i in count:
				var k := i * n
				for j in range(i * n, i * n + n):
					if a[Mesh.ARRAY_WEIGHTS][j] > a[Mesh.ARRAY_WEIGHTS][k]:
						k = j
				main.append(real[a[Mesh.ARRAY_BONES][k]])
			var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX] if a[Mesh.ARRAY_INDEX] != null else PackedInt32Array(range(count))
			for t in ix.size():
				var x := main[ix[t]]
				var y := main[ix[t + 1 if t % 3 < 2 else t - 2]]
				if x != y:
					out[Vector2i(mini(x, y), maxi(x, y))] = true
	return out.keys()

## 彎了一根骨頭之後，沒接好的骨頭（見 _ties）跟著它該跟的那一根走
func _follow(sk: Skeleton3D) -> void:
	for t in ties:
		if t[0] == sk:
			sk.set_bone_global_pose(t[1], sk.get_bone_global_pose(t[2]) * sk.get_bone_global_rest(t[2]).affine_inverse() * sk.get_bone_global_rest(t[1]))

## 關節檢查：影響最多點的 6 根骨頭，一次把一根彎 60 度，拼成一張。回傳 {骨頭: 邊拉長了幾公尺}
func _joints(out: String, shots: Array) -> Dictionary:
	var result := {}
	var weight := {}                   # [骨架, 骨頭編號]: 權重總和
	for m: MeshInstance3D in _meshes():
		var sk := m.get_node_or_null(m.skeleton) as Skeleton3D
		for s in m.mesh.get_surface_count() if sk and m.skin else 0:
			var a := m.mesh.surface_get_arrays(s)
			for i in a[Mesh.ARRAY_BONES].size() if a[Mesh.ARRAY_BONES] != null else 0:
				var b := m.skin.get_bind_bone(a[Mesh.ARRAY_BONES][i])
				if b < 0:
					b = sk.find_bone(m.skin.get_bind_name(a[Mesh.ARRAY_BONES][i]))
				if sk.get_bone_parent(b) >= 0:       # 最上層的骨頭會帶著整個模型轉，看不出關節
					weight[[sk, b]] = weight.get([sk, b], 0.0) + a[Mesh.ARRAY_WEIGHTS][i]
	var bones := weight.keys()
	bones.sort_custom(func(x: Array, y: Array) -> bool: return weight[x] > weight[y])
	bones = bones.slice(0, 6)
	if bones.is_empty():
		return result
	bones.sort_custom(func(x: Array, y: Array) -> bool: return x[1] < y[1])
	var area := _aabb()
	var poses: Array[Callable] = []
	var names: Array[String] = []
	for x: Array in bones:
		var sk: Skeleton3D = x[0]
		names.append(sk.get_bone_name(x[1]))
		poses.append(func() -> void:
			_rest()
			sk.set_bone_pose_rotation(x[1], sk.get_bone_rest(x[1]).basis.get_rotation_quaternion() * Quaternion(Vector3.RIGHT, deg_to_rad(60)))
			_follow(sk))
		poses[-1].call()
		var now := _points(model)
		result[names[-1]] = _stretch(now)
		for p in now:
			area = area.expand(p)
	shots.append(await _grid(out.path_join("joints.png"), poses, names, area))
	shots[-1].merge({"name": "joints", "describe": "關節檢查：每一格把一根骨頭彎 60 度（左上角是骨頭的名稱），其他不動。看彎的地方有沒有塌掉、擠扁、破洞，不該動的部位有沒有被帶走。這不是動作，姿勢不自然沒關係"})
	return result

## 逐格量一個動作（每秒 30 格）
func _measure(clip: String) -> Dictionary:
	var length := player.get_animation(clip).length
	var frames := maxi(int(round(length * 30)), 1)
	var every := ceili(edge_points / 8000.0)         # 點很多的模型抽樣量，不然要等很久
	var box := _aabb()
	var m := {"low": INF, "low_at": 0.0, "gap": 0.0, "jump": 0.0, "jump_at": 0.0, "outside": 0.0, "moved": 0.0}
	var first: PackedVector3Array
	var last: PackedVector3Array
	player.play(clip)
	for f in frames + 1:
		var t := minf(length * f / frames, length - 0.0001)
		player.seek(t, true)
		var now := _points(model, false, every)
		if f == 0:
			first = now
		var step := 0.0
		for i in now.size():
			var p := now[i]
			if p.y < m["low"]:
				m["low"] = p.y
				m["low_at"] = t
			m["outside"] = maxf(m["outside"], p.distance_to(p.clamp(box.position, box.end)))
			m["moved"] = maxf(m["moved"], p.distance_to(first[i]))
			if f > 0:
				step = maxf(step, p.distance_to(last[i]))
		if step > m["jump"]:
			m["jump"] = step
			m["jump_at"] = t
		last = now
	for i in first.size():
		m["gap"] = maxf(m["gap"], first[i].distance_to(last[i]))
	_rest()
	return m

## 一個動作拍 6 個時間點，拼成一張（3 欄 2 列，由左到右、由上到下）
func _sheet(clip: String, out: String) -> Dictionary:
	var length := player.get_animation(clip).length
	var loops := player.get_animation(clip).loop_mode != Animation.LOOP_NONE
	var area := AABB()
	var times: Array[float] = []
	for k in 6:
		times.append(length * k / (6.0 if loops else 5.0))       # 循環的最後一格跟第一格一樣，不用重複拍
	player.play(clip)
	for t in times:
		player.seek(minf(t, length - 0.0001), true)
		var now := _points(model)
		stretch[clip] = maxf(stretch.get(clip, 0.0), _stretch(now))
		var b := AABB(now[0], Vector3.ZERO)
		for p in now:
			b = b.expand(p)
		area = b if t == 0.0 else area.merge(b)
	var poses: Array[Callable] = []
	var names: Array[String] = []
	for t in times:
		poses.append(player.seek.bind(minf(t, length - 0.0001), true))
		names.append("%s  %.2f s" % [clip, t])
	var shot := await _grid(out.path_join("anim-%s.png" % clip), poses, names, area)
	shot.merge({"name": "anim-" + clip, "describe": "動作 %s（%.2f 秒，%s）的 6 個時間點，由左到右、由上到下，左上角寫著秒數。每一格的姿勢都要合理，連起來看得出是這個動作" % [clip, length, "循環" if loops else "播一次"]})
	return shot

## 擺好每個姿勢各拍一張，拼成 3 欄的一張圖。area：全部姿勢會用到的範圍
func _grid(path: String, poses: Array[Callable], names: Array[String], area: AABB) -> Dictionary:
	var c := area.get_center()
	var size := get_viewport().get_visible_rect().size
	var w := int(size.x) / 2
	var h := int(size.y) / 2
	var sheet := Image.create(w * mini(poses.size(), 3), h * ceili(poses.size() / 3.0), false, Image.FORMAT_RGB8)
	_set_view({"dir": [0.7, 0.3, 1], "target": [c.x, c.y, c.z], "dist": area.size.length() * 1.5, "axes": false, "human": false})
	for k in poses.size():
		poses[k].call()
		caption.text = names[k]
		for i in 3:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var img := get_viewport().get_texture().get_image()
		img.convert(Image.FORMAT_RGB8)
		img.resize(w, h)
		sheet.blit_rect(img, Rect2i(0, 0, w, h), Vector2i(k % 3 * w, k / 3 * h))
	caption.text = ""
	_rest()
	if sheet.save_png(path) != OK:
		push_error("截圖存檔失敗：" + path)
	return {"file": path.get_file()}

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
	check_stage = Node3D.new()
	axes = Node3D.new()
	human = Node3D.new()
	caption = Label.new()
	add_child(camera)
	camera.fov = 40
	var layer := CanvasLayer.new()
	add_child(layer)
	caption.position = Vector2(16, 10)
	caption.add_theme_font_size_override("font_size", 28)
	caption.add_theme_color_override("font_color", Color.BLACK)
	layer.add_child(caption)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color("b9c2cc")
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color.WHITE
	env.environment.ambient_light_energy = 0.5
	# 只給反射用的灰白天空，畫面上看不到，背景還是上面的灰色。金屬的顏色都來自反射，沒有這個就是黑的，審查者會以為顏色做錯
	var sky := ProceduralSkyMaterial.new()
	sky.sky_top_color = Color(0.9, 0.9, 0.9)
	sky.sky_horizon_color = Color(0.72, 0.72, 0.72)
	sky.ground_horizon_color = Color(0.5, 0.5, 0.5)
	sky.ground_bottom_color = Color(0.35, 0.35, 0.35)
	env.environment.sky = Sky.new()
	env.environment.sky.process_mode = Sky.PROCESS_MODE_QUALITY      # 一次算完，截圖才不會拍到算到一半的反射
	env.environment.sky.sky_material = sky
	env.environment.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	add_child(env)
	add_child(check_stage)
	for r: Vector3 in [Vector3(-50, 35, 0), Vector3(-25, -140, 0)]:
		var l := DirectionalLight3D.new()
		l.rotation_degrees = r
		l.light_energy = 1.0 if r.x == -50.0 else 0.35
		l.sky_mode = DirectionalLight3D.SKY_MODE_LIGHT_ONLY      # 反射用的天空裡不要出現太陽
		check_stage.add_child(l)
	var b := _aabb()
	var span := maxf(5.0, maxf(b.position.abs()[b.position.abs().max_axis_index()], b.end.abs()[b.end.abs().max_axis_index()]) * 1.2)
	var cell := pow(10.0, floorf(log(span / 5.0) / log(10.0)))
	grid_cell = cell
	for i in range(-int(ceilf(span / cell)), int(ceilf(span / cell)) + 1):
		_box(check_stage, Vector3(span * 2, 0.005 * cell, 0.02 * cell), Vector3(0, ground_y, i * cell), Color("8b96a1"))
		_box(check_stage, Vector3(0.02 * cell, 0.005 * cell, span * 2), Vector3(i * cell, ground_y, 0), Color("8b96a1"))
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

## 展示畫面：跟新遊戲的預設畫面同一種天空、陽光和地面。只給人看，不影響檢查和截圖
func _build_show(ground_y: float) -> void:
	show_stage = Node3D.new()
	add_child(show_stage)
	var b := _aabb()
	var reach := maxf(b.size.length() * 9.0, 2.0)
	var ground := _floor("ground", reach * 2.0, {"color": GROUND, "center": _flat(b.get_center()), "reach": reach})
	ground.position.y = minf(ground_y, b.position.y) - b.get_longest_axis_size() * 0.001      # 低一點點，模型的底面才不會跟地面閃爍；中心在原點的模型不會有一半埋在地下
	show_stage.add_child(ground)
	floors.append(ground)
	track = _floor("floor", reach, {"cell": pow(10.0, floorf(log(b.get_longest_axis_size() * 1.12) / log(10.0))), "center": _flat(b.get_center()), "reach": reach * 0.4, "line_color": Color.WHITE, "x_color": Color.WHITE, "z_color": Color.WHITE})
	track.position.y = ground.position.y + b.get_longest_axis_size() * 0.0004
	track.mesh.material.render_priority = 1
	show_stage.add_child(track)
	floors.append(track)
	sun = DirectionalLight3D.new()
	sun.shadow_enabled = true
	sun.shadow_bias = 0.05
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
	show_stage.add_child(sun)
	show_env = Environment.new()
	show_env.background_mode = Environment.BG_SKY
	show_env.sky = Sky.new()
	show_env.sky.process_mode = Sky.PROCESS_MODE_QUALITY      # 陽光、亮度一變，反射就一次更新完；預設會分好幾格慢慢變
	var sky := ProceduralSkyMaterial.new()
	sky.sky_top_color = Color(0.35, 0.55, 0.8)
	sky.sky_horizon_color = HAZE
	sky.sky_curve = 0.2
	sky.ground_horizon_color = HAZE                          # 地面往遠處淡出之後，看到的是同一種顏色的霧
	sky.ground_bottom_color = HAZE
	show_env.sky.sky_material = sky
	show_env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	show_env.ambient_light_color = Color(0.85, 0.88, 0.95)
	show_env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY      # 金屬看起來的顏色都來自反射，沒有東西可以反射就是黑的
	_turn_sun(Vector2.ZERO)

## 轉動陽光。太陽不會低到地平線以下，也不會到正上方（影子會不見）
func _turn_sun(by: Vector2) -> void:
	if not show_stage.visible:
		return
	sun_angle = Vector2(sun_angle.x + by.x, clampf(sun_angle.y + by.y, 0.2, 1.4))
	sun.look_at_from_position(Vector3(cos(sun_angle.x) * cos(sun_angle.y), sin(sun_angle.y), sin(sun_angle.x) * cos(sun_angle.y)), Vector3.ZERO)

## 展示畫面的亮度：陽光、環境光、天空一起變。30% 到 200%
func _set_brightness(value: float) -> void:
	brightness = clampf(snappedf(value, 0.1), 0.3, 2.0)
	sun.light_energy = 0.85 * brightness
	show_env.ambient_light_energy = 0.45 * brightness
	show_env.background_energy_multiplier = brightness

## 視窗上的字換成你選的語言。words.json 由 model_gate.py 放進來，中文的話沒有這個檔案
func _t(text: String) -> String:
	if words.is_empty() and FileAccess.file_exists("res://words.json"):
		words = JSON.parse_string(FileAccess.get_file_as_string("res://words.json"))
	return words.get(text, text)

## 給人看的檢查畫面：灰色攝影棚，格線往遠處淡出，淺色和深色的模型都看得清楚
func _build_look(ground_y: float) -> void:
	look_stage = Node3D.new()
	lamps = Node3D.new()
	person = MeshInstance3D.new()
	front = Node3D.new()
	add_child(look_stage)
	var b := _aabb()
	var big := b.get_longest_axis_size()
	var y := minf(ground_y, b.position.y) - big * 0.001       # 跟展示畫面的地面一樣低一點點，才不會閃
	look_cell = pow(10.0, floorf(log(big * 1.12) / log(10.0)))
	var center := _flat(b.get_center())
	var shade := _floor("ground", big * 12.0, {"color": Color(0.34, 0.38, 0.43), "center": center, "reach": big * 5.0})      # 亮起來跟背景中間差不多，看得到影子
	shade.position = Vector3(center.x, y, center.y)
	var grid := _floor("floor", big * 12.0, {"cell": look_cell, "center": center, "reach": big * 4.5, "x_color": hud_axis(0), "z_color": hud_axis(2)})
	shade.mesh.material.render_priority = -2
	grid.mesh.material.render_priority = -1
	grid.position = Vector3(center.x, y + big * 0.0004, center.y)
	look_stage.add_child(shade)
	look_stage.add_child(grid)
	floors.append_array([shade, grid])
	look_stage.add_child(lamps)
	# 主燈在你的左上方，有影子；補光在右邊；背後一盞勾出邊緣，深色的模型才不會跟背景黏在一起
	for lamp: Array in [[Vector3(-48, -38, 0), Color(1.0, 0.975, 0.94), 0.62], [Vector3(-18, 55, 0), Color(0.82, 0.9, 1.0), 0.14], [Vector3(-30, 165, 0), Color(0.86, 0.93, 1.0), 0.3]]:
		var l := DirectionalLight3D.new()
		l.rotation_degrees = lamp[0]
		l.light_color = lamp[1]
		l.light_energy = lamp[2]
		l.sky_mode = DirectionalLight3D.SKY_MODE_LIGHT_ONLY
		lamps.add_child(l)
	var key: DirectionalLight3D = lamps.get_child(0)
	key.shadow_enabled = true
	key.shadow_bias = 0.05
	key.shadow_blur = 2.0
	key.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
	look_env = Environment.new()
	look_env.background_mode = Environment.BG_SKY
	look_env.sky = Sky.new()
	look_env.sky.process_mode = Sky.PROCESS_MODE_QUALITY
	look_env.sky.sky_material = _material("backdrop", {})
	look_env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	look_env.ambient_light_color = Color(0.8, 0.87, 0.96)
	look_env.ambient_light_energy = 0.2
	look_env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	# 正面：Godot 的 +Z（docs/conventions.md 的座標約定）
	look_stage.add_child(front)
	front.position = Vector3(center.x, y + big * 0.0008, b.end.z + big * 0.13)
	var arrow := MeshInstance3D.new()
	var shape := ImmediateMesh.new()
	shape.surface_begin(Mesh.PRIMITIVE_TRIANGLES)
	for p: Vector2 in [Vector2(-1, -0.6), Vector2(0, 1), Vector2(0, -0.2), Vector2(1, -0.6), Vector2(0, -0.2), Vector2(0, 1)]:
		shape.surface_add_vertex(Vector3(p.x, 0, p.y) * big * 0.05)
	shape.surface_end()
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.albedo_color = hud_axis(2)
	arrow.mesh = shape
	arrow.material_override = mat
	front.add_child(arrow)
	front_home = front.transform
	var quad := QuadMesh.new()
	quad.size = Vector2(0.9, PERSON)
	quad.material = _material("person", {})
	quad.material.render_priority = 1                      # 地板也是透明的，要晚一點畫，腳才不會被地板蓋掉
	person.mesh = quad
	person.position = Vector3(b.position.x - 0.8, minf(ground_y, b.position.y) + PERSON / 2.0, 0)
	look_stage.add_child(person)
	person_on = _person_room() <= orbit_dist               # 模型太小的話，一打開就放一個人只會看到一條腿；要看再按 H

## 方向標的顏色只寫在 hud.gd 一個地方
func hud_axis(i: int) -> Color:
	return load("res://hud.gd").AXIS[i]

func _flat(v: Vector3) -> Vector2:
	return Vector2(v.x, v.z)

func _material(shader: String, values: Dictionary) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://%s.gdshader" % shader)
	for k: String in values:
		m.set_shader_parameter(k, values[k])
	return m

func _floor(shader: String, size: float, values: Dictionary) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2.ONE * size
	plane.material = _material(shader, values)
	m.mesh = plane
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return m

## 鏡頭要離多遠，比大小的人才會整個入鏡
func _person_room() -> float:
	return (person.position.y + PERSON / 2.0 - start_box.get_center().y) / tan(deg_to_rad(camera.fov / 2.0)) * 1.25

func _toggle_person() -> void:
	person_on = not person_on
	if person_on:
		person_back = orbit_dist
		orbit_dist = maxf(orbit_dist, _person_room())
	elif person_back > 0.0:
		orbit_dist = person_back
	hud.refresh()

## 人的剪影永遠面向你。站到你和模型中間時變淡，不會擋住模型
func _place_person(center: Vector3) -> void:
	var to_person := _flat(person.position - center)
	var to_camera := _flat(camera.position - center)
	person.rotation.y = -orbit.x + PI / 2.0
	person_seen = 0.0
	if person_on:
		var side := absf(to_person.angle_to(to_camera))
		person_seen = smoothstep(0.35, 0.75, side)
	person.visible = person_seen > 0.0
	((person.mesh as QuadMesh).material as ShaderMaterial).set_shader_parameter("strength", person_seen)

## 切換展示畫面和檢查畫面
func _show(on: bool) -> void:
	show_stage.visible = on
	look_stage.visible = not on
	camera.environment = show_env if on else look_env
	get_viewport().msaa_3d = Viewport.MSAA_4X
	hud.refresh()
