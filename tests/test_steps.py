"""模型的可選步驟：規格怎麼勾、開工前的把關、勾了和沒勾的檢查。需要 GODOT、BLENDER。會跳出 Godot 視窗截圖，不要最小化"""
from common import *

O = load_orch()
import model_steps as MS
BOX = ([-0.15] * 3, [0.15] * 3)


# ---------- 搭配規則：不合就不開工 ----------
def why(steps, source='script'):
    return '；'.join(MS.step_problems({'steps': steps, 'source': source}))


check('規則：沒有 steps（舊規格）和空的 {} 都沒有問題', MS.step_problems({}) == [] and MS.step_problems({'steps': {}}) == [])
check('規則：烘焙、貼圖要搭配展 UV；拓撲要搭配高模；高模要搭配拓撲或烘焙',
      all(w in why(s) for s, w in (({'bake': 'script'}, '「展 UV」'), ({'texture': 'asset'}, '「展 UV」'), ({'retopo': 'script'}, '「高模」'), ({'high': 'manual'}, '「拓撲」或「烘焙」')))
      and not why({'uv': 'script', 'bake': 'script', 'high': 'manual'}) and not why({'anim': 'script'}))
check('規則：步驟名稱、誰做寫錯會說明', '沒有「paint」' in why({'paint': 'script'}) and "收到 'ai'" in why({'uv': 'ai'}) and 'steps 要是物件' in why(['uv']))
check('規則：source 是 manual 不能寫 script；script 的展 UV 不能寫 manual；骨架和動畫要同一邊做',
      '全部由你' in why({'uv': 'script'}, 'manual') and '只能寫 script' in why({'uv': 'manual'}) and '同一邊' in why({'rig': 'manual', 'anim': 'script'})
      and not why({'uv': 'manual', 'texture': 'asset', 'rig': 'manual', 'anim': 'manual'}, 'manual'))
check('規則：檢查上限寫錯會說明', len(MS.limit_problems({'checks': {'max_texture': '1024', 'uv_tiling': 1, 'max_uv_overlap': -1}})) == 3 and not MS.limit_problems({'checks': {'max_triangles': 5}}))
seen = lambda **v: '；'.join(MS.view_problems({'views': [{'name': 'a', 'dir': [1, 0, 0], **v}]}))
check('規則：截圖角度沒填、寫錯會說是哪一格；target 可以是原點，up、target 可以不寫', not seen() and not seen(target=[0, 0, 0], up=[0, 0, -1]) and '第 2 格還沒填' in seen(target=[0, '【高】', 0])
      and all('3 個數字' in seen(**v) for v in ({'dir': None}, {'dir': [0, 0, 0]}, {'up': [0, 1]}, {'target': [0, '1', 0]})) and 'views 要是清單' in '；'.join(MS.view_problems({'views': [{'dir': [1, 0, 0]}]})))
clear_calls()
d = add_model('combo', spec_json('combo', *BOX, steps={'texture': 'script'}), box_py(0.3, 0.3, 0.3))
rc, out = orch('model', 'combo')
check('搭配不起來的勾選：開工前就停下並說原因，沒有叫 AI', rc != 0 and '「展 UV」' in out and not fake_calls(), out[-400:])
rm(d)

# ---------- 風格：每個模型自己選，沒選就跟以前一樣 ----------
def prompts(name, **spec):                             # 跑一輪假的 Claude，回傳（開發者的提示詞, 審查者的那一筆紀錄）
    clear_calls()
    d = add_model(name, spec_json(name, *BOX, steps={}, **spec), box_py(0.3, 0.3, 0.3))
    rc, out = orch('model', name, '--rounds', '1')
    calls = fake_calls()
    rm(d)
    return next((c['prompt'] for c in calls if c['prompt'].startswith('# 角色：模型開發者')), out), next((c for c in calls if '視覺審查者' in c['prompt'][:20]), {'files': [], 'style_md': out})


