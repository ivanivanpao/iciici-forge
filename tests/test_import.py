"""匯入模型（指令 import）的測試：各種格式轉檔、來源和授權、外來的 .blend、匯入後走到發布。需要 GODOT、BLENDER，會跳出 Godot 視窗截圖"""
from common import *

O = load_orch()
SRC = TMP / 'src'; SRC.mkdir()                     # 假裝是從網路下載的檔案
MARK = TMP / 'ran.txt'                             # 外來 .blend 裡的腳本如果被執行，會寫出這個檔案
make = f'''
import bpy
S, MARK = {str(SRC)!r}, {str(MARK)!r}
def new(): bpy.ops.wm.read_factory_settings(use_empty=True)
def mat(name, color=(.8, .2, .1, 1), image=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = color
    if image:
        t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = image; m.node_tree.links.new(t.outputs['Color'], b.inputs['Base Color'])
    return m
def box(name, m=None, at=(0, 0, 0), size=(1, 1, 1)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at); o = bpy.context.object; o.name = name; o.scale = size
    if m: o.data.materials.append(m)
    return o
def picture(n):
    i = bpy.data.images.new('wood', n, n); i.pixels = [v for k in range(n * n) for v in ((k % n) / n, .4, (k // n) / n, 1)]
    i.filepath_raw = S + '/wood.png'; i.file_format = 'PNG'; i.save(); return i
new(); box('A', mat('red'), (300, 0, 100), (100, 200, 400)); bpy.ops.export_scene.gltf(filepath=S + '/chair.glb')
new(); box('A', mat('red')); bpy.ops.wm.obj_export(filepath=S + '/plain.obj', export_materials=False)
new(); box('A', mat('red'), (0, 0, 0), (2, 2, 2)); bpy.ops.export_scene.fbx(filepath=S + '/crate.fbx')
new(); box('A', mat('wood', image=picture(2048))); bpy.ops.export_scene.gltf(filepath=S + '/wood.gltf', export_format='GLTF_SEPARATE', export_texture_dir='textures')
new(); o = box('Body', mat('red'), (3, 0, 1), (1, 1, 2)); bpy.ops.object.transform_apply(location=True, scale=True)
bpy.ops.object.armature_add(location=(3, 0, 0)); a = bpy.context.object; g = o.vertex_groups.new(name='Bone'); g.add(range(8), 1, 'ADD')
o.parent = a; o.modifiers.new('Armature', 'ARMATURE').object = a
b = a.pose.bones['Bone']; b.rotation_mode = 'XYZ'
for f, r in ((1, 0), (13, .3), (25, 0)): b.rotation_euler.x = r; b.keyframe_insert('rotation_euler', frame=f); b.location.y = r; b.keyframe_insert('location', frame=f)
a.animation_data.action.name = 'Armature|walk-loop'; bpy.ops.export_scene.gltf(filepath=S + '/robot.glb'); bpy.ops.export_scene.fbx(filepath=S + '/robot.fbx', add_leaf_bones=False)
a.scale = (.01, .01, .01); bpy.ops.wm.save_as_mainfile(filepath=S + '/tiny.blend')
new(); o = box('Body', mat('red'), (0, 0, 1), (1, 1, 2)); bpy.ops.object.transform_apply(location=True, scale=True)
bpy.ops.object.armature_add(); a = bpy.context.object; a.name = 'Rig'; o.vertex_groups.new(name='Bone').add(range(8), 1, 'ADD'); o.parent = a; o.modifiers.new('Armature', 'ARMATURE').object = a
b = a.pose.bones['Bone']; b.rotation_mode = 'XYZ'
for name, turn in (('Idle', .1), ('Walk', .3), ('Hit it', .6)):
    a.animation_data_create(); a.animation_data.action = bpy.data.actions.new(name); a.animation_data.action.use_fake_user = True
    for f, r in ((0, 0), (12, turn), (24, 0)): b.rotation_euler.x = r; b.keyframe_insert('rotation_euler', frame=f)
bpy.ops.export_scene.gltf(filepath=S + '/hero.glb')
x = box('Gone'); x.keyframe_insert('location', frame=1); x.animation_data.action.name = 'Junk'; x.animation_data.action.use_fake_user = True; bpy.data.objects.remove(x)
bpy.ops.wm.save_as_mainfile(filepath=S + '/hero.blend')
new(); bpy.context.scene.render.fps = 30; o = box('Lid', mat('red'))
for f, r in ((0, 0), (7, .2), (20, 1)): o.rotation_euler.x = r; o.keyframe_insert('rotation_euler', frame=f)
o.animation_data.action.name = 'open'; bpy.ops.wm.save_as_mainfile(filepath=S + '/lid.blend'); bpy.ops.export_scene.fbx(filepath=S + '/lid.fbx'); bpy.context.scene.frame_end = 20; bpy.ops.export_scene.gltf(filepath=S + '/lid.glb')
new(); o = box('A', mat('red')); t = bpy.data.texts.new('evil.py'); t.write('open(' + repr(MARK) + ', "w").write("x")\\ndef register(): pass'); t.use_module = True
d = o.driver_add('location', 0).driver; d.type = 'SCRIPTED'; d.expression = '__import__("os").getpid()'
bpy.ops.wm.save_as_mainfile(filepath=S + '/evil.blend')
new(); bpy.ops.wm.save_as_mainfile(filepath=S + '/empty.blend')
'''
r = subprocess.run([os.environ['BLENDER'], '--background', '--factory-startup', '--python-exit-code', '1', '--python-expr', make], capture_output=True, text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL)
check('準備：測試用的模型檔都做出來了', r.returncode == 0 and len(list(SRC.glob('*.*'))) >= 8, (r.stdout + r.stderr)[-1500:])

