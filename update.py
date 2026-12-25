#!/usr/bin/env python3
"""
iciici Forge 的安裝和更新（只用 Python 標準函式庫）

平常不用自己執行：第一次安裝雙擊 install.bat，之後在介面左下角的版本按「更新」。也可以用指令：

  .venv/Scripts/python.exe update.py check       看有沒有新版
  .venv/Scripts/python.exe update.py prepare     下載並準備好新版（這時還沒有換掉任何東西）
  .venv/Scripts/python.exe update.py apply       換成準備好的新版（先關掉介面；會另外開一個視窗做）
  .venv/Scripts/python.exe update.py rollback    回到上一版

怎麼保證不弄壞你的東西：
  - 只換工具自己的檔案。projects/（你的專案、模型、設定）、.git、.claude 一律不碰，新版裡就算有同名的也會拒絕（見 OFF）
  - 你改過的工具檔案，會先另存到 .update/kept/ 再換掉
  - 換之前把舊版整份備份，並寫下日誌；換完先試跑，任何一步失敗就照日誌改回舊版。中途斷電的話，下次開啟時改回來
  - 新套件裝在新的 .venv 裡，全部準備好才換過去；舊的 .venv 留著，退回時直接搬回來
  - 有工作在跑就不更新（跟其他工作用同一個工作鎖）

需要的程式（Python、Git、Godot、Blender、GUT）寫在 release.json，裝在 %LOCALAPPDATA%/iciici-forge/tools/<名稱>-<版本>/，不改系統設定。
每個版本各放一個資料夾，所以退回舊版時，舊版要用的程式還在。
"""
import argparse, contextlib, hashlib, json, os, re, shutil, stat, subprocess, sys, tempfile, time, urllib.request, zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent
WIN = os.name == 'nt'
DATA = Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'iciici-forge'      # 跟 gui/app.py 同一個
STATE = DATA / 'update.json'            # 上次檢查的結果、要不要自動檢查。不放在工具資料夾：AI 工作時那裡的檔案一變就會被當成偷改
RESULT = DATA / 'update-result.json'    # 更新完的結果，介面重新打開時顯示一次
OFF = {'projects', '.venv', '.update', '.git', '.claude'}         # 更新絕對不碰的資料夾（.venv 另外處理）
CHECK_EVERY = 24 * 3600
AGENT = 'iciici-forge-update'


class Stop(Exception):
    """要告訴使用者的原因，不是程式出錯"""


def say(text):
    print(text, flush=True)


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
        raise Stop(f'{Path(root) / "release.json"} 不見了或讀不懂')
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
        raise OSError(err.decode('utf-8', 'replace').strip() or f'curl 回傳碼 {p.returncode}')
    return out


def download(url, dst, want, name, mb, say):
    """下載並核對 SHA-256。斷線會接著抓；內容不對就刪掉並停下"""
    say(f'下載 {name}（約 {mb} MB）')
    dst = Path(dst)
    for attempt in range(4):
        try:
            p = curl(url, '-C', '-', '-o', str(dst), stdout=subprocess.DEVNULL)
            if p:
                shown = 0
                while p.poll() is None:
                    time.sleep(0.3)
                    done = dst.stat().st_size / 1e6 if dst.exists() else 0
                    if done >= shown + max(5, mb / 10):
                        shown = done; say(f'  {name}：{done:.0f}／約 {mb} MB')
                if p.returncode:
                    raise OSError(p.stderr.read().decode('utf-8', 'replace').strip() or f'curl 回傳碼 {p.returncode}')
            else:
                with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=60) as r, open(dst, 'wb') as f:
                    shutil.copyfileobj(r, f)
            break
        except OSError as e:
            if attempt == 3:
                raise Stop(f'{name} 下載失敗：{e}\n請檢查網路後再試一次。下載網址：{url}')
            if 'range' in str(e).lower() or '416' in str(e):          # 伺服器不能接著抓，從頭來
                dst.unlink(missing_ok=True)
            say(f'  {name}：斷線了，再試一次（{e}）'); time.sleep(2 * attempt + 1)
    if sha256(dst) != want.lower():
        dst.unlink()
        raise Stop(f'{name} 下載的內容跟官方公布的不一樣（SHA-256 不符），已刪掉，沒有安裝。請再試一次；一直這樣的話，可能是網路或防毒軟體改了內容')


