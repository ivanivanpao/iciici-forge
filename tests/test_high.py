"""高模、拓撲、把高模的凹凸烤成圖片：故意做壞都要被擋，石頭要能走到發布。需要 GODOT、BLENDER。會跳出 Godot 視窗截圖，不要最小化"""
from common import *

O = load_orch()
import model_steps as MS
ROCK = REAL / 'tests' / 'fixtures' / 'models' / 'rock'
SRC, SPEC, HIGH = (ROCK / 'build_model.py').read_text('utf-8'), json.loads((ROCK / 'spec.json').read_text('utf-8')), (ROCK / 'high.py').read_text('utf-8')
MADE = SRC[:SRC.index('def build():')]


def blend(name, code):
    """在 Blender 執行 code，存成 .blend，回傳內容"""
    f = TMP / f'{name}.blend'
    (TMP / f'{name}.py').write_text(HIGH + '\n\nbpy.ops.wm.read_factory_settings(use_empty=True)\n' + code + f'\nbpy.ops.wm.save_as_mainfile(filepath={str(f)!r})\n', 'utf-8')
    r = subprocess.run([os.environ['BLENDER'], '--background', '--factory-startup', '--python-expr', f"import runpy;runpy.run_path({str(TMP / f'{name}.py')!r})"], capture_output=True, stdin=subprocess.DEVNULL)
    if not f.exists():
        sys.exit((r.stdout + r.stderr).decode('utf-8', 'replace')[-1500:])
    return f.read_bytes()


def build(*lines):
    return MADE + 'def build():\n' + ''.join(f'    {l}\n' for l in ("high = bpy.data.objects['High-rock']", 'low, m = low_poly(high)', *lines))


rock = {'high.blend': blend('rock', 'rock()')}
INNER = "bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6, radius=.3, location=(0, 0, .55)); bpy.context.object.name = 'Core'"      # 石頭裡面多一顆，離外面大約 0.2 公尺
OPEN = """import bmesh
o = rock()
b = bmesh.new(); b.from_mesh(o.data)
bmesh.ops.delete(b, geom=[f for f in b.faces if f.calc_center_median().z > .85], context='FACES')      # 上面開口，裡面那顆就看得到
b.to_mesh(o.data)
"""
hollow = {'high.blend': blend('hollow', 'rock()\n' + INNER)}
bowl = {'high.blend': blend('bowl', OPEN + INNER)}
BAKE = 'img = bake(high, low, m)'
OWN = {**SPEC, 'steps': {**SPEC['steps'], 'high': 'script'}}
SELF = HIGH + SRC.split('import bpy\n', 1)[1].replace("high = bpy.data.objects['High-rock']", "high = rock('High-rock')")
CASES = {      # 名稱: (顯示名稱, 該不該過, 結果裡要出現的文字, 腳本, 規格, inputs/)
    'ok': ('高模石頭變成低模、烤好凹凸，通過', True, '', SRC, SPEC, rock),
    'self': ('高模由腳本自己做，通過', True, '', SELF, OWN, {}),
    'leak': ('高模換個名稱混進匯出檔被擋', False, '可能把高模也匯出了', build(BAKE, "extra = high.copy()", "extra.name = 'Extra'", 'extra.data = high.data.copy()', 'extra.data.materials.append(m)', 'bpy.context.scene.collection.objects.link(extra)'), SPEC, rock),
    'warp': ('低模走樣被擋', False, '低模走樣了', build('for v in low.data.vertices: v.co.x *= .75', BAKE), SPEC, rock),
    'hollow': ('高模裡面有外面看不到的東西，低模沒做也通過', True, '', SRC, SPEC, hollow),
    'hollow-warp': ('裡面看不到的不算，外面走樣一樣被擋', False, '低模走樣了', build('for v in low.data.vertices: v.co.x *= .75', BAKE), SPEC, hollow),
    'bowl': ('從開口看得到裡面，低模沒做被擋', False, '高模的表面離低模：外面看得到的面', SRC, SPEC, bowl),
    'patch': ('烘焙漏一塊被擋', False, '烤出來是平的', build(BAKE, 'p = list(img.pixels)', 'p[:len(p) // 4] = [.5, .5, 1, 1] * (len(p) // 16)', 'img.pixels = p', 'img.pack()'), SPEC, rock),
    'flat': ('凹凸沒有烤成圖片被擋', False, '沒有把高模的凹凸烤成圖片', build(), SPEC, rock),
    'wrap': ('沒套用的修改器用到高模被擋', False, '請先套用這個修改器', build(BAKE, "low.modifiers.new('wrap', 'SHRINKWRAP').target = high"), SPEC, rock),
    'gone': ('勾了高模，腳本卻沒有做被擋', False, '沒有名稱是 High- 開頭的網格', SELF.replace("rock('High-rock')", "rock('Big')"), OWN, {}),
    'extra': ('沒勾高模卻有高模被擋', False, '沒有勾「高模」', SELF, {**SPEC, 'steps': {'uv': 'script', 'bake': 'script'}}, {}),
}
done = gate_cases(CASES, lambda k, py, spec, inputs: gate_model(k, py, spec, inputs))
res, out_ = done['ok']
import glb as GLB
check('關卡：高模沒有匯出；多一張高模、低模並排圖給審查者', {n['name'] for n in GLB.load(out_ / 'model.glb')[0]['nodes']} == {'Rock'} and [s['file'] for s in res.get('shots', [])] == ['1-iso.png', 'uv-checker.png', 'high.png']
      and (out_ / 'high.png').stat().st_size > 20000, res)
