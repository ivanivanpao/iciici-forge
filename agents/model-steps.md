# 可選步驟的做法
這份不是單獨的角色。工具只把規格有勾的那幾節附給模型開發者。

## high 高模
- 高模是細節很多的版本，只用來烘焙和比對，**工具匯出前會拿掉它**。名稱一定是 `High-` 開頭，可以有好幾個。
- 人類提供的高模已經先載入 Blender（名稱列在下面），直接用名稱取用，不要改它、不要移動它。
- 沒有提供的話，由你在 `build()` 裡做：只適合規則的凹凸（木紋、石頭表面、磚縫、鉚釘），做法是細分網格再用 `mathutils.noise` 移動頂點。背景執行時雕刻筆刷不能用。
- 低模要跟高模在同一個位置、一樣大：外面看得到的面，95% 的距離要在最長邊的 3% 以內（`checks.max_high_distance`）。高模裡面從外面看不到的面（內壁、埋在別的零件裡的）不算，不要花三角形去做，除非規格寫了會打開。高模的面數至少要是低模的 4 倍。
- 低模的修改器如果用到高模（例如 Shrinkwrap），要先套用。
- 有勾烘焙的話，一定要把高模的凹凸烤成圖片接到 `Normal`：
```python
t.image = bpy.data.images.new('rock_normal', 1024, 1024, is_data=True)    # 凹凸圖片一定要 is_data
nt.nodes.active = t
bpy.ops.object.select_all(action='DESELECT')
high.select_set(True)
low.select_set(True)
bpy.context.view_layer.objects.active = low      # 選高模，再選低模當作用中的物件
bpy.ops.object.bake(type='NORMAL', use_selected_to_active=True, cage_extrusion=0.05, max_ray_distance=0.1, margin=8)
n = nt.nodes.new('ShaderNodeNormalMap')
nt.links.new(t.outputs['Color'], n.inputs['Color'])
nt.links.new(n.outputs['Normal'], nt.nodes['Principled BSDF'].inputs['Normal'])
```
- 高模本身有顏色或貼圖、又有勾貼圖的話，顏色一定要照高模的，用一樣的選法再烤一張，接到 `Base Color`（這張不要 `is_data`）：
```python
bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, use_selected_to_active=True, cage_extrusion=0.05, max_ray_distance=0.1, margin=8)
```
  高模的材質是金屬的話會烤成黑的：先把高模材質的金屬度設成 0，烤完改回來。
- `cage_extrusion` 要比高模、低模之間最大的距離大一點：太小會有一塊塊烤成平的（工具會擋），太大會烤到對面的零件。
- 截圖裡會有一張 `high`：左邊高模、右邊低模，左右要看起來一樣。

## retopo 拓撲
- 把高模重做成低面數，三角形數不能超過 `checks.max_triangles`。不要直接改高模，先複製一份：
```python
low = high.copy()
low.data = high.data.copy()
low.name = 'Rock'
bpy.context.scene.collection.objects.link(low)
bpy.context.view_layer.objects.active = low
low.modifiers.new('fewer', 'DECIMATE').ratio = 600 / len(high.data.polygons)
bpy.ops.object.modifier_apply(modifier='fewer')
bpy.ops.object.shade_smooth()
```
- 形狀簡單的（箱子、柱子），直接用方塊、圓柱重做通常比減面乾淨。破碎的高模可以先用 `REMESH` 修改器（`VOXEL`）融成一塊再減面。
- 面數留給輪廓：從外面看得出來的轉折要保留，平的地方少放面，小凹凸交給烘焙。

## uv 展 UV
- 每個有貼圖的面都要攤開在 0～1 的範圍裡，彼此不重疊，不要拉長變形。上限在 spec.json 的 `checks`（`max_uv_overlap`、`max_uv_stretch`），沒寫就是重疊 5%、變形 10%。
- 先選好物件、切到編輯模式再展開，最後切回物件模式：
```python
bpy.context.view_layer.objects.active = o
o.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.03)
bpy.ops.object.mode_set(mode='OBJECT')
```
- 幾個物件共用一張圖時，要一起選起來再展開，才不會疊在一起。
- 截圖裡多一張 `uv-checker`：整個模型換成棋盤格，格子要接近正方形、大小差不多。

