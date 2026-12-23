# 模型的風格

每個模型在 spec.json 的 `style` 選一種，工具只把選到的那一節給 AI 看：「做法」給模型開發者，「審查」給視覺審查者，「建議」給你看。
**沒有寫 `style` 就是不指定風格**，照 spec.md 的文字做，這份檔案完全不會用到。

想加自己的風格，或改掉內建的：在專案的 `agents.local/model-styles.md` 照同樣的格式寫，只要寫要加、要改的那幾節，其他的照舊用工具內建的。
格式是 `## 代號 名稱`（代號用小寫英文、數字、`-`、`_`），底下三個小標題：`### 建議`、`### 做法`、`### 審查`。

## lowpoly 低面數單色

### 建議
只用單純的顏色，不放圖片。步驟都不用勾；三角形幾百個就夠。

### 做法
- 靠輪廓和色塊表現，不做細小的零件和紋路。每個面一個單純的顏色，不用圖片。
- 平的面就讓它平，稜角分明；不要為了圓滑多加面。圓的東西用 6 到 10 個邊就好。
- 整個模型大約 3 到 6 種顏色，相鄰的零件深淺要分得開，遠看才認得出形狀。

### 審查
- 有稜有角、表面沒有紋路、顏色單純，都是這個風格該有的樣子，**不要**列成缺陷，也不要要求加細節、材質或磨損。
- 要挑的是：輪廓認不出來、相鄰零件的顏色黏在一起、多了看不出用途的小零件。

## cartoon 手繪卡通

### 建議
要在表面畫圖案的話，勾「展 UV、烘焙、貼圖」；只靠形狀和顏色也可以，步驟就不用勾。

### 做法
- 形狀圓潤、胖一點，特徵誇大（例如把手更粗、木條更厚），小零件省略或放大。邊緣做寬一點的圓角。
- 顏色比真實的鮮豔、乾淨，深淺對比清楚；亮的地方偏暖、暗的地方偏冷。
- 有做貼圖時，像用筆刷畫的：大塊的色塊、幾條清楚的粗線（例如木紋只畫幾道），邊緣畫亮、凹處畫暗。不要用照片，也不要密密麻麻的細紋和雜訊。
- 粗糙度高（0.8 以上），看起來不反光。

### 審查
- 比例誇張、顏色鮮豔、紋路簡化，都是這個風格該有的樣子（規格寫了尺寸的仍以規格為準），**不要**列成缺陷，也不要拿真實的材質來比。
- 要挑的是：色塊髒或糊成一片、線條粗細亂掉、同一個模型裡有的地方像照片有的地方像畫的、輪廓不夠清楚。

## realistic 寫實

### 建議
勾「展 UV」和「貼圖」，貼圖選「現成素材」，建立後在模型頁放進實拍材質的顏色、凹凸、粗糙度三張圖。
spec.json 要改三個地方：checks 加 "uv_tiling": true（照片可以重複貼）、max_triangles 放寬到 3000～8000、views 加一個近看的角度。

### 做法
這一節跟前面的通用說明不一樣時，以這一節為準（例如「不需要做到照片等級」在這裡不適用）。

**形狀**
- 由好幾塊組成的東西（木板、石磚、鐵片）就一塊一塊分開做，不要做成一整片再畫縫。每塊的位置、角度、大小差一點點（幾公釐），才不會像複製的；最外面的邊仍要對上接合規格。
- 真的東西沒有銳利的邊：看得到的邊都做小倒角（木頭約 4 到 6 公釐，金屬 1 到 2 公釐，石頭更大），加 `WEIGHTED_NORMAL` 修改器讓倒角平順。
- 做出看得到的接合：釘子、螺絲、鐵片、榫接。小東西用很少的面就好。箱子、桌子裡面看不到的面可以不做。

