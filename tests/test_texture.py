"""展 UV、烘焙、貼圖：每一項故意做壞都要被擋，木箱要能從製作走到組合。需要 GODOT、BLENDER、GUT_DIR。會跳出 Godot 視窗截圖，不要最小化"""
from common import *

O = load_orch()
CRATE = REAL / 'tests' / 'fixtures' / 'models' / 'crate'
SRC, SPEC = (CRATE / 'build_model.py').read_text('utf-8'), json.loads((CRATE / 'spec.json').read_text('utf-8'))
MADE = SRC[:SRC.index('def build():')]


def build(*lines):
    return MADE + 'def build():\n' + ''.join(f'    {l}\n' for l in ('o, m = crate()', *lines))


def png(w=8, h=8):
    """一張左右兩色的圖片"""
    import struct, zlib
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    row = b'\x00' + b'\xc8\x28\x28' * (w // 2) + b'\x28\x28\xc8' * (w - w // 2)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(row * h)) + chunk(b'IEND', b'')


def paste(image):
    """把一張現成的圖片接到顏色"""
    return ("nt = m.node_tree", "t = nt.nodes.new('ShaderNodeTexImage')", f"t.image = {image}", "nt.links.new(t.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])")


UV = "uv = o.data.uv_layers.active.data"
OWN = {'uv': 'script', 'texture': 'manual'}
ONE_FACE_LEFT = """def build():
    o, m = crate()
    other = bpy.data.materials.new('other'); other.use_nodes = True
    t = other.node_tree.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.new('elsewhere', 64, 64); other.node_tree.nodes.active = t
    o.data.materials.append(other); o.data.polygons[0].material_index = 1
    bake(m)
    o.data.polygons[0].material_index = 0
    o.data.materials.pop(index=1)
"""
TWO_OBJECTS = """def build():
    o, m = crate()
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='FACE'); bpy.ops.mesh.select_all(action='DESELECT')
    bpy.ops.object.mode_set(mode='OBJECT')
    for i, p in enumerate(o.data.polygons): p.select = i < 3
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.separate(type='SELECTED')
    bpy.ops.object.mode_set(mode='OBJECT')
    first, second = [x for x in bpy.context.scene.objects if x.type == 'MESH']
    first.select_set(True); second.select_set(False)
    nt = m.node_tree
    bake(m)
    nt.links.remove(nt.nodes['Principled BSDF'].inputs['Base Color'].links[0])
    nt.links.new(next(n for n in nt.nodes if n.type == 'VALTORGB').outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])
    first.select_set(False); second.select_set(True); bpy.context.view_layer.objects.active = second
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, margin=4, use_clear=False)
    i = bpy.data.images['crate_color']
    i.pixels = [min(1, v * 1.2) for v in i.pixels]
    i.pack()
    nt.links.new(next(n for n in nt.nodes if n.type == 'TEX_IMAGE').outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])
"""
CASES = {      # 名稱: (顯示名稱, 該不該過, 結果裡要出現的文字, 腳本, 蓋掉規格的欄位, inputs/)
    'ok': ('木箱通過', True, '', SRC, {}, {}),
    'nouv': ('沒有 UV 被擋', False, '這些網格沒有 UV：Crate', build('bake(m)', 'o.data.uv_layers.remove(o.data.uv_layers[0])'), {}, {}),
    'overlap': ('UV 全部疊在一起被擋', False, '重疊 100.0%', build(UV, 'for p in o.data.polygons:', '    for k, i in enumerate(p.loop_indices):',
                '        uv[i].uv = ((0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9))[k]', 'bake(m)'), {}, {}),
    'outside': ('UV 超出圖片範圍被擋', False, '超出圖片範圍的面佔 100.0%', build('bake(m)', UV, 'for l in uv: l.uv.x += 1'), {}, {}),
    'stretch': ('UV 拉長變形被擋', False, '拉長變形超過 3 倍的面佔 100.0%', build('bake(m)', UV, 'for l in uv: l.uv.x *= 0.1'), {}, {}),
    'flat': ('有面沒攤開被擋', False, '沒有攤開的面', build('bake(m)', UV, 'for i in o.data.polygons[0].loop_indices: uv[i].uv = (0.5, 0.5)'), {}, {}),
    'big': ('圖片太大被擋', False, '512×512（上限 256）', build('bake(m, 512)'), {}, {}),
    'blank': ('空白圖片被擋', False, '一片空白', build(*paste("bpy.data.images.new('blank', 64, 64)"), 't.image.pack()'), {}, {}),
    'patch': ('有一塊沒烤到被擋', False, '沒有烤到的地方', build('bake(m)', "i = bpy.data.images['crate_color']", 'p = list(i.pixels)', 'p[:len(p) // 4] = [0, 0, 0, 1] * (len(p) // 16)', 'i.pixels = p', 'i.pack()'), {}, {}),
    'hidden': ('先鋪好底色再烘焙，有一面漏烤：一樣被擋', False, '沒有烤到的地方', MADE.replace("bpy.data.images.new('crate_color', size, size)", "bpy.data.images.new('crate_color', size, size); t.image.generated_color = (.45, .3, .2, 1)")
               .replace('margin=4)', 'margin=4, use_clear=False)') + ONE_FACE_LEFT, {}, {}),
    'twice': ('兩個物件分兩次烤進同一張圖、烤完再調亮，都有烤到：通過', True, '', MADE.replace('margin=4)', 'margin=4, use_clear=False)') + TWO_OBJECTS, {}, {}),
    'none': ('勾了烘焙、貼圖卻沒有圖片被擋', False, '勾了「貼圖」', build(), {}, {}),
    'own': ('用人類提供的圖片：工具先載入，腳本用檔名取用，通過', True, '', build(*paste("bpy.data.images['side.png']")), {'steps': OWN}, {'side.png': png()}),
    'unused': ('人類提供的圖片沒有用到被擋', False, '提供的圖片沒有用到：side.png', build(*paste("bpy.data.images['side.png']")).replace("bpy.data.images['side.png']", "bpy.data.images['other.png']"),
               {'steps': OWN}, {'side.png': png(), 'other.png': png(16)}),
}
done = gate_cases(CASES, lambda k, py, more, inputs: gate_model(k, py, {**SPEC, **more}, inputs))
res, out_ = done['ok']
check('關卡：有勾展 UV 時多拍一張棋盤格', [s['file'] for s in res.get('shots', [])] == ['1-iso.png', 'uv-checker.png'] and (out_ / 'uv-checker.png').read_bytes() != (out_ / '1-iso.png').read_bytes(), res)
import glb as GLB
check('重複貼的花紋：人類設定 uv_tiling 之後，超出範圍和重疊都不算',
      (lambda r: r['outside'] == r['overlap'] == 0)(GLB.uv_report(done['outside'][1] / 'model.glb', True)) and GLB.uv_report(done['outside'][1] / 'model.glb')['outside'] == 1)

# ---------- 素材：沒放檔案、沒寫授權都不能開工 ----------
spec = {**SPEC, 'steps': {'uv': 'script', 'texture': 'asset'}}
cd = add_model('crate', json.dumps(spec, ensure_ascii=False), build(*paste("bpy.data.images['side.png']")), '# 木箱')
def refused(label, *words):
    clear_calls()
    rc, out = orch('model', 'crate')
    check('素材：' + label, rc != 0 and all(w in out for w in words) and not fake_calls(), out[-500:])


refused('還沒放圖片，不開工', '請先把圖片', 'inputs/')
(cd / 'inputs').mkdir(); (cd / 'inputs' / 'side.png').write_bytes(png())
refused('沒寫來源、作者、授權，不開工', 'side.png', '沒有寫來源、作者、授權')
import model_steps as MS
(cd / 'inputs' / 'SOURCES.md').write_text(MS.SOURCES_HEAD + '| side.png | https://example.org/side | 小明 | 【授權】 |\n', 'utf-8')
refused('授權還沒填好，不開工', 'side.png 沒有寫授權')
(cd / 'inputs' / 'SOURCES.md').write_text(MS.SOURCES_HEAD + '| side.png | https://example.org/side | 小明 | CC0 |\n', 'utf-8')

# ---------- 木箱：製作 → 發布 → 組合 ----------
clear_calls()
rc, out = orch('model', 'crate')
st, ws = last_run('model-crate-')
p = fake_calls()[0]['prompt']
check('木箱：製作通過；AI 收到勾選的步驟、做法和可以取用的檔名，沒勾的步驟不附', st['state'] == 'approved' and "bpy.data.images['side.png']" in p and 'smart_project' in p and '貼圖：現成素材' in p
      and '作用中的圖片節點' not in p, (st, out[-600:]))
(cd / 'inputs' / 'side.png').write_bytes(png(16))
rc, out = orch('release', 'crate')
check('通過之後換掉提供的圖片：不能發布', rc != 0 and 'inputs/side.png' in out, out[-300:])
(cd / 'inputs' / 'side.png').write_bytes(png())
rc, out = orch('release', 'crate')
info = json.loads((PJ / 'models' / '_released' / 'crate' / 'release.json').read_text('utf-8')) if rc == 0 else {}
check('木箱：發布成功，紀錄裡有素材的來源和授權', info.get('assets') == {'side.png': {'source': 'https://example.org/side', 'author': '小明', 'license': 'CC0'}}, out[-400:])
make_game(GAME)
scene = GAME / 'main.tscn'
scene.write_text(scene.read_text('utf-8').replace('model_name = "tower"', 'model_name = "crate"'), 'utf-8')
(GAME / 'acceptance' / 'press_key.gd').write_text('extends RefCounted\n\nfunc run(t) -> void:\n\tawait t.frames(5)\n\tvar m: MeshInstance3D = t.scene().get_node("Tower").find_children("*", "MeshInstance3D", true, false)[0]\n'
                                                  '\tt.check(m.get_active_material(0).albedo_texture != null or "--models=placeholder" in OS.get_cmdline_user_args(), "木箱沒有貼圖")\n', 'utf-8')
commit_all('木箱')
set_cfg(uses_models=['crate'])
rc, out = orch('code', '--rounds', '1', scenario='game_ok')
code_st, _ = last_run('code-')
g('merge', code_st['branch'])
rc, out = orch('run', '--rounds', '1', scenario='ok')
run_st, rws = last_run('')
files = [f for f in g('ls-tree', '-r', '--name-only', run_st.get('branch') or 'HEAD').splitlines() if f.startswith('assets/models/')]
check('木箱：組合通過，遊戲裡看得到貼圖，沒有多出圖片檔', run_st['state'] == 'approved' and sorted(f for f in files if not f.endswith('.import')) == ['assets/models/contracts.json', 'assets/models/crate/model.glb']
      and not (rws / 'removed').exists(), (run_st, files, out[-1500:]))
O.set_project('t')
g('checkout', run_st['branch'])
imp = GAME / 'assets' / 'models' / 'crate' / 'model.glb.import'
before = O.verify_models(GAME)
imp.write_text(imp.read_text('utf-8').replace('embedded_image_handling=3', 'embedded_image_handling=1'), 'utf-8')
check('匯入設定被改成拆出圖片：組合前會發現', before == [] and any('匯入設定' in b for b in O.verify_models(GAME)), (before, O.verify_models(GAME)))
g('checkout', '-f', 'main')
credit = O.credits_text(GAME)
check('CREDITS.txt 列出模型素材的作者和授權', '模型素材' in credit and '小明' in credit and 'CC0' in credit, credit[:300])
finish()
