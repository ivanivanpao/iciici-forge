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
check('風格：內建低面數、手繪卡通、寫實三種，每種都有建議、做法、審查', set(styles) == {'lowpoly', 'cartoon', 'realistic'} and all(s[k] for s in styles.values() for k in ('name', 'tip', 'make', 'review')), {k: list(v) for k, v in styles.items()})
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
rm(mine)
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
