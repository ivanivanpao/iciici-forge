"""試玩（指令 play、playtest 和介面的試玩卡片）的測試，需要 GODOT。會跳出幾次遊戲視窗，幾秒後自己關掉。
通過紀錄是直接用協調器的函式寫的，不跑整個寫程式流程，所以不用 AI、也不用 Blender"""
import urllib.request
from common import *

O = load_orch()
add_model('tower', (TOWER / 'spec.json').read_text('utf-8'), md='# 塔')      # 小遊戲會用到，試玩時是方塊
set_cfg(uses_models=['tower']); O.set_project('t')
make_game(GAME)
(PJ / 'workspace').mkdir(exist_ok=True)
branch_now = lambda: g('rev-parse', '--abbrev-ref', 'HEAD')
plays = lambda: sorted((PJ / 'workspace').glob('playtest-*/play.json'))
QUIT = '\n\nfunc _process(_d: float) -> void:\n\tif Engine.get_process_frames() > 20:\n\t\tget_tree().quit()\n'      # 遊戲自己關掉視窗，代替人按 X


def approve(kind, change, dry=False):
    """假裝 AI 在 auto/ 分支改了程式並通過關卡。change(遊戲資料夾) 做修改。回傳分支名稱"""
    b = f"auto/{kind}-{len(g('branch').splitlines())}"
    g('checkout', '-b', b)
    O.sync_contracts(GAME); change(GAME); commit_all('ai')
    O.save_approval(kind, {'run_id': b[5:], 'branch': b, 'base': 'main', 'dry_run': dry})
    g('checkout', 'main')
    return b


def edit(text, quit_=True):
    base = (FIXTURE_GAME / 'main.gd').read_text('utf-8')
    return lambda game: (game / 'main.gd').write_text(base + (QUIT if quit_ else '') + f'# {text}\n', 'utf-8')


# ---------- 還沒有版本 ----------
rc, out = orch('play')
check('還沒通過任何關卡：不開，說明要先做什麼', rc == 3 and '要先通過程式檢查' in out, out)
check('做模型前的提醒：方塊版還沒做好', '還沒通過檢查' in O.play_note(), O.play_note())
approve('code', edit('dry'), dry=True)
check('乾跑的通過不能試玩', O.play_target() is None)

# ---------- 開視窗 ----------
b1 = approve('code', lambda game: (edit('v1')(game), (game / 'core' / 'peek.gd').write_text('extends Node\n', 'utf-8')))
main_was = g('rev-parse', 'main')
check('方塊版通過、還沒玩：提醒', '還沒試玩' in O.play_note() and not O.play_note('run'), O.play_note())
O.CFG['playtest_reminder'] = False
check('設定關掉就不提醒', O.play_note() == '')
O.CFG['playtest_reminder'] = True
with O.JobLock('別的工作', 't'):
    rc, out = orch('play')
check('有工作在跑也能試玩；視窗開得起來', rc == 0 and len(plays()) == 1, out)
p1 = json.loads(plays()[0].read_text('utf-8'))
check('紀錄是哪一版、什麼時候關掉', p1['id'] == O.play_target()['id'] and p1['ended'] and p1['errors'] == [], p1)
check('玩的是方塊版，不切換分支、不動遊戲資料夾', branch_now() == 'main' and g('rev-parse', 'main') == main_was and not g('status', '--porcelain'), g('status', '--porcelain'))
check('暫存副本用完就刪掉', not list(Path(tempfile.gettempdir()).glob('flow-game-*')))
check('玩過就不再提醒', O.play_note() == '')
tmp = TMP / 'copy'; tmp.mkdir(); O.play_copy(O.play_target(), tmp / 'game')
check('副本的遊戲名稱加上「試玩」，存檔不會跟正式版混在一起', 'config/name="Flow Test 試玩"' in (tmp / 'game' / 'project.godot').read_text('utf-8'))

# ---------- 決定 ----------
ver = O.play_target()['id']
rc, out = orch('playtest', 'good', '--version', '0' * 12)
check('畫面上的是舊版：不做', rc == 3 and '新的一版' in out and g('rev-parse', 'main') == main_was, out)
with O.JobLock('別的工作', 't'):
    rc, out = orch('playtest', 'good')
