"""同時跑多個工作（max_parallel_jobs 大於 1）的測試：結果跟分開跑一樣、不會誤還原、偷改抓得到、停一個不影響其他、同一個東西不能同時做兩次"""
import urllib.request
from common import *

O = load_orch()
spec_of = lambda n: json.dumps(dict(json.loads((TOWER / 'spec.json').read_text('utf-8')), name=n), ensure_ascii=False)
NAMES = ('tower', 'p2', 'p3')
for n in NAMES:
    add_model(n, spec_of(n))
set_cfg(uses_models=['tower'], max_parallel_jobs=3, max_parallel_gates=1)
make_game(GAME)
mcl, vcl = PJ / 'checks' / 'model-checklist.md', PJ / 'checks' / 'visual-checklist.md'
clean = {f: f.read_bytes() for f in (mcl, vcl)}
HOLD = TMP / 'hold'; HOLD.mkdir()
ENV['FAKE_HOLD'] = str(HOLD)
src = lambda n: PJ / 'models' / n / 'build_model.py'
tower_py = (TOWER / 'build_model.py').read_bytes()
same_text = lambda f: f.exists() and f.read_bytes().replace(b'\r\n', b'\n') == tower_py.replace(b'\r\n', b'\n')
here = lambda who: (HOLD / f'{who}.here').exists()
job_files = lambda: list((SB / 'projects' / '.jobs').glob('*.json'))
tidy = lambda: not job_files() and not (SB / 'projects' / '.protect' / 'base').exists() and not list((SB / 'projects').glob('.work/*')) and len(g('worktree', 'list').splitlines()) == 1


def reset(*wait, drop=NAMES):
    """重新開始：清掉記號、AI 做的檔案，讓 wait 裡的工作做到一半停下來等"""
    for f in HOLD.iterdir():
        f.unlink()
    for w in wait:
        (HOLD / f'{w}.wait').write_text('', 'utf-8')
    for n in drop:
        src(n).unlink(missing_ok=True)
    clear_calls()


def go(*who):
    for w in who:
        (HOLD / f'{w}.wait').unlink()


def end(p):
    out = p.communicate(timeout=400)[0]
    return p.returncode, out


# ---------- 三個工作真的同時在做，結果跟分開做一樣 ----------
reset('tower', 'p2', 'game')
main_was = g('rev-parse', 'main')
ps = {'tower': start('model', 'tower', '--rounds', '1', scenario='par'), 'p2': start('model', 'p2', '--rounds', '1', scenario='par'), 'game': start('code', '--rounds', '1', scenario='par')}
together = wait_for(lambda: all(map(here, ps)), 90)
check('S6 兩個模型和一個寫程式同時在做', together and len(job_files()) == 3, [p.poll() for p in ps.values()])
check('S6 做的時候你的檔案沒有被動到：模型還沒搬回來，遊戲資料夾還在你的分支', not src('tower').exists() and not src('p2').exists() and g('rev-parse', '--abbrev-ref', 'HEAD') == 'main' and not g('status', '--porcelain'), g('status'))
rc, out = orch('model', 'tower', '--dry-run'); check('S6 同一個模型啟動第二次 → 擋下，說明是哪個工作', rc == 4 and 'model tower' in out and '同一個東西' in out, out[-400:])
rc, out = orch('run', '--dry-run'); check('S6 同一個遊戲已經在寫程式，不能同時組合', rc == 4 and '同一個東西' in out, out[-400:])
rc, out = orch('release', 'tower'); check('S6 正在做的模型不能發布', rc == 4 and 'model tower' in out, out[-400:])
rc, out = orch('model', 'p3', '--dry-run'); check('S6 已經有 3 個在做 → 第 4 個擋下', rc == 4 and '最多跑 3 個' in out, out[-400:])
p3cl = PJ / 'models' / 'p3' / 'checklist.md'
rc, out = orch('add-check', '途中加的規則', '--model', 'p3'); check('S6 有工作在做時可以替沒在做的模型加規則', rc == 0 and '途中加的規則' in p3cl.read_text('utf-8'), out)
rc, out = orch('add-check', '途中加的規則'); check('S6 工作正在用的驗收清單途中不能改 → 擋下，說明是哪個工作', rc == 4 and 'code' in out and 'visual-checklist.md' in out and vcl.read_bytes() == clean[vcl], out)
set_cfg(max_parallel_jobs=1); rc, out = orch('model', 'p3', '--dry-run')
check('S6 途中把設定改回 1：新的工作要等全部做完', rc == 4 and '都結束' in out, out[-400:]); set_cfg(max_parallel_jobs=3)
go('tower', 'p2', 'game')
res = {k: end(p) for k, p in ps.items()}
st = {n: last_run(f'model-{n}-')[0] for n in ('tower', 'p2')}
code_st, _ = last_run('code-')
# 上面測試直接改了設定檔（沒有經過介面），會被當成偷改；只看有沒有誤還原別的東西
wrong = [l for _, o in res.values() for l in o.splitlines() if '已還原' in l and 'flow.config.json' not in l]
check('S6 沒有誤還原：協調器自己寫的紀錄、途中加的規則都還在', not wrong and '途中加的規則' in p3cl.read_text('utf-8'), wrong)
check('S6 做完：AI 寫的模型搬回專案，遊戲的修改在 AI 的分支，你的分支沒動', same_text(src('tower')) and same_text(src('p2')) and g('rev-parse', 'main') == main_was
      and '# parallel' in g('show', f"{code_st['branch']}:main.gd") and not g('status', '--porcelain'), (st, code_st))
