#!/usr/bin/env python3
"""音效檢查：一個音檔能不能放進遊戲。只檢查得出「有沒有壞」，好不好聽要你自己聽。

  python sound_gate.py --file <音檔> --kind sfx --out <輸出資料夾>        # kind：sfx 短音效、music 音樂

用 Godot 匯入到暫存的小專案，再把匯入後的聲音量一遍。檢查：讀得出來、不是無聲、沒有破音、開頭沒有長空白、長度合理。
輸出 <out>/sound-result.json：{ok, errors, length, peak_db, clipped, lead}；通過回傳 0。
"""
import argparse, json, math, re, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from language import T
from godot_common import NOTES, drop_temp, heavy_slot, own_temp, run_godot

EXTS = ('.wav', '.ogg', '.mp3')
MAX_BYTES = 30 * 1024 * 1024
LENGTH = {'sfx': (0.02, 15), 'music': (2, 900)}         # 秒
LEAD = {'sfx': 0.1, 'music': 2.0}                       # 開頭最多空白幾秒：短音效有空白，按下去會覺得慢半拍
SILENT_DB, MAX_CLIPPED = -45, 0.0005                    # 最大音量低於這個當成無聲；破音的取樣最多佔多少
# WAV 預設會壓縮，音量可能變大而破音；指定不壓縮，遊戲裡播的就跟原檔一樣。Godot 匯入時會補上其他欄位
WAV_IMPORT = '[remap]\n\nimporter="wav"\ntype="AudioStreamWAV"\n\n[params]\n\ncompress/mode=0\n'


def judge(m, kind):
    """照量到的數字判斷，回傳錯誤清單"""
    lo, hi = LENGTH[kind]; errors = []
    db = 20 * math.log10(m['peak']) if m['peak'] > 0 else -120.0
    if not lo <= m['length'] <= hi:
        errors.append(T('長度 {length:.2f} 秒，{x}要在 {lo} 到 {hi} 秒之間', length=m['length'], x=T('短音效') if kind == 'sfx' else T('音樂'), lo=lo, hi=hi))
    if db < SILENT_DB:
        errors.append(T('幾乎沒有聲音（最大音量 {db:.0f} dB）', db=db))
    elif m['lead'] > LEAD[kind]:
        errors.append(T('開頭有 {lead:.2f} 秒沒有聲音，最多 {lead2} 秒。請剪掉', lead=m['lead'], lead2=LEAD[kind]))
    if m['clipped'] > MAX_CLIPPED:
        errors.append(T('破音：有 {x:.1f}% 的聲音頂到最大音量。請把原檔調小聲再輸出', x=m['clipped'] * 100))
    return errors, round(db, 1)


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--file', required=True); ap.add_argument('--kind', choices=LENGTH, required=True); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    src, out = Path(a.file).resolve(), Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    res = {'ok': False, 'errors': [], 'length': None, 'peak_db': None}
    if src.suffix.lower() not in EXTS:
        res['errors'] = [T('格式只收 {exts}', exts=T('、').join(EXTS))]
    elif src.stat().st_size > MAX_BYTES:
        res['errors'] = [T('檔案太大（{x:.0f} MB，最多 {x2:.0f} MB）。音樂請改用 .ogg', x=src.stat().st_size / 1000000.0, x2=MAX_BYTES / 1024 / 1024)]
    else:
        tmp = own_temp('flow-gate-')
        try:
            name = 'sound' + src.suffix.lower()
            (tmp / 'project.godot').write_text('config_version=5\n\n[application]\nconfig/name="Sound Check"\n', 'utf-8')
            shutil.copyfile(src, tmp / name)
            shutil.copyfile(Path(__file__).parent / 'sound_probe.gd', tmp / 'sound_probe.gd')
            if name.endswith('.wav'):
                (tmp / (name + '.import')).write_text(WAV_IMPORT, 'utf-8')
            r = run_godot(tmp, ['--import'], out / 'sound-import.log', timeout=300)
            if r['ok']:
                r = run_godot(tmp, ['-s', 'res://sound_probe.gd', '--', name], out / 'sound-probe.log', r'(?m)^PROBE ', timeout=300)
            if r['ok']:
                m = json.loads(re.search(r'^PROBE (.*)', r['log'], re.M)[1])
                res['errors'], res['peak_db'] = judge(m, a.kind)
                res.update({k: round(m[k], 4) for k in ('length', 'clipped', 'lead')})
            else:
                res['errors'] = [T('Godot 讀不出這個音檔，可能壞掉了，或副檔名跟內容不符：') + T('；').join(r['errors'])[:800]]
        finally:
            drop_temp(tmp)
    res['ok'] = not res['errors']; res['notes'] = NOTES
    (out / 'sound-result.json').write_text(json.dumps(res, ensure_ascii=False, indent=2), 'utf-8')
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res['ok'] else 1


if __name__ == '__main__':
    with heavy_slot():
        sys.exit(main())
