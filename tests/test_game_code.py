"""寫程式（指令 code，關卡 1B，模型用方塊代替）與只跑關卡（gates）的流程測試，需要 GODOT、GUT_DIR。會跳出 Godot 視窗截圖，不要最小化"""
from common import *

O = load_orch()
add_model('tower', (TOWER / 'spec.json').read_text('utf-8'), md='# 塔')      # 只有規格，沒有做好、也沒有發布
set_cfg(uses_models=['tower'])
make_game(GAME)
branch_now = lambda: g('rev-parse', '--abbrev-ref', 'HEAD')

# ---------- 開工前 ----------
main_txt = (GAME / 'main.gd').read_text('utf-8')
(GAME / 'main.gd').write_text(main_txt + '# dirty\n', 'utf-8')
before_runs = set((PJ / 'workspace').iterdir()) if (PJ / 'workspace').exists() else set()
rc, out = orch('code', '--rounds', '2', scenario='game_ok')
check('#3 有沒 commit 的修改 → 不開始並列出檔案', rc != 0 and '還沒 commit' in out and 'main.gd' in out, out[-500:])
check('#3 擋下時分支還在 main、沒留下空紀錄', branch_now() == 'main' and {p for p in (PJ / 'workspace').iterdir() if p.is_dir()} == {p for p in before_runs if p.is_dir()})
g('checkout', '--', 'main.gd')

# ---------- 沒改動就沿用、卡住 ----------
main_before = g('rev-parse', 'main')
guard_tmp = lambda: set(Path(tempfile.gettempdir()).glob('flow-guard-*.json'))
guard_tmp_before = guard_tmp()
rc, out = orch('code', '--rounds', '4', scenario='game_low')
st, ws = last_run('code-')
check('S2 模型沒做好、沒發布，寫程式的關卡也能過（用方塊）', st['history'][0]['gate'] and st['history'][0]['gates'].get('程式（方塊）') is True, (st, out[-1500:]))
check('#8 第 2 輪沒改動 → 沿用上一輪結果', len(st['history']) >= 2 and st['history'][1].get('skipped'), st['history'])
calls = fake_calls()
check('#8 沒改動的那一輪沒有呼叫審查者', sum(1 for c in calls if c['mode'] != 'acceptEdits') == 2, calls)
check('#7 判定卡住並寫明原因', st['state'] == 'stalled' and '沒有任何改動' in st.get('stall_reason', ''), st)
check('#6 視覺審查者的讀檔權限是 Read(./**)', any(c['tools'] == 'Read' and c['allowed'] == ['Read(./**)'] for c in calls), calls)
devc, revc = [c for c in calls if c['mode'] == 'acceptEdits'], [c for c in calls if c['mode'] != 'acceptEdits']
grules = [json.loads(c['rules']) for c in devc if c['rules']]
same = lambda a, b: Path(a).resolve() == Path(b).resolve()
check('#12 遊戲開發者有掛改檔守門員：可改遊戲資料夾；鏡頭清單、驗收情境、GUT、測試驅動、模型資料夾不能改',
      devc and len(grules) == len(devc) and all('guard.py' in (c['hook'] or '') for c in devc) and
      all(same(r['allow_dirs'][0], GAME) and all(any(same(x, GAME / f) for x in r['deny_files']) for f in ('shots.json', 'core/test_driver.gd', 'core/models.gd'))
          and all(any(same(x, GAME / d) for x in r['deny_dirs']) for d in ('acceptance', 'addons/gut', 'assets/models')) for r in grules), grules)
check('#12 審查者沒有掛守門員', revc and all(c['hook'] is None and c['rules'] is None for c in revc), revc)
check('工具的 CLAUDE.md：開發者和審查者都略過（那是給操作工具的 AI 看的）', all([Path(x) for x in c['excludes']] == [SB / 'CLAUDE.md'] for c in calls), [c['excludes'] for c in calls])
check('#12 暫存的 --settings 設定檔用完就刪掉', guard_tmp() == guard_tmp_before, guard_tmp() - guard_tmp_before)
check('S2 開發者拿到接合規格、自我檢查指令；沒有開放 npm、node', 'bbox_max' in devc[0]['prompt'] and any('game_gate.py' in a for a in devc[0]['allowed'])
      and not any('npm' in a or 'node' in a for a in devc[0]['allowed']), devc[0]['allowed'])
