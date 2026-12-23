"""模型排隊的測試：一個接一個做、中間的失敗不影響後面、出大問題就整個停、可以移除還沒開始的、停止後不再開始"""
from common import *

O = load_orch()
tower = lambda n: json.dumps(dict(json.loads((TOWER / 'spec.json').read_text('utf-8')), name=n), ensure_ascii=False)
for n in ('q1', 'badq', 'q3'):
    add_model(n, tower(n), box_py(0.3, 0.3, 0.3) if n == 'badq' else None)
add_model('unfilled', json.dumps({'name': 'unfilled', 'source': 'script', 'contract': {'bbox_min': ['【】'], 'bbox_max': [1, 1, 1]}, 'views': []}, ensure_ascii=False))
rel_dir = PJ / 'models' / '_released'
released = lambda: [d.name for d in rel_dir.iterdir() if (d / 'release.json').exists()]
queue = lambda: last_run('queue-')
states = lambda q: {i['name']: i['state'] for i in q['items']}

rc, out = orch('model', 'q1', 'nope', scenario='queue')
check('S4 排隊：有一個名稱打錯 → 一個都不做，沒有叫 AI', rc != 0 and 'nope' in out and not fake_calls() and 'Traceback' not in out, out)

rc, out = orch('model', 'q1', 'badq', 'unfilled', 'q3', '--rounds', '1', scenario='queue')
q, ws = queue(); st = states(q); rep = (ws / 'REPORT.md').read_text('utf-8')
check('S4 排隊：中間的沒過、規格沒填好，後面的照樣做', rc == 0 and q['state'] == 'done' and st == {'q1': 'approved', 'badq': 'max_rounds', 'unfilled': 'not_ready', 'q3': 'approved'}, (rc, q, out[-1500:]))
check('S4 排隊：開始前說有幾個模型、最多幾輪', '排隊做 4 個模型' in out and '最多共 4 輪' in out, out[:800])
rows = {l.split('|')[2].strip(): l for l in rep.splitlines() if re.match(r'\| \d', l)}
check('S4 排隊：總表寫對每一個的結果，附各自的報告', '通過' in rows['q1'] and '沒過' in rows['badq'] and '沒做' in rows['unfilled'] and '通過' in rows['q3'] and
      all((PJ / i['run'] / 'REPORT.md').exists() or (PJ / 'workspace' / i['run'] / 'REPORT.md').exists() for i in q['items'] if i.get('run')) and rep.count('/REPORT.md`') == 3, rep)
check('S4 排隊：沒有任何一個被自動發布', released() == [] and '沒有任何模型被自動發布' in rep, released())

shutil.rmtree(PJ / 'models' / 'q3'); add_model('q3', tower('q3')); clear_calls()
rc, out = orch('model', 'badq', 'q3', '--rounds', '1', scenario='queue_login')
q, _ = queue()
check('S4 排隊：登入失效 → 整個停下，說得出原因，後面的不做', rc == 1 and q['state'] == 'error' and states(q) == {'badq': 'error', 'q3': 'not_started'} and '/login' in out and len(fake_calls()) == 1, (rc, q, out[-1500:]))
rc, out = orch('model', 'badq', 'q3', '--rounds', '1', scenario='queue_crash')
q, _ = queue()
check('S4 排隊：AI 每一輪都執行失敗（原因認不出來）→ 也停下', rc == 1 and q['state'] == 'error' and states(q)['q3'] == 'not_started', (rc, q, out[-1500:]))
set_cfg(godot_bin='C:/no/such/godot.exe')
clear_calls(); rc, out = orch('model', 'q1', 'q3', scenario='queue')
q, _ = queue()
check('S4 排隊：找不到 Godot → 整個停下，沒有叫 AI', rc == 1 and states(q) == {'q1': 'not_started', 'q3': 'not_started'} and 'Godot' in out and not fake_calls(), (rc, q, out[-1500:]))
cfg.pop('godot_bin'); set_cfg()

# 停止：第二個做到一半被強制結束（跟介面的「停止」一樣）
mcl = PJ / 'checks' / 'model-checklist.md'; before = mcl.read_bytes(); clear_calls()
p = start('model', 'q1', 'badq', 'q3', '--rounds', '1', scenario='queue_slow')
hit = wait_for(lambda: mcl.read_bytes() != before, 120)
rc2, out2 = orch('model', 'q3', '--dry-run')
check('S4 排隊途中從終端機啟動別的工作 → 被擋', hit and rc2 == 4 and 'q1 badq q3' in out2, (hit, rc2, out2))
kill(p); p.communicate()
rc, out = orch('add-check', '停止之後的下一個工作')
q, ws = queue()
check('S4 停止排隊：目前的停下並還原檔案，後面的沒有開始，總表補完', mcl.read_bytes() == before and q['state'] == 'stopped' and states(q) == {'q1': 'approved', 'badq': 'stopped', 'q3': 'not_started'}
      and '中途被停止' in (ws / 'REPORT.md').read_text('utf-8') and not list((PJ / 'workspace').glob('model-q3-*/status.json'))[2:], (q, out))

# 移除還沒開始的
p = start('model', 'badq', 'q1', 'q3', '--rounds', '1', scenario='queue')
ok = wait_for(lambda: queue()[0]['state'] == 'running' and queue()[0]['items'][0]['state'] == 'running', 60)
(queue()[1] / 'removed.json').write_text('["q1"]', 'utf-8')
p.communicate(timeout=300)
q, _ = queue()
check('S4 排隊：移除還沒開始的，其他的照做', ok and q['state'] == 'done' and states(q) == {'badq': 'max_rounds', 'q1': 'removed', 'q3': 'approved'}, q)

rc, out = orch('model', 'q1', 'q1', scenario='queue')
check('S4 同一個名稱寫兩次只做一次', rc == 0 and out.count('流程結束') == 1 and '排隊做' not in out, out[-800:])
finish()
