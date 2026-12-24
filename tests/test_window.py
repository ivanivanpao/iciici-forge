"""截圖、測試時的遊戲視窗不接收真的鍵盤（gates/godot_common.py 的 no_keyboard）。需要 GODOT，會跳出一次遊戲視窗。
不會真的送按鍵出去（會打到你正在用的程式），而是看 Windows 有沒有把視窗停用：停用的視窗收不到鍵盤和滑鼠"""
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
GC.run_godot(GAME, ['--import'], TMP / 'import.log', timeout=300)
seen = []


def windows():
    """現在看得到、標題是這個小遊戲的視窗：[有沒有停用]"""
    import ctypes
    from ctypes import wintypes as w
    u, out = ctypes.WinDLL('user32'), []
    proc = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    u.EnumWindows.argtypes = [proc, w.LPARAM]; u.IsWindowEnabled.argtypes = u.IsWindowVisible.argtypes = [w.HWND]
    u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]

    @proc
    def look(h, _):
        t = ctypes.create_unicode_buffer(200); u.GetWindowTextW(h, t, 200)
        if u.IsWindowVisible(h) and t.value.startswith(TITLE):
            out.append(not u.IsWindowEnabled(h))
        return True
    u.EnumWindows(look, 0)
    return out


stop = threading.Event()
watch = threading.Thread(target=lambda: [seen.extend(windows()) for _ in iter(lambda: stop.wait(0.05), True)])
watch.start()
r = GC.run_godot(GAME, ['--', '--models=placeholder', '--scenario=hold'], TMP / 'hold.log', r'RESULT checks=2 failures=0', window=True)
stop.set(); watch.join()
check('截圖用的視窗會被停用，收不到真的鍵盤', len(seen) > 5 and all(seen[2:]), seen)
check('測試程式自己送出的模擬按鍵照常有效，按住也不會中途放開', r['ok'], r['errors'])
finish()
