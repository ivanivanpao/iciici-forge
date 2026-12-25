#!/usr/bin/env python3
"""
iciici Forge 的獨立視窗：把 server.py 的介面放進自己的視窗，沒有網址列、分頁和黑色的指令視窗

用法：雙擊桌面的「iciici Forge」捷徑（建立捷徑：.venv/Scripts/python.exe gui/app.py --shortcut）

  - 視窗用 pywebview 套件開，畫面由 Windows 內建的 WebView2 顯示。缺少其中一個就說明原因，改用瀏覽器開（gui.bat）
  - 關掉視窗就結束介面。有工作在跑、或有還沒存的修改，會先問；確定要關才停止工作
  - 打開時預設是全螢幕，「設定」頁可以改成最大化或一般視窗；F11 隨時切換
  - 視窗位置、介面的設定和紀錄檔放在 %LOCALAPPDATA%/iciici-forge，不放在工具資料夾
"""
import argparse, ctypes, hashlib, json, os, subprocess, sys, threading, traceback
from ctypes import wintypes as w
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ICON = ROOT / 'gui' / 'brand' / 'icon.ico'
sys.path.insert(0, str(ROOT / 'gates'))
from language import T
TITLE = 'iciici Forge'
APP_ID = 'iciici.Forge'                      # Windows 工作列靠它認出視窗和捷徑是同一個程式，才不會顯示成 Python
DATA = Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'iciici-forge'
PLACE = DATA / 'window.json'
OK_CANCEL, STOP_ICON, WARN, SECOND = 0x1, 0x10, 0x30, 0x100          # 訊息視窗的樣式；SECOND：預設選「取消」
u, k = ctypes.WinDLL('user32', use_last_error=True), ctypes.WinDLL('kernel32', use_last_error=True)
u.MessageBoxW.argtypes = [w.HWND, w.LPCWSTR, w.LPCWSTR, w.UINT]
k.CreateMutexW.restype, k.CreateMutexW.argtypes = w.HANDLE, [w.LPVOID, w.BOOL, w.LPCWSTR]
k.CreateEventW.restype, k.CreateEventW.argtypes = w.HANDLE, [w.LPVOID, w.BOOL, w.BOOL, w.LPCWSTR]
k.SetEvent.argtypes = [w.HANDLE]
k.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
k.WaitForMultipleObjects.argtypes = [w.DWORD, ctypes.POINTER(w.HANDLE), w.BOOL, w.DWORD]
for f in (u.IsIconic, u.SetForegroundWindow):
    f.argtypes = [w.HWND]
u.ShowWindow.argtypes = [w.HWND, ctypes.c_int]
u.MonitorFromWindow.restype, u.MonitorFromWindow.argtypes = w.HMONITOR, [w.HWND, w.DWORD]
u.GetWindowLongPtrW.restype, u.GetWindowLongPtrW.argtypes = ctypes.c_ssize_t, [w.HWND, ctypes.c_int]
u.SetWindowLongPtrW.restype, u.SetWindowLongPtrW.argtypes = ctypes.c_ssize_t, [w.HWND, ctypes.c_int, ctypes.c_ssize_t]


def ask(text, style=OK_CANCEL | WARN, owner=None):
    """跳出 Windows 的訊息視窗，按「確定」回傳 True"""
    return u.MessageBoxW(owner, text, TITLE, style | (0 if owner else 0x10000)) == 1        # 0x10000：還沒有視窗時，讓訊息跳到最前面


def use_browser(why):
    """獨立視窗不能用時，說明原因，改用瀏覽器開。開 gui.bat 而不是在背景開：看得到指令視窗，才知道怎麼關掉"""
    print(T('獨立視窗打不開：') + why, flush=True)
    if ask(T('獨立視窗打不開：{why}\n\n按「確定」先改用瀏覽器開啟。會多一個黑色視窗，關掉它就會結束介面。', why=why)):
        subprocess.Popen(['cmd', '/c', r'.\gui.bat'], cwd=ROOT, creationflags=subprocess.CREATE_NEW_CONSOLE)


