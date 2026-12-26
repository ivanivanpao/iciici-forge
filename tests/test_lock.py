"""工作鎖：同一時間只准跑一個工作；當掉留下的鎖會自動清掉並還原檔案。不跑 Godot、Blender 的關卡。
全部在暫存副本裡進行，只會結束這個測試自己啟動的假工作"""
from common import *

O = load_orch()
add_model('axe', spec_json('axe', [-1, -1, -1], [1, 1, 1]))
add_model('m2', spec_json('m2', [-1, -1, -1], [1, 1, 1]), project=SB / 'projects' / 't2')
shutil.copy(CFG_FILE, SB / 'projects' / 't2' / 'flow.config.json')
mcl = PJ / 'checks' / 'model-checklist.md'
mcl_before = mcl.read_bytes()
LOCK = SB / 'projects' / '.lock'


def slow_job():
    """啟動一個工作，等假開發者偷改清單後停在那裡"""
    clear_calls()
    p = start('model', 'axe', '--rounds', '1', scenario='model_slow')
    assert wait_for(lambda: mcl.read_bytes() != mcl_before), p.poll()
    return p


# ---------- 有工作在跑：第二個全部被擋 ----------
p = slow_job()
try:
    n = len(fake_calls())
    info = json.loads(LOCK.read_text('utf-8'))
    check('S2 鎖：記下專案、指令、程序編號、開始時間', info['project'] == 't' and info['cmd'] == 'model axe' and info['pid'] and info['started'] and info['since'], info)
    for a in (('model', 'axe'), ('model', 'm2', '--project', 't2'), ('code',), ('run',), ('gates',), ('release', 'axe'), ('unrelease', 'axe'), ('add-check', 'x'), ('use', 't2'), ('new-project', 'zz')):
        rc, out = orch(*a)
        check(f"S2 鎖：工作在跑時從終端機啟動 {' '.join(a)} → 擋下，說明是哪個工作", rc == 4 and '做模型 axe' in out and info['since'] in out, (rc, out[-300:]))
    check('S2 鎖：被擋下的都沒有叫 AI、沒有動到檔案', len(fake_calls()) == n and mcl.read_bytes() != mcl_before and not (SB / 'projects' / 'zz').exists())
    rc, out = orch('status')
    check('S2 鎖：status 不受影響', rc == 0, out)
    snap = SB / 'projects' / '.protect' / 'snapshot'


    def blocked(f):
        """別的程式想改、想刪、想換掉都不行"""
        n_ = 0
        for act in (lambda: f.write_bytes(b'CHEAT'), f.unlink, lambda: os.replace(LOG, f), lambda: f.rename(f.with_name('x'))):
            try:
                act()
            except PermissionError:
                n_ += 1
        return n_ == 4
    files_ = [snap / 'manifest.json', *(snap / 'files').iterdir()]
    check('工作在跑時，保護快照的每個檔案都改不到、刪不掉、換不掉', len(files_) > 20 and all(map(blocked, files_)), len(files_))
    try:
        snap.rename(snap.with_name('moved')); moved = True
    except PermissionError:
        moved = False
    check('工作在跑時，整個快照資料夾也搬不走', not moved)
finally:
    kill(p); p.communicate()

# ---------- 強制結束後：下一個工作自動清鎖、還原、開始 ----------
check('S2 鎖：強制結束後，鎖和偷改過的清單都還在', LOCK.exists() and mcl.read_bytes() != mcl_before)
rc, out = orch('add-check', '新規則')
check('S2 鎖：下一個工作清掉舊鎖、先還原檔案，再開始', rc == 0 and '鎖' in out and mcl.read_bytes() == mcl_before and not LOCK.exists()
      and '新規則' in (PJ / 'checks' / 'visual-checklist.md').read_text('utf-8'), out[-500:])


# ---------- 各種留下的鎖 ----------
def put_lock(**kw):
    d = {'pid': os.getpid(), 'started': O.proc_state(os.getpid())[1], 'host': O.platform.node(), 'project': 't', 'cmd': 'model axe', 'since': '2026-01-01 00:00:00', **kw}
    LOCK.write_text(json.dumps(d), 'utf-8')


