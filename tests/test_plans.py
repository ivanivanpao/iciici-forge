"""好幾個開發計畫的測試，需要 GODOT、GUT_DIR。遊戲分成「遊戲本體」和「疊垃圾」（代號 stack）：各自做、各自試玩。
只有一個計畫的情況在 test_plan.py，那邊的預期都沒有變。假的開發者照這裡準備好的檔案改遊戲，不用 AI"""
import urllib.error, urllib.request
from common import *

O = load_orch()
add_model('tower', (TOWER / 'spec.json').read_text('utf-8'), md='# 塔')
set_cfg(uses_models=['tower'])
make_game(GAME)
(PJ / 'workspace').mkdir(exist_ok=True)
FB = TMP / 'fb'; FB.mkdir(); ENV['FAKE_FB'] = str(FB)
DEV = TMP / 'dev'; ENV['FAKE_DEV'] = str(DEV)
BODY_PLAN, STACK = PJ / 'plan.json', PJ / 'plans' / 'stack.json'
UNIT = 'extends GutTest\n\nconst Counter = preload("res://counter.gd")\n\nfunc test_{name}() -> void:\n\tvar c := Counter.new()\n\t{body}\n'
COUNTER, SETTINGS, TEXTS = ((GAME / f).read_text('utf-8') for f in ('counter.gd', 'project.godot', 'texts/texts.csv'))
DOUBLE = UNIT.format(name='double', body='c.add()\n\tassert_eq(c.double(), 2)')


def task(title='加一個兩倍', **kw):
    return {'title': title, 'do': ['計數器多一個 double()'], 'dont': ['不改按鍵'], 'files': ['counter.gd'], 'done': ['加一次之後，double() 是 2'], 'tests': ['test/unit/test_double.gd'], **kw}


def plan(*tasks, title='走路', **kw):
    return {'title': title, 'goal': '會算兩倍', 'questions': [], 'stages': [{'title': '第一段', 'question': '好用嗎？', 'tasks': list(tasks)}], **kw}


PILE = task('疊起來', do=['按鍵就往上疊一個'], files=['systems/stack/', 'project.godot', 'texts/texts.csv'], done=['按一次多一個'], tests=['test/scenarios/stack_start.gd'])
FALL = task('會掉下來', do=['太高就掉'], files=['systems/stack/'], done=['疊 4 個會掉 1 個'], tests=['test/scenarios/stack_fall.gd'])
stack_plan = lambda *t: plan(*(t or (PILE, FALL)), title='疊垃圾')


def give(p, name='in.json'):
    f = TMP / name; f.write_text(json.dumps(p, ensure_ascii=False), 'utf-8')
    return str(f)


def dev(**rounds):
    rm(DEV); DEV.mkdir()
    for k, files in rounds.items():
        for f, text in files.items():
            (DEV / k / f).parent.mkdir(parents=True, exist_ok=True); (DEV / k / f).write_text(text, 'utf-8')


def view(pid='', state=None):
    O.set_project('t')
    with O.on_plan(pid):
        v = O.plan_view()
    return [x['state'] for x in v['tasks'].values()] if state else v


def played():
    d = PJ / 'workspace' / f'playtest-20260101-{len(list((PJ / "workspace").glob("playtest-2*"))):06d}'; d.mkdir()
    (d / 'play.json').write_text(json.dumps({'id': O.play_target()['id'], 'started': '2026-01-01T00:00:00', 'ended': 'x', 'errors': []}), 'utf-8')


dev_prompts = lambda: [c['prompt'] for c in fake_calls() if c['mode'] == 'acceptEdits']
branch_file = lambda f, b='main': g('show', f'{b}:{f}')