# ---------- 只開一個 ----------
class Single:
    """同一個工具資料夾只開一個視窗。第二次點圖示時，通知已經開著的那個跳到前面，自己就結束"""
    def __init__(self):
        key = 'Local\\iciici-forge-' + hashlib.sha256(str(ROOT).lower().encode()).hexdigest()[:16]
        self.lock = k.CreateMutexW(None, False, key)
        self.call, self.answer = (k.CreateEventW(None, False, False, key + x) for x in ('-show', '-ok'))

    def first(self):
        """自己是第一個就回傳 True。前一個正好在結束的話，等它結束後接手"""
        if k.WaitForSingleObject(self.lock, 0) in (0, 0x80):          # 0：拿到；0x80：上一個當掉留下的，也算拿到
            return True
        u.AllowSetForegroundWindow(-1)       # 使用者剛點的是這個程式，把「可以跳到最前面」的權利讓給已經開著的那個
        k.SetEvent(self.call)
        got = k.WaitForMultipleObjects(2, (w.HANDLE * 2)(self.answer, self.lock), False, 15000)
        if got == 0x102:                     # 等了 15 秒都沒有回應
            ask(T('iciici Forge 已經開著，但沒有回應。\n\n請先關掉原本的視窗；關不掉的話，用工作管理員結束它再開一次。'), STOP_ICON)
        return got in (1, 0x81)

    def listen(self, show):
        """有人再點一次圖示時呼叫 show"""
        def loop():
            while k.WaitForSingleObject(self.call, 0xFFFFFFFF) == 0:
                show(); k.SetEvent(self.answer)
        threading.Thread(target=loop, daemon=True).start()


# ---------- 視窗位置和打開時的大小 ----------
OPEN = ('full', 'max', 'normal')             # 打開時：全螢幕、最大化（看得到工作列）、一般視窗


class Placement(ctypes.Structure):           # WINDOWPLACEMENT：一般大小時的位置，和現在是不是最大化
    _fields_ = [('length', w.UINT), ('flags', w.UINT), ('show', w.UINT), ('min', w.POINT), ('max', w.POINT), ('rect', w.RECT)]


class Monitor(ctypes.Structure):             # MONITORINFO：螢幕的範圍；work 是扣掉工作列之後的
    _fields_ = [('length', w.DWORD), ('all', w.RECT), ('work', w.RECT), ('flags', w.DWORD)]


u.GetWindowPlacement.argtypes = u.SetWindowPlacement.argtypes = [w.HWND, ctypes.POINTER(Placement)]
u.GetMonitorInfoW.argtypes = [w.HMONITOR, ctypes.POINTER(Monitor)]


def saved():
    """window.json 的內容；沒有或讀不懂就是空的"""
    try:
        d = json.loads(PLACE.read_text('utf-8'))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save(**new):
    PLACE.write_text(json.dumps({**saved(), **new}), 'utf-8')


def open_as():
    """打開時的視窗大小。在「設定」選過才會記下來，沒選過（包括 0.1.0 記過視窗位置的）一律是全螢幕"""
    how = saved().get('open')
    return how if how in OPEN else 'full'


def saved_place():
    """上次的位置 {'rect': [左, 上, 右, 下], 'max': 是否最大化}；沒有或讀不懂就是 None"""
    try:
        d = saved()
        r = [int(x) for x in d['rect']]
        return {'rect': r, 'max': bool(d['max'])} if len(r) == 4 and r[2] - r[0] >= 400 and r[3] - r[1] >= 300 else None
    except (ValueError, KeyError, TypeError):
        return None


def now_place(hwnd):
    p = Placement(length=ctypes.sizeof(Placement))
    if u.GetWindowPlacement(hwnd, ctypes.byref(p)):
        r = p.rect
        return {'rect': [r.left, r.top, r.right, r.bottom], 'max': p.show == 3 or bool(p.show == 2 and p.flags & 2)}     # 縮到最小時看 flags：還原後會不會最大化


def set_place(hwnd, d, show=0):
    """放回上次的位置。那個螢幕已經不在的話，Windows 會自動移到看得到的地方"""
    p = Placement(length=ctypes.sizeof(Placement), show=show, rect=w.RECT(*d['rect']))                  # show=0：先不顯示；1：一般大小；3：最大化
    u.SetWindowPlacement(hwnd, ctypes.byref(p))


