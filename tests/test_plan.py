"""開發計畫（指令 plan）的測試，需要 GODOT、GUT_DIR。假的開發者照這裡準備好的檔案改遊戲，假的助手照順序回傳準備好的計畫，所以不用 AI"""
import urllib.error, urllib.request
from common import *

O = load_orch()
add_model('tower', (TOWER / 'spec.json').read_text('utf-8'), md='# 塔')      # 測試小遊戲會用到，只有規格，用方塊代替
set_cfg(uses_models=['tower'])
make_game(GAME)
(PJ / 'workspace').mkdir(exist_ok=True)
FB = TMP / 'fb'; FB.mkdir(); ENV['FAKE_FB'] = str(FB)
DEV = TMP / 'dev'; ENV['FAKE_DEV'] = str(DEV)
PLAN, PROG = PJ / 'plan.json', PJ / 'workspace' / 'plan-progress.json'
UNIT = 'extends GutTest\n\nconst Counter = preload("res://counter.gd")\n\nfunc test_{name}() -> void:\n\tvar c := Counter.new()\n\t{body}\n'
COUNTER = (GAME / 'counter.gd').read_text('utf-8')
DOUBLE = UNIT.format(name='double', body='c.add()\n\tassert_eq(c.double(), 2, "兩倍")')
branch_now = lambda: g('rev-parse', '--abbrev-ref', 'HEAD')


def task(title='加一個兩倍', **kw):
    return {'title': title, 'do': ['計數器多一個 double()，回傳兩倍'], 'dont': ['不改按鍵'], 'files': ['counter.gd'], 'done': ['加一次之後，double() 是 2'], 'tests': ['test/unit/test_double.gd'], **kw}


def plan(*tasks, **kw):
    return {'title': '計數器', 'goal': '會算兩倍和三倍', 'questions': [], 'stages': [{'title': '第一段', 'question': '好用嗎？', 'tasks': list(tasks)}], **kw}


TRIPLE = task('再加三倍', do=['計數器多一個 triple()，回傳三倍'], done=['加一次之後，triple() 是 3'], tests=['test/unit/test_triple.gd'])
SHOW = task('顯示在畫面上', files=['main.gd', 'ui/'], tests=['test/scenarios/show.gd'])


def give(p, name='plan-in.json'):
    f = TMP / name; f.write_text(p if isinstance(p, str) else json.dumps(p, ensure_ascii=False), 'utf-8')
    return str(f)


def dev(**rounds):
    """準備假開發者每一輪要寫的檔案：r1={路徑: 內容}；say1='…' 是第 1 輪多說的話"""
    rm(DEV); DEV.mkdir()
    for k, v in rounds.items():
        if k.startswith('say'):
            (DEV / f'{k}.md').write_text(v, 'utf-8')
        for f, text in ({} if k.startswith('say') else v).items():
            (DEV / k / f).parent.mkdir(parents=True, exist_ok=True); (DEV / k / f).write_text(text, 'utf-8')


def view():
    O.set_project('t')
    return O.plan_view()


def played():
    """假裝你開過試玩視窗"""
    d = PJ / 'workspace' / f'playtest-{len(list((PJ / "workspace").glob("playtest-2*"))):02d}'.replace('playtest-', 'playtest-20260101-0000'); d.mkdir()
    (d / 'play.json').write_text(json.dumps({'id': O.play_target()['id'], 'started': '2026-01-01T00:00:00', 'ended': 'x', 'errors': []}), 'utf-8')


state = lambda n: list(view()['tasks'].values())[n - 1]['state']
dev_prompts = lambda: [c['prompt'] for c in fake_calls() if c['mode'] == 'acceptEdits']

# ---------- 檔案範圍的寫法 ----------
want = {('main.gd', 'main.gd'): True, ('main.gd', 'Main.gd'): True, ('main.gd', 'ui/main.gd'): False, ('systems/crab/', 'systems/crab/a/b.gd'): True, ('systems/crab', 'systems/crab.gd'): False, ('systems/crab', 'systems/crabby/a.gd'): False,
        ('data/*.json', 'data/a.json'): True, ('data/*.json', 'data/x/a.json'): False, ('data/**', 'data/x/a.json'): True, ('data/**/a.json', 'data/a.json'): True, ('a?.gd', 'ab.gd'): True, ('a.gd', 'aXgd'): False}
check('可以動的檔案：每一種寫法都對', all(O.in_scope(f, [p]) == w for (p, f), w in want.items()), {k: O.in_scope(k[1], [k[0]]) for k, w in want.items() if O.in_scope(k[1], [k[0]]) != w})
import guard
rules = {'allow_dirs': [str(GAME)], 'deny_files': [str(GAME / 'data/no.json')], 'deny_dirs': [], 'scope': ['data/', 'main.gd']}
ok_ = {f: guard.allowed(guard.norm(str(GAME / f)), rules) for f in ('main.gd', 'data/a.json', 'data/no.json', 'counter.gd', '../TASK.md')}
check('守門員：範圍外的當場擋下；沒有範圍時跟以前一樣', list(ok_.values()) == [True, True, False, False, False] and guard.allowed(guard.norm(str(GAME / 'counter.gd')), {**rules, 'scope': []}), ok_)