def long(p):
    """Windows 的路徑超過 260 個字會失敗，加上這個開頭就不受限"""
    p = str(Path(p).resolve())
    return '\\\\?\\' + p if WIN and not p.startswith('\\\\') else p


# ---------- 需要的程式 ----------
def tools_dir():
    return Path(os.environ.get('FORGE_TOOLS') or DATA / 'tools')


def tool_path(t):
    """這套工具自己裝的那一份；沒裝就是 None"""
    d = tools_dir() / f"{t['id']}-{t['version']}"
    f = d / t['file']
    return (d if t.get('folder') else f) if f.is_file() else None


def own_copy(t):
    """使用者自己裝好、版本也對的那一份，不用再下載；沒有就是 None。環境變數有設定但版本不對，也是 None"""
    if t['id'] == 'git':
        return shutil.which('git')
    v = t.get('env') and os.environ.get(t['env'])
    if not v:
        return None
    try:
        if t.get('folder'):
            text = (Path(v) / t['file']).read_text('utf-8')
        else:
            r = subprocess.run([shutil.which(v) or v, '--version'], capture_output=True, timeout=60, stdin=subprocess.DEVNULL, **({'creationflags': subprocess.CREATE_NO_WINDOW} if WIN else {}))
            text = r.stdout.decode('utf-8', 'replace').strip()
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return v if re.search(t['accept'], text, re.M) else None


def use_installed(env=os.environ, root=ROOT):
    """讓工具找得到安裝程式裝的 Godot、Blender、GUT、Git、Claude Code。協調器和介面一啟動就呼叫，只影響自己和自己開的程式，不改系統設定。
    安裝程式只在「使用者沒有版本對的那一份」時才裝，所以裝了就優先用；想指定別的，在 flow.config.json 填 godot_bin、blender_bin"""
    try:
        tools = release(root)['tools']
    except (Stop, KeyError):
        return
    for t in tools:
        p = tool_path(t)
        if p and t.get('env'):
            env[t['env']] = str(p)
        elif p and t['id'] == 'git' and not shutil.which('git', path=env.get('PATH')):
            env['PATH'] = str(p.parent) + os.pathsep + env.get('PATH', '')
            env.setdefault('CLAUDE_CODE_GIT_BASH_PATH', str(p.parent.parent / 'bin' / 'bash.exe'))         # Claude Code 執行指令用
    home = Path.home() / '.local' / 'bin'            # Claude Code 官方安裝程式放的位置，剛裝好時還不在 PATH 裡
    if WIN and not shutil.which('claude', path=env.get('PATH')) and (home / 'claude.exe').is_file():
        env['PATH'] = env.get('PATH', '') + os.pathsep + str(home)


def install_tool(t, say):
    dst = tools_dir() / f"{t['id']}-{t['version']}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix='.new-', dir=dst.parent))           # 在同一顆硬碟準備好再改名：有這個資料夾就代表是完整的
    try:
        name = t['url'].rsplit('/', 1)[1]
        want = t.get('sha256')
        if not want:
            lines = fetch(t['sha256_url']).decode('utf-8', 'replace').splitlines()
            want = next((x.split()[0] for x in lines if x.split()[1:] and x.split()[-1].lstrip('*') == name), None)
            if not want:
                raise Stop(f"在 {t['sha256_url']} 找不到 {name} 的 SHA-256，沒有安裝")
        f, out = tmp / name, tmp / 'x'
        download(t['url'], f, want, f"{t['name']} {t['version']}", t['mb'], say)
        say(f"  解壓縮 {t['name']}")
        if name.endswith('.7z.exe'):
            r = subprocess.run([str(f), '-y', f'-o{out}'], capture_output=True, stdin=subprocess.DEVNULL, timeout=900)
            if r.returncode:
                raise Stop(f"{t['name']} 解壓縮失敗（回傳碼 {r.returncode}）")
            if (out / 'post-install.bat').exists():      # Git 解開後要做的收尾，平常解壓縮時就會自己做完並刪掉這個檔案
                subprocess.run(['cmd', '/c', 'post-install.bat'], cwd=out, capture_output=True, stdin=subprocess.DEVNULL, timeout=300)
        else:
            with zipfile.ZipFile(f) as z:
                z.extractall(long(out))
        src = out / t['inside']
        if not (src / t['file']).is_file():
            raise Stop(f"{t['name']} 的壓縮檔裡沒有 {t['file']}")
        rmtree(dst)                                  # 之前裝的少了檔案（例如被防毒軟體刪掉）才會走到這裡
        patient(os.rename, src, dst, tries=240)      # Blender 有幾千個檔案，防毒軟體剛解開時會掃一陣子
    except (OSError, subprocess.SubprocessError, zipfile.BadZipFile) as e:
        raise Stop(f"{t['name']} 安裝失敗：{e}")
    finally:
        with contextlib.suppress(OSError):
            rmtree(tmp)


