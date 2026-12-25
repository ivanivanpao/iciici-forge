"""在 Blender 裡執行：把外面的模型檔轉成乾淨的 .blend，量出大小和內容。AI 不會用到這支。

  blender --background --factory-startup --python-exit-code 1 --python import_model.py -- <模型檔> <輸出.blend> <結果.json> <選項.json>

選項：height（要縮放成幾公尺，null 是不縮放）、by（height 量哪裡：height 高度、longest 最長的一邊）、place（底部放到地板、置中）、
collision（加一個簡單的碰撞外形）、max_texture（貼圖最大幾點）、
list（只看有哪些動作，不轉檔）、clips（只留這些動作，null 是全部留著）、
faces（太細了，要一個最多這麼多三角形的）、ai（faces 由 AI 做：這裡只整理好高模）、name、max_high_distance。
有 faces 時原本的網格是高模（High- 開頭），骨架和動作不留；沒有 ai 就在這裡減好面（見 fewer.py）。
不會動的模型：每個網格都套用位置、旋轉、縮放和修改器。有骨架或動作的：保留原本的結構，縮放和骨架的位置做進網格、骨頭和動作裡。
.blend 是外來的檔案：只把物件拿進空的場景，不開啟原檔，並拿掉腳本和會執行程式的驅動器。
結果最後一行印 IMPORT_OK 或 IMPORT_FAIL。
"""
import base64, json, math, re, struct, sys, traceback
from pathlib import Path
from urllib.parse import unquote
import bmesh, bpy
import numpy as np
from mathutils import Matrix, Vector
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
from language import T
import fewer
from high import PREFIX

args = sys.argv[sys.argv.index('--') + 1:]
src, out, result, options = [Path(a).resolve() for a in args[:4]]
opt = json.loads(options.read_text('utf-8'))
notes = []
COLLISION = 'Hit-convcolonly'                # 匯出後 Godot 會變成看不見的碰撞體（見 docs/conventions.md）
GENERIC = re.compile(r'(armature(\.\d+)?|mixamo\.com|(base)?layer\d*|scene|root|take \d+)$', re.I)       # 動作名稱裡沒有意義的部分


RATES = (24, 25, 30, 48, 50, 60, 90, 100, 120)       # 常見的每秒格數


def gltf_rate(path):
    """.glb、.gltf 的動作是用秒數記的，沒有寫每秒幾格。從關鍵影格的間隔反推：每一格都剛好落在整數格上的最小那一種。
    沒有動作是 None；都對不上（格數不固定）時照最短的間隔算，最少 24"""
    try:
        t = np.array(sorted(gltf_times(path)))
    except (KeyError, IndexError, TypeError, ValueError, OSError, struct.error):
        return None                                          # 檔案寫錯的話，等一下匯入時會說
    if len(t) < 2:
        return None
    for r in RATES:
        if np.abs(t * r - np.round(t * r)).max() < 0.02:
            return r
    gap = np.diff(t)
    return int(np.clip(round(1 / gap[gap > 1e-4].min()), RATES[0], RATES[-1])) if (gap > 1e-4).any() else None


def gltf_times(path):
    """全部動作的關鍵影格在第幾秒"""
    raw = path.read_bytes()
    if raw[:4] == b'glTF':
        n = struct.unpack_from('<I', raw, 12)[0]
        d, inside = json.loads(raw[20:20 + n]), raw[28 + n:]
    else:
        d, inside = json.loads(raw.decode('utf-8-sig')), b''
    bufs, times = {}, set()
    for i in {s['input'] for a in d.get('animations') or [] for s in a['samplers']}:
        a = d['accessors'][i]
        if 'bufferView' not in a:
            continue
        v = d['bufferViews'][a['bufferView']]
        if v['buffer'] not in bufs:
            uri = d['buffers'][v['buffer']].get('uri')
            bufs[v['buffer']] = inside if uri is None else base64.b64decode(uri.partition(',')[2]) if uri.startswith('data:') else (path.parent / unquote(uri)).read_bytes()
        at = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        step = v.get('byteStride') or 4
        times.update(struct.unpack_from('<f', bufs[v['buffer']], at + k * step)[0] for k in range(a['count']))
    return times


def scene_objects():
    return list(bpy.context.scene.objects)


def is_hit(o):
    """檔案裡本來就有的碰撞外形（例如從 Godot 專案或這套工具匯出的模型）：看不見，不算進大小、材質、面數"""
    return o.name.split('.')[0].endswith(('-colonly', '-convcolonly'))