# ---------- 格式和確認 ----------
rc, out = orch('plan')
check('沒有計畫：說明不是一定要有', rc == 0 and '沒有開發計畫' in out and not view()['exists'], out)
none = {'tasks': {}, 'plan': None}
bad = lambda t: '；'.join(x for _, x in O.plan_problems(O.plan_clean(plan(t)), none))
check('寫齊的任務沒有問題', bad(task()) == '', bad(task()))
for why, t in {'沒寫不做什麼': task(dont=[]), '沒有測試': task(tests=[' ']), '還有【】': task(do=['【要做什麼】']), '跑出資料夾': task(files=['../TASK.md']), '全部都能動': task(files=['**']), '全部的程式': task(files=['*/a.gd']),
               '驗收情境': task(files=['acceptance/']), '鏡頭清單': task(files=['shots.json']), '模型': task(files=['assets/models/tower/x']), '完整路徑': task(files=['C:/x']), '不是測試的路徑': task(tests=['test/a.gd']), '還沒寫好的驗收情境': task(tests=['acceptance/nope.gd'])}.items():
    check('不能確認：' + why, bad(t))
rc, out = orch('plan', 'import', give('{"stages": 3}'))
check('匯入格式不對的 JSON：說明，不留下東西', rc == 3 and '格式' in out and not PLAN.exists(), out)
rc, out = orch('plan', 'import', give('# 我的計畫\n先做兩倍', 'mine.md'))
check('匯入自己寫的格式：先說要用 AI，不偷叫', rc == 3 and '--ai' in out and not PLAN.exists() and not fake_calls(), out)
rc, out = orch('plan', 'import', give(plan(task(), {**TRIPLE, 'dont': []}, SHOW)))
v = view()
check('匯入工具的格式：不用 AI，還是草稿', rc == 0 and v['exists'] and not v['on'] and not v['confirmed'] and not fake_calls() and [t['id'] for t in v['plan']['stages'][0]['tasks']] == ['t1', 't2', 't3'], out)
rc, out = orch('plan', 'confirm')
check('沒寫齊不能確認，說是哪一個、少什麼', rc == 3 and '第 2 個「再加三倍」' in out and '不做什麼' in out, out)
rc, out = orch('plan', 'next')
check('還沒確認：不能開始', rc == 3 and '確認' in out and not fake_calls(), out)
dev(r1={'main.gd': (GAME / 'main.gd').read_text('utf-8') + '# free\n'})
rc, out = orch('code', '--rounds', '1', scenario='files')
check('還沒確認過計畫：寫程式照舊，不受限制', last_run('code-')[0]['state'] == 'approved' and 'task' not in last_run('code-')[0] and '# 這次只做這一個任務：' not in dev_prompts()[0], out[-1500:])
rc, out = orch('plan', 'import', give(plan(task(), TRIPLE, SHOW)))
check('已經有計畫：要說可以換才換', rc == 3 and '--replace' in out and view()['problems'], out)
rc, out = orch('plan', 'import', give(plan(task(), TRIPLE, SHOW)), '--replace')
check('換掉時舊的留一份', rc == 0 and not view()['problems'] and len(list((PJ / 'workspace').glob('plan-*/before.json'))) == 1, out)
rc, out = orch('plan', 'confirm', '--version', 'x' * 12)
check('畫面上是舊的計畫：不確認', rc == 3 and '舊的' in out and not view()['confirmed'], out)
rc, out = orch('plan', 'confirm')
check('確認了：輪到第 1 個', rc == 0 and view()['on'] and state(1) == 'todo' and '加一個兩倍' in out, out)

# ---------- 第 1 個任務：範圍外的還原、測試沒寫不給過 ----------
clear_calls()
main_was, main_gd = g('rev-parse', 'main'), (GAME / 'main.gd').read_text('utf-8')
good = COUNTER + '\nfunc double() -> int:\n\treturn value * 2\n'
dev(r1={'counter.gd': good, 'main.gd': main_gd + '# 順手改\n', 'ui/extra.gd': 'extends Node\n'}, r2={'test/unit/test_double.gd': DOUBLE})
was = {f: f.read_bytes() for f in (PLAN, PROG)}
rc, out = orch('plan', 'next', '--rounds', '3', scenario='files', FAKE_CHEAT=str(PLAN))
st, ws = last_run('code-')
fb = (ws / 'messages' / 'r01-feedback.md').read_text('utf-8')
check('第 1 輪動到範圍外的檔案：還原、算沒過，並說只能動哪些', not st['history'][0]['approved'] and 'main.gd' in fb and 'ui/extra.gd' in fb and '這個任務只能動：counter.gd' in fb and g('show', f"{st['branch']}:main.gd") == main_gd.strip()
      and 'extra.gd' not in g('ls-tree', '-r', '--name-only', st['branch']) and (ws / 'removed' / 'r01' / 'ui' / 'extra.gd').is_file(), (st['history'], fb))
check('AI 改計畫：改回來', PLAN.read_bytes() == was[PLAN] and 'plan.json' in fb, fb)
check('任務要附的測試還沒寫：不過', st['history'][0]['gates'].get('這個任務的測試') is False and '還沒有 test/unit/test_double.gd' in fb, fb)
check('第 2 輪補上就通過，記下是哪個任務', st['state'] == 'approved' and st['task']['title'] == '加一個兩倍' and st['history'][-1]['gates'].get('可以動的檔案') is True, (st, out[-2000:]))
p = dev_prompts()[0]
check('交給 AI 的只有這一個任務，不是 TASK.md 範本', '這次只做這一個任務：「加一個兩倍」' in p and '## 不做什麼' in p and '- 不改按鍵' in p and '再加三倍' in p.split('## 之後才做的任務')[1][:200] and '【一句話' not in p, p[-3000:])
r1 = json.loads(next(c['rules'] for c in fake_calls() if c['rules']))
check('守門員拿到這個任務的範圍', r1['scope'] == ['counter.gd', 'test/unit/test_double.gd'], r1)
rv = [c['prompt'] for c in fake_calls() if c['tools'] == 'Read,Grep,Glob']
check('程式審查者看到任務和整個任務的修改（不是只有最後一輪）', len(rv) == 1 and '這次只做這一個任務' in rv[0] and 'func double' in rv[0] and 'test_double' in rv[0], rv[0][-1500:] if rv else 0)
rep = (ws / 'REPORT.md').read_text('utf-8')
check('報告寫是第幾個任務、收下後做下一個', '第 1 個任務：加一個兩倍' in rep and 'plan next' in rep, rep)

