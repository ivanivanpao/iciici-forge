#!/usr/bin/env python3
"""試跑驗收情境的草稿：玩家的意見整理成條件之後、寫進驗收標準之前，先看它在現在這一版過不過。

  python try_gate.py --game <遊戲的暫時副本> --names jump_height,enemy_speed --models placeholder --out <輸出資料夾>

每個情境跑兩次，結果寫進 <out>/try-result.json：{情境名稱: {state, measured, errors}}。state：
  fails    沒過，而且程式本身沒有錯：抓得到玩家說的問題
  passes   現在就會過：沒抓到問題
  unstable 兩次結果不一樣
  broken   跑不起來（編譯失敗、執行錯誤、逾時、沒有印出量到的數字）
這裡只回報，不判定過關；正式過關一律由 game_gate.py 判定。
"""
import argparse, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from language import T
from godot_common import as_new_player, heavy_slot, playground, run_godot, stand_ins

RESULT_RE = re.compile(r'^RESULT checks=(\d+) failures=(\d+)', re.M)


def once(game, name, mode, log):
    """跑一次。回傳 (結果, 量到的數字, 沒過的說明或錯誤)"""
    r = run_godot(game, [*playground(game, name), '--', f'--models={mode}', f'--scenario={name}', *stand_ins(game, name)], log, timeout=60, **as_new_player(game))
    lines = r['log'].splitlines()
    measured = [l[3:].strip() for l in lines if l.startswith('量到：')]
    fails = [l[6:] for l in lines if l.startswith('FAIL: ')]
    m = RESULT_RE.search(r['log'])
    errors = [e for e in r['errors'] if not (e == T('回傳碼 {rc}', rc=1) and m)]           # 情境沒過時，測試驅動本來就回傳 1
    if errors or not m or m[1] == '0':
        return 'broken', measured, errors + fails or [T('情境沒有做任何檢查')]
    if not measured:
        return 'broken', [], [T('沒有印出「量到：」開頭的實際數字')]
    return ('passes' if m[2] == '0' else 'fails'), measured, fails


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--game', required=True); ap.add_argument('--out', required=True); ap.add_argument('--names', required=True)
    ap.add_argument('--models', choices=('placeholder', 'real'), required=True)
    a = ap.parse_args()
    game, out = Path(a.game).resolve(), Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    f = out / 'try-result.json'
    f.unlink(missing_ok=True)
    run_godot(game, ['--import'], out / 'import.log', timeout=600)             # 匯入有錯的話，下面每個情境都會看到
    res = {}
    for name in a.names.split(','):
        first = once(game, name, a.models, out / f'{name}-1.log')
        second = once(game, name, a.models, out / f'{name}-2.log') if first[0] != 'broken' else first
        state = first[0] if first[0] == second[0] else 'broken' if second[0] == 'broken' else 'unstable'
        res[name] = {'state': state, 'measured': first[1] if first[1] == second[1] else first[1] + second[1], 'errors': (second if state == 'broken' else first)[2][:10]}
    f.write_text(json.dumps(res, ensure_ascii=False, indent=2), 'utf-8')
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    with heavy_slot():
        sys.exit(main())
