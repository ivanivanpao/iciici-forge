"""測試共用：建一份工具副本、測試專案、假的 claude。各個 test_*.py 匯入它，各跑各的副本，可以同時跑。

  - 副本在系統暫存區，不會動到你真正的專案和遊戲。全部通過就刪掉；有失敗就保留並印出位置，方便查原因
  - 用「假的 claude」（fake_claude.py）代替真的 Claude：不呼叫 AI、不消耗訂閱額度
"""
import hashlib, json, os, re, shutil, stat, struct, subprocess, sys, tempfile, time
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
REAL = Path(__file__).resolve().parents[1]                  # 專案根目錄
TOWER = REAL / 'tests' / 'fixtures' / 'models' / 'tower'    # 範例塔：真的能走完整個流程的模型
FIXTURE_GAME = REAL / 'tests' / 'fixtures' / 'game'         # 按空白鍵計數、中間放一座塔的小遊戲（疊在遊戲範本上）
PY = os.environ['FAKE_PY'] = sys.executable                  # 批次檔用 %FAKE_PY%：直接寫路徑的話，路徑有中文、Windows 不是中文版時存不進去
os.environ['FORGE_LANG'] = 'zh-Hant'                         # 測試比對中文訊息，不管這台電腦選了什麼語言。要在匯入工具的程式之前設好
sys.path.insert(0, str(REAL / 'gates'))
import language
from godot_common import drop_temp, leash_self, own_temp
leash_self()                                                # 測試開的程式（包括檢視器視窗）跟著測試一起結束，測試失敗、中斷也一樣
_tmp = own_temp('flow-test-', keep=True); TMP = _tmp.resolve()  # 這次測試的暫存資料夾。沒過會留著，一天後的下一次測試或工作會自動清掉
(TMP / 'temp').mkdir()                                      # 工具自己的暫存檔也放在這次測試的資料夾裡：同時跑的幾組測試才不會看到彼此的檔案
tempfile.tempdir = os.environ['TEMP'] = os.environ['TMP'] = str(TMP / 'temp')
SB = TMP / 'sb'                                             # 工具副本
PJ = SB / 'projects' / 't'                                  # 副本裡的測試專案
GAME = PJ / 'game'
LOG = TMP / 'fake-log.jsonl'      # 假 claude 的呼叫紀錄；放在副本外面，否則會被「保護檔案」機制當成偷改而還原
os.environ['FORGE_LANG_FILE'] = str(TMP / 'language.txt')    # 選的語言也記在自己的檔案
language.SAVED = TMP / 'language.txt'                        # 上面已經匯入了，位置要另外改：不然會寫到你真正的設定，同時跑的別組也會跟著換語言
os.environ['FORGE_TOOLS'] = str(TMP / 'tools')                # 一律用環境變數指定的 Godot、Blender，測試才換得掉（run_tests.py 已經填好）
os.environ['FORGE_SOFTWARE'] = str(TMP / 'software.json')    # 軟體的紀錄也用自己的，不讀、不改這台電腦的
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f'  ← {detail}'), flush=True)


def finish():
    failed = sum(not ok for _, ok in results)
    print(f"\n共 {len(results)} 項，通過 {len(results) - failed} 項，失敗 {failed} 項")
    os.chdir(REAL)                     # 先離開副本資料夾，Windows 才刪得掉
    if failed:
        print('有失敗項目，測試副本保留在：', TMP)
    else:
        drop_temp(_tmp)
    sys.exit(1 if failed else 0)


def rm(p):
    def onerr(f, path, _):
        os.chmod(path, stat.S_IWRITE); f(path)
    if p.is_dir():
        shutil.rmtree(p, onerror=onerr)


def g(*a, cwd=None):
    r = subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@t', *a], cwd=cwd or GAME, capture_output=True, text=True, encoding='utf-8')
    return r.stdout.strip()


def commit_all(msg='x', cwd=None):
    g('add', '-A', cwd=cwd); g('commit', '-m', msg, cwd=cwd)


ISO = {'name': '1-iso', 'dir': [1, 0.6, 1], 'dist': 'fit'}


