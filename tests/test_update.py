"""安裝和更新（update.py、介面的「工具版本」）的測試：裝、更新、中途斷掉、退回，都不能動到使用者的東西。
不連網：GitHub 和要下載的程式都由這裡開的本機伺服器代替，也不用 Godot、Blender。約一分鐘"""
import hashlib, http.server, importlib, io, json, os, shutil, stat, subprocess, sys, tempfile, threading, time, urllib.request, zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
REAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REAL / 'gates'))
from godot_common import drop_temp, own_temp
_tmp = own_temp('flow-test-', keep=True)
TMP = _tmp.resolve() / '測試 資料夾'; TMP.mkdir()                         # 路徑有中文和空白也要能裝
os.environ.update(LOCALAPPDATA=str(TMP / 'local'), HOME=str(TMP / 'local'), FORGE_TOOLS=str(TMP / 'tools'), PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
os.environ['NO_PROXY'] = os.environ['no_proxy'] = '127.0.0.1'
for v in ('GODOT', 'BLENDER', 'GUT_DIR'):
    os.environ.pop(v, None)
# 電腦上沒有 claude 時，安裝會真的去下載來裝：放一個假的，測試一定先找到它
(TMP / 'bin').mkdir(); (TMP / 'bin' / 'claude.cmd').write_text('@exit /b 0\n'); (TMP / 'bin' / 'claude').write_text('#!/bin/sh\n'); (TMP / 'bin' / 'claude').chmod(0o755)
os.environ['PATH'] = str(TMP / 'bin') + os.pathsep + os.environ['PATH']
sys.dont_write_bytecode = True
sys.path.insert(0, str(REAL))
import update as U
WIN, results, WEB = os.name == 'nt', [], {}


def check(name, ok, detail=''):
    results.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f'  ← {detail}'), flush=True)


def why(f, *a, **kw):
    """應該被擋下的動作：回傳原因；沒擋下就是空字串"""
    try:
        f(*a, **kw)
        return ''
    except U.Stop as e:
        return str(e)


