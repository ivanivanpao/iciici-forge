"""模型的可選步驟：規格怎麼勾、開工前的把關、勾了和沒勾的檢查。需要 GODOT、BLENDER。會跳出 Godot 視窗截圖，不要最小化"""
from concurrent.futures import ThreadPoolExecutor
from common import *

O = load_orch()
import model_steps as MS
READY = MS.READY
BOX = ([-0.15] * 3, [0.15] * 3)


def gate(name, py, steps=None, **more):
    """在自己的資料夾跑一次模型關卡，回傳 (gate-result.json 的內容, 輸出資料夾)"""
    d = TMP / 'gate' / name; d.mkdir(parents=True)
    spec = json.loads(spec_json(name, *BOX)); spec.update(more)
    if steps is not None:
        spec['steps'] = steps
    (d / 'build_model.py').write_text(py, 'utf-8'); (d / 'spec.json').write_text(json.dumps(spec, ensure_ascii=False), 'utf-8')
    r = subprocess.run([PY, str(SB / 'gates' / 'model_gate.py'), '--source', str(d / 'build_model.py'), '--spec', str(d / 'spec.json'), '--out', str(d / 'out')],
                       capture_output=True, env=ENV, timeout=900)
    f = d / 'out' / 'gate-result.json'
    return json.loads(f.read_text('utf-8')) if f.exists() else {'crash': (r.stdout + r.stderr).decode('utf-8', 'replace')[-1500:]}, d / 'out'


# ---------- 搭配規則：不合就不開工 ----------
def why(steps, source='script'):
    return '；'.join(MS.step_problems({'steps': steps, 'source': source}))


MS.READY = tuple(MS.STEPS)
check('規則：沒有 steps（舊規格）和空的 {} 都沒有問題', MS.step_problems({}) == [] and MS.step_problems({'steps': {}}) == [])
check('規則：烘焙、貼圖要搭配展 UV；拓撲要搭配高模；高模要搭配拓撲或烘焙',
      all(w in why(s) for s, w in (({'bake': 'script'}, '「展 UV」'), ({'texture': 'asset'}, '「展 UV」'), ({'retopo': 'script'}, '「高模」'), ({'high': 'manual'}, '「拓撲」或「烘焙」')))
      and not why({'uv': 'script', 'bake': 'script', 'high': 'manual'}) and not why({'anim': 'script'}))
check('規則：步驟名稱、誰做寫錯會說明', '沒有「paint」' in why({'paint': 'script'}) and "收到 'ai'" in why({'uv': 'ai'}) and 'steps 要是物件' in why(['uv']))
check('規則：source 是 manual 不能寫 script；script 的展 UV 不能寫 manual；骨架和動畫要同一邊做',
      '全部由你' in why({'uv': 'script'}, 'manual') and '只能寫 script' in why({'uv': 'manual'}) and '同一邊' in why({'rig': 'manual', 'anim': 'script'})
      and not why({'uv': 'manual', 'texture': 'asset', 'rig': 'manual', 'anim': 'manual'}, 'manual'))
MS.READY = ()
check('規則：還沒做好的步驟不能勾', '還沒做好' in why({'uv': 'script'}))
MS.READY = READY
clear_calls()
d = add_model('combo', spec_json('combo', *BOX, steps={'texture': 'script'}), box_py(0.3, 0.3, 0.3))
rc, out = orch('model', 'combo')
check('搭配不起來的勾選：開工前就停下並說原因，沒有叫 AI', rc != 0 and '「展 UV」' in out and not fake_calls(), out[-400:])
rm(d)

# ---------- 關卡：沒勾卻做了、節點花紋沒烘焙 ----------
base = box_py(0.3, 0.3, 0.3)
def body(extra):                                       # 在 build() 最後面多做一點事
    return base + ''.join(f'    {l}\n' for l in extra.strip().splitlines())