# ---------- 「可以動哪些檔案」有沒有重疊 ----------
meet = {('systems/', 'systems/stack/pile.gd'): True, ('systems/crab/', 'systems/stack/'): False, ('systems/crab', 'systems/crabby/a.gd'): False, ('main.gd', 'Main.GD'): True, ('data/*.json', 'data/stack.json'): True,
        ('data/*.json', 'data/a/b.json'): False, ('data/**', 'data/a/b.json'): True, ('**/a.gd', 'x/y/a.gd'): True, ('**/a.gd', 'a.gd'): True, ('data/a*.json', 'data/*b.json'): True, ('data/a*.json', 'data/b*.json'): False,
        ('s?.gd', 'sa.gd'): True, ('s?.gd', 's/.gd'): False, ('systems/*', 'systems/stack/pile.gd'): False, ('systems/stack', 'systems/*/pile.gd'): True, ('a.gd', 'b.gd'): False}
check('兩條檔案寫法會不會指到同一個檔案：每一種都對，左右對調也一樣', all(O.paths_meet(a, b) is w and O.paths_meet(b, a) is w for (a, b), w in meet.items()), {k: O.paths_meet(*k) for k, w in meet.items() if O.paths_meet(*k) is not w or O.paths_meet(*k[::-1]) is not w})

# ---------- 加計畫 ----------
rc, out = orch('plan', 'import', give(stack_plan()), '--plan', 'stack')
check('還沒有遊戲本體：不能先加別的', rc == 3 and '第一個計畫' in out and not STACK.exists(), out)
rc, out = orch('plan', 'import', give(plan(task())))
orch('plan', 'confirm'); was = BODY_PLAN.read_bytes(), view()['print']
check('只有一個計畫：不用寫 --plan，檔案裡沒有多的欄位', rc == 0 and view()['on'] and set(json.loads(was[0])) == {'title', 'goal', 'questions', 'stages'}, out)
for why, pid in {'大寫': 'Stack', '底線': 'my_stack', '工具在用': 'join', '一個字': 's', '跑出資料夾': '../x'}.items():
    rc, out = orch('plan', 'import', give(stack_plan()), '--plan', pid)
    check('不收的代號：' + why, rc == 3 and '代號' in out and O.plan_ids() == [''], out)
rc, out = orch('plan', 'import', give(stack_plan()), '--plan', 'stack')
check('加第 2 個計畫：放在 plans/，不動第 1 個，不用重新確認', rc == 0 and STACK.is_file() and (BODY_PLAN.read_bytes(), view()['print']) == was and view()['confirmed'] and not view('stack')['confirmed'], out)
rc, out = orch('plan', 'confirm')
check('有好幾個計畫時沒說是哪一個：不猜，列出來', rc == 3 and '--plan' in out and '疊垃圾' in out and 'main' in out, out)
rc, out = orch('plan', 'confirm', '--plan', 'nope')
check('沒有這個代號：說現在有哪些', rc == 3 and 'nope' in out and 'stack' in out, out)

# ---------- 確認時的檢查 ----------
def bad(pid, *t):
    with O.on_plan(pid):
        return '；'.join(x for _, x in O.plan_problems(O.plan_clean(plan(*t)), {'tasks': {}, 'plan': None}))
O.set_project('t')
check('寫齊的沒有問題', bad('stack', PILE, FALL) == '' and bad('', task()) == '', (bad('stack', PILE, FALL), bad('', task())))
check('不能確認：列了別的計畫的檔案，說是誰的', '「走路」那個計畫負責' in bad('stack', {**PILE, 'files': ['counter.gd']}) and '「疊垃圾」那個計畫負責' in bad('', task(files=['systems/'])))
check('不能確認：列了別的計畫的測試、試玩場', '走路' in bad('stack', {**PILE, 'tests': [*PILE['tests'], 'test/unit/test_double.gd']}) and '疊垃圾' in bad('', task(files=['playgrounds/stack/x.gd'])))
check('不能確認：本體以外的計畫列了主場景', '主場景' in bad('stack', {**PILE, 'files': ['main.gd']}) and '主場景' in bad('stack', {**PILE, 'files': ['*.tscn']}) and bad('', task(files=['main.gd', 'main.tscn'])) == '')
check('不能確認：情境測試的檔名看不出是哪個部分的', 'stack_ 開頭' in bad('stack', {**PILE, 'tests': ['test/scenarios/pile.gd']}) and '不能用 stack_ 開頭' in bad('', task(tests=['test/scenarios/stack_x.gd'])))
check('不能確認：第一個任務沒有在試玩場操作的測試', '試玩場' in bad('stack', {**PILE, 'tests': ['test/unit/test_pile.gd']}))
check('共用的按鍵設定和文字表，兩邊都可以列', bad('', task(files=['counter.gd', 'project.godot', 'texts/texts.csv'])) == '')

