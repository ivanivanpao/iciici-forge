"""試玩意見變成驗收條件（指令 feedback 和介面的「確認驗收條件」）的測試，需要 GODOT。
假的 claude 照順序回傳這裡準備好的草稿，所以不用 AI；情境是真的用 Godot 試跑，視窗開在看不見的桌面上"""
import urllib.request
from common import *

O = load_orch()
add_model('tower', (TOWER / 'spec.json').read_text('utf-8'), md='# 塔')
set_cfg(uses_models=['tower']); O.set_project('t')
make_game(GAME)
(PJ / 'workspace').mkdir(exist_ok=True)
FB = TMP / 'fb'; FB.mkdir(); ENV['FAKE_FB'] = str(FB)
FILES = [PJ / 'checks' / 'visual-checklist.md', PJ / 'TASK.md', PJ / 'models' / 'tower' / 'human-feedback.md', GAME / 'shots.json', *sorted((GAME / 'acceptance').glob('*.gd'))]
O.sync_contracts(GAME); commit_all('contracts')
SCENARIO = '''extends RefCounted

const MIN_COUNT := {{min_count}}

func run(t) -> void:
	Input.action_press("interact")
	await t.frames(10)
	Input.action_release("interact")
	var n := int(t.scene().get_node("UI/Label").text.trim_prefix("count: "))
	print("量到：按一次加 %d" % n)
	t.check(n >= MIN_COUNT, "只加了 %d" % n)
'''


def approve():
    b = f"auto/code-{len(g('branch').splitlines())}"
    g('checkout', '-b', b)
    with (GAME / 'main.gd').open('a', encoding='utf-8') as f:
        f.write('# ai\n')
    commit_all('ai')
    O.save_approval('code', {'run_id': b[5:], 'branch': b, 'base': 'main', 'dry_run': False})
    g('checkout', 'main')


def snap():
    return {f: f.read_bytes() if f.exists() else None for f in FILES} | {'head': g('rev-parse', 'main'), 'dirty': g('status', '--porcelain'), 'acc': sorted(p.name for p in (GAME / 'acceptance').glob('*.gd'))}


def scen(name, value=2, code=SCENARIO, said='加太少', replaces=None):
    return {'said': said, 'type': 'scenario', 'text': '按一次至少加 {min_count}', 'params': [{'name': 'min_count', 'value': value, 'unit': '次'}],
            'name': name, 'replaces': replaces, 'code': code}


def reply(*items, raw=None):
    (FB / f"{len(list(FB.glob('*.md')))}.md").write_text(raw or '整理好了\n\n```json\n' + json.dumps({'items': items}, ensure_ascii=False) + '\n```', 'utf-8')


def latest():
    return O.feedback_latest()


TASKS = [{'said': '字被擋住', 'type': 'checklist', 'text': '左上角的次數完整露出。', 'replaces': None, 'shot': {'name': '02-more', 'scenario': 'add_more', 'describe': '次數變成 2'}},
         {'said': '沒感覺', 'type': 'task', 'text': '按下去要馬上有反應。'},
         {'said': '塔太胖', 'type': 'model', 'model': 'tower', 'text': '塔身改窄。'},
         {'said': '怪怪的', 'type': 'question', 'text': '是指操作還是畫面？'}]

check('大的數字照原樣寫，不變成 1.23457e+06', O.feedback_line({**scen('x', 1234567), 'text': '分數到 {min_count}'}) == '分數到 1234567', O.feedback_line(scen('x', 1234567)))

# ---------- 寫到一半失敗要全部改回去 ----------
was_ = snap(); new_ = GAME / 'acceptance' / 'new_one.gd'


def broken():
    raise OSError('硬碟滿了')


try:
    O.put_files({new_: 'extends RefCounted\n', GAME / 'shots.json': '{}'}, '測試', broken); why_ = ''
except RuntimeError as e:
    why_ = str(e)
check('最後一步失敗：檔案和 commit 都改回去，遊戲資料夾沒有留下沒提交的修改', '已經全部改回去' in why_ and snap() == was_ and not new_.exists(), (why_, g('status', '--porcelain'), g('log', '--oneline')))

