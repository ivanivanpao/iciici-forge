"""骨架、動畫、檢查動作：每一項故意做壞都要被擋，方塊人和門要能從製作走到遊戲裡播放。需要 GODOT、BLENDER、GUT_DIR"""
from common import *

import math
O = load_orch()
import model_steps as MS
FIX = REAL / 'tests' / 'fixtures' / 'models'
def src(name, f): return (FIX / name / f).read_text('utf-8')
def spec(name): return json.loads(src(name, 'spec.json'))


MAN, DOOR, SMOOTH = src('man', 'motion.py'), src('door', 'motion.py'), src('smooth', 'motion.py')
def edit(text, *pairs):
    for a, b in pairs:
        assert text.count(a) == 1, a
        text = text.replace(a, b)
    return text


# ---------- 規格：動作寫錯，開工前就說 ----------
def why(anims, steps={'anim': 'script'}, **checks):
    return '；'.join(MS.animation_problems({'steps': steps, 'contract': {'animations': anims}, 'checks': checks}))


ok = {'loop': True, 'seconds': [1, 2]}
check('規則：動作的名稱、循環、秒數寫錯會說明', not why({'walk': ok}) and '就要在 contract.animations' in why({}) and '只能用英文' in why({'走路': ok}) and '結尾不能是 loop' in why({'walk_loop': ok})
      and '要寫成' in why({'walk': {'loop': True, 'seconds': [2, 1]}}) and '沒有勾「做動畫」' in why({'walk': ok}, {}))
check('規則：動作容許值寫錯會說明', not why({'dive': ok}, motion={'jump': 1, 'clips': {'dive': {'below_ground': 2}}}) and '沒有這個動作' in why({'dive': ok}, motion={'clips': {'run': {}}})
      and '沒有「speed」' in why({'dive': ok}, motion={'speed': 1}))

# ---------- 關卡：先做好外形，再用各種動作接上去 ----------
shapes = {n: gate_model(n, src(n, 'build_model.py'), spec(n), (), '--stage', 'shape') for n in ('man', 'door', 'smooth')}
check('外形那一段：不用有骨架和動作就能過，並留下 shape.blend', all(r.get('ok') and (o / 'shape.blend').exists() for r, o in shapes.values()), [r for r, _ in shapes.values()])


def motion(k, model, py, more={}):
    s = spec(model); s.update(more)
    return gate_model(k, py, s, (), '--stage', 'motion', '--shape', shapes[model][1], source='motion.py')


# 骨架物件搬走、轉方向、縮放，骨頭和網格留在原地：看起來完全一樣，量到的也要一樣
def rig_at(py, size, place='(1.5, .4, .3), Euler((.2, 0, .5))'):
    return edit(py, ("    rig = rig_up(bpy.data.objects['Man'])\n", f"""    rig = rig_up(bpy.data.objects['Man'])
    from mathutils import Euler, Matrix
    at = Matrix.LocRotScale({place}, ({size},) * 3)
    rig.data.transform(at.inverted())
    rig.matrix_world = at
    bpy.data.objects['Man'].matrix_parent_inverse = at.inverted()
"""))


RIG_ONLY = MAN[:MAN.index("    clip(rig, 'idle'")]
def rig_spec(k=1):
    c = {x: y for x, y in spec('man')['contract'].items() if x != 'animations'}
    return {'steps': {'rig': 'script'}, 'contract': {**c, **{b: [v * k for v in c[b]] for b in ('bbox_min', 'bbox_max')}}}


