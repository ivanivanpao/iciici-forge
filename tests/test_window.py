"""檢查和截圖用的遊戲視窗不打擾你：開在看不見的桌面上（gates/aside.py），不出現、不搶走你正在用的視窗；真的開在你的桌面上時，不接收真的鍵盤（gates/godot_common.py 的 no_keyboard）。
需要 GODOT，有一項會跳出一次遊戲視窗，幾秒後自己關掉。不會真的送按鍵出去（會打到你正在用的程式），而是看 Windows 有沒有把視窗停用：停用的視窗收不到鍵盤和滑鼠"""
import threading
from common import *
import godot_common as GC

TITLE = 'Flow Test keys'                       # 專用的標題：別組測試同時跑時，也會開叫 Flow Test 的視窗，不能算進來
make_game(GAME)
pg = GAME / 'project.godot'; pg.write_text(pg.read_text('utf-8').replace('config/name="Flow Test"', f'config/name="{TITLE}"'), 'utf-8')
(GAME / 'assets' / 'models' / 'contracts.json').write_text(json.dumps({'tower': json.loads((TOWER / 'spec.json').read_text('utf-8'))['contract']}), 'utf-8')
(GAME / 'acceptance' / 'hold.gd').write_text('extends RefCounted\n\nfunc run(t) -> void:\n\tInput.action_press("interact")\n\tawait t.frames(120)\n'
                                             '\tt.check(Input.is_action_pressed("interact"), "模擬的按鍵中途被放開")\n\tInput.action_release("interact")\n'
                                             '\tt.check(t.scene().get_node("UI/Label").text == "count: 1", "次數應該是 1")\n', 'utf-8')
(GAME / 'acceptance' / 'full.gd').write_text('extends RefCounted\n\nfunc run(t) -> void:\n\tvar w: Window = t.get_window()\n\tw.mode = Window.MODE_EXCLUSIVE_FULLSCREEN\n\tawait t.frames(30)\n'
                                             '\tt.check(w.mode == Window.MODE_EXCLUSIVE_FULLSCREEN, "沒有變成全螢幕")\n\tw.mode = Window.MODE_WINDOWED\n\tawait t.frames(30)\n', 'utf-8')
GC.run_godot(GAME, ['--import'], TMP / 'import.log', timeout=300)


def windows():
    """(現在看得到、標題是這個小遊戲的視窗：[有沒有停用], 你正在用的是不是它, 看不見的桌面上有幾個它的視窗)"""
    import ctypes
    from ctypes import wintypes as w
    u, out, far = ctypes.WinDLL('user32'), [], []
    proc = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    u.EnumWindows.argtypes = [proc, w.LPARAM]; u.IsWindowEnabled.argtypes = u.IsWindowVisible.argtypes = [w.HWND]
    u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
    u.GetForegroundWindow.restype = u.OpenDesktopW.restype = w.HANDLE
    u.OpenDesktopW.argtypes = [w.LPCWSTR, w.DWORD, w.BOOL, w.DWORD]
    u.EnumDesktopWindows.argtypes = [w.HANDLE, proc, w.LPARAM]; u.CloseDesktop.argtypes = [w.HANDLE]

    def mine(h):
        t = ctypes.create_unicode_buffer(200); u.GetWindowTextW(h, t, 200)
        return u.IsWindowVisible(h) and t.value.startswith(TITLE)

    @proc
    def look(h, _):
        if mine(h):
            out.append(not u.IsWindowEnabled(h))
        return True

    @proc
    def look_far(h, _):
        if mine(h):
            far.append(h)
        return True
    u.EnumWindows(look, 0)
    d = u.OpenDesktopW('iciici-forge', 0, False, 0x41)            # 0x41：讀取、列出視窗
    if d:
        u.EnumDesktopWindows(d, look_far, 0); u.CloseDesktop(d)
    front = u.GetForegroundWindow()
    return out, bool(front and mine(front)), len(far)