# ---------- 共用的檔案：只能加自己的 ----------
KEY = SETTINGS[SETTINGS.index('interact={'):SETTINGS.index('ui_accept={')]
add_key = lambda name, s=SETTINGS: s.replace('[input]\n', '[input]\n' + KEY.replace('interact', name, 1))
row = lambda key, t=TEXTS: t.rstrip('\n') + '\n' + key + ',字,,Word,,\n'
def shared(pid, settings=SETTINGS, texts=TEXTS):
    return O.shared_problems(dict(zip(O.PLAN_SHARED, (SETTINGS, TEXTS))), dict(zip(O.PLAN_SHARED, (settings, texts))), pid, ['stack', 'foe'])
check('設定檔讀得懂寫了好幾行的動作', {k[1] for k in O.setting_rows(SETTINGS) if k[0] == 'input'} == {'interact', 'ui_accept', 'ui_cancel'} and O.setting_rows(SETTINGS)[('application', 'run/main_scene')].strip() == 'run/main_scene="res://main.tscn"')
check('共用的檔案：加自己的可以，沒動也可以', not shared('stack') and not shared('stack', add_key('stack_add'), row('STACK_COUNT')) and not shared('', add_key('jump'), row('HUD_X')))
check('共用的檔案：改到別人的都抓得到', all(shared('stack', **x) for x in ({'settings': add_key('jump')}, {'settings': add_key('foe_hit')}, {'settings': SETTINGS.replace('"physical_keycode":32', '"physical_keycode":33', 1)}, {'settings': SETTINGS.replace(KEY, '')},
      {'settings': SETTINGS.replace('main.tscn', 'x.tscn')}, {'settings': SETTINGS + '\n[physics]\ncommon/x=1\n'}, {'texts': row('HUD_X')}, {'texts': row('FOE_X')}, {'texts': '\n'.join(TEXTS.splitlines()[:-1]) + '\n'})) and shared('', add_key('stack_add')) and shared('', texts=row('STACK_X')))

