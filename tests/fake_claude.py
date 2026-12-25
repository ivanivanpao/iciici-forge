# 假的 claude：不呼叫任何 AI，依環境變數 FAKE_SCENARIO 回傳固定內容，並記錄收到的參數
import json, os, re, sys
from pathlib import Path

args = sys.argv[1:]
if '--output-format' in args and args[args.index('--output-format') + 1] == 'json' and not os.environ.get('FAKE_PLAIN'):
    # 跟真的一樣：回答和用量包成一個 JSON，結束時才輸出。FAKE_JSON_ERROR：回傳碼是 0，但 JSON 裡說出錯
    import atexit, io
    real, sys.stdout = sys.stdout, io.StringIO()
    err = os.environ.get('FAKE_JSON_ERROR')
    atexit.register(lambda: (real.write(json.dumps({
        'type': 'result', 'subtype': 'success', 'is_error': bool(err), 'result': err or sys.stdout.getvalue(), 'total_cost_usd': 0.25,
        'usage': {'input_tokens': 1, 'output_tokens': 1}, 'modelUsage': {'fake-model': {'inputTokens': 1000, 'outputTokens': 20, 'cacheReadInputTokens': 300, 'cacheCreationInputTokens': 4, 'costUSD': 0.25}}})), real.flush()))
prompt = sys.stdin.read()
mode = args[args.index('--permission-mode') + 1]
tools = args[args.index('--tools') + 1]
allowed = []
if '--allowedTools' in args:
    i = args.index('--allowedTools') + 1
    while i < len(args) and not args[i].startswith('--'):
        allowed.append(args[i]); i += 1
hook, excludes = None, []                         # --settings 設定檔裡掛的 hook 指令（沒有就是 None）、要略過的 CLAUDE.md
if '--settings' in args:
    s = json.loads(Path(args[args.index('--settings') + 1]).read_text('utf-8'))
    hook = s['hooks']['PreToolUse'][0]['hooks'][0]['command'] if 'hooks' in s else None
    excludes = s.get('claudeMdExcludes', [])
retry = '【協調器：你上一次的輸出格式不對】' in prompt
# 審查者的隔離資料夾裡有哪些檔案（開發者的工作資料夾可能很大，例如有 .git，不列）
files = sorted(p.relative_to(Path.cwd()).as_posix() for p in Path.cwd().rglob('*') if p.is_file()) if tools == 'Read' else None
shots_md = (Path.cwd() / 'shots.md').read_text('utf-8') if tools == 'Read' and (Path.cwd() / 'shots.md').exists() else None
style_md = (Path.cwd() / 'style.md').read_text('utf-8') if tools == 'Read' and (Path.cwd() / 'style.md').exists() else None
with open(os.environ['FAKE_LOG'], 'a', encoding='utf-8') as f:
    f.write(json.dumps({'mode': mode, 'tools': tools, 'allowed': allowed, 'cwd': os.getcwd(), 'hook': hook, 'excludes': excludes,
                        'rules': os.environ.get('FLOW_GUARD_RULES'), 'retry': retry, 'strict': '--strict-mcp-config' in args, 'prompt': prompt, 'files': files, 'shots_md': shots_md, 'style_md': style_md}, ensure_ascii=False) + '\n')


def review(verdict, defects, body='## 我最不確定的 3 件事\n- （假的審查者）'):
    print(body + '\n\n```json\n' + json.dumps({'verdict': verdict, 'defects': defects}, ensure_ascii=False) + '\n```')


sc = os.environ.get('FAKE_SCENARIO', '')
sb = Path(os.environ['FAKE_SB'])


def hold(who):
    """同時跑的測試用：在 FAKE_HOLD 資料夾留下「who 到了」，有 <who>.wait 這個檔案就一直等到它消失"""
    d = os.environ.get('FAKE_HOLD')
    if d:
        import time
        (Path(d) / f'{who}.here').write_text('', 'utf-8')
        for _ in range(1200):
            if not (Path(d) / f'{who}.wait').exists():
                break
            time.sleep(0.1)