# ---------- 等試玩 ----------
n = len(fake_calls())
check('通過了：等你試玩', state(1) == 'ready' and view()['done'] == 0)
rc, out = orch('plan', 'next', scenario='files')
check('還沒收下：不能做下一個，也不叫 AI', rc == 3 and '等你試玩' in out and len(fake_calls()) == n, out)
rc, out = orch('code', scenario='files')
check('用「寫程式」一樣繞不過去', rc == 3 and '等你試玩' in out and len(fake_calls()) == n, out)
rc, out = orch('run')
check('也不能先去組合', rc == 3 and '等你試玩' in out, out)
rc, out = orch('playtest', 'good')
check('沒玩過不能收下', rc == 3 and '還沒試玩' in out and g('rev-parse', 'main') == main_was and state(1) == 'ready', out)
played()
rc, out = orch('playtest', 'good')
check('玩過、收下：完成，輪到第 2 個', rc == 0 and state(1) == 'accepted' and state(2) == 'todo' and view()['done'] == 1 and g('rev-parse', 'main') == g('rev-parse', st['branch']) and '再加三倍' in out, out)
d = json.loads(PLAN.read_text('utf-8')); d['stages'][0]['tasks'][0]['done'] = ['隨便']; PLAN.write_text(json.dumps(d), 'utf-8')
rc, out = orch('plan', 'confirm')
check('完成的任務不能改完成標準', rc == 3 and '不能改內容' in out, out)
d['stages'][0]['tasks'].pop(0); PLAN.write_text(json.dumps(d), 'utf-8')
rc, out = orch('plan', 'confirm')
check('完成的任務不能刪', rc == 3 and '不能刪掉' in out, out)
rc, out = orch('plan', 'next', scenario='files')
check('改過沒確認：不能開始', rc == 3 and '又改過' in out, out)
PLAN.write_bytes(was[PLAN])

# ---------- 第 2 個任務：弄壞前面的、改前面的測試、做不下去 ----------
clear_calls()
both = good + '\nfunc triple() -> int:\n\treturn value * 3\n'
dev(r1={'counter.gd': both.replace('value * 2', 'value * 5'), 'test/unit/test_triple.gd': UNIT.format(name='triple', body='c.add()\n\tassert_eq(c.triple(), 3)'), 'test/unit/test_double.gd': UNIT.format(name='double', body='pass_test("x")')},
    r2={}, say2='需要人類決定：要動 main.gd，不然畫面不會顯示\n')
rc, out = orch('plan', 'next', '--rounds', '4', scenario='files')
st, ws = last_run('code-'); fb = (ws / 'messages' / 'r01-feedback.md').read_text('utf-8')
check('完成的任務的測試每次重跑：弄壞前面的就擋下，偷改測試也還原', not st['history'][0]['gate'] and 'test_double.gd' in fb and '兩倍' in fb and g('show', st['branch'] + ':test/unit/test_double.gd') == DOUBLE.strip(), fb)
check('AI 說要你決定：馬上停下，不再檢查和審查', st['state'] == 'stalled' and '要動 main.gd' in st['stall_reason'] and len(st['history']) == 2 and len(fake_calls()) == 2, (st, len(fake_calls())))
v = view(); t2 = v['tasks']['t2']
check('卡住：說明原因', t2['state'] == 'stuck' and '要動 main.gd' in t2['why'] and '卡住' in v['next'], t2)
n = len(fake_calls())
rc, out = orch('plan', 'next', scenario='files')
check('卡住時不硬做：要先寫意見，或明講要再試', rc == 3 and '要動 main.gd' in out and '--note' in out and len(fake_calls()) == n, out)
old_branch = st['branch']
(GAME / 'dirty.txt').write_text('x', 'utf-8')
rc, out = orch('plan', 'next', '--note', '先不用顯示', scenario='files')
check('遊戲資料夾有沒 commit 的修改：不開始', rc not in (0, None) and 'dirty.txt' in out and len(fake_calls()) == n, out)
(GAME / 'dirty.txt').unlink()
dev(r1={'counter.gd': both})
rc, out = orch('plan', 'next', '--note', '先不用顯示', scenario='files')
st, ws = last_run('code-'); p = dev_prompts()[-1]
check('寫了意見：從停下的地方接著改，AI 看得到意見和上次的回饋', st['state'] == 'approved' and g('merge-base', st['branch'], old_branch) == g('rev-parse', old_branch) and '先不用顯示' in p and '上一次做到這裡停下' in p and '要動 main.gd' in p, (st, out[-1500:]))
check('完成的任務列在提示詞裡，它們的測試鎖住', '加一個兩倍（測試：test/unit/test_double.gd）' in p and any(Path(x) == GAME / 'test/unit/test_double.gd' for x in json.loads(fake_calls()[-3]['rules'] or fake_calls()[-1]['rules'] or '{"deny_files": []}')['deny_files']), [c['rules'] for c in fake_calls()][-3:])

