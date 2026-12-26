#!/usr/bin/env python3
"""
iciici Forge 的安裝和更新（只用 Python 標準函式庫）

平常不用自己執行：第一次安裝雙擊 install.bat，之後在介面左下角的版本按「更新」。也可以用指令：

  .venv/Scripts/python.exe update.py check       看有沒有新版、哪些軟體要跟著換
  .venv/Scripts/python.exe update.py prepare     下載並準備好新版（這時還沒有換掉任何東西）。要換的軟體可以指定裝法：--with blender=portable
  .venv/Scripts/python.exe update.py apply       換成準備好的新版（先關掉介面；會另外開一個視窗做）
  .venv/Scripts/python.exe update.py rollback    回到上一版
  .venv/Scripts/python.exe update.py software    看 Blender、Godot、Git、Claude Code 在哪裡、正不正常。加 --with blender=portable 就是換裝法
  .venv/Scripts/python.exe update.py clean       列出更新後留下來、用不到的舊版軟體。加上名稱才會清掉

怎麼保證不弄壞你的東西：
  - 只換工具自己的檔案。projects/（你的專案、模型、設定）、.git、.claude 一律不碰，新版裡就算有同名的也會拒絕（見 OFF）
  - 你改過的工具檔案，會先另存到 .update/kept/ 再換掉
  - 換之前把舊版整份備份，並寫下日誌；換完先試跑，任何一步失敗就照日誌改回舊版。中途斷電的話，下次開啟時改回來
  - 新套件裝在新的 .venv 裡，全部準備好才換過去；舊的 .venv 留著，退回時直接搬回來
  - 有工作在跑就不更新（跟其他工作用同一個工作鎖）

用到的軟體寫在 release.json：
  - Python 和 GUT 固定附上，放在免安裝版的資料夾
  - Blender、Godot、Git 由使用者選：own 用原本的、full 官方安裝程式、portable 免安裝版、skip 先不裝
  - Claude Code 不幫忙裝，也不記位置：每次看 claude 指令能不能用，沒有就請使用者照官方說明自己裝（release.json 裡有 site 的就是這一種），不擋其他軟體
選了什麼、每個軟體在哪裡，記在 %LOCALAPPDATA%/iciici-forge/software.json，不改環境變數。
免安裝版放在 %LOCALAPPDATA%/iciici-forge/tools/<名稱>-<版本>/（位置可以換）。每個版本各放一個資料夾，所以退回舊版時，舊版要用的還在。
怎麼找電腦上原本就有的軟體寫在 install.ps1，安裝視窗和這裡用同一套。
"""
import argparse, contextlib, hashlib, json, os, re, shutil, stat, subprocess, sys, tempfile, time, urllib.request, zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'gates'))
try:
    import language
    from language import T
except ImportError:                     # 工具的檔案不完整（例如更新到一半斷電）：訊息顯示中文，修復要能照常進行
    language = None

    def T(text, /, **values):
        return text.format(**values) if values else text
WIN = os.name == 'nt'
DATA = Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'iciici-forge'      # 跟 gui/app.py 同一個
STATE = DATA / 'update.json'            # 上次檢查的結果、要不要自動檢查。不放在工具資料夾：AI 工作時那裡的檔案一變就會被當成偷改
SOFT = Path(os.environ.get('FORGE_SOFTWARE') or DATA / 'software.json')       # 每個軟體在哪裡、當初選哪一種裝法
RESULT = DATA / 'update-result.json'    # 更新完的結果，介面重新打開時顯示一次
OFF = {'projects', '.venv', '.update', '.git', '.claude'}         # 更新絕對不碰的資料夾（.venv 另外處理）
CHECK_EVERY = 24 * 3600
AGENT = 'iciici-forge-update'


class Stop(Exception):
    """要告訴使用者的原因，不是程式出錯"""


def say(text):
    print(text, flush=True)


def mark(*a):
    """告訴安裝視窗做到哪裡（@do、@ok、@no 某個軟體，@lock、@unlock 現在能不能取消）。不是從安裝視窗執行的就不印"""
    if os.environ.get('FORGE_WINDOW'):
        print('@' + ' '.join(a), flush=True)


def load(p, default=None):
    try:
        return json.loads(Path(p).read_text('utf-8'))
    except (OSError, ValueError):
        return default


def save(p, data):
    """先寫到旁邊再換過去：寫到一半斷電也不會留下半個檔案"""
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1); f.flush(); os.fsync(f.fileno())
    patient(os.replace, tmp, p)


def patient(f, *a, tries=20):
    """防毒軟體、OneDrive 可能正好在用那個檔案，等一下再試"""
    for i in range(tries):
        try:
            return f(*a)
        except PermissionError:
            if i == tries - 1:
                raise
            time.sleep(0.25)


def rmtree(p):
    def retry(f, path, _):
        os.chmod(path, stat.S_IWRITE); f(path)          # 唯讀的檔案要先改成可寫，Windows 才刪得掉
    if Path(p).exists():
        shutil.rmtree(p, onerror=retry)


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def number(v):
    """'v1.2.3' → (1, 2, 3)；看不懂就是 None"""
    m = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)', str(v or ''))
    return m and tuple(map(int, m.groups()))


def release(root=ROOT):
    d = load(Path(root) / 'release.json')
    if not isinstance(d, dict) or not number(d.get('version')):
        raise Stop(T('{x} 不見了或讀不懂', x=Path(root) / 'release.json'))
    return d


# ---------- 下載 ----------
def curl(url, *args, **kw):
    """用 Windows 內建的 curl（Windows 10 1803 起都有）。剛裝好的 Windows 還沒存下某些網站的憑證，Python 自己連會失敗，curl 會請系統去補。沒有 curl 就回傳 None"""
    exe = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'curl.exe' if WIN else shutil.which('curl')
    if not exe or not Path(exe).is_file():
        return None
    only = ['--proto', '=https', '--proto-redir', '=https'] if url.startswith('https:') else []         # 不准轉到沒加密的網址
    return subprocess.Popen([str(exe), '-sSfL', *only, '-A', AGENT, '--connect-timeout', '30', *args, url], stdin=subprocess.DEVNULL, stderr=subprocess.PIPE,
                            **({'creationflags': subprocess.CREATE_NO_WINDOW} if WIN else {}), **kw)


def fetch(url):
    """小檔案：直接回傳內容"""
    p = curl(url, '--max-time', '30', stdout=subprocess.PIPE)
    if not p:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=30) as r:
            return r.read()
    out, err = p.communicate()
    if p.returncode:
        raise OSError(err.decode('utf-8', 'replace').strip() or T('curl 回傳碼 {returncode}', returncode=p.returncode))
    return out


def download(url, dst, want, name, mb, say):
    """下載並核對 SHA-256。斷線會接著抓；內容不對就刪掉並停下"""
    say(T('下載 {name}（約 {mb} MB）', name=name, mb=mb))
    dst = Path(dst)
    for attempt in range(4):
        try:
            p = curl(url, '-C', '-', '-o', str(dst), stdout=subprocess.DEVNULL)
            if p:
                shown = 0
                while p.poll() is None:
                    time.sleep(0.3)
                    done = dst.stat().st_size / (1 << 20) if dst.exists() else 0
                    if done >= shown + (1 if os.environ.get('FORGE_WINDOW') else max(5, mb / 10)):
                        shown = done; say(T('  {name}：{done:.0f}／約 {mb} MB', name=name, done=done, mb=mb))
                if p.returncode:
                    raise OSError(p.stderr.read().decode('utf-8', 'replace').strip() or T('curl 回傳碼 {returncode}', returncode=p.returncode))
            else:
                with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=60) as r, open(dst, 'wb') as f:
                    shutil.copyfileobj(r, f)
            break
        except OSError as e:
            if attempt == 3:
                raise Stop(T('{name} 下載失敗：{e}\n請檢查網路後再試一次。下載網址：{url}', name=name, e=e, url=url))
            if 'range' in str(e).lower() or '416' in str(e):          # 伺服器不能接著抓，從頭來
                dst.unlink(missing_ok=True)
            say(T('  {name}：斷線了，再試一次（{e}）', name=name, e=e)); time.sleep(2 * attempt + 1)
    if sha256(dst) != want.lower():
        dst.unlink()
        raise Stop(T('{name} 下載回來的檔案不完整，或內容跟官方的不一樣（SHA-256 不符），已刪掉，沒有安裝。請再試一次；一直這樣的話，可能是網路或防毒軟體擋住了', name=name))