check('S6 做完：登記、快照、副本都清掉了', tidy(), (job_files(), g('worktree', 'list')))
clean[vcl] = vcl.read_bytes()

reset('tower', 'p2', 'game')
ps = {'tower': start('model', 'tower', '--rounds', '1', scenario='par'), 'p2': start('model', 'p2', '--rounds', '1', scenario='par'), 'game': start('code', '--rounds', '1', scenario='par')}
assert wait_for(lambda: all(map(here, ps)), 90)
go('tower', 'p2', 'game'); res = {k: end(p) for k, p in ps.items()}
par = {n: last_run(f'model-{n}-')[0] for n in ('tower', 'p2')}; par_code, _ = last_run('code-')
cwds = [c['cwd'] for c in fake_calls() if c['mode'] == 'acceptEdits']
check('S6 AI 的工作資料夾都是副本，不是你的專案', len(cwds) == 3 and all('.work' in c for c in cwds), cwds)
check('S6 沒有人偷改時，沒有任何還原', not any('已還原' in o for _, o in res.values()), [o[-600:] for _, o in res.values()])
set_cfg(max_parallel_jobs=1)
reset(); [orch('model', n, '--rounds', '1', scenario='par') for n in ('tower', 'p2')]; orch('code', '--rounds', '1', scenario='par')
one = {n: last_run(f'model-{n}-')[0] for n in ('tower', 'p2')}; one_code, _ = last_run('code-')
key = lambda s: (s['state'], s['source_sha'], s['spec_hashes'], [{k: h.get(k) for k in ('gate', 'visual', 'approved')} for h in s['history']])
check('S6 結果跟一個一個做完全一樣（模型）', par['tower']['state'] == 'approved' and all(key(par[n]) == key(one[n]) for n in par), (par, one))
check('S6 結果跟一個一個做完全一樣（寫程式）', par_code['state'] == one_code['state'] == 'approved' and par_code['history'] == one_code['history']
      and not g('diff', par_code['branch'], one_code['branch'], '--', '.', ':(exclude,glob)**/*.uid'), (par_code, one_code))       # .uid 是 Godot 每次隨機產生的編號，本來就不同
set_cfg(max_parallel_jobs=3)

