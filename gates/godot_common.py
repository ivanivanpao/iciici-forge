"""Godot 關卡共用：執行一次 Godot，並用四個條件判定有沒有過。

為什麼不能只看回傳碼：Godot 4 在腳本壞掉、場景載不起來時，常常還是回傳 0。
所以要同時符合：回傳碼 0、log 有預期的標記、log 沒有錯誤、沒有逾時。
"""
import os, re, shutil, subprocess, sys
from pathlib import Path

ERROR_RE = re.compile(r'^\s*(SCRIPT ERROR|USER ERROR|USER SCRIPT ERROR|ERROR|Parse Error)\b.*', re.M)
ANSI_RE = re.compile(r'\x1b\[[0-9;]*m')
# Windows：給它自己的隱藏主控台。Godot 會把主控台編碼改成 UTF-8，共用的話會改到你的終端機，
# 之後同一個終端機裡，路徑有中文的 .cmd 檔就讀不到。遊戲視窗不受影響，照常顯示
NO_CONSOLE = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}


def godot_bin():
    exe = os.environ.get('GODOT') or shutil.which('godot')
    if not exe:
        raise SystemExit('找不到 Godot：請設定環境變數 GODOT（Windows 用檔名帶 _console 的執行檔）')
    return exe


def run_godot(project, args, log_file, must_see=None, window=False, timeout=180, ignore=()):
    """回傳 {'ok', 'errors', 'log'}。window=True 才會真的畫畫面（截圖用）；否則加 --headless。
    ignore：要忽略的錯誤（正規表示式），只能放已確認無害的引擎訊息。"""
    cmd = [godot_bin(), '--path', str(project)] + ([] if window else ['--headless']) + list(args)
    if window and sys.platform.startswith('linux') and not os.environ.get('DISPLAY') and shutil.which('xvfb-run'):
        cmd = ['xvfb-run', '-a'] + cmd + []
    if window:
        cmd[cmd.index('--path'):cmd.index('--path')] = ['--audio-driver', 'Dummy']     # 截圖不需要音效裝置
    errors = []
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL, **NO_CONSOLE)
        text, rc = (r.stdout + r.stderr).decode('utf-8', 'replace'), r.returncode
    except subprocess.TimeoutExpired as e:
        text, rc = ((e.stdout or b'') + (e.stderr or b'')).decode('utf-8', 'replace'), 124
        errors.append(f'逾時（{timeout} 秒），已強制結束')
    text = ANSI_RE.sub('', text)
    Path(log_file).parent.mkdir(parents=True, exist_ok=True)
    Path(log_file).write_text(text, 'utf-8')
    if rc not in (0, 124):
        errors.append(f'回傳碼 {rc}')
    skip = [re.compile(p) for p in ignore]
    for m in ERROR_RE.finditer(text):
        line = m.group(0).strip()
        if not any(p.search(line) for p in skip) and line not in errors:
            errors.append(line[:400])
    if must_see and not re.search(must_see, text):
        errors.append(f'log 裡找不到預期的標記：{must_see}（可能根本沒跑起來）')
    return {'ok': not errors, 'errors': errors, 'log': text}