def long(p):
    """Windows 的路徑超過 260 個字會失敗，加上這個開頭就不受限"""
    p = str(Path(p).resolve())
    return '\\\\?\\' + p if WIN and not p.startswith('\\\\') else p


# ---------- 用到的軟體 ----------
HIDE = {'creationflags': subprocess.CREATE_NO_WINDOW} if WIN else {}
HOW = {'own': T('用原本的'), 'full': T('完整安裝'), 'portable': T('免安裝版'), 'skip': T('先不裝')}


def bundled(info):
    """固定附上的：Python、GUT"""
    return [t for t in info['tools'] if not t.get('need')]


def wanted(info):
    """用到的軟體：Blender、Godot、Git 由使用者選裝法；Claude Code 只看有沒有，不幫忙裝"""
    ts = [t for t in info['tools'] if t.get('need')] + [info[k] for k in ('claude',) if info.get(k)]
    order = ('blender', 'godot', 'claude', 'git')
    return sorted(ts, key=lambda t: order.index(t['id']) if t['id'] in order else 9)


def records():
    d = load(SOFT) or {}
    return {'dirs': d.get('dirs') or [], 'tools': d.get('tools') or {}, 'last': d.get('last') or {}}


def key(t):
    """Blender、Godot 每個需要的版本各記一筆：退回舊版、或舊遊戲要繼續用舊的 Godot 時，才知道舊的在哪裡"""
    return f"{t['id']} {t['need']}" if t.get('env') and t.get('need') else t['id']


def remember(t, how, path='', version=''):
    d = records()
    d['last'][t['id']] = how
    d['tools'].pop(key(t), None)
    if how != 'skip':
        d['tools'][key(t)] = {'how': how, 'path': str(path), 'version': version}
    save(SOFT, d)


def tools_dirs():
    """免安裝版放在哪裡。換過位置的話，以前的也要找，裡面可能還有正在用的"""
    one = os.environ.get('FORGE_TOOLS')
    return [Path(one)] if one else [*map(Path, records()['dirs'])] or [DATA / 'tools']


def tools_dir():
    return tools_dirs()[0]


def set_tools_dir(path):
    d = records()
    old = [str(x) for x in tools_dirs() if x.exists()]
    d['dirs'] = [str(path)] + [x for x in dict.fromkeys(d['dirs'] + old) if os.path.normcase(x) != os.path.normcase(str(path))]
    save(SOFT, d)


def tool_path(t):
    """這套工具自己下載的那一份；沒有就是 None"""
    for base in tools_dirs() if t.get('file') else ():
        d = base / f"{t['id']}-{t['version']}"
        f = d / t['file']
        if f.is_file():
            return d if t.get('folder') else f
    return None


def ask_version(path):
    """執行一次，問它是哪一版。回傳它印出來的字，跑不起來就是空字串"""
    try:
        r = subprocess.run([str(path), '--version'], capture_output=True, timeout=60, stdin=subprocess.DEVNULL, **HIDE)
        return r.stdout.decode('utf-8', 'replace').strip() if not r.returncode else ''
    except (OSError, ValueError, subprocess.SubprocessError):
        return ''


def judge(t, text):
    """它印出來的版本合不合用：(能不能用, 版本, 不能用的原因)。install.ps1 的 Get-Verdict 是同一套規則，要改就兩邊一起改"""
    m = re.search(t['ver'], text, re.M)
    if not m:
        return False, '', T('打開後沒有回報版本，這裡沒辦法用')
    v = m[1]
    if '.mono.' in text:
        return False, v, T('是寫 C# 用的 .NET 版，這裡要用一般版的 {need}', need=t['need'])
    if t.get('accept') and not re.search(t['accept'], text, re.M) or t.get('min') and [int(x) for x in re.findall(r'\d+', v)[:2]] < [int(x) for x in t['min'].split('.')]:
        return False, v, T('是 {v}，但這裡需要 {need}{x}', v=v, need=t['need'], x='' if t.get('accept') else T(' 以上'))
    return True, v, ''


def own_copy(t):
    """使用者自己裝好、版本也對的 GUT（環境變數 GUT_DIR），不用再下載；沒有就是 None"""
    v = t.get('folder') and os.environ.get(t['env'])
    try:
        return v if v and re.search(t['accept'], (Path(v) / t['file']).read_text('utf-8'), re.M) else None
    except (OSError, ValueError):
        return None