def install_tools(info, say):
    miss = [t for t in info['tools'] if not tool_path(t) and not own_copy(t)]
    for t in info['tools']:
        if t not in miss:
            say(f"已經有 {t['name']}：{tool_path(t) or own_copy(t)}")
    if not miss:
        return
    if not WIN and not os.environ.get('FORGE_TOOLS'):
        raise Stop('自動安裝只支援 Windows')
    base = tools_dir(); base.mkdir(parents=True, exist_ok=True)
    need, free = sum(t['mb'] for t in miss) * 5, shutil.disk_usage(base).free / 1e6            # 壓縮檔＋解開後的大小，粗估
    if free < need:
        raise Stop(f'{base} 所在的硬碟空間不夠：大約需要 {need / 1000:.1f} GB，剩下 {free / 1000:.1f} GB')
    for t in miss:
        install_tool(t, say)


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
            raise Stop('新版的壓縮檔格式不對')
        for i in items:
            rel = i.filename.partition('/')[2]
            if not safe(rel):
                raise Stop(f'新版的壓縮檔裡有不該有的檔案，沒有更新：{i.filename}')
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
        say((f'你改過這些工具檔案，原本的內容另存在 {where}：' if known else f'這一份沒有安裝紀錄，分不出你改過哪些檔案。跟新版不一樣的都另存在 {where}：') + '、'.join(names))
    return str(where) if names else ''


# ---------- 換版本 ----------
def make_venv(new, info, say):
    """在準備區建好新的 .venv 並裝好套件"""
    py = next((tool_path(t) for t in info['tools'] if t['id'] == 'python'), None) or getattr(sys, '_base_executable', sys.executable)
    say('建立 Python 環境並安裝套件')
    rmtree(new / '.venv')
    env = {k: v for k, v in os.environ.items() if not k.startswith('PYTHON') and k != 'VIRTUAL_ENV'} | {'PYTHONUTF8': '1'}         # 有的套件要現場打包，會把路徑寫進檔案；不用 UTF-8 的話，路徑有中文就會失敗
    quiet = {'creationflags': subprocess.CREATE_NO_WINDOW} if WIN else {}
    for cmd in ([str(py), '-m', 'venv', str(new / '.venv')],
                [str(venv_python(new)), '-m', 'pip', 'install', '--no-input', '--disable-pip-version-check', '-q', '-r', str(new / 'requirements.txt')]):
        r = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, env=env, **quiet)
        if r.returncode:
            raise Stop('Python 環境建立失敗：\n' + (r.stdout + r.stderr).decode('utf-8', 'replace').strip()[-1500:])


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


def make_ready(root, say):
    """新版的檔案已經在 .update/new：把它需要的程式和套件都準備好。到這裡為止，現在這一版完全沒有動"""
    new = Path(root) / '.update' / 'new'
    info = release(new)
    install_tools(info, say)
    if not venv_fits(root, new, info):
        make_venv(new, info, say)
    save(Path(root) / '.update' / 'ready.json', {'version': info['version']})
    return info['version']