# ---------- 格式 ----------
known = (['press_key'], '- 舊的一條\n', ['tower'])
bad = lambda *items: O.parse_feedback('```json\n' + json.dumps({'items': items}, ensure_ascii=False) + '\n```', *known)[1]
check('格式對：五種都收', bad(scen('add_more'), *TASKS) == '', bad(scen('add_more'), *TASKS))
for why, items in {'沒有 JSON 欄位': [{'type': 'scenario'}], '種類不認得': [{'said': 'x', 'text': 'x', 'type': 'hack'}], '名稱想跳出資料夾': [scen('../main')], '跟現有情境同名卻沒說要取代': [scen('press_key')],
                   '取代不存在的情境': [scen('nope', replaces='nope')], '存取檔案': [scen('a', code=SCENARIO + '\n\tFileAccess.open("x", 2)\n')], '結束遊戲': [scen('a', code=SCENARIO + '\n\tt.get_tree().quit()\n')],
                   '沒印量到的數字': [scen('a', code=SCENARIO.replace('量到：', ''))], '數字沒放進程式': [scen('a', code=SCENARIO.replace('{{min_count}}', '2'))], '數字不是數字': [scen('a', value='2; quit()')],
                   '取代的清單對不上': [{**TASKS[0], 'shot': None, 'replaces': '- 沒有這條'}], '截圖的情境不存在': [TASKS[0]], '沒有這個模型': [{**TASKS[2], 'model': 'x'}]}.items():
    check('格式擋下：' + why, bad(*items))

# ---------- 整理、試跑 ----------
rc, out = orch('feedback', '--note', 'x')
check('還沒有版本：不做', rc == 3 and '先玩過' in out, out)
approve()
rc, out = orch('feedback', '--note', 'x')
check('還沒收下：不做，不叫 AI', rc == 3 and '收下' in out and not LOG.exists(), out)
O.play_draft().write_text('加太少，字被擋住', 'utf-8')
orch('playtest', 'change')
was = snap()
reply(raw='我覺得很好玩')
reply(raw='還是沒有格式')
rc, out = orch('feedback')
check('AI 兩次格式都不對：停下，意見還在', rc == 1 and latest()['state'] == 'error' and O.play_draft().exists() and snap() == was, out)
broken = SCENARIO.replace('extends RefCounted', 'extends RefCounted\nvar x: int = "a"')
reply(raw='忘了格式')
reply(scen('add_more'), scen('add_one', 1), scen('bad_code', code=broken), *TASKS)
reply(scen('bad_code', code=broken))
rc, out = orch('feedback')
st = latest(); tried = {i['name']: i['try'] for i in st['items'] if i['type'] == 'scenario'}
check('格式不對重叫一次就好；跑不起來的請 AI 重寫一次', rc == 0 and st['state'] == 'draft' and not list(FB.glob('*.md')) and len(st['usage']) == 3, out)
check('現在沒過的：抓得到問題，附上量到的數字', tried['add_more']['state'] == 'fails' and tried['add_more']['measured'] == ['按一次加 1'], tried)
check('現在就會過的：標成沒抓到', tried['add_one']['state'] == 'passes', tried)
check('程式有錯的：標成跑不起來，附錯誤', tried['bad_code']['state'] == 'broken' and tried['bad_code']['errors'], tried)
check('確認之前，驗收標準和遊戲都沒變', snap() == was)
calls = [json.loads(l) for l in LOG.read_text('utf-8').splitlines()]
check('AI 只有唯讀工具，在暫存副本裡看', all(c['tools'] == 'Read,Grep,Glob' and c['allowed'] == ['Read(./**)'] and not Path(c['cwd']).exists() for c in calls), calls[-1]['cwd'])
check('提示詞有原話、現有情境、試跑的錯誤', '加太少，字被擋住' in calls[-1]['prompt'] and 'press_key' in calls[-1]['prompt'] and 'bad_code' in calls[-1]['prompt'])
one = {**O.parse_feedback('```json\n' + json.dumps({'items': [scen('flip')]}) + '\n```', *known)[0][0]}
one['code'] = one['code'].replace('var n := int', 'var k := 0 if FileAccess.file_exists("res://flip") else 1\n\tif k == 1:\n\t\tFileAccess.open("res://flip", FileAccess.WRITE)\n\telse:\n\t\tDirAccess.remove_absolute(ProjectSettings.globalize_path("res://flip"))\n\tvar n := int').replace('t.check(n', 't.check(n + k * 9')
ws = PJ / 'workspace' / 'flip'; ws.mkdir()
O.feedback_try(O.play_target() | {'version_kind': 'code'}, ws, [one])
check('兩次結果不同：標成不穩定', one['try']['state'] == 'unstable', one['try'])