put_lock(started='1')
rc, out = orch('add-check', 'a')
check('S2 鎖：編號被別的程式拿去用（啟動時間對不上）→ 判定是舊鎖', rc == 0 and not LOCK.exists(), out)
put_lock()
rc, out = orch('add-check', 'a')
check('S2 鎖：編號和啟動時間都對 → 還在跑，擋下', rc == 4 and LOCK.exists(), out)
rc, out = orch('import', 'axe', 'nope.glb', '--list-clips')
check('只列出動作（import --list-clips）不改東西：工作在跑時也能用', rc == 3 and '沒有匯入' in out, (rc, out))
put_lock(host='別台電腦')
rc, out = orch('add-check', 'a')
check('S2 鎖：別台電腦留下的 → 判斷不出來，不清，請你確認', rc == 4 and '別台電腦' in out and '.lock' in out and LOCK.exists(), out)
LOCK.write_text('壞掉', 'utf-8')
rc, out = orch('add-check', 'a')
check('S2 鎖：內容讀不懂 → 不清，請你確認', rc == 4 and LOCK.exists() and 'Traceback' not in out, out)
LOCK.unlink()

# ---------- 同時搶 ----------
ps = [start('add-check', f'同時{i}') for i in range(6)]
outs = [(p.communicate(timeout=120)[0], p.returncode) for p in ps]
vc = (PJ / 'checks' / 'visual-checklist.md').read_text('utf-8')
check('S2 鎖：同時啟動六個，每一個不是完整做完就是被擋，沒有當掉', all(rc in (0, 4) for _, rc in outs) and sum(rc == 0 for _, rc in outs) >= 1
      and all((f'同時{i}' in vc) == (outs[i][1] == 0) for i in range(6)) and not LOCK.exists(), outs)
put_lock(started='1')                                      # 舊鎖：同時判定的人只能有一個清掉並拿到
code = ("import sys, time; sys.path.insert(0, '.'); import orchestrator as O\n"
        "try:\n    with O.JobLock('t'): print('GOT', flush=True); time.sleep(5)\nexcept O.LockBusy: print('BUSY')")
