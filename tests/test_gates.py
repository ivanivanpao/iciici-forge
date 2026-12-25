"""關卡 1A（gates/model_gate.py）與 1B（gates/game_gate.py）的測試：正常要過，故意弄壞要被擋下。需要 GODOT、BLENDER（或 BLENDER_PY）、GUT_DIR。
用法（在專案根目錄）：.venv/Scripts/python.exe tests/test_gates.py

範例塔在 tests/fixtures/models/tower/。每一項各用自己的資料夾，同時跑幾項（預設 3，可用環境變數 JOBS 改）。
不呼叫 AI。協調器怎麼用這些關卡，在其他 test_*.py 測。
"""
import json, os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOWER = ROOT / 'tests' / 'fixtures' / 'models' / 'tower'
sys.path.insert(0, str(ROOT / 'gates'))
from godot_common import drop_temp, own_temp
T = own_temp('flow-gates-', keep=True)
import model_gate as G
sys.stdout.reconfigure(encoding='utf-8')
bad, total = [], 0


def check(name, ok, detail=''):
    global total
    total += 1
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f'  ← {detail}'), flush=True)
    if not ok:
        bad.append(name)


def edit(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


PY, SPEC = (TOWER / 'build_model.py').read_text('utf-8'), (TOWER / 'spec.json').read_text('utf-8')


def run(name, py=PY, spec=SPEC, source='build_model.py', prepare=None):
    """在自己的資料夾跑一次關卡，回傳 (回傳碼, gate-result.json 的內容, 輸出資料夾)"""
    d = T / name; d.mkdir()
    (d / 'build_model.py').write_text(py, 'utf-8'); (d / 'spec.json').write_text(spec, 'utf-8')
    if prepare:
        prepare(d)
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONIOENCODING', 'PYTHONUTF8')}      # 跟一般終端機一樣：不靠編碼設定也要能跑
    r = subprocess.run([sys.executable, str(ROOT / 'gates' / 'model_gate.py'), '--source', str(d / source), '--spec', str(d / 'spec.json'), '--out', str(d / 'out')],
                       capture_output=True, env=env, timeout=900)
    f = d / 'out' / 'gate-result.json'
    return r.returncode, json.loads(f.read_text('utf-8')) if f.exists() else {'crash': (r.stdout + r.stderr).decode('utf-8', 'replace')[-1500:]}, d / 'out'


def make_blend(d):
    """用腳本存出一個 .blend，代替人手動製作"""
    code = ('import bpy,runpy;bpy.ops.wm.read_factory_settings(use_empty=True);'
            f"runpy.run_path({str(d / 'build_model.py')!r})['build']();bpy.ops.wm.save_as_mainfile(filepath={str(d / 'source.blend')!r})")
    cmd = [os.environ['BLENDER_PY'], '-c', code] if os.environ.get('BLENDER_PY') else [os.environ['BLENDER'], '--background', '--factory-startup', '--python-expr', code]
    subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL)


