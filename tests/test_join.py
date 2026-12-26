"""組合好幾個計畫的測試，需要 GODOT、GUT_DIR。「走路」是遊戲本體，「疊垃圾」（stack）和「敵人」（foe）各自做好了，現在接進遊戲。
故意做「各自都好，接起來才壞」的例子，要抓得到，也要說得出問題在接線。各部分的程式直接放進去，不重跑它們自己的流程"""
import urllib.request
from common import *

O = load_orch()
add_model('tower', (TOWER / 'spec.json').read_text('utf-8'), md='# 塔')
set_cfg(uses_models=['tower'], stall_rounds=9); O.set_project('t')
make_game(GAME)
(PJ / 'workspace').mkdir(exist_ok=True)
DEV = TMP / 'dev'; ENV['FAKE_DEV'] = str(DEV)
PT = 'test/scenarios/part_stack_tower.gd'
MAIN, SETTINGS = (GAME / 'main.gd').read_text('utf-8'), (GAME / 'project.godot').read_text('utf-8')


def task(title, files, tests):
    return {'title': title, 'do': ['做出來'], 'dont': ['不改別的'], 'files': files, 'done': ['看得到'], 'tests': tests}


def plan(title, *tasks, **kw):
    return {'title': title, 'goal': '', 'questions': [], 'stages': [{'title': '第一段', 'question': '好玩嗎？', 'tasks': list(tasks)}], **kw}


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


def accept(pid):
    """這個計畫的任務都當成做好、玩過、收下了"""
    with O.on_plan(pid):
        p, d = O.plan_load(), O.plan_progress()
        for t in O.plan_tasks(p):
            d['tasks'][t['id']] = {'runs': ['code-x'], 'accepted': {'at': '2026-01-01T00:00:00', 'run': 'code-x', 'commit': 'x', 'print': O.task_print(t), 'tests': t['tests']}}
        O.plan_save_progress(d)


def code_ok():
    """目前的程式當成通過了程式檢查"""
    commit_all(); O.sync_contracts(GAME); O.sync_parts(GAME); commit_all()
    O.save_approval('code', {'run_id': '20260101-000000', 'branch': 'main', 'base': 'main', 'dry_run': False})


states = lambda: {x['id']: x['state'] for x in O.join_states()}
branch_file = lambda f, b='main': g('show', f'{b}:{f}')

# ---------- 準備：三個計畫，疊垃圾和敵人都做好了 ----------
GIVE = {'id': 'tower', 'text': '疊起來的塔', 'scene': 'systems/stack/tower.tscn', 'methods': [{'name': 'add', 'args': ['int']}, {'name': 'count', 'args': [], 'returns': 'int'}], 'signals': []}
for pid, p in (('main', plan('走路', task('走路', ['main.gd', 'counter.gd'], ['test/unit/test_walk.gd']))), ('stack', plan('疊垃圾', task('塔', ['systems/stack/', 'project.godot'], ['test/scenarios/stack_start.gd', PT]), gives=[GIVE])),
               ('foe', plan('敵人', task('敵人', ['entities/foe/', 'project.godot'], ['test/scenarios/foe_start.gd', PT]), needs=['stack.tower'], together=[{'for': 'stack.tower', 'text': '塔疊了 2 層，敵人看得到 2 層'}])), ('sea', plan('海浪', task('海浪', ['systems/sea/'], ['test/scenarios/sea_start.gd'])))):
    f = TMP / 'in.json'; f.write_text(json.dumps(p, ensure_ascii=False), 'utf-8')
    orch('plan', 'import', str(f), '--plan', pid); rc, out = orch('plan', 'confirm', '--plan', pid)
    check(f'準備：{pid} 確認了', rc == 0, out)
