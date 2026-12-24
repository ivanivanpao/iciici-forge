"""自動測試的入口：改了 orchestrator.py、gates/、gui/ 之後跑一次，確認之前修好的行為沒被改壞。

用法（在專案根目錄）：.venv/Scripts/python.exe tests/run_tests.py            全部
                      .venv/Scripts/python.exe tests/run_tests.py lock gui   只跑 test_lock.py、test_gui.py

每個 test_*.py 各建一份工具副本，用「假的 claude」代替真的 Claude：不消耗訂閱額度，也不動你真正的專案。
同時跑幾組由環境變數 JOBS 決定（預設 3）。沒過的項目會印出來；有失敗的那一組會保留副本並印出位置。
需要：.venv、git、Godot、Blender、GUT（一鍵安裝裝好的，或環境變數 GODOT、BLENDER、GUT_DIR）。會跳出 Godot 視窗截圖，不要最小化
"""
import os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'gates'), str(HERE.parent)]
import update
update.use_installed()                              # 用一鍵安裝裝的 Godot、Blender、GUT（有的話），不用自己設環境變數
from godot_common import clean_temps, leash_self
leash_self()                                        # 你中途關掉它，正在跑的測試和它們開的視窗也一起結束
clean_temps()                                       # 超過一天的測試副本（測試沒過時留下的）


def run(f):
    t = time.time()
    r = subprocess.run([sys.executable, str(f)], cwd=HERE.parent, capture_output=True, text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL)
    return f.stem, r.returncode, r.stdout + r.stderr, time.time() - t


files = sorted(HERE.glob('test_*.py'))
if sys.argv[1:]:
    miss = [a for a in sys.argv[1:] if not (HERE / f'test_{a}.py').exists()]
    if miss:
        sys.exit(f"沒有這幾組測試：{'、'.join(miss)}。現有的：{'、'.join(f.stem[5:] for f in files)}")
    files = [HERE / f'test_{a}.py' for a in sys.argv[1:]]
total = passed = 0
bad = []
with ThreadPoolExecutor(int(os.environ.get('JOBS', '3'))) as ex:
    for job in as_completed([ex.submit(run, f) for f in files]):
        name, rc, out, sec = job.result()
        m = re.search(r'共 (\d+) 項，通過 (\d+) 項', out)      # 每一組最後都會印總結；沒印出來就是中途當掉，也算失敗
        n, ok = (int(m[1]), int(m[2])) if m else (0, 0)
        total += n; passed += ok
        good = rc == 0 and m and n > 0 and n == ok
        print(f"{'PASS' if good else 'FAIL'} {name}：{ok}/{n}（{sec:.0f} 秒）", flush=True)
        if not good:
            total += n == ok                               # 中途當掉或沒印總結：算一項失敗，不能顯示「失敗 0 項」
            bad.append(name)
            print('\n'.join('    ' + l for l in out.splitlines() if not l.startswith('PASS '))[-6000:], flush=True)
print(f"\n共 {len(files)} 組、{total} 項，通過 {passed} 項，失敗 {total - passed} 項" + (f"；沒過的組：{'、'.join(bad)}" if bad else ''))
sys.exit(bool(bad))