HIT = "box('Hit-convcolonly', (2, 2, 4), (0, 0, 2))"
CASES = {      # 名稱: (顯示名稱, 該不該過, 結果裡要出現的文字, run 的參數)
    'ok': ('正常模型通過', True, '', {}),
    'size': ('尺寸錯被擋', False, '接合規格 bbox_min.x', {'py': edit(PY, '(2, 2, 0.5)', '(3, 2, 0.5)')}),
    'origin': ('原點位置錯被擋（尺寸對、整個往上移）', False, '接合規格 bbox_min.y',
               {'py': PY.replace('    cx, cy, cz = center\n', '    cx, cy, cz = center\n    cz += 1\n')}),
    'nohit': ('沒有碰撞被擋', False, '碰撞形狀數', {'py': edit(PY, HIT, 'pass')}),
    'crash': ('腳本出錯被擋', False, 'ZeroDivisionError', {'py': edit(PY, 'def build():', 'def build():\n    1/0')}),
    'tris': ('面數超標被擋', False, '三角形數', {'spec': edit(SPEC, '"max_triangles": 500', '"max_triangles": 10')}),
    'noview': ('截圖角度清單是空的被擋（不會變成沒有截圖卻算通過）', False, '截圖角度 0 個', {'spec': json.dumps(dict(json.loads(SPEC), views=[]))}),
    'nomat': ('沒有材質被擋，中文訊息沒有變亂碼', False, 'Base：沒有材質', {'py': edit(PY, ", material('stone', (0.12, 0.13, 0.15))", '')}),
    'scale': ('縮放沒有套用被擋', False, '縮放沒有套用', {'py': edit(PY, '    return o\n', '    o.scale = (2, 1, 1)\n    return o\n')}),
    'net': ('腳本想連網：違規，而且沒有執行', False, 'urllib', {'py': "import urllib.request\nurllib.request.urlopen('https://example.invalid/')\n" + PY}),
    'blend': ('手動做的 .blend 走同一套檢查，通過', True, '', {'source': 'source.blend', 'prepare': make_blend}),
}
with ThreadPoolExecutor(int(os.environ.get('JOBS', '3'))) as ex:
    done = {k: ex.submit(run, k, **c[3]) for k, c in CASES.items()}
    for k, (label, want, text, _) in CASES.items():
        rc, res, out = done[k].result()
        found = json.dumps({f: res.get(f) for f in ('errors', 'violations', 'failed_checks')}, ensure_ascii=False)
        check('1A ' + label, (rc == 0) == want and res.get('ok') is want and text in found, res)
        if k in ('ok', 'blend'):
            check(f'1A {label}：有 model.glb 和每個角度的截圖', (out / 'model.glb').exists() and [s['file'] for s in res['shots']] == ['1-iso.png', '2-front.png']
                  and all((out / s['file']).stat().st_size > 5000 for s in res['shots']), res)
        if k == 'net':
            check('1A 有違規時沒有開 Blender', not (out / 'blender.log').exists() and not (out / 'model.glb').exists())


# ---------- 關卡 1B：遊戲（模型用方塊代替）----------
def game(name, edits=(), *args):
    """遊戲範本＋測試用小遊戲，照 edits 改掉幾個檔案（內容是 None 就刪掉），跑一次關卡。回傳 (回傳碼, 結果, 輸出資料夾)"""
    d = T / name
    shutil.copytree(ROOT / 'templates' / 'game', d, ignore=shutil.ignore_patterns('.godot'))
    for f in ('acceptance/start.gd', 'test/unit/test_start.gd', 'test/unit/test_screen.gd', 'test/unit/test_language.gd', 'test/unit/test_save_file.gd', 'test/unit/test_controls.gd', 'test/scenarios/pause_menu.gd'):
        (d / f).unlink()
    shutil.copytree(ROOT / 'tests' / 'fixtures' / 'game', d, dirs_exist_ok=True)
    shutil.copytree(os.environ['GUT_DIR'], d / 'addons' / 'gut')
    (d / 'assets' / 'models' / 'contracts.json').write_text(json.dumps({'tower': json.loads(SPEC)['contract']}), 'utf-8')
    for f, text in dict(edits).items():
        if text is None:
            (d / f).unlink()
        else:
            (d / f).parent.mkdir(parents=True, exist_ok=True); (d / f).write_text(text, 'utf-8')
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONIOENCODING', 'PYTHONUTF8')}
    out = T / (name + '-out')
    r = subprocess.run([sys.executable, str(ROOT / 'gates' / 'game_gate.py'), '--game', str(d), '--out', str(out), '--models', 'placeholder', '--viewport', '640x360', *args],
                       capture_output=True, env=env, timeout=900)
    f = out / 'gate-result.json'
    return r.returncode, json.loads(f.read_text('utf-8')) if f.exists() else {'crash': (r.stdout + r.stderr).decode('utf-8', 'replace')[-1500:]}, out