styles = O.model_styles()
check('風格：內建低面數、手繪卡通、寫實三種，每種都有建議、做法、審查', set(styles) == {'lowpoly', 'cartoon', 'realistic'} and all(all(s.values()) for s in styles.values()), {k: list(v) for k, v in styles.items()})
dev, vis = prompts('plainstyle')
check('風格：沒有選的模型，開發者和審查者都看不到任何風格的說明', '# 這個模型的風格：' not in dev and not any(s['make'] in dev for s in styles.values()) and 'spec.md' in vis['files'] and 'style.md' not in vis['files'], (dev[-1500:], vis['files']))
dev, vis = prompts('real', style='realistic')
check('風格：選了寫實，開發者只拿到寫實的做法，審查者只拿到寫實的審查標準', '# 這個模型的風格：寫實' in dev and styles['realistic']['make'] in dev and not any(styles[k][p] in dev for k, p in (('lowpoly', 'make'), ('cartoon', 'make'), ('realistic', 'review')))
      and styles['realistic']['review'] in (vis['style_md'] or '') and styles['lowpoly']['review'] not in vis['style_md'] and 'style.md' in vis['files'], (dev[-1500:], vis['style_md']))
check('風格：示範圖只給人看，開發者的提示詞和審查者的資料夾都沒有', 'docs/images' not in dev and '.jpg' not in ' '.join(vis['files']) and 'style-realistic' not in dev and not any(f.startswith('ref/') for f in vis['files']), vis['files'])
mine = PJ / 'agents.local' / 'model-styles.md'; mine.parent.mkdir(exist_ok=True)
mine.write_text('## pixel-art 像素風\n### 建議\n用小貼圖\n### 做法\n一格一格的\n### 審查\n鋸齒是對的\n\n## cartoon 我的卡通\n### 做法\n黑色描邊\n', 'utf-8')
own = O.model_styles()
dev, vis = prompts('pixel', style='pixel-art')
check('風格：agents.local/model-styles.md 可以加自己的，代號一樣就換掉內建的，其他內建的還在', list(own) == ['lowpoly', 'cartoon', 'realistic', 'pixel-art'] and own['cartoon']['name'] == '我的卡通' and own['cartoon']['make'] == '黑色描邊'
      and own['realistic'] == styles['realistic'] and '# 這個模型的風格：像素風\n一格一格的' in dev and '鋸齒是對的' in (vis['style_md'] or ''), (own, vis['style_md']))
own_text = O.style_text(PJ / 'models' / 'none', 'motion') + O.review_style(PJ / 'models' / 'none', 'motion')      # 沒有這個模型：什麼都不給
d = add_model('mover', spec_json('mover', *BOX, style='pixel-art', steps={'anim': 'script'}), box_py(0.3, 0.3, 0.3))
check('風格：自己加的風格沒寫動作的部分，做動作的 AI 不會拿到空的標題，審查動作的還是知道是哪一種風格', own_text == '' and O.style_text(d, 'motion') == '' and O.review_style(d, 'motion') == '# 風格：像素風\n\n鋸齒是對的\n', (O.style_text(d, 'motion'), O.review_style(d, 'motion')))
rm(d); mine.unlink()

# ---------- 角色：只有標成角色的模型才拿到角色的說明 ----------
part = {t: O.character_part(t) for t in ('外形', '動作', '審查外形', '審查動作')}
extra = lambda text: [k for k, s in styles.items() for p in ('char_make', 'char_review', 'move_make', 'move_review') if s[p] in text] + [t for t, x in part.items() if x in text]
dev, vis = prompts('prop', style='cartoon')
check('角色：道具只拿到風格的做法和審查，沒有任何角色、動作的說明', all(part.values()) and styles['cartoon']['make'] in dev and not extra(dev) and not extra(vis['style_md']), (extra(dev), extra(vis['style_md'])))
dev, vis = prompts('hero', style='cartoon', character=True)
check('角色：標成角色，做外形的 AI 多拿到通用做法和這個風格的角色做法，審查者多拿到角色的審查標準，都沒有動作的部分', set(extra(dev)) == {'cartoon', '外形'} and styles['cartoon']['make'] in dev and styles['cartoon']['char_make'] in dev
      and set(extra(vis['style_md'])) == {'cartoon', '審查外形'} and styles['cartoon']['char_review'] in vis['style_md'] and styles['cartoon']['review'] in vis['style_md'], (extra(dev), extra(vis['style_md'])))