HOLE = (['【最小 x】'] * 3, ['【最大 x】'] * 3)
CC = ('--source=https://example.org/chair', '--author=小明', '--license=CC0')
def add(name, source='manual', **more):
    s = json.loads(spec_json(name, *HOLE, steps={}, **more)); s['source'] = source; s['contract']['collision'] = True; s['checks'] = {'max_triangles': 2000, 'max_materials': 6, 'max_meshes': 12}
    return add_model(name, json.dumps(s, ensure_ascii=False))
def blend_says(d, what):                        # 打開匯入後的 source.blend，問一個值
    r = subprocess.run([os.environ['BLENDER'], '--background', '--factory-startup', str(d / 'source.blend'), '--python-expr', f"import bpy; print('SAYS', {what})"], capture_output=True, text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL)
    return next((l[5:] for l in r.stdout.splitlines() if l.startswith('SAYS ')), r.stdout[-300:])
spec_of = lambda d: json.loads((d / 'spec.json').read_text('utf-8'))
clear_calls()

# ---------- .glb：縮放、放到地板、授權、換掉 ----------
d = add('chair'); before = (SRC / 'chair.glb').read_bytes()
rc, out = orch('import', 'chair', str(SRC / 'chair.glb'))
check('匯入：別人做的沒寫來源、作者、授權就不匯入', rc == 3 and '--license' in out and not (d / 'source.blend').exists(), out[-400:])
rc, out = orch('import', 'chair', str(SRC / 'chair.glb'), *CC, '--size', '0.8')
s = spec_of(d)
check('匯入 .glb：縮放到要的高度、底部在地板、置中，規格照量到的填，來源寫好', rc == 0 and s['contract']['bbox_min'] == [-0.1, 0, -0.2] and s['contract']['bbox_max'] == [0.1, 0.8, 0.2] and s['steps'] == {} and s['contract']['collision'] is True
      and O.asset_rows(d) == {'chair.glb': {'source': 'https://example.org/chair', 'author': '小明', 'license': 'CC0'}}, (out[-900:], s, O.asset_rows(d)))
