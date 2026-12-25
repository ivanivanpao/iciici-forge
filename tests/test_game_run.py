"""組合（指令 run，關卡 2，用已發布的真模型）的流程測試，需要 GODOT、BLENDER、GUT_DIR。會跳出 Godot 視窗截圖，不要最小化"""
from common import *

O = load_orch()
add_model('tower', (TOWER / 'spec.json').read_text('utf-8'), (TOWER / 'build_model.py').read_text('utf-8'), '# 塔')
set_cfg(uses_models=['tower'])
make_game(GAME)
td = PJ / 'models' / 'tower'
rc, out = orch('model', 'tower', '--rounds', '1', scenario='model_tower'); assert rc == 0, out


def refused(label, *words, args=()):
    """組合要被擋下：沒叫 AI、說得出原因、沒動到分支、沒留下空紀錄"""
    clear_calls()
    before = {p.name for p in (PJ / 'workspace').iterdir() if p.is_dir()}
    rc, out = orch('run', *args, scenario='ok')
    check('S3 不能組合：' + label, rc == 3 and all(w in out for w in words) and not fake_calls() and g('rev-parse', '--abbrev-ref', 'HEAD') == 'main'
          and {p.name for p in (PJ / 'workspace').iterdir() if p.is_dir()} == before, out[-700:])


refused('模型沒有發布', 'tower', '尚未發布')
rc, out = orch('release', 'tower'); assert rc == 0, out
refused('程式還沒通過檢查', '還沒通過程式檢查', 'code')
rc, out = orch('code', '--rounds', '1', '--dry-run')
assert last_run('code-')[0]['state'] == 'approved', out
g('merge', last_run('code-')[0]['branch'])
refused('程式只有乾跑通過', '乾跑的通過不算')
rc, out = orch('run', '--rounds', '1', '--dry-run')
check('S3 乾跑：用乾跑的通過紀錄可以一路跑到底，測得到流程', last_run('')[0]['state'] == 'approved' and not (PJ / 'workspace' / 'game-approved.json').exists()
      and not (PJ / 'workspace' / 'code-approved.json').exists(), out[-900:])
rc, out = orch('code', '--rounds', '1', scenario='game_ok')
code_st, _ = last_run('code-'); assert code_st['state'] == 'approved', out
refused('通過的程式還沒合併 → 告訴你先合併哪個分支', '合併', code_st['branch'])
g('merge', code_st['branch'])
(GAME / 'counter.gd').write_text((GAME / 'counter.gd').read_text('utf-8') + '# edited\n', 'utf-8'); commit_all('我改的')
refused('通過之後程式又改過', '又改過')
g('revert', '--no-edit', 'HEAD')
spec_txt = (td / 'spec.json').read_text('utf-8')
(td / 'spec.json').write_text(spec_txt.replace('"bbox_max": [1, 4, 1]', '"bbox_max": [1, 5, 1]'), 'utf-8')
refused('接合規格在發布之後改過', 'tower', '接合規格')
(td / 'spec.json').write_text(spec_txt, 'utf-8')
rel_glb = PJ / 'models' / '_released' / 'tower' / 'model.glb'; glb_bytes = rel_glb.read_bytes(); rel_glb.write_bytes(glb_bytes + b'x')
refused('發布區的模型檔被換掉', 'tower', '被改動過')
rel_glb.write_bytes(glb_bytes)
rc, out = orch('status')
check('S3 status 說得出程式過了、整體還沒', '程式檢查： 通過' in out and '還沒通過組合檢查' in out, out)
main_now = g('rev-parse', 'main')

# ---------- 兩邊都過了：第 1 輪直接檢查，不叫遊戲 AI ----------
clear_calls()
rc, out = orch('run', '--rounds', '3', scenario='ok')
st, ws = last_run('')
calls = fake_calls()
check('S3 兩邊各自過關 → 第 1 輪直接檢查就通過，沒有叫開發者', st['state'] == 'approved' and len(st['history']) == 1 and st['history'][0].get('check_only')
      and not any(c['mode'] == 'acceptEdits' for c in calls), (st, out[-1500:]))