MAIN = (ROOT / 'tests' / 'fixtures' / 'game' / 'main.gd').read_text('utf-8')
SHOTS = (ROOT / 'tests' / 'fixtures' / 'game' / 'shots.json').read_text('utf-8')
GAMES = {      # 名稱: (顯示名稱, 該不該過, 停在哪一步, 錯誤裡要出現的文字, 改掉的檔案)
    'g-ok': ('正常遊戲通過', True, '截圖 01-after-press', '', {}),
    'g-syntax': ('主場景語法錯被擋', False, '匯入', 'main.gd', {'main.gd': MAIN + 'func broken(\n'}),
    'g-unused': ('沒人引用的腳本語法錯也被擋', False, '全部腳本可編譯', 'unused.gd', {'entities/unused.gd': 'extends Node\nfunc broken(\n'}),
    'g-play': ('玩法壞掉被擋（按鍵沒加一）', False, '情境 press_key', '次數應該是 1', {'main.gd': edit(MAIN, 'counter.add()', 'pass')}),
    'g-unit': ('單元測試沒過被擋', False, '單元測試', '', {'counter.gd': 'extends RefCounted\nvar value := 0\nfunc add() -> void:\n\tvalue += 2\n'}),
    'g-badtest': ('測試檔壞掉被擋，不會被當成沒事', False, None, 'test_broken.gd', {'test/unit/test_broken.gd': 'extends GutTest\nfunc test_x(\n'}),
    'g-notest': ('沒有任何單元測試被擋', False, '單元測試', '沒有任何測試', {'test/unit/test_counter.gd': None}),
    'g-empty': ('情境沒有檢查任何東西被擋', False, None, '情境 empty', {'test/scenarios/empty.gd': 'extends RefCounted\nfunc run(t) -> void:\n\tawait t.frames(1)\n'}),
    'g-noshots': ('鏡頭清單是空的被擋', False, '截圖', '沒有任何截圖', {'shots.json': '{"shots": []}'}),
    'g-badshot': ('鏡頭清單的截圖名稱想寫到別的地方被擋', False, '截圖', 'name', {'shots.json': SHOTS.replace('01-after-press', '../x')}),
}
with ThreadPoolExecutor(int(os.environ.get('JOBS', '3'))) as ex:
    done = {k: ex.submit(game, k, c[4]) for k, c in GAMES.items()}
    for k, (label, want, last, text, _) in GAMES.items():
        rc, res, out = done[k].result()
        steps = res.get('steps') or [{}]
        check('1B ' + label, (rc == 0) == want and res.get('ok') is want and (last is None or steps[-1].get('name') == last) and text in json.dumps(res.get('errors'), ensure_ascii=False), res)
        if k == 'g-ok':
            check('1B 正常遊戲：有截圖', [s['file'] for s in res['shots']] == ['01-after-press.png'] and (out / '01-after-press.png').read_bytes()[16:24] == (640).to_bytes(4, 'big') + (360).to_bytes(4, 'big'), res)   # PNG 標頭裡的寬、高

if os.name == 'nt':
    import ctypes
    k = ctypes.windll.kernel32; k.AllocConsole(); k.SetConsoleOutputCP(950)
    G.run_godot(ROOT / 'gates' / 'godot_lab', ['--version'], T / 'cp.log')
    check('執行 Godot 後，終端機的編碼沒有被改掉', k.GetConsoleOutputCP() == 950, k.GetConsoleOutputCP())


def viol(code):
    p = T / 'v.py'; p.write_text(code, 'utf-8')
    return G.source_violations(p)


check('原始碼檢查：範例塔沒有違規', viol(PY) == [], viol(PY))
for code in ('import os', 'import subprocess as s', 'from pathlib import Path', 'from bpy import data', "open('x')", "exec('1')", "__import__('os')", '().__class__',
             "import bpy\nbpy.ops.wm.save_mainfile()", "import bpy\nO = bpy.ops\nO.wm.open_mainfile(filepath='x')", "import bpy\nbpy.data.images.load('x.png')",
             "import bpy\nbpy.ops.import_scene.gltf(filepath='x')", "import bpy\nbpy.data.libraries.load('x')", 'import random\nrandom.random()', 'import random\nrandom.seed()'):
    check('原始碼檢查：擋下 ' + code.replace('\n', '；'), viol(code))
for code in ('import bpy, bmesh, math\nfrom mathutils import Vector', 'import random\nrandom.seed(1)\nrandom.random()', 'import random\nr = random.Random(7)\nr.random()'):
    check('原始碼檢查：不誤擋 ' + code.replace('\n', '；'), viol(code) == [], viol(code))

if bad:
    print('輸出保留在', T)
else:
    shutil.rmtree(T, ignore_errors=True)
print(f'\n共 {total} 項，通過 {total - len(bad)} 項，失敗 {len(bad)} 項')
sys.exit(bool(bad))