## bake 烘焙
- 節點做的花紋不能直接帶進 Godot，要烤成圖片，再把圖片接到材質上（原本的花紋節點就不用了）：
```python
img = bpy.data.images.new('crate_color', 512, 512)
t = nt.nodes.new('ShaderNodeTexImage')
t.image = img
nt.nodes.active = t                       # 烘焙會寫進作用中的圖片節點
s = bpy.context.scene
s.render.engine = 'CYCLES'
s.cycles.device = 'CPU'
s.cycles.samples = 4
bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, margin=8)      # 只烤顏色，不要烤進光影
nt.links.new(t.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])
```
- 金屬材質用 `DIFFUSE` 會烤成黑的：烘焙前先把金屬度設成 0，烤完再改回來。
- 凹凸要另外烤一張：`bpy.data.images.new(名稱, 512, 512, is_data=True)`，`type='NORMAL'`，再經過 `ShaderNodeNormalMap` 接到 `Normal`。
- 圖片邊長不能超過 `checks.max_texture`（沒寫是 1024）。貼到模型上的部分不能是空白，也不能有沒烤到的地方（工具會自己量，先鋪底色蓋掉也算漏烤）。
- 花紋的方向、大小在每一面都要合理：物件座標的花紋在側面常會變成拉長的條紋，烤完要看截圖確認。

## texture 貼圖
- 圖片一定要接到 `Principled BSDF` 的 `Base Color`。
- 人類有提供圖片的話，一定要用它，不要自己重畫；沒有提供就用程式產生（用節點做花紋再烘焙，或直接寫 `image.pixels`）。
- 自己寫 `image.pixels` 的圖片，寫完要 `image.pack()`。

## rig 綁骨架
- 骨頭數不能超過 `checks.max_bones`（沒寫是 80）。每個可見的點都要跟著至少一根骨頭，總權重是 1，最多 4 根。
- 骨頭的頭放在關節上，父子關係跟著身體：臀部 → 脊椎 → 頭、手臂；臀部 → 腿。
- 分段的身體（每個部位是分開的方塊）：一個部位只跟一根骨頭，權重 1，不會變形。
```python
data = bpy.data.armatures.new('Rig')
rig = bpy.data.objects.new('Rig', data)
bpy.context.scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
b = data.edit_bones.new('leg.L')
b.head, b.tail = (0.1, 0, 0.85), (0.1, 0, 0)
bpy.ops.object.mode_set(mode='OBJECT')
man = bpy.data.objects['Man']
man.vertex_groups.new(name='leg.L').add(range(40, 48), 1, 'REPLACE')      # 這 8 個點跟著左腿
man.parent = rig
man.modifiers.new('Armature', 'ARMATURE').object = rig
```
- 平滑的身體（整個是一塊網格）：讓 Blender 自動算權重。身體要靠近骨頭，**手臂、兩腿、軀幹之間要分開**（手臂平舉或斜舉），黏在一起的話彎起來會扯出一片膜：
```python
man.select_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.parent_set(type='ARMATURE_AUTO')      # 會建立頂點群組、修改器和父子關係
```
- 截圖裡會有一張 `joints`：每一格把一根骨頭彎 60 度，看關節有沒有塌掉、扯開。

## anim 做動畫
- 有骨架的：在 `rig.pose.bones[…]` 上加關鍵影格。骨頭的座標是它自己的：Y 沿著骨頭方向，X 是前後彎的軸。
- 每個關鍵影格都把**全部**骨頭的旋轉和位置記下來，才不會殘留上一個動作的姿勢。
- 沒有骨架的（門、風車、輪子）：直接轉動或移動物件。原點就是轉軸，不能移動原點。
```python
bpy.context.scene.render.fps = 30
rig.animation_data_create()
walk = bpy.data.actions.new('walk')
rig.animation_data.action = walk                # 之後的 keyframe_insert 會寫進這個 action
for frame in range(0, 31, 2):                   # 0～30 格是 1 秒；第 30 格跟第 0 格一樣，才能循環
    for b in rig.pose.bones:
        b.rotation_mode, b.rotation_euler, b.location = 'XYZ', (0, 0, 0), (0, 0, 0)
    rig.pose.bones['leg.L'].rotation_euler.x = math.sin(frame / 30 * math.tau) * 0.5
    for b in rig.pose.bones:
        b.keyframe_insert('rotation_euler', frame=frame)
        b.keyframe_insert('location', frame=frame)
```
- 走路時腿往前後擺，身體要跟著放低，腳才會踩在地上：放低的量大約是「腿長 ×（1 − cos 角度）」。
