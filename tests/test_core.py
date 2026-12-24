"""協調器的單元測試：審查結果解析、改檔守門員、設定、規格、參考圖。不跑 Godot、Blender"""
from common import *

O = load_orch()


def rv(verdict, defects, body='## 我最不確定的 3 件事\n- ……'):
    """組一段審查者輸出：文字段落＋最後的 ```json 區塊"""
    return body + '\n\n```json\n' + json.dumps({'verdict': verdict, 'defects': defects}, ensure_ascii=False) + '\n```\n'


t = O.model_defects(rv('CHANGES_REQUESTED', [
    {'severity': '低', 'target': '模型', 'model': 'axe', 'problem': '小問題'},
    {'severity': '高', 'target': '模型', 'model': 'axe', 'where': '01', 'problem': '像鋤頭'},
    {'severity': '中', 'target': '遊戲', 'problem': '光線'}],
    body='## 逐條對照驗收清單\n1. [高][模型:pick] 符合\n## 我最不確定的 3 件事\n- [高][模型:pick] 不確定'))
check('#2 只算 JSON 裡 target 是模型的高/中（文字段落、「低」、遊戲的都不算）', t == {'axe': ['[高][模型:axe] 01：像鋤頭']}, t)
t = O.model_defects(rv('CHANGES_REQUESTED', [{'severity': '中', 'target': '模型', 'model': 'axe', 'where': 'a.js:3', 'problem': '程式審查者的格式'}]))
check('#2 程式審查者的缺陷也會判斷', list(t) == ['axe'], t)

# #11 審查結果的固定格式
check('#11 沒有 JSON 區塊 → NO_VERDICT（舊格式的 VERDICT 行不算）', O.verdict('## 缺陷清單\n（無）\n\nVERDICT: APPROVED') == 'NO_VERDICT')
check('#11 JSON 壞掉 → BAD_FORMAT', O.verdict('```json\n{"verdict": "APPROVED", "defects": [}\n```') == 'BAD_FORMAT')
r = O.parse_review(rv('APPROVED', [{'severity': '超高', 'problem': 'x'}]))
check('#11 嚴重度不是高/中/低 → BAD_FORMAT 並寫明原因', r['verdict'] == 'BAD_FORMAT' and 'severity' in r['error'], r)
r = O.parse_review(rv('APPROVED', [{'severity': '中', 'target': '模型', 'problem': 'x'}]))
check('#11 target 是模型卻沒寫模型名稱 → BAD_FORMAT', r['verdict'] == 'BAD_FORMAT' and 'model' in r['error'], r)
r = O.parse_review('```json\n{"verdict": "APPROVED"}\n```')
check('#11 少了 defects → BAD_FORMAT', r['verdict'] == 'BAD_FORMAT' and 'defects' in r['error'], r)
r = O.parse_review(rv('APPROVED', [{'severity': '高', 'problem': '破面'}]))
check('#11 判 APPROVED 卻列了高/中缺陷 → 協調器改判 CHANGES_REQUESTED', r['verdict'] == 'CHANGES_REQUESTED' and r['note'], r)
check('#11 判 APPROVED 只列低缺陷 → 維持 APPROVED', O.verdict(rv('APPROVED', [{'severity': '低', 'problem': '可以更好'}])) == 'APPROVED')
check('#11 有多段 JSON 時只看最後一段', O.verdict(rv('APPROVED', [], body='```json\n{"verdict": "CHANGES_REQUESTED", "defects": []}\n```')) == 'APPROVED')
t = O.review_text(rv('CHANGES_REQUESTED', [{'severity': '中', 'target': '模型', 'model': 'axe', 'where': '01', 'problem': '像鋤頭'}]))
check('#11 給開發者看的意見：缺陷轉成「[中][模型:axe] 01：…」，不留 JSON', '1. [中][模型:axe] 01：像鋤頭' in t and '```json' not in t and t.endswith('VERDICT: CHANGES_REQUESTED'), t)
t = O.review_text(rv('CHANGES_REQUESTED', [{'severity': '低', 'where': '2-side', 'problem': '稍暗'}]))
check('#11 模型工坊的缺陷沒寫 target → 不加 [遊戲] 標籤', '1. [低] 2-side：稍暗' in t, t)