**材質**
- inputs/ 有照片時一定要用。先用 Read 看照片，找出裡面有幾塊材料、紋理往哪個方向、哪裡有接縫；每塊零件各取照片裡**不同的一段**，避開接縫，紋理沿著零件的長邊。照實際尺寸貼（照片代表幾公尺，看規格或來源），不要整張縮到一個面上。
- `checks.uv_tiling` 是 true 時，UV 可以超出 0 到 1，直接重複貼照片，最清楚也不用烘焙。是 false 時，要把照片烤進一張展開好的圖；解析度會被分掉，要先算每公尺有幾個像素，至少 500。
- 顏色、凹凸、粗糙度都要接，不能只接顏色：
```python
def picture(nt, name, data=False):
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = bpy.data.images[name]
    if data:                                  # 凹凸、粗糙度不是顏色
        t.image.colorspace_settings.name = 'Non-Color'
    return t


b = nt.nodes['Principled BSDF']
mix = nt.nodes.new('ShaderNodeMix')           # 照片的顏色 × 頂點顏色 Shade
mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
mix.inputs['Factor'].default_value = 1
paint = nt.nodes.new('ShaderNodeVertexColor')
paint.layer_name = 'Shade'
nt.links.new(picture(nt, '顏色.jpg').outputs['Color'], mix.inputs[6])
nt.links.new(paint.outputs['Color'], mix.inputs[7])
nt.links.new(mix.outputs[2], b.inputs['Base Color'])
bump = nt.nodes.new('ShaderNodeNormalMap')
nt.links.new(picture(nt, '凹凸.jpg', True).outputs['Color'], bump.inputs['Color'])
nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
split = nt.nodes.new('ShaderNodeSeparateColor')      # 檔名有 arm 的圖：紅是陰影、綠是粗糙度、藍是金屬度
nt.links.new(picture(nt, 'arm.jpg', True).outputs['Color'], split.inputs[0])
nt.links.new(split.outputs['Green'], b.inputs['Roughness'])
nt.links.new(split.outputs['Blue'], b.inputs['Metallic'])
```
- 頂點顏色 `Shade`（`mesh.color_attributes.new('Shade', 'FLOAT_COLOR', 'CORNER')`）用來做照片沒有的變化：每塊零件深淺差一點、倒角稍微亮（磨損）、縫隙和內角變暗。只會變暗，最亮是 1，平均留在 0.7 到 0.95，不然整個模型會太黑。陰影可以用 `bpy.ops.object.bake(type='AO', target='VERTEX_COLORS')` 算（先把別的顏色層設好、烤完再跟 `Shade` 相乘），長的零件要多切幾段，陰影才不會一大塊。
- 照片的色調跟規格不一樣時，用頂點顏色調整（三個色版各乘一個數字），不要改照片。
- 沒有照片時，用節點做花紋再烘焙：至少疊三層，大塊的深淺、中等的紋路、1 到 3 公釐的細紋，再加少量裂痕、節疤或刮痕；凹凸和粗糙度也要跟著花紋變化。只有大塊深淺的花紋，貼圖再大看起來都是糊的。

**自己檢查**：先看近看的截圖。看不到細紋、像塑膠、每塊長得一樣，就還沒做好。

### 審查
這個模型要接近真的東西，這裡的標準比通用說明嚴格：
- 主要表面在近看的截圖裡糊成一片、看不到材質該有的細紋（木紋、石頭顆粒、金屬刮痕）：**中**。
- 看起來像塑膠（整片同樣的反光、沒有凹凸）、花紋大小跟真的差很多、紋理方向跟零件的長邊不合：**中**。
- 看得出同一張圖一直重複、每塊零件長得一樣、邊緣像刀切的銳利：明顯就是**中**，不注意看不出來是**低**。
- 陰影或髒污黑到看不清楚材質：**中**。
- 參考圖的材質質感也要比，不只比輪廓。但不要要求攝影棚的打光、背景或景深：截圖環境本來就只有簡單的光。
