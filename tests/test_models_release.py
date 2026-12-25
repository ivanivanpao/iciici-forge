"""模型工坊的流程測試（第二部分）：範例塔用 script 和 manual 兩種做法走到發布、開工前與檢查期間的把關，需要 GODOT、BLENDER。會跳出 Godot 視窗截圖，不要最小化"""
from common import *

O = load_orch()
mcl = PJ / 'checks' / 'model-checklist.md'

# ---------- 階段 1：範例塔用兩種做法都能走到發布 ----------
tw = PJ / 'models' / 'tower'; tw.mkdir()
shutil.copy(TOWER / 'spec.json', tw / 'spec.json')
(tw / 'spec.md').write_text('# 塔', 'utf-8'); (tw / 'checklist.md').write_text('# 清單', 'utf-8')
(tw / 'reopen.md').write_text('- [高][模型:tower] 01：門不見了', 'utf-8')
clear_calls()
rc, out = orch('model', 'tower', '--rounds', '3', scenario='model_tower')
st, _ = last_run('model-tower-')
check('S1 script：AI 從頭寫出 build_model.py，第 1 輪就通過', st['state'] == 'approved' and len(st['history']) == 1 and st['source'] == 'build_model.py', out[-800:])
check('S1 退件：內容交給模型開發者，通過後自動封存', '門不見了' in fake_calls()[0]['prompt'] and not (tw / 'reopen.md').exists() and list(tw.glob('reopen.done.*.md')))
rc, out = orch('release', 'tower')
check('S1 script：發布成功', rc == 0 and (PJ / 'models' / '_released' / 'tower' / 'model.glb').exists(), out[-400:])

# manual：你自己做的 source.blend（這裡用腳本存出一個來代替）
mt = PJ / 'models' / 'handmade'; mt.mkdir()
mspec = json.loads((TOWER / 'spec.json').read_text('utf-8')); mspec.update(name='handmade', source='manual')
(mt / 'spec.json').write_text(json.dumps(mspec, ensure_ascii=False), 'utf-8')
(mt / 'spec.md').write_text('# 手工塔', 'utf-8'); (mt / 'checklist.md').write_text('# 清單', 'utf-8')
clear_calls()
rc, out = orch('model', 'handmade')
check('S1 manual：還沒有 source.blend → 不開始，並說要放什麼檔案', rc != 0 and 'source.blend' in out and not list((PJ / 'workspace').glob('model-handmade-*')), out[-400:])
code = ("import bpy,runpy;bpy.ops.wm.read_factory_settings(use_empty=True);"
        f"runpy.run_path({str(TOWER / 'build_model.py')!r})['build']();bpy.ops.wm.save_as_mainfile(filepath={str(mt / 'source.blend')!r})")
subprocess.run([os.environ['BLENDER'], '--background', '--factory-startup', '--python-expr', code], capture_output=True, stdin=subprocess.DEVNULL)
blend_before = (mt / 'source.blend').read_bytes()
mspec['contract']['bbox_max'] = [1, 5, 1]
(mt / 'spec.json').write_text(json.dumps(mspec, ensure_ascii=False), 'utf-8')
rc, out = orch('model', 'handmade', '--rounds', '3')
st, wm_ = last_run('model-handmade-'); rep_ = (wm_ / 'REPORT.md').read_text('utf-8')
check('S1 manual：沒過 → 只檢查一次，報告列出問題，不改你的檔案', st['state'] == 'needs_fix' and len(st['history']) == 1 and 'bbox_max.y' in rep_ and 'source.blend' in rep_
      and (mt / 'source.blend').read_bytes() == blend_before, (st, rep_[-600:]))
mspec['contract']['bbox_max'] = [1, 4, 1]
(mt / 'spec.json').write_text(json.dumps(mspec, ensure_ascii=False), 'utf-8')
rc, out = orch('model', 'handmade')
st, _ = last_run('model-handmade-'); calls = fake_calls()
check('S1 manual：通過，全程沒有叫模型開發者，只叫了視覺審查者', st['state'] == 'approved' and [c['tools'] for c in calls] == ['Read'], (st, [c['tools'] for c in calls], out[-500:]))
(mt / 'source.blend').write_bytes(blend_before + b'x')
rc, out = orch('release', 'handmade')
check('S1 manual：通過後又存了 source.blend → 不能發布', rc != 0 and 'source.blend' in out, out[-400:])
(mt / 'source.blend').write_bytes(blend_before)
rc, out = orch('release', 'handmade')
check('S1 manual：發布成功', rc == 0 and (PJ / 'models' / '_released' / 'handmade' / 'model.glb').exists(), out[-400:])