TEX = body("""
nt = bpy.data.materials['m'].node_tree
img = bpy.data.images.new('paint', 8, 8)
img.pixels = [0.2, 0.5, 0.8, 1] * 32 + [0.9, 0.1, 0.1, 1] * 32
img.pack()
t = nt.nodes.new('ShaderNodeTexImage'); t.image = img
nt.links.new(t.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])""")
NODES = body("""
nt = bpy.data.materials['m'].node_tree
w = nt.nodes.new('ShaderNodeTexWave')
nt.links.new(w.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])""")
UNUSED = body("""
bpy.data.materials['m'].node_tree.nodes.new('ShaderNodeTexWave')""")
SPIN = body("""
o = bpy.data.objects['Box']
o.keyframe_insert('rotation_euler', frame=1)
o.rotation_euler.z = 1
o.keyframe_insert('rotation_euler', frame=20)
bpy.context.scene.frame_set(1)""")
BONE = body("""
rig = bpy.data.objects.new('Rig', bpy.data.armatures.new('Rig')); bpy.context.scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
b = rig.data.edit_bones.new('root'); b.tail = (0, 0, 0.1)
bpy.ops.object.mode_set(mode='OBJECT')
o = bpy.data.objects['Box']; o.parent = rig
o.vertex_groups.new(name='root').add(range(8), 1, 'REPLACE'); o.modifiers.new('a', 'ARMATURE').object = rig""")
CASES = {      # 名稱: (顯示名稱, 該不該過, 結果裡要出現的文字, 腳本, steps)
    'plain': ('只做粗模（{}）通過', True, '', base, {}),
    'tex': ('沒勾貼圖卻放了圖片被擋', False, '卻有 1 張圖片（paint）', TEX, {}),
    'nodes': ('節點花紋沒烘焙被擋', False, '要先烘焙成圖片', NODES, {}),
    'unused': ('沒有接上的花紋節點不影響結果，通過', True, '', UNUSED, {}),
    'spin': ('沒勾做動畫卻有動作被擋', False, '沒有勾「做動畫」', SPIN, {}),
    'bone': ('沒勾綁骨架卻有骨頭被擋', False, '卻有 1 根骨頭', BONE, {}),
    'old': ('沒有 steps 的舊規格照舊檢查：有圖片也不多管', True, '', TEX, None),
}
with ThreadPoolExecutor(3) as ex:
    done = {k: ex.submit(gate, k, c[3], c[4]) for k, c in CASES.items()}
    for k, (label, want, text, *_) in CASES.items():
        res, _ = done[k].result()
        check('關卡：' + label, res.get('ok') is want and text in json.dumps([res.get('errors'), res.get('failed_checks')], ensure_ascii=False), res)

# ---------- 舊的範例塔：規格不改，發布紀錄照樣有效 ----------
shutil.copytree(TOWER, PJ / 'models' / 'tower')
rc, out = orch('model', 'tower')
rc, out = orch('release', 'tower')
rc, out = orch('status')
check('沒有 steps 的塔：做到發布，status 顯示通過和已發布', re.search(r'tower\s+script\s+最近一次工坊迴圈：approved\s+發布：v1\n', out), out[-400:])

# ---------- AI 改不了勾選 ----------
d = add_model('cheat', spec_json('cheat', *BOX, steps={}), base)
r1 = TMP / 'dev' / 'r1'; r1.mkdir(parents=True)
(r1 / 'spec.json').write_text(spec_json('cheat', *BOX), 'utf-8')
rc, out = orch('model', 'cheat', '--rounds', '1', scenario='files', FAKE_DEV=str(TMP / 'dev'))
st, ws = last_run('model-cheat-')
check('AI 改了 spec.json 的勾選：還原，這一輪不算通過', json.loads((d / 'spec.json').read_text('utf-8'))['steps'] == {} and st['state'] != 'approved'
      and 'spec.json' in (ws / 'messages' / 'r01-feedback.md').read_text('utf-8'), (st, out[-400:]))
finish()
