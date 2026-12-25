"""在 Blender 裡使用：把太細的模型複製一份來減面，再把原本的凹凸和顏色烤成圖片貼上去。不用 AI，由 import_model.py 呼叫。

原本的網格改名成 High- 開頭留在檔案裡：只用來烘焙和比對，不會放進遊戲。減得好不好由 check_high.py 判斷，這裡不放寬標準。
"""
import bmesh, bpy
import numpy as np
from language import T
from high import PREFIX, gaps, outer95, trees, tris

COLOR_NODES = {'BSDF_PRINCIPLED': 'Base Color', 'EMISSION': 'Color', 'BACKGROUND': 'Color', 'BSDF_DIFFUSE': 'Color'}      # 材質的顏色寫在哪個節點的哪一格


def reduce(high, faces, size, name):
    """全部的高模合成一份新的網格，減到不超過 faces 個三角形。UV 接縫兩側的點先接起來，減面才不會裂開"""
    mesh, start, V, F = bpy.data.meshes.new(name), 0, [], []
    for _, v, t, _ in tris(high):
        V.append(v); F.append(t + start); start += len(v)
    mesh.from_pydata(np.concatenate(V).tolist(), [], np.concatenate(F).tolist())
    low = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(low)
    clean(mesh, size * 1e-5)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = low; low.select_set(True)
    for _ in range(8):                                       # 一次不一定減得到，差一點就再減一次
        now = len(low.data.polygons)
        if now <= faces:
            break
        low.modifiers.new('fewer', 'DECIMATE').ratio = faces / now * .995
        bpy.ops.object.modifier_apply(modifier='fewer')
        clean(low.data, size * 1e-6)
        if len(low.data.polygons) >= now:
            break
    if not 4 <= len(low.data.polygons) <= faces:
        raise ValueError(T('這個模型太碎，自動減面減不到 {faces} 個三角形（減到 {count} 個就停了）。請改用「由 AI 重做線條」，或把數字調高', faces=faces, count=len(low.data.polygons)))
    bpy.ops.object.shade_smooth()
    return low


def clean(mesh, gap):
    b = bmesh.new(); b.from_mesh(mesh)
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=gap)
    bmesh.ops.dissolve_degenerate(b, edges=b.edges, dist=gap)
    bmesh.ops.triangulate(b, faces=b.faces)
    bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context='VERTS')
    b.to_mesh(mesh); b.free(); mesh.update()


def unwrap(low, pixels):
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.15, margin_method='FRACTION', island_margin=8 / pixels)
    bpy.ops.object.mode_set(mode='OBJECT')


def distance(high, low):
    """[低模離高模, 高模離低模] 每個取樣點的 (距離, 外面看不看得到)"""
    H, L = tris(high), tris([low])
    TH, TL = trees(H), trees(L)
    return [gaps(of, to, 2000) for of, to in ((L, TH), (H, TL))]


def bake(high, low, image, kind, far):
    """把高模的東西烤到低模的 image"""
    nt = low.data.materials[0].node_tree
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = image
    nt.nodes.active = t
    s = bpy.context.scene
    s.render.engine, s.cycles.device, s.cycles.samples = 'CYCLES', 'CPU', 1
    bpy.ops.object.select_all(action='DESELECT')
    for o in (*high, low):
        o.select_set(True)
    bpy.context.view_layer.objects.active = low
    bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=far, max_ray_distance=far * 2.2, margin=4)
    return t


def glow(materials):
    """讓每個材質直接發出自己的顏色，烤出來才是原本的顏色，不受光線和金屬影響。回傳還原用的函式"""
    undo = []
    for m in materials:
        if not m.use_nodes:
            m.use_nodes = True
            b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = m.diffuse_color
        nt = m.node_tree
        out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None) or nt.nodes.new('ShaderNodeOutputMaterial')
        have = [n for k in COLOR_NODES for n in nt.nodes if n.type == k]
        e = nt.nodes.new('ShaderNodeEmission')
        if have:
            color = have[0].inputs[COLOR_NODES[have[0].type]]
            e.inputs['Color'].default_value = color.default_value
            if color.links:
                nt.links.new(color.links[0].from_socket, e.inputs['Color'])
        was = out.inputs['Surface'].links[0].from_socket if out.inputs['Surface'].links else None
        nt.links.new(e.outputs[0], out.inputs['Surface'])
        undo.append((nt, e, was, out))
    def back():
        for nt, e, was, out in undo:
            nt.nodes.remove(e)
            if was:
                nt.links.new(was, out.inputs['Surface'])
    return back