dev, vis = prompts('nostyle', character=True)
check('角色：沒有選風格也可以，只拿到通用的角色做法和審查', extra(dev) == ['外形'] and extra(vis['style_md']) == ['審查外形'] and '# 這個模型的風格：' not in dev, (extra(dev), vis['style_md']))
d = add_model('dancer', spec_json('dancer', *BOX, style='realistic', character=True, steps={'rig': 'script', 'anim': 'script'}), box_py(0.3, 0.3, 0.3))
dev, vis, all_ = O.style_text(d, 'motion'), O.review_style(d, 'motion'), O.review_style(d, 'full')
check('角色：做動作和審查動作的 AI 只拿到動作的那幾段；一次做完的審查兩邊都看', set(extra(dev)) == {'realistic', '動作'} and styles['realistic']['move_make'] in dev and styles['realistic']['make'] not in dev and styles['realistic']['char_make'] not in dev
      and set(extra(vis)) == {'realistic', '審查動作'} and styles['realistic']['move_review'] in vis and styles['realistic']['review'] not in vis
      and set(extra(all_)) == {'realistic', '審查外形', '審查動作'} and all(styles['realistic'][k] in all_ for k in ('review', 'char_review', 'move_review')), (extra(dev), extra(vis), extra(all_)))
rm(d)
bad = add_model('badchar', spec_json('badchar', *BOX, character='yes'), box_py(0.3, 0.3, 0.3))
check('角色：character 寫錯，開工前會說明', any('character' in p for p in O.spec_problems(bad)), O.spec_problems(bad))
rm(bad)
# 說明裡可以照抄的程式：真的執行得起來，也不會被「模型只能用程式產生」的檢查擋下
code = '\n'.join(re.findall(r'(?ms)^```python\n(.*?)^```', O.agent_md('model-character.md')))
guide = TMP / 'guide.py'
guide.write_text('import math\nimport bpy\nfrom mathutils import Matrix, Quaternion, Vector\n\n' + code + """

def build():
    m = bpy.data.materials.new('skin'); m.diffuse_color = (0.8, 0.6, 0.5, 1)
    m.use_nodes = True
    part('ArmL', [tube([((0, 0, 0), 0.05, 0.05), ((0.1, 0, -0.1), 0.05, 0.04), ((0.2, 0, -0.2), 0.04, 0.04)])], [m])
    part('Head', [ball((0, 0, 0.3), (0.1, 0.1, 0.12))], [m])
    part('Head-hair', [lock([(0, -0.1, 0.42), (0.05, -0.12, 0.38), (0.06, -0.12, 0.3)], 0.002, 0.02)], [m])


def animate():
    rig = bpy.data.objects.new('Rig', bpy.data.armatures.new('Rig')); bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    last = None
    for n, a, b in (('hips', (0, 0, -0.1), (0, 0, 0)), ('upper_arm.L', (0, 0, 0), (0.1, 0, -0.1)), ('forearm.L', (0.1, 0, -0.1), (0.2, 0, -0.2)), ('head', (0, 0, 0.2), (0, 0, 0.4))):
        e = rig.data.edit_bones.new(n); e.head, e.tail, e.parent = a, b, rig.data.edit_bones.get('hips') if n != 'forearm.L' else last
        last = e
    bpy.ops.object.mode_set(mode='OBJECT')
    o = bpy.data.objects
    bind(rig, o['ArmL'], ['upper_arm.L', 'forearm.L']); bind(rig, o['Head'], ['head']); bind(rig, o['Head-hair'], ['head'])
    assert abs(joint([o['ArmL']], 'upper_arm.L', 'forearm.L').x - 0.1) < 0.02
    def nod(b, t):
        turn(b['forearm.L'], x=keys(t, (0, 0), (0.5, 40), (1, 0)))
        twist(b['forearm.L'], 30)
        ground(rig, 'hips', [('forearm.L', (0.2, 0, -0.2))], up=0.1)
        bpy.context.view_layer.update()
        assert abs((b['forearm.L'].matrix @ rig.data.bones['forearm.L'].matrix_local.inverted() @ Vector((0.2, 0, -0.2))).z - 0.1) < 1e-4
    clip(rig, 'nod', 20, 5, nod)
""", 'utf-8')
sys.path.insert(0, str(SB / 'gates')); import model_gate as MG
run = f"import runpy\nns = runpy.run_path({str(guide)!r})\nimport bpy\nbpy.ops.wm.read_factory_settings(use_empty=True)\nns['build'](); ns['animate']()\nprint('GUIDE_OK', len(bpy.data.actions['nod'].layers))"
r = subprocess.run([os.environ['BLENDER'], '--background', '--factory-startup', '--python-expr', run], capture_output=True, text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL)
check('角色：說明裡照抄的程式在 Blender 執行得起來，關卡也不會說它違規', 'GUIDE_OK' in r.stdout and MG.source_violations(guide) == [], (r.stdout[-600:], r.stderr[-1200:], MG.source_violations(guide)))

