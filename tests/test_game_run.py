"""組合（指令 run，關卡 2，用已發布的真模型）的流程測試，需要 GODOT、BLENDER、GUT_DIR。會跳出 Godot 視窗截圖，不要最小化"""
from common import *

O = load_orch()
add_model('tower', (TOWER / 'spec.json').read_text('utf-8'), (TOWER / 'build_model.py').read_text('utf-8'), '# 塔')
set_cfg(uses_models=['tower'])
make_game(GAME)
rc, out = orch('model', 'tower', '--rounds', '1', scenario='model_tower'); assert rc == 0, out
rc, out = orch('release', 'tower'); assert rc == 0, out
rc, out = orch('code', '--rounds', '1', scenario='game_ok')
code_st, _ = last_run('code-'); assert code_st['state'] == 'approved', out
g('merge', code_st['branch'])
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
clear_calls()
rc, out = orch('run', scenario='ok')
check('S3 模型沒有發布 → 不開始，沒叫 AI', rc == 3 and 'tower' in out and not fake_calls(), out[-500:])
finish()
