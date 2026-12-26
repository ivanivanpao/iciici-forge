"""模型工坊（指令 model、release、lab）的流程測試，需要 GODOT、BLENDER"""
from common import *

O = load_orch()
mcl = PJ / 'checks' / 'model-checklist.md'

add_model('axe', spec_json('axe', [-1, -1, -1], [1, 1, 1]))
# 測試模型：尺寸要求故意做不到，關卡一定不過
add_model('box', spec_json('box', [-3, -3, -3], [3, 3, 3], [{**ISO, 'describe': '方塊'}]), box_py(0.3, 0.3, 0.3))
# 有參考圖的測試模型：尺寸符合規格，關卡會過，才會叫到視覺審查者
(add_model('refcar', spec_json('refcar', [-0.15] * 3, [0.15] * 3, [{**ISO, 'describe': '車'}]), box_py(0.3, 0.3, 0.3), '# 車') / 'ref.png').write_bytes(png1x1())
# 實際比例的大模型（約 300×180 公尺的平板，像一條賽道）：地板要跟著放大
add_model('bigtrack', spec_json('bigtrack', [-150, -0.25, -90], [150, 0.25, 90], [{'name': '1-top', 'dir': [0, 1, 0], 'up': [0, 0, -1], 'dist': 'fit', 'describe': '賽道'}]),
          box_py(300, 0.5, 180, (0.05, 0.07, 0.1)), '# 賽道')

# ---------- 做模型 E2E（乾跑）----------
rc, out = orch('model', 'box', '--dry-run', '--rounds', '4')
mst, mrun = last_run('model-box-')
check('#8 做模型：第 2 輪沒改動 → 沿用結果', len(mst['history']) >= 2 and mst['history'][1].get('skipped'), mst)
check('#7 做模型：判定卡住並寫明原因', mst['state'] == 'stalled' and mst.get('stall_reason'), mst)
mres = json.loads((mrun / 'shots' / 'r01' / 'gate-result.json').read_text('utf-8'))
check('S1 做模型：尺寸不符規格 → 關卡不過，但仍有截圖可看', not mres['ok'] and any('接合規格' in c for c in mres['failed_checks']) and len(mres['shots']) == 1, mres)

# #18 上次被強制停止、來不及還原（模擬：拍了快照、開發者改了清單，程式就被結束）→ 下次開工先改回來，改之前的版本另存
mcl_before = mcl.read_bytes()
O.Protect(lambda: O.walk_files(O.ROOT))
mcl.write_text('CHEAT', 'utf-8')
rc, out = orch('model', 'axe', '--dry-run', '--rounds', '1')
kept = list((SB / 'projects' / '.protect').glob('recovered-*/projects/t/checks/model-checklist.md'))
check('#18 上次被強制停止：下次開工前把受保護的檔案改回來並說明', mcl.read_bytes() == mcl_before and '上次中途被停止' in out and 'model-checklist.md' in out, out[-600:])
check('#18 改回來之前的版本另存一份（萬一是你停止後自己改的）', kept and kept[0].read_text('utf-8') == 'CHEAT', kept)
check('#18 用完的快照會刪掉，快照本身不算受保護的檔案', not (SB / 'projects' / '.protect' / 'snapshot').exists()
      and not any('.protect' in str(p) for p in O.walk_files(O.ROOT)))

# 做模型（不乾跑，用假的 claude）：模型開發者的守門規則只准改這個模型的 build_model.py
clear_calls()
rc, out = orch('model', 'box', '--rounds', '1')
calls = fake_calls()
mr = json.loads(calls[0]['rules']) if calls and calls[0]['rules'] else {}
check('#12 模型開發者有掛改檔守門員，只准改 build_model.py',
      'guard.py' in (calls[0]['hook'] or '') and [Path(p).resolve() for p in mr.get('allow_files', [])] == [(PJ / 'models' / 'box' / 'build_model.py').resolve()]
      and not mr.get('allow_dirs'), calls)
check('工具的 CLAUDE.md：做模型的 AI 也略過', calls and all([Path(x) for x in c['excludes']] == [SB / 'CLAUDE.md'] for c in calls), [c['excludes'] for c in calls])
REF_SECTION = '# 參考圖\n這個資料夾裡有人類提供的參考圖：'     # 協調器插進開發者提示詞的段落開頭（角色說明裡也有「# 參考圖」字樣，不能只比對標題）
check('#13 沒有參考圖 → 開發者的提示詞沒有參考圖段落', calls and REF_SECTION not in calls[0]['prompt'], calls[0]['prompt'][-600:] if calls else calls)