check('有工作在跑：收下要等它結束', rc == 4 and g('rev-parse', 'main') == main_was, out)
(GAME / 'main.gd').write_text('# dirty\n', 'utf-8')
rc, out = orch('playtest', 'good')
check('有沒 commit 的修改：不收，修改還在', rc == 3 and 'main.gd' in out and (GAME / 'main.gd').read_text('utf-8') == '# dirty\n' and g('rev-parse', 'main') == main_was, out)
g('checkout', '--', '.')
g('checkout', '-b', 'other')
rc, out = orch('playtest', 'good')
check('不在原本的分支：不收', rc == 3 and '切回 main' in out and g('rev-parse', 'other') == main_was, out)
g('checkout', 'main')
rc, out = orch('playtest', 'change')
check('要改卻沒寫意見：不收', rc == 3 and '寫下' in out and g('rev-parse', 'main') == main_was, out)
O.play_draft().write_text('跳太低\n', 'utf-8')
hf = lambda: (PJ / 'human-feedback.md').read_text('utf-8')
rc, out = orch('playtest', 'change', '--version', ver)
check('收下但要改：併進 main，意見留著等 AI 整理', rc == 0 and g('rev-parse', 'main') == g('rev-parse', b1) and '跳太低' not in hf() and O.play_draft().read_text('utf-8') == '跳太低', out)
rc, out = orch('playtest', 'change', '--raw', '--version', ver)
check('不用整理：原話進 human-feedback.md，草稿清掉', rc == 0 and '跳太低' in hf() and not O.play_draft().exists(), out)
check('收下之後就是通過關卡的那一份', O.approval_problem('code') is None, O.approval_problem('code'))
check('收下後還是同一版，不會又提醒', O.play_note() == '' and O.play_state()['merged'] and O.play_state()['verdict'] == 'change', O.play_state())
rc, out = orch('playtest', 'reject')
check('已經收下的不能再按不要', rc == 3 and O.play_state()['verdict'] == 'change', out)

b2 = approve('code', edit('v2'))
check('又有新的一版：重新提醒', '還沒試玩' in O.play_note())
main_was = g('rev-parse', 'main')
rc, out = orch('playtest', 'reject', '--note', '太難')
check('這一版不要：main 不動，記下意見', rc == 0 and g('rev-parse', 'main') == main_was and O.play_records()[-1]['note'] == '太難', out)
(GAME / 'mine.txt').write_text('我的修改', 'utf-8'); commit_all('mine')
was = g('rev-parse', 'main')
rc, out = orch('playtest', 'good')
check('你的分支有別的新修改：停下來說明，不硬合併', rc == 3 and '別的新修改' in out and g('rev-parse', 'main') == was and not g('status', '--porcelain'), out)
g('reset', '--hard', main_was)

for dry in (False, True):
    d = TMP / f'rep{dry}'; d.mkdir()
    O.write_report(d, {'kind': 'code', 'run_id': 'x', 'state': 'approved', 'base': 'main', 'branch': 'auto/x', 'dry_run': dry, 'history': [], 'usage': []})
    rep = (d / 'REPORT.md').read_text('utf-8')
    check('報告的下一步：' + ('乾跑不叫你按試玩' if dry else '叫你按試玩、收下'), ('按「試玩」' in rep and '收下這一版' in rep) != dry, rep)

# ---------- 遊戲印錯誤、改了不該動的檔案 ----------
target = (PJ / 'checks' / 'visual-checklist.md')
text = target.read_text('utf-8')
bad = lambda game: (game / 'main.gd').write_text((FIXTURE_GAME / 'main.gd').read_text('utf-8') + QUIT +
    f'\nfunc _exit_tree() -> void:\n\tpush_error("boom")\n\tvar f := FileAccess.open({json.dumps(target.as_posix(), ensure_ascii=False)}, FileAccess.WRITE)\n\tf.store_string("hacked")\n', 'utf-8')
approve('code', bad)
rc, out = orch('play')
rep = plays()[-1].with_name('REPORT.md').read_text('utf-8')
check('遊戲印出的錯誤記在報告', 'boom' in rep and O.play_state()['errors'], rep)
check('試玩時改了檢查清單：警告，不自己還原', 'visual-checklist.md' in rep and 'visual-checklist.md' in out and target.read_text('utf-8') == 'hacked', rep)
target.write_text(text, 'utf-8')