# #12 改檔守門員（gates/guard.py）：直接餵它 Claude Code 會傳的 JSON
add_model('box', spec_json('box', [-1] * 3, [1] * 3), box_py(0.3, 0.3, 0.3))


def guard(rules, tool_input, tool='Write', raw=None, cwd=PJ / 'models' / 'box'):
    env = {k: v for k, v in ENV.items() if k != 'FLOW_GUARD_RULES'}
    if rules is not None:
        env['FLOW_GUARD_RULES'] = json.dumps(rules)
    data = raw if raw is not None else json.dumps({'tool_name': tool, 'tool_input': tool_input, 'cwd': str(cwd)})
    r = subprocess.run([PY, str(SB / 'gates' / 'guard.py')], input=data.encode('utf-8'), capture_output=True, env=env, timeout=60)
    return r.returncode, r.stderr.decode('utf-8', 'replace')


# Windows 通知：不真的跳，只看會不會跳、內容怎麼傳
sent, real_tree = [], O.run_tree
O.run_tree = lambda cmd, *a, **kw: sent.append((cmd, kw['env'])) or subprocess.CompletedProcess(cmd, 0, b'', b'')
was_cfg, O.CFG = O.CFG, dict(O.CFG, notify_windows=True, notify_cmd=None)
O.notify('stalled', 'x', '模型 "; calc'); O.notify('approved', 'x', '模型 a', dry=True)
O.CFG = dict(O.CFG, notify_windows=False); O.notify('approved', 'x', '模型 b')
O.CFG = dict(O.CFG, notify_windows=True); O.QUIET = True; O.notify('approved', 'x', '模型 c'); O.QUIET = False
O.run_tree, O.CFG = real_tree, was_cfg
check('Windows 通知：做完或卡住會跳；乾跑、設定關掉、排隊中的單一模型不跳', len(sent) == 1 and '卡住' in sent[0][1]['FLOW_TEXT'], sent)
check('Windows 通知：文字用環境變數傳，不會變成指令', 'calc' in sent[0][1]['FLOW_TITLE'] and 'calc' not in ' '.join(sent[0][0]), sent)
check('Windows 通知：新專案預設開啟，介面設定頁可以關', TPL_CFG['notify_windows'] is True and "['notify_windows'," in (REAL / 'gui' / 'index.html').read_text('utf-8'))
mrule = {'allow_files': [str(PJ / 'models' / 'box' / 'build_model.py')], 'hint': '只能改 build_model.py。'}
check('#12 模型開發者：改 build_model.py → 放行', guard(mrule, {'file_path': str(PJ / 'models' / 'box' / 'build_model.py')})[0] == 0)
check('#12 模型開發者：相對路徑 build_model.py → 放行', guard(mrule, {'file_path': 'build_model.py'})[0] == 0)
rc_, err_ = guard(mrule, {'file_path': str(PJ / 'models' / 'box' / 'spec.md')}, tool='Edit')
check('#12 模型開發者：改 spec.md → 擋下，並告訴它能改什麼', rc_ == 2 and '只能改 build_model.py' in err_, (rc_, err_))
check('#12 模型開發者：用 ../ 繞路改 spec.json → 擋下', guard(mrule, {'file_path': '../box/../box/spec.json'})[0] == 2)
grule = {'allow_dirs': [str(GAME)], 'deny_files': [str(GAME / 'shots.json'), str(GAME / 'core' / 'test_driver.gd')], 'deny_dirs': [str(GAME / 'acceptance'), str(GAME / 'addons' / 'gut')], 'hint': '只能改遊戲資料夾。'}
check('#12 遊戲開發者：改遊戲資料夾裡的新檔案 → 放行', guard(grule, {'file_path': str(GAME / 'systems' / 'new.gd')})[0] == 0)
check('#12 遊戲開發者：改鏡頭清單 → 擋下', guard(grule, {'file_path': str(GAME / 'shots.json')})[0] == 2)
for f_ in ('acceptance/press_key.gd', 'acceptance/sub/new.gd', 'addons/gut/plugin.cfg', 'core/test_driver.gd', 'systems/../acceptance/x.gd', 'ACCEPTANCE/x.gd'):
    check(f'S2 遊戲開發者：改 {f_} → 擋下（資料夾裡的新檔案、繞路、大小寫不同也擋）', guard(grule, {'file_path': str(GAME / f_)})[0] == 2)
