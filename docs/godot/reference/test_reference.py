#!/usr/bin/env python3
"""驗證參考檔：正常要過，故意弄壞要被擋下。需要 GODOT、BLENDER（或 BLENDER_PY）、GUT_DIR（addons/gut 資料夾）。"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
import sync_models as S
R = Path(__file__).resolve().parent
T = Path(tempfile.mkdtemp(prefix='flow-ref-'))
os.environ['PYTHONIOENCODING'] = 'utf-8'      # 關卡會印中文；Windows 預設用 cp950 輸出，下面用 UTF-8 讀會當掉
bad = []


def gate(script, *a):
    r = subprocess.run([sys.executable, str(R / 'gates' / script), *map(str, a)], capture_output=True, text=True, encoding='utf-8')
    return r.returncode, r.stdout + r.stderr


def expect(name, want_ok, r, contains=''):
    ok = (r[0] == 0) == want_ok and contains in r[1]
    print('過  ' if ok else '不過', name, flush=True)
    if not ok:
        bad.append(name); print(r[1][-1500:])


def edited(path, old, new, fn):
    s = path.read_text('utf-8'); assert old in s, (path, old)
    path.write_text(s.replace(old, new, 1), 'utf-8')
    try: fn()
    finally: path.write_text(s, 'utf-8')


M = T / 'models'; shutil.copytree(R / 'examples' / 'models', M)
G = T / 'game'; shutil.copytree(R / 'templates' / 'game', G); shutil.copytree(os.environ['GUT_DIR'], G / 'addons' / 'gut')
py, spec = M / 'tower' / 'build_model.py', M / 'tower' / 'spec.json'
model = lambda src=py, o='m': gate('model_gate.py', '--source', src, '--spec', spec, '--out', T / o)
game = lambda mode, o='g': gate('game_gate.py', '--game', G, '--out', T / o, '--models', mode)

expect('1A 正常模型通過', True, model())
edited(py, '(2, 2, 0.5)', '(3, 2, 0.5)', lambda: expect('1A 尺寸錯被擋', False, model(o='x'), '接合規格 bbox_min.x'))
edited(py, "box('Hit-convcolonly', (2, 2, 4), (0, 0, 2))", 'pass', lambda: expect('1A 沒有碰撞被擋', False, model(o='x'), '碰撞形狀數'))
edited(py, 'def build():', 'def build():\n    1/0', lambda: expect('1A 腳本出錯被擋', False, model(o='x'), 'ZeroDivisionError'))
edited(spec, '"max_triangles": 500', '"max_triangles": 10', lambda: expect('1A 面數超標被擋', False, model(o='x'), '三角形數'))

# 人手動做的 .blend：走同一套檢查（這裡用腳本存出一個 .blend 來代替手動製作）
blend = M / 'tower' / 'source.blend'
code = ("import bpy,runpy;bpy.ops.wm.read_factory_settings(use_empty=True);"
        f"runpy.run_path({str(py)!r})['build']();bpy.ops.wm.save_as_mainfile(filepath={str(blend)!r})")
cmd = [os.environ['BLENDER_PY'], '-c', code] if os.environ.get('BLENDER_PY') else [os.environ['BLENDER'], '--background', '--python-expr', code]
subprocess.run(cmd, capture_output=True)
expect('1A 手動做的 .blend 通過', True, model(blend, 'blend'))

S.sync_contracts(M, G, ['tower'])
expect('1B 沒有任何真模型也能通過', True, game('placeholder', 'code'))
expect('2 模型沒發布時被擋', False, game('real', 'x'), '模型還沒發布')
main, unit = G / 'main.gd', G / 'test' / 'unit' / 'test_counter.gd'
edited(main, 'counter.add()', 'pass', lambda: expect('1B 功能壞掉被擋', False, game('placeholder', 'x'), '次數應該是 1'))
edited(main, 'print("BOOT_OK")', 'print("BOOT_OK"', lambda: expect('1B 語法錯被擋', False, game('placeholder', 'x')))
edited(unit, 'c.add()', 'c.nope(', lambda: expect('1B 測試檔壞掉被擋', False, game('placeholder', 'x')))
(G / 'unused.gd').write_text('extends Node\nfunc f():\n\tvar x = KinematicBody2D.new()\n', 'utf-8')
expect('1B 沒人用到的壞腳本也被擋', False, game('placeholder', 'x'), 'unused.gd'); (G / 'unused.gd').unlink()

rel = T / 'released' / 'tower'; rel.mkdir(parents=True)
shutil.copy(T / 'm' / 'model.glb', rel / 'model.glb')
(rel / 'release.json').write_text(json.dumps({'sha256': S.sha256(rel / 'model.glb')}), 'utf-8')
S.sync_models(T / 'released', G, ['tower'])
expect('2 指紋一致', True, (len(S.verify_models(T / 'released', G, ['tower'])), ''))
expect('2 組合後通過', True, game('real', 'all'))
# 接合問題：模型本身合理，但原點不照規格；程式沒變，只有關卡 2 會抓到
off = M / 'off.py'; off.write_text(py.read_text('utf-8').replace('(0, 0, 2))      #', '(1, 0, 2))      #'), 'utf-8')
subprocess.run([sys.executable, str(R / 'gates' / 'model_gate.py'), '--source', off, '--spec', spec, '--out', T / 'off'], capture_output=True)
shutil.copy(T / 'off' / 'model.glb', G / 'assets' / 'models' / 'tower' / 'model.glb')
expect('2 碰撞位置跟規格不符被擋', False, game('real', 'x'), '碰撞面位置不對')
expect('2 模型被換掉，指紋不符', False, (len(S.verify_models(T / 'released', G, ['tower'])), ''))
if os.environ.get('KEEP'):
    print('輸出保留在', T)
else:
    shutil.rmtree(T, ignore_errors=True)
print('全部通過' if not bad else f'{len(bad)} 項不過'); sys.exit(bool(bad))
