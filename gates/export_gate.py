#!/usr/bin/env python3
"""匯出遊戲成 Windows 執行檔，並真的開一次，確認開得起來。

  python export_gate.py --game <遊戲資料夾> --out <輸出資料夾> --name <名稱>          # 輸出 <名稱>.exe，需要先下載 Godot 的匯出範本
  python export_gate.py --game <遊戲資料夾> --out <輸出資料夾> --name <名稱> --pack   # 只包遊戲內容 <名稱>.zip，用編輯器版開（測試用，不需要範本）

輸出 <out>/export-result.json；全部通過回傳 0。開執行檔那一步會真的開視窗，但開在看不見的桌面上（見 aside.py），幾秒後自動關閉。
"""
import argparse, json, re, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from language import T
from godot_common import NOTES, ERROR_RE, NO_CONSOLE, as_new_player, heavy_slot, run_godot, run_tree

PRESET = 'Windows Desktop'
MUST_EXCLUDE = ('test/*', 'acceptance/*', 'addons/gut/*')          # 測試用的檔案不放進正式版


def preset_errors(game):
    """檢查 export_presets.cfg：要有名為 Windows Desktop 的設定，而且排除測試用的檔案"""
    try:
        text = (game / 'export_presets.cfg').read_text('utf-8')
    except OSError:
        return [T('遊戲資料夾沒有 export_presets.cfg（可以從 templates/game/ 複製）')]
    for sec in re.split(r'(?m)^\[preset\.\d+\]\s*$', text)[1:]:
        if re.search(rf'(?m)^name="{PRESET}"', sec):
            m = re.search(r'(?m)^exclude_filter="([^"]*)"', sec)
            have = {x.strip() for x in (m[1] if m else '').split(',')}
            miss = [x for x in MUST_EXCLUDE if x not in have]
            return [T('export_presets.cfg 的 exclude_filter 少了：{miss}。測試用的檔案不能放進正式版', miss=T('、').join(miss))] if miss else []
    return [T('export_presets.cfg 裡沒有名稱是 {preset} 的匯出設定', preset=PRESET)]


def run_exe(exe, log, more=(), env=None):
    """開一次匯出的執行檔。正式版沒有主控台可以讀，所以用 --log-file 把訊息寫進檔案"""
    log.unlink(missing_ok=True)
    errors = []
    try:
        r = run_tree([str(exe), '--audio-driver', 'Dummy', '--log-file', str(log), '--quit-after', '120', *more], 120, aside=True, cwd=exe.parent, env=env, **NO_CONSOLE)
        if r.returncode:
            errors.append(T('回傳碼 {returncode}', returncode=r.returncode))
    except subprocess.TimeoutExpired:
        errors.append(T('逾時（120 秒），已強制結束'))
    text = log.read_text('utf-8', 'replace') if log.exists() else ''
    errors += dict.fromkeys(m.group(0).strip()[:400] for m in ERROR_RE.finditer(text))
    if 'BOOT_OK' not in text:
        errors.append(T('log 裡找不到 BOOT_OK（遊戲沒有正常啟動）'))
    return {'ok': not errors, 'errors': errors}


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--game', required=True); ap.add_argument('--out', required=True); ap.add_argument('--name', required=True)
    ap.add_argument('--pack', action='store_true')
    ap.add_argument('--sounds', action='store_true', help=T('這個遊戲有音效功能'))
    a = ap.parse_args()
    more = ['--', '--silent'] if a.sounds else []           # 開一次確認時不真的播聲音：Godot 關閉時聲音還在播，會印出錯誤訊息（見 core/sounds.gd）
    game, out = Path(a.game).resolve(), Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    target = out / (a.name + ('.zip' if a.pack else '.exe'))
    res = {'ok': False, 'steps': [], 'errors': [], 'file': target.name}

    def step(name, r):
        res['steps'].append({'name': name, 'ok': r['ok']})
        res['errors'] += [T('{name}：{e}', name=name, e=e) for e in r['errors']]
        return r['ok']

    def export():
        r = run_godot(game, ['--export-pack' if a.pack else '--export-release', PRESET, str(target)], out / 'export.log', timeout=900)
        if re.search(r'export template', r['log'], re.I) and not target.exists():
            r['errors'].insert(0, T('找不到 Godot 的匯出範本。請開啟 Godot，在「編輯器 > 管理匯出範本」下載跟你的 Godot 同版本的範本，再試一次'))
        elif r['ok'] and not target.exists():
            r['errors'].append(T('Godot 沒有回報錯誤，但也沒有產生檔案'))
        r['ok'] = not r['errors']
        return r

    bad = preset_errors(game)
    if step(T('匯出設定'), {'ok': not bad, 'errors': bad}) \
            and step(T('匯入'), run_godot(game, ['--import'], out / 'import.log', timeout=600)) \
            and step(T('匯出'), export()):
        player = as_new_player(game)
        step(T('開一次匯出的遊戲'), run_godot(out, ['--main-pack', str(target), '--quit-after', '120', *more], out / 'run.log', r'BOOT_OK', **player) if a.pack else run_exe(target, out / 'run.log', more, player.get('env')))
    res['ok'] = not res['errors']
    res['notes'] = NOTES
    (out / 'export-result.json').write_text(json.dumps(res, ensure_ascii=False, indent=2), 'utf-8')
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res['ok'] else 1


if __name__ == '__main__':
    with heavy_slot():
        sys.exit(main())