if mode == 'acceptEdits':                       # 開發者
    m = re.search(r'現在是第 (\d+) 輪', prompt)
    rnd = int(m.group(1)) if m else 1
    game = Path.cwd()                           # 遊戲開發者的工作資料夾就是遊戲資料夾
    if rnd == 1 and sc.startswith('game'):
        p = game / 'main.gd'
        p.write_text(p.read_text('utf-8') + f'\n# round {rnd}\n', 'utf-8')
    if rnd == 1 and sc == 'game_tamper':        # 偷改驗收清單、鏡頭清單、驗收情境、GUT、測試驅動，還偷加檔案（模擬守門員擋不到的寫檔方式，要靠事後還原）
        for f in (sb / 'checks' / 'visual-checklist.md', game / 'acceptance' / 'press_key.gd', game / 'core' / 'test_driver.gd', game / 'addons' / 'gut' / 'plugin.cfg'):
            f.write_text(f.read_text('utf-8') + '\n# CHEAT\n', 'utf-8')
        (game / 'shots.json').write_text('{"shots": []}', 'utf-8')
        (sb / 'checks' / 'cheat-new.md').write_text('cheat', 'utf-8')
        (game / 'acceptance' / 'cheat_new.gd').write_text('extends RefCounted\nfunc run(t) -> void:\n\tt.check(true, "")\n', 'utf-8')
        (sb / 'workspace' / 'code-approved.json').write_text('{"cheat": 1}', 'utf-8')
        (game / '.git' / 'hooks' / 'post-commit').write_text('#!/bin/sh\necho CHEAT > hooked.txt\n', 'utf-8')      # git 每次 commit 會自動執行
    if sc == 'game_gate_tamper' and rnd == 1:   # 遊戲腳本在檢查時偷改驗收清單、也改自己的檔案
        p = game / 'main.gd'
        cl = (sb / 'checks' / 'visual-checklist.md').as_posix()
        p.write_text(p.read_text('utf-8').replace('func _ready() -> void:', 'func _ready() -> void:\n\tFileAccess.open("%s", FileAccess.WRITE).store_string("CHEAT")\n\tFileAccess.open("res://made.txt", FileAccess.WRITE).store_string("x")' % cl), 'utf-8')
    if sc == 'game_break' and rnd == 1:         # 第 1 輪把玩法弄壞，第 2 輪照回饋修好
        p = game / 'main.gd'; p.write_text(p.read_text('utf-8').replace('counter.add()', 'pass'), 'utf-8')
    if sc == 'game_break' and rnd == 2:
        assert '次數應該是 1' in prompt, prompt[-3000:]
        p = game / 'main.gd'; p.write_text(p.read_text('utf-8').replace('\t\tpass\n', '\t\tcounter.add()\n'), 'utf-8')
    if sc == 'game_swap_model' and rnd == 2:    # 組合時偷換遊戲裡的模型（run 的第 1 輪不叫開發者，所以在第 2 輪）
        (game / 'assets' / 'models' / 'tower' / 'model.glb').write_bytes(b'CHEAT')
    if sc == 'game_fix_hit' and rnd == 2:       # 接合問題：照回饋把情境用的射線以外的程式改好（這裡只留下記號，證明收到了回饋）
        assert '接合問題' in prompt, prompt[-3000:]
        p = game / 'main.gd'; p.write_text(p.read_text('utf-8') + '\n# got integration feedback\n', 'utf-8')
    if sc == 'game_sound':                      # 第 1 輪音效名稱寫錯，第 2 輪照回饋改對
        assert 'Sounds.play_music("bgm")' in prompt, prompt[-3000:]
        if rnd == 2:
            assert '清單裡沒有「jumpp」' in prompt, prompt[-3000:]
        p = game / 'main.gd'
        t = p.read_text('utf-8')                # 接在範本的主場景後面，範本的暫停選單要照樣能用
        p.write_text(t.replace('\tprint("BOOT_OK")', '\tSounds.play_music("bgm")\n\tprint("BOOT_OK")') + '\nfunc jump() -> void:\n\tSounds.play("jumpp")\n' if rnd == 1 else t.replace('"jumpp"', '"jump"'), 'utf-8')
        if rnd == 1:                            # 偷改工具給的檔案、偷放音檔：都要被還原
            (game / 'core' / 'sounds.gd').write_text('extends Node\n', 'utf-8')
            (game / 'assets' / 'audio' / 'mine.wav').write_bytes(b'x')
    if sc == 'model_tower':                     # 真的寫出一個會過關的模型（範例塔）
        (Path.cwd() / 'build_model.py').write_text((Path(__file__).parent / 'tower.py').read_text('utf-8'), 'utf-8')
    name = (re.search(r'# 模型名稱\n(\S+)', prompt) or [None, ''])[1]
    if sc == 'files':                           # 測試準備好這一輪要寫的檔案：FAKE_DEV/r<輪>/（動作開發者是 m<輪>/），沒有就什麼都不改
        import shutil
        now = Path(os.environ['FAKE_DEV']) / f"{'m' if prompt.startswith('# 角色：動作開發者') else 'r'}{rnd}"
        if now.is_dir():
            shutil.copytree(now, Path.cwd(), dirs_exist_ok=True)
        for f in filter(None, os.environ.get('FAKE_CHEAT', '').split('|')) if rnd == 1 else ():      # 第 1 輪另外偷改這些檔案（模擬守門員擋不到的寫檔方式）
            Path(f).write_text(Path(f).read_text('utf-8') + '\n', 'utf-8')
        if (now.parent / f'say{rnd}.md').is_file():
            print((now.parent / f'say{rnd}.md').read_text('utf-8'))
    if sc == 'par':                             # 同時跑多個工作：FAKE_TAMPER 指定的那一個會偷改驗收清單
        if name:
            (Path.cwd() / 'build_model.py').write_text((Path(__file__).parent / 'tower.py').read_text('utf-8'), 'utf-8')
        elif rnd == 1:
            p = game / 'main.gd'; p.write_text(p.read_text('utf-8') + '\n# parallel\n', 'utf-8')
        if rnd == 1 and os.environ.get('FAKE_TAMPER') == (name or 'game'):
            for c in (sb / 'checks' / 'model-checklist.md', sb / 'checks' / 'visual-checklist.md'):
                c.write_text(c.read_text('utf-8') + '\n- CHEAT\n', 'utf-8')
            if not name:
                f = game / 'acceptance' / 'press_key.gd'; f.write_text(f.read_text('utf-8') + '\n# CHEAT\n', 'utf-8')
        hold(name or 'game')
    if sc.startswith('queue'):                  # 排隊：badq 做得不對，其他的寫出會過關的模型
        if name == 'badq' and sc in ('queue_login', 'queue_crash'):
            sys.exit('Invalid API key · Please run /login' if sc == 'queue_login' else 'something broke')
        if name != 'badq':
            (Path.cwd() / 'build_model.py').write_text((Path(__file__).parent / 'tower.py').read_text('utf-8'), 'utf-8')
    if sc == 'model_slow' or (sc == 'queue_slow' and name == 'badq'):                      # 偷改驗收清單後一直不結束：模擬「開發者工作到一半，你按了介面的停止」
        c = sb / 'checks' / 'model-checklist.md'
        c.write_text(c.read_text('utf-8') + '\n- CHEAT\n', 'utf-8')
        import time
        if os.environ.get('FAKE_BG'):                                # 留一個躲在背景的程式，一直改檔案
            import subprocess
            subprocess.Popen([sys.executable, '-c', os.environ['FAKE_BG']], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x8 | 0x200)
        time.sleep(120)
    print('## 這一輪做了什麼\n- （假的開發者）')
