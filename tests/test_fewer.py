"""匯入的模型太細時，做一個面數少的（import --faces）：自動減面不用 AI，--ai 只準備好高模，按開始才叫 AI。需要 GODOT、BLENDER，會跳出 Godot 視窗截圖"""
from common import *

O = load_orch()
SRC = TMP / 'src'; SRC.mkdir()                     # 假裝是從網路下載的檔案
make = f'''
import bpy
from mathutils import noise
S = {str(SRC)!r}
def new(): bpy.ops.wm.read_factory_settings(use_empty=True)
def mat(name, color, metal=0, image=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Metallic'].default_value = metal
    if image:
        t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = image; m.node_tree.links.new(t.outputs['Color'], b.inputs['Base Color'])
    return m
def stone(name, m, at=(0, 0, 0), r=.5, n=7):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=n, radius=r, calc_uvs=True); o = bpy.context.object; o.name = name
    for v in o.data.vertices: p = v.co * .5 / r; v.co = v.co * (1 + .25 * noise.noise(p * 3) + .04 * noise.noise(p * 20))
    o.location = at; o.data.materials.append(m); return o
new(); n = 2048; i = bpy.data.images.new('moss', n, n); px = []
for y in range(n): px += ([.1, .6, .15, 1] if y < n / 2 else [.6, .3, .1, 1]) * n
i.pixels = px; i.pack()
stone('Rock', mat('moss', (1, 1, 1), image=i)); stone('Cap', mat('black', (0, 0, 0), 1), (0, 0, .55), .2, 6)
bpy.ops.export_scene.gltf(filepath=S + '/idol.glb')
new(); stone('Plain', mat('blue', (.1, .2, .7)), (4, 0, 0), 5); bpy.ops.wm.obj_export(filepath=S + '/plain.obj')
new(); o = stone('Body', mat('red', (.8, .1, .1)), n=6); bpy.ops.object.armature_add(location=(0, 0, 0)); a = bpy.context.object
o.vertex_groups.new(name='Bone').add(range(len(o.data.vertices)), 1, 'ADD'); o.parent = a; o.modifiers.new('Armature', 'ARMATURE').object = a
b = a.pose.bones['Bone']; b.rotation_mode = 'XYZ'
for f, r in ((1, .5), (13, .9), (25, .5)): b.rotation_euler.x = r; b.keyframe_insert('rotation_euler', frame=f)
a.animation_data.action.name = 'walk-loop'; bpy.ops.export_scene.gltf(filepath=S + '/robot.glb')
'''
(TMP / 'make.py').write_text(make, 'utf-8')
r = subprocess.run([os.environ['BLENDER'], '--background', '--factory-startup', '--python-exit-code', '1', '--python', str(TMP / 'make.py')], capture_output=True, text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL)
check('準備：測試用的模型檔都做出來了', r.returncode == 0 and len(list(SRC.glob('*.*'))) >= 3, (r.stdout + r.stderr)[-1500:])

CC = ('--source=https://example.org/idol', '--author=小明', '--license=CC0')
def add(name, source='manual', **more):
    s = json.loads(spec_json(name, ['【最小 x】'] * 3, ['【最大 x】'] * 3, steps={}, **more)); s['source'] = source; s['checks'] = {'max_triangles': 500, 'max_materials': 6, 'max_meshes': 12}
    return add_model(name, json.dumps(s, ensure_ascii=False))
spec_of = lambda d: json.loads((d / 'spec.json').read_text('utf-8'))
clear_calls()

# ---------- 自動減面 ----------
d = add('idol'); before = (SRC / 'idol.glb').read_bytes()
rc, out = orch('import', 'idol', str(SRC / 'idol.glb'), *CC, '--size', '1', '--faces', '3000')
s = spec_of(d)
check('自動減面：步驟、面數上限、大小都填好，原檔不動，沒有叫 AI', rc == 0 and s['source'] == 'manual' and s['steps'] == {'high': 'asset', 'retopo': 'manual', 'uv': 'manual', 'bake': 'manual', 'texture': 'manual'} and s['checks']['max_triangles'] == 3000
      and abs(s['contract']['bbox_max'][1] - 1) < .02 and s['contract']['collision'] is True and (SRC / 'idol.glb').read_bytes() == before and not fake_calls(), (out[-1500:], s))
rc, out = orch('model', 'idol'); st, ws = last_run('model-idol-')
g = json.loads(next(ws.rglob('gate-result.json')).read_text('utf-8'))
check('自動減面：通得過原本的檢查（面數、外形差多少、展 UV、烘焙、碰撞），沒有叫模型開發者', st['state'] == 'approved' and 1500 < g['stats']['triangles'] <= 3000 and all(c['tools'] == 'Read' for c in fake_calls()), (st, g, out[-900:]))
import glb as GLB
nodes = {n['name'] for n in GLB.load(ws / st['glb']['file'])[0]['nodes']}
check('自動減面：原本的高模沒有混進遊戲用的檔案', not any(n.startswith('High-') for n in nodes) and 'idol' in nodes, nodes)
first = (d / 'source.blend').read_bytes()
rc, out = orch('import', 'idol', '--faces', '1000')
s2 = spec_of(d)
check('換一個數字：不用再選檔，從原本的高模重新減，來源和授權留著，舊檔搬到 _old', rc == 0 and '原本的 102400 個三角形' in out and '大小跟你' not in out and s2 == {**s, 'checks': {**s['checks'], 'max_triangles': 1000}}
      and [f.read_bytes() for f in (d / '_old').glob('*.blend')] == [first] and O.asset_rows(d) == {'idol.glb': {'source': 'https://example.org/idol', 'author': '小明', 'license': 'CC0'}}, (out[-900:], s2, O.asset_rows(d)))