hidden = lambda k: json.loads((done[k][1] / 'high.json').read_text('utf-8'))['distance']['high']['hidden']
check('關卡：看不到的面佔多少有寫出來；沒有這種面的，全部都算', hidden('hollow') > .2 and hidden('ok') < .01 and '外面看不到的，不算' in str(done['hollow'][0]) and '外面看不到的' not in str(res), (hidden('hollow'), hidden('ok')))
bake = json.loads((done['ok'][1] / 'high.json').read_text('utf-8'))['bake']
check('關卡：漏烤取四萬個點來量，結果才不會碰運氣', bake['points'] == 40000, bake)
check('關卡：腳本做的高模比完就刪掉，不佔空間', not (done['self'][1] / 'high.blend').exists())

BUMPY = """o = rock()
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.sphere_project(); bpy.ops.object.mode_set(mode='OBJECT')
m = bpy.data.materials.new('bumpy'); m.use_nodes = True; o.data.materials.append(m)
i = bpy.data.images.new('bumps', 64, 64, is_data=True)
i.pixels = [c for y in range(64) for x in range(64) for c in ((.9, .5, .8, 1) if x // 4 % 2 else (.1, .5, .8, 1))]; i.pack()
t, n = m.node_tree.nodes.new('ShaderNodeTexImage'), m.node_tree.nodes.new('ShaderNodeNormalMap')
t.image = i
m.node_tree.links.new(t.outputs['Color'], n.inputs['Color']); m.node_tree.links.new(n.outputs['Normal'], m.node_tree.nodes['Principled BSDF'].inputs['Normal'])"""
def pixels(png):
    """PNG 的像素資料，不含時間那些文字"""
    b, i, out = png.read_bytes(), 8, b''
    while i < len(b):
        n = int.from_bytes(b[i:i + 4], 'big')
        out += b[i + 8:i + 8 + n] if b[i + 4:i + 8] == b'IDAT' else b''
        i += n + 12
    return out


bumpy = blend('bumpy', BUMPY)
def pair(name, inputs):                       # 烤之前先拿掉高模的材質，兩次的低模就一模一樣，並排圖只差在高模那一半
    r = gate_model(name, build('high.data.materials.clear()', BAKE), SPEC, inputs)
    return r[0].get('ok'), pixels(r[1] / 'high.png')


plain, again, own = pair('plain', rock), pair('again', rock), pair('own-bumps', {'high.blend': bumpy})
check('關卡：高模自己的凹凸圖片在並排圖裡也看得到，不會讓低模看起來多了凹凸', plain[0] and own[0] and plain[1] == again[1] != own[1], (plain[0], own[0], plain[1] == again[1]))

d = TMP / 'gate' / 'manual'; d.mkdir(parents=True)
(d / 'source.blend').write_bytes(blend('source', "exec(open(%r, encoding='utf-8').read())\nhigh = rock('High-rock')\nlow, m = low_poly(high)\nbake(high, low, m).pack()" % str(ROCK / 'build_model.py')))
res = gate_model('manual', None, {**SPEC, 'source': 'manual', 'steps': {k: 'manual' for k in SPEC['steps']}}, source='source.blend')[0]
check('關卡：高模、低模都在你的 source.blend，通過', res.get('ok'), res)
shutil.copytree(TMP / 'gate' / 'ok', TMP / 'copy', ignore=shutil.ignore_patterns('*.blend', 'out'))
r = subprocess.run([PY, str(SB / 'gates' / 'model_gate.py'), '--source', str(TMP / 'copy' / 'build_model.py'), '--spec', str(TMP / 'copy' / 'spec.json'), '--out', str(TMP / 'copy' / 'out'), '--home', str(TMP / 'gate' / 'ok')], capture_output=True, env=ENV)
check('關卡：同時做時，工作副本裡沒有高模，改讀原本的資料夾', r.returncode == 0, r.stdout.decode('utf-8', 'replace')[-800:])