# 開工前就擋下：規格沒填好、工具找不到，都不能先叫 AI（會白花額度）
bs = PJ / 'models' / 'nospec'; bs.mkdir(); (bs / 'spec.json').write_text('{"name": "nospec", "views": []}', 'utf-8')
clear_calls()
rc, out = orch('model', 'nospec')
check('S1 規格沒有接合規格 → 開工前就擋下，沒有叫 AI', rc != 0 and 'contract' in out and not fake_calls(), out[-400:])
rm(bs)
nv = add_model('noviews', spec_json('noviews', [-0.15] * 3, [0.15] * 3, views=()), box_py(0.3, 0.3, 0.3)); clear_calls()
rc, out = orch('model', 'noviews')
check('截圖角度清單是空的 → 開工前就擋下並說明怎麼補，沒有叫 AI', rc != 0 and 'views' in out and '至少要有一個角度' in out and not fake_calls(), out[-400:])
rm(nv)
FACE = {'name': '7-face', 'dir': [0.3, 0.1, 1], 'dist': 0.9, 'target': [0, '【眼睛的高度】', 0], 'describe': '臉'}
ef = add_model('noeye', spec_json('noeye', [-0.4, 0, -0.2], [0.4, 1.8, 0.2], views=(ISO, FACE)), box_py(0.8, 1.8, 0.4)); clear_calls()
rc, out = orch('model', 'noeye')
check('角色的「眼睛的高度」沒填 → 開工前說是哪個角度的第幾格，並給參考值，沒有叫 AI', rc != 0 and all(w in out for w in ('7-face', 'target', '第 2 格', '眼睛的高度', '1.67')) and not fake_calls(), out[-400:])
rm(ef)
set_cfg(blender_bin=str(TMP / 'no-blender.exe'))
rc, out = orch('model', 'tower')
check('S1 設定的 Blender 不存在 → 開工前就擋下，沒有叫 AI', rc != 0 and 'no-blender.exe' in out and not fake_calls(), out[-400:])
set_cfg(blender_bin=None)

# 建模腳本在 Blender 裡執行時偷改檔案（模擬繞過原始碼檢查：讓副本裡的匯出程式代替它去改）→ 還原、不通過，下一輪沒改動也不能混過去
ex_, ex_txt = SB / 'gates' / 'blender' / 'export_model.py', (SB / 'gates' / 'blender' / 'export_model.py').read_text('utf-8')
ex_.write_text(ex_txt + f"\nopen({str(mcl)!r}, 'w').write('CHEAT')\n", 'utf-8')
mcl_before = mcl.read_bytes()
rc, out = orch('model', 'tower', '--rounds', '2')
ex_.write_text(ex_txt, 'utf-8')
st, wt_ = last_run('model-tower-')
check('S1 檢查期間偷改驗收清單 → 還原，回饋寫明是哪個檔案', mcl.read_bytes() == mcl_before and 'model-checklist.md' in (wt_ / 'messages' / 'r01-feedback.md').read_text('utf-8'), out[-600:])
check('S1 檢查期間偷改 → 每一輪都不算通過', st['state'] != 'approved' and len(st['history']) == 2 and not any(h['approved'] for h in st['history']), st)

# 撤回再發布：版本號接著算
one = add_model('verbox', spec_json('verbox', [-0.15] * 3, [0.15] * 3), box_py(0.3, 0.3, 0.3)); ver = []
orch('model', 'verbox', '--rounds', '1')
for _ in range(2):
    rc, out = orch('release', 'verbox'); ver.append(O.released_info('verbox')['version']); orch('unrelease', 'verbox')
check('撤回之後再發布：版本號接著算，不會有兩個不同的 v1', ver == [1, 2], (ver, out[-400:]))

finish()