res = gate_model('idol', None, s2, source='../../sb/projects/t/models/idol/source.blend')[0]
check('換一個數字：減到 1000 以內，一樣通得過檢查', res.get('ok') and res['stats']['triangles'] <= 1000, res)

# ---------- 單色、授權、填錯 ----------
d = add('plain'); rc, out = orch('import', 'plain', str(SRC / 'plain.obj'), '--mine', '--faces', '2000', '--no-collision')
s = spec_of(d); res = gate_model('plain', None, s, source='../../sb/projects/t/models/plain/source.blend')[0]
check('只有一種顏色的：不做顏色貼圖，直接用那個顏色，通得過檢查', rc == 0 and 'texture' not in s['steps'] and s['steps']['high'] == 'manual' and res.get('ok'), (rc, out[-700:], res))
keep = (d / 'source.blend').read_bytes()
got = [orch('import', 'plain', *a) for a in (('--faces', '30000'), ('--faces', '5'), ('--ai',), (), (str(SRC / 'idol.glb'), *CC, '--faces', '3000'))]
check('填錯的都說得出原因，沒有動到檔案：不到 4 倍（會說最多能填多少）、數字太小、沒填數字、沒選檔、已經有檔案', all(rc == 3 and w in o for (rc, o), w in zip(got, ('請填 20480 以下', '20 到', '--faces', '要寫模型檔', '--replace')))
      and (d / 'source.blend').read_bytes() == keep and spec_of(d) == s, [o[-300:] for _, o in got])

# ---------- 走樣的一樣要被擋 ----------
d = add('rough'); rc, out = orch('import', 'rough', str(SRC / 'idol.glb'), *CC, '--size', '1', '--faces', '20')
res = gate_model('rough', None, spec_of(d), source='../../sb/projects/t/models/rough/source.blend')[0] if rc == 0 else {}
check('減得太少、走樣的：匯入時就提醒，檢查一樣擋下來', rc == 0 and '檢查不會過' in out and res.get('ok') is False and '低模走樣了' in json.dumps(res, ensure_ascii=False), (out[-700:], res))

# ---------- 會動的、由 AI 重做 ----------
d = add('robot'); rc, out = orch('import', 'robot', str(SRC / 'robot.glb'), *CC, '--faces', '1000')
check('有骨架的自動減面：量靜止時的樣子，說清楚骨架和動作不會帶過去', rc == 0 and '不會帶過去' in out and not {'rig', 'anim'} & set(spec_of(d)['steps']), out[-700:])
rc, out = orch('import', 'robot', '--faces', '1500', '--ai')
s = spec_of(d)
check('改由 AI 重做：從原本的高模開始，規格換好，沒有叫 AI，舊檔搬到 _old', rc == 0 and s['source'] == 'script' and s['steps'] == {'high': 'asset', 'retopo': 'script', 'uv': 'script', 'bake': 'script'} and s['checks']['max_triangles'] == 1500
      and (d / 'inputs' / 'high.blend').exists() and not (d / 'source.blend').exists() and O.asset_rows(d)['high.blend']['license'] == 'CC0' and O.read_high(d)[0] == [] and O.spec_problems(d) == [], (out[-900:], s, O.read_high(d), O.spec_problems(d)))
d = add('mover'); rc, out = orch('import', 'mover', str(SRC / 'robot.glb'), *CC, '--faces', '1000', '--ai')
s = spec_of(d)
check('直接選由 AI 重做：照原本的動作名稱填好要做的動作', rc == 0 and s['steps'].get('rig') == s['steps'].get('anim') == 'script' and s['contract']['animations'] == {'walk': {'loop': True, 'seconds': [0.95, 1.05]}} and O.spec_problems(d) == [], (out[-900:], s, O.spec_problems(d)))
rc, out = orch('import', 'mover', '--faces', '1000')
check('規格要會動的，不給自動減面（會把動作拿掉）', rc == 3 and '--ai' in out and (d / 'inputs' / 'high.blend').exists(), out[-400:])
check('匯入全程沒有叫模型開發者', all(c['tools'] == 'Read' for c in fake_calls()), [c['tools'] for c in fake_calls()])
if os.environ.get('KEEP_SHOTS'):
    for f in ws.rglob('*.png'): shutil.copy(f, Path(os.environ['KEEP_SHOTS']) / f'fewer-{f.name}')
finish()
