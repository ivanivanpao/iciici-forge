"""在 Blender 裡執行：在乾淨的場景裡比對高模和最後匯出的 .glb。跟建模腳本分開跑，腳本影響不到這裡量到的結果。AI 不能改這支。

  blender --background --factory-startup --python-exit-code 1 --python check_high.py -- <高模.blend> <all|named> <結果.json> [<model.glb> <規格.json> <並排圖.png>]

all：檔案裡的網格都是高模（inputs/high.blend）；named：只有名稱是 High- 開頭的（你的 source.blend、AI 腳本做的）。
沒給 model.glb 就只列出高模裡有什麼（開工前用）。結果最後一行印 HIGH_OK 或 HIGH_FAIL。
"""
import json, math, sys, traceback
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix, Vector
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
from language import T
from high import gaps, load_high, nearest, outer95, sample, trees, tris

args = sys.argv[sys.argv.index('--') + 1:]
SAMPLES = 4000                               # 量距離時，兩個方向各取幾個點
BAKE_SAMPLES = 40000                         # 量漏烤要取比較多點：該有凹凸的地方常常只佔一成，取 4000 點時同一個模型換一批點會差好幾個百分點
BUMP, FLAT = 15, 2                           # 高模的面跟低模差超過 15 度，烤出來的圖片卻幾乎是平的（2 度以內），算漏烤


def normal_image(material):
    """材質接在 Normal 上的圖片 (寬, 高, 像素)，沒有就是 None"""
    for n in material.node_tree.nodes if material and material.node_tree else ():
        if n.type == 'NORMAL_MAP' and n.inputs['Color'].links:
            i = getattr(n.inputs['Color'].links[0].from_node, 'image', None)
            if i:
                w, h = i.size
                px = np.empty(w * h * i.channels, 'f'); i.pixels.foreach_get(px)
                return w, h, px.reshape(h, w, i.channels)
    return None


def baked(low, points, high_trees):
    """高模的凹凸有沒有烤進圖片。回傳 {points: 量了幾個點, bumps: 應該有凹凸的比例, missing: 其中烤成平的比例, wrong: 烤到背面的比例}；沒有凹凸圖片是 None"""
    pics, bumps, missing, wrong, count = {}, 0, 0, 0, 0
    for m, t, b, p in points:
        o, _, _, loops = low[m]
        mat = o.data.materials[o.data.loop_triangles[t].material_index] if o.data.materials else None
        if mat not in pics:
            pics[mat] = normal_image(mat)
        if not pics[mat] or not o.data.uv_layers:
            continue
        w, h, px = pics[mat]
        uv, face = np.zeros(2), np.zeros(3)
        for k, l in enumerate(loops[t]):
            uv += b[k] * np.array(o.data.uv_layers[0].uv[int(l)].vector); face += b[k] * np.array(o.data.corner_normals[int(l)].vector)
        c = px[int(uv[1] % 1 * h) % h, int(uv[0] % 1 * w) % w]
        tilt = math.degrees(math.acos(max(-1, min(1, c[2] * 2 - 1))))
        face = o.matrix_world.to_3x3() @ Vector(face)
        want = math.degrees(face.angle(nearest(high_trees, p)[1], 0))
        count += 1; wrong += tilt > 90
        if want > BUMP:
            bumps += 1; missing += tilt < FLAT
    return {'points': count, 'bumps': bumps / count, 'missing': missing / max(bumps, 1), 'wrong': wrong / count} if count else None


def clay(material=None):
    """看形狀用的灰色材質；material：留著它的凹凸圖片"""
    m = material or bpy.data.materials.new('clay')
    m.use_nodes = True
    b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if b:
        for k, v in (('Base Color', (.45, .45, .45, 1)), ('Roughness', .6), ('Metallic', 0), ('Alpha', 1)):
            for link in list(b.inputs[k].links):
                m.node_tree.links.remove(link)
            b.inputs[k].default_value = v
    return m


