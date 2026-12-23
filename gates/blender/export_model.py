"""在 Blender 裡執行：把模型檢查後匯出成 .glb。AI 不能改這支。

  blender --background --factory-startup --python-exit-code 1 --python export_model.py -- <來源> <輸出.glb> <spec.json>

來源是 .py（AI 寫的 build_model.py，要有 build()）或 .blend（人手動做的）。兩種走同一套檢查。
結果最後一行印 MODEL_OK 或 MODEL_FAIL。
"""
import json, runpy, sys, traceback
from pathlib import Path
import bpy

src, out, spec_file = [Path(a).resolve() for a in sys.argv[sys.argv.index('--') + 1:][:3]]
steps = json.loads(spec_file.read_text('utf-8')).get('steps')          # None：沒有 steps 的舊規格，照舊檢查

# 帶得進 .glb 的材質節點。其他的（雜訊、波紋、漸層、凹凸…）只有 Blender 自己看得懂，匯出後會整個不見
EXPORTABLE_NODES = {'OUTPUT_MATERIAL', 'BSDF_PRINCIPLED', 'EMISSION', 'BSDF_TRANSPARENT', 'MIX_SHADER', 'TEX_IMAGE', 'NORMAL_MAP', 'UVMAP', 'TEX_COORD', 'MAPPING',
                    'SEPARATE_COLOR', 'SEPRGB', 'COMBINE_COLOR', 'COMBRGB', 'MIX', 'MIX_RGB', 'MATH', 'RGB', 'VALUE', 'VERTEX_COLOR', 'ATTRIBUTE', 'GROUP', 'REROUTE'}


def load_inputs():
    """你或素材提供的圖片先載入好：建模腳本不能讀檔，用檔名取用，例如 bpy.data.images['face.png']"""
    if (steps or {}).get('texture') in ('manual', 'asset') and (spec_file.parent / 'inputs').is_dir():
        for f in sorted((spec_file.parent / 'inputs').iterdir()):
            if f.suffix.lower() in ('.png', '.jpg', '.jpeg'):
                i = bpy.data.images.load(str(f)); i.name = f.name; i.pack()


def problems():
    bad, meshes = [], [o for o in bpy.context.scene.objects if o.type == 'MESH']
    visible = [o for o in meshes if not is_collision(o)]
    if not visible:
        bad.append('場景裡沒有可見的網格')
    for o in meshes:
        if any(abs(s - 1) > 1e-3 for s in o.scale):
            bad.append(f'{o.name}：縮放沒有套用（Ctrl+A > Scale）')
        if not is_collision(o) and not any(s.material for s in o.material_slots):
            bad.append(f'{o.name}：沒有材質')
        if len(o.data.polygons) == 0:
            bad.append(f'{o.name}：沒有任何面')
    if steps is not None:
        for m in {s.material for o in visible for s in o.material_slots if s.material}:
            lost = lost_nodes(m)
            if lost:
                bad.append(f"材質 {m.name}：節點花紋（{'、'.join(lost)}）匯出後會不見，要先烘焙成圖片，或改用單純的顏色")
    return sorted(set(bad), key=bad.index)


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


def is_collision(o):
    return o.name.split('.')[0].endswith(('-colonly', '-convcolonly'))


def main():
    if src.suffix == '.blend':
        bpy.ops.wm.open_mainfile(filepath=str(src), use_scripts=False)     # 不執行 .blend 內嵌的腳本
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)                   # 從空場景開始，結果才會每次一樣
        load_inputs()
        ns = runpy.run_path(str(src), run_name='model')
        if 'build' not in ns:
            raise RuntimeError('build_model.py 裡沒有 build()')
        ns['build']()
    bpy.context.view_layer.update()
    bad = problems()
    if bad:
        print('MODEL_FAIL ' + '；'.join(bad), flush=True)
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(out), export_format='GLB', export_apply=True)
    print(f'MODEL_OK {out.name}', flush=True)
    return 0


try:
    code = main()
except Exception:
    traceback.print_exc()
    print('MODEL_FAIL 建模腳本出錯', flush=True)
    code = 1
sys.stdout.flush()
if code:
    sys.exit(code)