STILL = "b['arm.R'].rotation_euler.z = -2.2 * min(1, f / 8, (40 - f) / 8)\n    b['arm.R'].rotation_euler.x = .25 * math.sin(f * .6)"
CASES = {      # 名稱: (顯示名稱, 該不該過, 結果裡要出現的文字, 模型, 腳本, 蓋掉規格的欄位)
    'm-ok': ('方塊人的動作通過', True, '', 'man', MAN),
    'd-ok': ('門沒有骨架也能做動作，通過', True, '', 'door', DOOR),
    'less': ('少一個動作被擋', False, '少了這些動作：wave', 'man', edit(MAN, ("    clip(rig, 'wave', range(0, 41, 2), wave)\n", ''))),
    'more': ('多一個規格沒有的動作被擋', False, '多了規格沒有的動作：jump', 'man', MAN + "    clip(rig, 'jump', range(0, 31, 2), walk)\n"),
    'long': ('動作長度不對被擋', False, '動作 walk：2.00 秒', 'man', edit(MAN, ("range(0, 31, 2), walk", 'range(0, 61, 2), walk'))),
    'seam': ('循環頭尾接不起來被擋', False, '循環的頭尾差', 'man', edit(MAN, ("range(0, 31, 2), walk", 'range(0, 24, 1), walk'), ('f / 30', 'f / 28'))),
    'floor': ('腳穿到地板下被擋', False, '動作 walk：最低點 -0.', 'man', edit(MAN, ('-.85 * (1 - math.cos(s))', '-.85 * (1 - math.cos(s)) - .15'))),
    'jump': ('突然跳動被擋', False, '相鄰兩格最多移動', 'man', edit(MAN, ("b['spine'].rotation_euler.x = math.sin(f / 60 * math.tau) * .03", "b['hips'].location.z = .8 if 30 <= f < 36 else 0"), ('range(0, 61, 5)', 'range(0, 61, 1)'))),
    'still': ('根本沒有在動被擋', False, '幾乎沒有在動', 'man', edit(MAN, (STILL, 'pass'))),
    'loose': ('有點沒有權重被擋', False, '有 4 個點沒有跟著任何骨頭', 'man', edit(MAN, ('range(i * 8, i * 8 + 8)', 'range(i * 8, i * 8 + (8 if i else 4))'))),
    'moved': ('綁骨架時偷改外形被擋', False, '個點的位置跟通過的外形不同', 'man', edit(MAN, ("    rig = rig_up(bpy.data.objects['Man'])\n", "    rig = rig_up(bpy.data.objects['Man'])\n    bpy.data.meshes['Man'].vertices[20].co.z += .03\n"))),
    'paint': ('做動作時改材質被擋', False, '外觀變了', 'man', MAN + "    bpy.data.materials['shirt'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0, 1, 0, 1)\n"),
    'bones': ('骨頭太多被擋', False, '骨頭 7 根（上限 5）', 'man', MAN, {'checks': {'max_bones': 5}}),
    'smooth': ('平滑的人形、自動權重通過', True, '', 'smooth', SMOOTH),
    'smear': ('平滑的人形有點的權重刷到別的骨頭被擋', False, '可能有點的權重刷到別的骨頭', 'smooth', edit(SMOOTH, ("    clip(rig, 'walk'", """    man = bpy.data.objects['Man']
    hand = max(man.data.vertices, key=lambda v: v.co.x).index
    for g in man.vertex_groups:
        g.remove([hand])
    man.vertex_groups['leg.R'].add([hand], 1, 'REPLACE')
    clip(rig, 'walk'"""))),
    'rig': ('只綁骨架、不做動畫：通過', True, '', 'man', edit(MAN[:MAN.index("    clip(rig, 'idle'")], ("    rig = rig_up(", '    rig_up(')), rig_spec()),
    'away': ('骨架物件不在原點、轉了方向，看起來一樣就通過', True, '', 'man', rig_at(MAN, 1)),
    'half': ('骨架物件縮小一半，看起來一樣就通過', True, '', 'man', rig_at(RIG_ONLY, .5), rig_spec()),
    'big': ('骨架物件縮小一半，模型真的比規格大一倍被擋', False, '接合規格 bbox_max.y = 1.84', 'man', rig_at(RIG_ONLY, .5, '(0, 0, 0), Euler()'), rig_spec(.5)),
    'free': ('人類放寬某個動作的地板限制：通過', True, '', 'man', edit(MAN, ('-.85 * (1 - math.cos(s))', '-.85 * (1 - math.cos(s)) - .15')), {'checks': {'motion': {'clips': {'walk': {'below_ground': .5}}}}}),
}
# 腳沒有接在小腿底下的骨架（用 IK 控制腳的模型，匯出後就是這樣）：foot.L 的上層是 hips，每個動作自己記位置
LOOSE_FOOT = edit(SMOOTH, ("    'leg.L': ('hips', (.12, 0, .85), (.12, 0, 0)),", "    'leg.L': ('hips', (.12, 0, .85), (.12, 0, .45)), 'shin.L': ('leg.L', (.12, 0, .45), (.12, 0, .1)), 'foot.L': ('hips', (.12, 0, .1), (.12, 0, 0)),"),
                  ("    clip(rig, 'walk'", """    man = bpy.data.objects['Man']
    for v in man.data.vertices:
        if v.co.x > 0 and v.co.z < .45:
            for g in man.vertex_groups:
                g.remove([v.index])
            man.vertex_groups['foot.L' if v.co.z < .1 else 'shin.L'].add([v.index], 1, 'REPLACE')
    clip(rig, 'walk'"""),
                  ("    b['hips'].location.y = -.85 * (1 - math.cos(s))\n", """    b['shin.L'].rotation_euler.x = max(s, 0)
    b['hips'].location.y = -.85 * (1 - math.cos(s))
    bpy.context.view_layer.update()
    b['foot.L'].matrix = b['shin.L'].matrix @ b['shin.L'].bone.matrix_local.inverted() @ b['foot.L'].bone.matrix_local
"""))
FOLLOW = "    b['foot.L'].matrix = b['shin.L'].matrix @ b['shin.L'].bone.matrix_local.inverted() @ b['foot.L'].bone.matrix_local\n"
CASES.update({
    'ik': ('腳沒有接在小腿底下，但動作裡一直跟著小腿：通過', True, '', 'smooth', LOOSE_FOOT),
    'ik-off': ('腳沒有接在小腿底下，動作裡也沒有跟著：照樣被擋', False, '關節 leg.L 彎 60 度', 'smooth', edit(LOOSE_FOOT, (FOLLOW, "    b['foot.L'].location.y = .1 * math.sin(f / 30 * math.tau)\n"))),
    'ik-rig': ('腳沒有接在小腿底下，也沒有動作可以看：照樣被擋', False, '關節 leg.L 彎 60 度', 'smooth', LOOSE_FOOT[:LOOSE_FOOT.index("    clip(rig, 'walk'")],
               {'steps': {'rig': 'script'}, 'contract': {k: v for k, v in spec('smooth')['contract'].items() if k != 'animations'}}),
})
done = gate_cases(CASES, motion)
ties = {k: json.loads((done[k][1] / 'lab.json').read_text('utf-8')).get('ties') for k in ('ik', 'ik-off', 'ik-rig', 'smooth', 'smear', 'm-ok')}
check('關卡：只有真的一直跟著的腳會一起動，並寫在結果裡；其他骨架都不受影響', ties.pop('ik') == [['foot.L', 'shin.L']] and not any(ties.values()) and '沒有接在 shin.L 底下' in ' '.join(done['ik'][0]['passed_checks']), ties)
res, out_ = done['m-ok']
check('關卡：每個動作有一張連續圖，有骨架的多一張關節檢查，不重拍外形的角度', [s['file'] for s in res.get('shots', [])] == ['joints.png', 'anim-idle.png', 'anim-walk.png', 'anim-wave.png'] and all((out_ / s['file']).stat().st_size > 20000 for s in res['shots']), res)
check('關卡：只綁骨架時，拍關節檢查給審查者看；沒有骨架的門不拍', [s['file'] for s in done['rig'][0].get('shots', [])] == ['joints.png'] and [s['file'] for s in done['d-ok'][0].get('shots', [])] == ['anim-close.png', 'anim-open.png'], done['rig'][0])
same = lambda a, b, keys: all(abs(x - y) <= .0002 for k in keys for x, y in zip(a['stats'][k], b['stats'][k]))
check('關卡：骨架物件放在哪裡、多大，量到的尺寸和位置都一樣', all(same(res, done[k][0], ('size', 'bbox_min', 'bbox_max')) for k in ('away', 'half', 'big', 'rig')), {k: done[k][0].get('stats') for k in ('m-ok', 'away', 'half', 'big')})
lab_of = lambda k: json.loads((done[k][1] / 'lab.json').read_text('utf-8'))
check('關卡：骨架物件放在哪裡，量到的動作都一樣', all(abs(v - lab_of('away')['clips'][n][k]) < .001 for n, c in lab_of('m-ok')['clips'].items() for k, v in c.items() if not k.endswith('_at')), (lab_of('m-ok')['clips'], lab_of('away')['clips']))
import glb as GLB
check('關卡：循環的動作由工具加上 -loop，Godot 才會自動循環', set(GLB.facts(out_ / 'model.glb')['clips']) == {'idle-loop', 'walk-loop', 'wave'})