check('匯入：原始檔沒有被改，沒有叫 AI', (SRC / 'chair.glb').read_bytes() == before and not fake_calls())
first = (d / 'source.blend').read_bytes()
rc, out = orch('import', 'chair', str(SRC / 'chair.glb'), *CC, '--size', '0.8')
check('匯入：已經有檔案時不覆蓋，並說要怎麼換', rc == 3 and '--replace' in out and (d / 'source.blend').read_bytes() == first, out[-400:])
rc, out = orch('model', 'chair'); st, _ = last_run('model-chair-')
check('匯入的模型一樣要過檢查：大小、縮放、材質、碰撞都通過', st['state'] == 'approved', (st, out[-900:]))
rc, out = orch('release', 'chair')
check('匯入的模型通過後可以發布，授權跟著走', rc == 0 and (PJ / 'models' / '_released' / 'chair' / 'model.glb').exists(), out[-400:])
shutil.copy(PJ / 'models' / '_released' / 'chair' / 'model.glb', SRC / 'again (1) 100%.glb')
d2 = add('again'); rc, out = orch('import', 'again', str(SRC / 'again (1) 100%.glb'), '--mine')
check('匯入本來就有碰撞外形的檔案：直接用它，不算進材質和面數，也不會再加一個', rc == 0 and '補上灰色' not in out and '12 個三角形、1 種材質' in out and spec_of(d2)['contract']['collision'] is True
      and blend_says(d2, "sum('convcolonly' in o.name for o in bpy.data.objects)") == '1', out[-900:])
rc, out = orch('import', 'chair', str(SRC / 'chair.glb'), *CC, '--size', '2', '--replace')
check('匯入：換掉時舊檔搬到 _old；你的規格不動，並提醒大小不同；要重新通過才能發布', rc == 0 and [f.read_bytes() for f in (d / '_old').glob('source-*.blend')] == [first] and spec_of(d) == s and '大小跟你在 spec.json 填的不同' in out
      and orch('release', 'chair')[0] != 0, out[-700:])

# ---------- 其他格式 ----------
d = add('plain'); rc, out = orch('import', 'plain', str(SRC / 'plain.obj'), '--mine', '--no-collision')
s = spec_of(d)
check('匯入 .obj：沒有材質的補上灰色；自己做的不用填授權；不要碰撞就不加', rc == 0 and '補上灰色' in out and s['contract']['collision'] is False and s['contract']['bbox_max'] == [0.5, 1, 0.5], (out[-700:], s))
d = add('crate'); rc, out = orch('import', 'crate', str(SRC / 'crate.fbx'), '--mine')
check('匯入 .fbx：大小是公尺', rc == 0 and spec_of(d)['contract']['bbox_max'] == [1, 2, 1], (out[-700:], spec_of(d)))
flat = SRC / 'flat'; flat.mkdir()                  # 從網頁選檔案時沒有子資料夾，全部放在一起
for f in [SRC / 'wood.gltf', SRC / 'wood.bin', *(SRC / 'textures').iterdir()]:
    shutil.copy(f, flat)
d = add('wood'); rc, out = orch('import', 'wood', str(flat / 'wood.gltf'), *CC)
s = spec_of(d)
check('匯入 .gltf 和旁邊的貼圖：勾好展 UV、貼圖，太大的貼圖縮到上限並說明', rc == 0 and s['steps'] == {'uv': 'asset', 'texture': 'asset'} and '縮小到 1024' in out and '2048' in out, (out[-900:], s))
next(p for p in flat.iterdir() if p.suffix == '.png').unlink(); add('wood2')
rc, out = orch('import', 'wood2', str(flat / 'wood.gltf'), *CC)
check('匯入 .gltf：少了貼圖就說少哪一個，不匯入', rc == 3 and '.png' in out and not (PJ / 'models' / 'wood2' / 'source.blend').exists(), out[-400:])
j = json.loads((SRC / 'wood.gltf').read_text('utf-8')); j['buffers'][0]['uri'] = '../src/wood.bin'; (flat / 'out.gltf').write_text(json.dumps(j), 'utf-8')
rc, out = orch('import', 'wood2', str(flat / 'out.gltf'), *CC)
check('匯入 .gltf：要讀資料夾外面的檔案，不匯入', rc == 3 and '資料夾外面' in out, out[-400:])