# ---------- 拿掉 Windows 的標題列 ----------
Proc = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM, ctypes.c_size_t, ctypes.c_size_t)
com = ctypes.WinDLL('comctl32')
com.SetWindowSubclass.argtypes = [w.HWND, Proc, ctypes.c_size_t, ctypes.c_size_t]
com.RemoveWindowSubclass.argtypes = [w.HWND, Proc, ctypes.c_size_t]
com.DefSubclassProc.restype, com.DefSubclassProc.argtypes = ctypes.c_ssize_t, [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
u.SetWindowPos.argtypes = [w.HWND, w.HWND] + [ctypes.c_int] * 4 + [w.UINT]
u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
u.IsZoomed.argtypes = u.GetDpiForWindow.argtypes = [w.HWND]


class Bare:
    """標題列的位置也交給網頁畫。視窗的種類不變，只在 Windows 問「內容要放哪裡」時把上面那條也算進去，
    所以貼邊、放到最大、陰影、工作列右鍵選單和左右下三邊改大小都還是 Windows 在做"""
    def __init__(self, form, hwnd):
        import clr
        from System.Reflection import BindingFlags
        from System.Windows.Forms import BoundsSpecified, Form
        self.form, self.hwnd, self.on = form, hwnd, True
        self.back = None                     # 全螢幕時：離開後要回到的位置；不是全螢幕就是 None
        self.keep, self.none = clr.GetClrType(Form).GetField('restoredWindowBoundsSpecified', BindingFlags.NonPublic | BindingFlags.Instance), getattr(BoundsSpecified, 'None')
        self.proc = Proc(self.handle)        # 要留著，不然會被回收，Windows 呼叫時就當掉
        com.SetWindowSubclass(hwnd, self.proc, 1, 0)
        self.refresh()

    def handle(self, hwnd, msg, wp, lp, *_):
        if msg == 0x83 and wp and self.back:       # 全螢幕：內容就是整個視窗
            return 0
        if msg in (0x7E, 0x2E0) and self.back:     # 螢幕解析度或縮放比例變了：等 Windows 調整完，再蓋滿一次
            from System import Action
            self.form.BeginInvoke(Action(self.cover))
        if msg == 0x83 and wp and self.on:   # WM_NCCALCSIZE
            r = ctypes.cast(lp, ctypes.POINTER(w.RECT))[0]
            top = r.top
            com.DefSubclassProc(hwnd, msg, wp, lp)
            dpi = u.GetDpiForWindow(hwnd)    # 放到最大時，視窗上緣會超出螢幕一個邊框，要補回來
            r.top = top + (u.GetSystemMetricsForDpi(33, dpi) + u.GetSystemMetricsForDpi(92, dpi) if u.IsZoomed(hwnd) else 0)
            return 0
        # 變回一般大小（WM_WINDOWPOSCHANGED、WM_SIZE）。.NET 會照「有標題列」重算大小，每次多出一條標題列的高度；清掉它記的值，就照 Windows 還原的大小。
        # 兩個都要清：從最小化叫回來時，.NET 偶爾在 WM_SIZE 之前就先算了
        if self.keep and (msg == 0x5 and wp == 0 or msg == 0x47 and not u.IsIconic(hwnd) and not u.IsZoomed(hwnd)):
            self.keep.SetValue(self.form, self.none)
        if msg == 0x82:                      # WM_NCDESTROY：視窗沒了
            com.RemoveWindowSubclass(hwnd, self.proc, 1)
        return com.DefSubclassProc(hwnd, msg, wp, lp)

    def refresh(self):
        u.SetWindowPos(self.hwnd, None, 0, 0, 0, 0, 0x37)          # 位置大小不變，只請 Windows 重算邊框

    def set(self, on):
        if self.on != on:
            self.on = on; self.refresh()

    # 全螢幕：拿掉邊框，蓋滿整個螢幕，工作列會自己讓開。都要在視窗自己的執行緒上呼叫
    EDGE = 0xC00000 | 0x40000 | 0x10000            # 標題列、可以拖的邊框、可以放到最大

    def full(self, on):
        if on == bool(self.back):
            return
        style = u.GetWindowLongPtrW(self.hwnd, -16)
        if on:
            back = now_place(self.hwnd)
            if not back:
                return
            if u.IsIconic(self.hwnd) or u.IsZoomed(self.hwnd):
                u.ShowWindow(self.hwnd, 9)         # 先還原成一般大小，不然 Windows 還當它是最大化
                if u.IsZoomed(self.hwnd):          # 從最小化還原，回到的是最大化
                    u.ShowWindow(self.hwnd, 9)
            self.back = back
            self.corner(False)
            u.SetWindowLongPtrW(self.hwnd, -16, style & ~self.EDGE & ~0x21000000)          # 0x21000000：最小化、最大化的記號
            self.cover()
        else:
            back, self.back = self.back, None
            self.corner(True)
            u.SetWindowLongPtrW(self.hwnd, -16, style | self.EDGE)
            set_place(self.hwnd, back, 3 if back['max'] else 1)
            self.refresh()

    def corner(self, on):
        """Windows 11 會把視窗的四個角變圓、加一條細邊；全螢幕時要拿掉，不然角落會透出後面的桌面。Windows 10 沒有這兩個設定，呼叫了也沒事"""
        for what, value in ((33, 0 if on else 1), (34, 0xFFFFFFFF if on else 0xFFFFFFFE)):       # 33：角的形狀，1 是方的；34：邊線的顏色，FFFFFFFE 是不要。0 和 FFFFFFFF 是照 Windows 原本的
            ctypes.windll.dwmapi.DwmSetWindowAttribute(w.HWND(self.hwnd), what, ctypes.byref(w.DWORD(value)), 4)

    def cover(self):
        m = Monitor(length=ctypes.sizeof(Monitor))
        if self.back and not u.IsIconic(self.hwnd) and u.GetMonitorInfoW(u.MonitorFromWindow(self.hwnd, 2), ctypes.byref(m)):      # 2：離視窗最近的螢幕
            r = m.all
            u.SetWindowPos(self.hwnd, None, r.left, r.top, r.right - r.left, r.bottom - r.top, 0x34)                             # 0x34：不改前後順序、不搶焦點、重算邊框


# ---------- 視窗 ----------
class App:
    def __init__(self, server, url, single):
        import webview
        self.server, self.single = server, single
        self.ok = self.asking = False        # ok：已經確定要關；asking：正在問，連按關閉不會重複問
        self.failed = None                   # WebView2 啟動失敗的原因
        self.place, self.open = saved_place(), open_as()
        webview.settings['ALLOW_DOWNLOADS'] = True
        self.win = webview.create_window(TITLE, url + '#app', width=1360, height=860, min_size=(900, 600), maximized=self.open == 'max',
                                         background_color='#1b1c21', text_select=True, zoomable=True)
        self.win.events.before_show += self.prepare
        self.win.expose(self.window_do)

    def run(self):
        import webview
        # 啟動動畫要有聲音：WebView2 跟瀏覽器一樣，預設會擋下「使用者還沒點過頁面」時的聲音。這裡只會開自己的網頁，所以放行
        os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS'] = '--autoplay-policy=no-user-gesture-required'
        webview.start(self.single.listen, (self.show,), private_mode=False, storage_path=str(DATA / 'webview'), icon=str(ICON))      # private_mode=False：記得住深淺色和動畫開關
        return self.failed

    def prepare(self):
        """視窗建好、還沒顯示時（在視窗自己的執行緒上）"""
        from System.Windows.Forms import FormStartPosition
        form = self.form = self.win.native
        self.hwnd = form.Handle.ToInt64()
        if self.place:
            form.StartPosition = FormStartPosition.Manual
            set_place(self.hwnd, self.place)
        self.bare = Bare(form, self.hwnd)
        if self.open == 'full':
            form.StartPosition = FormStartPosition.Manual
            self.bare.full(True)
            if self.place and self.place['max']:
                self.bare.back['max'] = True       # 上次是最大化：離開全螢幕就回到最大化
        form.FormClosing += self.closing
        form.Resize += self.resized
        form.webview.CoreWebView2InitializationCompleted += self.ready

    def ready(self, _, args):
        if not args.IsSuccess:
            self.failed = T('WebView2 啟動失敗（{message}）', message=args.InitializationException.Message)
            self.ok = True
            return self.form.Close()
        core = self.form.webview.CoreWebView2
        core.Settings.IsNonClientRegionSupportEnabled = True          # 網頁標成 app-region: drag 的地方可以拖曳視窗
        core.NavigationCompleted += self.loaded
        core.ProcessFailed += self.crashed
        core.Settings.AreBrowserAcceleratorKeysEnabled = True         # Ctrl+F 找字、F5 重新整理
        # 觸控板兩指縮放由網頁自己處理（index.html 的 wheel）：在 3D 地圖上縮放地圖，其他地方不動。所以不在這裡關 IsPinchZoomEnabled，免得地圖也收不到
        core.Settings.AreDefaultContextMenusEnabled = True            # 右鍵選單，只留文字用得到的
        core.ContextMenuRequested += self.menu
        core.Settings.AreDefaultScriptDialogsEnabled = False          # 網頁的提示和確認改用 Windows 的訊息視窗，標題才不會寫「127.0.0.1 說」
        core.ScriptDialogOpening += self.dialog

    def window_do(self, what):
        """網頁右上角的按鈕、F11、視窗上緣和「設定」的「打開時的視窗大小」（open-full、open-max、open-normal）。
        縮小、放大、關閉照 Windows 標題列按鈕的方式送出，關閉時一樣會先問"""
        from System import Action
        if what == 'full':
            self.form.BeginInvoke(Action(self.flip))
            return
        if what in ['open-' + x for x in OPEN]:
            self.open = what[5:]
            save(open=self.open)
            self.form.BeginInvoke(Action(self.apply))
            return
        code = {'min': 0xF020, 'max': 0xF120 if u.IsZoomed(self.hwnd) else 0xF030, 'close': 0xF060, 'top': 0xF003}.get(what)
        if code:
            if what == 'top':
                self.form.BeginInvoke(Action(u.ReleaseCapture))
            u.PostMessageW(self.hwnd, 0x112, code, 0)

    def flip(self):
        """切換全螢幕"""
        self.bare.full(not self.bare.back)
        self.resized()

    def apply(self):
        """在「設定」選了視窗大小：現在的視窗馬上變成那樣"""
        self.bare.full(self.open == 'full')
        if self.open != 'full':
            u.ShowWindow(self.hwnd, 3 if self.open == 'max' else 9)
        self.resized()

    def resized(self, *_):
        """告訴網頁現在是全螢幕、最大化還是一般大小，和「設定」裡選的是哪一個"""
        core = self.form.webview.CoreWebView2
        if core and not u.IsIconic(self.hwnd):
            now = 'full' if self.bare.back else 'max' if u.IsZoomed(self.hwnd) else 'normal'
            core.ExecuteScriptAsync(f"typeof winState === 'function' && winState('{now}', '{self.open}')")

    def loaded(self, _, args):
        if not args.IsSuccess:               # 網頁載入失敗就沒有按鈕可按：離開全螢幕，把 Windows 的標題列放回來
            self.bare.full(False)
        self.bare.set(args.IsSuccess)
        self.resized()

    def crashed(self, *_):
        print(T('網頁當掉了，重新載入'), flush=True)
        self.bare.full(False); self.bare.set(False)
        self.form.webview.CoreWebView2.Reload()

    def menu(self, _, args):
        items = args.MenuItems
        for i in reversed(range(items.Count)):
            if items[i].Name not in ('undo', 'redo', 'cut', 'copy', 'paste', 'pasteAndMatchStyle', 'selectAll'):
                items.RemoveAt(i)
        if not items.Count:
            args.Handled = True

    def dialog(self, _, args):
        """網頁呼叫 alert、confirm、prompt，或有沒存的修改卻要重新整理時。不能在這裡直接等使用者按，先記下來，回到視窗的執行緒再問"""
        from System import Action
        kind, later = str(args.Kind), args.GetDeferral()

        def answer():
            try:
                if kind == 'Prompt':
                    import clr
                    clr.AddReference('Microsoft.VisualBasic')
                    from Microsoft.VisualBasic import Interaction
                    args.ResultText = Interaction.InputBox(args.Message, TITLE, args.DefaultText)       # 按取消是空的，網頁把空的當成取消
                    args.Accept()
                elif ask(args.Message if kind != 'Beforeunload' else T('有還沒存的修改，重新整理後會不見。要繼續嗎？'), 0 if kind == 'Alert' else OK_CANCEL, self.hwnd):
                    args.Accept()
            finally:
                later.Complete()
        self.form.BeginInvoke(Action(answer))

    def show(self):
        if u.IsIconic(self.hwnd):
            u.ShowWindow(self.hwnd, 9)       # 9：從最小化還原
        u.SetForegroundWindow(self.hwnd)

    def js(self, code, wait=3):
        """在網頁裡執行一小段程式，等不到結果（網頁當掉、正開著對話框）就回傳 None，不能讓視窗關不掉"""
        got = []
        t = threading.Thread(target=lambda: got.append(self.win.evaluate_js(code)), daemon=True)
        t.start(); t.join(wait)
        return got[0] if got else None

    def closing(self, _, args):
        from System.Windows.Forms import CloseReason
        if self.ok or args.CloseReason == CloseReason.WindowsShutDown:       # 關機時不擋：沒做完的工作，下次開始時會先還原
            place = self.bare.back or now_place(self.hwnd)
            return save(**place) if place else None
        args.Cancel = True                   # 先不關，另外開一條執行緒去問：在這裡等網頁回答的話，視窗會卡住
        if not self.asking:
            self.asking = True
            threading.Thread(target=self.ask_close, daemon=True).start()

    def quit(self):
        """更新時由 server.py 呼叫：網頁已經問過了，直接關"""
        from System import Action
        self.server.stop_all()
        self.ok = True
        self.form.BeginInvoke(Action(self.form.Close))

    def ask_close(self):
        from System import Action
        try:
            jobs = self.server.running_jobs()
            dirty = self.js("typeof unsaved === 'function' && unsaved()")
            text = []
            if jobs:
                text.append(T('還有工作正在跑：\n') + '\n'.join('・' + j['cmd'] for j in jobs) +
                            T('\n\n現在關閉會停止它，這一輪做到一半的結果會留在紀錄裡。想讓它做完，請按「取消」，把視窗縮到最小就好。'))
            if dirty is not False:
                text.append(T('有還沒存的修改，關閉後會不見。') if dirty else T('介面沒有回應，可能有還沒存的修改。'))
            if text and not ask('\n\n'.join(text) + T('\n\n確定要關閉嗎？'), OK_CANCEL | WARN | SECOND, self.hwnd):
                return
            if self.server.running_jobs():
                self.win.set_title(TITLE + T('（正在停止工作，請稍等…）'))
                self.js("document.body.inert = true; document.body.style.opacity = .4", 1)
            self.server.stop_all()
            self.ok = True
            self.form.BeginInvoke(Action(self.form.Close))
        except Exception:
            traceback.print_exc()
            self.ok = True                   # 出錯也要關得掉：再按一次就會直接關
        finally:
            self.asking = False


def missing():
    """獨立視窗缺什麼；都有就是 None。要先檢查 WebView2：沒有它，pywebview 會改用很舊的 IE 核心，介面會壞掉"""
    try:
        import webview                                                                   # noqa: F401
        from webview.platforms import winforms
    except ImportError as e:
        return T('還沒安裝需要的套件（{name}）。請在工具資料夾執行 .venv\\Scripts\\python.exe -m pip install -r requirements.txt', name=e.name or e)
    except Exception as e:
        return T('視窗套件載入失敗（{e}）', e=e)
    if not winforms.is_chromium:
        return T('這台電腦沒有 Microsoft Edge WebView2。Windows 11 內建；沒有的話到 https://developer.microsoft.com/microsoft-edge/webview2/ 下載「Evergreen」版安裝')


# ---------- 桌面捷徑 ----------
def make_shortcut(folder=None):
    """在桌面建立捷徑，回傳捷徑的位置。直接呼叫 Windows 的功能，才能把 APP_ID 寫進捷徑（釘選到工作列後，點它才會開這個工具）"""
    class GUID(ctypes.Structure):
        _fields_ = [('a', w.DWORD), ('b', w.WORD), ('c', w.WORD), ('d', ctypes.c_ubyte * 8)]
    ole, shell = ctypes.OleDLL('ole32'), ctypes.OleDLL('shell32')

    def guid(s):
        g = GUID(); ole.CLSIDFromString(ctypes.c_wchar_p(s), ctypes.byref(g)); return g

    def call(obj, i, *a, types=()):          # 呼叫 COM 物件的第 i 個函式
        table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
        return ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *types)(table[i])(obj, *a)

    def cast_to(obj, iid):                   # QueryInterface：同一個物件換另一組功能用
        out = ctypes.c_void_p()
        call(obj, 0, ctypes.byref(guid(iid)), ctypes.byref(out), types=(ctypes.c_void_p, ctypes.c_void_p))
        return out
    ole.CoInitialize(None)
    if not folder:
        s = ctypes.c_wchar_p()               # 桌面可能被 OneDrive 搬走，要問 Windows 在哪裡
        shell.SHGetKnownFolderPath(ctypes.byref(guid('{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}')), 0, None, ctypes.byref(s))
        folder = s.value
    link = ctypes.c_void_p()
    ole.CoCreateInstance(ctypes.byref(guid('{00021401-0000-0000-C000-000000000046}')), None, 1,
                         ctypes.byref(guid('{000214F9-0000-0000-C000-000000000046}')), ctypes.byref(link))
    text = (ctypes.c_wchar_p,)
    call(link, 20, str(ROOT / '.venv' / 'Scripts' / 'pythonw.exe'), types=text)          # SetPath
    call(link, 11, f'"{ROOT / "gui" / "app.py"}"', types=text)                           # SetArguments
    call(link, 9, str(ROOT), types=text)                                                 # SetWorkingDirectory
    call(link, 7, T('iciici Forge：用 AI 做遊戲的流程工具'), types=text)                       # SetDescription
    call(link, 17, str(ICON), 0, types=(ctypes.c_wchar_p, ctypes.c_int))                 # SetIconLocation

    class Key(ctypes.Structure):
        _fields_ = [('fmt', GUID), ('pid', w.DWORD)]

    class Value(ctypes.Structure):           # PROPVARIANT，只用到「一段文字」
        _fields_ = [('type', w.WORD), ('pad', w.WORD * 3), ('text', ctypes.c_wchar_p), ('more', ctypes.c_void_p)]
    store = cast_to(link, '{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}')                      # IPropertyStore
    call(store, 6, ctypes.byref(Key(guid('{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}'), 5)), ctypes.byref(Value(type=31, text=APP_ID)), types=(ctypes.c_void_p,) * 2)
    call(store, 7)                                                                       # Commit
    target = Path(folder) / f'{TITLE}.lnk'
    call(cast_to(link, '{0000010B-0000-0000-C000-000000000046}'), 6, str(target), True, types=(ctypes.c_wchar_p, w.BOOL))      # IPersistFile.Save
    return target