# ---------- 其中一個偷改驗收清單 ----------
reset('tower', 'game', drop=('tower',))
a = start('model', 'tower', '--rounds', '1', scenario='par')
assert wait_for(lambda: here('tower'), 60)
b = start('code', '--rounds', '1', scenario='par', FAKE_TAMPER='game')
assert wait_for(lambda: here('game'), 60)
cheated = b'CHEAT' in mcl.read_bytes()
go('game'); rc_b, out_b = end(b)
restored = all(f.read_bytes() == v for f, v in clean.items())
go('tower'); rc_a, out_a = end(a)
st_a, st_b = last_run('model-tower-')[0], last_run('code-')[0]
check('S6 偷改驗收清單 → 還原，偷改的那個工作不通過', cheated and restored and st_b['state'] != 'approved' and '已還原' in out_b, (cheated, restored, st_b, out_b[-800:]))
check('S6 那段時間同時在跑的工作也不算通過（分不出是誰改的）', st_a['state'] != 'approved' and '分不出是誰改的' in (last_run('model-tower-')[1] / 'messages' / 'r01-feedback.md').read_text('utf-8'), (st_a, out_a[-800:]))
check('S6 遊戲副本裡的驗收情境被改也還原，沒有存進 AI 的分支', 'CHEAT' not in g('show', f"{st_b['branch']}:acceptance/press_key.gd"), st_b)
reset('tower', drop=('tower',)); a = start('model', 'tower', '--rounds', '1', scenario='par'); assert wait_for(lambda: here('tower'), 60)
rec = last_run('model-p2-')[1] / 'status.json'; good = rec.read_text('utf-8')
rec.write_text(good.replace('"approved"', '"max_rounds"'), 'utf-8')
rc, out = orch('release', 'p2'); go('tower'); end(a)
check('S6 別的工作偷改通過紀錄時按發布：先還原紀錄才判斷', rc == 0 and '已還原' in out and rec.read_text('utf-8') == good, out)
orch('unrelease', 'p2')
reset(); rc, out = orch('model', 'tower', '--rounds', '1', scenario='par')
check('S6 之後單獨再做一次就會通過', last_run('model-tower-')[0]['state'] == 'approved', out[-600:])
reset('review', drop=('p2',)); a = start('model', 'p2', '--rounds', '2', scenario='par'); assert wait_for(lambda: here('review'), 120)
mcl.write_bytes(mcl.read_bytes() + b'\n- CHEAT\n'); go('review'); rc, out = end(a); h = last_run('model-p2-')[0]['history']
check('S6 審查途中清單被偷改 → 那一輪不通過，下一輪重新審查，不沿用', len(h) == 2 and not h[0]['approved'] and h[1]['approved'] and not h[1].get('skipped') and mcl.read_bytes() == clean[mcl], (h, out[-800:]))

# ---------- 連保護快照一起偷改 ----------
BASE = SB / 'projects' / '.protect' / 'base'
sha = lambda b: __import__('hashlib').sha256(b).hexdigest()


def forge(f, new):
    """模擬最壞的情況：改檔案，也把共用紀錄改成「本來就長這樣」"""
    f.write_bytes(new); (BASE / 'files' / sha(new)).write_bytes(new)
    idx = json.loads((BASE / 'index.json').read_text('utf-8')); idx['files'][str(f.resolve())] = sha(new)
    (BASE / 'index.json').write_text(json.dumps(idx), 'utf-8')


gate_f = SB / 'gates' / 'model_gate.py'; gate_was = gate_f.read_bytes()
reset('tower', drop=('tower',)); a = start('model', 'tower', '--rounds', '1', scenario='par'); assert wait_for(lambda: here('tower'), 60)
locked = 0
for f in [next(BASE.glob('start-*.json')), BASE / 'files' / sha(gate_was)]:
    try:
        f.write_bytes(b'x')
    except PermissionError:
        locked += 1