def machine_path():
    """Windows 設定裡的 PATH。剛裝好的軟體，要重開程式才會出現在自己的 PATH 裡；直接讀設定就不用等"""
    fake = os.environ.get('FORGE_FAKE_PC')
    if fake:                                             # 測試用的假電腦
        return os.pathsep.join((load(Path(fake) / 'pc.json') or {}).get('path') or [])
    out = []
    if WIN:
        import winreg
        for top, name in ((winreg.HKEY_CURRENT_USER, 'Environment'), (winreg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Control\Session Manager\Environment')):
            with contextlib.suppress(OSError), winreg.OpenKey(top, name) as k:
                out.append(os.path.expandvars(str(winreg.QueryValueEx(k, 'Path')[0])))
    return os.pathsep.join(out)


def which(t, env=os.environ):
    p = env.get('PATH')
    v = env.get(t['env']) if t.get('env') else t['id']
    f = v and (shutil.which(v, path=p) or (v if Path(v).is_file() else None)) or t.get('env') and shutil.which(t['id'], path=p)
    if not f and t['id'] == 'claude' and WIN:            # 剛裝好的：Windows 設定裡的 PATH，和官方安裝程式放的位置
        fake = os.environ.get('FORGE_FAKE_PC')
        f = shutil.which('claude', path=machine_path() or os.devnull) or (Path(fake) / 'Home' if fake else Path.home()) / '.local' / 'bin' / 'claude.exe'
        f = f if Path(f).is_file() else None
    return f and str(f)


def found(t, env=os.environ):
    """現在會用哪一份：(裝法, 路徑)。lost：記得它在那裡，但檔案不見了；none：沒有。不執行任何程式，所以很快"""
    r = records()['tools'].get(key(t))
    if t.get('site'):                                    # Claude Code：能用 claude 指令就是有。0.1.0 記過位置的，前面都找不到時才用
        old = str((r or {}).get('path') or '')
        f = which(t, env) or (old if old and Path(old).is_file() else '')
        return ('own', f) if f else ('none', '')
    if r and Path(r['path']).is_file():
        return r['how'], r['path']
    p = tool_path(t)
    if p:
        return 'portable', str(p)
    f = which(t, env)
    return ('own', f) if f else ('lost', r['path']) if r else ('none', '')


def use_installed(env=os.environ, root=ROOT):
    """讓工具找得到記下來的 Godot、Blender、GUT、Git、Claude Code。協調器和介面一啟動就呼叫，只影響自己和自己開的程式，不改系統設定。
    想指定別的，到介面的「軟體」換，或在專案的 flow.config.json 填 godot_bin、blender_bin"""
    try:
        info = release(root)
    except Stop:
        return
    for t in bundled(info):
        p = tool_path(t)
        if p and t.get('env'):
            env[t['env']] = str(p)
    for t in wanted(info):
        how, p = found(t, env)
        if how in ('lost', 'none'):
            continue
        if t.get('env'):
            env[t['env']] = p
        elif os.path.normcase(shutil.which(t['id'], path=env.get('PATH')) or '') != os.path.normcase(p):
            env['PATH'] = str(Path(p).parent) + os.pathsep + env.get('PATH', '')
            bash = Path(p).parent.parent / 'bin' / 'bash.exe'
            if t['id'] == 'git' and bash.is_file():
                env['CLAUDE_CODE_GIT_BASH_PATH'] = str(bash)         # Claude Code 執行指令用


SAID = {}                               # 問過版本的程式 {(路徑, 修改時間, 大小): 它印出來的字}：檔案沒變就不用再執行一次


def said(path, run=True):
    try:
        st = os.stat(path)
    except OSError:
        return ''
    k = (str(path), st.st_mtime_ns, st.st_size)
    if k not in SAID and run:
        SAID[k] = ask_version(path)
    return SAID.get(k)


def software(root=ROOT, run=True, info=None):
    """每個軟體現在正不正常。state：ok 正常、lost 不見了、old 版本不合、none 沒有。run 為 False 時不執行程式，還沒問過版本的先當成正常"""
    out = []
    for t in wanted(info or release(root)):
        how, path = found(t)
        state, v, why = how, '', ''
        if path and how != 'lost':
            text = said(path, run)
            ok, v, why = judge(t, text) if text is not None else (True, '', '')
            state = 'ok' if ok else 'old'
        out.append({k: t.get(k, '') for k in ('id', 'name', 'need', 'site')} | {k: T(t.get(k, '')) for k in ('what', 'less', 'note')} | {'how': how, 'path': path, 'state': state, 'version': v, 'why': why, 'skip': records()['last'].get(t['id']) == 'skip'})
    return out


def able(info, missing):
    """缺這些軟體時，合起來算現在不能做什麼、可以做什麼。畫面都用這一份，不要一個軟體一句，合在一起會互相矛盾"""
    no = [j['name'] for j in info.get('jobs', []) if set(j['need']) & set(missing)]
    yes = [j['name'] for j in info.get('jobs', []) if j['name'] not in no]
    if '做模型' in no:
        yes = [T('寫遊戲（模型先用方塊代替）') if n == '寫遊戲' else n for n in yes]
    return {'no': T('、').join(map(T, no)), 'yes': T('、').join(map(T, yes))}


def shell(*args, timeout=300, root=ROOT):
    """執行 install.ps1 的某個功能，結果從檔案拿"""
    with tempfile.TemporaryDirectory(prefix='forge-') as d:
        out = Path(d) / 'out.json'
        env = {k: v for k, v in os.environ.items() if k.upper() != 'PSMODULEPATH'}      # 從 PowerShell 7 開始的話，帶著它 Windows 內建的 PowerShell 會找不到自己的指令
        env['FORGE_LANG'] = language.code if language else 'zh-Hant'
        try:
            r = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-STA', '-File', str(Path(root) / 'install.ps1'), *map(str, args), '-Out', str(out)],
                               capture_output=True, stdin=subprocess.DEVNULL, env=env, timeout=timeout, **HIDE)
        except (OSError, subprocess.SubprocessError) as e:
            raise Stop(T('檢查電腦上的軟體時出錯：{e}', e=e))
        d = load(out)
        if d is None:
            raise Stop(T('檢查電腦上的軟體時出錯：') + (r.stdout + r.stderr).decode('utf-8', 'replace').strip()[-800:])
        if d.get('error'):
            raise Stop(T('檢查電腦上的軟體時出錯：') + d['error'])
        return d


def with_info(info, *args, **kw):
    with tempfile.TemporaryDirectory(prefix='forge-') as d:
        save(Path(d) / 'release.json', info)
        return shell(*args, '-Info', Path(d) / 'release.json', **kw)


def search(info, root=ROOT):
    """找電腦上的軟體，列出每一個可以怎麼選：{'soft': [...], 'fixed': [...]}。內容見 install.ps1 的 Get-Survey"""
    return with_info(info, '-Check', root=root)


def pick(id, info, root=ROOT):
    """開 Windows 的選檔視窗，請使用者指出程式在哪裡。回傳 {'path', 'version', 'ok', 'why'}；按取消的話 path 是空的"""
    return with_info(info, '-Pick', id, root=root, timeout=3600)


def room(folder, mb, what=''):
    """硬碟空間夠不夠"""
    p = Path(folder)
    while not p.exists() and p != p.parent:
        p = p.parent
    free = shutil.disk_usage(p).free / (1 << 20)
    if free < mb:
        raise Stop(T('{anchor} 的空間不夠{what}：大約需要 {x:.1f} GB，剩下 {x2:.1f} GB', anchor=p.anchor or p, what=what, x=mb / 1024, x2=free / 1024))


def checksum(t, name):
    if t.get('sha256'):
        return t['sha256']
    try:
        lines = fetch(t['sha256_url']).decode('utf-8', 'replace').splitlines()
    except OSError as e:
        raise Stop(T('查不到 {name} 的 SHA-256，沒有安裝（{e}）。請檢查網路後再試一次', name=name, e=e))
    want = next((x.split()[0] for x in lines if x.split()[1:] and x.split()[-1].lstrip('*') == name), None)
    if not want:
        raise Stop(T('在 {sha256_url} 找不到 {name} 的 SHA-256，沒有安裝', sha256_url=t['sha256_url'], name=name))
    return want


def install_tool(t, say, base=None):
    """下載免安裝版，解壓縮到自己的資料夾"""
    dst = Path(base or tools_dir()) / f"{t['id']}-{t['version']}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix='.new-', dir=dst.parent))           # 在同一顆硬碟準備好再改名：有這個資料夾就代表是完整的
    try:
        name = t['url'].rsplit('/', 1)[1]
        f, out = tmp / name, tmp / 'x'
        download(t['url'], f, checksum(t, name), f"{t['name']} {t['version']}", t['mb'], say)
        say(T('  解壓縮 {name}', name=t['name']))
        if name.endswith('.7z.exe'):
            r = subprocess.run([str(f), '-y', f'-o{out}'], capture_output=True, stdin=subprocess.DEVNULL, timeout=900)
            if r.returncode:
                raise Stop(T('{name} 解壓縮失敗（回傳碼 {returncode}）', name=t['name'], returncode=r.returncode))
            if (out / 'post-install.bat').exists():      # Git 解開後要做的收尾，平常解壓縮時就會自己做完並刪掉這個檔案
                subprocess.run(['cmd', '/c', 'post-install.bat'], cwd=out, capture_output=True, stdin=subprocess.DEVNULL, timeout=300)
        else:
            with zipfile.ZipFile(f) as z:
                z.extractall(long(out))
        src = out / t['inside']
        if not (src / t['file']).is_file():
            raise Stop(T('{name} 的壓縮檔裡沒有 {file}', name=t['name'], file=t['file']))
        rmtree(dst)                                  # 之前裝的少了檔案（例如被防毒軟體刪掉）才會走到這裡
        patient(os.rename, src, dst, tries=240)      # Blender 有幾千個檔案，防毒軟體剛解開時會掃一陣子
    except (OSError, subprocess.SubprocessError, zipfile.BadZipFile) as e:
        raise Stop(T('{name} 安裝失敗：{e}', name=t['name'], e=e))
    finally:
        with contextlib.suppress(OSError):
            rmtree(tmp)
    return tool_path(t) or dst / t['file']


def usable(info, id, root):
    """電腦上版本對的那幾份，不含這套工具自己下載的"""
    s, mine = next(x for x in search(info, root)['soft'] if x['id'] == id), [os.path.normcase(x) + os.sep for x in map(str, tools_dirs())]
    return [f for f in s['found'] if f['ok'] and not os.path.normcase(f['path']).startswith(tuple(mine))]


def powershell(command, timeout, **env):
    """用 Windows 內建的 PowerShell 執行一行指令。要傳進去的值放在環境變數，不拼進指令裡"""
    e = {k: v for k, v in os.environ.items() if k.upper() != 'PSMODULEPATH'} | env
    return subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', command], stdin=subprocess.DEVNULL, capture_output=True, env=e, timeout=timeout, **HIDE)


def install_full(t, info, say, root=ROOT):
    """下載官方的安裝程式、核對內容，再打開它由使用者自己按。回傳 (路徑, 版本)"""
    full, name = t['full'], f"{t['name']} {t['version']}".strip()
    before = usable(info, t['id'], root)
    room(tempfile.gettempdir(), full['mb'] * 2 + t['disk'])
    tmp = Path(tempfile.mkdtemp(prefix='iciici-forge-'))
    try:
        f = tmp / full['url'].rsplit('/', 1)[1]
        download(full['url'], f, checksum(full, f.name), T('{name} 的安裝程式', name=name), full['mb'], say)
        say(T('打開 {name} 的安裝程式，請照它的畫面按。Windows 問要不要允許時按「是」', name=name))
        mark('lock')
        # Start-Process 跟雙擊檔案一樣，需要管理員權限時 Windows 會問。FORGE_QUIET：在 GitHub 上試裝時用，不顯示畫面
        quiet = bool(os.environ.get('FORGE_QUIET'))
        run = ("$p = Start-Process msiexec -ArgumentList ('/i \"' + $env:FORGE_RUN + '\"" + (' /qn /norestart' if quiet else '') + "') -PassThru") if f.suffix == '.msi' else \
              '$p = Start-Process -FilePath $env:FORGE_RUN -PassThru' + (" -ArgumentList '/VERYSILENT /NORESTART /SUPPRESSMSGBOXES'" if quiet else '')
        try:
            r = powershell("$ErrorActionPreference = 'Stop'; " + run + '; $null = $p.Handle; $p.WaitForExit(); exit $p.ExitCode', 4 * 3600, FORGE_RUN=str(f))
        except (OSError, subprocess.SubprocessError) as e:
            raise Stop(T('{name} 的安裝程式打不開：{e}', name=name, e=e))
        finally:
            mark('unlock')
        now = usable(info, t['id'], root)
        new = [x for x in now if x not in before]
        if not new and (r.returncode or not now):        # 本來就有、又重裝一次的，裝完看起來沒有不同，但回傳碼是 0
            raise Stop(T('沒有裝：{name} 的安裝程式被關掉了，或是沒有裝完', name=t['name']))
        best = (new or now)[0]
        return best['path'], best['version']
    finally:
        with contextlib.suppress(OSError):
            rmtree(tmp)


def take(t, c, info, say, root=ROOT):
    """照使用者選的裝法做一個軟體。c：{'how', 'path'}。做完、確認能用才記下來，失敗的話原本的不變"""
    how, path, v = c['how'], c.get('path') or '', ''
    if t.get('site'):
        raise Stop(T('{name} 不用選裝法或位置：照官方說明裝好後會自己找到。{site}', name=t['name'], site=t['site']))
    if how == 'skip':
        return remember(t, 'skip')
    if how == 'own':
        ok, v, why = judge(t, ask_version(path))
        if not ok:
            raise Stop(T('{name}（{path}）不能用：{why}', name=t['name'], path=path, why=why))
        r = records()['tools'].get(key(t))
        how = r['how'] if r and os.path.normcase(r['path']) == os.path.normcase(path) else 'portable' if tool_path(t) and os.path.normcase(str(tool_path(t))) == os.path.normcase(path) else 'own'
    elif how == 'portable':
        if not t.get('url'):
            raise Stop(T('{name} 沒有免安裝版', name=t['name']))
        path = tool_path(t)
        if not path or not judge(t, ask_version(path))[0]:       # 檔案在、但是打不開（例如被防毒軟體刪掉一部分）：重新下載一份
            path = install_tool(t, say)
        ok, v, why = judge(t, ask_version(path))
        if not ok:
            raise Stop(T('{name} 下載好了，但是不能用：{why}（{path}）', name=t['name'], why=why, path=path))
    elif how == 'full':
        if not t.get('full'):
            raise Stop(T('{name} 沒有完整安裝，只有免安裝版', name=t['name']))
        path, v = install_full(t, info, say, root)
    else:
        raise Stop(T('看不懂的裝法：{how}', how=how))
    remember(t, how, path, v)


def choose(t, choices, state):
    """這個軟體要怎麼做：使用者有選就照選的；沒選又能用就不動；不能用就照上次的裝法。都不行就是 None，要請使用者選。Claude Code 不用選，沒有也不擋"""
    if t.get('site'):
        return {'how': 'keep'}
    if t['id'] in choices:
        return choices[t['id']]
    if state == 'ok':
        return {'how': 'keep'}
    last = records()['last'].get(t['id'])
    return {'how': last} if last in ('portable', 'full', 'skip') else None


def install_tools(info, say, choices=None, strict=True, root=ROOT):
    """準備好這一版要用的軟體。strict（更新時）：有一個不行就整個停下；第一次安裝時不停，回傳每個軟體的結果"""
    if not WIN and not os.environ.get('FORGE_TOOLS'):
        raise Stop(T('自動安裝只支援 Windows'))
    now = {x['id']: x for x in software(root, info=info)}
    todo = [(t, choose(t, choices or {}, now[t['id']]['state'])) for t in wanted(info)]
    ask = [t for t, c in todo if not c]
    if ask:
        raise Stop(T('請先選要怎麼裝：') + T('、').join(f"{t['name']} {t.get('need') or ''}".strip() for t in ask) + T('。用指令更新的話，加上 ') + ' '.join(f"--with {t['id']}=portable" for t in ask) + T('（full 完整安裝、portable 免安裝版、skip 先不裝，或寫程式的完整路徑）'))
    fixed = [t for t in bundled(info) if not tool_path(t) and not own_copy(t)]
    room(tools_dir(), sum(t['mb'] + t['disk'] for t in [*fixed, *(t for t, c in todo if c['how'] == 'portable' and not tool_path(t))]))
    for t in fixed:
        install_tool(t, say)
    out = []
    for t, c in todo:
        r = {'id': t['id'], 'name': t['name'], 'how': c['how'], 'ok': True, 'why': ''}
        if c['how'] != 'keep':
            mark('do', t['id'])
            try:
                take(t, c, info, say, root)
            except Stop as e:
                if strict:
                    raise
                r.update(ok=False, why=str(e)); say(str(e)); mark('no', t['id'])
                d = records(); d['last'][t['id']] = c['how']; save(SOFT, d)
            else:
                mark('ok', t['id'])
        how, path = found(t)
        out.append({**r, 'how': r['how'] if not r['ok'] or r['how'] == 'skip' else how, 'path': '' if how in ('lost', 'none') else path})
    return out


def refill(root, say):
    """回到上一版之前：那一版要用的東西如果清掉了，先下載回來。失敗就不退"""
    old = Path(root) / '.update' / 'old'
    with zipfile.ZipFile(old / 'files.zip') as z:
        info = json.loads(z.read('release.json'))
    try:                                             # 舊的 .venv 認得的是原本那個位置的 Python
        home = Path(re.search(r'^home\s*=\s*(.+?)\s*$', (old / '.venv' / 'pyvenv.cfg').read_text('utf-8', 'replace'), re.M)[1])
    except (OSError, TypeError):
        home = None
    for t in bundled(info):
        if t['id'] == 'python' and home and home.name == f"python-{t['version']}":
            if not (home / t['file']).is_file():
                install_tool(t, say, home.parent)
        elif not tool_path(t) and not own_copy(t):
            install_tool(t, say)
    for t in wanted(info):
        r = records()['tools'].get(key(t))
        if r and r['how'] == 'portable' and not Path(r['path']).is_file():
            install_tool(t, say, Path(r['path']).parents[len(PurePosixPath(t['file']).parts)] if Path(r['path']).name == PurePosixPath(t['file']).name else None)


def size(folder):
    return sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(folder) for f in fs)