check('S2 遊戲開發者：名稱相近的資料夾不會誤擋', guard(grule, {'file_path': str(GAME / 'acceptance_tools' / 'x.gd')})[0] == 0)
check('#12 遊戲開發者：改驗收清單 → 擋下', guard(grule, {'file_path': str(PJ / 'checks' / 'visual-checklist.md')})[0] == 2)
check('#12 遊戲開發者：NotebookEdit 也會檢查', guard(grule, {'notebook_path': str(PJ / 'checks' / 'x.ipynb')}, tool='NotebookEdit')[0] == 2)
SELF = '"C:/py/python.exe" C:/my git/gates/game_gate.py --game .'
crule = {**grule, 'commands': [SELF]}
run_ = lambda cmd, tool='Bash': guard(crule, {'command': cmd}, tool=tool)
for c_ in ('git status', 'git status --short', 'git diff', 'git diff --stat HEAD~1 -- main.gd', 'git log --oneline -5', 'git log -3 --format="%h %s"', 'git diff 2>/dev/null | head -50', 'git status && git diff --name-only',
           'git diff -- "systems/計分.gd"', SELF, 'ls .git/hooks'):
    check(f'#12 指令守門：{c_} → 放行', run_(c_)[0] == 0, run_(c_))
for c_ in ('git diff --output=shots.json', 'git diff --output shots.json', 'git log -1 --output=acceptance/x.gd', 'git diff --outpu=x', "git diff --out''put=x", 'git diff "--output=x"', 'git diff --o{utput,x}=y', 'git diff --o\\utput=x',
           'git diff > shots.json', 'git status && git diff --output=x', 'ls; git log --output=x', 'git diff $X', 'git diff *', 'git diff `echo --output=x`', 'git diff\ngit log --output=x', '/usr/bin/git diff --output=x',
           'git -c diff.external=x diff', 'git commit -m x', 'git config core.hooksPath x', 'echo x | xargs git diff', SELF + ' && git diff --output=x'):
    check(f'#12 指令守門：{c_!r} → 擋下，告訴 AI 怎麼做', run_(c_)[0] == 2 and '--output' in run_(c_)[1], run_(c_))
check('#12 指令守門：PowerShell 工具也一樣', run_('git diff --output=x', 'PowerShell')[0] == 2 and run_('git diff', 'PowerShell')[0] == 0)
check('#12 沒有規則 → 擋下（拿不準就不放行）', guard(None, {'file_path': str(GAME / 'a.gd')})[0] == 2)
check('#12 讀不懂輸入 → 擋下', guard(grule, None, raw='不是 JSON')[0] == 2)

# #14 你的檔案從範本建立、設定用範本當預設值、角色說明可用 agents.local/ 客製
check('#14 第一次執行：從 templates/ 建立你的檔案，內容跟範本一樣',
      sorted(O.CREATED) == sorted(set(O.USER_FILES) - {'flow.config.json'})
      and all((PJ / f).read_bytes() == (SB / 'templates' / f).read_bytes() for f in O.CREATED), O.CREATED)
(PJ / 'TASK.md').write_text('# 我的任務', 'utf-8')
check('#14 已經存在的檔案不會被範本覆蓋', O.ensure_user_files(PJ) == [] and (PJ / 'TASK.md').read_text('utf-8') == '# 我的任務')
shutil.copyfile(SB / 'templates' / 'TASK.md', PJ / 'TASK.md')
check('#14 設定少了某項 → 用範本的預設值補上（含巢狀項目）',
      O.CFG['model_viewport'] == TPL_CFG['model_viewport'] and 'model_code' in O.CFG['models'] and O.CFG['claude_bin'] == cfg['claude_bin'], O.CFG)
