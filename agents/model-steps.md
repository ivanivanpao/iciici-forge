# 可選步驟的做法
這份不是單獨的角色。工具只把規格有勾的那幾節附給模型開發者。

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
- 圖片邊長不能超過 `checks.max_texture`（沒寫是 1024）。貼到模型上的部分不能是空白，也不能有沒烤到的黑塊。
- 花紋的方向、大小在每一面都要合理：物件座標的花紋在側面常會變成拉長的條紋，烤完要看截圖確認。

## texture 貼圖
- 圖片一定要接到 `Principled BSDF` 的 `Base Color`。
- 人類有提供圖片的話，一定要用它，不要自己重畫；沒有提供就用程式產生（用節點做花紋再烘焙，或直接寫 `image.pixels`）。
- 自己寫 `image.pixels` 的圖片，寫完要 `image.pack()`。
