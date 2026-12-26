#!/usr/bin/env python3
"""關卡 1B（程式檢查）和關卡 2（整體檢查）共用同一套檢查，只差用方塊還是真模型。

  python game_gate.py --game <遊戲資料夾> --out <輸出資料夾> --models placeholder   # 關卡 1B
  python game_gate.py --game <遊戲資料夾> --out <輸出資料夾> --models real          # 關卡 2

--extra <清單.json>：先跑這些自訂檢查（例如架構檢查）。AI 自己檢查時用；協調器正式檢查時是另外跑的。
順序由便宜到貴，前一步沒過就不跑後面（自訂檢查、音效用法沒過還是會繼續，一次看到所有問題）：匯入 → 開機 → 全部腳本可編譯 → 單元測試 → 情境測試 → 截圖。
截圖那一步會真的開視窗，但開在看不見的桌面上（見 aside.py）。輸出 <out>/gate-result.json 和截圖；全部通過回傳 0，沒過回傳 1。
"""
import argparse, json, os, re, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from language import T
from godot_common import NOTES, as_new_player, heavy_slot, playground, run_godot, run_tree, stand_ins

SHOT_NAME_RE = re.compile(r'^[\w-]+$')          # 截圖名稱會當檔名：文字、數字、底線、連字號


def load_shots(game, spec):
    """讀鏡頭清單，回傳 (截圖清單, 錯誤清單)"""
    try:
        shots = json.loads(spec.read_text('utf-8-sig'))['shots']
        bad = [T('第 {i} 筆的 {k} 沒寫或格式不對', i=i, k=k) for i, s in enumerate(shots, 1) for k in ('name', 'scenario', *(['language'] if 'language' in s else []))
               if not (isinstance(s.get(k), str) and SHOT_NAME_RE.match(s[k]))]
    except OSError:
        return [], [T('找不到鏡頭清單 {name}', name=spec.name)]
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        return [], [T('鏡頭清單 {name} 格式不對，要是 {{"shots": [{{"name": …, "scenario": …, "describe": …}}]}}：{name2}: {e}', name=spec.name, name2=type(e).__name__, e=e)]
    names = [s.get('name') for s in shots]
    if len(set(names)) != len(names):
        bad.append(T('截圖名稱重複'))
    return shots, bad or ([] if shots else [T('沒有任何截圖，視覺審查者沒有東西可以看')])


SOUND_CALL_RE = re.compile(r'\bSounds\s*\.\s*(play|play_at|play_music|stop|count)\s*\(\s*')
SOUND_BYPASS_RE = re.compile(r'\bAudioStream\w*|assets[/\\]+audio|\.(?:wav|ogg|mp3)\b|/root/Sounds')


def sound_problems(game):
    """程式用音效的方式對不對：名稱都在清單上、清單上的都有用到、沒有繞過 Sounds 自己播。只看文字，不執行"""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'templates' / 'checks'))
    from arch_check import strip_gd
    names, used, bad = set(json.loads((game / 'assets' / 'audio' / 'sounds.json').read_text('utf-8'))), set(), []
    for f in sorted(game.rglob('*')):
        r = f.relative_to(game).as_posix()
        if r.startswith(('addons/', '.godot/', '.git/', 'build/', 'assets/audio/')) or r in ('core/sounds.gd', 'core/test_driver.gd'):
            continue
        if f.suffix.lower() in ('.wav', '.ogg', '.mp3'):
            bad.append(T('{r}：音檔不能自己放進遊戲，要先加進音效清單並發布', r=r))
        if f.suffix not in ('.gd', '.tscn', '.tres'):
            continue
        text = f.read_text('utf-8', errors='replace')
        text = strip_gd(text) if f.suffix == '.gd' else text
        at = lambda i: f"{r}:{text.count(chr(10), 0, i) + 1}"
        for m in SOUND_BYPASS_RE.finditer(text):
            bad.append(T('{start} 出現 {m}：聲音只能用 Sounds.play("名稱")、Sounds.play_at("名稱", 位置)、Sounds.play_music("名稱")', start=at(m.start()), m=m[0]))
        if f.suffix != '.gd':
            continue
        for m in re.finditer(r'(?<![\w.])Sounds\b(?!\s*\.\s*\w)', strip_gd(text, strings=True)):
            bad.append(T('{start} 不能把 Sounds 存進變數或傳出去，請直接寫 Sounds.play("名稱")', start=at(m.start())))
        for m in SOUND_CALL_RE.finditer(text):
            n = re.compile(r'(["\'])(\w+)\1\s*[,)]').match(text, m.end())
            if not n:
                bad.append(T('{start} Sounds.{m}( 後面要直接寫音效名稱的字串，不能用變數或算出來的', start=at(m.start()), m=m[1]))
            elif n[2] not in names:
                bad.append(T('{start} 音效清單裡沒有「{n}」。清單上有：{names}', start=at(m.start()), n=n[2], names=T('、').join(sorted(names)) or T('（空的）')))
            elif m[1] in ('play', 'play_at', 'play_music') and not r.startswith(('test/', 'acceptance/')):
                used.add(n[2])
    return bad + [T('音效清單上的「{n}」沒有用到', n=n) for n in sorted(names - used)]