# ---------- 指令 person：照設定產生寫實的人 ----------
import person as PN
check('人物設定：範本沒有問題；年齡、身高、清單、多寫的項目寫錯都會說明', PN.recipe_problems(PN.START) == [] and all(PN.recipe_problems({**PN.START, **x}) for x in ({'age': 12}, {'height': 172}, {'clothes': []}, {'gender': 'x'}, {'race': {}}, {'hairs': 'x'}, {'hair': 3}))
      and PN.recipe_problems({**PN.START, 'hair': None}) == [] and '缺少 age' in PN.recipe_problems({k: v for k, v in PN.START.items() if k != 'age'})[0], PN.recipe_problems(PN.START))
STEPS6 = {'high': 'asset', 'retopo': 'script', 'uv': 'script', 'texture': 'script', 'rig': 'script', 'anim': 'script'}
d = add_model('nohigh', spec_json('nohigh', *BOX, steps={}), box_py(0.3, 0.3, 0.3))
rc, out = orch('person', 'nohigh')
check('產生人物：高模沒有選現成素材就不做，並說要怎麼寫', rc == 3 and '"high": "asset"' in out and not (d / 'inputs').exists(), out[-400:])
rm(d)
rc, out = orch('person', '--list'); have = rc == 0
d = add_model('villager', spec_json('villager', ['【最小 x】'] * 3, ['【最大 x】'] * 3, steps=STEPS6, style='realistic', character=True))
(d / 'inputs').mkdir(); (d / 'inputs' / 'high.blend').write_bytes(b'mine'); clear_calls()
(d / 'person.json').write_text(json.dumps({**PN.START, 'age': 5}), 'utf-8')
rc, out1 = orch('person', 'villager')
check('產生人物：設定寫錯就停下並說明，原本的高模不動', rc == 3 and 'age 要是 18 到 90' in out1 and (d / 'inputs' / 'high.blend').read_bytes() == b'mine', out1[-400:])
(d / 'person.json').unlink()
rc, out2 = orch('person', 'villager')
if have:                                               # 這台電腦裝了 MPFB 和素材包：真的產生一個
    spec, row = json.loads((d / 'spec.json').read_text('utf-8')), O.asset_rows(d).get('high.blend', {})
    old = list((d / 'inputs' / '_old').glob('high-*.blend'))
    check('產生人物：做出高模，填好大小和來源，原本的高模搬到 _old，沒有叫 AI', rc == 0 and (d / 'inputs' / 'high.blend').stat().st_size > 1e6 and [f.read_bytes() for f in old] == [b'mine'] and (d / 'person.json').exists()
          and abs(spec['contract']['bbox_max'][1] - PN.START['height']) < 0.15 and spec['contract']['bbox_min'][1] == 0 and row['source'] and row['author'] and not fake_calls(), (out2[-900:], spec['contract'], row))
else:
    print('  （這台電腦沒有 MPFB 或素材包，只測說得出缺什麼，沒有真的產生人物）')
    check('產生人物：沒裝 MPFB 或素材包，會說缺什麼、安裝說明在哪裡，原本的高模不動', rc == 3 and 'docs/characters.md' in out and 'docs/characters.md' in out2 and (d / 'inputs' / 'high.blend').read_bytes() == b'mine' and not list((d / 'inputs').glob('_old/*')), (out[-400:], out2[-400:]))
rm(d)

clear_calls()
d = add_model('badstyle', spec_json('badstyle', *BOX, style='oil'), box_py(0.3, 0.3, 0.3))
rc, out = orch('model', 'badstyle')
check('風格：寫了沒有的風格，開工前就停下並列出可以寫的，沒有叫 AI', rc != 0 and '沒有「oil」這種風格' in out and 'realistic（寫實）' in out and not fake_calls(), out[-400:])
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
gate_cases(CASES, lambda k, py, steps: gate_model(k, py, {**json.loads(spec_json(k, *BOX)), **({} if steps is None else {'steps': steps})}))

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