# ---------- 疊垃圾：第 1 個任務 ----------
rc, out = orch('plan', 'confirm', '--plan', 'stack')
check('確認第 2 個計畫', rc == 0 and view('stack')['on'] and view('stack', 1) == ['todo', 'todo'], out)
rc, out = orch('code', scenario='files')
check('「寫程式」也要說是哪一個計畫', rc == 3 and '--plan' in out and not fake_calls(), out)
PILE_GD = 'extends Node\n## 疊起來的東西\n\nvar count := 0\n\nfunc add() -> void:\n\tcount += 1\n'
TRY_GD = 'extends Node3D\n## 疊垃圾的試玩場\n\nconst Pile := preload("res://systems/stack/pile.gd")\nvar pile := Pile.new()\n\nfunc _ready() -> void:\n\tadd_child(pile)\n\nfunc _physics_process(_d: float) -> void:\n\tif Input.is_action_just_pressed("stack_add"):\n\t\tpile.add()\n'
TRY_TSCN = '[gd_scene format=3]\n\n[ext_resource type="Script" path="res://playgrounds/stack/try.gd" id="1"]\n\n[node name="Try" type="Node3D"]\nscript = ExtResource("1")\n\n[node name="Camera" type="Camera3D" parent="."]\n'
START = 'extends RefCounted\n\nfunc run(t) -> void:\n\tt.check(t.scene().name == "Try", "開的不是試玩場")\n\tInput.action_press("stack_add")\n\tawait t.frames(5)\n\tInput.action_release("stack_add")\n\tt.check(t.scene().pile.count == 1, "按一次要多一個")\n'
work = {'systems/stack/pile.gd': PILE_GD, 'project.godot': add_key('stack_add'), 'texts/texts.csv': row('STACK_COUNT'), 'test/scenarios/stack_start.gd': START}
main_gd = (GAME / 'main.gd').read_text('utf-8')
clear_calls()
dev(r1={**work, 'counter.gd': COUNTER + '# 偷改\n', 'main.gd': main_gd + '# 偷改\n', 'project.godot': add_key('stack_add').replace('main.tscn', 'x.tscn')}, r2={**work, 'playgrounds/stack/try.gd': TRY_GD, 'playgrounds/stack/try.tscn': TRY_TSCN})
rc, out = orch('plan', 'next', '--plan', 'stack', '--rounds', '3', scenario='files')
st, ws = last_run('code-'); fb = (ws / 'messages' / 'r01-feedback.md').read_text('utf-8')
check('改到別的計畫的檔案、主場景：還原，算沒過', not st['history'][0]['approved'] and 'counter.gd' in fb and 'main.gd' in fb and branch_file('counter.gd', st['branch']) == COUNTER.strip() and branch_file('main.gd', st['branch']) == main_gd.strip(), fb[:1500])
check('沒做試玩場、改了別人的設定：都說清楚', st['history'][0]['gates'].get('試玩場') is False and st['history'][0]['gates'].get('共用的檔案') is False and 'playgrounds/stack/try.tscn' in fb and 'run/main_scene' in fb, fb[:2500])
check('補好就通過：情境測試是在試玩場裡跑的', st['state'] == 'approved' and st['task'].get('plan') == 'stack' and st['history'][-1]['gates'].get('共用的檔案') is True, (st, out[-2500:]))
p = dev_prompts()[0]
rules = json.loads(next(c['rules'] for c in fake_calls() if c['rules']))
check('交給 AI 的說明：只做這個部分、試玩場在哪、哪些是別人的', all(x in p for x in ('計畫「疊垃圾」，代號 stack', 'playgrounds/stack/try.tscn', '「走路」：counter.gd', '`stack_` 開頭', '`STACK_` 開頭', '這個任務要做出來')) and 'playgrounds/stack/' in rules['scope'], (p.split('# prompt.md')[0][-3000:], rules['scope']))
shot = [c for c in fake_calls() if c['tools'] == 'Read']
check('視覺審查者也看得到試玩場的截圖', shot and any('try-stack_start' in f for f in shot[-1]['files']) and '還沒接進遊戲' in shot[-1]['shots_md'], shot and shot[-1]['files'])

# ---------- 一次只有一版等你試玩 ----------
check('通過了：等你試玩的是「疊垃圾」，本體還是還沒做', view('stack', 1) == ['ready', 'todo'] and view('', 1) == ['todo'] and O.plan_of(O.play_target()) == 'stack')
n = len(fake_calls())
rc, out = orch('plan', 'next', '--plan', 'main', scenario='files')
check('另一個計畫要等你先決定，不叫 AI', rc == 3 and '「疊垃圾」的任務「疊起來」等你試玩' in out and len(fake_calls()) == n, out)
rc, out = orch('run')
check('也不能先去組合', rc == 3 and '等你試玩' in out, out)
seen = []
real_sh, O.sh = O.sh, lambda cmd, *a, **kw: (seen.append([str(x) for x in cmd]), (0, ''))[1] if '--path' in map(str, cmd) else real_sh(cmd, *a, **kw)
t_ = O.own_temp('flow-game-'); O.play_window(O.play_target(), t_); O.drop_temp(t_); O.sh = real_sh
check('試玩：打開的是這個部分的試玩場', seen[-1][-3] == 'res://playgrounds/stack/try.tscn' and seen[-1][-2] == '--', seen[-1])
check('試玩本體：照舊打開主場景', not O.plan_try(''))
rc, out = orch('playtest', 'good')
check('玩過、收下：記在疊垃圾，本體的進度不變', rc == 0 and view('stack', 1) == ['accepted', 'todo'] and view('', 1) == ['todo'] and '會掉下來' in out and branch_file('systems/stack/pile.gd') == PILE_GD.strip(), out)
check('進度各記各的', set(json.loads((PJ / 'workspace' / 'plan-progress-stack.json').read_text('utf-8'))['tasks']) == {'t1'} and not json.loads((PJ / 'workspace' / 'plan-progress.json').read_text('utf-8'))['tasks'])