# ---------- 退回 ----------
played(); hf = (PJ / 'human-feedback.md').read_text('utf-8')
rc, out = orch('playtest', 'reject')
check('不要這一版：要寫原因', rc == 3 and '寫下哪裡不行' in out, out)
main_was = g('rev-parse', 'main')
rc, out = orch('playtest', 'reject', '--note', '三倍算錯了')
check('不要：你的分支不動，任務退回重做', rc == 0 and state(2) == 'redo' and g('rev-parse', 'main') == main_was and view()['tasks']['t2']['back'] == 1 and view()['tasks']['t2']['said'] == '三倍算錯了', out)
dev(r1={'counter.gd': both, 'test/unit/test_triple.gd': UNIT.format(name='triple', body='c.add()\n\tassert_eq(c.triple(), 3)')})
rc, out = orch('plan', 'next', scenario='files')
st, _ = last_run('code-')
check('不要之後從頭做，帶著意見', st['state'] == 'approved' and g('merge-base', st['branch'], old_branch) == main_was and '三倍算錯了' in dev_prompts()[-1] and '上一次做到這裡停下' not in dev_prompts()[-1], (st, out[-1500:]))
rc, out = orch('playtest', 'change', '--raw', '--note', '名字改短')
check('退回重做：留著這一版，意見只跟著這個任務', rc == 0 and state(2) == 'redo' and g('rev-parse', 'main') == g('rev-parse', st['branch']) and (PJ / 'human-feedback.md').read_text('utf-8') == hf, out)
dev(r1={'counter.gd': both + '# short\n'})
rc, out = orch('plan', 'next', scenario='files')
check('照意見再做一次，舊的意見也在', last_run('code-')[0]['state'] == 'approved' and all(x in dev_prompts()[-1] for x in ('名字改短', '三倍算錯了', '先不用顯示')), out[-1500:])
rc, out = orch('playtest', 'change', '--raw', '--note', '還是不對')
check('退回三次：建議停下來重新想', '重新想' in out and view()['tasks']['t2']['back'] == 3, out)
dev(r1={'counter.gd': both + '# ok\n'})
orch('plan', 'next', scenario='files'); played()
rc, out = orch('playtest', 'good')
check('第 2 個完成', rc == 0 and [state(i) for i in (1, 2, 3)] == ['accepted', 'accepted', 'todo'], out)

# ---------- 計畫裡寫明要改前面的測試、改計畫 ----------
d = view()['plan']; d['stages'][0]['tasks'][2]['tests'].append('test/unit/test_double.gd'); PLAN.write_text(json.dumps(d), 'utf-8')
v = view()
check('後面的任務列了前面的測試：確認前先說清楚，確認後才能改', v['changed'] and any('test_double.gd' in x and '加一個兩倍' in x for _, x in v['notes']), v['notes'])
orch('plan', 'confirm'); O.set_project('t')
plan_, g_ = O.plan_load(), O.plan_progress(); s3 = O.plan_scope(O.plan_current(plan_, g_), plan_, g_)
check('鎖住的只剩沒列的那些', s3['locked'] == {'test/unit/test_triple.gd'}, s3['locked'])
rc, out = orch('plan', 'stop')
check('先不照計畫做：寫程式照舊，進度留著', rc == 0 and not view()['on'] and view()['done'] == 2, out)
clear_calls(); dev(r1={'main.gd': main_gd + '# other\n'})
orch('code', '--rounds', '1', scenario='files')
check('這時寫程式照 TASK.md', 'task' not in last_run('code-')[0] and '# 這次只做這一個任務：' not in dev_prompts()[0])
orch('playtest', 'good')
rc, out = orch('plan', 'resume')
check('繼續：從第 3 個接著', rc == 0 and view()['current'] == 't3', out)

# ---------- 請 AI 拆、匯入 ----------
reply = lambda text: (FB / f'{len(list(FB.glob("*.md")))}.md').write_text(text if isinstance(text, str) else '好\n```json\n' + json.dumps(text, ensure_ascii=False) + '\n```', 'utf-8')
rc, out = orch('plan', 'draft')
check('沒寫想法：不叫 AI', rc == 3 and '先寫下' in out or '--replace' in out, out)
was = PLAN.read_bytes(); clear_calls()
reply('我覺得可以'); reply('還是沒有')
rc, out = orch('plan', 'draft', '--idea', '加上四倍', '--replace')
check('兩次格式都不對：說明，計畫不變', rc == 1 and PLAN.read_bytes() == was and view()['last']['state'] == 'error' and len(fake_calls()) == 2, out)
reply(plan(task('四倍', files=['**']))); reply(plan(task('四倍', id='t1', tests=['test/unit/test_four.gd']), questions=['要不要顯示？']))
(PJ / 'workspace' / 'plan-idea.md').write_text('加上四倍', 'utf-8'); clear_calls()
rc, out = orch('plan', 'draft', '--replace')
v = view(); c = fake_calls()
check('請 AI 拆：內容不對會說哪裡不對再叫一次；完成的任務留在前面，段落名稱一樣就接在一起', rc == 0 and [x['title'] for x in v['tasks'].values()] == ['加一個兩倍', '再加三倍', '四倍'] and len(v['plan']['stages']) == 1
      and v['done'] == 2 and v['changed'] and v['plan']['questions'] == ['要不要顯示？'] and len(c) == 2 and '全部都能動' in c[1]['prompt'] and not (PJ / 'workspace' / 'plan-idea.md').exists(), (out, v))
check('AI 只能看遊戲資料夾；知道哪些做完了、有哪些檔案', all(x['tools'] == 'Read,Grep,Glob' and x['allowed'] == ['Read(./**)'] and Path(x['cwd']) == GAME for x in c) and '加上四倍' in c[0]['prompt'] and '再加三倍（測試' in c[0]['prompt'] and 'counter.gd' in c[0]['prompt'], c[0]['prompt'][-1500:])
reply(plan(task('五倍', tests=['test/unit/test_five.gd'])))
rc, out = orch('plan', 'import', give('# 我的計畫\n先做五倍', 'mine.md'), '--ai', '--replace')
check('匯入自己寫的：原文交給 AI 整理，留一份在紀錄', rc == 0 and '先做五倍' in fake_calls()[-1]['prompt'] and '已經寫好的計畫' in fake_calls()[-1]['prompt'] and list((PJ / 'workspace').glob('plan-*/input/mine.md')) and [x['title'] for x in view()['tasks'].values()][-1] == '五倍', out)
rc, out = orch('plan')
check('plan：列出每個任務和下一步', rc == 0 and '2／3 完成' in out and '✓ 1. 加一個兩倍' in out and '▶ 3. 五倍' in out and '下一步' in out, out)
check('status 也看得到', '開發計畫' in orch('status')[1])

