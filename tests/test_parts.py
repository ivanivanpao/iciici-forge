"""計畫之間的約定的測試，需要 GODOT、GUT_DIR。「敵人」（foe）需要「疊垃圾」（stack）的塔：先用替身做，塔做好之後要符合同一份約定。
替身寫錯、少做、漏進正式的程式，都要抓得到。假的開發者照這裡準備好的檔案改遊戲，不用 AI"""
from common import *

O = load_orch()
add_model('tower', (TOWER / 'spec.json').read_text('utf-8'), md='# 塔')
set_cfg(uses_models=['tower'], stall_rounds=9)
make_game(GAME)
(PJ / 'workspace').mkdir(exist_ok=True)
DEV = TMP / 'dev'; ENV['FAKE_DEV'] = str(DEV)
KEY, PT = 'stack.tower', 'test/scenarios/part_stack_tower.gd'
SETTINGS = (GAME / 'project.godot').read_text('utf-8')


def task(title, files, tests, **kw):
    return {'title': title, 'do': ['做出來'], 'dont': ['不改別的'], 'files': files, 'done': ['看得到'], 'tests': tests, **kw}


def plan(title, *tasks, **kw):
    return {'title': title, 'goal': '', 'questions': [], 'stages': [{'title': '第一段', 'question': '好玩嗎？', 'tasks': list(tasks)}], **kw}


GIVE = {'id': 'tower', 'text': '疊起來的塔。add 往上疊，count 說現在幾層，疊的時候發出 changed', 'scene': 'systems/stack/tower.tscn',
        'methods': [{'name': 'add', 'args': ['int']}, {'name': 'count', 'args': [], 'returns': 'int'}], 'signals': [{'name': 'changed', 'args': ['int']}]}
BODY_P = plan('走路', task('走路', ['main.gd'], ['test/unit/test_walk.gd']))
STACK_P = plan('疊垃圾', task('塔', ['systems/stack/'], ['test/scenarios/stack_start.gd', PT]), gives=[GIVE])
FOE_P = plan('敵人', task('敵人', ['entities/foe/'], ['test/scenarios/foe_start.gd', PT]), needs=[KEY])


def put(p, pid):
    f = TMP / 'in.json'; f.write_text(json.dumps(p, ensure_ascii=False), 'utf-8')
    return orch('plan', 'import', str(f), '--plan', pid, *(['--replace'] if pid != 'main' and (PJ / 'plans' / f'{pid}.json').exists() else []))


def dev(**rounds):
    rm(DEV); DEV.mkdir()
    for k, files in rounds.items():
        for f, text in files.items():
            (DEV / k / f).parent.mkdir(parents=True, exist_ok=True); (DEV / k / f).write_text(text, 'utf-8')


def view(pid=''):
    with O.on_plan(pid):
        return O.plan_view()


def played():
    d = PJ / 'workspace' / f'playtest-20260101-{len(list((PJ / "workspace").glob("playtest-2*"))):06d}'; d.mkdir()
    (d / 'play.json').write_text(json.dumps({'id': O.play_target()['id'], 'started': '2026-01-01T00:00:00', 'ended': 'x', 'errors': []}), 'utf-8')


def problems(pid, p):
    with O.on_plan(pid):
        return '；'.join(x for _, x in O.plan_problems(O.plan_clean(p), {'tasks': {}, 'plan': None}))


branch_file = lambda f, b='main': g('show', f'{b}:{f}')
prompts = lambda: [c['prompt'] for c in fake_calls() if c['mode'] == 'acceptEdits']

# ---------- 格式和確認 ----------
put(BODY_P, 'main'); orch('plan', 'confirm')
rc, out = put(STACK_P, 'stack')
check('約定存進計畫，格式補齊', rc == 0 and view('stack')['plan']['gives'][0]['methods'] == [{'name': 'add', 'args': ['int'], 'returns': 'void'}, {'name': 'count', 'args': [], 'returns': 'int'}], out)
check('沒有約定的計畫：檔案裡沒有多的欄位', 'gives' not in view()['plan'] and 'needs' not in view()['plan'] and view()['confirmed'])
check('寫齊的沒有問題', problems('stack', STACK_P) == '' and problems('foe', FOE_P) == '', (problems('stack', STACK_P), problems('foe', FOE_P)))
one = lambda **kw: problems('stack', {**STACK_P, 'gives': [{**GIVE, **kw}]})
for why, got, text in (('沒寫是什麼', one(text=''), '還沒寫它是什麼'), ('沒有方法也沒有訊號', one(methods=[], signals=[]), '至少要有一個'), ('代號不對', one(id='Tower'), '小寫英文'), ('場景是別人的', one(scene='entities/foe/a.tscn'), '自己的 .tscn'),
                       ('場景在試玩場', one(scene='playgrounds/stack/tower.tscn'), '自己的 .tscn'), ('型別寫中文', one(methods=[{'name': 'add', 'args': ['數字']}]), '只能是英文'),
                       ('沒有任務負責做', problems('stack', plan('疊垃圾', task('塔', ['systems/stack/'], ['test/scenarios/stack_start.gd']), gives=[GIVE])), PT),
                       ('需要的東西沒有人給', problems('foe', {**FOE_P, 'needs': ['stack.nope']}), '不在別的計畫'), ('需要的東西沒有小測試', problems('foe', plan('敵人', task('敵人', ['entities/foe/'], ['test/scenarios/foe_start.gd']), needs=[KEY])), '還沒有小測試'),
                       ('列了不相干的約定測試', problems('', plan('走路', task('走路', ['main.gd'], [PT]))), '不是這個計畫的約定'), ('本體寫了需要別的', problems('', {**BODY_P, 'needs': [KEY]}), '遊戲本體不用寫')):
    check('不能確認：' + why, text in got, got)
