"""安裝和更新的測試共用：假的 GitHub（本機網頁伺服器）、某個版本的工具、假的 Blender／Godot／Git／Claude Code 和官方安裝程式。
不連網，也不會動到這台電腦真的軟體、環境變數、桌面捷徑和專案。只能在 Windows 跑（要編譯假的 .exe、執行 install.ps1）"""
import hashlib, http.server, io, json, os, shutil, subprocess, sys, threading, zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
REAL = Path(__file__).resolve().parents[1]
os.environ['FORGE_LANG'] = 'zh-Hant'                                     # 測試比對中文訊息。要在匯入工具的程式之前設好，不然英文的 Windows 會用英文
sys.path.insert(0, str(REAL / 'gates'))
import language
from godot_common import drop_temp, own_temp
_tmp = own_temp('flow-test-', keep=True)
TMP = _tmp.resolve() / '測試 資料夾'; TMP.mkdir()                         # 路徑有中文和空白也要能裝
SYS = Path(os.environ['SystemRoot'])
(TMP / 'temp').mkdir()
os.environ.update(LOCALAPPDATA=str(TMP / 'local'), USERPROFILE=str(TMP / 'home'), HOME=str(TMP / 'home'), TEMP=str(TMP / 'temp'), TMP=str(TMP / 'temp'), FORGE_TOOLS=str(TMP / 'tools'),
                  PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1', NO_PROXY='127.0.0.1', no_proxy='127.0.0.1')
os.environ['PSModuleAnalysisCachePath'] = str(TMP / 'ps-cache')            # 不然 PowerShell 找不到使用者的資料夾，會把快取寫在目前的資料夾
os.environ['PATH'] = os.pathsep.join(map(str, (SYS / 'System32', SYS, SYS / 'System32' / 'WindowsPowerShell' / 'v1.0')))      # 這台真的 Git、Claude Code 都看不到
for v in ('GODOT', 'BLENDER', 'GUT_DIR', 'FORGE_SOFTWARE', 'FORGE_WINDOW', 'FORGE_FAKE_PC', 'FORGE_REPO', 'FORGE_LANG_FILE', 'CLAUDE_CODE_GIT_BASH_PATH'):
    os.environ.pop(v, None)
language.SAVED = TMP / 'local' / 'iciici-forge' / 'language.txt'         # 上面已經匯入了，位置要另外改，不會寫到你真正的設定
import tempfile
tempfile.tempdir = str(TMP / 'temp')
for d in ('local', 'home', 'tools'):
    (TMP / d).mkdir()
sys.dont_write_bytecode = True
sys.path.insert(0, str(REAL))
results, WEB = [], {}
PYV = '.'.join(map(str, sys.version_info[:3]))


def check(name, ok, detail=''):
    results.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f'  ← {detail}'), flush=True)


class Web(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        d = WEB.get(self.path)
        self.send_response(200 if d is not None else 404); self.send_header('Content-Length', str(len(d or b''))); self.end_headers(); self.wfile.write(d or b'')

    def log_message(self, *a):
        pass


web = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Web)
threading.Thread(target=web.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{web.server_address[1]}'


def zipped(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        for n, d in files.items():
            z.writestr(zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0)), d)              # 時間固定：同樣的內容每次包起來都一樣
    return b.getvalue()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def build_exe(name, code):
    """用 Windows 內建的編譯器做一個小小的 .exe"""
    f = TMP / f'{name}.exe'
    (TMP / f'{name}.cs').write_text('using System; using System.IO; class P { static int Main(string[] a) { ' + code + ' } }', 'utf-8')
    csc = SYS / 'Microsoft.NET' / 'Framework64' / 'v4.0.30319' / 'csc.exe'
    r = subprocess.run([str(csc), '/nologo', f'/out:{f}', str(TMP / f'{name}.cs')], capture_output=True)
    assert f.is_file(), r.stdout.decode('utf-8', 'replace')
    return f.read_bytes()