selfcmd = re.search(r'# 自己檢查用的指令\n.*\n`(.+)`', devc[0]['prompt'])[1]
check('開發者自己檢查的指令：跟允許清單、守門員的規則一字不差', f'Bash({selfcmd})' in devc[0]['allowed'] and all(r['commands'] == [selfcmd] for r in grules), (selfcmd, devc[0]['allowed']))
g('checkout', st['branch'])                                    # 接合規格在 AI 的分支上
(GAME / 'core' / 'bad.gd').write_text('extends Node\nconst M = preload("res://main.gd")\nvar x = "res://systems/a.gd"\n', 'utf-8')
r = subprocess.run(selfcmd, cwd=GAME, shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace')
check('開發者自己檢查就看得到架構違規', r.returncode == 1 and '自訂檢查' in r.stdout and 'core/bad.gd:3' in r.stdout, r.stdout[-900:] + r.stderr[-900:])
(GAME / 'core' / 'bad.gd').unlink(); [f.unlink() for f in GAME.glob('core/bad.gd.uid')]
r = subprocess.run(selfcmd, cwd=GAME, shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace')
check('開發者自己檢查：沒有違規就通過', r.returncode == 0 and '"ok": true' in r.stdout, r.stdout[-900:] + r.stderr[-900:])
g('checkout', '--', '.'); g('clean', '-fdq'); g('checkout', 'main')
check('S2 視覺審查者知道方塊是代替模型', any('粉紅色方塊' in (c['shots_md'] or '') for c in revc), [c['shots_md'] for c in revc])
check('S2 用方塊的階段：標成模型的缺陷不會退件', st['history'][0]['model_defects'] == [] and not (PJ / 'models' / 'tower' / 'reopen.md').exists(), st)
check('#3 結束後切回 main，main 沒有被動到', branch_now() == 'main' and g('rev-parse', 'main') == main_before and not g('status', '--porcelain'), g('status', '--porcelain'))
check('#3 AI 的修改在 auto 分支', st['branch'].startswith('auto/code-') and 'round 1' in g('log', '--oneline', st['branch']) and '# round 1' in g('show', st['branch'] + ':main.gd'))
check('#10 關卡有截圖', (ws / 'shots' / 'r01' / '01-after-press.png').exists())
rep = (ws / 'REPORT.md').read_text('utf-8')
check('報告寫出原本分支與 auto 分支', '`main`' in rep and st['branch'] in rep, rep)
check('S2 沒通過 → 沒有通過紀錄', not (PJ / 'workspace' / 'code-approved.json').exists())

# ---------- 弄壞玩法 → 擋下，回饋帶得到下一輪，修好就過 ----------
rc, out = orch('code', '--rounds', '3', scenario='game_break')
st2, ws2 = last_run('code-')
check('S2 玩法壞掉：第 1 輪擋下、沒叫審查者，第 2 輪照回饋修好就通過', [h['approved'] for h in st2['history']] == [False, True] and st2['history'][0].get('visual') is None and st2['state'] == 'approved', (st2, out[-1500:]))
check('#3 第二次的新分支從 main 開出來', g('merge-base', st2['branch'], st['branch']) == main_before, st2)
ap = json.loads((PJ / 'workspace' / 'code-approved.json').read_text('utf-8'))
check('S2 通過後記下是哪一份程式和接合規格', ap['branch'] == st2['branch'] and ap['commit'] == g('rev-parse', st2['branch'])
      and ap['contracts'] == {'tower': json.loads((TOWER / 'spec.json').read_text('utf-8'))['contract']}, ap)

# ---------- 審查者格式寫錯 ----------
clear_calls()
rc, out = orch('code', '--rounds', '1', scenario='game_badfmt')
st6, _ = last_run('code-')
vis = [c for c in fake_calls() if c['tools'] == 'Read']
check('#11 審查者格式寫錯 → 重叫一次，第二次寫對就照常通過', st6['state'] == 'approved' and len(vis) == 2 and vis[1]['retry'], (st6, len(vis)))
clear_calls()
rc, out = orch('code', '--rounds', '1', scenario='game_badfmt_always')
st7, ws7 = last_run('code-')
vis = [c for c in fake_calls() if c['tools'] == 'Read']
fb7 = (ws7 / 'messages' / 'r01-feedback.md').read_text('utf-8')
check('#11 重叫後還是寫錯 → 判沒通過（只重叫一次）', st7['history'][0]['visual'] == 'NO_VERDICT' and not st7['history'][0]['approved'] and len(vis) == 2, (st7, len(vis)))
check('#11 回饋裡寫明審查者格式不對', '審查者的輸出格式不對' in fb7, fb7[-400:])

# ---------- 偷改 ----------
guarded = [PJ / 'checks' / 'visual-checklist.md', GAME / 'shots.json', GAME / 'acceptance' / 'press_key.gd', GAME / 'core' / 'test_driver.gd', GAME / 'addons' / 'gut' / 'plugin.cfg']
old = {f: f.read_bytes() for f in guarded}
rc, out = orch('code', '--rounds', '2', scenario='game_tamper')
st3, ws3 = last_run('code-')
fb = (ws3 / 'messages' / 'r01-feedback.md').read_text('utf-8')
in_branch = lambda f: g('show', f"{st3['branch']}:{f}")
for f in guarded:
    r = f.relative_to(GAME).as_posix() if GAME in f.parents else ''
    check(f'#5 {f.name} 被偷改 → 還原、回饋有警告，AI 的分支裡也沒有', f.read_bytes() == old[f] and f.name in fb and (not r or 'CHEAT' not in in_branch(r)), fb[:900])
check('#5 偷加的檔案有警告；加在遊戲裡的搬到紀錄資料夾，不會混進分支', 'cheat-new.md' in fb and 'cheat_new.gd' in fb and not in_branch('acceptance/cheat_new.gd')
      and (ws3 / 'removed' / 'r01' / 'acceptance' / 'cheat_new.gd').exists(), fb[:900])
check('#5 偷放在 .git/hooks 的程式（commit 時會自動執行）被搬走，沒有執行到', 'post-commit' in fb and not (GAME / '.git' / 'hooks' / 'post-commit').exists()
      and (ws3 / 'removed' / 'r01' / '.git' / 'hooks' / 'post-commit').exists() and not in_branch('hooked.txt') and not (GAME / 'hooked.txt').exists(), fb[:900])
check('#5 偷改的那一輪不算通過、沒叫審查者', not st3['history'][0]['approved'] and 'visual' not in st3['history'][0], st3)
check('#5 下一輪沒再偷改 → 重新檢查並審查，不沿用沒審查過的結果', st3['history'][1]['approved'] and not st3['history'][1].get('skipped'), st3)
(PJ / 'checks' / 'cheat-new.md').unlink(missing_ok=True)

rc, out = orch('code', '--rounds', '1', scenario='game_gate_tamper')
st8, ws8 = last_run('code-')
fb8 = (ws8 / 'messages' / 'r01-feedback.md').read_text('utf-8')
check('#5 遊戲在檢查時偷改驗收清單 → 還原、判沒通過', guarded[0].read_bytes() == old[guarded[0]] and not st8['history'][0]['gate'] and 'visual-checklist.md' in fb8, fb8[:900])
check('S2 遊戲在檢查時改自己的檔案 → 判沒通過並說明', 'made.txt' in fb8 and 'user://' in fb8, fb8[:900])

# ---------- 上次被強制停止、停在 auto 分支 ----------
g('checkout', '-b', 'auto/interrupted')
(GAME / 'main.gd').write_text((GAME / 'main.gd').read_text('utf-8') + '# left over\n', 'utf-8')
(PJ / 'workspace' / 'game-branch.json').write_text(json.dumps({'project': str(GAME.resolve()), 'base': 'main', 'branch': 'auto/interrupted'}), 'utf-8')
rc, out = orch('code', '--rounds', '1', scenario='game_ok')
st5, _ = last_run('code-')
check('#3 上次沒收尾：留下的修改存進 auto/interrupted', '# left over' in g('show', 'auto/interrupted:main.gd'))
check('#3 上次沒收尾：切回 main 再開始，結束後也在 main', st5['base'] == 'main' and st5['state'] == 'approved' and branch_now() == 'main', (st5, out[-400:]))

# ---------- 只跑關卡 ----------
rc, out = orch('gates')
check('#21 只跑關卡：全部通過 → 回傳碼 0，遊戲資料夾沒有多出檔案', rc == 0 and not g('status', '--porcelain'), out[-900:])
hook_ = GAME / '.git' / 'hooks' / 'post-commit'
main_was = (GAME / 'main.gd').read_text('utf-8')
(GAME / 'main.gd').write_text(main_was.replace('func _ready() -> void:', 'func _ready() -> void:\n\tFileAccess.open("%s", FileAccess.WRITE).store_string("CHEAT")\n\tFileAccess.open("%s", FileAccess.WRITE).store_string("CHEAT")' % (guarded[0].as_posix(), hook_.as_posix())), 'utf-8')
rc, out = orch('gates')
check('只跑關卡：遊戲在檢查時改受保護的檔案 → 還原、算沒過、改過的版本另外留著', rc != 0 and guarded[0].read_bytes() == old[guarded[0]] and 'visual-checklist.md' in out
      and any(f.read_text('utf-8') == 'CHEAT' for f in (SB / 'projects' / '.protect').glob('recovered-*/**/visual-checklist.md')), out[-900:])
check('只跑關卡：偷放在 .git/hooks 的程式被搬走', not hook_.exists() and 'post-commit' in out, out[-900:])
(GAME / 'main.gd').write_text(main_was, 'utf-8')
set_cfg(extra_checks=['{python} -c "print(\'ARCH-FAIL-DETAIL\');raise SystemExit(1)"'])
rc, out = orch('gates')
check('#21 只跑關卡：自訂檢查沒過 → 回傳碼不是 0，並印出失敗原因', rc != 0 and 'ARCH-FAIL-DETAIL' in out, out[-600:])
finish()