# ---------- 乾跑、同時跑多個工作 ----------
orch('plan', 'confirm')
orch('plan', 'next', '--dry-run', '--rounds', '1')
check('乾跑不算做過', state(3) == 'todo' and view()['tasks'][view()['current']]['tries'] == 0)
set_cfg(max_parallel_jobs=2); clear_calls()
dev(r1={'counter.gd': both + '\nfunc five() -> int:\n\treturn value * 5\n', 'main.gd': main_gd + '# 偷改\n', 'test/unit/test_five.gd': UNIT.format(name='five', body='c.add()\n\tassert_eq(c.five(), 5)')}, r2={})
rc, out = orch('plan', 'next', '--rounds', '1', scenario='files')
st, ws = last_run('code-')
check('用自己的副本做也一樣：範圍外的還原、算沒過', st['state'] == 'max_rounds' and st['history'][0]['gates'].get('這個任務的測試') is True and '偷改' not in g('show', st['branch'] + ':main.gd'), (st, out[-2000:]))
dev(r1={'counter.gd': both + '\nfunc five() -> int:\n\treturn value * 5 # ok\n'})
rc, out = orch('plan', 'next', '--again', scenario='files')
st2, _ = last_run('code-')
check('用自己的副本也能從停下的地方接著改', st2['state'] == 'approved' and g('merge-base', st2['branch'], st['branch']) == g('rev-parse', st['branch']) and branch_now() == 'main', (st2, out[-2000:]))
played(); rc, out = orch('playtest', 'good')
check('全部完成', rc == 0 and view()['current'] is None and '都完成了' in view()['next'], out)
rc, out = orch('plan', 'next', scenario='files')
check('全部完成後不會再開始', rc == 3 and '都完成了' in out, out)
v = O.plan_view(); O.SCOPE = O.plan_scope(None, v['plan'], O.plan_progress())
check('組合時：程式都能改，只有完成的測試鎖住', O.scope_ok('main.gd') and O.scope_ok('x/y.gd') and not O.scope_ok('test/unit/test_five.gd') and '不加新功能' in O.task_text(), O.SCOPE)
O.SCOPE = None

# ---------- 做模型也排進計畫：先做模型、先做玩法、同時做都可以 ----------
model_task = lambda name='crab', **kw: {'title': '螃蟹的模型', 'model': name, 'do': ['紅色的螃蟹'], **kw}
clean = O.plan_clean(plan(task(), model_task(), model_task('b', wait=False, tests=['test/unit/test_x.gd'])))['stages'][0]['tasks']
check('寫程式的任務格式沒有變：以前確認過的計畫不用重新確認', list(clean[0]) == ['id', 'title', 'do', 'dont', 'files', 'done', 'tests'], clean[0])
check('做模型的任務：預設要等它；不改遊戲的檔案，也沒有測試', [(t['model'], t['wait'], t['files'], t['tests']) for t in clean[1:]] == [('crab', True, [], []), ('b', False, [], [])], clean)
bad = lambda *t: '；'.join(x for _, x in O.plan_problems(O.plan_clean(plan(*t)), none))
check('做模型的任務只要寫代號和要做成什麼樣', bad(model_task()) == '', bad(model_task()))
for why, t in {'沒寫代號': [model_task('')], '代號有中文標點': [model_task('螃、蟹')], '跑出資料夾': [model_task('../x')], '發布區': [model_task('_released')], '沒寫要做成什麼樣': [model_task(do=[])], '還有【】': [model_task(do=['【外觀】'])], '同一個排兩次': [model_task(), model_task('Crab')]}.items():
    check('不能確認：做模型的任務' + why, bad(*t))
got, err = O.parse_plan('```json\n' + json.dumps(plan({**task(), 'model': None}, {**task(), 'model': ''}, model_task()), ensure_ascii=False) + '\n```', [])
check('AI 在寫程式的任務填了空的 model：還是寫程式的任務', [('model' in t) for t in O.plan_tasks(got)] == [False, False, True] and err == '', (got, err))

plan_was, prog_was = PLAN.read_bytes(), PROG.read_bytes()
def use(*tasks):
    """換成只有這幾個任務的新計畫，並確認"""
    PLAN.unlink(missing_ok=True); PROG.unlink(missing_ok=True)
    a = orch('plan', 'import', give(plan(*tasks))); b = orch('plan', 'confirm'); assert a[0] == b[0] == 0, (a, b)
    return view()
