#!/usr/bin/env python3
"""關卡 1B（程式檢查）和關卡 2（整體檢查）共用同一套檢查，只差用方塊還是真模型。

  python game_gate.py --game <遊戲資料夾> --out <輸出資料夾> --models placeholder   # 關卡 1B
  python game_gate.py --game <遊戲資料夾> --out <輸出資料夾> --models real          # 關卡 2

順序由便宜到貴，前一步沒過就不跑後面：匯入 → 開機＋全部腳本可編譯 → 單元測試 → 情境測試 → 截圖。
"""
import argparse, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from godot_common import run_godot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--game', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--models', choices=('placeholder', 'real'), required=True)
    ap.add_argument('--no-shots', action='store_true')
    a = ap.parse_args()
    game, out = Path(a.game).resolve(), Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / 'gate-result.json').unlink(missing_ok=True)
    mode = f'--models={a.models}'
    res = {'ok': False, 'mode': a.models, 'steps': [], 'errors': [], 'shots': [], 'violations': [], 'warnings': [], 'perf': None}

    def step(name, r):
        res['steps'].append({'name': name, 'ok': r['ok']})
        res['errors'] += [f'{name}：{e}' for e in r['errors']]
        return r['ok']

    def scenario(name, extra=(), window=False, label=None):
        r = run_godot(game, (['--resolution', '1280x720'] if window else []) + ['--', mode, f'--scenario={name}', *extra],
                      out / f'{label or name}.log', r'RESULT checks=[1-9]\d* failures=0\b', window=window)
        r['errors'] += [l for l in r['log'].splitlines() if l.startswith('FAIL: ')]
        r['ok'] = not r['errors']
        return r

    def unit():
        tests = list((game / 'test' / 'unit').glob('test_*.gd'))
        if not tests:
            return {'ok': False, 'errors': ['test/unit/ 裡沒有任何測試']}
        r = run_godot(game, ['-d', '-s', 'addons/gut/gut_cmdln.gd', '-gdir=res://test/unit', '-ginclude_subdirs', '-gexit'],
                      out / 'unit.log', r'All tests passed')
        m = re.search(r'^Scripts\s+(\d+)', r['log'], re.M)       # GUT 載入失敗的測試檔會被跳過，要核對實際跑了幾個檔
        if not m or int(m.group(1)) < len(tests):
            r['errors'].append(f"有 {len(tests)} 個測試檔，實際只跑了 {m.group(1) if m else 0} 個")
            r['ok'] = False
        return r

    names = sorted(p.stem for d in ('acceptance', 'test/scenarios') for p in (game / d).glob('*.gd'))
    ok = step('匯入', run_godot(game, ['--import'], out / 'import.log', timeout=600)) \
        and step('開機', run_godot(game, ['--quit-after', '120', '--', mode], out / 'boot.log', r'BOOT_OK')) \
        and step('全部腳本可編譯', scenario('__compile_all__')) \
        and step('單元測試', unit())
    if ok and not names:
        ok = step('情境測試', {'ok': False, 'errors': ['沒有任何情境（acceptance/ 或 test/scenarios/）']})
    if ok:
        ok = all([step(f'情境 {n}', scenario(n)) for n in names])
    if ok and not a.no_shots:
        for s in json.loads((game / 'shots.json').read_text('utf-8')).get('shots', []):
            png = out / (s['name'] + '.png')
            png.unlink(missing_ok=True)
            r = scenario(s['scenario'], [f'--shot={png}'], window=True, label='shot-' + s['name'])
            if r['ok'] and not png.exists():
                r = {'ok': False, 'errors': ['沒有產生截圖']}
            if step(f"截圖 {s['name']}", r):
                res['shots'].append({'name': s['name'], 'file': png.name, 'describe': s.get('describe', '')})
    res['ok'] = not res['errors']
    (out / 'gate-result.json').write_text(json.dumps(res, ensure_ascii=False, indent=2), 'utf-8')
    print(json.dumps({k: res[k] for k in ('ok', 'mode', 'steps', 'errors')}, ensure_ascii=False))
    return 0 if res['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
