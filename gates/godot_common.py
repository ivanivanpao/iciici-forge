"""Godot 關卡共用：執行一次 Godot，並用四個條件判定有沒有過。

為什麼不能只看回傳碼：Godot 4 在腳本壞掉、場景載不起來時，常常還是回傳 0。
所以要同時符合：回傳碼 0、log 有預期的標記、log 沒有錯誤、沒有逾時。
"""
import atexit, contextlib, itertools, json, os, re, secrets, shutil, stat, subprocess, sys, tempfile, threading, time
from pathlib import Path
import language
from language import T

ERROR_RE = re.compile(r'^\s*(SCRIPT ERROR|USER ERROR|USER SCRIPT ERROR|ERROR|Parse Error)\b.*', re.M)
ANSI_RE = re.compile(r'\x1b\[[0-9;]*m')
# Windows：給它自己的隱藏主控台。Godot 會把主控台編碼改成 UTF-8，共用的話會改到你的終端機，
# 之後同一個終端機裡，路徑有中文的 .cmd 檔就讀不到。只藏主控台，跟遊戲視窗無關
NO_CONSOLE = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}


@contextlib.contextmanager
def heavy_slot():
    """同時跑多個工作時，限制幾個關卡能同時用 Godot 和 Blender，免得顯示卡和記憶體吃滿。
    協調器用環境變數 FLOW_SLOTS（放小鎖的資料夾）和 FLOW_SLOT_COUNT（幾個）告訴關卡；沒有就不限制。程式當掉時系統會自動放開"""
    folder = os.environ.get('FLOW_SLOTS')
    if not folder or os.name != 'nt':
        yield
        return
    import msvcrt
    files = [open(Path(folder) / f'slot-{i}.lock', 'a+b') for i in range(int(os.environ.get('FLOW_SLOT_COUNT', '1')))]
    got = None
    try:
        while got is None:
            for f in files:
                try:
                    f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1); got = f
                    break
                except OSError:
                    pass
            else:
                time.sleep(0.5)
        yield
    finally:
        if got:
            got.seek(0); msvcrt.locking(got.fileno(), msvcrt.LK_UNLCK, 1)
        for f in files:
            f.close()


def godot_bin():
    exe = os.environ.get('GODOT') or shutil.which('godot')
    if not exe:
        raise SystemExit(T('找不到 Godot：請設定環境變數 GODOT（Windows 用檔名帶 _console 的執行檔）'))
    return exe


# ---------- 系統暫存區裡的資料夾 ----------
# 平常用完就刪。被強制停止、當掉時會留下來，所以建立時放一個記號檔並一直開著：
# 有記號才是這套工具建的；記號還開著（Windows 上改不了名字）代表有程式正在用。兩個都確定了才清。
TEMP_MARK = '.flow-temp.json'
TEMP_RE = re.compile(r'flow-(visual|lab|game|gate|gates|test)-[^\\/]+$')
KEEP_SEC = 24 * 3600            # 測試沒過時特地留下來查原因的，留一天
_marks = {}


def rmtree(p):
    """刪掉工具自己建的資料夾。Windows 上 git 的檔案是唯讀的，要先改成可寫才刪得掉"""
    def retry(f, path, _):
        os.chmod(path, stat.S_IWRITE); f(path)
    shutil.rmtree(p, onerror=retry)


def own_temp(prefix, keep=False, name=None):
    """在系統暫存區建一個資料夾並放上記號。keep：程式結束後先留一天再清。name：用固定的名稱；已經有同名的就照用，但那不是這次建的，不放記號"""
    if name:
        d = Path(tempfile.gettempdir()) / name
        if d.exists():
            return d
        d.mkdir()
    else:
        d = Path(tempfile.gettempdir()) / (prefix + secrets.token_hex(4))  # 只用英數字：mkdtemp 的亂數會有底線，審查的 AI 抄路徑時會寫成連字號，變成讀別的資料夾而被擋下
        d.mkdir(mode=0o700)                                                # 已經有同名的就出錯，不會用到別人的
    f = open(d / TEMP_MARK, 'w', encoding='utf-8')
    json.dump({'by': 'game-dev-flow', 'keep': keep}, f); f.flush()         # 工具的舊名。改名後照用：換掉的話，舊版留下的暫存資料夾就認不得、不會清
    _marks[d] = f
    return d