# ---------- 會動的 ----------
d = add('robot'); rc, out = orch('import', 'robot', str(SRC / 'robot.glb'), *CC, '--size', '1')
s = spec_of(d)
check('匯入會動的：勾好骨架、動畫，動作改成收得下的名稱，大小照靜止時量', rc == 0 and s['steps'] == {'rig': 'asset', 'anim': 'asset'} and list(s['contract']['animations']) == ['walk'] and s['contract']['animations']['walk']['loop'] is True
      and abs(s['contract']['bbox_max'][1] - 1) < 0.01 and s['contract']['collision'] is False and O.spec_problems(d) == [], (out[-900:], s))
def moves(name, s):                              # 走一次真的關卡，回傳 (結果, 動作裡最多動了幾公尺)
    res, _ = gate_model(name, None, s, source=f'../../sb/projects/t/models/{name}/source.blend')
    m = re.search(r'動的幅度最大 ([\d.]+)', ' '.join(res.get('passed_checks', []) + res.get('failed_checks', [])))
    return res, float(m[1]) if m else 0
s['checks']['motion'] = {'outside': 5, 'below_ground': 5}       # 只看縮放對不對，不管這個動作合不合理
res, far = moves('robot', s)
check('匯入會動的：縮放之後大小、位置、骨架和動作都對，通得過關卡', res.get('ok'), res)
for n, f, label in (('tiny', 'tiny.blend', '骨架物件本來就縮小 100 倍的 .blend'), ('fbx', 'robot.fbx', '有骨架和動作的 .fbx')):
    d = add(n); rc, out = orch('import', n, str(SRC / f), *CC, '--size', '1')
    t_ = spec_of(d); t_['checks']['motion'] = s['checks']['motion']; res, far2 = moves(n, t_)
    check(f'匯入會動的：{label}，大小、位置、動作的幅度都跟 .glb 一樣', rc == 0 and res.get('ok') and far > 0.1 and abs(far - far2) < 0.01, (out[-700:], far, far2, res))

got = {}
for f in ('lid.glb', 'lid.blend', 'lid.fbx'):
    n = f.replace('.', '-'); d = add(n); rc, out = orch('import', n, str(SRC / f), *CC)
    got[f] = (rc, '每秒 30 格' in out, [v['seconds'] for v in spec_of(d)['contract'].get('animations', {}).values()], blend_says(d, 'bpy.context.scene.render.fps'))
check('匯入會動的：每秒格數照原檔（.glb 從關鍵影格反推），動作長度不變', all(v == (0, True, [[0.62, 0.72]], '30') for v in got.values()), got)

# ---------- 選要留哪些動作 ----------
clips_in = lambda d: blend_says(d, 'sorted(a.name for a in bpy.data.actions), sorted(t.name for o in bpy.data.objects if o.animation_data for t in o.animation_data.nla_tracks)')
acts = lambda d: spec_of(d)['contract'].get('animations', {})
d = add('hero'); rc, out = orch('import', 'hero', str(SRC / 'hero.glb'), '--list-clips')
check('匯入：先看檔案裡有哪些動作，不匯入', rc == 0 and '3 個動作' in out and all(n in out for n in ('Idle（1.00 秒，循環）', 'Walk', 'Hit_it（1.00 秒）')) and not (d / 'source.blend').exists(), out[-500:])
got = [orch('import', 'hero', str(SRC / 'hero.glb'), *CC, *a) for a in (('--clips', 'Idle,Fly'), ('--clips', ' , '), ('--clips', 'Idle', '--faces', '20'))]
check('匯入：動作名稱打錯會說有哪些；一個都沒選、跟自動減面一起用都擋下', all(rc == 3 for rc, _ in got) and 'Fly' in got[0][1] and 'Idle、Walk' in got[0][1].replace('Hit_it、', '') and '至少要留一個' in got[1][1] and '自動減面不會留下動作' in got[2][1] and not (d / 'source.blend').exists(), [o[-300:] for _, o in got])
rc, out = orch('import', 'hero', str(SRC / 'hero.glb'), *CC, '--size', '1', '--clips', 'Idle,Hit_it')
check('匯入：只留選的動作，檔案和規格裡都沒有其他的', rc == 0 and list(acts(d)) == ['Hit_it', 'Idle'] and 'Walk' not in clips_in(d) and "'Idle'" in clips_in(d) and '「Walk」' not in out, (out[-700:], acts(d), clips_in(d)))
s = spec_of(d); s['contract']['animations']['Idle'] = {'loop': False, 'seconds': [0.5, 1.5]}; s['checks']['motion'] = {'outside': 5, 'below_ground': 5, 'jump': 5, 'clips': {'Idle': {'jump': 6}, 'Hit_it': {'jump': 7}}}
(d / 'spec.json').write_text(json.dumps(s), 'utf-8'); keep = (d / 'source.blend').read_bytes()
rc, out = orch('import', 'hero', '--clips', 'Idle')
want = json.loads(json.dumps(s)); del want['contract']['animations']['Hit_it'], want['checks']['motion']['clips']['Hit_it']
check('已經匯入的再挑一次：不用選檔，你填過的留著，只拿掉不要的動作；舊檔搬到 _old，來源和授權不變', rc == 0 and spec_of(d) == want and [f.read_bytes() for f in (d / '_old').glob('*.blend')] == [keep]
      and list(O.asset_rows(d)) == ['hero.glb'] and O.spec_problems(d) == [], (out[-700:], spec_of(d), want, O.asset_rows(d)))