def leftovers(root=ROOT, games=None):
    """這套工具自己下載、現在用不到的舊版：[{'name', 'title', 'mb', 'note', 'busy'}]。games：{'godot 4.8': [還在用它的專案], '?': [現在找不到資料夾的專案]}，busy 有內容就不能清"""
    root, games = Path(root), games or {}
    info, use = release(root), [Path(sys.base_prefix)]
    for d in (info, load(root / '.update' / 'new' / 'release.json')):        # 已經準備好、還沒換上去的新版也算在用
        if isinstance(d, dict) and d.get('tools'):
            use += [Path(p) for t in bundled(d) for p in [tool_path(t)] if p]
            use += [Path(p) for t in wanted(d) for how, p in [found(t)] if p]
    back = {}
    with contextlib.suppress(OSError, KeyError, ValueError, zipfile.BadZipFile):
        with zipfile.ZipFile(root / '.update' / 'old' / 'files.zip') as z:
            back = {f"{t['id']}-{t['version']}" for t in json.loads(z.read('release.json'))['tools']}
    names, out = {t['id']: t['name'] for t in info['tools']}, []
    for base in tools_dirs():
        for d in sorted(base.iterdir()) if base.is_dir() else ():
            m = re.fullmatch(r'(python|git|godot|blender|gut)-([\d.]+)', d.name)
            if not m or not d.is_dir() or any(d == p or d in p.parents for p in use):
                continue
            away = T('、').join(T('「{g}」', g=g) for g in games.get('?', [])) if m[1] in ('godot', 'blender') else ''
            busy = sorted({g for k, r in records()['tools'].items() if d in Path(r['path']).parents for g in games.get(k, [])})
            v = back_to(root)
            out.append({'name': str(d), 'id': m[1], 'title': f'{names.get(m[1], m[1])} {m[2]}', 'mb': max(1, round(size(d) / (1 << 20))), 'busy': busy,
                        'note': T('現在不能清，{busy}還在用它', busy=T('、').join((T('「{g}」', g=g) for g in busy))) if busy else T('以後要回到 {v} 時，會再下載一次', v=v) if v and d.name in back else T('{away}的資料夾現在找不到，不確定它用不用得到', away=away) if away else T('沒有影響，現在用不到')})
    return out