def swap(root, say):
    """把 .update/new 換上去。失敗就改回來，並丟出原因"""
    root = Path(root); up, new = root / '.update', root / '.update' / 'new'
    was, info, coming = installed(root), release(new), listing(new)
    kept = keep_changed(root, was['files'], coming, say)
    say('備份現在這一版')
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
        say(f"換成 v{info['version']}")
        for r in coming:
            put((new / r).read_bytes(), root / r)
        for r in set(was['files']) - set(coming):    # 新版不要的舊檔案
            drop(root, r)
        if undo['venv']:
            if undo['had_venv']:
                patient(os.rename, root / '.venv', up / 'old' / '.venv')
            patient(os.rename, new / '.venv', root / '.venv')
        say('試跑新版')
        r = subprocess.run([str(venv_python(root)), str(root / 'update.py'), 'selftest'], cwd=root, capture_output=True, stdin=subprocess.DEVNULL, timeout=300,
                           env={k: v for k, v in os.environ.items() if not k.startswith('PYTHON')} | {'PYTHONIOENCODING': 'utf-8', 'PYTHONDONTWRITEBYTECODE': '1'})
        if r.returncode:
            raise Stop('新版試跑沒有過：\n' + (r.stdout + r.stderr).decode('utf-8', 'replace').strip()[-1500:])
        save(up / 'installed.json', {'version': info['version'], 'files': coming})
    except BaseException as e:
        say('沒有成功，改回原本的版本')
        restore(root)
        raise e if isinstance(e, Stop) else Stop(f'更新失敗：{e}')
    os.replace(up / 'journal.json', up / 'old' / 'undo.json')         # 完成：日誌變成「回到上一版」要用的資料
    with contextlib.suppress(OSError):
        (up / 'ready.json').unlink(missing_ok=True); rmtree(new)
    return kept


def restore(root):
    """照日誌改回換之前的樣子。做到一半又被中斷也沒關係，再做一次結果一樣"""
    up = Path(root) / '.update'
    undo = load(up / 'journal.json')
    if not undo:
        raise Stop('沒有可以改回去的版本')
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
            raise Stop('已經有另一個視窗正在更新，請等它做完')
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
            raise Stop(f'工具的檔案壞了（{e}），看不出有沒有工作在跑。確定沒有的話，先刪掉 projects/.lock 和 projects/.jobs 再試一次')
        yield
        return
    try:
        lock = O.JobLock('更新工具')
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
            raise Stop('還有 iciici Forge 的視窗或工作開著，沒有更新。請全部關掉再試一次')
        if not told:
            told = True; say('等 iciici Forge 關閉…（還開著的話請關掉）')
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
        return 'busy', '正在更新，做完會自動打開，請稍等。'
    return ('broken', '上次更新做到一半被中斷。會另外開一個視窗改回原本的版本，做完再自動打開。') if broken else ('', '')


# ---------- 找新版 ----------
def check(root=ROOT):
    """問 GitHub 最新的正式版，記下來並回傳。只送出這個請求，不含任何你的資料"""
    info = release(root)
    url = info.get('api') or f"https://api.github.com/repos/{info['repo']}/releases/latest"
    d = {}
    try:
        r = json.loads(fetch(url))
        a = next((a for a in r['assets'] if re.fullmatch(r'iciici-forge-[\d.]+\.zip', a['name'])), None)
        if not a or not number(r['tag_name']):
            raise ValueError('最新的發布裡沒有安裝檔')
        d.update(latest={'version': '.'.join(map(str, number(r['tag_name']))), 'notes': str(r.get('body') or '')[:20000], 'page': r.get('html_url'), 'url': a['browser_download_url'],
                         'size': a['size'], 'sha256': str(a.get('digest') or '').removeprefix('sha256:')}, error='')
    except (OSError, ValueError, KeyError, TypeError) as e:
        d['error'] = '還沒有發布過任何版本' if '404' in str(e) else f'查不到新版（{e}）'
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


def status():
    """給介面顯示"""
    d, res = load(STATE) or {}, load(RESULT)
    return {'version': release()['version'], 'git': is_git(), 'auto': d.get('auto', True), 'checked': d.get('checked'), 'error': d.get('error', ''), 'latest': d.get('latest'),
            'newer': None if is_git() else newer(d=d), 'ready': (load(ROOT / '.update' / 'ready.json') or {}).get('version'), 'back': '' if is_git() else back_to(),
            'result': res if res and res.get('root') == str(ROOT) else None}


