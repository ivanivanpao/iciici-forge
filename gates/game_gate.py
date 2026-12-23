#!/usr/bin/env python3
"""關卡 1B（程式檢查）和關卡 2（整體檢查）共用同一套檢查，只差用方塊還是真模型。

  python game_gate.py --game <遊戲資料夾> --out <輸出資料夾> --models placeholder   # 關卡 1B
  python game_gate.py --game <遊戲資料夾> --out <輸出資料夾> --models real          # 關卡 2

--extra <清單.json>：先跑這些自訂檢查（例如架構檢查）。AI 自己檢查時用；協調器正式檢查時是另外跑的。
順序由便宜到貴，前一步沒過就不跑後面（自訂檢查沒過還是會繼續，一次看到所有問題）：匯入 → 開機 → 全部腳本可編譯 → 單元測試 → 情境測試 → 截圖。
截圖那一步會跳出遊戲視窗，不要最小化。輸出 <out>/gate-result.json 和截圖；全部通過回傳 0，沒過回傳 1。
"""
import argparse, json, os, re, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from godot_common import NOTES, heavy_slot, run_godot, run_tree

SHOT_NAME_RE = re.compile(r'^[\w-]+$')          # 截圖名稱會當檔名：文字、數字、底線、連字號


def load_shots(game, spec):
    """讀鏡頭清單，回傳 (截圖清單, 錯誤清單)"""
    try:
        shots = json.loads(spec.read_text('utf-8'))['shots']
        bad = [f'第 {i} 筆的 {k} 沒寫或格式不對' for i, s in enumerate(shots, 1) for k in ('name', 'scenario')
               if not (isinstance(s.get(k), str) and SHOT_NAME_RE.match(s[k]))]
    except OSError:
        return [], [f'找不到鏡頭清單 {spec.name}']
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        return [], [f'鏡頭清單 {spec.name} 格式不對，要是 {{"shots": [{{"name": …, "scenario": …, "describe": …}}]}}：{type(e).__name__}: {e}']
    names = [s.get('name') for s in shots]
    if len(set(names)) != len(names):
        bad.append('截圖名稱重複')
    return shots, bad or ([] if shots else ['沒有任何截圖，視覺審查者沒有東西可以看'])


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding='utf-8')          # 輸出有中文；Windows 終端機預設不是 UTF-8
    ap = argparse.ArgumentParser()
    ap.add_argument('--game', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--models', choices=('placeholder', 'real'), required=True)
    ap.add_argument('--shots-spec', help='鏡頭清單的位置，預設是遊戲資料夾的 shots.json')
    ap.add_argument('--viewport', default='1280x720')
    ap.add_argument('--no-shots', action='store_true')
    ap.add_argument('--extra', help='自訂檢查的清單檔（JSON，一串指令），在遊戲資料夾裡執行')
    a = ap.parse_args()
    game, out = Path(a.game).resolve(), Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / 'gate-result.json').unlink(missing_ok=True)
    mode = f'--models={a.models}'
    res = {'ok': False, 'mode': a.models, 'steps': [], 'errors': [], 'shots': []}

    def step(name, r):
        res['steps'].append({'name': name, 'ok': r['ok']})
        res['errors'] += [f'{name}：{e}' for e in r['errors']]
        return r['ok']

    def scenario(name, extra=(), window=False, label=None):
        r = run_godot(game, (['--resolution', a.viewport] if window else []) + ['--', mode, f'--scenario={name}', *extra],
                      out / f'{label or name}.log', r'RESULT checks=[1-9]\d* failures=0\b', window=window)
        r['errors'] += [l for l in r['log'].splitlines() if l.startswith('FAIL: ')]
        r['ok'] = not r['errors']
        return r

    def unit():
        tests = list((game / 'test' / 'unit').rglob('test_*.gd'))
        if not tests:
            return {'ok': False, 'errors': ['test/unit/ 裡沒有任何測試']}
        r = run_godot(game, ['-d', '-s', 'addons/gut/gut_cmdln.gd', '-gdir=res://test/unit', '-ginclude_subdirs', '-gexit'],
                      out / 'unit.log', r'All tests passed')
        m = re.search(r'^Scripts\s+(\d+)', r['log'], re.M)       # GUT 載入失敗的測試檔會被跳過，要核對實際跑了幾個檔
        if not m or int(m.group(1)) < len(tests):
            r['errors'].append(f"有 {len(tests)} 個測試檔，實際只跑了 {m.group(1) if m else 0} 個")
            r['ok'] = False
        return r

    def extra(cmd):
        try:
            r = run_tree(cmd, 600, cwd=game, shell=True, text=True, encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONIOENCODING='utf-8'))
            return {'ok': r.returncode == 0, 'errors': [] if r.returncode == 0 else [(r.stdout + r.stderr).strip()[-2500:] or f'回傳碼 {r.returncode}']}
        except subprocess.TimeoutExpired:
            return {'ok': False, 'errors': ['逾時（600 秒）']}

    for cmd in json.loads(Path(a.extra).read_text('utf-8')) if a.extra else []:
        step('自訂檢查', extra(cmd))
    names = sorted({p.stem for d in ('acceptance', 'test/scenarios') for p in (game / d).glob('*.gd')})
    ok = step('匯入', run_godot(game, ['--import'], out / 'import.log', timeout=600)) \
        and step('開機', run_godot(game, ['--quit-after', '120', '--', mode], out / 'boot.log', r'BOOT_OK')) \
        and step('全部腳本可編譯', scenario('__compile_all__')) \
        and step('單元測試', unit())
    if ok and not names:
        ok = step('情境測試', {'ok': False, 'errors': ['沒有任何情境（acceptance/ 或 test/scenarios/）']})
    if ok:
        ok = all([step(f'情境 {n}', scenario(n)) for n in names])
    if ok and not a.no_shots:
        shots, bad = load_shots(game, Path(a.shots_spec).resolve() if a.shots_spec else game / 'shots.json')
        if bad:
            step('截圖', {'ok': False, 'errors': bad}); shots = []
        for s in shots:
            png = out / (s['name'] + '.png')
            png.unlink(missing_ok=True)
            r = scenario(s['scenario'], [f'--shot={png}'], window=True, label='shot-' + s['name'])
            if r['ok'] and not png.exists():
                r = {'ok': False, 'errors': ['沒有產生截圖']}
            if step(f"截圖 {s['name']}", r):
                res['shots'].append({'name': s['name'], 'file': png.name, 'describe': s.get('describe', '')})
    res['ok'] = not res['errors']
    res['notes'] = NOTES
    (out / 'gate-result.json').write_text(json.dumps(res, ensure_ascii=False, indent=2), 'utf-8')
    print(json.dumps({k: res[k] for k in ('ok', 'mode', 'steps', 'errors')}, ensure_ascii=False))
    return 0 if res['ok'] else 1


if __name__ == '__main__':
    with heavy_slot():
        sys.exit(main())