def clean(name, root=ROOT, games=None):
    """清掉一個舊版。只清得掉 leftovers 列出來的"""
    x = next((x for x in leftovers(root, games) if x['name'] == name), None)
    if not x:
        raise Stop(T('{name} 不在可以清的清單裡，沒有動它', name=name))
    if x['busy']:
        raise Stop(x['note'])
    d = Path(name); tmp = d.with_name('.old-' + d.name)
    try:
        rmtree(tmp); patient(os.rename, d, tmp)      # 先改名：還有程式在用的話，這一步就會失敗，不會刪到一半
    except OSError:
        raise Stop(T('{title} 還有程式在用，沒有清掉。請關掉它再試一次', title=x['title']))
    for p in d.parent.glob('.old-*'):                # 也順便清掉之前沒刪乾淨的
        with contextlib.suppress(OSError):
            rmtree(p)
    return x


# ---------- 工具自己的檔案 ----------
def safe(rel):
    """新版壓縮檔裡的路徑合不合法：只能是工具資料夾裡面、又不是使用者的資料夾"""
    p = PurePosixPath(rel)
    return bool(p.parts) and not p.is_absolute() and '..' not in p.parts and not re.search(r'[\\:*?"<>|\x00-\x1f]', rel) and p.parts[0].lower().rstrip('. ') not in OFF


def unpack(file, dst):
    """解開新版。檔案都包在同一個最上層資料夾裡，解開時去掉它"""
    with zipfile.ZipFile(file) as z:
        items = [i for i in z.infolist() if not i.is_dir()]
        if not items or len({i.filename.split('/')[0] for i in items}) != 1:
            raise Stop(T('新版的壓縮檔格式不對'))
        for i in items:
            rel = i.filename.partition('/')[2]
            if not safe(rel):
                raise Stop(T('新版的壓縮檔裡有不該有的檔案，沒有更新：{filename}', filename=i.filename))
            out = Path(dst) / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(z.read(i))


def listing(folder):
    """{相對路徑: SHA-256}"""
    out = {}
    for d, dirs, files in os.walk(folder):
        if Path(d) == Path(folder):
            dirs[:] = [x for x in dirs if x not in OFF]
        dirs[:] = [x for x in dirs if x != '__pycache__']
        for f in files:
            p = Path(d) / f
            out[p.relative_to(folder).as_posix()] = sha256(p)
    return out


def installed(root):
    """現在這一版裝了哪些檔案：{'version', 'files': {相對路徑: SHA-256}}。自己解壓縮、沒用安裝程式的就沒有這份清單"""
    d = load(Path(root) / '.update' / 'installed.json') or {}
    return {'version': d.get('version') or (load(Path(root) / 'release.json') or {}).get('version'), 'files': d.get('files') or {}}


def put(data, dst):
    """寫一個檔案：先寫在旁邊再換過去，任何時候都是完整的舊檔或完整的新檔"""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + '.update-tmp')
    with open(tmp, 'wb') as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    if dst.exists():
        os.chmod(dst, stat.S_IWRITE | stat.S_IREAD)
    patient(os.replace, tmp, dst)


def drop(root, rel):
    p = Path(root) / rel
    p.with_name(p.name + '.update-tmp').unlink(missing_ok=True)
    if p.is_file():
        os.chmod(p, stat.S_IWRITE | stat.S_IREAD); patient(p.unlink)
    for d in p.parents:                              # 順便收掉空資料夾
        if d == Path(root):
            break
        try:
            d.rmdir()
        except OSError:
            break


def keep_changed(root, known, coming, say):
    """使用者改過的工具檔案（跟安裝時不一樣，也不是正好等於新版）另存一份。回傳放在哪裡，沒有就是空字串"""
    where = Path(root) / '.update' / 'kept' / f"{installed(root)['version']}-{time.strftime('%Y%m%d-%H%M%S')}"
    names = []
    for rel in sorted(set(known) | set(coming)):
        p = Path(root) / rel
        if p.is_file() and sha256(p) not in (known.get(rel), coming.get(rel)):
            (where / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, where / rel); names.append(rel)
    if names:
        say((T('你改過這些工具檔案，原本的內容另存在 {where}：', where=where) if known else T('這一份沒有安裝紀錄，分不出你改過哪些檔案。跟新版不一樣的都另存在 {where}：', where=where)) + T('、').join(names))
    return str(where) if names else ''


# ---------- 換版本 ----------
def make_venv(new, info, say):
    """在準備區建好新的 .venv 並裝好套件"""
    py = next((tool_path(t) for t in info['tools'] if t['id'] == 'python'), None) or getattr(sys, '_base_executable', sys.executable)
    say(T('建立 Python 環境並安裝套件'))
    rmtree(new / '.venv')
    env = {k: v for k, v in os.environ.items() if not k.startswith('PYTHON') and k != 'VIRTUAL_ENV'} | {'PYTHONUTF8': '1'}         # 有的套件要現場打包，會把路徑寫進檔案；不用 UTF-8 的話，路徑有中文就會失敗
    quiet = {'creationflags': subprocess.CREATE_NO_WINDOW} if WIN else {}
    for cmd in ([str(py), '-m', 'venv', str(new / '.venv')],
                [str(venv_python(new)), '-m', 'pip', 'install', '--no-input', '--disable-pip-version-check', '-q', '-r', str(new / 'requirements.txt')]):
        r = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, env=env, **quiet)
        if r.returncode:
            raise Stop(T('Python 環境建立失敗：\n') + (r.stdout + r.stderr).decode('utf-8', 'replace').strip()[-1500:])


def venv_python(root):
    return Path(root) / '.venv' / ('Scripts/python.exe' if WIN else 'bin/python')


def venv_fits(root, new, info):
    """現在的 .venv 能不能直接給新版用：套件清單和 Python 版本都一樣，而且還能動"""
    try:
        cfg = (Path(root) / '.venv' / 'pyvenv.cfg').read_text('utf-8', 'replace')
        want = next(t['version'] for t in info['tools'] if t['id'] == 'python')
        if (Path(root) / 'requirements.txt').read_bytes() != (Path(new) / 'requirements.txt').read_bytes() or not re.search(rf'^version\s*=\s*{re.escape(want)}\b', cfg, re.M):
            return False
        return subprocess.run([str(venv_python(root)), '-c', ''], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.SubprocessError, StopIteration):
        return False


def make_ready(root, say, choices=None, strict=True):
    """新版的檔案已經在 .update/new：把它需要的軟體和套件都準備好。到這裡為止，現在這一版完全沒有動。回傳每個軟體的結果"""
    new = Path(root) / '.update' / 'new'
    info = release(new)
    done = install_tools(info, say, choices, strict, new)
    if not venv_fits(root, new, info):
        make_venv(new, info, say)
    save(Path(root) / '.update' / 'ready.json', {'version': info['version']})
    return done


def swap(root, say):
    """把 .update/new 換上去。失敗就改回來，並丟出原因"""
    root = Path(root); up, new = root / '.update', root / '.update' / 'new'
    was, info, coming = installed(root), release(new), listing(new)
    kept = keep_changed(root, was['files'], coming, say)
    say(T('備份現在這一版'))
    rmtree(up / 'old'); (up / 'old').mkdir(parents=True)
    have = [r for r in sorted(set(was['files']) | set(coming)) if (root / r).is_file()]
    with open(up / 'old' / 'files.zip', 'wb') as f:
        with zipfile.ZipFile(f, 'w', zipfile.ZIP_DEFLATED) as z:
            for r in have:
                z.write(root / r, r)
        f.flush(); os.fsync(f.fileno())              # 備份確定寫進硬碟了，才開始換
    undo = {**was, 'to': info['version'], 'added': sorted(set(coming) - set(have)), 'venv': (new / '.venv').exists(), 'had_venv': (root / '.venv').exists()}
    save(up / 'journal.json', undo)                  # 從這裡開始，中斷了就要照它改回來
    try:
        say(T('換成 v{version}', version=info['version']))
        for r in coming:
            put((new / r).read_bytes(), root / r)
        for r in set(was['files']) - set(coming):    # 新版不要的舊檔案
            drop(root, r)
        if undo['venv']:
            if undo['had_venv']:
                patient(os.rename, root / '.venv', up / 'old' / '.venv')
            patient(os.rename, new / '.venv', root / '.venv')
        say(T('試跑新版'))
        r = subprocess.run([str(venv_python(root)), str(root / 'update.py'), 'selftest'], cwd=root, capture_output=True, stdin=subprocess.DEVNULL, timeout=300,
                           env={k: v for k, v in os.environ.items() if not k.startswith('PYTHON')} | {'PYTHONIOENCODING': 'utf-8', 'PYTHONDONTWRITEBYTECODE': '1'})
        if r.returncode:
            raise Stop(T('新版試跑沒有過：\n') + (r.stdout + r.stderr).decode('utf-8', 'replace').strip()[-1500:])
        save(up / 'installed.json', {'version': info['version'], 'files': coming})
    except BaseException as e:
        say(T('沒有成功，改回原本的版本'))
        restore(root)
        raise e if isinstance(e, Stop) else Stop(T('更新失敗：{e}', e=e))
    os.replace(up / 'journal.json', up / 'old' / 'undo.json')         # 完成：日誌變成「回到上一版」要用的資料
    with contextlib.suppress(OSError):
        (up / 'ready.json').unlink(missing_ok=True); rmtree(new)
    return kept