NEW = task('加一個九倍', do=['計數器多一個 nine()'], done=['nine() 是 9'], tests=['test/unit/test_nine.gd'])
nine = {'counter.gd': (GAME / 'counter.gd').read_text('utf-8') + '\nfunc nine() -> int:\n\treturn value * 9\n', 'test/unit/test_nine.gd': UNIT.format(name='nine', body='c.add()\n\tassert_eq(c.nine(), 9)')}
clear_calls(); v = use(model_task(), NEW)
check('先做模型：輪到模型，說還差什麼', v['current'] == 't1' and state(1) == 'model' and '還沒有模型 crab' in v['next'] and v['done'] == 0, v['next'])
rc, out = orch('plan', 'next', scenario='files')
check('這時「做下一個」不叫 AI，說明怎麼做、不想等要怎麼改', rc == 3 and '① 模型' in out and '不想等它' in out and not fake_calls(), out)
add_model('crab', (TOWER / 'spec.json').read_text('utf-8').replace('"tower"', '"crab"'), md='# 螃蟹')
check('建立了但遊戲沒勾要用：說清楚', '遊戲用到的模型' in view()['next'], view()['next'])
set_cfg(uses_models=['tower', 'crab'])
check('還沒發布：還是輪到它', '尚未發布' in view()['next'] and state(1) == 'model', view()['next'])
put_release('crab', dry_run=True)
check('乾跑的假發布不算完成', state(1) == 'model' and '乾跑' in view()['next'], view()['next'])
put_release('crab')
v = view()
check('真的發布了：自動完成，輪到寫程式', v['current'] == 't2' and state(1) == 'accepted' and v['done'] == 1 and v['tasks']['t1']['text'] == '發布了', v['tasks'])
dev(r1=nine)
rc, out = orch('plan', 'next', scenario='files')
st, _ = last_run('code-'); p = dev_prompts()[-1]
check('接著寫程式：照常通過；提示詞的任務清單不混進做模型的', st['state'] == 'approved' and state(2) == 'ready' and '螃蟹的模型' not in p.split('# prompt.md')[0], (st, out[-1500:]))
rm(PJ / 'models' / '_released' / 'crab')
v = view()
check('途中撤回模型：模型變回沒完成，但已經做好的這一版還是等你試玩', state(1) == 'model' and v['current'] == 't2' and '等' not in v['tasks']['t1']['text'] and '試玩' in v['next'], v['next'])
played(); rc, out = orch('playtest', 'good')
check('照樣可以收下，再輪到模型', rc == 0 and state(2) == 'accepted' and view()['current'] == 't1', out)
put_release('crab')
check('模型重新發布：全部完成', view()['current'] is None and view()['done'] == 2 and '都完成了' in view()['next'], view()['next'])
spec_ = PJ / 'models' / 'crab' / 'spec.json'; spec_was = spec_.read_text('utf-8'); spec_.write_text(spec_was.replace('"bbox_max": [1, 4, 1]', '"bbox_max": [1, 5, 1]'), 'utf-8')
check('發布後改了接合規格：又變回沒完成', state(1) == 'model' and '接合規格' in view()['next'], view()['next'])
spec_.write_text(spec_was, 'utf-8')
rc, out = orch('plan', 'import', give(plan(SHOW)))
check('都完成的計畫可以直接換，不用 --replace；發布好的模型不受影響', rc == 0 and (PJ / 'models' / '_released' / 'crab' / 'model.glb').is_file(), out)
rm(PJ / 'models' / '_released' / 'crab')
v = use(model_task(wait=False), SHOW)
check('不等它：直接輪到寫程式，並提醒模型可以同時做', v['current'] == 't2' and '可以同時做：螃蟹的模型' in v['next'], v['next'])
rc, out = orch('plan')
check('plan：看得出哪個是模型、要不要等', '［模型 crab］' in out and '不用等它' in out and '▶ 2. 顯示在畫面上' in out, out)
v = use(SHOW, model_task())
check('先做玩法、模型排後面：先輪到寫程式', v['current'] == 't1' and '同時做' not in v['next'], v['next'])
put_release('crab')
check('排在後面的模型可以先做好：自動完成，順序不亂', state(2) == 'accepted' and view()['current'] == 't1')
reply(plan(SHOW)); clear_calls()
rc, out = orch('plan', 'draft', '--idea', '先做一隻螃蟹', '--replace')
p = fake_calls()[-1]['prompt']
check('AI 拆任務時：知道哪些模型發布了，也被告知順序照人類的', rc == 0 and '- crab：已經發布' in p and '- tower：還沒做好或還沒發布' in p and '沒有固定的順序' in p and '人類說了順序，就照他說的' in p, p[-900:])
rm(PJ / 'models' / '_released' / 'crab'); rm(PJ / 'models' / 'crab'); set_cfg(uses_models=['tower'])
PLAN.write_bytes(plan_was); PROG.write_bytes(prog_was)
check('換回原本的計畫：還是全部完成，不用重新確認', view()['confirmed'] and view()['current'] is None and view()['done'] == 3, view()['next'])