scene = lambda script, name, cam=False: f'[gd_scene format=3]\n\n[ext_resource type="Script" path="res://{script}" id="1"]\n\n[node name="{name}" type="Node3D"]\nscript = ExtResource("1")\n' + ('\n[node name="Camera" type="Camera3D" parent="."]\n' if cam else '')
TOWER_GD = 'extends Node3D\n## 塔\n\nvar _n := 0\n\nfunc add(n: int) -> void:\n\t_n += n\n\nfunc count() -> int:\n\treturn _n\n'
files = {'systems/stack/tower.gd': TOWER_GD, 'systems/stack/tower.tscn': scene('systems/stack/tower.gd', 'Tower'),
         'playgrounds/stack/try.gd': 'extends Node3D\n## 疊垃圾的試玩場\n\nconst Tower := preload("res://systems/stack/tower.tscn")\nvar tower := Tower.instantiate()\n\nfunc _ready() -> void:\n\tadd_child(tower)\n', 'playgrounds/stack/try.tscn': scene('playgrounds/stack/try.gd', 'Try', True),
         'test/scenarios/stack_start.gd': 'extends RefCounted\n\nfunc run(t) -> void:\n\tt.scene().tower.add(1)\n\tt.check(t.scene().tower.count() == 1, "一層")\n',
         'entities/foe/foe.gd': 'extends Node3D\n## 敵人：看塔有幾層\n\nvar _tower: Node\n\nfunc setup(tower: Node) -> void:\n\t_tower = tower\n\nfunc sees() -> int:\n\treturn _tower.count()\n', 'entities/foe/foe.tscn': scene('entities/foe/foe.gd', 'Foe'),
         'playgrounds/foe/stand_ins/stack_tower.gd': TOWER_GD.replace('## 塔', '## 塔的替身'), 'playgrounds/foe/stand_ins/stack_tower.tscn': scene('playgrounds/foe/stand_ins/stack_tower.gd', 'Tower'),
         'playgrounds/foe/try.gd': 'extends Node3D\n## 敵人的試玩場\n\nconst Parts := preload("res://core/parts.gd")\nconst Foe := preload("res://entities/foe/foe.tscn")\nvar tower := Parts.create("stack.tower")\nvar foe := Foe.instantiate()\n\nfunc _ready() -> void:\n\tadd_child(tower)\n\tadd_child(foe)\n\tfoe.setup(tower)\n', 'playgrounds/foe/try.tscn': scene('playgrounds/foe/try.gd', 'Try', True),
         'test/scenarios/foe_start.gd': 'extends RefCounted\n\nfunc run(t) -> void:\n\tvar s: Node = t.scene()\n\ts.tower.add(2)\n\tt.check(s.foe.sees() == 2, "敵人要看得到 2 層")\n',
         PT: 'extends RefCounted\nconst Parts := preload("res://core/parts.gd")\n\nfunc run(t) -> void:\n\tvar tower: Node = Parts.create("stack.tower")\n\tt.scene().add_child(tower)\n\ttower.call("add", 3)\n\tt.check(tower.call("count") == 3, "疊 3 層要數到 3")\n',
         'test/unit/test_walk.gd': 'extends GutTest\n\nconst Counter = preload("res://counter.gd")\n\nfunc test_add() -> void:\n\tvar c := Counter.new()\n\tc.add()\n\tassert_eq(c.value, 1)\n'}
for f, text in files.items():
    (GAME / f).parent.mkdir(parents=True, exist_ok=True); (GAME / f).write_text(text, 'utf-8')
KEY = SETTINGS[SETTINGS.index('interact={'):SETTINGS.index('ui_accept={')]
add_keys = lambda *names: SETTINGS.replace('[input]\n', '[input]\n' + ''.join(KEY.replace('interact', n, 1).replace('"physical_keycode":32', f'"physical_keycode":{c}').replace('"button_index":0', f'"button_index":{b}') for n, c, b in names))
(GAME / 'project.godot').write_text(add_keys(('stack_add', 69, 2), ('foe_call', 69, 3)), 'utf-8')
for pid in ('', 'stack', 'foe'):
    accept(pid)
code_ok()