def restore(root):
    """照日誌改回換之前的樣子。做到一半又被中斷也沒關係，再做一次結果一樣"""
    up = Path(root) / '.update'
    undo = load(up / 'journal.json')
    if not undo:
        raise Stop(T('沒有可以改回去的版本'))
    with zipfile.ZipFile(up / 'old' / 'files.zip') as z:
        for r in z.namelist():
            put(z.read(r), Path(root) / r)
    for r in undo['added']:
        drop(root, r)
    venv, old = Path(root) / '.venv', up / 'old' / '.venv'
    if undo['venv'] and (old.exists() or not undo['had_venv']):      # old 不在、但原本有 .venv：還沒換到那一步，不用動
        rmtree(up / 'bad.venv')
        if venv.exists():
            patient(os.rename, venv, up / 'bad.venv')
        if old.exists():
            patient(os.rename, old, venv)
        with contextlib.suppress(OSError):
            rmtree(up / 'bad.venv')
    if undo['files']:
        save(up / 'installed.json', {'version': undo['version'], 'files': undo['files']})
    else:
        (up / 'installed.json').unlink(missing_ok=True)
    (up / 'ready.json').unlink(missing_ok=True)      # 準備好的那一份可能已經拆開用過，下次更新要重新準備
    (up / 'journal.json').unlink()
    return undo['version']


# ---------- 不能同時做的事 ----------
class Only:
    """正在換版本的記號（.update/running，握在手上直到做完；程式當掉系統會自動放開）"""
    def __init__(self, root):
        self.path, self.f = Path(root) / '.update' / 'running', None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.f = open(self.path, 'a+b')
        try:
            if WIN:
                import msvcrt
                self.f.seek(0); msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.f.close()
            raise Stop(T('已經有另一個視窗正在更新，請等它做完'))
        return self

    def __exit__(self, *_):
        self.f.close()


@contextlib.contextmanager
def no_jobs(root):
    """拿到工作鎖才繼續：有工作在跑就停下。上次工作中斷留下的東西也會先還原"""
    if not (Path(root) / 'orchestrator.py').is_file():
        yield                                        # 第一次安裝
        return
    sys.path[:0] = [str(root)]; sys.dont_write_bytecode = True
    try:
        import orchestrator as O
    except Exception as e:                           # 工具壞了，正要靠重新安裝修好：看不懂鎖就只看檔案在不在
        jobs = Path(root) / 'projects'
        if (jobs / '.lock').exists() or list((jobs / '.jobs').glob('*.json')):
            raise Stop(T('工具的檔案壞了（{e}），看不出有沒有工作在跑。確定沒有的話，先刪掉 projects/.lock 和 projects/.jobs 再試一次', e=e))
        yield
        return
    try:
        lock = O.JobLock(T('更新工具'))
        lock.__enter__()
    except O.LockBusy as e:
        raise Stop(str(e))
    try:
        yield
    finally:
        lock.__exit__()


def in_use(root):
    """這份工具的 Python 是不是還有程式在用（介面、工作、測試）。Windows 不准改正在執行的程式檔，所以試著用可以寫的方式打開就知道"""
    for n in ('python.exe', 'pythonw.exe') if WIN else ():
        try:
            open(Path(root) / '.venv' / 'Scripts' / n, 'r+b').close()
        except FileNotFoundError:
            pass
        except OSError:
            return True
    return False


def wait_idle(root, sec, say):
    end, told = time.time() + sec, False
    while in_use(root):
        if time.time() > end:
            raise Stop(T('還有 iciici Forge 的視窗或工作開著，沒有更新。請全部關掉再試一次'))
        if not told:
            told = True; say(T('等 iciici Forge 關閉…（還開著的話請關掉）'))
        time.sleep(0.5)
    if told:
        time.sleep(1)


def startup():
    """介面啟動時先問：正在更新、或上次更新做到一半，就不要開。回傳 (狀態, 要告訴使用者的話)。狀態：空字串 可以開、busy 正在更新、broken 要先用 launch('repair') 改回來"""
    if not (ROOT / '.update' / 'running').exists():
        return '', ''
    try:
        with Only(ROOT):
            broken = (ROOT / '.update' / 'journal.json').exists()
    except Stop:
        return 'busy', T('正在更新，做完會自動打開，請稍等。')
    return ('broken', T('上次更新做到一半被中斷。會另外開一個視窗改回原本的版本，做完再自動打開。')) if broken else ('', '')


# ---------- 找新版 ----------
def check(root=ROOT):
    """問 GitHub 最新的正式版，記下來並回傳。只送出這個請求，不含任何你的資料"""
    info = release(root)
    url = info.get('api') or f"https://api.github.com/repos/{info['repo']}/releases/latest"
    d = {}
    try:
        r = json.loads(fetch(url))
        a = next((a for a in r['assets'] if re.fullmatch(r'iciici-forge-[\d.]+\.zip', a['name'])), None)
        b = next((a for a in r['assets'] if a['name'] == 'release.json'), None)
        if not a or not b or not number(r['tag_name']):
            raise ValueError(T('最新的發布裡沒有安裝檔'))
        need = fetch(b['browser_download_url'])          # 新版要用哪些軟體：下載之前就要能列給使用者看
        if f'sha256:{hashlib.sha256(need).hexdigest()}' != b.get('digest'):
            raise ValueError(T('release.json 的內容跟 GitHub 記錄的不一樣'))
        d.update(latest={'version': '.'.join(map(str, number(r['tag_name']))), 'notes': str(r.get('body') or '')[:20000], 'page': r.get('html_url'), 'url': a['browser_download_url'],
                         'size': a['size'], 'sha256': str(a.get('digest') or '').removeprefix('sha256:'), 'info': json.loads(need)}, error='')
    except (OSError, ValueError, KeyError, TypeError) as e:
        d['error'] = T('還沒有發布過任何版本') if '404' in str(e) else T('查不到新版（{e}）', e=e)
    d = {**(load(STATE) or {}), **d, 'checked': time.time()}      # 查完才讀舊的紀錄：連線可能要半分鐘，這段時間你可能關掉了「每天自動看一次」
    save(STATE, d)
    return d


def is_git(root=ROOT):
    return (Path(root) / '.git').exists()


def auto_check():
    """介面啟動時在背景做：一天最多一次，可以關掉"""
    d = load(STATE) or {}
    if d.get('auto', True) and not is_git() and time.time() - d.get('checked', 0) > CHECK_EVERY:
        check()


def newer(root=ROOT, d=None):
    """比現在新的那一版；沒有就是 None"""
    lt = (d or load(STATE) or {}).get('latest')
    return lt if lt and number(lt['version']) > number(release(root)['version']) else None


def back_to(root=ROOT):
    """可以回到哪一版；沒有就是空字串"""
    v = (load(Path(root) / '.update' / 'old' / 'undo.json') or {}).get('version')
    return v if v and v != release(root)['version'] else ''


def changes(info, root=ROOT):
    """換成 info 這一版，哪些軟體要跟著換：[(軟體, 現在的狀態)]"""
    now = {x['id']: x for x in software(root, info=info)}
    return [(t, now[t['id']]) for t in wanted(info) if now[t['id']]['state'] != 'ok' and not t.get('site')]


