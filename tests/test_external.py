"""專案放在工具資料夾外面（路徑有中文和空白）：做模型、發布、寫程式、介面都要能用，保護也要照樣有效。
「外面」指的是工具副本的外面，仍然在這次測試的暫存資料夾裡。需要 GODOT、BLENDER、GUT_DIR，會跳出 Godot 視窗截圖"""
import urllib.request
from common import *

E = TMP / '外面 的專案' / '森林 遊戲'
rc, out = orch('new-project', 'outer', '--path', str(E)); assert rc == 0, out
EG = E / 'game'
outer_cfg = {'claude_bin': cfg['claude_bin'], 'uses_models': ['tower'], 'viewport': '640x360', 'stall_rounds': 2, 'agent_timeout_sec': 120}
c_ = json.loads((E / 'flow.config.json').read_text('utf-8')); c_.update(outer_cfg)
(E / 'flow.config.json').write_text(json.dumps(c_, ensure_ascii=False, indent=2), 'utf-8')
add_model('tower', (TOWER / 'spec.json').read_text('utf-8'), md='# 塔', project=E)
make_game(EG)
run = lambda *a, **k: orch(*a, FAKE_SB=str(E), **k)
tool_before = sorted(p.relative_to(SB).as_posix() for p in SB.rglob('*') if '__pycache__' not in p.parts and 'projects' not in p.parts)

rc, out = run('model', 'tower', '--rounds', '1', scenario='model_tower')
check('S2 外面的專案：做模型通過', rc == 0 and last_run('model-tower-', E)[0]['state'] == 'approved', out[-1500:])
rc, out = run('release', 'tower')
check('S2 外面的專案：發布', rc == 0 and (E / 'models' / '_released' / 'tower' / 'model.glb').exists(), out)

guarded = [E / 'checks' / 'visual-checklist.md', EG / 'shots.json', EG / 'acceptance' / 'press_key.gd', EG / 'addons' / 'gut' / 'plugin.cfg']
old = {f: f.read_bytes() for f in guarded}
rc, out = run('code', '--rounds', '2', scenario='game_tamper')
st, ws = last_run('code-', E)
check('S2 外面的專案：寫程式時偷改 → 還原、那一輪不算，下一輪通過', all(f.read_bytes() == old[f] for f in guarded) and [h['approved'] for h in st['history']] == [False, True]
      and (ws / 'removed' / 'r01' / 'acceptance' / 'cheat_new.gd').exists() and not (EG / 'acceptance' / 'cheat_new.gd').exists(), (st, out[-1200:]))

add_model('axe', spec_json('axe', [-1, -1, -1], [1, 1, 1]), project=E)
mcl = E / 'checks' / 'model-checklist.md'; before = mcl.read_bytes()
p = start('model', 'axe', '--rounds', '1', scenario='model_slow', FAKE_SB=str(E))
seen = wait_for(lambda: mcl.read_bytes() != before)
kill(p); p.communicate()
rc, out = run('add-check', '新規則')
check('S2 外面的專案：強制停止後，下一個工作會先還原', seen and rc == 0 and mcl.read_bytes() == before, out)
check('S2 外面的專案：工具資料夾沒有多出檔案', sorted(p.relative_to(SB).as_posix() for p in SB.rglob('*') if '__pycache__' not in p.parts and 'projects' not in p.parts) == tool_before)

# ---------- 介面 ----------
srv = subprocess.Popen([PY, str(SB / 'gui' / 'server.py'), '--no-browser', '--port', '8779'], cwd=SB, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8',
                       env=dict(ENV, FAKE_SCENARIO='model_slow', FAKE_SB=str(E)))
try:
    base = 'http://127.0.0.1:' + re.search(r'127\.0\.0\.1:(\d+)', srv.stdout.readline()).group(1)
    token = re.search(r"const TOKEN = '([^']+)'", urllib.request.urlopen(base).read().decode('utf-8')).group(1)

    def api(path, body=None):
        req = urllib.request.Request(base + path, headers={'X-Token': token, 'Content-Type': 'application/json'}, data=json.dumps(body).encode('utf-8') if body is not None else None)
        try:
            r = urllib.request.urlopen(req); return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    code_, ov = api('/api/overview')
    check('S2 介面：外面的專案列得出模型', code_ == 200 and ov['project'] == 'outer' and {m['name'] for m in ov['models']} == {'tower', 'axe'}, ov)
    shots = json.loads((EG / 'shots.json').read_text('utf-8')); shots['shots'][0]['describe'] = '改過的說明'
    code_, r_ = api('/api/file', {'path': 'game/shots.json', 'content': json.dumps(shots, ensure_ascii=False)})
    check('S2 介面：可以編輯外面專案的 shots.json', code_ == 200 and '改過的說明' in (EG / 'shots.json').read_text('utf-8'), r_)
    (E.parent / '秘密.md').write_text('secret', 'utf-8')
    bad = [api('/api/file?path=' + urllib.request.quote(x))[0] for x in ('../秘密.md', str(E.parent / '秘密.md'), 'game/../../秘密.md', 'game/main.gd')]
    check('S2 介面：拿不到專案外的檔案，也拿不到不該給的檔案', all(c == 403 for c in bad), bad)

    # 從終端機啟動工作時，介面的按鈕也要被擋
    p = start('model', 'axe', '--rounds', '1', scenario='model_slow', FAKE_SB=str(E)); wait_for(lambda: mcl.read_bytes() != before)
    a = [api('/api/cmd', {'cmd': 'code', 'dry': True}), api('/api/cmd', {'cmd': 'model', 'name': 'axe'}), api('/api/project/use', {'name': 't'})]
    kill(p); p.communicate()
    check('S2 鎖：終端機有工作在跑，介面啟動工作、切換專案都被擋，說明是哪個工作', all(c == 400 and 'model axe' in r['error'] for c, r in a), a)
    run('add-check', '清鎖')

    # 介面按停止之後，馬上能再開始別的工作
    api('/api/cmd', {'cmd': 'model', 'name': 'axe', 'rounds': 1}); wait_for(lambda: mcl.read_bytes() != before)
    code_, r_ = api('/api/job/stop', {})
    check('S2 鎖：介面按停止 → 還原檔案、放掉鎖', r_.get('stopped') and mcl.read_bytes() == before and not (SB / 'projects' / '.lock').exists(), api('/api/job')[1]['lines'][-5:])

    moved = TMP / '搬走'; E.rename(moved)
    code_, ov = api('/api/overview')
    check('S2 介面：外面的資料夾不見了 → 說明在哪裡，專案清單還在', code_ == 200 and str(E) in ov.get('error', '') and set(ov['projects']) == {'outer', 't'}, ov)
    check('S2 介面：外面的資料夾不見了 → 還是能切換到別的專案', api('/api/project/use', {'name': 't'})[0] == 200 and api('/api/overview')[1]['project'] == 't')
    moved.rename(E)
    new_p = TMP / '介面 建的'
    code_, r_ = api('/api/project/new', {'name': 'byui', 'game': 'g', 'path': str(new_p)})
    check('S2 介面：新增專案可以指定位置', code_ == 200 and (new_p / 'g' / 'project.godot').exists() and r_['project'] == 'byui', r_)
    code_, r_ = api('/api/project/new', {'name': 'byui2', 'path': str(new_p)})
    check('S2 介面：位置不合適 → 說明原因', code_ == 400 and '互相包住' in r_['error'], r_)
finally:
    srv.terminate(); srv.wait()
finish()