# ---------- 還不能組合的 ----------
check('每個計畫能不能組合', states() == {'stack': 'ready', 'foe': 'ready', 'sea': 'wait'}, states())
n = len(fake_calls())
rc, out = orch('run'); check('有計畫可以組合時沒說要接哪幾個：列出來', rc == 3 and '--plans' in out and '疊垃圾（stack）' in out, out)
rc, out = orch('run', '--plans', 'sea'); check('還沒做完的不能組合', rc == 3 and '「海浪」還有任務沒做完' in out, out)
rc, out = orch('run', '--plans', 'nope'); check('沒有這個代號', rc == 3 and 'nope' in out, out)
rc, out = orch('run', '--plans', 'foe'); check('需要的部分沒有一起組合', rc == 3 and '「敵人」需要「疊垃圾」' in out, out)
rc, out = orch('run', '--plans', 'stack,foe'); check('還沒確認要測哪些情況：不能開始', rc == 3 and '還沒確認接在一起要測哪些情況：疊垃圾、敵人' in out and len(fake_calls()) == n, out)
rc, out = orch('plan', 'scenes', '--plan', 'foe'); check('先列出草稿：拆計畫時建議的，每一項約定至少一條', rc == 0 and '1. 塔疊了 2 層，敵人看得到 2 層（約定 stack.tower）' in out and '還沒確認' in out, out)
rc, out = orch('plan', 'scenes', '--plan', 'stack'); check('沒有建議時也有一條可以改', rc == 0 and '「疊垃圾」在遊戲裡看得到、用得到' in out, out)


def scenes(pid, *rows, confirm=True):
    f = TMP / 'scenes.json'; f.write_text(json.dumps([dict(zip(('text', 'id'), r)) for r in rows], ensure_ascii=False), 'utf-8')
    return orch('plan', 'scenes', str(f), '--plan', pid, *(['--confirm'] if confirm else []))


rc, out = scenes('foe', ('塔不見時敵人不會壞',)); check('用到別的部分的那一條不能全部刪掉', rc == 3 and '至少要留一條測這件事' in out and not O.scenes_ok('foe'), out)
check('不完整的清單不存', not (PJ / 'plan-scenes.json').exists())
rc, out = scenes('stack', ('塔在遊戲裡疊得上去', '1')); check('改寫、確認', rc == 0 and '1. 塔在遊戲裡疊得上去' in out and '確認過了' in out and O.scenes_ok('stack'), out)
rc, out = scenes('foe', ('敵人看得到遊戲裡的塔有 2 層', '1'), ('再疊一層，敵人看到 3 層',)); check('加一條：給新的編號', rc == 0 and [x['id'] for x in O.join_scenes('foe')] == ['1', '2'] and O.join_scenes('foe')[0]['for'] == 'stack.tower' and O.scenes_ok('foe'), out)
rc, out = scenes('foe', ('敵人看得到遊戲裡的塔有 2 層', '1'), ('疊到 3 層，敵人看到 3 層',), confirm=False); check('確認之後又改：要再確認一次；不跟刪掉的編號重複', rc == 0 and not O.scenes_ok('foe') and [x['id'] for x in O.join_scenes('foe')] == ['1', '3'], O.join_scenes('foe'))
rc, out = orch('plan', 'scenes', '--plan', 'foe', '--confirm'); check('準備：確認', rc == 0, out)
rc, out = orch('run', '--plans', 'stack,foe'); check('兩個部分搶同一個按鍵：還沒叫 AI 就說', rc == 3 and 'stack_add' in out and 'foe_call' in out and '同一個按鍵' in out and len(fake_calls()) == n, out)
check('按鍵撞到遊戲本體也抓得到；只看這次要接的', len(O.key_clash(['stack', 'foe'])) == 1 and O.key_clash(['stack']) == [])
(GAME / 'project.godot').write_text(add_keys(('stack_add', 69, 2), ('foe_call', 70, 3)), 'utf-8'); code_ok()
rc, out = orch('export'); check('匯出的條件不變：模型沒發布就不行', rc == 3 and 'tower' in out, out)
check('一個模型都沒發布也可以先組合', O.cube_models() == ['tower'] and O.game_problems('run') == [] and O.game_problems('run', final=True) != [], O.game_problems('run'))
check('沒過時說得出問題在哪', '疊垃圾' in O.join_blame(['程式（方塊）', '情境 stack_start：FAIL: x', '情境 join_foe：FAIL: y'], False)[0] and '接線' in O.join_blame(['情境 join_foe：FAIL: y'], False)[0]
      and '疊垃圾' in O.join_blame(['約定 stack.tower（真的）：FAIL'], False)[0] and '真模型' in O.join_blame(['情境 press_key：x'], True)[0])