# ---------- 本體的任務：別的計畫完成的測試也要過、也鎖住 ----------
clear_calls()
body = {'counter.gd': COUNTER + '\nfunc double() -> int:\n\treturn value * 2\n', 'test/unit/test_double.gd': DOUBLE}
dev(r1={**body, 'systems/stack/pile.gd': PILE_GD.replace('+= 1', '+= 2'), 'test/scenarios/stack_start.gd': START.replace('== 1', '>= 0')}, r2={})
rc, out = orch('plan', 'next', '--plan', 'main', '--rounds', '2', scenario='files')
st, ws = last_run('code-'); fb = (ws / 'messages' / 'r01-feedback.md').read_text('utf-8')
check('本體的任務改到疊垃圾的程式和測試：還原', 'systems/stack/pile.gd' in fb and 'stack_start.gd' in fb and branch_file('systems/stack/pile.gd', st['branch']) == PILE_GD.strip() and st['state'] == 'approved', (fb[:1200], out[-1500:]))
check('本體的說明：別的計畫的檔案列出來，不提試玩場', '「疊垃圾」：playgrounds/stack/' in dev_prompts()[0] and '單獨做、單獨試玩' not in dev_prompts()[0])
check('本體的紀錄格式跟以前一樣', 'plan' not in st['task'], st['task'])
played(); rc, out = orch('playtest', 'good')
check('本體收下', rc == 0 and view('', 1) == ['accepted'] and view('stack', 1) == ['accepted', 'todo'], out)

# ---------- 退回、意見只跟著那個計畫 ----------
FALL_T = START.replace('stack_add")\n\tawait', 'stack_add")\n\tawait').replace('按一次要多一個', '要有一個')
dev(r1={'systems/stack/pile.gd': PILE_GD + '\nfunc fall() -> void:\n\tcount -= 1\n', 'test/scenarios/stack_fall.gd': FALL_T})
rc, out = orch('plan', 'next', '--plan', 'stack', scenario='files')
rc, out = orch('playtest', 'reject', '--note', '掉太快')
check('退回：只有疊垃圾的任務退回', rc == 0 and view('stack', 1) == ['accepted', 'redo'] and view('stack')['tasks']['t2']['said'] == '掉太快' and view('', 1) == ['accepted'], out)
rc, out = orch('plan')
check('plan：先列出每個計畫做到哪裡', rc == 0 and '走路（--plan main）' in out and '疊垃圾（--plan stack）' in out and '1／2 完成' in out, out)
rc, out = orch('plan', '--plan', 'stack')
check('plan --plan：看那一個的任務', rc == 0 and '▶ 2. 會掉下來' in out, out)
rc, out = orch('status')
check('status：每個計畫一行', '「走路」' in out and '「疊垃圾」' in out, out)

# ---------- 試玩意見整理成情境：要在試玩場裡跑 ----------
S = {'type': 'scenario', 'said': '掉太快', 'text': '至少 {n} 個', 'name': 'fall_slow', 'replaces': None, 'params': [{'name': 'n', 'value': 1, 'unit': '個'}], 'code': 'extends RefCounted\nfunc run(t) -> void:\n\tprint("量到：1")\n\tt.check(1 >= {{n}}, "x")\n'}
ask = lambda s, pid: O.parse_feedback('```json\n' + json.dumps({'items': [s]}, ensure_ascii=False) + '\n```', [], '', [], pid)[1]
check('整理意見：這個部分的情境名稱要用代號開頭', 'stack_ 開頭' in ask(S, 'stack') and ask({**S, 'name': 'stack_fall_slow'}, 'stack') == '' and ask(S, '') == '')