class Web(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        d = WEB.get(self.path)
        self.send_response(200 if d is not None else 404); self.send_header('Content-Length', str(len(d or b''))); self.end_headers(); self.wfile.write(d or b'')

    def log_message(self, *a):
        pass


web = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Web)
threading.Thread(target=web.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{web.server_address[1]}'
PYV = '.'.join(map(str, sys.version_info[:3]))


def zipped(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        for n, d in files.items():
            z.writestr(n, d)
    return b.getvalue()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def tool(id, ver, **more):
    """假的 Godot 這類程式：壓縮檔裡只有一個小檔案"""
    WEB[f'/{id}-{ver}.zip'] = d = zipped({f'{id}-in/bin/{id}.exe': f'{id} {ver}'})
    return {'id': id, 'name': id, 'version': ver, 'mb': 1, 'url': f'{BASE}/{id}-{ver}.zip', 'sha256': sha(d), 'inside': f'{id}-in', 'file': f'bin/{id}.exe', **more}


def tree(name, ver, more=(), drop=(), req='', godot='4.8'):
    """做一份「某個版本的工具」：真的程式，加上這個版本不一樣的檔案"""
    d = TMP / name
    for x in ('orchestrator.py', 'update.py', 'gui.bat', 'gates', 'gui', 'agents', 'templates'):
        d.mkdir(exist_ok=True); (shutil.copytree if (REAL / x).is_dir() else shutil.copy)(REAL / x, d / x)
    for p in list(d.rglob('__pycache__')):
        shutil.rmtree(p)
    app_py, real = (d / 'gui' / 'app.py').read_text('utf-8'), 'def make_shortcut(folder=None):'
    assert app_py.count(real) == 1                      # 安裝會在桌面建捷徑：改成建在測試資料夾，不能蓋掉你桌面上真的那一個
    (d / 'gui' / 'app.py').write_text(app_py.replace(real, f'def make_shortcut(folder={str(TMP)!r}):'), 'utf-8')
    (d / 'requirements.txt').write_text('# 沒有套件 ' + req, 'utf-8')
    for m in ('clr', 'webview'):                        # 代替獨立視窗的套件，不連網安裝
        (d / f'{m}.py').write_text('', 'utf-8')
    (d / 'old-only.md').write_text('舊版才有', 'utf-8')
    info = {'version': ver, 'repo': 'x/y', 'api': BASE + '/latest', 'tools': [
        {'id': 'python', 'name': 'Python', 'version': PYV, 'mb': 1, 'url': '', 'sha256': '', 'inside': '', 'file': sys._base_executable},
        tool('godot', godot, env='GODOT', accept='^4')]}
    (d / 'release.json').write_text(json.dumps(info), 'utf-8')
    for f, text in dict(more).items():
        (d / f).parent.mkdir(parents=True, exist_ok=True); (d / f).write_text(text, 'utf-8')
    for f in drop:
        (d / f).unlink()
    return d


def publish(d, ver, digest=None, tag=None):
    """假裝在 GitHub 發布 d 這一份"""
    data = d if isinstance(d, bytes) else zipped({f'iciici-forge/{p.relative_to(d).as_posix()}': p.read_bytes() for p in d.rglob('*') if p.is_file()})
    WEB['/forge.zip'] = data
    WEB['/latest'] = json.dumps({'tag_name': tag or f'v{ver}', 'body': f'## v{ver}\n- 改了 <b>東西</b>', 'html_url': 'x', 'assets': [
        {'name': 'install.bat', 'browser_download_url': 'x', 'size': 1},
        {'name': f'iciici-forge-{ver}.zip', 'browser_download_url': BASE + '/forge.zip', 'size': len(data), 'digest': digest if digest is not None else 'sha256:' + sha(data)}]}).encode()


def photo(d):
    """整個資料夾現在的樣子（不含更新自己用的 .update 和 .venv 的內容）"""
    return {p.relative_to(d).as_posix(): sha(p.read_bytes()) for p in Path(d).rglob('*') if p.is_file() and not {'.update', '.venv', '__pycache__'} & set(p.relative_to(d).parts[:-1])
            and p.name not in ('.lock-mutex',)}


def run(d, *a, code=None):
    """用 .venv 外面的 Python 跑 d 的 update.py，跟真的更新視窗一樣。code：先執行的程式（用來模擬中途斷掉）"""
    src = d / '.update' / 'new' / 'update.py' if a[0] == 'apply' else d / 'update.py'
    if code:
        args = ['-c', f'import sys, runpy, importlib.util as I; s = I.spec_from_file_location("upd", {str(src)!r}); U = I.module_from_spec(s); s.loader.exec_module(U)\n{code}\nsys.exit(0 if U.change({a[0]!r}, {str(d)!r}) else 1)']
    else:
        args = ['-I', '-X', 'utf8', str(src), *a, '--root', str(d)]
    r = subprocess.run([sys._base_executable, *args], capture_output=True, stdin=subprocess.DEVNULL, cwd=TMP, timeout=300)
    return r.returncode, (r.stdout + r.stderr).decode('utf-8', 'replace')


try:
    # ---------- 小零件 ----------
    check('版本號比大小照數字，不是照文字', U.number('v0.10.0') > U.number('0.9.9') and U.number('1.0') is None and U.number('v1.0.0-beta') is None)
    bad = ['projects/a.txt', '../a', 'a/../../b', '/etc/x', 'C:/x', 'a\\b', '.venv/x', '.git/config', 'PROJECTS/a', 'projects./a', '.update/x', 'a:b']
    check('新版裡不准有使用者的資料夾、也不准跑到外面', not any(map(U.safe, bad)) and all(map(U.safe, ['gui/a.py', 'a.md', 'docs/圖.png'])), [b for b in bad if U.safe(b)])
    info = U.release(REAL)
    check('release.json：每個程式都寫了官方網址、核對方式、授權', all(t['url'].startswith('https://') and (len(t.get('sha256', '')) == 64 or t['sha256_url'].startswith('https://')) and t['license'] for t in info['tools']))
    import re
    orch = (REAL / 'orchestrator.py').read_text('utf-8')
    check('release.json 的 GUT 跟協調器要的版本一樣', re.search(r"GUT_VERSION = '([^']+)'", orch)[1] == next(t['version'] for t in info['tools'] if t['id'] == 'gut'))
    b = (REAL / 'install.bat').read_bytes()
    check('install.bat 只有英文、install.ps1 有 BOM（不然舊的 PowerShell 會把中文讀成亂碼）', b.isascii() and (REAL / 'install.ps1').read_bytes().startswith(b'\xef\xbb\xbf'))
    if WIN:                                             # 從 PowerShell 7 開啟時會帶著它的 PSModulePath，內建的 PowerShell 就找不到 Get-FileHash
        d = TMP / 'bat'; d.mkdir(); shutil.copy(REAL / 'install.bat', d)
        (d / 'install.ps1').write_text("$ErrorActionPreference = 'Stop'\nif ((Get-FileHash -LiteralPath $PSCommandPath).Hash.Length -eq 64) { 'HASH-OK' }\n", 'ascii')
        m = d / 'ps7' / 'Microsoft.PowerShell.Utility'; m.mkdir(parents=True)      # 假的 PowerShell 7 模組：內建的 PowerShell 先找到它，但載入不了
        (m / 'Microsoft.PowerShell.Utility.psd1').write_text("@{ ModuleVersion = '7.0.0.0'; GUID = '1da87e53-152b-403e-98dc-74d7b4d63d59'; PowerShellVersion = '7.0'; CompatiblePSEditions = @('Core'); CmdletsToExport = @('Get-FileHash') }\n", 'ascii')
        env7 = {**{k: v for k, v in os.environ.items() if k.upper() != 'PSMODULEPATH'}, 'PSModulePath': str(m.parent)}      # Windows 的變數名稱不分大小寫，要先拿掉原本的，不然會傳進兩個
        r = subprocess.run(['cmd', '/c', r'.\install.bat'], cwd=d, capture_output=True, stdin=subprocess.DEVNULL, timeout=120, env=env7)      # .\：有的環境設了不從目前資料夾找程式
        check('install.bat 從 PowerShell 7 開啟也能用', b'HASH-OK' in r.stdout, (r.stdout + r.stderr).decode('utf-8', 'replace')[-600:])

    # ---------- 第一次安裝 ----------
    v1 = tree('v1', '0.1.0')
    app = TMP / '我的 forge'
    r = subprocess.run([sys._base_executable, '-I', '-X', 'utf8', str(v1 / 'update.py'), 'install', '--from', str(v1), '--root', str(app), '--yes'], capture_output=True, stdin=subprocess.DEVNULL,
                       env=dict(os.environ, PATH=str(TMP / 'bin') + os.pathsep + os.environ['PATH']))
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    check('安裝：檔案、.venv、Godot 都裝好', r.returncode == 0 and photo(app) == photo(v1) and U.venv_python(app).exists() and (TMP / 'tools' / 'godot-4.8' / 'bin' / 'godot.exe').is_file(), out[-1500:])
    check('安裝後沒有留下暫存檔', not list((TMP / 'tools').glob('.new-*')) and not (app / '.update' / 'new').exists() and not (app / '.update' / 'journal.json').exists())
    if WIN:
        check('桌面捷徑有建（測試時建在測試資料夾）', (TMP / 'iciici Forge.lnk').is_file() and '已在桌面建立' in out, out[-600:])
    check('剛裝好沒有上一版可以回去', U.back_to(app) == '')
    (TMP / 'full').mkdir(); (TMP / 'full' / 'a.txt').write_text('我的', 'utf-8')
    check('裝到有別的東西的資料夾：拒絕，裡面的東西沒動', '已經有別的東西' in why(U.install, v1, TMP / 'full', True) and os.listdir(TMP / 'full') == ['a.txt'])
    (TMP / 'repo' / '.git').mkdir(parents=True)
    check('用 git 下載的：不更新，說明要用 git pull', 'git pull' in why(U.prepare, TMP / 'repo') and 'git pull' in why(U.install, v1, TMP / 'repo', True))

    # ---------- 找得到裝好的程式 ----------
    env = {'PATH': os.environ['PATH'], 'GODOT': '別的'}
    U.use_installed(env, app)
    check('工具找得到安裝程式裝的 Godot', env['GODOT'] == str(TMP / 'tools' / 'godot-4.8' / 'bin' / 'godot.exe'), env['GODOT'])
    gut = next(t for t in info['tools'] if t['id'] == 'gut')
    g = TMP / 'gut'; g.mkdir(); (g / 'plugin.cfg').write_text('[plugin]\nversion="9.7.1"\n', 'utf-8')
    os.environ['GUT_DIR'] = str(g); ok = U.own_copy(gut)
    (g / 'plugin.cfg').write_text('[plugin]\nversion="9.0.0"\n', 'utf-8'); old = U.own_copy(gut); os.environ.pop('GUT_DIR')
    check('使用者自己裝好、版本對的就沿用；版本不對就另外裝', ok == str(g) and old is None, (ok, old))

    # ---------- 使用者的東西 ----------
    game = app / 'projects' / 'g'; (game / 'models').mkdir(parents=True)
    for f, t in {'flow.config.json': '{"max_rounds": 9}', 'TASK.md': '我的任務', 'models/a.glb': 'x' * 5000}.items():
        (game / f).write_text(t, 'utf-8')
    (app / 'my-notes.txt').write_text('自己放的', 'utf-8')
    (app / 'agents' / 'dev.md').write_text('我改過的', 'utf-8')
    mine = photo(app)

    # ---------- 找新版 ----------
    check('還沒發布過：說得出來，不出錯', U.check(app)['error'] == '還沒有發布過任何版本')
    v2 = tree('v2', '0.2.0', more={'new-only.md': '新版才有', 'agents/dev.md': '新版的', 'gui/extra/deep.txt': 'x'}, drop=['old-only.md'], req='v2', godot='4.9')
    publish(v2, '0.2.0')
    d = U.check(app)
    check('找得到新版和說明', U.newer(app, d)['version'] == '0.2.0' and '改了' in d['latest']['notes'] and not d['error'], d)
    real, U.fetch = U.fetch, lambda url: (U.save(U.STATE, {**(U.load(U.STATE) or {}), 'auto': False}), real(url))[1]
    U.check(app); U.fetch = real
    check('查新版的途中關掉「每天自動看一次」：查完還是關的', U.load(U.STATE).get('auto') is False, U.load(U.STATE)); U.save(U.STATE, {**U.load(U.STATE), 'auto': True})
    publish(v1, '0.1.0'); check('一樣的版本不算新版', U.newer(app, U.check(app)) is None and '最新版' in why(U.prepare, app))

    # ---------- 準備 ----------
    publish(v2, '0.2.0', digest='sha256:' + '0' * 64)
    check('下載的內容不對：不更新', 'SHA-256 不符' in why(U.prepare, app) and photo(app) == mine)
    publish(v2, '0.2.0', digest='')
    check('GitHub 沒給 SHA-256：不更新', '沒有提供' in why(U.prepare, app))
    publish(v2, '0.3.0', tag='v0.3.0')
    check('內容跟標示的版本不一樣：不更新', '不一樣' in why(U.prepare, app))
    publish(zipped({'iciici-forge/release.json': '{}', 'iciici-forge/projects/g/TASK.md': '壞'}), '0.2.0')
    check('新版想寫進 projects/：拒絕', '不該有的檔案' in why(U.prepare, app) and photo(app) == mine)
    publish(v2, '0.2.0')
    lock = app / 'projects' / '.lock'
    sys.path.insert(0, str(app)); import orchestrator as O; sys.path.remove(str(app))
    with O.JobLock('model axe', 'g'):
        check('有工作在跑：不更新，說是哪個工作', 'model axe' in why(U.prepare, app))
    lines = []
    U.prepare(app, lines.append)
    check('準備好新版：下載、解開、裝新的 Godot，現在這一版完全沒動', photo(app) == mine and (app / '.update' / 'ready.json').exists() and (TMP / 'tools' / 'godot-4.9').is_dir() and not lock.exists(), lines)
    check('套件清單變了，就先建好新的 .venv', U.venv_python(app / '.update' / 'new').exists())
    ready = TMP / 'ready'; shutil.copytree(app / '.update', ready, symlinks=True)      # 之後要從「準備好了」重來好幾次

    def again():
        U.rmtree(app / '.update'); shutil.copytree(ready, app / '.update', symlinks=True)

    # ---------- 中途斷掉、新版壞掉 ----------
    n = len(U.listing(app / '.update' / 'new'))
    cuts = {'剛開始換檔案': 'U.put', '刪舊檔案': 'U.drop', '換 .venv': 'U.patient', '試跑': 'U.subprocess.run'}
    for label, f in cuts.items():
        cond = {'U.put': f'k[0] == {n // 2}', 'U.drop': 'True', 'U.patient': "a[0] is U.os.rename and str(a[2]).endswith('.venv') and 'old' not in str(a[2])", 'U.subprocess.run': "'selftest' in a[0]"}[f]
        rc, out = run(app, 'apply', code=f'import os\nreal = {f}; k = [0]\ndef cut(*a, **kw):\n    k[0] += 1\n    if {cond}: os._exit(9)\n    return real(*a, **kw)\n{f} = cut')
        half = photo(app) != mine
        rc2, out2 = run(app, 'repair')
        check(f'{label}的時候斷電：下次改回原本的版本，一個檔案都沒少', rc == 9 and half and rc2 == 0 and photo(app) == mine and U.venv_python(app).exists() and U.installed(app)['version'] == '0.1.0', (rc, half, rc2, out[-600:], out2[-600:]))
        again()
    s = subprocess.run([sys._base_executable, '-c', f"import sys; sys.path.insert(0, {str(app)!r}); import update as U; print(U.startup()[0] or 'ok'); U.save(U.ROOT / '.update' / 'journal.json', {{}}); (U.ROOT / '.update' / 'running').touch(); print(U.startup()[0])\nwith U.Only(U.ROOT): print(U.startup()[0])"], capture_output=True, text=True)
    check('介面啟動時分得出：可以開、上次更新中斷了、正在更新', s.stdout.split() == ['ok', 'broken', 'busy'], s.stdout + s.stderr)
    again()
    p = app / '.update' / 'new' / 'gui' / 'server.py'; p.write_text(p.read_text('utf-8') + '\nraise RuntimeError("新版壞了")\n', 'utf-8')
    rc, out = run(app, 'apply')
    check('新版跑不起來：自動改回舊版，說得出原因', rc == 1 and '新版壞了' in out and photo(app) == mine and subprocess.run([str(U.venv_python(app)), '-c', '']).returncode == 0, out[-1500:])
    check('失敗之後要重新準備，不會拿用過的再換一次', not (app / '.update' / 'ready.json').exists())
    again()

    # ---------- 正在用的時候 ----------
    with U.Only(app):
        rc, out = run(app, 'apply')
        check('兩個更新視窗同時開：第二個停下', rc == 1 and '另一個視窗正在更新' in out and photo(app) == mine, out)
    if WIN:
        p = subprocess.Popen([str(U.venv_python(app)), '-c', 'import time; time.sleep(60)'])
        time.sleep(2)
        check('介面還開著：說得出來', U.in_use(app) and '還有 iciici Forge' in why(U.wait_idle, app, 1, lambda _: 0))
        subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True); p.wait()
        check('關掉就可以了', U.wait_idle(app, 10, lambda _: 0) is None)

    # ---------- 更新 ----------
    rc, out = run(app, 'apply')
    now = photo(app)
    check('更新：新檔案有了、舊檔案拿掉了', rc == 0 and {k: v for k, v in now.items() if k in photo(v2)} == photo(v2) and 'old-only.md' not in now and U.installed(app)['version'] == '0.2.0', out[-1500:])
    own = [k for k in mine if k.startswith('projects/') or k == 'my-notes.txt']
    check('你的專案、設定、自己放的檔案都沒動', len(own) == 4 and all(now.get(k) == mine[k] for k in own), own)
    kept = list((app / '.update' / 'kept').rglob('dev.md'))
    check('你改過的工具檔案：換成新版，原本的另存一份', len(kept) == 1 and kept[0].read_text('utf-8') == '我改過的' and (app / 'agents' / 'dev.md').read_text('utf-8') == '新版的', kept)
    res = U.load(U.RESULT)
    check('結果寫下來給介面看', res and res['ok'] and '0.1.0' in res['text'] and '0.2.0' in res['text'] and res['kept'], res)
    env = {'PATH': os.environ['PATH']}; U.use_installed(env, app)
    check('新版用新的 Godot，舊的還留著', '4.9' in env['GODOT'] and (TMP / 'tools' / 'godot-4.8').is_dir())

    # ---------- 回到上一版 ----------
    whole = TMP / 'whole'; shutil.copytree(app, whole, symlinks=True)
    rc, out = run(whole, 'rollback', code='import os\nreal = U.put; k = [0]\ndef cut(*a):\n    k[0] += 1\n    if k[0] == 3: os._exit(9)\n    return real(*a)\nU.put = cut')
    rc2, out2 = run(whole, 'repair')
    check('回到上一版的途中斷電：下次打開會接著改完，不會新舊混在一起', rc == 9 and rc2 == 0 and photo(whole) == mine and U.installed(whole)['version'] == '0.1.0', (rc, rc2, out2[-900:]))
    U.rmtree(whole)
    (game / 'TASK.md').write_text('更新後又改了', 'utf-8')
    rc, out = run(app, 'rollback')
    want = {**mine, 'projects/g/TASK.md': sha('更新後又改了'.encode())}
    check('回到上一版：工具跟更新前一模一樣（包含你改過的），專案保持現在的內容', rc == 0 and photo(app) == want and U.venv_python(app).exists() and U.release(app)['version'] == '0.1.0', out[-1500:])
    env = {'PATH': os.environ['PATH']}; U.use_installed(env, app)
    check('舊版用舊的 Godot；只能退一次', '4.8' in env['GODOT'] and U.back_to(app) == '' and run(app, 'rollback')[0] == 1)

    # ---------- 重新安裝＝修復 ----------
    (app / 'orchestrator.py').write_text('壞掉 (', 'utf-8'); U.rmtree(app / '.venv')
    r = subprocess.run([sys._base_executable, '-I', '-X', 'utf8', str(v1 / 'update.py'), 'install', '--from', str(v1), '--root', str(app), '--yes'], capture_output=True, stdin=subprocess.DEVNULL)
    check('檔案壞了、.venv 不見了：重新執行安裝就修好，專案沒動', r.returncode == 0 and (app / 'orchestrator.py').read_bytes() == (v1 / 'orchestrator.py').read_bytes() and U.venv_python(app).exists()
          and photo(app)['projects/g/TASK.md'] == want['projects/g/TASK.md'], (r.stdout + r.stderr).decode('utf-8', 'replace')[-1500:])

    # ---------- 介面 ----------
    srv = subprocess.Popen([str(U.venv_python(app)), str(app / 'gui' / 'server.py'), '--no-browser', '--port', '8890'], cwd=app, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', stdin=subprocess.DEVNULL)
    try:
        url = srv.stdout.readline().split('：')[1].strip()
        threading.Thread(target=srv.stdout.read, daemon=True).start()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        token = re.search(r"TOKEN = '([^']+)'", opener.open(url, timeout=20).read().decode())[1]

        def api(body=None):
            q = urllib.request.Request(url + 'api/update', None if body is None else json.dumps(body).encode(), {'X-Token': token, 'Content-Type': 'application/json'})
            try:
                return json.loads(opener.open(q, timeout=60).read())
            except urllib.error.HTTPError as e:
                return json.loads(e.read())
        st = api({'do': 'check'})
        check('介面：看得到現在的版本和新版', st['version'] == '0.1.0' and st['newer'] and st['newer']['version'] == '0.2.0' and st['result'], st)
        check('介面：還沒準備好不能換', '還沒有準備好' in api({'do': 'apply'}).get('error', ''))
        api({'do': 'auto', 'on': False}); check('介面：可以關掉每天檢查', api()['auto'] is False and U.load(U.STATE)['auto'] is False)
        api({'do': 'prepare'})
        end = time.time() + 120
        while api()['job']['running'] and time.time() < end:
            time.sleep(0.5)
        st = api()
        check('介面：下載並準備好新版', st['ready'] == '0.2.0' and not st['job']['error'] and st['job']['log'], st['job'])
        api({'do': 'seen'}); check('介面：結果看過就不再顯示', api()['result'] is None)
    finally:
        srv.kill(); srv.wait()
        if WIN:
            subprocess.run(['taskkill', '/T', '/F', '/PID', str(srv.pid)], capture_output=True)
except Exception:
    import traceback
    check('測試本身沒有出錯', False, traceback.format_exc()[-2500:])
web.shutdown()
os.chdir(REAL)
print(f'\n共 {len(results)} 項，通過 {sum(results)} 項，失敗 {len(results) - sum(results)} 項')
if all(results):
    drop_temp(_tmp)
else:
    print('有失敗項目，測試資料夾保留在：', TMP)
sys.exit(not all(results))