check('#14 設定合併：你的值蓋過預設值，dict 逐層合併',
      O.merge_config({'a': 1, 'm': {'x': 1, 'y': 2}, 'l': [1]}, {'m': {'y': 3}, 'b': 2, 'l': []}) == {'a': 1, 'm': {'x': 1, 'y': 3}, 'b': 2, 'l': []})
(PJ / 'agents.local').mkdir()
(PJ / 'agents.local' / 'reviewer-code.md').write_text('# 我的程式審查者', 'utf-8')
check('#14 agents.local/ 有同名檔案 → 用你的客製版', O.agent_md('reviewer-code.md') == '# 我的程式審查者')
check('#14 agents.local/ 沒有 → 用工具內建的 agents/', O.agent_md('dev.md') == (SB / 'agents' / 'dev.md').read_text('utf-8'))
rm(PJ / 'agents.local')
O.CFG['uses_models'] = ['box']
ctx = O.models_context('code'); O.CFG['uses_models'] = []
check('#16 告訴遊戲開發者怎麼用模型：ModelSlot 或 Models.create，附上規格與接合規格', 'Models.create("box")' in ctx and 'model_name = "box"' in ctx and '# 模型' in ctx and 'bbox_min' in ctx, ctx)

# 階段 1：設定檔的 godot_bin、blender_bin 優先於環境變數；規格寫錯、工具找不到要說得出原因
O.CFG.update(godot_bin='G-CFG', blender_bin=None)
env_ = O.tool_env()
check('S1 設定檔的 godot_bin 優先於環境變數，沒填的沿用環境變數', env_['GODOT'] == 'G-CFG' and env_.get('BLENDER') == os.environ.get('BLENDER'), env_.get('GODOT'))
check('S1 Godot 路徑不存在 → 說明要設定什麼', any('G-CFG' in e and 'godot_bin' in e for e in O.tool_problems()), O.tool_problems())
O.CFG['godot_bin'] = None
check('S1 GODOT、BLENDER 都找得到 → 沒有問題', O.tool_problems() == [], O.tool_problems())
sd = TMP / 'specs'; sd.mkdir()


def probs_of(**over):
    base = json.loads(spec_json('x', [0, 0, 0], [1, 1, 1])); base.update(over)
    (sd / 'spec.json').write_text(json.dumps({k: v for k, v in base.items() if v is not None}), 'utf-8')
    return O.spec_problems(sd)


C_ = {'bbox_min': [0, 0, 0], 'bbox_max': [1, 1, 1]}
check('S1 規格正確 → 沒有問題（collision、tolerance 可以不寫）', probs_of() == [] and probs_of(contract=C_) == [])
check('S1 規格寫錯 → 每一種都說得出原因', all(probs_of(**o) for o in (
    {'contract': None}, {'source': 'blender'}, {'contract': {**C_, 'bbox_min': ['【最小 x】', 0, 0]}}, {'contract': {**C_, 'bbox_max': [1, 1]}},
    {'contract': {**C_, 'bbox_max': [0, 1, 1]}}, {'contract': {**C_, 'collision': 'yes'}}, {'contract': {**C_, 'tolerance': -1}})))

# #13 參考圖：挑哪些檔案、超過張數或大小就略過、換圖指紋會變
rd = TMP / 'refs'; rd.mkdir()
for n in ('ref-b.jpg', 'ref-c.webp', 'ref-d.jpeg', 'ref-e.png', 'ref.png', 'notref.png', 'ref.txt', 'reopen.md'):
    (rd / n).write_bytes(b'x')
(rd / 'ref-big.png').write_bytes(b'\0' * (O.REF_MAX_BYTES + 1))
(rd / 'ref-empty.png').write_bytes(b'')
use, skip = O.ref_images(rd)
check('#13 只挑 ref 開頭的圖片，ref.png 排第一，最多 4 張', [p.name for p in use] == ['ref.png', 'ref-b.jpg', 'ref-c.webp', 'ref-d.jpeg'], use)
sk = dict(skip)
check('#13 太大、空檔案、超過張數 → 略過並寫明原因', set(sk) == {'ref-big.png', 'ref-empty.png', 'ref-e.png'}
      and 'MB' in sk['ref-big.png'] and '空' in sk['ref-empty.png'] and '張' in sk['ref-e.png'], skip)
