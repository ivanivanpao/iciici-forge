"""獨立視窗（gui/app.py）的測試：真的開出視窗，會看到它閃過幾次，大約一分鐘。
只操作這次測試自己開的程式（用程序編號找視窗），你開著的 iciici Forge 不受影響"""
import ctypes, threading
from ctypes import wintypes as w
from common import *

HOME = TMP / 'local'; HOME.mkdir()                          # 代替 %LOCALAPPDATA%：不讀也不改你的視窗位置和介面設定
APP_ENV = dict(ENV, LOCALAPPDATA=str(HOME), FAKE_SCENARIO='model_slow')
DATA = HOME / 'iciici-forge'
u = ctypes.WinDLL('user32')
u.SetProcessDPIAware()
u.GetDlgItem.restype = w.HWND
ENUM = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
mcl = PJ / 'checks' / 'model-checklist.md'
add_model('axe', spec_json('axe', [-1, -1, -1], [1, 1, 1]))
orch('status')                                              # 補上專案缺的檔案

# 測試用的遙控器：照常啟動 app.py，另外從檔案收「要在網頁裡執行的程式」，把結果印出來（不用標準輸入：它開的工作會繼承到，卡在那裡等）
drive = TMP / 'drive.py'
drive.write_text(f'''
import json, os, sys, threading, time
from pathlib import Path
sys.path.insert(0, {str(SB / 'gui')!r})
import app
run = app.App.run
def remote(self):
    self.win.events.loaded.wait(30)
    print('READY', flush=True)
    n = 0
    while True:
        f = Path({str(TMP)!r}) / f'js-{{os.getpid()}}-{{n}}.txt'
        if f.exists():
            code = f.read_text('utf-8'); n += 1
            if code.startswith('PY:'):                       # 不是網頁的程式：在視窗自己的執行緒上執行，app 是 gui/app.py 的 App，結果放在 app.out
                from System import Action
                self.out = None; self.form.Invoke(Action(lambda: exec(code[3:], dict(app=self)))); print('JS ' + json.dumps(self.out), flush=True)
            else:
                print('JS ' + json.dumps(self.js(code, 15)), flush=True)
        time.sleep(0.03)
def patched(self):
    threading.Thread(target=remote, args=(self,), daemon=True).start()
    return run(self)
app.App.run = patched
print('PID', os.getpid(), flush=True)
app.main()
print('END', flush=True)
''', 'utf-8')


class Remote:
    def __init__(self, port):
        self.lines, self.n = [], 0
        self.p = subprocess.Popen([PY, str(drive), '--port', str(port)], cwd=SB, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                  encoding='utf-8', errors='replace', env=APP_ENV, creationflags=subprocess.CREATE_NO_WINDOW)
        threading.Thread(target=lambda: [self.lines.append(x.rstrip()) for x in self.p.stdout], daemon=True).start()
        self.pid = int(self.wait('PID').split()[1])         # venv 的 python 會再開一個真正的 python，視窗屬於後面那個

    def wait(self, head, sec=40, after=0):
        end = time.time() + sec
        while time.time() < end:
            got = next((x for x in self.lines[after:] if x.startswith(head)), None)
            if got:
                return got
            time.sleep(0.05)
        raise AssertionError(f'等不到 {head}：' + '\n'.join(self.lines)[-1500:])

    def js(self, code):
        n = len(self.lines)
        f = TMP / f'js-{self.pid}-{self.n}.txt'; self.n += 1
        f.with_suffix('.tmp').write_text(code, 'utf-8'); f.with_suffix('.tmp').rename(f)
        return json.loads(self.wait('JS ', after=n)[3:])

    def close(self):
        u.PostMessageW(w.HWND(windows(self.pid)[0]), 0x10, 0, 0)

    def ended(self, sec=40):
        try:
            self.p.wait(sec)
        except subprocess.TimeoutExpired:
            return False
        return self.p.returncode == 0