# 假的軟體：不管給什麼參數，都印出旁邊 .txt 的內容
FAKE_EXE = build_exe('fake', 'var f = System.Reflection.Assembly.GetExecutingAssembly().Location + ".txt"; if (File.Exists(f)) Console.WriteLine(File.ReadAllText(f)); return 0;')
# 假的官方安裝程式：把假電腦裡 payload/<自己的檔名> 的東西放到定位。假電腦裡有 cancel 這個檔案就當成使用者把它關掉了
FAKE_SETUP = build_exe('setup', '''var pc = Environment.GetEnvironmentVariable("FORGE_FAKE_PC"); if (File.Exists(Path.Combine(pc, "cancel"))) return 2;
var from = Path.Combine(pc, "payload", Path.GetFileNameWithoutExtension(System.Reflection.Assembly.GetExecutingAssembly().Location));
foreach (var f in Directory.GetFiles(from, "*", SearchOption.AllDirectories)) { var to = pc + f.Substring(from.Length); Directory.CreateDirectory(Path.GetDirectoryName(to)); File.Copy(f, to, true); } return 0;''')
SAYS = {'blender': 'Blender {}', 'godot': '{}.stable.official.6b1d9928d', 'git': 'git version {}.windows.1', 'claude': '{} (Claude Code)'}


def put_exe(path, id, ver, text=None):
    """放一個假的軟體在 path，版本是 ver"""
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(FAKE_EXE); Path(f'{path}.txt').write_text(text or SAYS[id].format(ver), 'ascii')
    return path


def python_zip():
    """給 install.ps1 下載的 Python：把正在跑的這一份包起來，只留建 .venv 用得到的"""
    b, home = io.BytesIO(), Path(sys.base_prefix)
    with zipfile.ZipFile(b, 'w') as z:
        for p in [*home.glob('*.exe'), *home.glob('*.dll'), *(home / 'DLLs').glob('*'), *(home / 'Lib').rglob('*')]:
            r = p.relative_to(home)
            if p.is_file() and '__pycache__' not in r.parts and r.parts[:2] not in (('Lib', 'test'), ('Lib', 'site-packages'), ('Lib', 'idlelib'), ('Lib', 'tkinter'), ('Lib', 'lib2to3')):
                z.write(p, 'tools/' + r.as_posix())
    return b.getvalue()


def release_info(ver, godot='4.8', blender='5.3.1', python=None):
    """某個版本的 release.json：文字照真的那一份，網址和內容換成假的"""
    info = json.loads((REAL / 'release.json').read_text('utf-8'))
    info.update(version=ver, api=BASE + '/latest')
    new = {'godot': godot, 'blender': blender}
    for t in info['tools']:
        id = t['id']
        if id == 'python':
            t.update(version=PYV, mb=1, disk=1)
            t.update(python or {'url': '', 'sha256': '', 'inside': '', 'file': sys._base_executable})      # 沒給就直接用正在跑的這一份，不下載
            continue
        v = new.get(id, t['version'])
        if id in new:
            need = '.'.join(v.split('.')[:2])
            t.update(accept=t['accept'].replace(t['need'].replace('.', '\\.'), need.replace('.', '\\.')), need=need)
        file = f'bin/{id}.exe' if not t.get('folder') else t['file']
        data = {f'{id}-in/{file}': FAKE_EXE, f'{id}-in/{file}.txt': SAYS[id].format(v)} if not t.get('folder') else {f'{id}-in/{file}': f'[plugin]\nversion="{v}"\n'}
        WEB[f'/{id}-{v}.zip'] = d = zipped(data)
        t.pop('sha256_url', None)
        t.update(version=v, mb=1, disk=1, url=f'{BASE}/{id}-{v}.zip', sha256=sha(d), inside=f'{id}-in', file=file)
        if t.get('full'):
            WEB[f'/{id}-setup.exe'] = FAKE_SETUP
            t['full'].pop('sha256_url', None); t['full'].update(url=f'{BASE}/{id}-setup.exe', sha256=sha(FAKE_SETUP), mb=1)
    return info