GIT_NOTE = '這一份是用 git 下載的，請用 git pull 更新，再執行 .venv/Scripts/python.exe -m pip install -r requirements.txt'


def prepare(root=ROOT, say=say):
    """下載新版並準備好，不動現在這一版。回傳準備好的版本"""
    if is_git(root):
        raise Stop(GIT_NOTE)
    d = check(root)
    lt = newer(root, d)
    if not lt:
        raise Stop(d.get('error') or '已經是最新版')
    if not re.fullmatch(r'[0-9a-f]{64}', lt['sha256']):
        raise Stop('GitHub 沒有提供這一版的 SHA-256，沒辦法確認下載的內容，所以沒有更新')
    with no_jobs(root):
        up = Path(root) / '.update'
        if (up / 'journal.json').exists():
            raise Stop('上次更新做到一半被中斷，請先關掉介面再打開一次，讓它改回來')
        (up / 'ready.json').unlink(missing_ok=True); rmtree(up / 'new'); up.mkdir(exist_ok=True)
        f = up / 'download.zip'; f.unlink(missing_ok=True)
        try:
            download(lt['url'], f, lt['sha256'], f"iciici Forge v{lt['version']}", max(1, round(lt['size'] / 1e6)), say)
            unpack(f, up / 'new')
        finally:
            f.unlink(missing_ok=True)
        if release(up / 'new')['version'] != lt['version']:
            raise Stop(f"下載的內容寫的是 v{release(up / 'new')['version']}，跟發布的 v{lt['version']} 不一樣，沒有更新")
        v = make_ready(root, say)
    say(f'v{v} 準備好了，還沒有換上去')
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
        say('沒辦法重新打開。請重新執行 install.bat 修復'); return False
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
                v = restore(root); text = f'上次更新做到一半被中斷，已經改回 v{v}'
                with contextlib.suppress(Stop), no_jobs(root):         # 順便清掉那次留下的工作鎖
                    pass
            elif action == 'repair':
                text = '沒有需要修復的地方'
            elif action == 'apply':
                if not (up / 'ready.json').exists():
                    raise Stop('還沒有準備好的新版，請先執行 update.py prepare')
                with no_jobs(root):
                    kept = swap(root, say)
                text = f'已經從 v{was} 更新到 v{release(root)["version"]}'
            else:
                if not back_to(root):
                    raise Stop('沒有上一版可以回去')
                with no_jobs(root):
                    kept = keep_changed(root, installed(root)['files'], {}, say)
                    patient(os.replace, up / 'old' / 'undo.json', up / 'journal.json')         # 從這裡開始，中斷了下次打開會照它繼續改完，不會留下新舊混在一起的檔案
                    v = restore(root); rmtree(up / 'old')
                text = f'已經從 v{was} 回到 v{v}'
        ok = True
    except Exception as e:
        ok, text = False, str(e) if isinstance(e, Stop) else f'出錯了：{e!r}'
    say(('' if ok else '沒有成功：') + text)
    with contextlib.suppress(OSError):
        save(RESULT, {'root': str(root), 'ok': ok, 'text': text, 'kept': kept, 'version': installed(root)['version']})
    if then and not reopen(root, then) or not then and sys.stdin and sys.stdin.isatty():
        with contextlib.suppress(EOFError):
            input('按 Enter 關閉')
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
def install(src, root, yes):
    root = Path(root)
    if is_git(root):
        raise Stop(f'{root} 是用 git 下載的。{GIT_NOTE}')
    if root.exists() and any(x.name != '.update' for x in root.iterdir()) and not (root / 'release.json').is_file():
        raise Stop(f'{root} 裡面已經有別的東西。請換一個空的資料夾')
    root.mkdir(parents=True, exist_ok=True)
    first = not (root / 'release.json').is_file()
    with Only(root):
        wait_idle(root, 600, say)
        if (root / '.update' / 'journal.json').exists():
            say('上次做到一半被中斷，先改回來'); restore(root)
        with no_jobs(root):
            new = root / '.update' / 'new'
            rmtree(new); shutil.copytree(src, new)
            make_ready(root, say)
            swap(root, say)
    py = str(venv_python(root))
    if WIN:
        def ask(*cmd):                               # 這兩件事失敗或卡住都不影響安裝
            with contextlib.suppress(OSError, subprocess.SubprocessError):
                r = subprocess.run([py, *cmd], cwd=root, capture_output=True, stdin=subprocess.DEVNULL, timeout=60, env=dict(os.environ, PYTHONIOENCODING='utf-8'))
                return r.stdout.decode('utf-8', 'replace').strip() if not r.returncode else None
        say('已在桌面建立「iciici Forge」捷徑' if ask(str(root / 'gui' / 'app.py'), '--shortcut') else '桌面捷徑沒有建成功，可以改成雙擊工具資料夾裡的 gui.bat')
        use_installed(root=root)
        claude(yes)
        bad = ask('-c', "import sys; sys.path.insert(0, 'gui'); import app; print(app.missing() or '')")
        if bad:
            say(f'獨立視窗現在還不能用：{bad}\n在那之前可以雙擊 gui.bat 用瀏覽器開')
    say(f"\n{'安裝' if first else '更新'}完成：iciici Forge v{release(root)['version']}\n位置：{root}\n你的專案會放在：{root / 'projects'}")