def spec_json(name, lo, hi, views=(ISO,), **more):
    return json.dumps({'name': name, 'source': 'script', 'contract': {'bbox_min': lo, 'bbox_max': hi, 'collision': False, 'tolerance': 0.05},
                       'checks': {}, 'views': list(views), **more}, ensure_ascii=False)


def box_py(x, y, z, color=(0.3, 0.4, 0.5)):
    """建模腳本：一個置中的方塊，尺寸用 Godot 的 x、y（高）、z"""
    base = (TOWER / 'build_model.py').read_text('utf-8')
    return base[:base.index('def build():')] + f"def build():\n    box('Box', ({x}, {z}, {y}), (0, 0, 0), material('m', {color}))\n"


def png1x1():
    """產生一張 1×1 的 PNG（測試用的參考圖）"""
    import struct, zlib
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(b'\x00\xff\x00\x00')) + chunk(b'IEND', b''))


def png_pixels(path):
    """解開 Godot 存的 PNG（8 位元 RGB 或 RGBA、沒有交錯），回傳 (寬, 高, 每列的位元組, 每點幾個位元組)"""
    import struct, zlib
    raw = Path(path).read_bytes()
    w, h, depth, color, _, _, lace = struct.unpack('>IIBBBBB', raw[16:29])
    assert depth == 8 and color in (2, 6) and not lace, (depth, color, lace)
    n, i, data = {2: 3, 6: 4}[color], 8, b''
    while i < len(raw):
        size, kind = struct.unpack('>I4s', raw[i:i + 8])
        data += raw[i + 8:i + 8 + size] if kind == b'IDAT' else b''
        i += size + 12
    data, rows, prev = zlib.decompress(data), [], bytearray(w * n)
    for y in range(h):
        k = y * (w * n + 1); f, row = data[k], bytearray(data[k + 1:k + 1 + w * n])
        for x in range(w * n):                    # 還原每一列的濾波
            a, b, c = row[x - n] if x >= n else 0, prev[x], prev[x - n] if x >= n else 0
            pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
            row[x] = (row[x] + (0, a, b, (a + b) // 2, a if pa <= pb and pa <= pc else b if pb <= pc else c)[f]) & 255
        rows.append(row); prev = row
    return w, h, rows, n


def page_dom(url, sec=20):
    """用 Windows 內建的 Edge（不開視窗）打開網頁，等程式跑完，回傳當時的網頁內容。使用者資料放在測試的暫存資料夾，不碰你的 Edge"""
    edge = next((p for v in ('ProgramFiles(x86)', 'ProgramFiles') for p in [Path(os.environ.get(v, '')) / 'Microsoft/Edge/Application/msedge.exe'] if p.is_file()), None)
    assert edge, '找不到 Microsoft Edge，介面的網頁測試跑不起來'
    r = subprocess.run([str(edge), '--headless', '--disable-gpu', '--no-first-run', f'--user-data-dir={TMP / "edge"}', f'--virtual-time-budget={sec * 1000}', '--dump-dom', url],
                       capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120, stdin=subprocess.DEVNULL)
    return r.stdout


def add_model(name, spec, py=None, md='# 模型', project=None):
    d = (project or PJ) / 'models' / name; d.mkdir(parents=True)
    (d / 'spec.json').write_text(spec, 'utf-8'); (d / 'spec.md').write_text(md, 'utf-8'); (d / 'checklist.md').write_text('# 清單', 'utf-8')
    if py:
        (d / 'build_model.py').write_text(py, 'utf-8')
    return d


def tiny_glb():
    """最小的 .glb：一個三角形，Godot 讀得進去"""
    b = struct.pack('<9f3H2x', 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1, 2)
    j = json.dumps({'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0, 'name': 'Tri'}], 'meshes': [{'primitives': [{'attributes': {'POSITION': 0}, 'indices': 1}]}],
                    'buffers': [{'byteLength': len(b)}], 'bufferViews': [{'buffer': 0, 'byteOffset': 0, 'byteLength': 36}, {'buffer': 0, 'byteOffset': 36, 'byteLength': 6}],
                    'accessors': [{'bufferView': 0, 'componentType': 5126, 'count': 3, 'type': 'VEC3', 'min': [0, 0, 0], 'max': [1, 1, 0]}, {'bufferView': 1, 'componentType': 5123, 'count': 3, 'type': 'SCALAR'}]}).encode()
    j += b' ' * (-len(j) % 4)
    return struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(b)) + struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(b), b'BIN\0') + b