# 截圖時剛好按到鍵盤：視窗停用之前（剛跳出來那一下）按的也不能影響結果。用程式送按鍵，跟真的按下去走同一條路
import model_gate as MG
from godot_common import run_godot
PRESS = """extends SceneTree

func _initialize() -> void:
	change_scene_to_file("res://lab.tscn")

func _process(_d: float) -> bool:
	for k in [KEY_TAB, KEY_1, KEY_LEFT, KEY_UP]:
		var e := InputEventKey.new()
		e.keycode = k
		e.pressed = true
		Input.parse_input_event(e)
	return false
"""
def press(name, *args):
    out = TMP / f'press-{name}'; out.mkdir()
    (out / 'spec.json').write_text(json.dumps(spec('man')), 'utf-8')
    with MG.Lab(out_ / 'model.glb') as lab:
        (lab / 'press.gd').write_text(PRESS, 'utf-8')
        run_godot(lab, ['--import'], out / 'import.log')
        r = run_godot(lab, ['--resolution', '900x700', *args, '--', f"--spec={out / 'spec.json'}", f'--out={out}'], out / 'lab.log', 'LAB_OK', window=True)
        return r, json.loads((out / 'lab.json').read_text('utf-8')) if (out / 'lab.json').exists() else {}
(quiet, a), (typed, b) = press('no'), press('yes', '-s', 'res://press.gd')
check('關卡：檢查動作的截圖途中按到鍵盤，不會出錯，量到的動作也一樣', quiet['ok'] and typed['ok'] and a['clips'] == b['clips'], (typed['errors'], a.get('clips'), b.get('clips')))

