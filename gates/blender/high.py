"""高模的共用部分：export_model.py（做模型時）和 check_high.py（檢查時）用同一種方式載入，兩邊看到的高模才會一樣"""
import bpy

PREFIX = 'High-'                             # 名稱這樣開頭的物件是高模：只用來烘焙和比對，不會匯出


def high_objects():
    return [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.name.startswith(PREFIX)]


def load_high(path, everything=True):
    """把 .blend 裡的高模放進現在的場景，每個都套用修改器、縮放和位置，名稱是「High-原本的名稱」。不執行 .blend 內嵌的腳本。
    everything：全部的網格都算高模（inputs/high.blend）；False 只拿名稱是 High- 開頭的（你的 source.blend）"""
    with bpy.data.libraries.load(str(path)) as (src, dst):
        dst.objects = list(src.objects)
    came = [o for o in dst.objects if o]
    temp = bpy.data.collections.new('high-temp')
    bpy.context.scene.collection.children.link(temp)
    for o in came:
        temp.objects.link(o)
        for m in o.modifiers:                # 雕刻的細節照算圖用的層數，不是編輯時看到的層數
            if m.type in ('MULTIRES', 'SUBSURF'):
                m.levels = max(m.levels, m.render_levels)
    bpy.context.view_layer.update()
    graph, out = bpy.context.evaluated_depsgraph_get(), []
    for o in [o for o in came if o.type == 'MESH' and (everything or o.name.startswith(PREFIX))]:
        mesh = bpy.data.meshes.new_from_object(o.evaluated_get(graph), depsgraph=graph)
        mesh.transform(o.matrix_world)
        out.append((PREFIX + o.name.removeprefix(PREFIX), mesh))
    for o in came:
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(temp)
    made = []
    for name, mesh in out:
        if mesh.polygons:
            h = bpy.data.objects.new(name, mesh)
            bpy.context.scene.collection.objects.link(h); made.append(h)
    bpy.context.view_layer.update()
    return made


def drop_high():
    """拿掉高模。匯出、存 shape.blend 之前用"""
    for o in high_objects():
        for c in o.children:                 # 低模掛在高模下面：留在原本的位置
            place = c.matrix_world.copy(); c.parent = None; c.matrix_world = place
        bpy.data.objects.remove(o)
