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
        check(f"S2 鎖：工作在跑時從終端機啟動 {' '.join(a)} → 擋下，說明是哪個工作", rc == 4 and 'model axe' in out and info['since'] in out, (rc, out[-300:]))
    check('S2 鎖：被擋下的都沒有叫 AI、沒有動到檔案', len(fake_calls()) == n and mcl.read_bytes() != mcl_before and not (SB / 'projects' / 'zz').exists())
    rc, out = orch('status')
    check('S2 鎖：status 不受影響', rc == 0, out)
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

rc, out = orch('model', 'nope')
check('S2 鎖：工作出錯結束也會放掉鎖', rc != 0 and not LOCK.exists(), out)
finish()