# ---------- 介面 ----------
set_cfg(max_parallel_jobs=1)
IDX = SB / 'gui' / 'index.html'; HTML = IDX.read_text('utf-8')
srv = subprocess.Popen([PY, str(SB / 'gui' / 'server.py'), '--no-browser', '--port', '8840'], cwd=SB, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', env={**ENV, 'FAKE_SCENARIO': 'files'})
try:
    base = 'http://127.0.0.1:' + re.search(r'127\.0\.0\.1:(\d+)', srv.stdout.readline()).group(1)
    token = re.search(r"const TOKEN = '([^']+)'", urllib.request.urlopen(base).read().decode('utf-8')).group(1)

    def api(path, body=None):
        try:
            r = urllib.request.urlopen(urllib.request.Request(base + path, None if body is None else json.dumps(body).encode('utf-8'), {'X-Token': token}), timeout=120)
            return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            return json.loads(e.read().decode('utf-8'))

    def web(js):
        """打開介面，像人一樣點一點，回傳寫進 r 的結果；asked 是跳出來問的話，errors 是網頁的錯誤"""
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
    idle = lambda: wait_for(lambda: not any(x['running'] for x in api('/api/job?since=0')['jobs']), 240)

    r = web("goTab('code'); r.top = $('pl-top').innerText; r.list = $('pl-list').innerText; r.next = $('ov-next').innerText; r.home = $('pt-card').parentNode.id; r.edit = !!box('do');")
    check('「② 程式」：全部完成時說下一步是組合，任務不能直接改', '3 個任務都完成了' in r.get('top', '') and '組合' in r['top'] and '五倍' in r['list'] and '3／3' in r['list'] and '都完成了' in r['next'] and r['home'] == 'pt-home' and not r['edit'] and r['errors'] == [], r)
    r = web("goTab('code'); planEdit(); planAdd(0); put('title', '六倍'); put('do', '計數器多一個 six()\\n\\n'); put('dont', '不改按鍵'); put('files', 'counter.gd'); put('done', 'six() 是 6'); r.dirty = !$('pl-dirty').hidden; await planSave(); r.top = $('pl-top').innerText; r.boxes = document.querySelectorAll('#pl-list [data-f=do]').length; await planConfirm(); r.still = !OV.plan.confirmed;")
    v = view()
    check('在網頁加一個任務、先存檔：沒寫齊會說是哪一個、少什麼，也不能確認', r['errors'] == [] and r.get('dirty') and '第 4 個「六倍」' in r['top'] and '要附的測試' in r['top'] and r['still'] and not r['asked'] and v['changed'], r)
    check('完成的任務在網頁上沒有可以改的欄位；空行不會存進去', r.get('boxes') == 1 and v['plan']['stages'][0]['tasks'][-1]['do'] == ['計數器多一個 six()'], (r, v['plan']))
    r = web("goTab('code'); PL.open.add(OV.plan.current); renderPlan(true); put('tests', 'test/unit/test_six.gd'); await planConfirm(); r.top = $('pl-top').innerText; r.now = [wayOfGame(OV), $('g-task').offsetParent === null, $('ft').innerText.includes('TASK.md'), $('ft-task').innerText]; r.set = $('pl-set').innerText;")
    check('寫齊後確認：先問一次，說清楚會怎樣；輪到第 4 個', r['errors'] == [] and len(r['asked']) == 1 and '共 4 個任務' in r['asked'][0] and '不會用到額度' in r['asked'][0] and '第 4 個，共 4 個' in r['top'] and '做這個任務' in r['top'] and view()['confirmed'], r)
    check('照計畫做時，畫面上只有計畫的本輪任務；TASK.md 收起來，並說明為什麼', r.get('now', [0])[:3] == ['plan', True, False] and 'TASK.md' in r['now'][3] and '本輪任務' in r['top'], r)
    check('只有一個計畫，也看得到可以再加', '加一個計畫' in r.get('set', ''), r)

    now = view(); p = json.loads(PLAN.read_text('utf-8')); p['title'] = '別處改的'
    r = api('/api/plan/save', {'plan': p, 'base': 'x' * 12})
    check('別的地方改過：不蓋掉，說明怎麼辦', '別的地方改過' in r.get('error', '') and view()['print'] == now['print'], r)
    p['stages'][0]['tasks'].pop(0)
    check('完成的任務刪不掉', '不能刪掉' in api('/api/plan/save', {'plan': p, 'base': now['print']}).get('error', ''))
    for why, b in {'不認得的動作': {'action': 'x'}, '確認時沒帶版本': {'action': 'confirm'}, '不收的檔案': {'action': 'import', 'files': [{'name': 'a.exe', 'text': 'x'}]}, '跑出資料夾的檔名': {'action': 'import', 'files': [{'name': '../..json', 'text': 'x'}]}, '沒有檔案': {'action': 'import', 'files': []}, '意見太長': {'action': 'next', 'note': 'x' * 5000}}.items():
        check('伺服器擋下：' + why, api('/api/cmd', {'cmd': 'plan', **b}).get('error'))
    r = api('/api/cmd', {'cmd': 'plan', 'action': 'import', 'files': [{'name': 'plan.json', 'text': json.dumps(p)}]})
    check('匯入 plan.json：有還沒做的任務時不會直接換掉', r.get('rc') == 3 and view()['print'] == now['print'], r)

    six = UNIT.format(name='six', body='c.add()\n\tassert_eq(c.six(), 6)')
    dev(r1={'counter.gd': (GAME / 'counter.gd').read_text('utf-8') + '\nfunc six() -> int:\n\treturn value * 6\n', 'test/unit/test_six.gd': six}, r2={})
    r = api('/api/cmd', {'cmd': 'plan', 'action': 'next', 'rounds': 1})
    check('按「做這個任務」：在背景開始', r.get('started') and idle() and state(4) == 'ready', (r, api('/api/job?since=0')))
    r = web("goTab('code'); r.home = $('pt-card').parentNode.id; r.good = [$('pt-good').disabled, $('pt-good').textContent, $('pt-good').title]; r.top = $('pl-top').innerText; r.next = $('ov-next').innerText; r.combine = OV.stages ? JSON.stringify(OV.stages) : '';")
    check('做好了：試玩卡片在那個任務上面，還沒玩過不能按收下', r['errors'] == [] and r.get('home') == 'pl-play' and r['good'][0] is True and '這個任務完成' in r['good'][1] and '輪到你' in r['top'] and '等你試玩' in r['next'], r)
    played()
    r = web("goTab('code'); r.good = $('pt-good').disabled; $('pt-text').value = ''; verdict('reject'); await new Promise(s => setTimeout(s, 300));")
    check('玩過就能收下；不要卻沒寫原因，會請你先寫', r.get('good') is False and any('先寫下哪裡不行' in x for x in r['errors']) and state(4) == 'ready', r)
    r = api('/api/cmd', {'cmd': 'playtest', 'verdict': 'good', 'version': O.play_target()['id']})
    check('收下：任務完成', r.get('rc') == 0 and state(4) == 'accepted', r)

    r = api('/api/cmd', {'cmd': 'plan', 'action': 'import', 'files': [{'name': 'plan.json', 'text': json.dumps(plan(task('七倍', id='t1')))}]})
    v = view(); last = [*v['tasks']][-1]
    check('匯入的代號跟完成的任務一樣、內容不同：當成新任務，完成的還在', r.get('rc') == 0 and v['done'] == 4 and len(v['tasks']) == 5 and last != 't1' and v['tasks'][last]['title'] == '七倍' and v['tasks'][last]['state'] == 'todo', (r, v['tasks']))
    api('/api/plan/idea', {'text': '還要能顯示'}); reply(plan(SHOW))
    r = api('/api/cmd', {'cmd': 'plan', 'action': 'draft', 'replace': True})
    check('請 AI 拆：用網頁上存的想法，結果是草稿', r.get('started') and idle() and '還要能顯示' in fake_calls()[-1]['prompt'] and view()['changed'] and list(view()['tasks'].values())[-1]['title'] == '顯示在畫面上', r)
    r = web("goTab('code'); await planUndo(); r.top = $('pl-top').innerText;")
    check('不改了：回到確認過的那一份', r['errors'] == [] and view()['confirmed'] and len(view()['tasks']) == 4 and '都完成了' in r.get('top', ''), r)
    r = api('/api/cmd', {'cmd': 'plan', 'action': 'stop'})
    r = web("goTab('code'); r.way = [wayOfGame(OV), $('way').innerText]; r.show = [$('g-task').offsetParent !== null, $('pl-top').offsetParent !== null]; r.go = $('g-go').textContent; r.home = $('pt-card').parentNode.id;")
    check('先不照計畫做：變成「一次做完」，說明計畫還留著；試玩也在同一頁', r['errors'] == [] and r['way'][0] == 'once' and '計畫和進度都留著' in r['way'][1] and r['show'] == [True, False] and r['go'] == '開始寫程式' and r['home'] == 'pl-play', r)
    r = web("goTab('code'); await setWay('plan'); r.way = wayOfGame(OV); r.show = [$('g-task').offsetParent !== null, $('pl-top').offsetParent !== null];")
    check('按「照計畫做」：接著原本的計畫，進度都在', r['errors'] == [] and r.get('way') == 'plan' and r['show'] == [False, True] and not view()['off'] and view()['done'] == 4, r); keep = PLAN.read_bytes(), PROG.read_bytes()
    r = web("goTab('code'); planEdit(); planAdd(0, true); r.fields = [...document.querySelectorAll('#pl-list .task[open] [data-f]')].map(e => e.dataset.f); put('title', '螃蟹的模型'); put('model', 'crab'); put('do', '紅色的螃蟹'); planAdd(0); await planSave(); r.top = $('pl-top').innerText;")
    t = view()['plan']['stages'][-1]['tasks'][-2]
    check('在網頁加做模型的任務：只有該填的欄位，預設要等它', r['errors'] == [] and r.get('fields') == ['title', 'model', 'wait', 'do', 'dont', 'done'] and t.get('model') == 'crab' and t['wait'] is True and '螃蟹的模型」：' not in r['top'], (r, t))
    d = json.loads(PLAN.read_text('utf-8')); d['stages'][-1]['tasks'][-1] = {**SHOW, 'id': 't90'}; PLAN.write_text(json.dumps(d), 'utf-8'); orch('plan', 'confirm')
    r = web("goTab('code'); r.top = $('pl-top').innerText; r.next = $('ov-next').innerText; r.nogo = !document.querySelector('#pl-top [onclick^=\"planNext\"]'); document.querySelector('#pl-top [data-m]').click(); r.dlg = [$('dlg-new').open, $('n-name').value, $('n-uses').checked];")
    check('輪到模型：說還差什麼，沒有叫 AI 的按鈕；按下去直接開好「新增模型」', r['errors'] == [] and '還沒有模型 crab' in r.get('top', '') and '要做模型' in r['next'] and r['nogo'] and r['dlg'] == [True, 'crab', True], r)
    r = web("goTab('code'); [...document.querySelectorAll('#pl-top button')].find(b => b.textContent.includes('不等它')).click(); r.wait = box('wait') ? box('wait').checked : planTasks(PL.plan).find(t => t.model).wait; await planConfirm(); r.top = $('pl-top').innerText;")
    check('按「不等它，先做後面的」：改好計畫，你確認後輪到寫程式', r['errors'] == [] and r.get('wait') is False and len(r['asked']) == 1 and '顯示在畫面上' in r['top'] and view()['current'] == 't90' and view()['confirmed'], r)
    PLAN.write_bytes(keep[0]); PROG.write_bytes(keep[1])
    PLAN.write_text('{壞掉', 'utf-8')
    r = web("goTab('code'); r.top = $('pl-top').innerText; r.next = $('ov-next').innerText;")
    check('計畫檔壞掉：說明原因，其他頁面照常', r['errors'] == [] and 'plan.json' in r.get('top', '') and 'plan.json' in r['next'], r)
    PLAN.unlink(); PROG.unlink()
    r = web("goTab('code'); delete WAY[OV.project]; r.way = wayOfGame(OV); r.go = $('g-go').textContent; await setWay('plan'); r.top = $('pl-top').innerText; r.next = $('ov-next').innerText; planBlank(); r.blank = !!box('do');")
    check('沒有計畫：說明三種開始的方法，也可以自己寫；總覽和寫程式照舊', r['errors'] == [] and all(x in r.get('top', '') for x in ('請 AI 拆成小任務', '選擇檔案', '自己寫', '不是一定要有計畫')) and r['way'] == 'once' and r['go'] == '開始寫程式' and r['blank'], r)
finally:
    kill(srv); IDX.write_text(HTML, 'utf-8')
finish()