# 檢視器裡的動作：選動作播放，和像遊戲那樣操作（鍵盤用遊戲的設定，手把用假的訊號）
see = TMP / 'moves'; see.mkdir()
with MG.Lab(out_ / 'model.glb') as lab:
    shutil.copy(REAL / 'tests' / 'fixtures' / 'moves_probe.gd', lab / 'probe.gd')
    run_godot(lab, ['--import'], see / 'import.log')
    r = run_godot(lab, ['--resolution', '900x700', '-s', 'res://probe.gd', '--', f"--spec={TMP / 'press-no' / 'spec.json'}", f'--shots={see}'], see / 'probe.log', 'PROBE_OK', window=True)
P = json.loads((see / 'probe.json').read_text('utf-8')) if (see / 'probe.json').exists() else {}
def probe(name, test):
    try: good = r['ok'] and test()
    except (KeyError, IndexError, TypeError): good = False
    check(name, good, (r['errors'], P))
probe('檢視器：會動的模型列出全部動作，沒有標明玩家操作就只有選動作；打開是靜止姿勢', lambda: P['list']['clips'] == ['idle', 'walk', 'wave'] and not P['list']['ready'] and not P['list']['why'] and P['list']['clip'] == '')
probe('檢視器：選了動作會播；暫停就停住，調慢會變慢；開著循環會從頭再來，關掉就停在最後', lambda: P['walk']['clip'] == 'walk' and P['walk']['pose'] != P['list']['pose'] and abs(P['walk']['at'] - .3) < .001 and P['paused']['at'] == P['walk']['at']
      and P['paused']['pose'] == P['walk']['pose'] and abs(P['slow']['at'] - .3 - .3 * .75) < .001 and P['looped']['at'] < P['looped']['length'] and P['ended']['at'] == P['ended']['length'] and P['rest']['pose'] == P['list']['pose'])
probe('檢視器：controls.json 壞掉，或少了站著、往前走的動作：說明原因，照樣可以選動作', lambda: '格式不對' in P['broken']['why'] and '還不能像遊戲那樣操作' in P['missing']['why'] and not (P['broken']['ready'] or P['missing']['ready']) and P['missing']['clips'] == P['list']['clips'])
probe('檢視器：玩家操作的角色，按方向鍵會走、面向走的方向、播走路；放開會停', lambda: P['start']['playing'] and P['start']['position'] == [0, 0, 0] and P['up']['position'][2] < -.3 and abs(P['up']['position'][0]) < .01 and abs(abs(P['up']['facing']) - 3.14159) < .1 and P['up']['walk'] > .9
      and P['stop']['walk'] < .1 and P['stop']['position'] == P['stop2']['position'])