def meshes():
    return [o for o in scene_objects() if o.type == 'MESH']


def load():
    """把檔案的內容放進空的場景"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ext, path = src.suffix.lower(), str(src)
    if ext in ('.glb', '.gltf'):
        bpy.context.scene.render.fps = gltf_rate(src) or 24        # 要在匯入之前設好，Blender 照它把秒數換成格數
        bpy.ops.import_scene.gltf(filepath=path, disable_bone_shape=True)
    elif ext == '.fbx':
        bpy.ops.wm.fbx_import(filepath=path)
    elif ext == '.obj':
        bpy.ops.wm.obj_import(filepath=path)
    else:
        load_blend(path)


def load_blend(path):
    with bpy.data.libraries.load(path) as (have, want):
        want.scenes, want.actions = list(have.scenes), list(have.actions)        # 一個物件只會指定一個動作，其他的要另外拿
    came = [s for s in want.scenes if s]
    objects = list(dict.fromkeys(o for s in came for o in s.objects))
    if any(i.library for k in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.images) for i in k):
        raise ValueError(T('這個 .blend 有連結到別的 .blend 檔的東西。請先在 Blender 選「物件 > 關係 > 變成本地」（Make Local > All）再存檔'))
    if any(o.instance_type != 'NONE' for o in objects):
        raise ValueError(T('這個 .blend 有「實例」（Instance）物件。請先在 Blender 選「物件 > 套用 > 使實例變為真實」（Make Instances Real）再存檔'))
    if len(came) > 1:
        notes.append(T('檔案裡有 {count} 個場景，全部的物件都匯入了', count=len(came)))
    for o in objects:
        if o.name not in bpy.context.scene.collection.objects:
            bpy.context.scene.collection.objects.link(o)
    if came:                                                 # 動作是照原本場景的每秒格數做的，不帶過來長度會變
        r, old = bpy.context.scene.render, came[0].render
        r.fps, r.fps_base = old.fps, old.fps_base
    for s in came:
        bpy.data.scenes.remove(s)
    names, lost = {o.name for o in objects if o.type == 'ARMATURE' or o.animation_data and (o.animation_data.action or o.animation_data.nla_tracks)}, []
    for a in list(bpy.data.actions):                          # 只收給會動的物件的；給別的物件的、沒在用的舊動作不要混進來
        if not any(s.users() or s.target_id_type == 'OBJECT' and s.name_display in names for s in a.slots):
            lost.append(a.name); bpy.data.actions.remove(a)
    if lost:
        notes.append(T('這些動作不是給場景裡會動的物件的，沒有匯入：{lost}。要的話，先在 Blender 把它指定給骨架再存檔', lost=T('、').join(lost)))
    bpy.context.view_layer.update()


def drop_code():
    """拿掉會執行程式的東西：文字區塊裡的腳本、寫了 Python 算式的驅動器"""
    n = len(bpy.data.texts)
    for t in list(bpy.data.texts):
        bpy.data.texts.remove(t)
    blocks = [i for name in ('objects', 'meshes', 'materials', 'armatures', 'shape_keys', 'node_groups', 'curves', 'lights', 'cameras', 'worlds') for i in getattr(bpy.data, name)]
    for b in [*blocks, *(m.node_tree for m in bpy.data.materials if m.node_tree)]:
        for d in list(b.animation_data.drivers) if b.animation_data else ():
            if d.driver.type == 'SCRIPTED' and not d.driver.is_simple_expression:
                b.animation_data.drivers.remove(d); n += 1
    if n:
        notes.append(T('拿掉了檔案裡夾帶的 {n} 段腳本，沒有執行', n=n))


def flatten():
    """不會動的模型：套用修改器、位置、旋轉、縮放，只留下網格"""
    keep, graph = [], bpy.context.evaluated_depsgraph_get()
    for o in scene_objects():
        if o.type in ('MESH', 'CURVE', 'SURFACE', 'FONT', 'META'):
            mesh = bpy.data.meshes.new_from_object(o.evaluated_get(graph), depsgraph=graph)
            mesh.transform(o.matrix_world)
            if o.matrix_world.determinant() < 0:                 # 鏡射過的物件，面會朝內
                mesh.flip_normals()
            keep.append((o.name, mesh))
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for name, mesh in keep:
        if mesh.polygons:
            bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, mesh))
    bpy.context.view_layer.update()


def curves_of(o):
    """這個物件的動作曲線（一個動作可以同時存好幾個物件的，只拿自己的）"""
    for a in bpy.data.actions:
        mine = {s.handle for s in a.slots if s.target_id_type == 'OBJECT' and (s.name_display == o.name or o in s.users())}
        for bag in [b for l in a.layers for s in l.strips for b in s.channelbags if b.slot_handle in mine]:
            yield from bag.fcurves


def times(curve, k):
    for p in curve.keyframe_points:
        p.co.y *= k; p.handle_left.y *= k; p.handle_right.y *= k
    curve.update()


def bake_scale(s):
    """會動的模型：保留結構，把縮放（再乘上 s 倍）做進網格、骨架和動作裡，每個物件的縮放都變成 1。
    縮放留在物件上的話，匯出後骨架會多縮一次。每一層的縮放要三個方向一樣，只有最末端的網格可以不一樣"""
    for o in list(meshes()):
        if not o.data.polygons and not o.children:
            bpy.data.objects.remove(o)
    todo = [(o, s) for o in scene_objects() if not o.parent]
    while todo:
        o, above = todo.pop()
        if o.type in ('MESH', 'ARMATURE') and o.data.users > 1:
            o.data = o.data.copy()
        loc, rot, size = o.matrix_parent_inverse.decompose()
        o.matrix_parent_inverse = Matrix.Translation(loc * above) @ rot.to_matrix().to_4x4()
        here = above * sum(size) / 3                         # 這個物件的位置要乘幾倍
        own = Vector(o.scale)
        whole = here * sum(own) / 3                          # 它的內容和下一層要乘幾倍
        o.location *= here; o.scale = (1, 1, 1)
        for c in curves_of(o):
            if c.data_path == 'location':
                times(c, here)
            elif c.data_path == 'scale' and own[c.array_index]:
                times(c, 1 / own[c.array_index])
            elif c.data_path.startswith('pose.bones') and c.data_path.endswith('.location'):
                times(c, whole)
        if o.type == 'MESH':
            o.data.transform(Matrix.Diagonal((*(own * here), 1)) if not o.children else Matrix.Scale(whole, 4), shape_keys=True)
        elif o.type == 'ARMATURE':
            o.data.transform(Matrix.Scale(whole, 4))
            for b in o.pose.bones:
                b.location *= whole
        todo += [(c, whole) for c in o.children]
    bpy.context.view_layer.update()


def move_tops(move):
    """會動的模型：整個搬過去。最上層的物件有位置動作的話，動作也一起搬"""
    for o in scene_objects():
        if not o.parent:
            o.location += Vector(move.tolist())
            for c in curves_of(o):
                if c.data_path == 'location':
                    for p in c.keyframe_points:
                        for at in (p.co, p.handle_left, p.handle_right):
                            at.y += move[c.array_index]
                    c.update()
    bpy.context.view_layer.update()


def settle_rigs():
    """骨架物件的位置和方向做進骨頭裡，物件自己放回原點，之後在 Blender 打開比較好改。整個骨架物件自己有動作的不動"""
    still = lambda o: not any(c.data_path in ('location', 'scale') or c.data_path.startswith('rotation') for c in curves_of(o))
    for a in [o for o in scene_objects() if o.type == 'ARMATURE']:
        up = [a]
        while up[-1].parent:
            up.append(up[-1].parent)
        for o in up:
            drop_still_curves(o)
        if not all(map(still, up)) or a.parent_type == 'BONE':
            continue
        place = a.matrix_world.copy()
        a.data.transform(place)
        for c in a.children:
            if c.parent_type != 'BONE':
                c.matrix_parent_inverse = place @ c.matrix_parent_inverse
        a.matrix_basis = Matrix()
        a.matrix_parent_inverse = a.parent.matrix_world.inverted() if a.parent else Matrix()
        bpy.context.view_layer.update()


def drop_still_curves(o):
    """拿掉整段都沒有變化的物件曲線（很多軟體匯出時每個物件都會寫），值留在物件上"""
    mine = {(a.name, s.handle) for a in bpy.data.actions for s in a.slots if s.target_id_type == 'OBJECT' and (s.name_display == o.name or o in s.users())}
    for a in bpy.data.actions:
        for b in [b for l in a.layers for s in l.strips for b in s.channelbags if (a.name, b.slot_handle) in mine]:
            for c in list(b.fcurves):
                y = [p.co.y for p in c.keyframe_points]
                if not c.data_path.startswith('pose.') and y and max(y) - min(y) < 1e-5 and abs(y[0] - getattr(o, c.data_path, [math.inf] * 4)[c.array_index]) < 1e-4:
                    b.fcurves.remove(c)


def points():
    """全部網格的頂點（世界座標），用骨架靜止時的姿勢"""
    rigs = [(a, a.pose_position) for a in bpy.data.armatures]
    for a, _ in rigs:
        a.pose_position = 'REST'
    bpy.context.view_layer.update()
    graph, parts = bpy.context.evaluated_depsgraph_get(), []
    for o in meshes():
        if is_hit(o):
            continue
        e = o.evaluated_get(graph); m = e.to_mesh()
        v = np.empty(len(m.vertices) * 3, 'f'); m.vertices.foreach_get('co', v)
        w = np.array(e.matrix_world)
        parts.append(v.reshape(-1, 3) @ w[:3, :3].T + w[:3, 3]); e.to_mesh_clear()
    for a, p in rigs:
        a.pose_position = p
    bpy.context.view_layer.update()
    return np.concatenate(parts)


def fit(v, moving):
    """縮放到要的大小、底部放到地板並置中。回傳新的頂點"""
    lo, hi = v.min(0), v.max(0)
    s, move = 1.0, np.zeros(3)
    if opt.get('height'):
        now = float((hi - lo).max() if opt.get('by') == 'longest' else hi[2] - lo[2])
        if now < 1e-6:
            raise ValueError(T('這個模型沒有高度（是平的），請改成用「最長的一邊」設定大小'))
        s = opt['height'] / now
    if opt.get('place'):
        move = -np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]) * s
    m = Matrix.Translation(Vector(move.tolist()))
    if moving and (abs(s - 1) > 1e-6 or any(abs(x - 1) > 1e-4 for o in scene_objects() for x in (*o.scale, *o.matrix_parent_inverse.to_scale()))):
        bake_scale(s)
        if np.abs(points() - v * s).max() > 0.005 * float((hi - lo).max()) * s:
            raise ValueError(T('這個會動的模型，縮放寫得太複雜，套用後形狀會跑掉。請先在 Blender 把每個物件的縮放套用好（Ctrl+A > Scale），再匯入一次'))
    if moving:
        move_tops(move); settle_rigs()
        if np.abs(points() - (v * s + move)).max() > 0.005 * float((hi - lo).max()) * s:
            raise ValueError(T('這個會動的模型，結構太複雜，搬到地板中間之後形狀會跑掉。請先在 Blender 把骨架和網格的位置套用好，再匯入一次；或取消「底部放到地板、置中」'))
    else:
        for o in meshes():
            o.data.transform(m @ Matrix.Scale(s, 4))
    bpy.context.view_layer.update()
    return v * s + move


def fix_materials():
    """沒有材質的補上灰色；找不到的貼圖拿掉（不然會變成粉紅色）；貼圖收進檔案裡，太大的縮小"""
    bare = [o for o in meshes() if not is_hit(o) and not any(s.material for s in o.material_slots)]
    if bare:
        grey = bpy.data.materials.new('Imported-grey'); grey.use_nodes = True
        grey.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.5, .5, .5, 1)
        for o in bare:
            o.data.materials.clear(); o.data.materials.append(grey)
        notes.append(T('{count} 個網格沒有材質，補上灰色', count=len(bare)))
    lost = [i for i in bpy.data.images if i.source in ('FILE', 'TILED') and not i.packed_file and not Path(bpy.path.abspath(i.filepath, library=i.library)).is_file()]
    if lost:
        for t in [m.node_tree for m in bpy.data.materials if m.node_tree] + list(bpy.data.node_groups):
            for n in [n for n in t.nodes if n.type == 'TEX_IMAGE' and n.image in lost]:
                t.nodes.remove(n)
        notes.append(T('找不到這些貼圖，模型上不會有：{x}。找到檔案的話，跟模型一起選，再匯入一次', x=T('、').join(sorted({Path(i.filepath.replace(chr(92), '/')).name or i.name for i in lost}))))
        for i in lost:
            bpy.data.images.remove(i)
    bpy.data.orphans_purge(do_recursive=True)
    top, small = opt.get('max_texture'), []
    for i in [i for i in bpy.data.images if i.source in ('FILE', 'GENERATED') and i.size[0]]:
        w, h = i.size
        if top and not opt.get('faces') and max(w, h) > top:
            k = top / max(w, h)
            i.scale(max(1, round(w * k)), max(1, round(h * k))); i.pack()
            small.append(T('{name}（原本 {w}×{h}）', name=i.name, w=w, h=h))
        elif not i.packed_file:
            i.pack()
    if small:
        notes.append(T('貼圖超過上限，縮小到 {top}：{small}。要更清楚的話，先在 spec.json 的 checks.max_texture 調高上限，再匯入一次', top=top, small=T('、').join(small)))


def add_collision(v):
    """用 70 個方向上最外面的點包成一個凸的外形，面數很少"""
    if (v.max(0) - v.min(0)).min() < 1e-3:
        notes.append(T('模型是平的，沒有加碰撞外形')); return False
    n = 64
    z = 1 - 2 * (np.arange(n) + .5) / n; a = np.arange(n) * math.pi * (3 - math.sqrt(5)); r = np.sqrt(1 - z * z)
    ways = np.concatenate([np.stack([r * np.cos(a), r * np.sin(a), z], 1), np.eye(3), -np.eye(3)])
    pts = v[np.unique(np.array([int(np.argmax(v @ w)) for w in ways]))]
    b = bmesh.new()
    for p in pts:
        b.verts.new(p.tolist())
    r_ = bmesh.ops.convex_hull(b, input=b.verts)
    bmesh.ops.delete(b, geom=[g for g in {*r_['geom_interior'], *r_['geom_unused']} if isinstance(g, bmesh.types.BMVert)], context='VERTS')
    mesh = bpy.data.meshes.new(COLLISION); b.to_mesh(mesh); b.free()
    if not mesh.polygons:
        notes.append(T('碰撞外形做不出來，沒有加')); return False
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(COLLISION, mesh))
    return True


def only_high():
    """太細了要重做時：只留要當高模的網格（靜止時的樣子）。碰撞外形不要；檔案是之前減過面的，就用裡面的高模"""
    for a in bpy.data.armatures:
        a.pose_position = 'REST'
    for o in meshes():
        if is_hit(o):
            bpy.data.objects.remove(o)
    if any(o.name.startswith(PREFIX) for o in meshes()):
        for o in meshes():
            if not o.name.startswith(PREFIX):
                bpy.data.objects.remove(o)
    bpy.context.view_layer.update()


def rate():
    return bpy.context.scene.render.fps / bpy.context.scene.render.fps_base


def clean_clips():
    """把動作改成 Godot 和規格收得下的名稱，只留 opt['clips'] 選的。回傳 {名稱: {seconds, loop}}"""
    fps, out_, renamed = rate(), {}, {}
    for a in list(bpy.data.actions):
        old = a.name
        parts = [p for p in old.split('|') if p and not GENERIC.match(p)]
        name = re.sub(r'[^A-Za-z0-9_]+', '_', parts[-1] if parts else 'clip').strip('_')
        loop = bool(re.search(r'loop|cycle|idle|walk|run', name, re.I))
        name = re.sub(r'^(loop|cycle)_*|_*(loop|cycle)$', '', name, flags=re.I)
        name = name if re.match('[A-Za-z]', name) else 'clip' + ('_' + name if name else '')
        base, n = name, 2
        while name in out_:
            name, n = f'{base}_{n}', n + 1
        a.name, a.use_fake_user = name, True
        out_[name] = {'seconds': round(float(a.frame_range[1] - a.frame_range[0]) / fps, 3), 'loop': loop}
        if name != old:
            renamed[name] = T('動作「{old}」改名成 {name}', old=old, name=name)
    keep = opt.get('clips')
    if keep is not None:
        miss = [n for n in keep if n not in out_]
        if miss:
            raise ValueError(T('檔案裡沒有這些動作：{miss}。有的是：{out}', miss=T('、').join(miss), out=T('、').join(out_) or T('沒有任何動作')))
        drop_clips([n for n in out_ if n not in keep])
        out_ = {n: v for n, v in out_.items() if n in keep}
    notes.extend(t for n, t in renamed.items() if n in out_)
    return out_


def drop_clips(names):
    """拿掉不要的動作，和排著它們的 NLA 軌道"""
    for o in [*bpy.data.objects, *bpy.data.shape_keys]:
        for t in list(o.animation_data.nla_tracks) if o.animation_data else ():
            if any(s.action and s.action.name in names for s in t.strips):
                o.animation_data.nla_tracks.remove(t)
    for n in names:
        bpy.data.actions.remove(bpy.data.actions[n])


def colors(objects):
    """有幾種不同的單色材質"""
    return len({tuple(round(c, 2) for c in n.inputs['Base Color'].default_value[:3]) for o in objects for m in o.data.materials if m and m.node_tree for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'})


def used(objects):
    return [n.image for o in objects for m in o.data.materials if m and m.node_tree for n in m.node_tree.nodes if n.type == 'TEX_IMAGE']


def main():
    load()
    drop_code()
    if opt.get('list'):
        result.write_text(json.dumps({'clips': clean_clips(), 'fps': round(rate(), 2), 'notes': notes}, ensure_ascii=False), 'utf-8')
        print('IMPORT_OK', flush=True)
        return 0
    ready = [o for o in meshes() if is_hit(o)]
    if ready and not opt.get('collision'):
        for o in ready:
            bpy.data.objects.remove(o)
        ready = []
    if not any(o.data.polygons for o in meshes() if not is_hit(o)):
        raise ValueError(T('這個檔案裡沒有模型（沒有任何面）'))
    bones = sum(len(o.data.bones) for o in scene_objects() if o.type == 'ARMATURE')
    faces = opt.get('faces')
    moving = not faces and bool(bones or bpy.data.actions)
    clips = clean_clips() if moving or faces and opt.get('ai') or opt.get('clips') else {}
    if faces:
        only_high()
    if not moving:
        flatten()
    if faces:
        for a in list(bpy.data.actions):
            bpy.data.actions.remove(a)
    fix_materials()
    v = fit(points(), moving)
    visible = [o for o in meshes() if not is_hit(o)]
    count = lambda objects: sum(len(p.vertices) - 2 for o in objects for p in o.data.polygons)
    high = count(visible) if faces else 0
    if faces and high < opt['times'] * faces:
        raise ValueError(T('原本只有 {high} 個三角形，要是目標（{faces}）的 {times} 倍以上才適合重做。請填 {x} 以下；差不了多少的話，直接匯入、調高上限比較好', high=high, faces=faces, times=opt['times'], x=high // opt['times']))
    size = float((v.max(0) - v.min(0)).max())
    if not opt.get('height') and not 0.02 <= size <= 50:
        notes.append(T('最長的一邊是 {size:.3g} 公尺，檔案的單位可能不對。填上實際的大小，再匯入一次', size=size))
    colored = any(n.type == 'BSDF_PRINCIPLED' and n.inputs['Base Color'].links for m in bpy.data.materials if m.node_tree for n in m.node_tree.nodes) or bool(faces) and colors(visible) > 1
    if faces and not opt.get('ai'):
        low, colored = fewer.make(faces, opt['max_texture'], opt['max_high_distance'], opt['name'], notes)
        visible = [low]
        v = np.array([p.co for p in low.data.vertices])
    hit = bool(ready) and not faces                          # 本來就有的直接用，不再加一個
    if hit:
        notes.append(T('檔案裡本來就有碰撞外形，直接用它'))
    else:
        hit = bool(opt.get('collision')) and not moving and not opt.get('ai') and add_collision(v)
    r = {'min': [round(float(x), 4) for x in v.min(0)], 'max': [round(float(x), 4) for x in v.max(0)], 'meshes': len(visible),
         'triangles': count(visible), 'high': high, 'materials': len({s.material for o in visible for s in o.material_slots if s.material}),
         'images': [{'name': i.name, 'width': i.size[0], 'height': i.size[1]} for i in bpy.data.images if i.size[0] and (not faces or i in used(visible))], 'colored': colored,
         'bones': bones, 'clips': clips, 'collision': hit, 'fps': round(rate(), 2)}
    bpy.ops.wm.save_as_mainfile(filepath=str(out), copy=True, compress=True)
    result.write_text(json.dumps({**r, 'notes': notes}, ensure_ascii=False), 'utf-8')
    print('IMPORT_OK', flush=True)
    return 0


try:
    code = main()
except ValueError as e:
    print('IMPORT_FAIL ' + str(e).replace('\n', ' '), flush=True); code = 1
except Exception:
    traceback.print_exc()
    print('IMPORT_FAIL ' + T('Blender 讀不了 {name}，檔案可能壞了，或是 Blender 不支援的版本', name=src.name), flush=True)
    code = 1
sys.stdout.flush()
if code:
    sys.exit(code)