def until(f, sec=20):
    end = time.time() + sec
    while time.time() < end:
        x = f()
        if x:
            return x
        time.sleep(0.1)
    return f()


def windows(pid, dialog=False):
    """那個程序看得到的視窗；dialog=True 只找訊息視窗"""
    out = []

    @ENUM
    def look(h, _):
        p, c = w.DWORD(), ctypes.create_unicode_buffer(100)
        u.GetWindowThreadProcessId(w.HWND(h), ctypes.byref(p)); u.GetClassNameW(w.HWND(h), c, 100)
        if p.value == pid and u.IsWindowVisible(w.HWND(h)) and (c.value == '#32770' if dialog else c.value.startswith('WindowsForms')):
            out.append(h)
        return True
    u.EnumWindows(look, 0)
    return out


def dialog(pid, press=None):
    """等訊息視窗出現，回傳它的文字；press：1 確定、2 取消；只有一個「確定」的視窗，那個按鈕的編號是 2"""
    h = until(lambda: windows(pid, True))
    if not h:
        return ''
    b = ctypes.create_unicode_buffer(3000)
    child = u.GetDlgItem(w.HWND(h[0]), 0xFFFF)               # 0xFFFF：訊息視窗裡那段文字的編號
    u.GetWindowTextW(w.HWND(child), b, 3000)
    if press:
        for _ in range(25):                                  # 視窗剛出現時還沒準備好，按了可能沒反應，所以沒關掉就再按一次
            u.PostMessageW(w.HWND(h[0]), 0x111, press, 0)
            if until(lambda: h[0] not in windows(pid, True), 0.3):
                break
    return b.value


def rect(h):
    r = w.RECT(); u.GetWindowRect(w.HWND(h), ctypes.byref(r)); return [r.left, r.top, r.right, r.bottom]


class Monitor(ctypes.Structure):
    _fields_ = [('length', w.DWORD), ('all', w.RECT), ('work', w.RECT), ('flags', w.DWORD)]


u.MonitorFromWindow.restype = w.HMONITOR


def covered(h):
    """視窗是不是剛好蓋滿整個螢幕（連工作列的位置）"""
    m = Monitor(length=ctypes.sizeof(Monitor)); u.GetMonitorInfoW(w.HMONITOR(u.MonitorFromWindow(w.HWND(h), 2)), ctypes.byref(m))
    return rect(h) == [m.all.left, m.all.top, m.all.right, m.all.bottom]


F11 = "dispatchEvent(new KeyboardEvent('keydown', {key: 'F11', cancelable: true})); 1"
BUTTONS = "[...document.querySelectorAll('#win button')].filter(b => b.offsetWidth).map(b => b.innerText.trim())"      # 看得到的按鈕和上面的字


def alive(pid):
    return O.proc_state(pid)[0]