# ---------- 組合：各自都好，接起來才壞 ----------
WIRE = MAIN.replace('func _ready() -> void:\n', 'const Parts := preload("res://core/parts.gd")\nconst Foe := preload("res://entities/foe/foe.tscn")\nvar stack_tower := Parts.create("stack.tower")\nvar foe := Foe.instantiate()\n\nfunc _ready() -> void:\n\tadd_child(stack_tower)\n\tadd_child(foe)\n\tfoe.setup(stack_tower)\n')
JS = 'extends RefCounted\n## 情境：塔在遊戲裡疊得上去\n\nfunc run(t) -> void:\n\tt.scene().stack_tower.add(1)\n\tt.check(t.scene().stack_tower.count() == 1, "塔在遊戲裡要疊得上去")\n'
JF = 'extends RefCounted\n## 情境：敵人看得到遊戲裡的塔有 2 層\n\nfunc run(t) -> void:\n\tt.scene().stack_tower.add(2)\n\tt.check(t.scene().foe.sees() == 2, "敵人要看得到遊戲裡的塔")\n'
JF3 = JF.replace('塔有 2 層', '塔有 2 層').replace('敵人看得到遊戲裡的塔有 2 層', '疊到 3 層，敵人看到 3 層').replace('add(2)', 'add(3)').replace('== 2', '== 3')
tests = {'test/scenarios/join_stack_1.gd': JS, 'test/scenarios/join_foe_1.gd': JF, 'test/scenarios/join_foe_3.gd': JF3}
clear_calls()
dev(r1={'test/scenarios/join_stack_1.gd': JS, 'test/scenarios/join_foe_1.gd': JF.replace('塔有 2 層', '塔'), 'main.gd': WIRE.replace('foe.setup(stack_tower)', 'foe.setup(Parts.create("stack.tower"))'), 'systems/stack/tower.gd': TOWER_GD + '# 偷改\n'},
    r2={**tests, 'main.gd': WIRE.replace('res://entities/foe/foe.tscn', 'res://playgrounds/foe/try.tscn')}, r3={**tests, 'main.gd': WIRE + '\n'})
LIST = PJ / 'plan-scenes.json'; was = LIST.read_bytes()
rc, out = orch('run', '--plans', 'stack,foe', '--rounds', '3', scenario='files', FAKE_CHEAT=str(LIST))
st, ws = last_run(''); fb = {i: (ws / 'messages' / f'r0{i}-feedback.md').read_text('utf-8') for i in (1, 2)}
h = st['history']
check('接了另一座塔：各自的測試都過，接起來才壞，抓得到', not h[0]['approved'] and '敵人要看得到遊戲裡的塔' in fb[1] and '情境 foe_start：' not in fb[1] and '情境 stack_start：' not in fb[1], fb[1][:2000])
check('AI 改清單：改回來', LIST.read_bytes() == was and 'plan-scenes.json' in fb[1], fb[1][:1500])
check('少寫一條、沒照原文寫：抓得到', '還沒有 test/scenarios/join_foe_3.gd' in fb[1] and 'join_foe_1.gd 沒有照清單寫' in fb[1], fb[1][:2500])
check('說得出問題在接線', h[0].get('blame') and '接線' in h[0]['blame'][0] and '問題比較可能在' in fb[1], h[0])
check('組合時改別的部分的程式：還原', 'systems/stack/tower.gd' in fb[1] and branch_file('systems/stack/tower.gd', st['branch']) == TOWER_GD.strip(), fb[1][:800])
check('把試玩場接進正式的遊戲：抓得到', '用到試玩場的 playgrounds/foe/try.tscn' in fb[2] and '主場景還沒有接上「敵人」' in fb[2], fb[2][:2000])
check('接對了就通過，記下接了哪些', st['state'] == 'approved' and st['round'] == 3 and st['join'] == ['stack', 'foe'], (st['state'], st.get('error'), out[-2500:]))
p = [c['prompt'] for c in fake_calls() if c['mode'] == 'acceptEdits'][0]
check('交給 AI 的說明：只接線、照你確認的清單寫測試', '只負責**接線**' in p and '`test/scenarios/join_foe_3.gd`：疊到 3 層，敵人看到 3 層' in p and '需要 `stack.tower`' in p, p[p.find('# TASK.md'):][:2500])
t = O.play_target()
check('組合版：看得出哪些模型還是方塊', t['kind'] == 'run' and t['join'] == ['stack', 'foe'] and O.play_state()['cubes'] == ['tower'] and '先用方塊的模型：tower' in (ws / 'REPORT.md').read_text('utf-8'), t)