# ---------- 改數字、確認 ----------
rc, out = orch('feedback', 'apply', '--pick', '3')
check('跑不起來的不能採用', rc == 3 and '不能用' in out and snap() == was, out)
rc, out = orch('feedback', 'apply', '--pick', '7')
check('只勾要問你的：等於沒採用', rc == 3 and snap() == was, out)
rc, out = orch('feedback', 'apply', '--pick', '4')
check('截圖要用的情境沒一起勾：說明', rc == 3 and 'add_more' in out and snap() == was, out)
rc, out = orch('feedback', 'apply', '--pick', '1', '--numbers', '1.min_count=3')
check('改了數字沒試跑：不能確認', rc == 3 and '試跑' in out and snap() == was, out)
rc, out = orch('feedback', 'try', '--numbers', '1.min_count=2.5')
check('整數的數字不能改成小數', rc == 3 and '整數' in out, out)
n = len(LOG.read_text('utf-8').splitlines())
rc, out = orch('feedback', 'try', '--numbers', '1.min_count=3')
check('改數字再試跑：不叫 AI', rc == 0 and latest()['items'][0]['params'][0]['value'] == 3 and latest()['items'][0]['try']['state'] == 'fails' and len(LOG.read_text('utf-8').splitlines()) == n, out)
rc, out = orch('feedback', 'apply', '--pick', '1', '--id', 'feedback-1')
check('畫面上是舊的草稿：不做', rc == 3 and '舊的' in out and snap() == was, out)
with O.JobLock('別的工作', 't'):
    rc, out = orch('feedback', 'apply', '--pick', '1')
check('有工作在跑：不能確認', rc == 4 and snap() == was, out)
(GAME / 'x.txt').write_text('x', 'utf-8')
rc, out = orch('feedback', 'apply', '--pick', '1')
check('遊戲資料夾有沒存的修改：不做', rc == 3 and 'x.txt' in out, out)
(GAME / 'x.txt').unlink()
hook = GAME / '.git' / 'index.lock'; hook.write_text('', 'utf-8')              # git 被佔住：檔案都寫好了才失敗
rc, out = orch('feedback', 'apply', '--pick', '1,4,5,6')
hook.unlink()
check('寫到一半失敗：全部改回去，草稿還能再確認', rc == 3 and '改回去' in out and snap() == was and latest()['state'] == 'draft', out)
rc, out = orch('feedback', 'apply', '--pick', '1,2,4,5,6')
text = lambda f: f.read_text('utf-8')
check('確認：情境寫進去的是改過的數字', rc == 0 and 'MIN_COUNT := 3\n' in text(GAME / 'acceptance' / 'add_more.gd') and (GAME / 'acceptance' / 'add_one.gd').exists() and not (GAME / 'acceptance' / 'bad_code.gd').exists(), out)
check('確認：清單、截圖、任務、模型意見都寫進去', '左上角的次數' in text(FILES[0]) and json.loads(text(GAME / 'shots.json'))['shots'][-1]['name'] == '02-more' and '「加太少」' in text(FILES[1]) and '塔身改窄' in text(FILES[2]) and '塔太胖' not in text(FILES[1]), text(FILES[1]))
check('確認：遊戲資料夾存好了，只有這幾個檔案', not g('status', '--porcelain') and sorted(g('show', '--name-only', '--format=', 'main').split()) == ['acceptance/add_more.gd', 'acceptance/add_one.gd', 'shots.json'], g('show', '--stat', 'main'))
check('確認：1B 要重跑；草稿清掉；提醒還沒改完', O.approval_problem('code') and not O.play_draft().exists() and O.feedback_state()['pending'] == 4, O.feedback_state())
rc, out = orch('feedback', 'apply', '--pick', '1')
check('不能確認第二次', rc == 3 and '沒有等你確認' in out, out)

# ---------- 改好之後 ----------
time.sleep(1.1)
approve()
s = O.feedback_state()
check('改好的新版本：列出上次說的，讓你對照', s['pending'] == 0 and [i['said'] for i in s['last']] == ['加太少', '加太少', '字被擋住', '沒感覺', '塔太胖'], s)
orch('playtest', 'good')
old = [l for l in text(FILES[0]).splitlines() if '左上角的次數' in l][0]
reply(scen('add_more', 4, replaces='add_more'), {**TASKS[0], 'text': '次數要夠大。', 'replaces': old, 'shot': None}, TASKS[1])
orch('playtest', 'good')
rc, out = orch('feedback', '--note', '還是太少')
check('取代舊的：新舊都給你看', rc == 0 and 'MIN_COUNT := 3' in O.feedback_state()['items'][0]['old_code'], out)
rc, out = orch('feedback', 'apply', '--pick', '1,2,3')
check('取代舊的：換掉，不是多一條；任務那一段也換新', rc == 0 and 'MIN_COUNT := 4\n' in text(GAME / 'acceptance' / 'add_more.gd') and old not in text(FILES[0]) and '次數要夠大' in text(FILES[0])
      and text(FILES[1]).count('## 試玩意見') == 1 and '字被擋住' in text(FILES[1]) and '完整露出' not in text(FILES[1]), out)
keep = sorted((PJ / 'workspace' / latest()['run'] / 'before').iterdir())
check('舊的內容有另外留一份', any('MIN_COUNT := 3' in text(f) for f in keep), keep)