def claude(yes):
    """沒有 Claude Code 就用官方的安裝程式裝。登入一定要本人在瀏覽器做"""
    fresh = not shutil.which('claude')
    if fresh:
        say('安裝 Claude Code（用 Anthropic 官方的安裝程式，過程中不會顯示進度）')
        env = {k: v for k, v in os.environ.items() if k.upper() != 'PSMODULEPATH'}      # 從 PowerShell 7 開始裝的話，帶著它 Windows 內建的 PowerShell 會找不到自己的指令
        with contextlib.suppress(OSError, subprocess.SubprocessError):         # 裝不了或卡住都不影響其他部分
            subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', 'irm https://claude.ai/install.ps1 | iex'], stdin=subprocess.DEVNULL, env=env, timeout=1800)
        use_installed()
        if not shutil.which('claude'):
            return say('Claude Code 沒有裝成功。請照 https://code.claude.com/docs/en/setup 安裝，其他部分不受影響')
    if fresh and not yes and input('現在要登入 Claude 嗎？會開一個新視窗，照畫面用瀏覽器登入，完成後關掉那個視窗就好。\n要就按 Enter，之後再說就輸入 n：').strip().lower() != 'n':
        subprocess.Popen([shutil.which('claude')], cwd=Path.home(), creationflags=subprocess.CREATE_NEW_CONSOLE)


def main():
    ap = argparse.ArgumentParser(description='iciici Forge 的安裝和更新')
    ap.add_argument('action', choices=['check', 'prepare', 'apply', 'rollback', 'repair', 'selftest', 'install'])
    ap.add_argument('--root', default=str(ROOT))
    ap.add_argument('--then', default='', choices=['', 'app', 'browser'], help='做完之後打開哪一種介面')
    ap.add_argument('--from', dest='src', help='install 用：解壓縮好的新版')
    ap.add_argument('--yes', action='store_true', help='install 用：不要停下來問')
    a = ap.parse_args()
    if a.action == 'selftest':
        return selftest()
    if a.action == 'install':
        return install(a.src, a.root, a.yes)
    if is_git(a.root):
        raise Stop(GIT_NOTE)
    if a.action == 'check':
        d = check(a.root); lt = newer(a.root, d)
        return say(d['error'] or (f"有新版 v{lt['version']}（現在是 v{release(a.root)['version']}）\n\n{lt['notes']}" if lt else f"v{release(a.root)['version']} 已經是最新版"))
    if a.action == 'prepare':
        return prepare(Path(a.root))
    if sys.prefix != sys.base_prefix:                # 從 .venv 裡執行的：換到外面的 Python 去做
        launch(a.action, a.then)
        return say('會另外開一個視窗來做。做完之前不要打開介面')
    return None if change(a.action, a.root, a.then) else 1


if __name__ == '__main__':
    with contextlib.suppress(AttributeError, ValueError):
        sys.stdout.reconfigure(errors='replace')
    try:
        sys.exit(main())
    except (Stop, KeyboardInterrupt) as e:
        say(f'\n沒有完成：{e or "已取消"}')
        sys.exit(1)