res, far = moves('hero', want)
check('挑過動作的模型通得過關卡，大小和位置沒有變', res.get('ok') and far > 0.05, res)
d = add('herob'); rc, out = orch('import', 'herob', str(SRC / 'hero.blend'), *CC)
check('匯入 .blend：沒有指定給骨架的動作也收得到；給已經刪掉的物件的不收，並說明', rc == 0 and sorted(acts(d)) == ['Hit_it', 'Idle', 'Walk'] and 'Junk' in out and 'Junk' not in clips_in(d), (out[-700:], acts(d), clips_in(d)))

# ---------- 外來的 .blend、壞掉的檔案 ----------
d = add('evil'); rc, out = orch('import', 'evil', str(SRC / 'evil.blend'), *CC)
look = subprocess.run([os.environ['BLENDER'], '--background', '--factory-startup', str(d / 'source.blend'), '--python-expr',
                       "import bpy; print('LEFT', len(bpy.data.texts), sum(len(o.animation_data.drivers) for o in bpy.data.objects if o.animation_data))"], capture_output=True, text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL)
check('匯入 .blend：夾帶的腳本沒有執行，存下來的檔案裡也沒有', rc == 0 and not MARK.exists() and 'LEFT 0 0' in look.stdout, (out[-700:], look.stdout[-400:]))
(SRC / 'bad.glb').write_bytes(b'not a model'); add('bad')
got = [orch('import', 'bad', str(SRC / f), *CC) for f in ('bad.glb', 'empty.blend', 'nope.glb', 'wood.png')]
check('匯入：壞檔、空檔、找不到、格式不收，都說得出原因，沒有留下檔案', all(rc == 3 and '沒有匯入' in o for rc, o in got) and '沒有模型' in got[1][1] and '找不到這個檔案' in got[2][1] and not (PJ / 'models' / 'bad' / 'source.blend').exists(), [o[-300:] for _, o in got])