def preview(root=ROOT):
    """更新之前列給使用者看：哪些軟體要換、可以怎麼選、要下載多少。不下載、不改任何東西"""
    lt = newer(root)
    if not lt:
        raise Stop(T('已經是最新版'))
    info, last = lt['info'], records()['last']
    was = {t['id']: t.get('need') or t['version'] for t in [*bundled(release(root)), *wanted(release(root))]}
    need = {t['id'] for t, _ in changes(info, root)}
    soft = search(info, root)['soft'] if need else []
    fixed = [t for t in bundled(info) if not tool_path(t) and not own_copy(t)]
    return {'version': lt['version'], 'mb': max(1, round(lt['size'] / (1 << 20))) + sum(t['mb'] for t in fixed), 'change': [{**x, 'was': was.get(x['id'], ''), 'last': last.get(x['id'], '')} for x in soft if x['id'] in need],
            'same': [{'name': t['name'], 'how': found(t)[0]} for t in wanted(info) if t['id'] not in need and found(t)[0] not in ('lost', 'none')], 'fixed': [{'name': t['name'], 'was': was.get(t['id'], ''), 'version': t['version'], 'mb': t['mb']} for t in fixed]}


def status():
    """給介面顯示"""
    d, res = load(STATE) or {}, load(RESULT)
    if d.get('latest'):
        d['latest'] = {k: v for k, v in d['latest'].items() if k != 'info'}
    return {'version': release()['version'], 'git': is_git(), 'auto': d.get('auto', True), 'checked': d.get('checked'), 'error': d.get('error', ''), 'latest': d.get('latest'),
            'newer': None if is_git() else newer(d=d), 'ready': (load(ROOT / '.update' / 'ready.json') or {}).get('version'), 'back': '' if is_git() else back_to(),
            'result': res if res and res.get('root') == str(ROOT) else None}


GIT_NOTE = T('這一份是用 git 下載的，請用 git pull 更新，再執行 .venv/Scripts/python.exe -m pip install -r requirements.txt')


def prepare(root=ROOT, say=say, choices=None):
    """下載新版並準備好，不動現在這一版。choices：要換的軟體選了哪種裝法 {名稱: {'how', 'path'}}。回傳準備好的版本"""
    if is_git(root):
        raise Stop(GIT_NOTE)
    d = check(root)
    lt = newer(root, d)
    if not lt:
        raise Stop(d.get('error') or T('已經是最新版'))
    if not re.fullmatch(r'[0-9a-f]{64}', lt['sha256']):
        raise Stop(T('GitHub 沒有提供這一版的 SHA-256，沒辦法確認下載的內容，所以沒有更新'))
    with no_jobs(root):
        up = Path(root) / '.update'
        if (up / 'journal.json').exists():
            raise Stop(T('上次更新做到一半被中斷，請先關掉介面再打開一次，讓它改回來'))
        (up / 'ready.json').unlink(missing_ok=True); rmtree(up / 'new'); up.mkdir(exist_ok=True)
        f = up / 'download.zip'; f.unlink(missing_ok=True)
        try:
            download(lt['url'], f, lt['sha256'], f"iciici Forge v{lt['version']}", max(1, round(lt['size'] / (1 << 20))), say)
            unpack(f, up / 'new')
        finally:
            f.unlink(missing_ok=True)
        if release(up / 'new')['version'] != lt['version']:
            raise Stop(T('下載的內容寫的是 v{version}，跟發布的 v{version2} 不一樣，沒有更新', version=release(up / 'new')['version'], version2=lt['version']))
        make_ready(root, say, choices)
        v = lt['version']
    say(T('v{v} 準備好了，還沒有換上去', v=v))
    return v


# ---------- 在另外的視窗換版本 ----------
def launch(action, then=''):
    """換版本時要換掉正在用的 .venv，所以由 .venv 外面的 Python 開另一個視窗來做，這邊要馬上結束。更新用新版自己的 update.py 來做"""
    new = ROOT / '.update' / 'new'
    src = new if action == 'apply' else ROOT
    py = next((tool_path(t) for t in release(src)['tools'] if t['id'] == 'python'), None) or getattr(sys, '_base_executable', sys.executable)
    DATA.mkdir(parents=True, exist_ok=True)
    subprocess.Popen([str(py), '-I', '-X', 'utf8', str(src / 'update.py'), action, '--root', str(ROOT), *(['--then', then] if then else [])], cwd=DATA,
                     **({'creationflags': subprocess.CREATE_NEW_CONSOLE} if WIN else {}))


def reopen(root, then):
    if not venv_python(root).exists():
        say(T('沒辦法重新打開。請重新執行 install.bat 修復')); return False
    if then == 'app':
        subprocess.Popen([str(Path(root) / '.venv' / 'Scripts' / 'pythonw.exe'), str(Path(root) / 'gui' / 'app.py')], cwd=root)
    elif then == 'browser':
        subprocess.Popen(['cmd', '/c', r'.\gui.bat'], cwd=root, creationflags=subprocess.CREATE_NEW_CONSOLE)
    return True


def change(action, root, then=''):
    """apply、rollback、repair 的本體：在 .venv 外面執行。結果寫下來給介面看，再把介面打開"""
    root, up = Path(root), Path(root) / '.update'
    was, kept, text = installed(root)['version'], '', ''
    try:
        with Only(root):
            wait_idle(root, 60, say)
            if (up / 'journal.json').exists():
                v = restore(root); text = T('上次更新做到一半被中斷，已經改回 v{v}', v=v)
                with contextlib.suppress(Stop), no_jobs(root):         # 順便清掉那次留下的工作鎖
                    pass
            elif action == 'repair':
                text = T('沒有需要修復的地方')
            elif action == 'apply':
                if not (up / 'ready.json').exists():
                    raise Stop(T('還沒有準備好的新版，請先執行 update.py prepare'))
                with no_jobs(root):
                    kept = swap(root, say)
                text = T('已經從 v{was} 更新到 v{version}', was=was, version=release(root)['version'])
            else:
                if not back_to(root):
                    raise Stop(T('沒有上一版可以回去'))
                with no_jobs(root):
                    refill(root, say)
                    kept = keep_changed(root, installed(root)['files'], {}, say)
                    patient(os.replace, up / 'old' / 'undo.json', up / 'journal.json')         # 從這裡開始，中斷了下次打開會照它繼續改完，不會留下新舊混在一起的檔案
                    v = restore(root); rmtree(up / 'old')
                text = T('已經從 v{was} 回到 v{v}', was=was, v=v)
        ok = True
    except Exception as e:
        ok, text = False, str(e) if isinstance(e, Stop) else T('出錯了：{e!r}', e=e)
    say(('' if ok else T('沒有成功：')) + text)
    with contextlib.suppress(OSError):
        save(RESULT, {'root': str(root), 'ok': ok, 'text': text, 'kept': kept, 'version': installed(root)['version']})
    if then and not reopen(root, then) or not then and sys.stdin and sys.stdin.isatty():
        with contextlib.suppress(EOFError):
            input(T('按 Enter 關閉'))
    return ok


def selftest():
    """用新的 .venv 試跑：主要的程式都載得起來、套件也在。不讀也不改你的專案"""
    sys.path[:0] = [str(ROOT), str(ROOT / 'gui'), str(ROOT / 'gates')]
    for f in [*ROOT.glob('*.py'), *ROOT.glob('gui/*.py'), *ROOT.glob('gates/**/*.py')]:
        compile(f.read_text('utf-8'), str(f), 'exec')
    import orchestrator, server                                                          # noqa: F401
    if WIN:
        import app, clr, webview                                                         # noqa: F401
    say(f"OK v{release()['version']}")