def tree(name, ver, more=(), drop=(), req='', **kw):
    """做一份「某個版本的工具」：真的程式，加上這個版本不一樣的檔案"""
    d = TMP / name; d.mkdir()
    for x in ('orchestrator.py', 'update.py', 'install.ps1', 'install.bat', 'gui.bat', 'gates', 'gui', 'agents', 'templates', 'lang'):
        (shutil.copytree if (REAL / x).is_dir() else shutil.copy)(REAL / x, d / x)
    for p in list(d.rglob('__pycache__')):
        shutil.rmtree(p)
    app_py, real = (d / 'gui' / 'app.py').read_text('utf-8'), 'def make_shortcut(folder=None):'
    assert app_py.count(real) == 1                      # 安裝會在桌面建捷徑：改成建在測試資料夾，不能蓋掉你桌面上真的那一個
    (d / 'gui' / 'app.py').write_text(app_py.replace(real, f'def make_shortcut(folder={str(TMP)!r}):'), 'utf-8')
    (d / 'requirements.txt').write_text('# 沒有套件 ' + req, 'utf-8')
    (d / 'webview' / 'platforms').mkdir(parents=True)   # 代替獨立視窗的套件，不連網安裝
    for f, text in {'clr.py': '', 'webview/__init__.py': '', 'webview/platforms/__init__.py': '', 'webview/platforms/winforms.py': 'is_chromium = True'}.items():
        (d / f).write_text(text, 'utf-8')
    (d / 'old-only.md').write_text('舊版才有', 'utf-8')
    (d / 'release.json').write_text(json.dumps(release_info(ver, **kw)), 'utf-8')
    for f, text in dict(more).items():
        (d / f).parent.mkdir(parents=True, exist_ok=True); (d / f).write_text(text, 'utf-8')
    for f in drop:
        (d / f).unlink()
    return d


def pack(d):
    return zipped({f'iciici-forge/{p.relative_to(d).as_posix()}': p.read_bytes() for p in d.rglob('*') if p.is_file()})


def publish(d, ver, digest=None, tag=None, info=None):
    """假裝在 GitHub 發布 d 這一份"""
    data = d if isinstance(d, bytes) else pack(d)
    WEB['/forge.zip'], WEB['/release.json'] = data, json.dumps(info).encode() if info else (d / 'release.json').read_bytes() if isinstance(d, Path) else b'{}'
    WEB['/latest'] = json.dumps({'tag_name': tag or f'v{ver}', 'body': f'## v{ver}\n- 改了 <b>東西</b>', 'html_url': 'x', 'assets': [
        {'name': 'install.bat', 'browser_download_url': 'x', 'size': 1},
        {'name': 'release.json', 'browser_download_url': BASE + '/release.json', 'size': 1, 'digest': 'sha256:' + sha(WEB['/release.json'])},
        {'name': f'iciici-forge-{ver}.zip', 'browser_download_url': BASE + '/forge.zip', 'size': len(data), 'digest': digest if digest is not None else 'sha256:' + sha(data)}]}).encode()


def photo(d):
    """整個資料夾現在的樣子（不含更新自己用的 .update 和 .venv 的內容）"""
    return {p.relative_to(d).as_posix(): sha(p.read_bytes()) for p in Path(d).rglob('*') if p.is_file() and not {'.update', '.venv', '__pycache__'} & set(p.relative_to(d).parts[:-1])
            and p.name not in ('.lock-mutex',)}


def finish():
    web.shutdown()
    os.chdir(REAL)
    print(f'\n共 {len(results)} 項，通過 {sum(results)} 項，失敗 {len(results) - sum(results)} 項')
    if all(results):
        drop_temp(_tmp)
    else:
        print('有失敗項目，測試資料夾保留在：', TMP)
    sys.exit(not all(results))