def watch(name, must, **kw):
    """跑一次情境，途中一直看視窗。回傳 (結果, 看到的視窗, 有沒有搶到焦點, 看不見的桌面上看到幾次)"""
    seen, front, far, stop = [], [], [], threading.Event()

    def go():
        while not stop.wait(0.02):
            a, b, c = windows()
            seen.extend(a); front.append(b); far.append(c)
    th = threading.Thread(target=go); th.start()
    r = GC.run_godot(GAME, ['--', '--models=placeholder', f'--scenario={name}', f"--shot={TMP / (name + '.png')}"], TMP / f'{name}.log', must, window=True, **kw)
    stop.set(); th.join()
    return r, seen, any(front), sum(far)


HOLD = r'RESULT checks=3 failures=0'
r, seen, front, far = watch('hold', HOLD)
check('檢查用的視窗：真的有開，但開在看不見的桌面上，你的畫面上沒有，也沒有搶走你正在用的視窗', far > 5 and not seen and not front, (far, seen, front))
check('測試程式自己送出的模擬按鍵照常有效，按住也不會中途放開', r['ok'], r['errors'])
hidden = png_pixels(TMP / 'hold.png')
r, seen, front, far = watch('full', r'RESULT checks=2 failures=0')
check('遊戲自己切成全螢幕：檢查照常，一樣不會出現在你的畫面上', r['ok'] and far > 5 and not seen and not front, (r['errors'], far, seen, front))

os.environ['FORGE_SHOW_WINDOWS'] = '1'
r, seen, _, far = watch('hold', HOLD)
del os.environ['FORGE_SHOW_WINDOWS']
check('設了 FORGE_SHOW_WINDOWS=1：視窗開在你的桌面上', r['ok'] and len(seen) > 5 and not far, (r['errors'], len(seen), far))
check('開在你的桌面上的截圖視窗會被停用，收不到真的鍵盤', len(seen) > 5 and all(seen[2:]), seen)
shown = png_pixels(TMP / 'hold.png')
check('兩種開法拍出來的截圖一模一樣，而且不是整片同一色', hidden == shown and len({bytes(row) for row in hidden[2]}) > 1)

# ---------- 換成別的程式，看轉手有沒有漏掉什麼 ----------
aside = lambda code, *a, **kw: GC.run_tree([PY, '-c', code, *a], 60, aside=True, **kw)
r = aside("import sys; print(sys.argv[1:]); print('錯', file=sys.stderr); sys.exit(7)", 'a b', '中文"引號"', '', env=dict(os.environ, PYTHONIOENCODING='utf-8'))
check('參數、輸出、錯誤訊息、回傳碼都照傳', r.returncode == 7 and r.stdout.decode('utf-8').strip() == repr(['a b', '中文"引號"', '']) and r.stderr.decode('utf-8').strip() == '錯', r)
r = aside(f"import ctypes; ctypes.WinDLL('kernel32').ExitProcess(ctypes.c_uint({GC.HEAP_CRASH}))")
check('程式自己當掉的回傳碼也照傳，才認得出來', r.returncode == GC.HEAP_CRASH, r.returncode)
beat = TMP / 'beat.txt'
try:
    GC.run_tree([PY, '-c', f"import time\nwhile True: open({str(beat)!r}, 'a').write('x'); time.sleep(0.05)"], 3, aside=True); late = False
except subprocess.TimeoutExpired:
    late = True
size = beat.stat().st_size; time.sleep(0.5)
check('逾時：看不見的桌面上的程式也會結束，不會留在背景', late and size > 0 and beat.stat().st_size == size, (late, size))
(TMP / 'nodesk.py').write_text(f"import sys; sys.path.insert(0, {str(REAL / 'gates')!r}); import aside; aside.NAME = 'bad\\\\name'; sys.exit(aside.main([sys.executable, '-c', 'print(5)']))", 'utf-8')
r = subprocess.run([PY, str(TMP / 'nodesk.py')], capture_output=True, text=True)
check('開不了看不見的桌面：照原本的方式開，檢查不會因此停下', r.returncode == 0 and r.stdout.strip() == '5' and 'ASIDE' in r.stderr, r)
finish()