# ---------- 請 AI 拆第 3 個計畫、拿掉加錯的 ----------
reply = lambda d: (FB / f'{len(list(FB.glob("*.md")))}.md').write_text('好\n```json\n' + json.dumps(d, ensure_ascii=False) + '\n```', 'utf-8')
FOE = task('敵人走過來', files=['entities/foe/'], tests=['test/scenarios/foe_walk.gd'])
reply(plan({**FOE, 'files': ['main.gd', 'systems/stack/']}, title='敵人')); reply(plan(FOE, title='敵人')); clear_calls()
rc, out = orch('plan', 'draft', '--plan', 'foe', '--idea', '敵人會走過來')
c = [x['prompt'] for x in fake_calls()]
check('請 AI 拆新的計畫：知道別的計畫負責什麼；越界會退回去改', rc == 0 and len(c) == 2 and '### 疊垃圾（代號 stack）' in c[0] and '這次的任務不能列' in c[0] and '主場景' in c[1] and '「疊垃圾」那個計畫負責' in c[1] and view('foe')['plan']['title'] == '敵人', (out, c and c[-1][-1500:]))
check('最近一次請 AI 整理：只算自己這個計畫的', view('foe')['last']['state'] == 'draft' and view('')['last']['state'] != 'draft')
check('計畫照加進來的先後排', O.plan_ids() == ['', 'stack', 'foe'], O.plan_ids())
rc, out = orch('plan', 'drop', '--plan', 'stack')
check('有完成的任務：不能拿掉', rc == 3 and '不能拿掉' in out and STACK.exists(), out)
rc, out = orch('plan', 'drop', '--plan', 'main')
check('遊戲本體不能拿掉', rc == 3 and BODY_PLAN.exists(), out)
rc, out = orch('plan', 'drop', '--plan', 'foe')
check('加錯的可以拿掉，內容留在紀錄裡', rc == 0 and O.plan_ids() == ['', 'stack'] and any('敵人' in f.read_text('utf-8') for f in (PJ / 'workspace').glob('plan-*/before.json')), out)
check('組合時：每個計畫完成的測試都鎖住', O.plan_scope(None, O.plan_load(), O.plan_progress())['locked'] == {'test/unit/test_double.gd', 'test/scenarios/stack_start.gd'})
rc, out = orch('plan', 'stop', '--plan', 'stack')
check('其中一個先不做：另一個照常', rc == 0 and not view('stack')['on'] and view('')['on'] and O.plans_on() == [''], out)
orch('plan', 'resume', '--plan', 'stack')