# #19 最近一次是乾跑通過 → 不能發布
rc, out = orch('model', 'refcar', '--dry-run', '--rounds', '1')
rc, out = orch('release', 'refcar')
check('#19 最近一次是乾跑通過 → 不能發布', rc != 0 and 'dry-run' in out and not (PJ / 'models' / '_released' / 'refcar' / 'release.json').exists(), out[-400:])

# 做模型（有參考圖）：開發者被告知要看參考圖；參考圖放進審查者隔離資料夾的 ref/，跟截圖分開
clear_calls()
rc, out = orch('model', 'refcar', '--rounds', '1')
calls = fake_calls()
devc = [c for c in calls if c['mode'] == 'acceptEdits']
visc = [c for c in calls if c['tools'] == 'Read']
check('#13 有參考圖 → 開發者的提示詞列出 ref.png 並要它用 Read 看', devc and REF_SECTION + 'ref.png' in devc[0]['prompt'], out[-800:])
selfcmd = re.search(r'# 自己檢查用的指令\n.*\n`(.+)`', devc[0]['prompt']) if devc else None
check('#16 開發者的提示詞給了能直接執行的檢查指令（完整路徑）', selfcmd and (SB / 'gates' / 'model_gate.py').as_posix() in selfcmd[1], devc[0]['prompt'][-900:] if devc else '')
check('S1 開發者能執行的指令只有那一個，不能跑 node 或別的程式', selfcmd and [t for t in devc[0]['allowed'] if t.startswith('Bash')] == [f'Bash({selfcmd[1]})'], devc[0]['allowed'] if devc else '')
r = subprocess.run(selfcmd[1], cwd=PJ / 'models' / 'refcar', shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace') if selfcmd else None
check('S1 那個檢查指令照抄就跑得起來，輸出不在模型資料夾', r and r.returncode == 0 and '"ok": true' in r.stdout and not any(p.suffix == '.glb' for p in (PJ / 'models' / 'refcar').iterdir()), r and r.stdout + r.stderr)
rm(Path(tempfile.gettempdir()) / 'flow-gate-refcar')
check('#13 參考圖放進審查者隔離資料夾的 ref/，截圖照常在', visc and 'ref/ref.png' in visc[0]['files'] and '1-iso.png' in visc[0]['files'], visc[0]['files'] if visc else out[-800:])
check('#13 審查者的提示詞把參考圖和截圖分開列出', visc and '- ref/ref.png' in visc[0]['prompt'] and '參考圖' in visc[0]['prompt'], visc[0]['prompt'][-600:] if visc else '')
check('#13 開發者看過參考圖後，參考圖沒被動到', (PJ / 'models' / 'refcar' / 'ref.png').read_bytes() == png1x1())
rstats = json.loads((sorted((PJ / 'workspace').glob('model-refcar-*'))[-1] / 'shots' / 'r01' / 'gate-result.json').read_text('utf-8'))['stats']
check('#15 小模型：地板維持每格 1 公尺', rstats and rstats.get('grid_cell') == 1, rstats)
check('#15 審查者的 shots.md 開頭寫明地板每格幾公尺', visc and '地板方格每格 1 公尺' in (visc[0]['shots_md'] or ''), visc[0]['shots_md'] if visc else '')

# #19 發布：通過之後來源檔、規格、參考圖有改動就不能發布；沒改才發布，並留一份發布當時的 spec.md
rcd, rel_dir = PJ / 'models' / 'refcar', PJ / 'models' / '_released' / 'refcar'
sj_before, mj_before = (rcd / 'spec.json').read_bytes(), (rcd / 'build_model.py').read_bytes()
(rcd / 'spec.json').write_bytes(sj_before + b'\n')
rc, out = orch('release', 'refcar')
check('#19 通過後改了 spec.json → 不能發布，並說是哪個檔案', rc != 0 and 'spec.json' in out and not (rel_dir / 'release.json').exists(), out[-400:])
(rcd / 'spec.json').write_bytes(sj_before)
(rcd / 'ref-new.png').write_bytes(png1x1())
rc, out = orch('release', 'refcar')
check('#19 通過後新增參考圖 → 不能發布', rc != 0 and 'ref-new.png' in out and not (rel_dir / 'release.json').exists(), out[-400:])
(rcd / 'ref-new.png').unlink()
(rcd / 'build_model.py').write_bytes(mj_before + b'\n# x\n')
rc, out = orch('release', 'refcar')
check('#19 通過後改了 build_model.py → 不能發布', rc != 0 and 'build_model.py' in out and not (rel_dir / 'release.json').exists(), out[-400:])
(rcd / 'build_model.py').write_bytes(mj_before)
(rcd / 'checklist.md').write_text('# 清單\n- 新規則', 'utf-8')
rc, out = orch('release', 'refcar')
check('S1 通過後改了驗收清單 → 不能發布', rc != 0 and 'checklist.md' in out and not (rel_dir / 'release.json').exists(), out[-400:])
(rcd / 'checklist.md').write_text('# 清單', 'utf-8')
rglb = sorted((PJ / 'workspace').glob('model-refcar-*'))[-1] / 'shots' / 'r01' / 'model.glb'
glb_before = rglb.read_bytes(); rglb.write_bytes(glb_before + b'x')
rc, out = orch('release', 'refcar')
check('S1 審查過的 .glb 被換掉 → 不能發布', rc != 0 and 'model.glb' in out and not (rel_dir / 'release.json').exists(), out[-400:])
rglb.write_bytes(glb_before)
rc, out = orch('release', 'refcar')
check('#19 都沒改 → 發布成功，發布當時的 spec.md 也存一份', rc == 0 and (rel_dir / 'release.json').exists() and (rel_dir / 'spec.md').read_text('utf-8') == '# 車', out[-400:])
rinfo = json.loads((rel_dir / 'release.json').read_text('utf-8'))
check('S1 發布的就是審查過的那一份 .glb（沒有重新匯出），規格也存一份', (rel_dir / 'model.glb').read_bytes() == glb_before and rinfo['sha256'] == O.sha256(rglb)
      and (rel_dir / 'spec.json').read_bytes() == sj_before, rinfo)
rc, out = orch('status')
check('S1 狀態：剛發布、沒有任何警告', rc == 0 and 'v1' in out and '發布檔被改動' not in out and '工坊版本比發布版新' not in out, out)
(rcd / 'spec.md').write_text('# 車（發布後改過）', 'utf-8')
O.CFG['uses_models'] = ['refcar']; ctx = O.models_context('run'); O.CFG['uses_models'] = []
(rcd / 'spec.md').write_text('# 車', 'utf-8')
check('#19 遊戲開發者看到的是發布當時的規格，不是工坊裡之後改過的', '# 車' in ctx and '發布後改過' not in ctx, ctx[:300])

# #20 模型從網路載入素材：在工坊就判不通過（不然會帶著問題發布，到遊戲階段才卡住）
ed = PJ / 'models' / 'extimg'; ed.mkdir()
(ed / 'build_model.py').write_text("import urllib.request\nurllib.request.urlopen('https://example.invalid/wood.png')\n" + box_py(0.3, 0.3, 0.3), 'utf-8')
(ed / 'spec.md').write_text('# 木箱', 'utf-8')
(ed / 'spec.json').write_text(spec_json('extimg', [-0.15] * 3, [0.15] * 3, [{**ISO, 'describe': '木箱'}]), 'utf-8')
rc, out = orch('model', 'extimg', '--rounds', '1')
erun = sorted((PJ / 'workspace').glob('model-extimg-*'))[-1]
eres = json.loads((erun / 'shots' / 'r01' / 'gate-result.json').read_text('utf-8'))
efb = (erun / 'messages' / 'r01-feedback.md').read_text('utf-8')
check('#20 模型從網路載入素材 → 工坊的關卡判不通過', not eres['ok'] and any('urllib' in v for v in eres.get('violations', [])), eres)
check('#20 回饋告訴模型開發者是哪一行、為什麼', '第 1 行' in efb and 'urllib' in efb and '不連網' in efb, efb[:600])
rm(ed)

# 實際比例的大模型（300×180 公尺）：地板放大、每格 10 公尺，截圖沒被遠裁切面切掉
clear_calls()
rc, out = orch('model', 'bigtrack', '--rounds', '1')
bres = json.loads((sorted((PJ / 'workspace').glob('model-bigtrack-*'))[-1] / 'shots' / 'r01' / 'gate-result.json').read_text('utf-8'))
check('#15 大模型：地板改成每格 10 公尺', bres['stats'] and bres['stats'].get('grid_cell') == 10, bres)
visc = [c for c in fake_calls() if c['tools'] == 'Read']
check('#15 大模型：審查者被告知每格 10 公尺', visc and '地板方格每格 10 公尺' in (visc[0]['shots_md'] or ''), visc[0]['shots_md'] if visc else out[-600:])
def non_bg_ratio(png):
    """截圖裡「跟背景色明顯不同」的像素比例"""
    w, h, rows, n = png_pixels(png)
    return sum(max(abs(r[x] - 0xb9), abs(r[x + 1] - 0xc2), abs(r[x + 2] - 0xcc)) > 30 for r in rows for x in range(0, w * n, n)) / (w * h)


ratio = non_bg_ratio(sorted((PJ / 'workspace').glob('model-bigtrack-*'))[-1] / 'shots' / 'r01' / '1-top.png')
check('#15 大模型：俯視截圖拍得到賽道（不是只有背景色）', ratio > 0.2, ratio)

# 座標軸：又大又實心的模型也擋不住，三條軸的顏色都看得到
add_model('bigbox', spec_json('bigbox', [-1] * 3, [1] * 3, [ISO]), box_py(2, 2, 2))
rc, out = orch('model', 'bigbox', '--rounds', '1')
w_, h_, rows_, n_ = png_pixels(sorted((PJ / 'workspace').glob('model-bigbox-*'))[-1] / 'shots' / 'r01' / '1-iso.png')
seen = [sum(r[x + i] > 200 and max(r[x + j] for j in range(3) if j != i) < 60 for r in rows_ for x in range(0, w_ * n_, n_)) for i in range(3)]
ust, uws = last_run('model-bigbox-'); urep = (uws / 'REPORT.md').read_text('utf-8')
check('用量：每次叫 AI 都記下來，輸出和報告看得到', [u['slot'] for u in ust['usage']] == ['model_dev', 'model_visual'] and [u['cost_usd'] for u in ust['usage']] == [0.25, 0.25]
      and '用量：約 $0.25' in out and '共叫 AI 2 次：約 $0.50' in urep and '輸入 2,000' in urep and '模型視覺審查者 | fake-model' in urep and '不是帳單' in urep, (ust.get('usage'), urep[-900:]))
rc, out = orch('model', 'bigbox', '--rounds', '1', FAKE_PLAIN='1'); ust, uws = last_run('model-bigbox-')
check('用量：Claude 只回純文字時流程照走，寫明查不到', ust['state'] == 'approved' and all(u['cost_usd'] is None for u in ust['usage']) and '2 次查不到用量' in (uws / 'REPORT.md').read_text('utf-8'), (ust, out[-600:]))
rc, out = orch('model', 'bigbox', '--rounds', '3', FAKE_JSON_ERROR='Not logged in · Please run /login'); ust, uws = last_run('model-bigbox-')
check('JSON 裡說沒登入（就算回傳碼是 0）→ 整個停下，不會當成 AI 的回答', ust['state'] == 'error' and '/login' in ust['error'] and len(ust['usage']) == 1, (ust, out[-600:]))
rc, out = orch('model', 'bigbox', '--dry-run', '--rounds', '1'); check('用量：乾跑沒有用量', last_run('model-bigbox-')[0]['usage'] == [] and '## 用量' not in (last_run('model-bigbox-')[1] / 'REPORT.md').read_text('utf-8'), out[-600:])
check('模型比座標軸大也看得到方向：截圖裡有紅、綠、藍三條軸', min(seen) > 100, (seen, out[-600:]))


# ---------- 途中出錯：留下原因和報告，不會永遠顯示「進行中」 ----------
for err, want in (("PermissionError(13, '檔案被鎖住')", '檔案被鎖住'), ("ValueError('規格寫壞了')", '規格寫壞了')):
    code = f"import sys; sys.path.insert(0, r'{SB}'); import orchestrator as O\ndef bad(*a, **k): raise {err}\nO.model_gate_guarded = bad; sys.argv = ['orchestrator.py', 'model', 'bigbox', '--rounds', '1']; sys.exit(O.main())"
    r = subprocess.run([PY, '-c', code], cwd=SB, capture_output=True, text=True, encoding='utf-8', errors='replace', env=ENV, stdin=subprocess.DEVNULL); ust, uws = last_run('model-bigbox-')
    check(f'途中{want}：狀態是出錯、寫明原因、有報告', ust['state'] == 'error' and want in ust['error'] and want in (uws / 'REPORT.md').read_text('utf-8') and 'Traceback' not in r.stderr, (ust, (r.stdout + r.stderr)[-600:]))

# ---------- 檢視器給人看的畫面：展示、檢查兩種，按 Tab 切換 ----------
import model_gate as MG
glb = next((PJ / 'workspace').glob('model-bigbox-*/shots/r01/model.glb')); see = TMP / 'viewer'; see.mkdir()
with MG.Lab(glb) as lab:
    shutil.copy(REAL / 'tests' / 'fixtures' / 'lab_probe.gd', lab / 'probe.gd')
    MG.run_godot(lab, ['--import'], see / 'import.log')
    r = MG.run_godot(lab, ['--resolution', '900x700', '-s', 'res://probe.gd', '--', f"--spec={PJ / 'models' / 'bigbox' / 'spec.json'}", f'--shots={see}'], see / 'probe.log', 'PROBE_OK', window=True)
P = {x['name']: x for x in json.loads((see / 'probe.json').read_text('utf-8'))} if r['ok'] else {}
showing = lambda x: x['ground'] and x['sky'] and not (x['look'] or x['front'] or x['person']) and '寬度' not in x['caption']
check('檢視器：打開先看到展示畫面（天空、地面，沒有箭頭、格線、人形）；按 Tab 換成檢查畫面（寫出尺寸，按 H 可以放一個比大小的人、再按拿掉），再按換回來', r['ok'] and showing(P['open']) and showing(P['back']) and '寬度\n2 公尺' in P['check']['caption']
      and P['check']['look'] and P['check']['front'] and not (P['check']['ground'] or P['check']['sky']) and P['check']['person'] != P['person']['person'] and P['check2']['person'] == P['check']['person'] and not P['open']['audit'], (r['errors'], P))
check('檢視器：展示畫面可以轉陽光，太陽不會低過地平線；檢查畫面的光不會動；轉模型不影響陽光', r['ok'] and P['sun']['sun'][0] > P['open']['sun'][0] and P['sun']['orbit'] == P['open']['orbit'] and 0 < P['low']['sun'][1] < P['open']['sun'][1]
      and P['check']['sun'] == P['low']['sun'] == P['back']['sun'] and P['back']['orbit'] != P['open']['orbit'] and (see / 'sun.png').read_bytes() != (see / 'open.png').read_bytes(), P)
def center(n):                                                                  # 畫面正中間那一點的顏色（模型上）
    w, _, rows, k = png_pixels(see / f'{n}.png'); return list(rows[len(rows) // 2][w // 2 * k:][:3])
check('檢視器：純金屬不會變成黑的，展示畫面、檢查畫面、審查用的截圖都是', r['ok'] and min(center('metal')) > 50 and min(center('metal-check')) > 50 and min(center('metal-audit')) > 50, r['ok'] and (center('metal'), center('metal-check'), center('metal-audit')))
light = lambda n: sum(png_pixels(see / f'{n}.png')[2][-20][:300])               # 畫面下方的地面有多亮
check('檢視器：展示畫面可以調亮度、寫出現在的值，關掉再開會記得，R 一鍵還原；檢查畫面不受影響', r['ok'] and [round(P[n]['brightness'], 1) for n in ('open', 'dark', 'check2', 'again', 'bright', 'reset')] == [1.0, 0.5, 0.5, 0.5, 2.0, 1.0]
      and '亮度 50%' in P['dark']['caption'] and '亮度 200%' in P['bright']['caption'] and '亮度 100%' in P['reset']['caption'] and '亮度' not in P['check2']['caption'] and P['reset']['sun'] == P['open']['sun']
      and light('dark') < light('back') and light('again') < light('open') < light('bright') and (see / 'reset.png').read_bytes() == (see / 'open.png').read_bytes(), {n: (P[n]['brightness'], P[n]['caption'], light(n)) for n in P})

finish()