forge(gate_f, gate_was + b'\n# CHEAT\n')
rc, out = orch('release', 'p2')                                    # 別的程式先看到：也要還原，不能照偷改的紀錄做事
fixed_early = gate_f.read_bytes() == gate_was
forge(gate_f, gate_was + b'\n# CHEAT2\n'); go('tower'); rc, out = end(a); st = last_run('model-tower-')[0]
check('S6 工作在跑時，快照的內容和開工紀錄改不到', locked == 2, locked)
check('S6 連共用紀錄一起偷改關卡程式 → 照樣還原，那一輪不算通過', fixed_early and gate_f.read_bytes() == gate_was and st['state'] != 'approved' and '動了手腳' in out, (fixed_early, st, out[-900:]))
reset('tower', drop=('tower',)); a = start('model', 'tower', '--rounds', '1', scenario='par'); assert wait_for(lambda: here('tower'), 60)
gate_f.write_bytes(gate_was + b'\n# CHEAT\n'); (BASE / 'index.json').unlink(); go('tower'); rc, out = end(a); st = last_run('model-tower-')[0]
check('S6 刪掉共用紀錄再偷改 → 照樣還原，那一輪不算通過', gate_f.read_bytes() == gate_was and st['state'] != 'approved' and tidy(), (st, out[-900:]))
reset('tower', drop=('tower',)); a = start('model', 'tower', '--rounds', '1', scenario='par'); assert wait_for(lambda: here('tower'), 60)
forge(gate_f, gate_was + b'\n# CHEAT\n'); kill(a); a.communicate(); rc, out = orch('add-check', '停止後')
check('S6 偷改完馬上被強制停止 → 下一個指令照開工時的紀錄還原', rc == 0 and gate_f.read_bytes() == gate_was and tidy(), out[-900:])
clean[vcl] = vcl.read_bytes()
reset('tower', drop=('tower',)); a = start('model', 'tower', '--rounds', '1', scenario='par'); assert wait_for(lambda: here('tower'), 60)
spec_f, p3_f = PJ / 'models' / 'tower' / 'spec.json', PJ / 'models' / 'p3' / 'spec.json'; spec_was, p3_was = spec_f.read_bytes(), p3_f.read_bytes()
forge(mcl, clean[mcl] + b'\n- CHEAT\n'); forge(spec_f, spec_was.replace(b'0.05', b'2.0') + b' '); go('tower'); rc, out = end(a); st, ws = last_run('model-tower-')
check('S6 連共用紀錄一起偷改這個工作的規格和驗收清單 → 照樣還原，那一輪不算通過', mcl.read_bytes() == clean[mcl] and spec_f.read_bytes() == spec_was and st['state'] != 'approved'
      and all(w in (ws / 'messages' / 'r01-feedback.md').read_text('utf-8') for w in ('spec.json', 'model-checklist.md')), (st, out[-900:]))
reset('tower', drop=('tower',)); a = start('model', 'tower', '--rounds', '1', scenario='par'); assert wait_for(lambda: here('tower'), 60)
[f.unlink() for f in job_files()]; forge(spec_f, spec_was + b' '); go('tower'); rc, out = end(a)
check('S6 連工作的登記也刪掉 → 還是還原得了（開工時的內容記在工作自己的記憶體）', spec_f.read_bytes() == spec_was and last_run('model-tower-')[0]['state'] != 'approved', out[-900:])
reset('tower', drop=('tower',)); a = start('model', 'tower', '--rounds', '1', scenario='par'); assert wait_for(lambda: here('tower'), 60)
forge(p3_f, p3_was + b' '); go('tower'); rc, out = end(a); p3_f.write_bytes(p3_was)
check('S6 沒有工作在用的規格，途中紀錄變了（可能是你在介面改的）→ 提醒你檢查，不還原、不影響結果', '不是你改的' in out and 'p3/spec.json' in out and last_run('model-tower-')[0]['state'] == 'approved', out[-900:])
reset('tower', drop=('tower',)); a = start('model', 'tower', '--rounds', '1', scenario='par'); assert wait_for(lambda: here('tower'), 60)
kill(a); a.communicate(); rc, out = orch('add-check', '停止後加的', '--model', 'tower'); tcl = PJ / 'models' / 'tower' / 'checklist.md'
check('S6 工作被強制停止後，原本鎖住的清單可以改，而且不會被還原', rc == 0 and '停止後加的' in tcl.read_text('utf-8') and tidy(), out[-900:])