# ---------- 介面 ----------
IDX = SB / 'gui' / 'index.html'; HTML = IDX.read_text('utf-8')
srv = subprocess.Popen([PY, str(SB / 'gui' / 'server.py'), '--no-browser', '--port', '8860'], cwd=SB, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', env={**ENV, 'FAKE_SCENARIO': 'files'})
try:
    base = 'http://127.0.0.1:' + re.search(r'127\.0\.0\.1:(\d+)', srv.stdout.readline()).group(1)
    token = re.search(r"const TOKEN = '([^']+)'", urllib.request.urlopen(base).read().decode('utf-8')).group(1)

    def api(path, body=None):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(base + path, None if body is None else json.dumps(body).encode('utf-8'), {'X-Token': token}), timeout=120).read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            return json.loads(e.read().decode('utf-8'))

    def web(js):
        IDX.write_text(HTML.replace('</body>', """<pre id="probe"></pre><script>
const r = {asked: [], errors: []}; addEventListener('error', e => r.errors.push(e.message)); addEventListener('unhandledrejection', e => r.errors.push(String(e.reason)));
window.confirm = t => { r.asked.push(t); return true; }; window.alert = t => r.errors.push('alert: ' + t);
const box = f => document.querySelector(`#pl-list .task[open] [data-f="${f}"]`), put = (f, t) => { const e = box(f); e.value = t; e.dispatchEvent(new Event('input')); };
(async () => {
  for (let i = 0; i < 100 && !(OV && OV.plan); i++) await new Promise(s => setTimeout(s, 100));
  try { %s } catch (e) { r.errors.push(String(e)); }
  $('probe').textContent = JSON.stringify(r);
})();
</script></body>""" % js), 'utf-8')
        m = re.search(r'<pre id="probe">(\{.*?)</pre>', page_dom(base + '/'), re.S)
        return json.loads(__import__('html').unescape(m[1])) if m else {'errors': ['網頁沒有跑完']}

    r = web("goTab('code'); r.set = $('pl-set').innerText; r.n = document.querySelectorAll('.pl-one').length; r.sel = OV.plan.id; r.next = $('ov-next').innerText; planOpen(''); r.top = $('pl-top').innerText; planOpen('stack'); r.top2 = $('pl-top').innerText;")
    check('「② 程式」：一排計畫，先打開還沒做完的那個，點了會切換', r['errors'] == [] and '走路' in r['set'] and '疊垃圾' in r['set'] and r['n'] == 3 and r['sel'] == 'stack' and '都完成了' in r['top'] and '掉太快' in r['top2'] and '疊垃圾：' in r['next'], r)
    r = web("goTab('code'); planNewOpen(); $('pn-title').value = '敵人'; $('pn-id').value = 'Foe!'; await planNew(); r.msg = $('pn-msg').innerText; $('pn-id').value = 'foe'; await planNew(); r.open = $('dlg-plan').open; r.sel = OV.plan.id; r.top = $('pl-top').innerText; r.list = $('pl-list').innerText;")
    check('加計畫：代號不對當場說；建好就打開它，問要怎麼開始', r['errors'] == [] and '小寫英文' in r['msg'] and r['open'] is False and r['sel'] == 'foe' and '「敵人」怎麼開始' in r['top'] and '請 AI 拆成小任務' in r['top'] and r['list'] == '' and O.plan_ids() == ['', 'stack', 'foe'], r)
    r = web("PL.sel = 'foe'; planPick(); goTab('code'); renderPlan(true); planBlank(); put('title', '敵人走過來'); put('files', 'counter.gd'); await planSave(); r.top = $('pl-top').innerText; r.sel = OV.plan.id;")
    check('自己寫的任務存在那一個計畫；用到別人的檔案會說是誰的', r['errors'] == [] and r['sel'] == 'foe' and '「走路」那個計畫負責' in r['top'] and view('foe')['plan']['title'] == '敵人' and view('foe')['total'] == 1 and BODY_PLAN.read_bytes() == was[0], r)
    check('伺服器擋下：不認得的計畫', all(api(p, b).get('error') for p, b in (('/api/plan/save', {'which': '../x', 'plan': {}, 'base': ''}), ('/api/plan/idea', {'which': 'nope', 'text': 'x'}), ('/api/cmd', {'cmd': 'plan', 'which': 'nope', 'action': 'stop'}))))
    api('/api/plan/idea', {'which': 'foe', 'text': '敵人的想法'})
    check('想法草稿各存各的', view('foe')['idea'] == '敵人的想法' and view('stack')['idea'] == '')
    r = web("PL.sel = 'foe'; planPick(); goTab('code'); PL.edit = false; renderPlan(true); planRemove(); await new Promise(s => setTimeout(s, 4000)); r.sel = OV.plan.id;")
    check('拿掉加錯的計畫', r['errors'] == [] and len(r['asked']) == 1 and O.plan_ids() == ['', 'stack'] and r['sel'] == 'stack', r)
    dev(r1={'systems/stack/pile.gd': PILE_GD + '\nfunc fall() -> void:\n\tcount -= 2\n', 'test/scenarios/stack_fall.gd': FALL_T})
    api('/api/cmd', {'cmd': 'plan', 'which': 'stack', 'action': 'next', 'rounds': 1})
    wait_for(lambda: not any(x['running'] for x in api('/api/job?since=0')['jobs']), 240)
    r = web("goTab('code'); r.play = !$('pl-play').hidden; planOpen(''); r.hide = $('pl-play').hidden; r.set = $('pl-set').innerText;")
    check('等你試玩的卡片只跟著那個計畫；看別的計畫時提醒去試玩', r['errors'] == [] and view('stack', 1) == ['accepted', 'ready'] and r['play'] and r['hide'] and '「疊垃圾」有一版等你試玩' in r['set'], r)
finally:
    kill(srv); IDX.write_text(HTML, 'utf-8')
finish()