check('S3 方塊和真模型兩種都檢查過', st['history'][0]['gates'].get('程式（方塊）') and st['history'][0]['gates'].get('整體（真模型）'), st)
check('S3 遊戲裡的模型就是發布的那一份', json.loads((PJ / 'workspace' / 'game-approved.json').read_text('utf-8'))['models'] == {'tower': O.released_info('tower')['sha256']})
check('S3 你的分支沒有被動到，也沒有多出模型檔', g('rev-parse', 'main') == main_now and not g('status', '--porcelain') and not (GAME / 'assets' / 'models' / 'tower').exists(), g('status', '--porcelain'))
check('S3 視覺審查看的是真模型，不提方塊', any('粉紅色方塊' not in c['shots_md'] for c in calls if c['shots_md']), calls)

# ---------- 缺陷分流 ----------
rc, out = orch('run', '--rounds', '4', scenario='game_low')
st, _ = last_run('')
check('#2 低嚴重度與其他段落的 [模型:…] 不會退件', st['state'] == 'stalled' and st['history'][0]['model_defects'] == [] and O.released_info('tower'), st)
rc, out = orch('run', '--rounds', '2', scenario='game_high')
st4, ws4 = last_run('')
check('#2 高嚴重度的 [模型:tower] → 退件並寫進 reopen.md，撤回發布', st4['state'] == 'blocked_on_model' and (PJ / 'models' / 'tower' / 'reopen.md').exists() and not O.released_info('tower'), st4)
check('#2 不存在的模型只提醒、不退件', st4['history'][0].get('unknown_model_tags') == ['斧頭'] and '斧頭' in (ws4 / 'REPORT.md').read_text('utf-8'), st4)
refused('模型被退件、撤回發布之後', 'tower', '尚未發布')

# ---------- 接合問題：碰撞的位置跟規格不同，方塊會過、真模型不會 ----------
py = (td / 'build_model.py').read_text('utf-8')
new_py = py.replace("box('Hit-convcolonly', (2, 2, 4), (0, 0, 2))", "box('Hit-convcolonly', (1, 1, 4), (0, 0, 2))"); assert new_py != py
(td / 'build_model.py').write_text(new_py, 'utf-8')
rc, out = orch('model', 'tower', '--rounds', '1', scenario='ok'); assert rc == 0, out
rc, out = orch('release', 'tower'); assert rc == 0, out
rc, out = orch('run', '--rounds', '2', scenario='game_fix_hit')
st, ws = last_run('')
h = st['history'][0]
check('S3 碰撞位置跟規格不同 → 方塊會過、真模型不會過，標成接合問題', h['gates'].get('程式（方塊）') is True and h['gates'].get('整體（真模型）') is False and h.get('integration') is True, st)
check('S3 接合問題寫進回饋和報告', '接合問題' in (ws / 'messages' / 'r01-feedback.md').read_text('utf-8') and '接合問題' in (ws / 'REPORT.md').read_text('utf-8'))
check('S3 第 2 輪才叫遊戲開發者，而且收到接合問題的回饋', 'got integration feedback' in g('show', st['branch'] + ':main.gd'), st)
rc, out = orch('run', '--rounds', '2', scenario='game_swap_model')
st, ws = last_run('')
check('S3 遊戲開發者偷換遊戲裡的模型 → 還原、那一輪不算過', not st['history'][1]['approved'] and 'model.glb' in (ws / 'messages' / 'r02-feedback.md').read_text('utf-8')
      and g('rev-parse', st['branch'] + '~1:assets/models/tower/model.glb') == g('rev-parse', st['branch'] + ':assets/models/tower/model.glb'), st)
O.CFG['uses_models'] = ['tower']
fake_game = TMP / 'vg'; O.sync_models(fake_game)
ok1 = O.verify_models(fake_game); (fake_game / 'assets' / 'models' / 'tower' / 'model.glb').write_bytes(b'x')
check('S3 遊戲裡的 .glb 跟發布的不一樣 → 模型檢查擋下', ok1 == [] and 'tower' in ''.join(O.verify_models(fake_game)))
finish()