def drop_temp(d):
    """用完了：放開記號並刪掉。不是這個程式建的就不動；刪不掉（有程式還開著裡面的檔案）留給下次 clean_temps"""
    f = _marks.pop(d, None)
    if f:
        f.close()
        with contextlib.suppress(OSError):
            rmtree(d)


def clean_temps():
    """清掉以前沒收尾、留在系統暫存區的資料夾，回傳清掉幾個。只清有記號、名稱符合、直接在暫存區底下、而且沒有程式在用的"""
    base, n = Path(tempfile.gettempdir()).resolve(), 0
    if os.name != 'nt':                          # 別的系統看不出記號還有沒有人開著
        return 0
    for m in sorted(base.glob('flow-*/.flow-temp.*')):
        d = m.parent
        try:
            info = json.loads(m.read_text('utf-8'))
            if not TEMP_RE.match(d.name) or d.resolve() != base / d.name or not isinstance(info, dict) or info.get('by') != 'game-dev-flow' \
                    or (info.get('keep') and time.time() - m.stat().st_mtime < KEEP_SEC):
                continue
            os.replace(m, d / '.flow-temp.old')   # 還有程式開著記號就會失敗；清到一半沒清完的，下次看到 .old 再清
            rmtree(d); n += 1
        except (OSError, ValueError):
            continue
    return n


class Leash:
    """把開出去的程式「綁」在自己身上（Windows 的 Job Object）：放手時，它和它開的所有程式都會被系統結束，躲到背景的也一樣。
    自己被強制結束、當掉時，系統會自動放手。不然 AI 寫的程式留在背景，可以趁工具不在時改保護快照，或在還原之後又改檔案。
    只綁這裡開的程式，不綁自己；給你看的視窗（模型檢視器）不要綁，見 run_tree 的 keep"""
    def __init__(self, p):
        self.job = None
        if os.name != 'nt':
            return
        import ctypes
        from ctypes import wintypes as w

        class Limits(ctypes.Structure):          # JOBOBJECT_EXTENDED_LIMIT_INFORMATION：只用到 flags，其他欄位是湊大小
            _fields_ = [('times', ctypes.c_int64 * 2), ('flags', w.DWORD), ('sizes', ctypes.c_size_t * 2), ('active', w.DWORD), ('affinity', ctypes.c_size_t),
                        ('priority', w.DWORD * 2), ('io', ctypes.c_uint64 * 6), ('memory', ctypes.c_size_t * 4)]
        k = ctypes.WinDLL('kernel32', use_last_error=True)
        k.CreateJobObjectW.restype, k.CreateJobObjectW.argtypes = w.HANDLE, [w.LPVOID, w.LPCWSTR]
        k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD]
        k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
        k.CloseHandle.argtypes = [w.HANDLE]
        self.release = k.CloseHandle
        info = Limits(flags=0x2000)              # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE：最後一個握著它的人放手，就結束裡面所有程式
        self.job = k.CreateJobObjectW(None, None)
        ok = self.job and k.SetInformationJobObject(self.job, 9, ctypes.byref(info), ctypes.sizeof(info)) and k.AssignProcessToJobObject(self.job, int(p._handle))
        if not ok and p.poll() is None:          # 已經自己結束的綁不了，沒關係
            print(T('注意：程式 {pid} 綁不住（Windows 錯誤 {get_last_error}），工具被強制結束時它可能留在背景', pid=p.pid, get_last_error=ctypes.get_last_error()), file=sys.stderr, flush=True)

    def close(self):
        if self.job:
            self.release(self.job)
        self.job = None


def leash_self():
    """把自己也綁進去：自己一結束（包括出錯、被強制結束），從現在起開的所有程式都會被系統結束，連 keep=True 的視窗也是。
    只給自動測試用，測試開的檢視器才不會留在你的畫面上"""
    class Me:
        _handle, pid, poll = -1, os.getpid(), staticmethod(lambda: None)        # -1：Windows 用來代表「自己這個程式」
    Leash(Me)                                # 故意不放手：程式結束時系統會自動放