# ---------- 介面 ----------
time.sleep(1.1)
approve(); orch('playtest', 'good')
O.play_draft().write_text('還是太少', 'utf-8')
reply(scen('add_ten', 10), scen('bad_code', code=broken), TASKS[1], TASKS[3])
reply(scen('bad_code', code=broken))
idx = SB / 'gui' / 'index.html'
idx.write_text(idx.read_text('utf-8').replace('</body>', '''<pre id="probe"></pre><script>
const perrs = []; addEventListener('error', e => perrs.push(e.message)); addEventListener('unhandledrejection', e => perrs.push(String(e.reason)));
window.confirm = () => true; window.alert = t => perrs.push('alert: ' + t);
(async () => {
  const r = {}; for (let i = 0; i < 100 && !(OV && OV.playtest); i++) await new Promise(s => setTimeout(s, 100));
  r.last = $('pt-last').innerText; r.shown = !$('fb-card').hidden; r.next = $('ov-next').innerText; r.text = $('fb-items').innerText;
  r.boxes = [...document.querySelectorAll('[data-pick]')].map(x => [x.checked, x.disabled]);
  const n = document.querySelector('[data-p]'); if (n) { n.value = 5; numbersChanged(); r.numbers = fbNumbers(); r.apply = $('fb-apply').disabled; r.tryhidden = $('fb-try').hidden; }
  await loadOverview(); r.kept = n && document.querySelector('[data-p]').value;
  const a = document.querySelector('[data-q]'); if (a) { a.click(); r.draft = $('pt-text').value; }
  r.errors = perrs; $('probe').textContent = JSON.stringify(r);
})();
</script></body>'''), 'utf-8')
srv = subprocess.Popen([PY, str(SB / 'gui' / 'server.py'), '--no-browser', '--port', '8840'], cwd=SB, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', env=ENV)
try:
    base = 'http://127.0.0.1:' + re.search(r'127\.0\.0\.1:(\d+)', srv.stdout.readline()).group(1)
    token = re.search(r"const TOKEN = '([^']+)'", urllib.request.urlopen(base).read().decode('utf-8')).group(1)

    def api(path, body=None):
        try:
            r = urllib.request.urlopen(urllib.request.Request(base + path, None if body is None else json.dumps(body).encode('utf-8'), {'X-Token': token}), timeout=120)
            return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            return json.loads(e.read().decode('utf-8'))

    def probe():
        m = re.search(r'<pre id="probe">(\{.*?)</pre>', page_dom(base), re.S)
        return json.loads(__import__('html').unescape(m[1])) if m else {}
    idle = lambda: not any(x['running'] for x in api('/api/job?since=0')['jobs'])
    r = probe()
    check('介面：列出上次的意見', '加太少' in r.get('last', '') and '還是不對' in r.get('last', '') and not r.get('shown'), r)
    j = api('/api/cmd', {'cmd': 'feedback'})
    check('介面：整理完有草稿', j.get('started') and wait_for(lambda: idle() and latest()['state'] == 'draft', 240), j)
    r = probe()
    check('介面：確認卡片有原話、量到的數字、試跑結果', r.get('shown') and all(x in r.get('text', '') for x in ('加太少', '按一次加 1', '抓得到', '跑不起來')) and '逐條確認' in r.get('next', ''), r)
    check('介面：抓得到的先勾好，跑不起來和要問你的不能勾', r.get('boxes') == [[True, False], [False, True], [True, False], [False, True]], r.get('boxes'))
    check('介面：改了數字要先試跑才能確認；重新整理不會蓋掉', r.get('numbers') == '1.min_count=5' and r.get('apply') is True and r.get('tryhidden') is False and r.get('kept') == '5', r)
    check('介面：回答問題寫回意見框，沒有錯誤', '怪怪的' in r.get('draft', '') and r.get('errors') == [], r)
    fid = latest()['run']
    check('介面：參數亂填會擋下', 'error' in api('/api/cmd', {'cmd': 'feedback', 'action': 'apply', 'id': fid, 'pick': '1; del'}))
    j = api('/api/cmd', {'cmd': 'feedback', 'action': 'try', 'id': fid, 'numbers': '1.min_count=5'})
    check('介面：用新數字試跑', j.get('started') and wait_for(lambda: idle() and latest()['items'][0]['params'][0]['value'] == 5, 120), j)
    j = api('/api/cmd', {'cmd': 'feedback', 'action': 'apply', 'id': fid, 'pick': '1,3'})
    check('介面：確認後寫進驗收標準', j.get('rc') == 0 and 'MIN_COUNT := 5\n' in text(GAME / 'acceptance' / 'add_ten.gd') and api('/api/overview')['playtest']['feedback']['pending'] == 2, j)
    check('介面：執行紀錄認得整理意見', any(x['kind'] == 'feedback' for x in api('/api/runs')))
    time.sleep(1.1); approve()
    api('/api/feedback/seen', {'id': fid})
    check('介面：看過就不再列', api('/api/overview')['playtest']['feedback']['last'] == [])
finally:
    kill(srv)
finish()