probe('檢視器：招式用遊戲設定的按鍵、你選的鍵，其他自動安排；會播動作、照設定移動；冷卻中再按沒有用；模型沒有的動作不會列出來', lambda: P['start']['buttons'] == [['揮手', ['K']], ['指定', ['左鍵']], ['自動', ['空白鍵']]] and P['wave']['busy'] > 0 and P['waved']['busy'] == 0 and abs(math.dist(P['waved']['position'], P['stop2']['position']) - 2) < .1 and P['again']['busy'] == 0)
probe('檢視器：手把的搖桿和按鈕也能操作；R 回到原位；換回選動作，模型也回到原位', lambda: P['pad']['position'][0] > .3 and P['padwave']['busy'] > 0 and P['back']['position'] == [0, 0, 0] and not P['listed']['playing'] and P['listed']['position'] == [0, 0, 0])

# ---------- 兩段流程：動作沒過只重做動作 ----------
dev = TMP / 'dev'
def dev_files(**rounds):
    """假開發者每一輪要寫的檔案：r1 是外形第 1 輪，m1、m2 是動作第 1、2 輪"""
    shutil.rmtree(dev, ignore_errors=True)
    for r, (f, text) in rounds.items():
        (dev / r).mkdir(parents=True); (dev / r / f).write_text(text, 'utf-8')


md = add_model('man', src('man', 'spec.json'), None, '# 方塊人\n紅衣服\n\n## 動作\n走路要輕快\n')
dev_files(r1=('build_model.py', src('man', 'build_model.py')), m1=('motion.py', CASES['floor'][4]), m2=('motion.py', MAN))
clear_calls()
rc, out = orch('model', 'man', '--rounds', '3', scenario='files', FAKE_DEV=str(dev))
st, ws = last_run('model-man-')
calls = fake_calls(); roles = ['審查' if c['tools'] == 'Read' else '動作' if c['prompt'].startswith('# 角色：動作開發者') else '外形' for c in calls]
check('兩段：外形過了接著做動作；動作沒過只重做動作，外形沒有重新審查', st['state'] == 'approved' and roles == ['外形', '審查', '動作', '動作', '審查'] and [h['stage'] for h in st['history']] == ['shape', 'motion', 'motion'], (st, roles, out[-1500:]))
check('兩段：動作開發者拿到外形的物件清單、做法和上一輪量到的數字', '| Man | 56 |' in calls[2]['prompt'] and 'keyframe_insert' in calls[2]['prompt'] and '動作 walk：最低點 -0.' in calls[3]['prompt']
      and '骨架和動作是下一段的事' in calls[0]['prompt'], calls[2]['prompt'][-1500:])
check('兩段：審查者看動作時只拿到連續圖，並知道不要挑外形', [f for f in calls[4]['files'] if f.endswith('.png')] == ['anim-idle.png', 'anim-walk.png', 'anim-wave.png', 'joints.png'] and '只審查動作' in calls[4]['shots_md'], calls[4]['files'])
rep = (ws / 'REPORT.md').read_text('utf-8')
check('兩段：報告分得出外形和動作', '| 1 | 外形 |' in rep and '| 3 | 動作 |' in rep, rep)

# 全部過了，只改動作的說明：外形沿用
(md / 'human-feedback.md').write_text('## 動作\n走路再快一點\n', 'utf-8')
dev_files(m1=('motion.py', MAN + '    # 快一點\n'))
clear_calls()
rc, out = orch('model', 'man', scenario='files', FAKE_DEV=str(dev))
st, _ = last_run('model-man-'); calls = fake_calls()
check('只寫動作的意見：外形沿用上次通過的，只叫動作開發者和一次審查', st['state'] == 'approved' and st.get('shape_reused') and len(calls) == 2 and '走路再快一點' in calls[0]['prompt'], (st, len(calls), out[-800:]))
rc, out = orch('release', 'man')
info = json.loads((PJ / 'models' / '_released' / 'man' / 'release.json').read_text('utf-8')) if rc == 0 else {}
check('方塊人：發布成功，紀錄裡有動作的來源檔', info.get('motion_source') == 'motion.py' and info.get('motion_sha256'), out[-400:])
rc, out = orch('status')
check('方塊人：status 沒有說工坊版本比較新', re.search(r'man\s+script\s+最近一次工坊迴圈：approved\s+發布：v1\n', out), out[-300:])
old = (md / 'motion.py').read_text('utf-8')
(md / 'motion.py').write_text(old + '\n', 'utf-8')
rc, out = orch('release', 'man')
check('通過之後 motion.py 又改過：不能發布', rc != 0 and 'motion.py' in out, out[-300:])
(md / 'motion.py').write_text(old, 'utf-8')