def put_release(name, **info):
    """直接放一份發布好的模型，不跑做模型的流程，所以不用 Blender、也不用 AI。測的是發布之後的事"""
    d = PJ / 'models' / '_released' / name; d.mkdir(parents=True, exist_ok=True)
    (d / 'model.glb').write_bytes(tiny_glb())
    shutil.copyfile(PJ / 'models' / name / 'spec.json', d / 'spec.json')
    (d / 'release.json').write_text(json.dumps({'version': 1, 'sha256': hashlib.sha256(tiny_glb()).hexdigest(), **info}), 'utf-8')
    return d


def make_game(dst):
    """在 dst 建立測試用的小遊戲：遊戲範本＋GUT＋fixtures/game，並存成第一個 commit"""
    shutil.copytree(REAL / 'templates' / 'game', dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns('.godot'))
    for f in ('acceptance/start.gd', 'test/unit/test_start.gd', 'test/unit/test_screen.gd', 'test/unit/test_language.gd', 'test/unit/test_save_file.gd', 'test/unit/test_controls.gd', 'test/scenarios/pause_menu.gd'):       # 範本的最小情境另外測，這裡只留小遊戲自己的，跑得比較快
        (dst / f).unlink()
    shutil.copytree(FIXTURE_GAME, dst, dirs_exist_ok=True)
    if not (dst / 'addons' / 'gut').exists():
        shutil.copytree(os.environ['GUT_DIR'], dst / 'addons' / 'gut')
    if not (dst / '.git').exists():
        g('init', '-b', 'main', cwd=dst)
    commit_all('init', cwd=dst)


# ---------- 建副本 ----------
SB.mkdir(parents=True)
for _f in ('orchestrator.py', 'update.py', 'release.json', 'install.ps1'):
    shutil.copy(REAL / _f, SB)
for _d in ('gates', 'agents', 'templates', 'gui', 'lang'):
    shutil.copytree(REAL / _d, SB / _d, ignore=shutil.ignore_patterns('__pycache__', '.godot'))
shutil.copytree(REAL / 'docs' / 'images', SB / 'docs' / 'images')      # 風格的示範圖，介面會用到
_fake = SB / 'fake'; _fake.mkdir()
shutil.copy(REAL / 'tests' / 'fake_claude.py', _fake)
shutil.copy(TOWER / 'build_model.py', _fake / 'tower.py')      # 假開發者在 model_tower 情境會寫出這份
(_fake / 'claude.cmd').write_text('@"%FAKE_PY%" "%~dp0fake_claude.py" %*\r\n', 'ascii')
# 測試專案：任務、清單由協調器切換到專案時從 templates/ 補上（跟新專案一樣）
(PJ / 'models' / '_released').mkdir(parents=True)
(SB / 'projects' / '.current').write_text('t', 'utf-8')
TPL_CFG = json.loads((REAL / 'templates' / 'flow.config.json').read_text('utf-8'))
cfg = json.loads(json.dumps(TPL_CFG))
del cfg['model_viewport']                 # 故意少一項、巢狀的也少一項：要靠範本的預設值補上
del cfg['models']['model_code']
cfg.update({'project_dir': 'game', 'shots_spec': 'game/shots.json', 'claude_bin': str(_fake / 'claude.cmd'), 'uses_models': [],
            'notify_windows': False, 'stall_rounds': 2, 'agent_timeout_sec': 120, 'viewport': '640x360'})
CFG_FILE = PJ / 'flow.config.json'


def set_cfg(**kw):
    """改測試專案的設定檔"""
    cfg.update(kw)
    CFG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), 'utf-8')


set_cfg()
ENV = {k: v for k, v in os.environ.items() if k not in ('PYTHONIOENCODING', 'PYTHONUTF8', 'FLOW_GUARD_RULES')}
ENV.update(FAKE_LOG=str(LOG), FAKE_SB=str(PJ), PYTHONIOENCODING='utf-8')     # FAKE_SB：假開發者偷改清單時要改的專案