ps = [subprocess.Popen([PY, '-c', code], cwd=SB, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', env=ENV) for _ in range(6)]
outs = [p.communicate(timeout=120)[0] for p in ps]
check('S2 鎖：六個同時碰到舊鎖，只有一個拿到', sum('GOT' in o for o in outs) == 1 and sum('BUSY' in o for o in outs) == 5, outs)

# ---------- 逾時：連同它開的子程序一起結束 ----------
set_cfg(agent_timeout_sec=5); clear_calls(); t0 = time.time()
rc, out = orch('model', 'axe', '--rounds', '1', scenario='model_slow'); used = time.time() - t0
_, ws = last_run('model-axe-')
check('AI 逾時 → 時間到就真的停下（不會等它自己結束），偷改的清單有還原', used < 60 and '逾時 5 秒' in (ws / 'messages' / 'r01-dev.md').read_text('utf-8') and 'CHEAT' not in mcl.read_text('utf-8'), (used, out[-600:]))
import godot_common as GC
loop = TMP / 'loop'; loop.mkdir(); (loop / 'project.godot').write_text('config_version=5\n', 'utf-8')
(loop / 'loop.gd').write_text('extends SceneTree\nfunc _init() -> void:\n\twhile true:\n\t\tFileAccess.open("res://beat.txt", FileAccess.WRITE).store_string(str(Time.get_ticks_msec()))\n\t\tOS.delay_msec(100)\n', 'utf-8')
t0 = time.time(); r = GC.run_godot(loop, ['--script', 'loop.gd'], loop / 'x.log', timeout=8); used = time.time() - t0
beat = (loop / 'beat.txt').read_text('utf-8'); time.sleep(1.5)
check('Godot 裡的遊戲停不下來 → 時間到就真的結束，沒有留在背景', used < 30 and not r['ok'] and '逾時' in r['errors'][0] and beat and (loop / 'beat.txt').read_text('utf-8') == beat, (used, r))
set_cfg(agent_timeout_sec=120)

# ---------- Godot 匯入時自己當掉 ----------
# 假的 Godot：照 plan.txt 一次做一件事。crash＝記憶體弄壞的回傳碼、bad＝真的匯入錯誤、other＝別種當掉、ok＝正常
fg = TMP / 'fakegodot'; fg.mkdir()
(fg / 'fg.py').write_text("""import ctypes, pathlib, sys
f = pathlib.Path(__file__).with_name('plan.txt'); todo = f.read_text().split(); f.write_text(' '.join(todo[1:]))
do = todo[0]
print('ERROR: res://a.png 讀不到' if do == 'bad' else do, flush=True)
ctypes.windll.kernel32.ExitProcess({'crash': 0xC0000374, 'other': 0xC0000005, 'bad': 1}.get(do, 0))
""", 'utf-8')
(fg / 'godot.cmd').write_text('@"%FAKE_PY%" "%~dp0fg.py" %*\r\n', 'ascii')


def fake_import(plan, args=('--import',)):
    (fg / 'plan.txt').write_text(plan); GC.NOTES.clear()
    was, os.environ['GODOT'] = os.environ['GODOT'], str(fg / 'godot.cmd')
    try:
        r = GC.run_godot(fg, list(args), fg / 'import.log')
    finally:
        os.environ['GODOT'] = was
    return r['ok'], (fg / 'plan.txt').read_text(), len(GC.NOTES), r['errors']


check('Godot 匯入時當掉一次 → 重試後通過，有留下說明和當掉那次的紀錄', fake_import('crash ok ok')[:3] == (True, 'ok', 1) and (fg / 'import.crash.log').exists())
r = fake_import('crash crash ok'); check('連續當掉兩次 → 只重試一次，照樣不過', r[:2] == (False, 'ok') and str(GC.HEAP_CRASH) in r[3][0], r)
r = fake_import('crash bad ok'); check('重試後出現真正的匯入錯誤 → 不過', r[:2] == (False, 'ok') and any('a.png' in e for e in r[3]), r)
r = fake_import('bad ok'); check('真正的匯入錯誤 → 不重試', r[:3] == (False, 'ok', 0), r)
r = fake_import('other ok'); check('別種當掉 → 不重試', r[:3] == (False, 'ok', 0), r)
r = fake_import('crash ok', ('--quit-after', '1')); check('不是匯入（例如開機、情境測試）時當掉 → 不重試，遊戲的問題不會被蓋掉', r[:3] == (False, 'ok', 0), r)

# ---------- 自動清掉沒收尾的暫存資料夾 ----------
tdir = (TMP / 'systemp').resolve(); tdir.mkdir(); tenv = {'TEMP': str(tdir), 'TMP': str(tdir)}       # 用自己的暫存區，不碰真的
make = f"import sys, time; sys.path.insert(0, r'{SB / 'gates'}'); import godot_common as G; d = G.own_temp('flow-%s-', keep=%s); (d / 'x.txt').write_text('x'); print(d, flush=True); time.sleep(%s)"
made = lambda kind, keep=False: Path(subprocess.run([PY, '-c', make % (kind, keep, 0)], capture_output=True, text=True, env=dict(os.environ, **tenv)).stdout.strip())
names = [d.name for d in (GC.own_temp('flow-lab-') for _ in range(40)) if GC.drop_temp(d) or True]
check('暫存資料夾的名稱：開頭之後只有英數字（有底線的話，AI 抄路徑會抄錯而被擋下），而且不重複', all(re.fullmatch(r'flow-lab-[0-9a-f]{8}', n) for n in names) and len(set(names)) == 40, names[:3])
dead, kept, old = made('lab'), made('test', True), made('test', True)
os.utime(old / GC.TEMP_MARK, (time.time() - 2 * 86400,) * 2)
live_p = subprocess.Popen([PY, '-c', make % ('game', False, 60)], stdout=subprocess.PIPE, text=True, env=dict(os.environ, **tenv)); live = Path(live_p.stdout.readline().strip())
nomark = tdir / 'flow-game-nomark'; nomark.mkdir(); (nomark / 'mine.txt').write_text('x')
other = tdir / 'flow-other'; other.mkdir(); (other / GC.TEMP_MARK).write_text('{"by": "game-dev-flow"}')
fake_m = tdir / 'flow-lab-fake'; fake_m.mkdir(); (fake_m / GC.TEMP_MARK).write_text('{"by": "someone"}')
outside = TMP / 'outside'; outside.mkdir(); (outside / 'mine.txt').write_text('x'); (outside / GC.TEMP_MARK).write_text('{"by": "game-dev-flow"}')
link = tdir / 'flow-lab-link'; subprocess.run(['cmd', '/c', 'mklink', '/J', str(link), str(outside)], capture_output=True)
rc, out = orch('add-check', '清暫存', **tenv)
check('暫存：沒收尾的、放超過一天的測試副本 → 下一個工作開始時清掉，並說清了幾個', rc == 0 and not dead.exists() and not old.exists() and '清掉 2 個' in out, out[-500:])
check('暫存：正在用的、剛留下來查原因的 → 不清', (live / 'x.txt').exists() and (kept / 'x.txt').exists())
check('暫存：沒有記號、記號不對、名稱不對的 → 不碰', all(p.exists() for p in (nomark / 'mine.txt', other, fake_m)))
check('暫存：連結到別處的資料夾 → 不碰，裡面的檔案還在', link.exists() and (outside / 'mine.txt').exists() and (outside / GC.TEMP_MARK).exists())
kill(live_p); live_p.wait(); rc, out = orch('add-check', '再清一次', **tenv)
check('暫存：用完之後就會清', not live.exists() and '清掉 1 個' in out, out[-500:])

# ---------- 工具結束：它開的程式一起結束，連躲到背景的也是 ----------
BEAT = TMP / 'beat.txt'
bg = f"import os, time\nfor i in range(600):\n    open(r'{BEAT}', 'w').write(str(os.getpid()) + ' ' + str(time.time())); time.sleep(0.1)"


def beating():
    """躲在背景的程式還在不在：看它每 0.1 秒寫一次的檔案有沒有變"""
    a = BEAT.read_text(); time.sleep(1.5)
    return BEAT.read_text() != a


def only(p):
    """只結束協調器這一個程式，不管它開的（像工具當掉、從工作管理員結束）"""
    subprocess.run(['taskkill', '/F', '/PID', str(p.pid)], capture_output=True)


BEAT.unlink(missing_ok=True); clear_calls()
p = start('model', 'axe', '--rounds', '1', scenario='model_slow', FAKE_BG=bg); up = wait_for(BEAT.exists) and beating()
only(p); p.wait(30); time.sleep(1)
check('協調器自己被強制結束 → 它開的 AI、AI 留在背景的程式都一起結束', up and not beating(), up)
rc, out = orch('add-check', '再一次')
check('之後下一個工作照樣還原偷改的清單', rc == 0 and 'CHEAT' not in mcl.read_text('utf-8') and '上次中途被停止' in out, out[-600:])
spawn = f"import subprocess, sys; subprocess.Popen([sys.executable, '-c', {bg!r}], creationflags=0x8 | 0x200, stdin=-3, stdout=-3, stderr=-3)"
BEAT.unlink(); GC.run_tree([PY, '-c', spawn + "\nimport time; time.sleep(1.5)"], 60)
check('程式正常做完，但留了一個在背景 → 也一起結束', BEAT.exists() and not beating())
BEAT.unlink(); code = f"import sys; sys.path.insert(0, r'{SB / 'gates'}'); import godot_common as G; G.run_tree([sys.executable, '-c', {bg!r}], keep=%s)"
for keep in (True, False):
    BEAT.unlink(missing_ok=True); p = subprocess.Popen([PY, '-c', code % keep]); up = wait_for(BEAT.exists); only(p); p.wait(30); time.sleep(1); alive = beating()
    check('開給你看的視窗（keep）：工具結束也不會被關掉' if keep else '其他的：工具結束就關掉', up and alive == keep, (up, alive))
    if keep:
        subprocess.run(['taskkill', '/F', '/PID', BEAT.read_text().split()[0]], capture_output=True)
        check('（測試自己收掉那個視窗）', not beating())

BEAT.unlink(missing_ok=True); p = subprocess.Popen([PY, '-c', code.replace('G.run_tree', 'G.leash_self(); G.run_tree') % True]); up = wait_for(BEAT.exists); only(p); p.wait(30); time.sleep(1)
check('自動測試開的視窗（leash_self）：測試中斷就一起關掉，不會留在畫面上', up and not beating())

rc, out = orch('model', 'nope')
check('S2 鎖：工作出錯結束也會放掉鎖', rc != 0 and not LOCK.exists(), out)
finish()