def no_keyboard(leash, stop, sec=30):
    """截圖、測試時的遊戲視窗如果開在你的桌面上（平常不會，見 aside.py），不接收真的鍵盤和滑鼠：你剛好在打字，才不會被當成玩家操作而誤判沒過。
    用 Windows 把視窗設成「停用」（EnableWindow），畫面照常畫；測試程式自己送出的模擬按鍵不經過視窗，照常有效。
    視窗一出現就要停用（在情境開始之前），所以密集地找；綁在 leash 上的程式開的視窗才算"""
    if os.name != 'nt' or not leash.job:
        return
    import ctypes
    from ctypes import wintypes as w
    u, k = ctypes.WinDLL('user32'), ctypes.WinDLL('kernel32')
    proc = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    u.EnumWindows.argtypes = [proc, w.LPARAM]
    u.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
    u.IsWindowVisible.argtypes = u.IsWindowEnabled.argtypes = [w.HWND]
    u.EnableWindow.argtypes = [w.HWND, w.BOOL]
    k.OpenProcess.restype, k.OpenProcess.argtypes = w.HANDLE, [w.DWORD, w.BOOL, w.DWORD]
    k.IsProcessInJob.argtypes = [w.HANDLE, w.HANDLE, ctypes.POINTER(w.BOOL)]
    k.CloseHandle.argtypes = [w.HANDLE]

    def ours(pid):
        h, yes = k.OpenProcess(0x1000, False, pid), w.BOOL()          # 0x1000：只查詢基本資訊的權限
        if h:
            k.IsProcessInJob(h, leash.job, ctypes.byref(yes)); k.CloseHandle(h)
        return bool(yes.value)

    @proc
    def look(hwnd, _):
        pid = w.DWORD()
        if u.IsWindowVisible(hwnd) and u.IsWindowEnabled(hwnd):
            u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if ours(pid.value):
                u.EnableWindow(hwnd, False)
        return True
    end = time.time() + sec
    while not stop.wait(0.01 if time.time() < end else 0.5):         # 之後放慢，遊戲途中又開的視窗也管得到
        u.EnumWindows(look, 0)


def run_tree(cmd, timeout=None, input=None, keep=False, aside=False, **kw):
    """跟 subprocess.run(capture_output=True) 一樣，但逾時會連同它開的子程序一起結束。
    只結束最外層的話，Godot 本體、AI 開的程式會繼續跑，還會讓工具一直等它們放開輸出，等於逾時沒有作用。
    正常結束、或工具自己被強制結束時也一樣，它留在背景的程式會一起結束（見 Leash）。keep=True：開給你看的視窗，不要跟著工具關掉。
    aside=True：檢查和截圖用的視窗，開在看不見的桌面上，不打擾你（見 aside.py）。想看它在做什麼，設環境變數 FORGE_SHOW_WINDOWS=1 就開在你的桌面上"""
    if aside and os.name == 'nt' and os.environ.get('FORGE_SHOW_WINDOWS') != '1':
        cmd = [sys.executable, '-I', str(Path(__file__).with_name('aside.py')), *cmd]
    kw.setdefault('stdin', subprocess.PIPE if input is not None else subprocess.DEVNULL)
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw)
    leash = None if keep else Leash(p)
    stop, watch = threading.Event(), None
    if aside and leash:
        watch = threading.Thread(target=no_keyboard, args=(leash, stop), daemon=True); watch.start()
    try:
        out, err = p.communicate(input, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        if os.name == 'nt':
            subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True, **NO_CONSOLE)
        p.kill()
        try:
            e.stdout, e.stderr = p.communicate(timeout=15)       # 已經印出來的輸出要留著，才查得出卡在哪裡
        except subprocess.TimeoutExpired:
            pass
        raise
    except BaseException:                    # Ctrl+C
        p.kill()
        raise
    finally:
        stop.set()
        if watch:
            watch.join()                     # 等它停下才放手：它還在用 leash
        if leash:
            leash.close()
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def as_new_player(game):
    """範本內建存檔的遊戲（有 core/save_file.gd）：檢查時每次都當成第一次玩的玩家。存檔放在系統暫存區的空資料夾，不讀也不改你自己玩的進度，
    上一個情境存的東西也不會影響下一個；語言跟工具一樣，不受電腦的語言影響。回傳要多給 run_godot 的參數；以前建立的遊戲沒有這個檔案，照舊"""
    global _players
    if not (Path(game) / 'core' / 'save_file.gd').is_file():
        return {}
    if not _players:
        _players = (own_temp('flow-game-'), itertools.count(1))
        atexit.register(drop_temp, _players[0])
    d = _players[0] / str(next(_players[1])); d.mkdir()
    return {'env': dict(os.environ, APPDATA=str(d)), 'language': 'zh_TW' if language.code == language.HOME else 'en'}      # Godot 的 user:// 在 %APPDATA% 底下