O = load_orch()
opened = []
try:
    # ---------- 套件清單 ----------
    req = (REAL / 'requirements.txt').read_bytes()
    check('requirements.txt：有中文就要在第一行寫明編碼，不然中文 Windows 的 pip 讀不了', req.isascii() or b'coding: utf-8' in req.splitlines()[0], req[:80])

    # ---------- 捷徑 ----------
    r = subprocess.run([PY, '-c', f"import sys; sys.path.insert(0, {str(SB / 'gui')!r}); import app; print(app.make_shortcut({str(TMP)!r}))"], capture_output=True, text=True, encoding='utf-8', env=APP_ENV)
    got = subprocess.run(['powershell', '-NoProfile', '-Command', "[Console]::OutputEncoding=[Text.Encoding]::UTF8; $s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK); $s.TargetPath,$s.Arguments,$s.WorkingDirectory,$s.IconLocation"],
                         capture_output=True, text=True, encoding='utf-8', env=dict(APP_ENV, LNK=str(TMP / 'iciici Forge.lnk'))).stdout.splitlines()
    check('捷徑：用 pythonw 開 gui/app.py（不會有黑色視窗），圖示是 icon.ico', len(got) == 4 and got[0].endswith(r'.venv\Scripts\pythonw.exe') and got[1] == f'"{SB / "gui" / "app.py"}"'
          and got[2] == str(SB) and got[3].startswith(str(SB / 'gui' / 'brand' / 'icon.ico')), (r.stderr[-500:], got))

    # ---------- 開啟、只開一個 ----------
    old = [140, 90, 1380, 890]; DATA.mkdir(exist_ok=True); (DATA / 'window.json').write_text(json.dumps({'rect': old, 'max': False}), 'utf-8')      # 0.1.0 記的，沒有「打開時的大小」
    a = Remote(8860); opened.append(a)
    a.wait('READY')
    main = windows(a.pid)[0]
    check('打開就是全螢幕，以前記過視窗大小的人也一樣', until(lambda: covered(main), 5), rect(main))
    check('全螢幕時看得到「離開全螢幕」和「關閉」，播動畫時也有', until(lambda: a.js(BUTTONS) == ['離開全螢幕（F11）', '縮小', '關閉'], 10), a.js(BUTTONS))
    until(lambda: a.js("document.querySelector('#intro video')?.currentTime > 0.3"), 10)
    v = a.js("(() => { const v = document.querySelector('#intro video'); return v && [v.muted, v.paused, v.currentTime > 0]; })()")
    check('啟動動畫自己開始播，而且沒有被改成靜音', v == [False, False, True], v)
    a.js("document.getElementById('intro')?.click()")
    check('網頁正常載入', until(lambda: a.js("!!OV && !!document.querySelector('.mcard[data-name=axe]')")), a.lines[-5:])
    u.ShowWindow(w.HWND(main), 6)
    b = subprocess.run([PY, str(SB / 'gui' / 'app.py')], cwd=SB, env=APP_ENV, capture_output=True, timeout=40)
    check('再點一次圖示：不會開第二個，原本的從最小化跳回來', b.returncode == 0 and not u.IsIconic(w.HWND(main)) and len(windows(a.pid)) == 1 and '介面已啟動' not in b.stdout.decode('utf-8', 'replace'), b.stdout[-300:])
    check('從最小化跳回來還是全螢幕', until(lambda: covered(main), 5), rect(main))
    a.js(F11)
    check('按 F11 離開全螢幕：回到以前記的位置和大小', until(lambda: rect(main) == old, 5) and not u.IsZoomed(w.HWND(main)), rect(main))

    # ---------- 網頁的對話框 ----------
    a.js("setTimeout(() => window.R = [confirm('要做嗎？')], 10); 1"); text = dialog(a.pid, 2)
    no = until(lambda: a.js('window.R'), 5); a.js("window.R = null; setTimeout(() => window.R = [confirm('要做嗎？')], 10); 1"); dialog(a.pid, 1)
    check('網頁的確認視窗：用 Windows 的訊息視窗，按取消、確定都傳得回去', text == '要做嗎？' and no == [False] and until(lambda: a.js('window.R'), 5) == [True], (text, no))
    a.js("setTimeout(() => { alert('完成'); window.R = 'after'; }, 10); 1"); text = dialog(a.pid, 2)
    check('網頁的提示視窗也是', text == '完成' and until(lambda: a.js("window.R === 'after'"), 5), text)

    # ---------- 沒有 Windows 的標題列 ----------
    def top_gap():                                           # 內容離視窗上緣多遠：有標題列時是它的高度
        q = w.POINT(0, 0); u.ClientToScreen(w.HWND(main), ctypes.byref(q)); return q.y - rect(main)[1]
    size = rect(main)
    check('一般大小：沒有標題列，頂列有全螢幕、縮小、放大、關閉四個按鈕', top_gap() == 0 and a.js(BUTTONS) == [''] * 4, (top_gap(), a.js(BUTTONS)))
    a.js("document.querySelectorAll('#win button')[2].click()")
    check('按放大：放到最大，內容貼齊螢幕上緣', until(lambda: u.IsZoomed(w.HWND(main)), 5) and rect(main)[1] + top_gap() == 0 and until(lambda: a.js("document.documentElement.classList.contains('max')"), 5), (rect(main), top_gap()))
    a.js(F11); full = until(lambda: covered(main), 5); a.js("document.getElementById('win-full').click()")
    check('從最大化進全螢幕，按「離開全螢幕」回到最大化', full and until(lambda: u.IsZoomed(w.HWND(main)), 5) and rect(main)[1] + top_gap() == 0, (full, rect(main)))
    a.js("document.querySelectorAll('#win button')[2].click()")
    check('再按一次：還原成原本的大小，不會多一截', until(lambda: not u.IsZoomed(w.HWND(main)), 5) and until(lambda: rect(main) == size, 3), (rect(main), size))
    a.js("document.querySelectorAll('#win button')[1].click()")
    check('按縮小：縮到最小', until(lambda: u.IsIconic(w.HWND(main)), 5))
    a.js("PY:app.heights = []; app.form.SizeChanged += lambda *_: app.heights.append(app.form.Height)")
    u.ShowWindow(w.HWND(main), 9); until(lambda: rect(main) == size, 3); time.sleep(0.5)
    tall = a.js('PY:app.out = [x for x in app.heights if x > %d]' % (size[3] - size[1]))      # 中途變高再變回來也算：變不回來的那幾次，就是使用者看到的「多一截」
    check('從最小化叫回來：大小跟原本一樣，中途也沒有變高', rect(main) == size and tall == [], (rect(main), size, tall))

    # ---------- 「設定」的「打開時的視窗大小」 ----------
    def choose(how):
        a.js(f"document.querySelector('#win-open input[value={how}]').click()")
    kept = lambda: json.loads((DATA / 'window.json').read_text('utf-8')).get('open')
    first = (kept(), a.js("document.querySelector('#win-open input:checked').value"))
    check('沒選過就不記，畫面上顯示的是全螢幕', first == (None, 'full'), first)
    choose('max'); got = until(lambda: u.IsZoomed(w.HWND(main)), 5), kept()
    check('選「最大化」：馬上變，看得到工作列，也記下來', got[0] and got[1] == 'max' and not covered(main), got)
    choose('full'); got = until(lambda: covered(main), 5), kept()
    check('選「全螢幕」：馬上變', got == (True, 'full'), got)
    a.js('PY:app.crashed()'); a.js('1')
    check('網頁當掉重新載入：先離開全螢幕，不會卡在沒有按鈕的畫面', not covered(main), rect(main))
    until(lambda: a.js("!!OV && document.querySelector('#win-open input:checked')?.value === 'full'"), 20); a.js("document.getElementById('intro')?.click()")
    choose('normal'); got = until(lambda: rect(main) == size, 5), kept()
    check('選「一般視窗」：馬上變回原本的大小', got == (True, 'normal'), (got, rect(main), size))

    # ---------- 同時用瀏覽器版 ----------
    s = subprocess.Popen([PY, str(SB / 'gui' / 'server.py'), '--no-browser', '--port', '8860'], cwd=SB, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', env=APP_ENV)
    line = s.stdout.readline(); subprocess.run(['taskkill', '/T', '/F', '/PID', str(s.pid)], capture_output=True)
    check('埠號被占用時會換下一個，不會兩個介面占同一個', ':8861/' in line, line)

    # ---------- 關閉前先問 ----------
    a.js("toggleTheme(); document.documentElement.dataset.theme")
    a.js("SND_DIRTY = true")
    a.js("document.querySelectorAll('#win button')[3].click()"); text = dialog(a.pid, 2)      # 用介面自己的關閉按鈕，一樣要先問
    check('有還沒存的修改：關閉前先問，按取消就不關', '還沒存' in text and '工作正在跑' not in text and windows(a.pid) and a.js('1') == 1, text)
    a.js("SND_DIRTY = false")
    before = mcl.read_bytes()
    a.js("cmd({cmd: 'model', name: 'axe', rounds: 1}); 1")
    check('（準備）工作跑起來了，假開發者改了受保護的清單', until(lambda: mcl.read_bytes() != before, 40), a.js("$('c-log').textContent"))
    job = O.json.loads((SB / 'projects' / '.lock').read_text('utf-8'))['pid']
    a.close(); text = dialog(a.pid, 2)
    check('有工作在跑：關閉前先問是哪個工作，按取消就繼續跑', '做模型 axe' in text and '縮到最小' in text and alive(job) and windows(a.pid), text)
    u.SetWindowPos(w.HWND(main), 0, 140, 90, 1240, 800, 0x14); place = rect(main)
    a.js(F11); check('只按 F11 不會改掉設定裡的選擇', until(lambda: covered(main), 5) and kept() == 'normal', (rect(main), kept()))
    a.close(); dialog(a.pid, 1)
    check('按確定：停掉工作、關掉視窗、程式結束', a.ended() and not alive(job) and not (SB / 'projects' / '.lock').exists(), a.lines[-8:])
    check('停掉工作後，受保護的檔案改回來了', mcl.read_bytes() == before)

    # ---------- 記得位置和設定；被強制結束 ----------
    a = Remote(8860); opened.append(a); a.wait('READY'); main = windows(a.pid)[0]
    check('選過「一般視窗」：下次打開就是一般視窗，在同樣的位置、同樣的大小（關閉時是全螢幕也一樣）', rect(main) == place, (rect(main), place))
    check('記得深淺色', a.js("document.documentElement.dataset.theme") == 'light')
    check('（準備）總覽的資料讀回來了', until(lambda: a.js('!!OV'), 40))      # 還沒讀回來就按，網頁不知道有哪些模型，工作不會開始
    a.js("document.getElementById('intro')?.click(); cmd({cmd: 'model', name: 'axe', rounds: 1}); 1")
    check('（準備）工作又跑起來了', until(lambda: mcl.read_bytes() != before, 40), a.js("$('c-log').textContent"))
    job = O.json.loads((SB / 'projects' / '.lock').read_text('utf-8'))['pid']
    subprocess.run(['taskkill', '/F', '/PID', str(a.pid)], capture_output=True)      # 只結束介面自己，不含它開的程式
    check('介面被強制結束：工作也跟著結束，不會留在背景', until(lambda: not alive(job), 15))
    orch('model', 'axe', '--dry-run', '--rounds', '1')
    check('下一次開始工作時，受保護的檔案會改回來', mcl.read_bytes() == before)

    # ---------- 套件不能用 ----------
    bad = TMP / 'bad'; bad.mkdir(); (bad / 'webview.py').write_text("raise ModuleNotFoundError(\"No module named 'webview'\", name='webview')", 'utf-8')
    p = subprocess.Popen([PY, '-c', f"import os, sys; print(os.getpid(), flush=True); sys.argv = ['app.py']; sys.path.insert(0, {str(SB / 'gui')!r}); import app; app.main()"], cwd=SB, stdout=subprocess.PIPE, text=True, encoding='utf-8', env=dict(APP_ENV, PYTHONPATH=str(bad)))
    text = dialog(int(p.stdout.readline()), 2); p.wait(20)
    check('套件沒裝：說明原因和安裝指令，問要不要改用瀏覽器', 'webview' in text and 'pip install -r requirements.txt' in text and '瀏覽器' in text, text)
finally:
    for a in opened:
        subprocess.run(['taskkill', '/T', '/F', '/PID', str(a.pid)], capture_output=True)
        subprocess.run(['taskkill', '/T', '/F', '/PID', str(a.p.pid)], capture_output=True)
    time.sleep(1)
finish()
