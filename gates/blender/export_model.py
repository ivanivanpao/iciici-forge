"""在 Blender 裡執行：把模型檢查後匯出成 .glb。AI 不能改這支。

  blender --background --factory-startup --python-exit-code 1 --python export_model.py -- <來源> <輸出.glb> <spec.json> [<段落> <inputs 資料夾> [<外形的 shape.blend>]]

來源是 .py（AI 寫的）或 .blend（人手動做的）。兩種走同一套檢查。
段落：full（一次做完，沒寫就是這個）、shape（只做外形，另外存一份 shape.blend 給下一段用）、
motion（來源是 .py 時，先打開外形的 shape.blend，再執行 motion.py 的 animate()）。
腳本烘焙前會先在圖片鋪上固定的記號（bake_mark.py），哪裡漏烤寫進 bake.json。
高模（名稱 High- 開頭的物件）只用來烘焙和比對，不會匯出；AI 腳本做的高模另外存一份 high.blend 給 check_high.py 量。
結果最後一行印 MODEL_OK 或 MODEL_FAIL。
"""
import json, runpy, sys, traceback
from pathlib import Path
import bpy
from mathutils import Matrix
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
from language import T
import bake_mark
from high import drop_high, high_objects, load_high

args = sys.argv[sys.argv.index('--') + 1:]
src, out, spec_file = [Path(a).resolve() for a in args[:3]]
stage = args[3] if len(args) > 3 else 'full'
inputs = Path(args[4]).resolve() if len(args) > 4 else spec_file.parent / 'inputs'
spec = json.loads(spec_file.read_text('utf-8-sig'))
steps = spec.get('steps')                    # None：沒有 steps 的舊規格，照舊檢查
clips = spec['contract'].get('animations') or {} if 'anim' in (steps or {}) and stage != 'shape' else {}

# 帶得進 .glb 的材質節點。其他的（雜訊、波紋、漸層、凹凸…）只有 Blender 自己看得懂，匯出後會整個不見
EXPORTABLE_NODES = {'OUTPUT_MATERIAL', 'BSDF_PRINCIPLED', 'EMISSION', 'BSDF_TRANSPARENT', 'MIX_SHADER', 'TEX_IMAGE', 'NORMAL_MAP', 'UVMAP', 'TEX_COORD', 'MAPPING',
                    'SEPARATE_COLOR', 'SEPRGB', 'COMBINE_COLOR', 'COMBRGB', 'MIX', 'MIX_RGB', 'MATH', 'RGB', 'VALUE', 'VERTEX_COLOR', 'ATTRIBUTE', 'GROUP', 'REROUTE'}


def load_inputs():
    """你或素材提供的圖片先載入好：建模腳本不能讀檔，用檔名取用，例如 bpy.data.images['face.png']。
    高模載入後每個物件的名稱前面都有 High-"""
    if (steps or {}).get('high') in ('manual', 'asset'):
        load_high(inputs / 'high.blend')
    if (steps or {}).get('texture') in ('manual', 'asset') and inputs.is_dir():
        for f in sorted(inputs.iterdir()):
            if f.suffix.lower() in ('.png', '.jpg', '.jpeg'):
                i = bpy.data.images.load(str(f)); i.name = f.name; i.pack()


def is_collision(o):
    return o.name.split('.')[0].endswith(('-colonly', '-convcolonly'))


def armature_of(o):
    return next((m.object for m in o.modifiers if m.type == 'ARMATURE' and m.object), None)


def problems():
    bad, meshes = [], [o for o in bpy.context.scene.objects if o.type == 'MESH']
    visible = [o for o in meshes if not is_collision(o)]
    if not visible:
        bad.append(T('場景裡沒有可見的網格'))
    for o in meshes:
        if any(abs(s - 1) > 1e-3 for s in o.scale):
            bad.append(T('{name}：縮放沒有套用（Ctrl+A > Scale）', name=o.name))
        if not is_collision(o) and not any(s.material for s in o.material_slots):
            bad.append(T('{name}：沒有材質', name=o.name))
        if len(o.data.polygons) == 0:
            bad.append(T('{name}：沒有任何面', name=o.name))
    if steps is not None:
        for m in {s.material for o in visible for s in o.material_slots if s.material}:
            lost = lost_nodes(m)
            if lost:
                bad.append(T('材質 {name}：節點花紋（{lost}）匯出後會不見，要先烘焙成圖片，或改用單純的顏色', name=m.name, lost=T('、').join(lost)))
    if 'rig' in (steps or {}) and stage != 'shape':
        for o in visible:
            rig = armature_of(o)
            if rig:
                bones = {b.name for b in rig.data.bones if b.use_deform}
                deform = {g.index for g in o.vertex_groups if g.name in bones}
                loose = sum(not any(g.group in deform and g.weight > 0 for g in v.groups) for v in o.data.vertices)
                if loose:
                    bad.append(T('{name}：有 {loose} 個點沒有跟著任何骨頭（沒有權重），動起來會留在原地', name=o.name, loose=loose))
            elif not (o.parent and o.parent.type == 'ARMATURE' and o.parent_type == 'BONE'):
                bad.append(T('{name}：沒有綁到骨架（要有 Armature 修改器和權重，或把物件的父層設成某根骨頭）', name=o.name))
    return sorted(set(bad), key=bad.index)