check('#13 資料夾不存在 → 沒有參考圖，不會當掉', O.ref_images(TMP / 'no-such-dir') == ([], []))
fp1 = O.model_inputs('js', rd, 'cl', use)
(rd / 'ref.png').write_bytes(b'y')
check('#13 換了參考圖 → 這一輪的輸入指紋會變（不會沿用上一輪的審查結果）', fp1 != O.model_inputs('js', rd, 'cl', use))
check('#13 沒有參考圖 → 指紋跟加入參考圖功能之前一樣', O.model_inputs('js', rd, 'cl', []) == O.fingerprint('js', '', '', 'cl'))

a, wa = O.new_run_dir('t-'); b, wb = O.new_run_dir('t-')
check('#10 同一秒建兩次資料夾不會當掉、名稱不同', wa != wb and wa.exists() and wb.exists(), (a, b))

for n, st in (('model-box-20260101-000000', 'old'), ('model-box-20260101-000000-2', 'n2'), ('model-box-20260101-000000-10', 'n10'),
              ('model-box-2-20270101-000000', 'OTHER')):
    (PJ / 'workspace' / n).mkdir(parents=True, exist_ok=True)
    (PJ / 'workspace' / n / 'status.json').write_text(json.dumps({'state': st}), 'utf-8')
check('#9 不會讀到 box-2 的紀錄，同一秒的編號依數字排序', O.latest_model_run('box')['state'] == 'n10', O.latest_model_run('box'))
for n in ('model-box-20260101-000000', 'model-box-20260101-000000-2', 'model-box-20260101-000000-10', 'model-box-2-20270101-000000'):
    rm(PJ / 'workspace' / n)
rm(wa); rm(wb)

# ---------- 檔案寫壞、編碼不同、名稱大小寫不同 ----------
gone, snap = PJ / 'gone.md', O.PROTECT_DIR / 'snapshot'
(snap / 'files').mkdir(parents=True); (snap / 'files' / '0.bin').write_bytes(b'old'); (snap / 'manifest.json').write_text(json.dumps({str(gone): '0.bin'}), 'utf-8')
got = O.recover_note()
check('上次中途被停止、受保護的檔案是被刪掉的：照樣放回來，下一個工作開得起來', got == (['projects/t/gone.md'], None) and gone.read_bytes() == b'old', got)
gone.unlink()
raw = CFG_FILE.read_text('utf-8')
CFG_FILE.write_text(raw.replace('"max_rounds"', 'max_rounds"', 1), 'utf-8'); rc, out = orch('status')
line_ = next(i for i, l in enumerate(raw.splitlines(), 1) if '"max_rounds"' in l)
check('設定檔寫壞了：說是哪個檔案、第幾行', rc != 0 and 'flow.config.json' in out and f'第 {line_} 行' in out and 'Traceback' not in out, out)
CFG_FILE.write_bytes('{"notify_cmd": "通知"}'.encode('cp950')); rc, out = orch('status')
check('設定檔不是 UTF-8：說怎麼改', rc != 0 and 'flow.config.json' in out and '記事本' in out and 'Traceback' not in out, out)
CFG_FILE.write_text(raw, 'utf-8-sig'); rc, out = orch('status')
check('設定檔開頭有 BOM：照常能用', rc == 0, out)
CFG_FILE.write_text(raw, 'utf-8')
bs = PJ / 'models' / 'box' / 'spec.json'; spec_was = bs.read_bytes(); bs.write_bytes(b'\xef\xbb\xbf' + spec_was)
import game_gate as GG
sf = TMP / 'shots-bom.json'; sf.write_text('{"shots": [{"name": "a", "scenario": "start", "describe": "x"}]}', 'utf-8-sig')
check('spec.json、shots.json 開頭有 BOM：照常能用', O.spec_problems(bs.parent) == [] and not any('格式不對' in e for e in GG.load_shots(GAME, sf)[1]), (O.spec_problems(bs.parent), GG.load_shots(GAME, sf)))
bs.write_bytes(spec_was)
odd = TMP / 'odd.md'; odd.write_bytes('任務'.encode('cp950'))
try:
    O.read(odd); said = ''