def start(*a, scenario='', **env):
    """在背景啟動協調器"""
    return subprocess.Popen([PY, str(SB / 'orchestrator.py'), *a], cwd=SB, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8',
                            errors='replace', env={**ENV, 'FAKE_SCENARIO': scenario, **env})


def orch(*a, scenario='', **env):
    """跑一次協調器，回傳 (回傳碼, 輸出)"""
    p = start(*a, scenario=scenario, **env)
    try:
        out, _ = p.communicate(timeout=600)
    except subprocess.TimeoutExpired:
        kill(p); out = p.communicate()[0] + '\n（測試逾時）'
    return p.returncode, out


def kill(p):
    """跟介面的「停止」一樣，連同子程序強制結束"""
    subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True)


def wait_for(cond, sec=60):
    for _ in range(int(sec * 5)):
        if cond():
            return True
        time.sleep(0.2)
    return False


def fake_calls():
    return [json.loads(l) for l in LOG.read_text('utf-8').splitlines()] if LOG.exists() else []


def clear_calls():
    LOG.unlink(missing_ok=True)


def last_run(prefix, project=None):
    """最近一次紀錄：prefix 是 model-<名稱>-、code- 或空字串（run）。回傳 (status.json, 資料夾)"""
    ds = [p for p in ((project or PJ) / 'workspace').iterdir() if re.fullmatch(re.escape(prefix) + r'\d{8}-\d{6}(-\d+)?', p.name) and (p / 'status.json').exists()]
    d = max(ds, key=lambda p: p.stat().st_ctime_ns)
    return json.loads((d / 'status.json').read_text('utf-8')), d


def gate_model(name, py, spec, inputs=(), *args, source='build_model.py'):
    """在自己的資料夾跑一次模型關卡（gates/model_gate.py），回傳 (gate-result.json 的內容, 輸出資料夾)。
    spec：spec.json 的內容；inputs：放進 inputs/ 的檔案 {檔名: 內容}；py 是 None 就不寫腳本"""
    d = TMP / 'gate' / name; d.mkdir(parents=True, exist_ok=True)
    (d / 'spec.json').write_text(json.dumps(spec, ensure_ascii=False), 'utf-8')
    if py is not None:
        (d / source).write_text(py, 'utf-8')
    for f, data in dict(inputs).items():
        (d / 'inputs').mkdir(exist_ok=True); (d / 'inputs' / f).write_bytes(data)
    r = subprocess.run([PY, str(SB / 'gates' / 'model_gate.py'), '--source', str(d / source), '--spec', str(d / 'spec.json'), '--out', str(d / 'out'), *map(str, args)],
                       capture_output=True, env=ENV, timeout=900)
    f = d / 'out' / 'gate-result.json'
    return json.loads(f.read_text('utf-8')) if f.exists() else {'crash': (r.stdout + r.stderr).decode('utf-8', 'replace')[-1500:]}, d / 'out'


def gate_cases(cases, start):
    """同時跑幾個模型關卡並逐一比對。cases：{名稱: (顯示名稱, 該不該過, 結果裡要出現的文字, …)}；start(名稱, 剩下的欄位) 跑關卡。回傳 {名稱: (結果, 輸出資料夾)}"""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as ex:
        done = {k: ex.submit(start, k, *c[3:]) for k, c in cases.items()}
    for k, (label, want, text, *_) in cases.items():
        res = done[k].result()[0]
        check('關卡：' + label, res.get('ok') is want and text in json.dumps([res.get('errors'), res.get('failed_checks')], ensure_ascii=False), {f: res.get(f) for f in ('crash', 'errors', 'failed_checks', 'violations')})
    return {k: f.result() for k, f in done.items()}


def load_orch(project='t'):
    """把副本的 orchestrator 匯入這個程序（單元測試用）"""
    sys.path.insert(0, str(SB)); os.chdir(SB)
    sys.dont_write_bytecode = True
    import orchestrator as O
    O.set_project(project)
    return O