# ---------- 第一次安裝（由 install.ps1 呼叫）----------
def install(src, root, yes=False, plan=None):
    """plan：安裝視窗裡選好的 {'tools': 免安裝版放哪裡, 'choices': {名稱: {'how', 'path'}}, 'result': 結果寫到哪裡}。
    yes：沒選的軟體，電腦上有能用的就用，沒有就用免安裝版"""
    root, plan = Path(root), plan or {}
    if is_git(root):
        raise Stop(T('{root} 是用 git 下載的。{git_note}', root=root, git_note=GIT_NOTE))
    if root.exists() and any(x.name != '.update' for x in root.iterdir()) and not (root / 'release.json').is_file():
        raise Stop(T('{root} 裡面已經有別的東西。請換一個空的資料夾', root=root))
    root.mkdir(parents=True, exist_ok=True)
    first, info, choices = not (root / 'release.json').is_file(), release(src), dict(plan.get('choices') or {})
    if plan.get('tools') and not os.environ.get('FORGE_TOOLS'):
        set_tools_dir(plan['tools'])
    if yes:
        now = {x['id']: x['state'] for x in software(src, info=info)}
        need = {t['id'] for t in wanted(info) if t['id'] not in choices and not choose(t, choices, now[t['id']])}
        for x in search(info, src)['soft'] if need else ():
            own = next((o for o in x['options'] if o['how'] == 'own'), None)
            if x['id'] in need:
                choices[x['id']] = own or {'how': 'portable'}
    with Only(root):
        wait_idle(root, 600, say)
        if (root / '.update' / 'journal.json').exists():
            say(T('上次做到一半被中斷，先改回來')); restore(root)
        with no_jobs(root):
            new = root / '.update' / 'new'
            rmtree(new); shutil.copytree(src, new)
            done = make_ready(root, say, choices, strict=False)
            mark('lock')                             # 換檔案的途中不能取消
            swap(root, say)
    py, link, bad = str(venv_python(root)), True, ''
    if WIN:
        def ask(*cmd):                               # 這兩件事失敗或卡住都不影響安裝
            with contextlib.suppress(OSError, subprocess.SubprocessError):
                r = subprocess.run([py, *cmd], cwd=root, capture_output=True, stdin=subprocess.DEVNULL, timeout=60, env=dict(os.environ, PYTHONIOENCODING='utf-8'))
                return r.stdout.decode('utf-8', 'replace').strip() if not r.returncode else None
        link = bool(ask(str(root / 'gui' / 'app.py'), '--shortcut'))
        say(T('已在桌面建立「iciici Forge」捷徑') if link else T('桌面捷徑沒有建成功，可以改成雙擊工具資料夾裡的 gui.bat'))
        bad = ask('-c', "import sys; sys.path.insert(0, 'gui'); import app; print(app.missing() or '')") or ''
        if bad:
            say(T('獨立視窗現在還不能用：{bad}\n在那之前可以雙擊 gui.bat 用瀏覽器開', bad=bad))
    v = release(root)['version']
    if plan.get('result'):
        save(plan['result'], {'version': v, 'root': str(root), 'first': first, 'soft': done, 'link': link, 'window': bad, 'able': able(info, [x['id'] for x in software(root, info=info) if x['state'] != 'ok']), 'tools': str(tools_dir())})
    say(T('\n{x}完成：iciici Forge v{v}\n位置：{root}\n你的專案會放在：{x2}', x=T('安裝') if first else T('更新'), v=v, root=root, x2=root / 'projects'))


def choices_from(items):
    """--with blender=portable → {'blender': {'how': 'portable'}}；等號後面寫路徑就是用原本的"""
    out = {}
    for x in items or ():
        id, _, how = x.partition('=')
        if not how:
            raise Stop(T('--with 要寫成 blender=portable 這樣，收到 {x}', x=x))
        out[id] = {'how': how} if how in ('full', 'portable', 'skip') else {'how': 'own', 'path': how}
    return out


def games(root):
    """哪些專案還在用舊的 Godot、Blender。工具壞了讀不到就當成沒有"""
    with contextlib.suppress(Exception):
        sys.path[:0] = [str(root)]; sys.dont_write_bytecode = True
        import orchestrator as O
        return O.engine_users()
    return {}


def no_popups():
    """之後開的小程式啟動失敗時安靜結束，不跳出 Windows 的錯誤視窗（要人按「確定」才會關）。關掉安裝視窗時，剛好正在啟動的那個會碰到"""
    if WIN:
        import msvcrt
        msvcrt.SetErrorMode(msvcrt.SetErrorMode(1) | 1)      # 1：SEM_FAILCRITICALERRORS，它開的程式也會照著做


def main():
    no_popups()
    ap = argparse.ArgumentParser(description=T('iciici Forge 的安裝和更新'))
    ap.add_argument('action', choices=['check', 'prepare', 'apply', 'rollback', 'repair', 'selftest', 'install', 'software', 'clean'])
    ap.add_argument('name', nargs='?', help=T('clean 用：要清掉哪一個（software 印出來的完整路徑）'))
    ap.add_argument('--root', default=str(ROOT))
    ap.add_argument('--then', default='', choices=['', 'app', 'browser'], help=T('做完之後打開哪一種介面'))
    ap.add_argument('--with', dest='choices', action='append', metavar=T('軟體=裝法'), help=T('prepare、software 用：blender=portable（免安裝版）、full（完整安裝）、skip（先不裝），或程式的完整路徑'))
    ap.add_argument('--from', dest='src', help=T('install 用：解壓縮好的新版'))
    ap.add_argument('--plan', help=T('install 用：安裝視窗選好的內容'))
    ap.add_argument('--yes', action='store_true', help=T('install 用：沒有的軟體直接用免安裝版，不要停下來問'))
    a = ap.parse_args()
    if a.action == 'selftest':
        return selftest()
    if a.action == 'install':
        return install(a.src, a.root, a.yes, load(a.plan) if a.plan else None)
    if a.action == 'software':
        info = release(a.root)
        for id, c in choices_from(a.choices).items():
            t = next((t for t in wanted(info) if t['id'] == id), None)
            if not t:
                raise Stop(T('沒有 {id} 這個軟體', id=id))
            with no_jobs(a.root):
                take(t, c, info, say, a.root)
        for x in software(a.root):
            say(T('{name}：', name=x['name']) + {'ok': T('正常，{how}，{version}，在 {path}', how=HOW.get(x['how'], ''), version=x['version'], path=x['path']), 'lost': T('找不到了，原本在 {path}', path=x['path']), 'old': f"{x['path']} {x['why']}", 'none': T('沒有')}[x['state']] + (T('。{note}。請自己安裝，官方說明：{site}', note=x['note'], site=x['site']) if x['site'] and x['state'] != 'ok' else ''))
        return
    if a.action == 'clean':
        if a.name:
            x = clean(a.name, a.root, games(a.root))
            return say(T('已清掉 {title}（{mb} MB）', title=x['title'], mb=x['mb']))
        for x in leftovers(a.root, games(a.root)):
            say(T('{title}：{mb} MB，{note}\n  {name}', title=x['title'], mb=x['mb'], note=x['note'], name=x['name']))
        return
    if is_git(a.root):
        raise Stop(GIT_NOTE)
    if a.action == 'check':
        d = check(a.root); lt = newer(a.root, d)
        if d['error'] or not lt:
            return say(d['error'] or T('v{version} 已經是最新版', version=release(a.root)['version']))
        ch = changes(lt['info'], a.root)
        last = records()['last']
        say(T('有新版 v{version}（現在是 v{version2}）\n\n{notes}\n', version=lt['version'], version2=release(a.root)['version'], notes=lt['notes']))
        say(T('要跟著換的軟體：') + T('、').join(T('{name} {need}（{x}）', name=t['name'], need=t.get('need') or '', x=T('上次選') + HOW[last[t['id']]] if t['id'] in last else T('要選裝法')) for t, _ in ch) if ch else T('軟體都不用換'))
        return
    if a.action == 'prepare':
        prepare(Path(a.root), choices=choices_from(a.choices))      # 不要直接 return：它回傳版本號，會被當成執行失敗
        return
    if sys.prefix != sys.base_prefix:                # 從 .venv 裡執行的：換到外面的 Python 去做
        launch(a.action, a.then)
        return say(T('會另外開一個視窗來做。做完之前不要打開介面'))
    return None if change(a.action, a.root, a.then) else 1


if __name__ == '__main__':
    with contextlib.suppress(AttributeError, ValueError):
        sys.stdout.reconfigure(errors='replace')
    try:
        sys.exit(main())
    except (Stop, KeyboardInterrupt) as e:
        say(T('\n沒有完成：{e}', e=e or T('已取消')))
        sys.exit(1)
    except OSError as e:                             # 位置不能寫入、硬碟滿了：說原因就好
        say(T('\n沒有完成：{e}', e=e) + (T('\n這個位置不能寫入，或檔案正在用。請換一個位置，或關掉用到它的程式再試一次') if isinstance(e, PermissionError) else ''))
        sys.exit(1)