def surface(high):
    """粗糙度、金屬度：每種材質照面積平均。回傳 (粗糙度, 金屬度, 有沒有用貼圖或透明，帶不過去)"""
    total, value, lost = 0, np.zeros(2), False
    for o in high:
        area, slot = np.empty(len(o.data.polygons), 'f'), np.empty(len(o.data.polygons), 'i')
        o.data.polygons.foreach_get('area', area); o.data.polygons.foreach_get('material_index', slot)
        for i, m in enumerate(o.data.materials):
            b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m and m.node_tree else None
            a = float(area[slot == i].sum())
            rough, metal, alpha = [b.inputs[k] for k in ('Roughness', 'Metallic', 'Alpha')] if b else (None,) * 3
            value += a * np.array([.8 if not b or rough.links else rough.default_value, 0 if not b or metal.links else metal.default_value]); total += a
            lost = lost or bool(b and a and (rough.links or metal.links or alpha.links or alpha.default_value < .99))
    return *(value / max(total, 1e-9)).tolist(), lost


def make(faces, pixels, limit, name, notes):
    """場景裡的網格當高模，做出低模。回傳 (低模, 有沒有顏色貼圖)"""
    high = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    for o in high:
        o.name = PREFIX + o.name.removeprefix(PREFIX)
    box = np.concatenate([v for _, v, _, _ in tris(high)])
    size = float((box.max(0) - box.min(0)).max())
    low = reduce(high, faces, size, name)
    v = np.array([p.co for p in low.data.vertices]); lo, wide = v.min(0), np.maximum(v.max(0) - v.min(0), 1e-9)
    grow = (box.max(0) - box.min(0)) / wide                                                # 減面會讓尖端縮進去一點：把整體大小拉回跟原本一樣
    if (np.abs(grow - 1) < .2).all():
        low.data.vertices.foreach_set('co', ((v - lo) * grow + box.min(0)).ravel()); low.data.update()
    unwrap(low, pixels)
    away = distance(high, low)
    off = max(outer95(*a) for a in away) / size                                            # 跟 check_high.py 一樣，只算外面看得到的
    if off > limit:
        notes.append(T('減面之後跟原本差 {off:.1%}（上限 {limit:.1%}），檢查不會過。請把三角形數量調高，或改用「由 AI 重做線條」', off=off, limit=limit))
    far = min(max(float(max(d.max() for d, _ in away)) * 1.3, size * .01), size * .05)
    m = bpy.data.materials.new(name); m.use_nodes = True
    low.data.materials.append(m)
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Roughness'].default_value, b.inputs['Metallic'].default_value, lost = surface(high)
    if lost:
        notes.append(T('原本的粗糙度、金屬度貼圖和透明的部分帶不過來，整個模型用同一個粗糙度，都不透明'))
    bump = bpy.data.images.new(f'{name}_normal', pixels, pixels, is_data=True)
    t = bake(high, low, bump, 'NORMAL', far); bump.pack()
    n = nt.nodes.new('ShaderNodeNormalMap')
    nt.links.new(t.outputs['Color'], n.inputs['Color']); nt.links.new(n.outputs['Normal'], b.inputs['Normal'])
    color = bpy.data.images.new(f'{name}_color', pixels, pixels, alpha=True)
    back = glow({s for o in high for s in o.data.materials if s})
    t = bake(high, low, color, 'EMIT', far); back()
    px = np.empty(pixels * pixels * 4, 'f'); color.pixels.foreach_get(px); px = px.reshape(-1, 4)
    done = px[:, 3] > 0                                                                    # 沒烤到的地方是透明的，留著讓檢查看得到
    full = px[:, 3] > .999                                                                 # 邊緣只烤到一部分的點顏色不準，不拿來判斷是不是單色
    px[done] /= px[done, 3:]                                                               # 那些點會偏暗，調回來
    if full.any() and (px[full, :3].max(0) - px[full, :3].min(0)).max() < .03:              # 整個同一種顏色：不用貼圖
        rgb = px[full, :3].mean(0)
        nt.nodes.remove(t); bpy.data.images.remove(color)
        b.inputs['Base Color'].default_value = (*np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4).tolist(), 1)
        return low, False
    dark = done & (px[:, :3].max(1) < 1 / 255)                                             # 全黑會被當成沒烤到：真的有烤到的，調亮一點點（看不出來）
    px[dark, :3] = 1 / 255
    color.pixels.foreach_set(px.ravel()); color.update(); color.pack()
    nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    return low, True