def relaunch():
    """用 pythonw 啟動（捷徑）時，改用帶「隱藏主控台」的 python 再開一次自己。
    pythonw 沒有主控台，之後每開一次 git、Godot 都會閃出黑色視窗；有一個隱藏的，它們就會共用它"""
    DATA.mkdir(parents=True, exist_ok=True)
    log = DATA / 'app.log'
    if log.exists() and log.stat().st_size > 1 << 20:
        log.write_text('', 'utf-8')
    with open(log, 'a', encoding='utf-8') as f:
        subprocess.Popen([str(Path(sys.executable).with_name('python.exe')), str(Path(__file__).resolve()), *sys.argv[1:]], cwd=ROOT, stdin=subprocess.DEVNULL,
                         stdout=f, stderr=f, creationflags=subprocess.CREATE_NO_WINDOW, env=dict(os.environ, PYTHONIOENCODING='utf-8'))


def main():
    ap = argparse.ArgumentParser(description=T('iciici Forge 的獨立視窗'))
    ap.add_argument('--shortcut', action='store_true', help=T('在桌面建立捷徑，不開視窗'))
    ap.add_argument('--port', type=int, default=8765)
    a = ap.parse_args()
    if a.shortcut:
        return print(T('已建立捷徑：{make_shortcut}', make_shortcut=make_shortcut()))
    if Path(sys.executable).name.lower() == 'pythonw.exe':
        return relaunch()
    single = Single()
    if not single.first():
        return
    DATA.mkdir(parents=True, exist_ok=True)
    ctypes.OleDLL('shell32').SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(APP_ID))
    sys.path[:0] = [str(ROOT / 'gui'), str(ROOT)]
    import update
    state, text = update.startup()
    if state:                                # 正在更新，或上次更新中斷了：這時檔案可能新舊混在一起，不能開
        if state == 'broken':
            update.launch('repair', 'app')
        return ask(text, 0x40)
    why = missing()
    if not why:
        import server
        srv, url = server.open_server(a.port)
        print(T('iciici Forge 介面已啟動：{url}', url=url), flush=True)
        server.show_project()
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            app = App(server, url, single)
            server.CLOSE = app.quit
            why = app.run()
        finally:
            server.stop_all()
            srv.shutdown(); srv.server_close()
    if why:
        use_browser(why)


if __name__ == '__main__':
    try:
        main()
    except Exception as e:                   # 沒有指令視窗，出錯要跳訊息才看得到
        traceback.print_exc()
        ask(T('介面啟動失敗：{e}\n\n詳細內容在 {x}', e=e, x=DATA / 'app.log'), STOP_ICON)
        sys.exit(1)