# 先停下來看外形；動作由你在 Blender 做
ds = spec('door'); ds['pause_after_shape'] = True
dd = add_model('door', json.dumps(ds, ensure_ascii=False), src('door', 'build_model.py'), '# 門')
clear_calls()
rc, out = orch('model', 'door', scenario='ok')
st, ws = last_run('model-door-')
check('規格設定先停：外形通過後停下來，還沒做動作', st['state'] == 'shape_ok' and len(fake_calls()) == 2 and '外形不會重做' in (ws / 'REPORT.md').read_text('utf-8'), (st, out[-400:]))
(dd / 'spec.md').write_text('# 門，重做', 'utf-8'); set_cfg(max_parallel_jobs=2)
rc, out = orch('model', 'door', scenario='ok'); st, ws = last_run('model-door-')
check('同時跑多個工作時也一樣停得下來：不會把工具自己搬回去的檔案說成是你改的', st['state'] == 'shape_ok' and not st.get('conflict'), (st, out[-600:]))
set_cfg(max_parallel_jobs=1)
ds['steps'] = {'anim': 'manual'}; ds.pop('pause_after_shape')
(dd / 'spec.json').write_text(json.dumps(ds, ensure_ascii=False), 'utf-8')
clear_calls()
rc, out = orch('model', 'door', scenario='ok')
st, ws = last_run('model-door-'); rep = (ws / 'REPORT.md').read_text('utf-8')
check('動作由你做：外形沿用、沒有叫 AI，並說要打開哪個檔案、存成什麼', st['state'] == 'need_motion' and not fake_calls() and 'shape/shape.blend' in rep and 'motion.blend' in rep and 'open、close' in rep, (st, rep))
(TMP / 'door_motion.py').write_text(DOOR, 'utf-8')
code = ("import bpy,runpy;bpy.ops.wm.open_mainfile(filepath=%r);runpy.run_path(%r)['animate']();"
        "[(setattr(o.animation_data,'action',None),setattr(o,'rotation_euler',(0,0,0))) for o in bpy.data.objects if o.animation_data];"
        "[a.__setattr__('use_fake_user',True) for a in bpy.data.actions];bpy.ops.wm.save_as_mainfile(filepath=%r)") % (str(ws / 'shape' / 'shape.blend'), str(TMP / 'door_motion.py'), str(dd / 'motion.blend'))
subprocess.run([os.environ['BLENDER'], '--background', '--factory-startup', '--python-expr', code], capture_output=True, stdin=subprocess.DEVNULL)
clear_calls()
rc, out = orch('model', 'door', scenario='ok')
st, _ = last_run('model-door-')
check('動作由你做：放好 motion.blend 就檢查並審查動作，沒有叫模型 AI', st['state'] == 'approved' and [c['tools'] for c in fake_calls()] == ['Read'], (st, out[-1500:]))
rc, out = orch('release', 'door')
check('門：發布成功', rc == 0, out[-400:])