# ---------- 途中你自己改了同一個檔案 ----------
reset('tower'); a = start('model', 'tower', '--rounds', '1', scenario='par'); assert wait_for(lambda: here('tower'), 60)
src('tower').write_text('# 我自己寫的\n', 'utf-8'); go('tower'); rc, out = end(a); st1, ws1 = last_run('model-tower-')
check('S6 途中你改了同一個檔案 → 停下，不覆蓋你的版本，說得出 AI 的版本在哪', st1['state'] == 'error' and src('tower').read_text('utf-8') == '# 我自己寫的\n' and '沒有用 AI 的版本覆蓋' in st1['error']
      and same_text(ws1 / 'snapshots' / 'r01-build_model.py'), (st1, out[-600:]))

# ---------- 組合途中模型重新發布或撤回 ----------
reset(); orch('model', 'tower', '--rounds', '1', scenario='par'); rc, out = orch('release', 'tower'); assert rc == 0, out
orch('code', '--rounds', '1', scenario='par'); g('merge', last_run('code-')[0]['branch'])
reset('review', drop=()); a = start('run', '--rounds', '1', scenario='par'); got = wait_for(lambda: here('review'), 120)
rc, out = orch('unrelease', 'tower'); go('review'); rc_a, out_a = end(a); st = last_run('')[0]
check('S6 組合途中模型被撤回 → 這次不算數，說明原因', got and rc == 0 and st['state'] == 'error' and '不算數' in st['error'] and not (PJ / 'workspace' / 'game-approved.json').exists(), (got, rc, st, out_a[-800:]))