rc, out = put({**STACK_P, 'gives': ['x']}, 'bad')
check('格式不對：不收', rc != 0 and '格式不對' in out and 'bad' not in O.plan_ids(), out)
put(FOE_P, 'foe')
check('有人需要的約定不能拿掉', '「敵人」需要「stack.tower」' in problems('stack', plan('疊垃圾', task('塔', ['systems/stack/'], ['test/scenarios/stack_start.gd']))), problems('stack', plan('x', task('塔', ['systems/stack/'], ['test/scenarios/stack_start.gd']))))
rc1, o1 = orch('plan', 'confirm', '--plan', 'stack'); rc2, o2 = orch('plan', 'confirm', '--plan', 'foe')
check('兩個計畫都確認', rc1 == rc2 == 0, o1 + o2)

# ---------- 先做需要塔的那一個：塔還沒有，用替身 ----------
scene = lambda script, name: f'[gd_scene format=3]\n\n[ext_resource type="Script" path="res://{script}" id="1"]\n\n[node name="{name}" type="Node3D"]\nscript = ExtResource("1")\n'
CAM = '\n[node name="Camera" type="Camera3D" parent="."]\n'
SI = 'playgrounds/foe/stand_ins/'
STAND = 'extends Node3D\n## 塔的替身\n\nsignal changed(n: int)\nvar _n := 0\n\nfunc add(n: int) -> void:\n\t_n += n\n\tchanged.emit(_n)\n\nfunc count() -> int:\n\treturn _n\n'
FOE_GD = 'extends Node3D\n## 敵人：看塔有幾層\n\nvar _tower: Node\n\nfunc setup(tower: Node) -> void:\n\t_tower = tower\n\nfunc sees() -> int:\n\treturn _tower.count()\n'
TRY_GD = 'extends Node3D\n## 敵人的試玩場\n\nconst Parts := preload("res://core/parts.gd")\nconst Foe := preload("res://entities/foe/foe.gd")\nvar tower := Parts.create("stack.tower")\nvar foe := Foe.new()\n\nfunc _ready() -> void:\n\tadd_child(tower)\n\tadd_child(foe)\n\tfoe.setup(tower)\n'
START = 'extends RefCounted\n\nfunc run(t) -> void:\n\tvar s: Node = t.scene()\n\ts.tower.add(2)\n\tt.check(s.foe.sees() == 2, "敵人要看得到 2 層")\n'
PART_T = 'extends RefCounted\n## 約定：塔疊幾層、數得到、會發出訊號\nconst Parts := preload("res://core/parts.gd")\n\nfunc run(t) -> void:\n\tvar tower: Node = Parts.create("stack.tower")\n\tt.scene().add_child(tower)\n\tvar got := []\n\ttower.connect("changed", func(n: int) -> void: got.append(n))\n\ttower.call("add", 3)\n\tawait t.frames(2)\n\tt.check(tower.call("count") == 3, "疊 3 層要數到 3")\n\tt.check(got == [3], "要發出 changed(3)")\n'
base = {'entities/foe/foe.gd': FOE_GD, 'playgrounds/foe/try.gd': TRY_GD, 'playgrounds/foe/try.tscn': scene('playgrounds/foe/try.gd', 'Try') + CAM, 'test/scenarios/foe_start.gd': START, PT: PART_T}
full = {**base, SI + 'stack_tower.gd': STAND, SI + 'stack_tower.tscn': scene(SI + 'stack_tower.gd', 'Tower')}
clear_calls()
dev(r1=base, r2={**full, SI + 'stack_tower.gd': STAND.replace('count() -> int:\n\treturn _n', 'count() -> String:\n\treturn str(_n)').replace('signal changed(n: int)', 'signal changed(n: int, more: int)').replace('emit(_n)', 'emit(_n, 0)'), 'test/scenarios/foe_start.gd': START.replace('== 2', '!= null')},
    r3={**full, SI + 'stack_tower.gd': STAND.replace('_n += n', '_n += n + 1')}, r4={**full, 'entities/foe/foe.gd': FOE_GD + '\nconst SPARE := "res://playgrounds/foe/stand_ins/stack_tower.tscn"\nconst DIRECT := "res://systems/stack/tower.tscn"\nconst P := preload("res://core/parts.gd")\n'}, r5=full)
