"""把一個程式開在 Windows 的另一個看不見的桌面上，等它結束，回傳碼照傳：python aside.py <程式> <參數…>

檢查和截圖一定要真的開視窗才畫得出畫面。開在你的桌面上，會擋住畫面、搶走你正在打字的視窗。
移到螢幕外面也不行：Godot 開視窗的前半秒不理會外面的指令，還是會閃一下、搶走焦點。
這裡的桌面不是工作列上的「虛擬桌面」，是 Windows 內建、完全分開的一塊：上面的視窗照常用顯示卡畫，
但不會出現在任何螢幕和工作列，也收不到真的鍵盤和滑鼠。沒有程式在用時，Windows 會自動收掉它。
開不了那個桌面時，照原本的方式開在你的桌面上，檢查照常進行，log 會有一行 ASIDE。
"""
import ctypes, subprocess, sys
from ctypes import wintypes as w

NAME = 'iciici-forge'


class Startup(ctypes.Structure):               # Windows 的 STARTUPINFOW。Python 內建的不能指定桌面，所以自己寫
    _fields_ = [('size', w.DWORD), ('_1', w.LPWSTR), ('desktop', w.LPWSTR), ('title', w.LPWSTR), ('_2', w.DWORD * 7), ('flags', w.DWORD),
                ('show', w.WORD), ('_3', w.WORD), ('_4', w.LPVOID), ('stdin', w.HANDLE), ('stdout', w.HANDLE), ('stderr', w.HANDLE)]


class Started(ctypes.Structure):               # PROCESS_INFORMATION
    _fields_ = [('process', w.HANDLE), ('thread', w.HANDLE), ('pid', w.DWORD), ('tid', w.DWORD)]


def main(cmd):
    u, k = ctypes.WinDLL('user32', use_last_error=True), ctypes.WinDLL('kernel32', use_last_error=True)
    u.CreateDesktopW.restype, u.CreateDesktopW.argtypes = w.HANDLE, [w.LPCWSTR, w.LPVOID, w.LPVOID, w.DWORD, w.DWORD, w.LPVOID]
    k.GetStdHandle.restype, k.GetStdHandle.argtypes = w.HANDLE, [w.DWORD]
    k.SetHandleInformation.argtypes = [w.HANDLE, w.DWORD, w.DWORD]
    k.CreateProcessW.argtypes = [w.LPCWSTR, w.LPWSTR, w.LPVOID, w.LPVOID, w.BOOL, w.DWORD, w.LPVOID, w.LPCWSTR, ctypes.POINTER(Startup), ctypes.POINTER(Started)]
    k.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
    k.GetExitCodeProcess.argtypes = [w.HANDLE, ctypes.POINTER(w.DWORD)]
    desk = u.CreateDesktopW(NAME, None, None, 0, 0x10000000, None)       # 已經有了就打開同一個；0x10000000：全部權限
    if not desk:
        print(f'ASIDE: CreateDesktop {ctypes.get_last_error()}', file=sys.stderr, flush=True)
    pipes = [k.GetStdHandle(n & 0xffffffff) for n in (-10, -11, -12)]    # 輸入、輸出、錯誤輸出：直接交給它用
    for h in pipes:
        k.SetHandleInformation(h, 1, 1)
    info = Startup(size=ctypes.sizeof(Startup), desktop=NAME if desk else None, flags=0x100, stdin=pipes[0], stdout=pipes[1], stderr=pipes[2])
    got, code = Started(), w.DWORD()
    if not k.CreateProcessW(None, ctypes.create_unicode_buffer(subprocess.list2cmdline(cmd)), None, None, True, 0, None, None, ctypes.byref(info), ctypes.byref(got)):
        print(f'ERROR: {cmd[0]}: {ctypes.FormatError(ctypes.get_last_error())}', file=sys.stderr, flush=True)
        return 1
    k.WaitForSingleObject(got.process, 0xffffffff)
    k.GetExitCodeProcess(got.process, ctypes.byref(code))
    return code.value


if __name__ == '__main__':
    sys.stderr.reconfigure(encoding='utf-8')
    code = main(sys.argv[1:])
    ctypes.WinDLL('kernel32').ExitProcess(w.DWORD(code))                 # sys.exit 放不下 Windows 比較大的回傳碼（程式當掉時）