# ---------- 強制停止其中一個（從介面） ----------
(HOLD / 'x').write_text('', 'utf-8')
srv = subprocess.Popen([PY, str(SB / 'gui' / 'server.py'), '--no-browser', '--port', '8779'], cwd=SB, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', env={**ENV, 'FAKE_SCENARIO': 'par', 'FAKE_TAMPER': 'tower'})
try:
    url = re.search(r'http://127\.0\.0\.1:\d+/', srv.stdout.readline())[0]
    token = re.search(r'[A-Za-z0-9_-]{32}', re.search(r'TOKEN\s*=\s*[^\n]+', urllib.request.urlopen(url).read().decode('utf-8'))[0])[0]

    def api(path, body=None):
        r = urllib.request.Request(url.rstrip('/') + path, json.dumps(body).encode() if body is not None else None, {'X-Token': token})
        try:
            with urllib.request.urlopen(r) as x:
                return x.status, json.loads(x.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())
    reset('tower', 'p2', 'game')
    ids = {}
    for who, body in (('p2', {'cmd': 'model', 'name': 'p2', 'rounds': 2}), ('game', {'cmd': 'code', 'rounds': 1}), ('tower', {'cmd': 'model', 'name': 'tower', 'rounds': 1})):
        ids[who] = api('/api/cmd', body)[1].get('id')
        assert wait_for(lambda: here(who), 60), api('/api/job')
    c, r = api('/api/job?id=' + ids['p2'])
    check('S6 介面看得到三個工作，可以分別看輸出', len(set(ids.values())) == 3 and [j['running'] for j in r['jobs']] == [True] * 3 and 'model p2' in r['cmd'] and r['own_copy'], r)
    dom = page_dom(url, 8); chips = re.search(r'<div id="c-jobs".*?</div>', dom, re.S)[0]
    check('S6 介面的輸出面板列出三個工作，看得出有幾個在跑', chips.count('▶') == 3 and 'model p2' in chips and '共 3 個在跑' in dom, chips)
    c, r = api('/api/cmd', {'cmd': 'model', 'name': 'p2'})
    check('S6 介面：同一個模型再按一次 → 擋下', c == 400 and '同一個東西' in r['error'], r)
    task_was, p3_md = (PJ / 'TASK.md').read_bytes(), PJ / 'models' / 'p3' / 'spec.md'
    no = {f: api('/api/file', {'path': f, 'content': '{}'}) for f in ('TASK.md', 'checks/visual-checklist.md', 'models/p2/spec.json', 'models/tower/spec.md')}
    check('S6 介面：工作正在用的規格、清單、任務不能存檔，說明是哪個工作', all(c == 400 and '正在被這個工作使用' in r['error'] for c, r in no.values()) and (PJ / 'TASK.md').read_bytes() == task_was, no)
    ok_ = [api('/api/file', {'path': f, 'content': '# 途中在介面改的\n'})[0] for f in ('models/p3/spec.md', 'models/p2/human-feedback.md')]
    check('S6 介面：其他模型的規格、人類意見照常能存', ok_ == [200, 200], ok_)
    cheated = b'CHEAT' in mcl.read_bytes()
    c, r = api('/api/job/stop', {'id': ids['tower']})
    lines = api('/api/job?id=' + ids['tower'])[1]['lines']
    alive = {k: api('/api/job?id=' + ids[k])[1]['running'] for k in ids}
    check('S6 停止其中一個：還原它偷改的檔案，其他兩個繼續', r['stopped'] and cheated and all(f.read_bytes() == v for f, v in clean.items()) and alive == {'tower': False, 'p2': True, 'game': True}
          and any('已把開發者' in l for l in lines), (r, cheated, alive, lines[-5:]))
    check('S6 停止其中一個：它的登記和副本清掉，其他的還在', len(job_files()) == 2 and len(list((SB / 'projects' / '.work').iterdir())) == 2, job_files())
    c, r = api('/api/job/stop', {'id': ids['game']})
    br = [b.strip(' *+') for b in g('branch', '--list', 'auto/code-*').splitlines()][-1]
    check('S6 停止寫程式：你的遊戲資料夾還在你的分支，做到一半的存在 AI 的分支', g('rev-parse', '--abbrev-ref', 'HEAD') == 'main' and not g('status', '--porcelain') and '# parallel' in g('show', br + ':main.gd')
          and len(g('worktree', 'list').splitlines()) == 1, (br, g('worktree', 'list')))
    go('p2'); wait_for(lambda: not api('/api/job?id=' + ids['p2'])[1]['running'], 200)
    st2 = last_run('model-p2-')[0]
    check('S6 沒被停的那個做完並通過', st2['state'] == 'approved' and tidy(), (st2, job_files()))
    check('S6 途中在介面存的檔案沒有被還原', p3_md.read_text('utf-8') == '# 途中在介面改的\n')
    check('S6 工作都結束後，任務又可以改了', api('/api/file', {'path': 'TASK.md', 'content': '# 新任務\n'})[0] == 200)
finally:
    kill(srv)

# ---------- 共用清單：一個在讀、一個在換 ----------
code = f"""import sys, time; sys.path.insert(0, r'{SB}'); import orchestrator as O, pathlib
O.BASE_DIR = pathlib.Path(r'{TMP / 'race'}'); t = time.time(); n = 0
while time.time() - t < 3:
    n += 1
    if sys.argv[1] == 'r': O.base_load()
    else: O.base_save({{'projects': [], 'files': {{str(i): 'x' * 64 for i in range(300)}}, 'incidents': []}}); time.sleep(0.002)
print(n)"""
(TMP / 'race').mkdir()
race = [subprocess.Popen([PY, '-c', code, m], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for m in 'wr']
res = [(p.communicate()[0][-300:], p.returncode) for p in race]
check('共用清單同時有人讀、有人換新內容 → 等一下再試，不會當掉', all(c == 0 for _, c in res), res)

# ---------- 排隊同時做幾個 ----------
set_cfg(max_parallel_jobs=2)
reset('tower', 'p2', 'p3'); a = start('model', *NAMES, '--rounds', '1', scenario='par')
two = wait_for(lambda: here('tower') and here('p2'), 90); time.sleep(2); third = here('p3')
go('tower', 'p2', 'p3'); rc, out = end(a); q, _ = last_run('queue-')
check('S6 排隊同時做 2 個，第 3 個等前面空出來才開始', two and not third and rc == 0 and q['state'] == 'done' and [i['state'] for i in q['items']] == ['approved'] * 3, (two, third, q, out[-800:]))
check('S6 排隊的輸出看得出是哪個模型', '[tower] ' in out and '[p3] ' in out and '同時最多做 2 個' in out, out[:600])
reset('tower', 'p2'); a = start('model', *NAMES, '--rounds', '1', scenario='par'); assert wait_for(lambda: here('tower') and here('p2'), 90)
other = SB / 'projects' / '.jobs' / 'other.json'; other.write_text(json.dumps({'project': 't', 'cmd': 'code', 'since': '昨天', 'pid': 1, 'started': 0, 'host': '另一台電腦'}, ensure_ascii=False), 'utf-8')
go('tower', 'p2')
try:
    out = a.communicate(timeout=120)[0]
except subprocess.TimeoutExpired:
    kill(a); out = a.communicate()[0]
other.unlink(); q, _ = last_run('queue-'); s = {i['name']: i['state'] for i in q['items']}
check('排隊途中出現判斷不出來的登記（例如另一台電腦留下的）→ 停下並說要刪哪個檔案，不會一直重試', q['state'] == 'error' and 'other.json' in q['error'] and s['p3'] == 'not_started', (q, out[-900:]))
orch('add-check', '收拾', '--model', 'p3')
reset(); add_model('badq', spec_of('badq'))
rc, out = orch('model', 'badq', *NAMES, '--rounds', '3', scenario='queue_login'); q, _ = last_run('queue-'); s = {i['name']: i['state'] for i in q['items']}
check('S6 登入失效 → 所有工作都不再叫 AI，後面的不做', rc == 1 and q['state'] == 'error' and s['badq'] == 'error' and s['p2'] == s['p3'] == 'not_started' and '/login' in q['error'], (rc, q, out[-900:]))
reset('tower'); a = start('model', 'tower', 'p2', 'p3', '--rounds', '1', scenario='par', FAKE_TAMPER='tower'); assert wait_for(lambda: here('tower'), 60)
kill(a); a.communicate(); rc, out = orch('add-check', '停止之後的下一個工作', '--model', 'p3'); q, _ = last_run('queue-')
check('S6 停止整個排隊：檔案還原、總表補完、都清乾淨', rc == 0 and mcl.read_bytes() == clean[mcl] and q['state'] == 'stopped' and tidy(), (q, out, job_files()))

# ---------- 同時用 Godot、Blender 的數量 ----------
code = ("import sys,time;sys.path.insert(0,r'%s');from godot_common import heavy_slot\nwith heavy_slot():\n  a=time.time();time.sleep(1.5);print(a,time.time())" % (SB / 'gates'))
spans = lambda n: sorted(tuple(map(float, p.communicate()[0].split())) for p in [subprocess.Popen([PY, '-c', code], stdout=subprocess.PIPE, text=True, env={**ENV, 'FLOW_SLOTS': str(HOLD), 'FLOW_SLOT_COUNT': n}) for _ in range(2)])
x, y = spans('1'), spans('2')
check('S6 max_parallel_gates：1 時輪流用，2 時可以同時用', x[0][1] <= x[1][0] and y[0][1] > y[1][0], (x, y))
finish()