def settle_high():
    """高模用完了：AI 腳本做的另存一份，然後從場景拿掉。回傳不能拿掉的原因"""
    high = high_objects()
    if 'high' not in steps:
        return [T('沒有勾「高模」，卻有 {count} 個名稱是 High- 開頭的物件（{high}）', count=len(high), high=T('、').join((o.name for o in high)))] if high else []
    if steps['high'] == 'script' and stage != 'motion':
        if not high:
            return [T('勾了「高模」，場景裡卻沒有名稱是 High- 開頭的網格')]
        out.parent.mkdir(parents=True, exist_ok=True)
        bpy.data.libraries.write(str(out.with_name('high.blend')), set(high))
    bad = [T('{name}：修改器 {name2} 用到高模 {name3}，匯出前高模會拿掉，請先套用這個修改器', name=o.name, name2=m.name, name3=t.name) for o in bpy.context.scene.objects if o not in high for m in o.modifiers
           for t in (getattr(m, 'target', None), getattr(m, 'object', None), getattr(m, 'auxiliary_target', None)) if t in high]
    if not bad:
        drop_high()
    return bad


def lost_nodes(m):
    """真的接到材質輸出、卻帶不進 .glb 的節點名稱"""
    if not m.node_tree:
        return []
    todo, seen = [n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output], {}
    while todo:
        n = todo.pop()
        if n.name not in seen:
            seen[n.name] = n
            todo += [link.from_node for i in n.inputs for link in i.links]
    inside = [n for g in seen.values() if g.type == 'GROUP' and g.node_tree for n in g.node_tree.nodes if n.type not in ('GROUP_INPUT', 'GROUP_OUTPUT')]
    return sorted({n.bl_label for n in [*seen.values(), *inside] if n.type not in EXPORTABLE_NODES})


def settle_clips(rest):
    """把每個動作整理成匯出程式一定看得到的樣子，並讓模型回到原本的姿勢。rest：做動作之前每個物件的位置。
    循環的動作加上 -loop，Godot 匯入後會自動設成循環，並把 -loop 去掉"""
    for a in list(bpy.data.actions):
        base = a.name.removesuffix('-loop')
        if base in clips:
            a.name = base + ('-loop' if clips[base].get('loop') else '')
    for o in bpy.context.scene.objects:
        used = {(t.strips[0].action.name) for t in (o.animation_data.nla_tracks if o.animation_data else ()) if t.strips and t.strips[0].action}
        for a in bpy.data.actions:
            slot = next((s for s in a.slots if s.target_id_type == 'OBJECT' and (s.name_display == o.name or o in s.users())), None)
            if slot and a.name not in used:
                o.animation_data_create()
                t = o.animation_data.nla_tracks.new(); t.name = a.name
                t.strips.new(a.name, int(a.frame_range[0]), a).action_slot = slot
        if o.animation_data:
            for t in o.animation_data.nla_tracks:
                t.mute = True                # 只是要讓匯出程式找得到，不要影響現在的姿勢
            o.animation_data.action = None
            if o.name in rest and rest[o.name][0] == o.parent:
                o.matrix_basis = rest[o.name][1]
        for b in o.pose.bones if o.type == 'ARMATURE' else ():
            b.matrix_basis = Matrix()


def places():
    return {o.name: (o.parent, o.matrix_basis.copy()) for o in bpy.context.scene.objects}


def describe():
    """外形裡有哪些物件：給寫動作的人看的，它看不到 .blend 的內容。座標是 Blender 的"""
    out = []
    for o in bpy.context.scene.objects:
        if o.type == 'MESH':
            p = [o.matrix_world @ v.co for v in o.data.vertices]
            out.append({'name': o.name, 'vertices': len(p), 'parent': o.parent.name if o.parent else None, 'origin': [round(x, 4) for x in o.matrix_world.translation],
                        'min': [round(min(v[i] for v in p), 4) for i in range(3)], 'max': [round(max(v[i] for v in p), 4) for i in range(3)],
                        'groups': [g.name for g in o.vertex_groups]})
    return out


def run_script(func):
    bake_mark.install()
    ns = runpy.run_path(str(src), run_name='model')
    if func not in ns:
        raise RuntimeError(T('{name} 裡沒有 {func}()', name=src.name, func=func))
    ns[func]()


def main():
    if src.suffix == '.blend':
        bpy.ops.wm.open_mainfile(filepath=str(src), use_scripts=False)     # 不執行 .blend 內嵌的腳本
        rest = places()
    elif stage == 'motion':
        bpy.ops.wm.open_mainfile(filepath=str(Path(args[5]).resolve()), use_scripts=False)
        rest = places()
        run_script('animate')
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)                   # 從空場景開始，結果才會每次一樣
        load_inputs()
        run_script('build')
        rest = places()
    if clips:
        settle_clips(rest if src.suffix == '.py' else {})
    bad = settle_high() if steps is not None else []
    bpy.context.view_layer.update()
    bad = bad or problems()
    if bad:
        print('MODEL_FAIL ' + T('；').join(bad), flush=True)
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    if stage == 'shape':
        out.with_name('shape.json').write_text(json.dumps(describe(), ensure_ascii=False), 'utf-8')
        for i in bpy.data.images:
            if i.is_dirty:                   # 剛烤好的圖片只在記憶體裡，pack_all 不會收進去，存檔後會變全黑
                i.pack()
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(out.with_name('shape.blend')), copy=True)
    bpy.ops.export_scene.gltf(filepath=str(out), export_format='GLB', export_apply=True, export_anim_slide_to_zero=True)
    baked = bake_mark.report()
    if baked:                                # 哪些地方漏烤，給 model_gate.py 對照貼到模型上的位置
        out.with_name('bake.json').write_text(json.dumps(baked), 'utf-8')
    print(f'MODEL_OK {out.name}', flush=True)
    return 0


try:
    code = main()
except Exception:
    traceback.print_exc()
    print('MODEL_FAIL ' + T('建模腳本出錯'), flush=True)
    code = 1
sys.stdout.flush()
if code:
    sys.exit(code)