rc, out = orch('plan', 'next', '--plan', 'foe', '--rounds', '5', scenario='files')
st, ws = last_run('code-'); fb = {i: (ws / 'messages' / f'r0{i}-feedback.md').read_text('utf-8') for i in range(1, 5) if (ws / 'messages' / f'r0{i}-feedback.md').exists()}
check('少做替身：抓得到', 'stack_tower.tscn' in fb.get(1, '') and not st['history'][0]['approved'], fb.get(1, '')[:1800])
check('替身的型別和訊號不對：說要什麼、現在是什麼', all(x in fb.get(2, '') for x in ('在 foe 的替身', 'count 要回傳 int，現在是 String', 'changed 的參數要 1 個，現在是 2 個')), fb.get(2, '')[:1800])
check('替身做的事跟約定不一樣：同一個小測試抓得到', '約定 stack.tower（foe 的替身）' in fb.get(3, '') and '疊 3 層要數到 3' in fb.get(3, ''), fb.get(3, '')[:1800])
check('替身漏進正式的程式、直接用別的計畫的檔案、到處拿約定：都抓得到', all(x in fb.get(4, '') for x in ('用到試玩場的 playgrounds/foe/stand_ins/stack_tower.tscn', '直接用了「疊垃圾」那個計畫的 systems/stack/tower.tscn', '不能用 Parts')), fb.get(4, '')[:1800])
check('都對了才通過', st['state'] == 'approved' and st['round'] == 5, (st['state'], st.get('round'), out[-2500:]))
p = prompts()[0]
check('交給 AI 的說明：約定、替身放哪裡、怎麼拿', all(x in p for x in ('`stack.tower`，替身放 `playgrounds/foe/stand_ins/stack_tower.tscn`', '`count() -> int`', '`changed(int)`', 'Parts.create("名稱")')), p[p.find('# TASK.md'):][:3000])
check('工具把約定放進遊戲，AI 不能改', 'stack.tower' in branch_file('core/parts.json', st['branch']) and 'core/parts.gd' in O.deny_files() and not (GAME / 'core' / 'parts.gd').exists())
check('試玩：塔還沒做好，用替身', O.play_stand_ins('foe') == ['--stand-ins=foe:stack.tower'], O.play_stand_ins('foe'))
played(); rc, out = orch('playtest', 'good')
check('收下敵人', rc == 0 and view('foe')['done'] == 1, out)

# ---------- 再做真的：要符合同一份約定 ----------
REAL_GD = STAND.replace('## 塔的替身', '## 真的塔')
STACK_TRY = 'extends Node3D\n## 疊垃圾的試玩場\n\nconst Tower := preload("res://systems/stack/tower.tscn")\nvar tower := Tower.instantiate()\n\nfunc _ready() -> void:\n\tadd_child(tower)\n'
stack = {'systems/stack/tower.gd': REAL_GD, 'systems/stack/tower.tscn': scene('systems/stack/tower.gd', 'Tower'), 'playgrounds/stack/try.gd': STACK_TRY, 'playgrounds/stack/try.tscn': scene('playgrounds/stack/try.gd', 'Try') + CAM,
         'test/scenarios/stack_start.gd': 'extends RefCounted\n\nfunc run(t) -> void:\n\tt.scene().tower.add(1)\n\tt.check(t.scene().tower.count() == 1, "一層")\n'}
clear_calls()
dev(r1={**stack, 'systems/stack/tower.gd': REAL_GD.replace('\tchanged.emit(_n)\n', ''), PT: PART_T.replace('got == [3]', 'true')}, r2=stack)
rc, out = orch('plan', 'next', '--plan', 'stack', '--rounds', '2', scenario='files')
st, ws = last_run('code-'); fb = (ws / 'messages' / 'r01-feedback.md').read_text('utf-8')
check('真的那一份不符合約定：抓得到；想改小測試會被還原', '約定 stack.tower（真的）' in fb and '要發出 changed(3)' in fb and 'part_stack_tower.gd' in fb and branch_file(PT, st['branch']) == PART_T.strip(), fb[:2000])
check('改好就通過，替身也一起再驗一次', st['state'] == 'approved' and all((ws / 'shots' / 'r02' / f).exists() or list(ws.rglob(f)) for f in ('part_stack_tower.log', 'part_stack_tower-foe.log')), (st['state'], out[-2000:]))
played(); orch('playtest', 'good')
check('收下之後：敵人的試玩場用真的塔', O.parts_ready() == [KEY] and O.play_stand_ins('foe') == [], (O.parts_ready(), O.play_stand_ins('foe')))
n = [0, 0, 0]
for i in range(3):
    put({**STACK_P, 'gives': [{**GIVE, 'text': GIVE['text'] + '。' * (i + 1)}]}, 'stack'); n[i] = orch('plan', 'confirm', '--plan', 'stack')[1]
check('同一項約定改第 3 次：建議合成一個計畫', '合成一個計畫' in n[2] and '合成一個計畫' not in n[1], n)
finish()