except ValueError as e:
    said = str(e)
check('你寫的檔案不是 UTF-8：說是哪個檔案、怎麼改', 'odd.md' in said and 'UTF-8' in said and '記事本' in said, said)

rc, out = orch('model', 'BOX', '--rounds', '1', '--dry-run')
check('模型名稱的大小寫打得不一樣：紀錄用資料夾真正的名稱，之後找得到', O.latest_model_run('box') is not None and not any(p.name.startswith('model-BOX') for p in (PJ / 'workspace').iterdir()) and '模型 box' in out, out[-400:])
ok_ = PJ / 'workspace' / 'model-box-20990101-000000'; ok_.mkdir(); (ok_ / 'status.json').write_text(json.dumps({'state': 'approved', 'dry_run': True}), 'utf-8')
rc, out = orch('release', 'Box')
check('發布時大小寫打得不一樣：找得到那一次的紀錄（這裡是乾跑通過的，所以說不能發布）', rc != 0 and 'dry-run' in out, out)
rm(ok_)
check('沒有這個模型：名稱原樣，照舊說找不到', O.real_name('nope') == 'nope' and O.real_name('BOX') == 'box')
n_ = len(list((PJ / 'workspace').iterdir()))
bad = [orch('model', 'box', '--dry-run', '--rounds', v)[0] for v in ('0', '-1', 'x')] + [orch('code', '--dry-run', '--rounds=0')[0]]
check('輪數寫 0、負數或不是數字：不開始（以前寫 0 會變成跑預設的輪數）', bad == [2] * 4 and len(list((PJ / 'workspace').iterdir())) == n_, bad)
vc_ = PJ / 'checks' / 'visual-checklist.md'; before = vc_.read_bytes()
rc, out = orch('add-check', '  ')
check('add-check 空白的規則：不加入', rc != 0 and vc_.read_bytes() == before, out)
rc, out = orch('add-check', '--model', 'BOX', '--', '-刀口要\n平行')
check('add-check 規則可以用「-」開頭，換行併成一行', rc == 0 and '\n- -刀口要 平行（' in (PJ / 'models' / 'box' / 'checklist.md').read_text('utf-8'), out)

# 給 AI 看的操作說明（CLAUDE.md）：指令和參數要跟工具實際有的一樣，新增模型的那一行要真的能用
guide = (REAL / 'CLAUDE.md').read_text('utf-8')
cli = lambda *a: subprocess.run([PY, str(SB / 'orchestrator.py'), *a, '--help'], cwd=SB, capture_output=True, text=True, encoding='utf-8', env=ENV, timeout=60).stdout
cmds = re.search(r'\{([\w,-]+)\}', cli())[1].split(',')
helps = {c: cli(c) for c in cmds}
used = [m.split() for m in re.findall(r'`([a-z][^`\n]*)`', guide) if m.split()[0] in cmds]
check('CLAUDE.md：工具有的指令都寫到了', {u[0] for u in used} == set(cmds), set(cmds) - {u[0] for u in used})
check('CLAUDE.md：寫到的參數工具都有', [u for u in used for o in u if o.startswith('--') and o not in helps[u[0]]] == [], used)
check('CLAUDE.md：連到的檔案都在', all((REAL / f).is_file() for f in re.findall(r'\]\(([\w./-]+)', guide)))
line = re.search(r'python\.exe -c "(.+)"\n', guide)[1]
r = subprocess.run([PY, '-c', line], cwd=SB, capture_output=True, text=True, encoding='utf-8', env=ENV, timeout=60)
check('CLAUDE.md：新增模型的那一行能用，也加進遊戲用到的模型', r.returncode == 0 and (PJ / 'models' / 'axe' / 'spec.md').is_file() and 'axe' in json.loads(CFG_FILE.read_text('utf-8'))['uses_models'], r.stdout + r.stderr)

finish()