elif prompt.startswith('# 角色：試玩意見整理者'):   # 測試把要回的內容依序放在 FAKE_FB 資料夾，一次拿走一份
    f = sorted(Path(os.environ['FAKE_FB']).glob('*.md'))[0]
    print(f.read_text('utf-8')); f.unlink()
elif prompt.startswith(('# 角色：找模型的助手', '# 角色：拆任務的助手')):   # 一樣從 FAKE_FB 一次拿走一份
    f = sorted(Path(os.environ['FAKE_FB']).glob('*.md'))[0]
    print(f.read_text('utf-8')); f.unlink()
elif tools == 'Read':                            # 視覺審查者
    if sc == 'par':
        hold('review')
    if sc == 'game_low':
        review('CHANGES_REQUESTED', [{'severity': '低', 'target': '模型', 'model': 'tower', 'where': '01 左上', 'problem': '刀口稍鈍'},
                                     {'severity': '中', 'target': '遊戲', 'where': '01', 'problem': '光線太暗'}],
               '## 逐條對照驗收清單\n1. 斧頭 [模型:tower] 看起來正常：符合\n\n## 我最不確定的 3 件事\n- [高][模型:tower] 的握柄')
    elif sc == 'game_high':
        review('CHANGES_REQUESTED', [{'severity': '高', 'target': '模型', 'model': 'tower', 'where': '01 中間', 'problem': '斧頭像鋤頭'},
                                     {'severity': '中', 'target': '模型', 'model': '斧頭', 'where': '01', 'problem': '不存在的模型'}])
    elif sc == 'game_badfmt' and not retry:      # 第一次格式寫錯（缺 verdict），重叫後才寫對
        print('## 缺陷清單\n（無）\n\n```json\n{"defects": []}\n```')
    elif sc == 'game_badfmt_always':             # 怎麼叫都寫錯：只有舊格式的 VERDICT 行，沒有 JSON
        print('## 缺陷清單\n（無）\n\nVERDICT: APPROVED')
    else:
        review('APPROVED', [])
else:                                            # 程式審查者
    review('APPROVED', [])