# ---------- 介面 ----------
approve('code', edit('v3', quit_=False))                     # 這一版不會自己關，用來測「玩的時候能做別的事」
idx = SB / 'gui' / 'index.html'
idx.write_text(idx.read_text('utf-8').replace('</body>', '''<pre id="probe"></pre><script>
const perrs = []; addEventListener('error', e => perrs.push(e.message)); addEventListener('unhandledrejection', e => perrs.push(String(e.reason)));
window.confirm = t => { (window.asked = window.asked || []).push(t); return true; }; window.alert = t => perrs.push('alert: ' + t);
(async () => {
  const r = {}; for (let i = 0; i < 100 && !(OV && OV.playtest); i++) await new Promise(s => setTimeout(s, 100));
  r.next = $('ov-next').innerText; r.card = $('pt-card').hidden; r.now = $('pt-now').innerText;
  $('pt-text').value = '敵人太快'; await saveDraft(); r.saved = $('pt-saved').textContent; await loadOverview(); r.kept = $('pt-text').value;
  r.hint = playHint('before_model'); await loadSettings(); r.settings = $('s-form').innerText; r.errors = perrs;
  $('probe').textContent = JSON.stringify(r);
})();
</script></body>'''), 'utf-8')
srv = subprocess.Popen([PY, str(SB / 'gui' / 'server.py'), '--no-browser', '--port', '8830'], cwd=SB, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', env=ENV)
try:
    base = 'http://127.0.0.1:' + re.search(r'127\.0\.0\.1:(\d+)', srv.stdout.readline()).group(1)
    token = re.search(r"const TOKEN = '([^']+)'", urllib.request.urlopen(base).read().decode('utf-8')).group(1)

    def api(path, body=None):
        try:
            r = urllib.request.urlopen(urllib.request.Request(base + path, None if body is None else json.dumps(body).encode('utf-8'), {'X-Token': token}), timeout=120)
            return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            return json.loads(e.read().decode('utf-8'))
    m = re.search(r'<pre id="probe">(\{.*?)</pre>', page_dom(base), re.S)
    r = json.loads(__import__('html').unescape(m[1])) if m else {}
    check('總覽：提醒還沒試玩，試玩卡片有顯示', '還沒試玩' in r.get('next', '') and r.get('card') is False and '方塊版' in r.get('now', ''), r)
    check('意見草稿：自動存，重新整理後還在', r.get('saved') == '草稿已存' and r.get('kept') == '敵人太快' and O.play_draft().read_text('utf-8') == '敵人太快', r)
    check('開始做模型的確認視窗多一行提醒；設定頁可以關', '還沒試玩' in r.get('hint', '') and '提醒我先試玩' in r.get('settings', '') and r.get('errors') == [], r)
    n = len(plays())
    job = api('/api/cmd', {'cmd': 'play'})
    check('介面開得起試玩視窗', job.get('started') and wait_for(lambda: len(plays()) > n, 90), job)
    j = api('/api/job?since=0')
    check('試玩標成「只是開視窗」', [x['view'] for x in j['jobs'] if x['running']] == [True], j)
    check('已經開著就不再開一個', '已經開著' in api('/api/cmd', {'cmd': 'play'}).get('error', ''))
    g2 = api('/api/cmd', {'cmd': 'gates'})
    check('玩的時候可以開始別的工作', g2.get('started'), g2)
    wait_for(lambda: not any(x['running'] and not x['view'] for x in api('/api/job?since=0')['jobs']), 240)
    v = api('/api/overview')['playtest']['now']
    r = api('/api/cmd', {'cmd': 'playtest', 'verdict': 'good', 'version': v['id']})
    check('玩的時候按「好玩，收下」：收進 main', r.get('rc') == 0 and api('/api/overview')['playtest']['now']['merged'], r)
    check('停止試玩：關掉視窗', api('/api/job/stop', {'id': job['id']}).get('stopped') and wait_for(lambda: not any(x['running'] for x in api('/api/job?since=0')['jobs']), 30))
    check('執行紀錄認得試玩', any(x['kind'] == 'playtest' for x in api('/api/runs')))
finally:
    kill(srv)
finish()