# ---------- 平滑的人形：AI 做完，你在 Blender 修權重再接回來 ----------
sd = add_model('smooth', src('smooth', 'spec.json'), None, '# 人形')
dev_files(r1=('build_model.py', src('smooth', 'build_model.py')), m1=('motion.py', SMOOTH))
rc, out = orch('model', 'smooth', scenario='files', FAKE_DEV=str(dev))
st, ws = last_run('model-smooth-'); first = st['state']
(TMP / 'fix.py').write_text('''import bpy
man, rig = bpy.data.objects['Man'], bpy.data.objects['Rig']
bpy.context.scene.frame_set(9)                       # 停在走路的途中存檔，工具要會放回原本的姿勢
knee = [v.index for v in man.data.vertices if v.co.z < .2 and v.co.x > 0]
man.vertex_groups['leg.L'].add(knee, 1, 'REPLACE')
bpy.ops.wm.save_as_mainfile(filepath=%r)
''' % str(sd / 'motion.blend'), 'utf-8')
code = ("import bpy,runpy;bpy.ops.wm.open_mainfile(filepath=%r);runpy.run_path(%r)['animate']();runpy.run_path(%r)") % (str(ws / 'shape' / 'shape.blend'), str(sd / 'motion.py'), str(TMP / 'fix.py'))
subprocess.run([os.environ['BLENDER'], '--background', '--factory-startup', '--python-expr', code], capture_output=True, stdin=subprocess.DEVNULL)
ss = spec('smooth'); ss['steps'] = {'rig': 'manual', 'anim': 'manual'}
(sd / 'spec.json').write_text(json.dumps(ss, ensure_ascii=False), 'utf-8')
clear_calls()
rc, out = orch('model', 'smooth', scenario='ok')
st, _ = last_run('model-smooth-')
rc, rel = orch('release', 'smooth')
check('平滑的人形：AI 做的通過；改成你修過權重的 motion.blend，外形不重做，只審查一次就能發布', first == 'approved' and st['state'] == 'approved' and len(fake_calls()) == 1 and rc == 0, (first, st, out[-1500:], rel[-300:]))

# ---------- 遊戲：先用方塊的假動作寫程式，再換真模型 ----------
make_game(GAME)
scene = GAME / 'main.tscn'
scene.write_text(scene.read_text('utf-8').replace('model_name = "tower"', 'model_name = "man"')
                 + '\n[node name="Door" type="Node3D" parent="."]\ntransform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 2, 0, 0)\nscript = ExtResource("2")\nmodel_name = "door"\n', 'utf-8')
(GAME / 'acceptance' / 'press_key.gd').write_text('''extends RefCounted

func run(t) -> void:
	var man: Node3D = t.scene().get_node("Tower")
	var p := Models.play(man, "walk")
	t.check(p != null and p.current_animation == "walk", "沒有在播走路")
	t.check(p != null and p.get_animation("walk").loop_mode == Animation.LOOP_LINEAR and p.get_animation("wave").loop_mode == Animation.LOOP_NONE, "循環設定不對")
	Models.play(man, "wave")
	Models.play(t.scene().get_node("Door"), "open")
	await t.frames(20)
	t.check(p.current_animation == "wave", "揮手太早結束")
	await t.frames(90)
	t.check(not p.is_playing(), "揮手應該播完了")
''', 'utf-8')
old_api = (REAL / 'templates' / 'game' / 'core' / 'models.gd').read_text('utf-8')
stripped = old_api[:old_api.index('## 播放模型的動作')] + old_api[old_api.index('func _placeholder'):old_api.index('	if c.get("animations"')] + '	return root\n'
(GAME / 'core' / 'models.gd').write_text(stripped, 'utf-8', newline='\n')
commit_all('方塊人和門')
set_cfg(uses_models=['man', 'door'])
O.set_project('t')
check('舊專案的 core/models.gd 跟以前工具放的一樣：可以直接換新；被改過就說明，不覆蓋', O.game_problems('code') == [] and (
      (GAME / 'core' / 'models.gd').write_text(stripped + '# 我改的\n', 'utf-8', newline='\n') and any('play()' in p for p in O.game_problems('code'))), O.game_problems('code'))
g('checkout', '--', '.')
shutil.move(PJ / 'models' / '_released', TMP / 'released')          # 模型還沒發布，也能先寫程式
rc, out = orch('code', '--rounds', '1', scenario='game_ok')
code_st, _ = last_run('code-')
check('模型還沒發布：用到動作的程式，用方塊的假動作也能通過', code_st['state'] == 'approved', out[-1500:])
rm(PJ / 'models' / '_released'); shutil.move(TMP / 'released', PJ / 'models' / '_released')          # 工具會自動補一個空的發布區
g('merge', code_st['branch'])
check('舊專案的 core/models.gd 在 AI 的分支上更新，合併後就有 play()', 'func play(' in (GAME / 'core' / 'models.gd').read_text('utf-8'))
rc, out = orch('run', '--rounds', '1', scenario='ok')
run_st = last_run('')[0] if rc == 0 else {'state': out}
check('組合：真的方塊人和門在遊戲裡播放動作，通過', run_st['state'] == 'approved', out[-2000:])
finish()