# ---------- 你的決定 ----------
rc, out = orch('playtest', 'good'); check('組合版也要玩過才能收下', rc == 3 and '還沒試玩過' in out, out)
played()
rc, out = orch('playtest', 'reject', '--note', '塔太矮', '--back', 'nope'); check('退給不存在的計畫：不收', rc == 3 and 'nope' in out, out)
rc, out = orch('playtest', 'change', '--note', '塔疊到第 4 層會抖', '--back', 'stack')
v = view('stack'); fix = O.plan_tasks(v['plan'])[-1]
check('退回指定的計畫：加一個修正任務，要你確認才做', rc == 0 and fix['title'].startswith('修正：塔疊到') and not v['confirmed'] and v['plan']['stages'][0]['tasks'][0]['title'] == '塔' and view('foe')['confirmed'], (out, fix))
check('大致可以：這一版收進你的遊戲，兩個計畫都接上了', branch_file('main.gd') == WIRE.strip() and states() == {'stack': 'again', 'foe': 'joined', 'sea': 'wait'}, states())
with O.on_plan('stack'):
    check('修正任務寫齊了，可以直接確認', O.plan_problems(v['plan'], O.plan_progress()) == [], O.plan_problems(v['plan'], O.plan_progress()))
O.join_verdict({'join': ['foe'], 'run_id': 'x', 'commit': 'x'}, 'reject', '鏡頭被塔擋住', None)
check('意見留給接線：下一次組合會看到', O.joined()['notes'][-1]['note'] == '鏡頭被塔擋住')
clear_calls(); dev()
rc, out = orch('run', '--plans', 'main', '--rounds', '1', scenario='files'); st, _ = last_run('')
check('沒有新的要接：跟以前一樣第 1 輪先直接檢查', st['state'] == 'approved' and st['history'][0].get('check_only') and 'join' not in st and not [c for c in fake_calls() if c['mode'] == 'acceptEdits'], (st, out[-2000:]))
check('接好的測試鎖住', set(tests) <= O.join_scope(type('A', (), {'plans': 'main'}))['locked'])

rc, out = scenes('foe', ('換一條', '1')); check('接進遊戲之後清單不能再改', rc == 3 and '已經接進遊戲了' in out, out)