_players = None                 # 這個程式用來放檢查用存檔的資料夾，和下一個的編號


HEAP_CRASH = 3221226356         # Windows 的 0xC0000374：程式自己把記憶體弄壞而被系統結束，跟專案內容無關
NOTES = []                      # 這次檢查途中要讓你知道的事，各個關卡會寫進結果檔的 notes


def playground(game, scenario):
    """情境要在哪裡跑：檔名第一個底線前面是某個試玩場的代號，就開那個試玩場（playgrounds/<代號>/try.tscn），不然開主場景。回傳要加給 Godot 的參數"""
    scene = f"playgrounds/{scenario.split('_')[0]}/try.tscn"
    return ['res://' + scene] if (Path(game) / scene).is_file() else []


def stand_ins(game, scenario):
    """在試玩場裡跑時，別的部分一律用替身：測的是這個部分自己，不受別人影響"""
    return [f"--stand-ins={scenario.split('_')[0]}"] if playground(game, scenario) else []


def run_godot(project, args, log_file, *a, **kw):
    """執行一次 Godot，參數和結果見 run_godot_once。
    Godot 匯入素材時偶爾會自己當掉（回傳碼 HEAP_CRASH），再跑一次就好。只有「匯入時、這個回傳碼」才重試，而且只重試一次；
    過不過完全看第二次的結果，真正的匯入錯誤第二次照樣會出現"""
    r = run_godot_once(project, args, log_file, *a, **kw)
    if r['rc'] == HEAP_CRASH and '--import' in args:
        shutil.copyfile(log_file, Path(log_file).with_suffix('.crash.log'))
        NOTES.append(T('Godot 匯入時自己當掉（回傳碼 {heap_crash}），已重試一次。當掉那次的紀錄在 {stem}.crash.log', heap_crash=HEAP_CRASH, stem=Path(log_file).stem))
        r = run_godot_once(project, args, log_file, *a, **kw)
    return r


def run_godot_once(project, args, log_file, must_see=None, window=False, timeout=180, ignore=(), env=None, language=None):
    """回傳 {'ok', 'errors', 'log', 'rc'}。window=True 才會真的畫畫面（截圖用）；否則加 --headless。
    ignore：要忽略的錯誤（正規表示式），只能放已確認無害的引擎訊息。language：遊戲一開始的語言，例如 zh_TW；不寫就照電腦的。"""
    cmd = [godot_bin(), '--path', str(project)] + ([] if window else ['--headless']) + (['--language', language] if language else []) + list(args)
    if window and sys.platform.startswith('linux') and not os.environ.get('DISPLAY') and shutil.which('xvfb-run'):
        cmd = ['xvfb-run', '-a'] + cmd + []
    if window:
        cmd[cmd.index('--path'):cmd.index('--path')] = ['--audio-driver', 'Dummy']     # 截圖不需要音效裝置
    errors = []
    try:
        r = run_tree(cmd, timeout, aside=window, env=env, **NO_CONSOLE)
        text, rc = (r.stdout + r.stderr).decode('utf-8', 'replace'), r.returncode
    except subprocess.TimeoutExpired as e:
        text, rc = ((e.stdout or b'') + (e.stderr or b'')).decode('utf-8', 'replace'), 124
        errors.append(T('逾時（{timeout} 秒），已強制結束', timeout=timeout))
    text = ANSI_RE.sub('', text)
    Path(log_file).parent.mkdir(parents=True, exist_ok=True)
    Path(log_file).write_text(text, 'utf-8')
    if rc not in (0, 124):
        errors.append(T('回傳碼 {rc}', rc=rc))
    skip = [re.compile(p) for p in ignore]
    for m in ERROR_RE.finditer(text):
        line = m.group(0).strip()
        if not any(p.search(line) for p in skip) and line not in errors:
            errors.append(line[:400])
    if must_see and not re.search(must_see, text):
        errors.append(T('log 裡找不到預期的標記：{must_see}（可能根本沒跑起來）', must_see=must_see))
    return {'ok': not errors, 'errors': errors, 'log': text, 'rc': rc}