d = add('stone', 'script'); rc, out = orch('import', 'stone', str(SRC / 'chair.glb'), *CC)
check('匯入：AI 寫腳本的模型用不到匯入的檔案，不匯入並說要怎麼改', rc == 3 and '"manual"' in out and not (d / 'source.blend').exists(), out[-400:])
# ---------- 介面：勾要留哪些動作（真的打開網頁，按按鈕）----------
import base64, html, urllib.request
idx = SB / 'gui' / 'index.html'
idx.write_text(idx.read_text('utf-8').replace('</body>', """<pre id="probe"></pre><script>
const perrs = []; addEventListener('error', e => perrs.push(e.message)); addEventListener('unhandledrejection', e => perrs.push(String(e.reason))); window.alert = t => perrs.push('alert: ' + t);
(async () => {
  const wait = async f => { for (let i = 0; i < 100 && !f(); i++) await new Promise(r => setTimeout(r, 100)); }, r = {};
  const list = el => [...el.querySelectorAll('.clips label')].map(l => l.innerText.trim()), off = (el, n) => { el.querySelector(`input[value="${n}"]`).checked = false; };
  await wait(() => OV);
  if (location.hash === '#pick') {
    openImport(); IMP = [new File([Uint8Array.from(atob('HERO'), c => c.charCodeAt(0))], 'hero.glb')];
    await showImportClips(); r.list = list($('i-clips')); const batch = IMP_BATCH;
    allClips($('i-clips').querySelector('a'), false); r.none = clipPick($('i-clips')); allClips($('i-clips').querySelector('a'), true); r.all = clipPick($('i-clips')) === undefined;
    off($('i-clips'), 'Walk'); $('i-name').value = 'web'; $('i-mine').checked = true; $('i-size').value = '1'; await importModel(); r.closed = !$('dlg-imp').open; r.once = !!batch && IMP_BATCH === '';
  } else {
    pickModel('web'); r.button = $('m-head').innerText.includes('選要留哪些動作'); pickModel('chair'); r.other = $('m-head').innerText.includes('選要留哪些動作'); pickModel('web');
    await openClips(); r.list = list($('k-list')); off($('k-list'), 'Hit_it'); await keepClips(); r.closed = !$('dlg-clips').open;
  }
  r.errors = perrs; $('probe').textContent = JSON.stringify(r);
})();
</script></body>""".replace('HERO', base64.b64encode((SRC / 'hero.glb').read_bytes()).decode())), 'utf-8')
srv = subprocess.Popen([PY, str(SB / 'gui' / 'server.py'), '--no-browser', '--port', '8839'], cwd=SB, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', env=ENV)
try:
    url = f"http://127.0.0.1:{re.search(r'127[.]0[.]0[.]1:([0-9]+)', srv.stdout.readline())[1]}/"
    token = re.search(r"const TOKEN = '([^']+)'", urllib.request.urlopen(url).read().decode('utf-8'))[1]
    def api(path, body=None):
        q = urllib.request.Request(url + path, headers={'X-Token': token, 'Content-Type': 'application/json'}, data=None if body is None else json.dumps(body).encode())
        try:
            return 200, json.loads(urllib.request.urlopen(q).read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())
    def page(where):
        m = re.search(r'<pre id="probe">(.+?)</pre>', page_dom(url + where), re.S)
        wait_for(lambda: not api('api/job')[1]['running'], 120)
        return json.loads(html.unescape(m[1])) if m else {}
    r = page('#pick'); web = PJ / 'models' / 'web'; s = spec_of(web) if (web / 'source.blend').exists() else {'contract': {}}
    check('介面：列出動作和秒數，勾了才留；全部取消會提醒；檔案只上傳一次', r.get('list') == ['Hit_it 1.00 秒', 'Idle 1.00 秒，循環', 'Walk 1.00 秒，循環'] and r['none'] is None and r['all'] is True and r['closed'] and r['once'] and r['errors'] == ['alert: 至少要留一個動作']
          and list(s['contract'].get('animations', {})) == ['Hit_it', 'Idle'], (r, s['contract']))
    r = page('#again'); s = spec_of(web) if (web / 'source.blend').exists() else {'contract': {}}
    check('介面：已經匯入的可以再挑一次；沒有動作的模型沒有這個按鈕', r.get('button') is True and r['other'] is False and r['list'] == ['Hit_it 1.00 秒', 'Idle 1.00 秒，循環'] and r['closed'] and r['errors'] == [] and list(s['contract'].get('animations', {})) == ['Idle'], (r, s['contract']))
    bad = [api('api/import', {'again': True, 'name': 'web', 'clips': c})[0] for c in ([], 'Idle', ['--replace'], [1])] + [api('api/import/clips', b)[0] for b in ({}, {'again': True, 'name': 'nope'}, {'batch': 'x', 'file': 'a.glb'})]
    check('介面：動作清單亂寫、沒有這個模型、沒有選檔，都擋下', bad == [400] * 7, bad)
finally:
    kill(srv)
check('匯入全程沒有叫模型開發者', all(c['tools'] == 'Read' for c in fake_calls()), [c['tools'] for c in fake_calls()])
finish()