def part_bad(b):
    """約定檢查的一項問題寫成說明"""
    return {'scene': lambda x: T('沒有場景 {x}', x=x), 'method': lambda n: T('少了方法 {n}', n=n), 'signal': lambda n: T('少了訊號 {n}', n=n),
            'args': lambda n, a, b: T('{n} 的參數要 {a} 個，現在是 {b} 個', n=n, a=a, b=b), 'signal_args': lambda n, a, b: T('{n} 的參數要 {a} 個，現在是 {b} 個', n=n, a=a, b=b),
            'arg_types': lambda n, a, b: T('{n} 的參數型別要是（{a}），現在是（{b}）', n=n, a=a, b=b), 'signal_types': lambda n, a, b: T('{n} 的參數型別要是（{a}），現在是（{b}）', n=n, a=a, b=b),
            'returns': lambda n, a, b: T('{n} 要回傳 {a}，現在是 {b}', n=n, a=a, b=b)}[b[0]](*b[1:])


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding='utf-8')          # 輸出有中文；Windows 終端機預設不是 UTF-8
    ap = argparse.ArgumentParser()
    ap.add_argument('--game', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--models', choices=('placeholder', 'real'), required=True)
    ap.add_argument('--shots-spec', help=T('鏡頭清單的位置，預設是遊戲資料夾的 shots.json'))
    ap.add_argument('--viewport', default='1280x720')
    ap.add_argument('--no-shots', action='store_true')
    ap.add_argument('--extra', help=T('自訂檢查的清單檔（JSON，一串指令），在遊戲資料夾裡執行'))
    ap.add_argument('--sounds', action='store_true', help=T('這個遊戲有音效功能：多檢查程式怎麼用音效'))
    ap.add_argument('--try-shots', default='', help=T('這幾個情境跑完也拍一張（做的是有試玩場的部分時用），用逗號分開'))
    a = ap.parse_args()
    game, out = Path(a.game).resolve(), Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / 'gate-result.json').unlink(missing_ok=True)
    mode = f'--models={a.models}'
    res = {'ok': False, 'mode': a.models, 'steps': [], 'errors': [], 'shots': []}

    def step(name, r):
        res['steps'].append({'name': name, 'ok': r['ok']})
        res['errors'] += [T('{name}：{e}', name=name, e=e) for e in r['errors']]
        return r['ok']

    def scenario(name, extra=(), window=False, label=None, language=None, where=None):
        player = as_new_player(game) | ({'language': language} if language else {})
        r = run_godot(game, (['--resolution', a.viewport] if window else []) + (playground(game, name) if where is None else playground(game, where)) + ['--', mode, f'--scenario={name}', *(stand_ins(game, name) if where is None else []), *extra],
                      out / f'{label or name}.log', r'RESULT checks=[1-9]\d* failures=0\b', window=window, **player)
        r['errors'] += [l for l in r['log'].splitlines() if l.startswith('FAIL: ')]
        r['ok'] = not r['errors']
        return r

    def unit():
        tests = list((game / 'test' / 'unit').rglob('test_*.gd'))
        if not tests:
            return {'ok': False, 'errors': [T('test/unit/ 裡沒有任何測試')]}
        r = run_godot(game, ['-d', '-s', 'addons/gut/gut_cmdln.gd', '-gdir=res://test/unit', '-ginclude_subdirs', '-gexit'],
                      out / 'unit.log', r'All tests passed', **as_new_player(game))
        script = test = ''
        for line in r['log'].split('Run Summary')[0].splitlines():         # 說出是哪個檔案的哪個測試沒過，AI 才知道要修哪裡
            if m := re.match(r'(res://\S+\.gd)\s*$|\* (\w+)', line):
                script, test = (m[1], '') if m[1] else (script, m[2])
            elif m := re.match(r'\s*\[Failed\]:\s*(.+)', line):
                r['errors'].append(f"{script.removeprefix('res://')} {test}：{m[1].strip()}"[:400])
        m = re.search(r'^Scripts\s+(\d+)', r['log'], re.M)       # GUT 載入失敗的測試檔會被跳過，要核對實際跑了幾個檔
        if not m or int(m.group(1)) < len(tests):
            r['errors'].append(T('有 {count} 個測試檔，實際只跑了 {x} 個', count=len(tests), x=m.group(1) if m else 0))
            r['ok'] = False
        return r

    def extra(cmd):
        try:
            r = run_tree(cmd, 600, cwd=game, shell=True, text=True, encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONIOENCODING='utf-8', FORGE_GATES=str(Path(__file__).resolve().parent)))
            return {'ok': r.returncode == 0, 'errors': [] if r.returncode == 0 else [(r.stdout + r.stderr).strip()[-2500:] or T('回傳碼 {returncode}', returncode=r.returncode)]}
        except subprocess.TimeoutExpired:
            return {'ok': False, 'errors': [T('逾時（600 秒）')]}

    for cmd in json.loads(Path(a.extra).read_text('utf-8')) if a.extra else []:
        step(T('自訂檢查'), extra(cmd))
    if a.sounds:
        try:
            bad = sound_problems(game)
        except (OSError, ValueError) as e:
            bad = [T('讀不到 assets/audio/sounds.json：{e}', e=e)]
        step(T('音效用法'), {'ok': not bad, 'errors': bad})
    parts = json.loads((game / 'core' / 'parts.json').read_text('utf-8')) if (game / 'core' / 'parts.json').is_file() else {}
    part_tests = {f"part_{k.replace('.', '_')}": k for k in parts}
    names = sorted({p.stem for d in ('acceptance', 'test/scenarios') for p in (game / d).glob('*.gd')} - set(part_tests))

    def look():
        """約定：真的和替身都要有寫好的方法和訊號"""
        want = [{'part': k, 'who': who, 'scene': scene, 'methods': x['methods'], 'signals': x['signals']} for k, x in parts.items()
                for who, scene in [*([('', x['scene'])] if x['due'] else []), *((u, f"playgrounds/{u}/stand_ins/{k.replace('.', '_')}.tscn") for u in x['stand_ins'])]]
        if not want:
            return {'ok': True, 'errors': []}
        job, probe = out / 'parts-want.json', game / 'core' / '_parts_probe.gd'
        job.write_text(json.dumps(want, ensure_ascii=False), 'utf-8')
        probe.write_bytes((Path(__file__).parent / 'parts_probe.gd').read_bytes())
        try:
            r = run_godot(game, ['-s', 'res://core/_parts_probe.gd', '--', str(job)], out / 'parts.log', r'(?m)^PROBE ', **as_new_player(game))
        finally:
            probe.unlink(missing_ok=True); probe.with_name(probe.name + '.uid').unlink(missing_ok=True)
        m = re.search(r'(?m)^PROBE (.+)$', r['log'])
        for x in json.loads(m[1]) if m else []:
            who = T('「{part}」在 {u} 的替身', part=x['part'], u=x['who']) if x['who'] else T('「{part}」真的那一份', part=x['part'])
            r['errors'] += [T('{who}：', who=who) + part_bad(b) for b in x['bad']]
        r['ok'] = not r['errors']
        return r
    ok = step(T('匯入'), run_godot(game, ['--import'], out / 'import.log', timeout=600)) \
        and step(T('開機'), run_godot(game, ['--quit-after', '120', '--', mode], out / 'boot.log', r'BOOT_OK', **as_new_player(game))) \
        and step(T('全部腳本可編譯'), scenario('__compile_all__')) \
        and step(T('單元測試'), unit())
    if ok and not names:
        ok = step(T('情境測試'), {'ok': False, 'errors': [T('沒有任何情境（acceptance/ 或 test/scenarios/）')]})
    if ok:
        runs = [(T('情境 {n}', n=n), lambda n=n: scenario(n)) for n in names]
        if parts:
            ok = step(T('約定的方法和訊號'), look())
        for name, k in part_tests.items() if ok else ():       # 同一個小測試，真的和每一個替身都跑：替身跟真的行為不一樣，組合時才會壞
            if parts[k]['due']:
                runs.append((T('約定 {k}（真的）', k=k), lambda name=name, k=k: scenario(name, where=k.split('.')[0], label=name)))
            runs += [(T('約定 {k}（{u} 的替身）', k=k, u=u), lambda name=name, u=u: scenario(name, [f'--stand-ins={u}'], where=u, label=f'{name}-{u}')) for u in parts[k]['stand_ins']]
        ok = all([step(n, run()) for n, run in runs]) and ok
    if ok and not a.no_shots:
        shots, bad = load_shots(game, Path(a.shots_spec).resolve() if a.shots_spec else game / 'shots.json')
        if bad:
            step(T('截圖'), {'ok': False, 'errors': bad}); shots = []
        have = {s['name'] for s in shots}
        shots += [{'name': f'try-{n}', 'scenario': n, 'describe': f'試玩場 playgrounds/{n.split("_")[0]}/，情境 {n} 跑完的畫面。這個部分還沒接進遊戲，只看它自己'} for n in filter(None, a.try_shots.split(',')) if f'try-{n}' not in have]
        for s in shots:
            png = out / (s['name'] + '.png')
            png.unlink(missing_ok=True)
            r = scenario(s['scenario'], [f'--shot={png}'], window=True, label='shot-' + s['name'], language=s.get('language'))
            if r['ok'] and not png.exists():
                r = {'ok': False, 'errors': [T('沒有產生截圖')]}
            if step(T('截圖 {name}', name=s['name']), r):
                res['shots'].append({'name': s['name'], 'file': png.name, 'describe': s.get('describe', '')})
    res['ok'] = not res['errors']
    res['notes'] = NOTES
    (out / 'gate-result.json').write_text(json.dumps(res, ensure_ascii=False, indent=2), 'utf-8')
    print(json.dumps({k: res[k] for k in ('ok', 'mode', 'steps', 'errors')}, ensure_ascii=False))
    return 0 if res['ok'] else 1


if __name__ == '__main__':
    with heavy_slot():
        sys.exit(main())