SPIN = {**SPEC, 'steps': {**SPEC['steps'], 'anim': 'script'}, 'contract': {**SPEC['contract'], 'animations': {'spin': {'loop': True, 'seconds': [0.9, 1.1]}}}}
shape = gate_model('spin-shape', SRC, SPIN, rock, '--stage', 'shape')
res = gate_model('spin', """import math
import bpy


def animate():
    bpy.context.scene.render.fps = 30
    o = bpy.data.objects['Rock']
    o.animation_data_create()
    o.animation_data.action = bpy.data.actions.new('spin')
    for f in range(0, 31, 2):
        o.rotation_euler.z = math.tau * f / 30
        o.keyframe_insert('rotation_euler', frame=f)
""", SPIN, {}, '--stage', 'motion', '--shape', shape[1], source='motion.py')[0]
check('關卡：烤好的圖片會跟著外形留到動作那一段，不會變全黑', shape[0].get('ok') and res.get('ok'), (shape[0], res))

# ---------- 規則 ----------
why = lambda **s: '；'.join(MS.step_problems({'steps': s}))
check('規則：拓撲要寫面數上限；高模預設由你做', 'max_triangles' in why(high='manual', retopo='script') and MS.choices('high', 'script')[0] == 'manual')

# ---------- 開工前的把關 ----------
md = add_model('rock', json.dumps(SPEC, ensure_ascii=False), SRC, '# 石頭')
def refused(label, *words):
    clear_calls()
    rc, out = orch('model', 'rock')
    check('開工前：' + label, rc != 0 and all(w in out for w in words) and not fake_calls(), out[-500:])


refused('還沒放高模，不叫 AI', 'inputs/high.blend')
(md / 'inputs').mkdir(); high = md / 'inputs' / 'high.blend'
high.write_bytes(blend('far', 'rock().location.x = 3'))
refused('高模的位置跟規格對不上，不叫 AI', '高模的大小或位置跟接合規格對不上')
high.write_bytes(b'not a blend')
refused('高模讀不出來，不叫 AI', '讀不出來')
high.write_bytes(rock['high.blend'])
(md / 'spec.json').write_text(json.dumps({**SPEC, 'steps': {**SPEC['steps'], 'high': 'asset'}}, ensure_ascii=False), 'utf-8')
refused('高模是素材卻沒寫授權，不叫 AI', 'high.blend 沒有寫來源、作者、授權')
(md / 'spec.json').write_text(json.dumps(SPEC, ensure_ascii=False), 'utf-8')

# ---------- 製作 → 發布 ----------
clear_calls()
rc, out = orch('model', 'rock')
st, ws = last_run('model-rock-')
p = fake_calls()[0]['prompt']
check('石頭：製作通過；AI 收到高模的物件名稱、面數和做法', st['state'] == 'approved' and "bpy.data.objects['High-rock']`：81920 個三角形" in p and 'use_selected_to_active' in p, (st, out[-800:]))
high.write_bytes(blend('other', "o = rock()\no.data.vertices[0].co.z += .01"))
rc, out = orch('release', 'rock')
check('通過之後換掉高模：不能發布', rc != 0 and 'inputs/high.blend' in out, out[-300:])
high.write_bytes(rock['high.blend'])
rc, out = orch('release', 'rock')
check('石頭：發布成功', rc == 0, out[-400:])

# ---------- 很大的 .blend ----------
big = TMP / 'big.blend'
with open(big, 'wb') as f:
    f.truncate(150 * 1024 * 1024)
t = time.time()
guard = O.Protect(lambda: [big], backup=TMP / 'protect')
size = sum(f.stat().st_size for f in (TMP / 'protect').rglob('*') if f.is_file())
try:
    with open(big, 'r+b') as f:
        f.write(b'x')
    blocked = False
except PermissionError:
    blocked = True
changed, _ = guard.restore()
sec = time.time() - t
check('150 MB 的 .blend：不整份備份；Windows 上鎖住改不了，別的系統改了會被發現', size < 10000 and (blocked and not changed if os.name == 'nt' else '改不回來' in ''.join(changed)), (size, blocked, changed))
check(f'150 MB 的 .blend：保護一次不到 3 秒', sec < 3, sec)
with open(big, 'r+b') as f:
    f.write(b'y')
check('還原之後就放開，你可以存檔', True)
finish()