def picture(high, low, view, out):
    """高模（左）、低模（右）並排，上面一排是規格的第一個截圖角度，下面一排是背後"""
    s = bpy.context.scene
    grey = clay()
    for o in high:
        if not o.data.materials:
            o.data.materials.append(grey)
        for i, m in enumerate(o.data.materials):
            if not m or not normal_image(m):                                 # 沒有凹凸圖片的只看形狀
                o.data.materials[i] = grey
    for m in {m for o in [*high, *low] for m in o.data.materials if m and m != grey}:
        clay(m)                                                              # 高模自己的凹凸圖片也留著：低模烤到的凹凸有一部分是從那裡來的
    box = np.array([o.matrix_world @ Vector(c) for o in [*high, *low] for c in o.bound_box])
    mid, r = Vector((box.min(0) + box.max(0)) / 2), float(np.linalg.norm(box.max(0) - box.min(0))) / 2
    x, y, z = view
    look = Vector((x, -z, y)).normalized()                                   # 規格的角度是 Godot 座標（Y 朝上）
    if abs(look.z) > .95:                                                    # 正上方看不出凹凸，改成斜的
        look = Vector((.6, -.6, .5)).normalized()
    turn = look.to_track_quat('Z', 'Y').to_matrix()
    right, up = turn.col[0], turn.col[1]
    for row, angle in ((.5, 0), (-.5, math.pi)):
        for side, objects in ((-.5, high), (.5, low)):
            move = Matrix.Translation(right * side * 2.1 * r + up * row * 2.1 * r) @ Matrix.Rotation(angle, 4, 'Z') @ Matrix.Translation(-mid)
            for o in objects:
                c = bpy.data.objects.new('shot', o.data); s.collection.objects.link(c)
                c.matrix_world = move @ o.matrix_world
    for o in s.objects:                                                      # 只拍排好的那幾份；看不見的碰撞外形也不拍
        o.hide_render = not o.name.split('.')[0] == 'shot'
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); s.collection.objects.link(cam)
    cam.data.type, cam.data.ortho_scale, cam.data.clip_end = 'ORTHO', 4.2 * r, 20 * r
    cam.matrix_world = Matrix.Translation(look * 8 * r) @ turn.to_4x4()
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); s.collection.objects.link(sun)
    sun.data.energy = 3
    sun.matrix_world = (look + right * -.8 + up * .8).to_track_quat('Z', 'Y').to_matrix().to_4x4()
    s.world = bpy.data.worlds.new('w'); s.world.use_nodes = True
    s.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.5, .55, .6, 1)
    s.camera, s.render.engine, s.cycles.device, s.cycles.samples, s.cycles.use_denoising = cam, 'CYCLES', 'CPU', 16, False
    s.view_settings.view_transform = 'Standard'
    s.render.resolution_x = s.render.resolution_y = 900
    s.render.image_settings.file_format, s.render.filepath = 'PNG', str(out)
    bpy.ops.render.render(write_still=True)


def main():
    src, which, result = Path(args[0]).resolve(), args[1], Path(args[2]).resolve()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    high = load_high(src, which == 'all')
    H = tris(high)
    info = []
    for o, v, t, _ in H:
        info.append({'name': o.name, 'triangles': len(t), 'min': [round(float(x), 4) for x in v.min(0)], 'max': [round(float(x), 4) for x in v.max(0)], 'uv': bool(o.data.uv_layers),
                     'materials': [m.name for m in o.data.materials if m]})
    out = {'objects': info, 'triangles': sum(i['triangles'] for i in info)}
    if len(args) > 3 and high:
        glb, spec, shot = Path(args[3]).resolve(), json.loads(Path(args[4]).read_text('utf-8-sig')), Path(args[5]).resolve()
        had = set(bpy.context.scene.objects)
        bpy.ops.import_scene.gltf(filepath=str(glb))
        low = [o for o in bpy.context.scene.objects if o not in had and o.type == 'MESH' and not o.name.split('.')[0].endswith(('-colonly', '-convcolonly'))]
        L = tris(low)
        TH, TL = trees(H), trees(L)
        points = sample(L, BAKE_SAMPLES)
        away = {'low': gaps(L, TH, SAMPLES), 'high': gaps(H, TL, SAMPLES)}         # 外面看不到的面不算：遊戲裡看不到，低模不用做
        box = np.concatenate([v for _, v, _, _ in H])
        out.update(size=float((box.max(0) - box.min(0)).max()), low_triangles=sum(len(t) for _, _, t, _ in L),
                   distance={k: {'p95': outer95(d, seen), 'most': float(d.max()), 'hidden': float(1 - seen.mean())} for k, (d, seen) in away.items()}, bake=baked(L, points, TH))
        picture(high, low, (spec.get('views') or [{'dir': [1, .6, 1]}])[0].get('dir') or [1, .6, 1], shot)
    result.write_text(json.dumps(out, ensure_ascii=False), 'utf-8')
    print('HIGH_OK', flush=True)
    return 0


try:
    code = main()
except Exception:
    traceback.print_exc()
    print('HIGH_FAIL ' + T('高模的檢查出錯'), flush=True)
    code = 1
sys.stdout.flush()
if code:
    sys.exit(code)