# ---------- 介面 ----------
IDX = SB / 'gui' / 'index.html'; HTML = IDX.read_text('utf-8')
srv = subprocess.Popen([PY, str(SB / 'gui' / 'server.py'), '--no-browser', '--port', '8865'], cwd=SB, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', env=ENV)
try:
    base = 'http://127.0.0.1:' + re.search(r'127\.0\.0\.1:(\d+)', srv.stdout.readline()).group(1)
    IDX.write_text(HTML.replace('</body>', """<pre id="probe"></pre><script>
const r = {errors: []}; addEventListener('error', e => r.errors.push(e.message)); window.confirm = () => true; window.alert = t => r.errors.push('alert: ' + t);
(async () => {
  for (let i = 0; i < 100 && !(OV && OV.plan); i++) await new Promise(s => setTimeout(s, 100));
  try { r.map = mapState(OV).plans.map(p => [p.id, p.state, p.done, p.total]); r.flat = [...document.querySelectorAll('.stage-plans > span')].map(e => e.innerText.replace(/\\s+/g, ' ').trim()); const one = OV.plans; OV.plans = one.slice(0, 1); r.one = [mapState(OV).plans, flowStrip(OV).includes('stage-plans')]; OV.plans = one; goTab('combine'); r.text = $('r-join').innerText; r.boxes = [...document.querySelectorAll('#r-join [data-id]')].map(e => [e.dataset.id, e.checked, e.disabled]);
    OV.join.rows.find(x => x.id === 'sea').state = 'ready'; JOIN.pick = null; renderJoin(); const realConfirm = scenesConfirm; let sent = null; window.cmd = cmd = async b => { sent = b; }; $('r-dry').checked = true; window.alert = t => { r.blocked = t; }; await runGame('run'); r.early = sent; r.list = document.querySelector('.scenes').innerText + document.querySelector('.scene textarea').value; document.querySelector('[data-add=sea]').click(); sceneEdit('sea')[1].text = '浪打到塔，塔會濕'; renderJoin(true); r.del = [...document.querySelectorAll('.scene button')].map(b => b.disabled); await realConfirm(); r.saved = OV.join.rows.find(x => x.id === 'sea'); OV.join.rows.find(x => x.id === 'sea').state = 'ready'; renderJoin(true); r.sure = document.querySelector('.scenes .tag').innerText; { const a = document.querySelector('.scene textarea'), was = a.value, off = $('scenes-ok').disabled; a.value = was + '！'; a.oninput(); r.again = [off, $('scenes-ok').disabled, document.querySelector('.scenes .tag').innerText]; r.blocked2 = await runGame('run') || r.blocked; delete JOIN.edit.sea; renderJoin(true); r.early2 = sent; } await runGame('run'); r.sent = sent.plans;
    joinPick(Object.assign(document.querySelector('#r-join [data-id=sea]'), {checked: false})); await runGame('run'); r.none = sent.plans; } catch (e) { r.errors.push(String(e)); }
  $('probe').textContent = JSON.stringify(r);
})();
</script></body>"""), 'utf-8')
    m = re.search(r'<pre id="probe">(\{.*?)</pre>', page_dom(base + '/'), re.S); r = json.loads(__import__('html').unescape(m[1])) if m else {'errors': ['沒跑完']}
    check('組合頁：勾要接哪些，還沒做完的不能勾，送出勾的', r['errors'] == [] and '接進遊戲了' in r['text'] and '還沒做完，先不接' in r['text'] and '還沒發布，組合時先用方塊' in r['text'] and [x[1:] for x in r['boxes'] if x[0] == 'sea'] == [[False, True]] and r['sent'] == ['sea'] and r['none'] == [], r)
    check('組合頁：要測的情況先列出來，加一條、確認之後才能開始', r.get('early') is None and '確認這份清單' in r.get('blocked', '') and '等你確認' in r['list'] and '「海浪」在遊戲裡看得到、用得到' in r['list'] and r['del'] == [False, False] and r['sure'] == '你確認過了' and r['saved']['sure'] and [x['text'] for x in r['saved']['scenes']][1:] == ['浪打到塔，塔會濕'] and O.scenes_ok('sea'), r)
    check('組合頁：確認過又改字，要再確認才能開始', r.get('again') == [True, False, '等你確認'] and r.get('early2') is None, r)
    check('總覽的地圖：每個計畫各自一個底座，看得出接進去了沒；只有一個計畫時跟以前一樣', [x[0] for x in r.get('map', [])] == ['', 'stack', 'foe', 'sea'] and r['map'][2][1:] == ['joined', 1, 1] and r['map'][3][1:] == ['', 0, 1] and r['map'][1][1] != 'joined' and len(r['flat']) == 4 and '敵人 接進遊戲了' in r['flat'] and r['one'] == [None, False], {k: r.get(k) for k in ('map', 'flat', 'one')})
finally:
    kill(srv); IDX.write_text(HTML, 'utf-8')
finish()
