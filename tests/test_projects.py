"""專案：第一次使用、新增、切換、放在別的位置"""
from common import *

# ---------- #16 剛 clone 下來：只有工具本身，還沒有任何專案 ----------
fresh = TMP / 'fresh'; fresh.mkdir()
for f in ('orchestrator.py', 'update.py', 'release.json'):
    shutil.copy(REAL / f, fresh / f)
for d_ in ('templates', 'gates', 'agents'):
    shutil.copytree(REAL / d_, fresh / d_)


def fo(*a):
    r = subprocess.run([PY, str(fresh / 'orchestrator.py'), *a], cwd=fresh, capture_output=True, text=True, encoding='utf-8', errors='replace', env=ENV)
    return r.returncode, r.stdout + r.stderr


rc, out = fo('status')
check('#16 還沒有專案 → 指令不會當掉，告訴你怎麼建立', rc != 0 and 'new-project' in out and 'Traceback' not in out, out)
rc, out = fo('new-project', 'demo', '--game', 'forest-rpg')
fp = fresh / 'projects' / 'demo'
fcfg = json.loads((fp / 'flow.config.json').read_text('utf-8')) if (fp / 'flow.config.json').exists() else {}
check('#16 新增專案：設定、任務、清單從範本建立',
      rc == 0 and all((fp / f).exists() for f in ('flow.config.json', 'TASK.md', 'prompt.md', 'human-feedback.md', 'checks/visual-checklist.md', 'checks/model-checklist.md', 'checks/arch_check.py')) and (fp / 'TASK.md').read_bytes() == (REAL / 'templates' / 'TASK.md').read_bytes(), out)
check('#16 新增專案：遊戲資料夾用你取的名字，設定跟著指過去',
      fcfg.get('project_dir') == 'forest-rpg' and fcfg.get('shots_spec') == 'forest-rpg/shots.json', fcfg)
check('#16 新增專案：遊戲資料夾有 shots.json 範本、已 git init、有 models/_released/',
      (fp / 'forest-rpg' / 'shots.json').read_bytes() == (REAL / 'templates' / 'game' / 'shots.json').read_bytes()
      and (fp / 'forest-rpg' / '.git').is_dir() and (fp / 'models' / '_released').is_dir(), out)
gi = (fp / 'forest-rpg' / '.gitignore').read_text('utf-8') if (fp / 'forest-rpg' / '.gitignore').exists() else ''
check('#16 新增專案：遊戲資料夾有 .gitignore，匯入快取 .godot/、匯出檔 build/ 不會被每輪的 commit 存進去',
      '.godot/' in gi.splitlines() and 'build/' in gi.splitlines(), gi)
check('#16 新增專案後就是目前專案，status 照常能跑',
      (fresh / 'projects' / '.current').read_text('utf-8') == 'demo' and fo('status')[0] == 0, fo('status'))
rc, out = fo('new-project', 'demo')
check('#16 專案已經存在 → 拒絕，不覆蓋', rc != 0 and '已經存在' in out and (fp / 'forest-rpg' / 'shots.json').exists(), out)
rc, out = fo('new-project', '../evil')
check('#16 專案名稱不合法（含路徑）→ 拒絕', rc != 0 and not (fresh / 'evil').exists(), out)
fo('new-project', 'demo2')
rc, out = fo('status', '--project', 'demo')
check('#16 --project 指定別的專案，不改變目前專案', rc == 0 and '專案：demo' in out and (fresh / 'projects' / '.current').read_text('utf-8') == 'demo2', out)
rc, out = fo('use', 'demo')
check('#16 use 切換目前專案', rc == 0 and (fresh / 'projects' / '.current').read_text('utf-8') == 'demo', out)
rc, out = fo('status', '--project', 'nope')
check('#16 指定不存在的專案 → 拒絕並列出現有專案', rc != 0 and 'demo' in out and 'demo2' in out, out)
(fp / 'human-feedback.md').unlink()
rc, out = fo('status')
check('#16 專案缺了檔案 → 從範本補上並告訴你', rc == 0 and (fp / 'human-feedback.md').exists() and 'human-feedback.md' in out, out)

# #24 模型資料夾設在工具資料夾外面：add-check 照常成功（以前會先寫入規則、再印路徑時當掉，看起來像失敗）
ext = TMP / 'ext-models'; (ext / 'm1').mkdir(parents=True); (ext / 'm1' / 'spec.json').write_text('{}', 'utf-8')
dcfg = json.loads((fp / 'flow.config.json').read_text('utf-8')); dcfg['models_dir'] = str(ext)
(fp / 'flow.config.json').write_text(json.dumps(dcfg, ensure_ascii=False, indent=2), 'utf-8')
rc, out = fo('add-check', '刀刃要亮', '--model', 'm1', '--project', 'demo')
check('#24 模型資料夾在工具資料夾外面：add-check 照常成功、規則只寫一次',
      rc == 0 and 'Traceback' not in out and (ext / 'm1' / 'checklist.md').read_text('utf-8').count('刀刃要亮') == 1, out)

# ---------- 階段 2：專案放在別的位置 ----------
proj_dir = fresh / 'projects'
reg = lambda: json.loads((proj_dir / '.registry.json').read_text('utf-8')) if (proj_dir / '.registry.json').exists() else {}
cur = lambda: (proj_dir / '.current').read_text('utf-8')
check('S2 新增專案：遊戲範本有 GUT 和它的授權檔，專案名稱寫進 project.godot',
      (fp / 'forest-rpg' / 'addons' / 'gut' / 'LICENSE.md').exists() and 'config/name="demo"' in (fp / 'forest-rpg' / 'project.godot').read_text('utf-8'))
snapshot = lambda: (sorted(p.name for p in proj_dir.iterdir()), reg(), cur())
before = snapshot()
full = TMP / '有東西的'; full.mkdir(); (full / '我的檔案.txt').write_text('x', 'utf-8')
for label, path in (('已經有東西的資料夾', full), ('工具資料夾裡面', fresh / 'gates' / 'x'), ('包住工具的資料夾', TMP), ('其他專案裡面', fp / 'sub'),
                    ('projects/ 底下別的名字', proj_dir / 'other'), ('相對路徑', 'abc/def'), ('一個檔案', full / '我的檔案.txt'), ('有不能用的字元', str(TMP / 'a?b'))):
    rc, out = fo('new-project', 'badloc', '--path', str(path))
    check(f'S2 專案位置：{label} → 拒絕，沒有留下任何東西', rc != 0 and 'Traceback' not in out and snapshot() == before and [p.name for p in full.iterdir()] == ['我的檔案.txt'], out[-300:])
# 磁碟機最上層在測試範圍之外：只問判斷函式合不合適，不真的叫它建立
r = subprocess.run([PY, '-c', "import sys; sys.path.insert(0, '.'); import orchestrator as O\ntry:\n    O.check_new_location('x', sys.argv[1]); print('ACCEPTED')\nexcept ValueError as e:\n    print('REJECTED', e)", TMP.anchor],
                   cwd=fresh, capture_output=True, text=True, encoding='utf-8', errors='replace', env=ENV)
check('S2 專案位置：磁碟機最上層 → 判定不合適', r.stdout.startswith('REJECTED') and '最上層' in r.stdout, r.stdout + r.stderr)
r = subprocess.run([PY, str(fresh / 'orchestrator.py'), 'new-project', 'nogut', '--path', str(TMP / 'nogut')], cwd=fresh, capture_output=True, text=True, encoding='utf-8',
                   errors='replace', env={**ENV, 'GUT_DIR': str(TMP / 'nope')})
check('S2 找不到 GUT → 拒絕並說明，沒有留下半個專案', r.returncode != 0 and 'GUT_DIR' in r.stdout + r.stderr and not (TMP / 'nogut').exists() and snapshot() == before, r.stdout + r.stderr)
pg = fresh / 'templates' / 'game' / 'project.godot'; pg.rename(pg.with_name('pg_'))      # 副本的範本少一個檔案：讓建立到一半出錯
half = TMP / '先建好的空資料夾'; half.mkdir()
rc, out = fo('new-project', 'half', '--path', str(half))
check('S2 建立到一半出錯 → 收乾淨，你先建好的空資料夾留著', rc != 0 and half.is_dir() and not list(half.iterdir()) and snapshot() == before, out[-300:])
pg.with_name('pg_').rename(pg)

ext_p = TMP / '外面 的專案' / '森林'                                                      # 工具副本外、路徑有中文和空白
rc, out = fo('new-project', 'outer', '--path', str(ext_p))
check('S2 專案放在工具外面（中文、空白路徑）：建好、切換過去，位置只記在 .registry.json',
      rc == 0 and (ext_p / 'game' / 'project.godot').exists() and reg() == {'outer': str(ext_p)} and cur() == 'outer' and not (proj_dir / 'outer').exists(), out)
rc, out = fo('status')
check('S2 外面的專案：status 照常能跑', rc == 0 and '專案：outer' in out, out)
rc, out = fo('new-project', 'inner', '--path', str(ext_p / 'x'))
check('S2 不能放在外面專案的裡面', rc != 0 and 'outer' in out, out)
rc, out = fo('new-project', 'wrap', '--path', str(ext_p.parent))
check('S2 不能放在包住外面專案的位置', rc != 0 and not (proj_dir / 'wrap').exists(), out)
moved = TMP / '搬走了'; ext_p.rename(moved)                                            # 模擬隨身碟沒插
rc, out = fo('status', '--project', 'outer')
check('S2 外部資料夾不見了：說明原本在哪裡，不會自動重建', rc != 0 and str(ext_p) in out and not ext_p.exists() and 'Traceback' not in out, out)
rc, out = fo('use', 'demo')
check('S2 外部資料夾不見了：還是能切換到別的專案', rc == 0 and cur() == 'demo', out)
rc, out = fo('use', 'outer')
check('S2 外部資料夾不見了：不能切換過去，目前專案不變', rc != 0 and cur() == 'demo', out)
ext_p.mkdir()
rc, out = fo('status', '--project', 'outer')
check('S2 位置上只剩空資料夾：一樣說找不到，不會補檔案進去', rc != 0 and not list(ext_p.iterdir()), out)
ext_p.rmdir(); moved.rename(ext_p)
check('S2 接回來之後照常能用', fo('status', '--project', 'outer')[0] == 0)

tscn = (fp / 'forest-rpg' / 'main.tscn').read_text('utf-8')
check('新專案的畫面會反射天空，金屬不會變成黑的', 'background_mode = 2' in tscn and 'reflected_light_source = 2' in tscn, tscn)
check('新專案有全螢幕：主場景接好 systems/screen.gd，也有 F11 的按鍵和測試', 'res://systems/screen.gd' in tscn and 'fullscreen={' in (fp / 'forest-rpg' / 'project.godot').read_text('utf-8')
      and '_screen.start(' in (fp / 'forest-rpg' / 'main.gd').read_text('utf-8') and (fp / 'forest-rpg' / 'test' / 'unit' / 'test_screen.gd').is_file())

# ---------- 剛建立的專案直接寫程式（乾跑）。git 的換行設定兩種都試：Windows 版 git 預設會自動換算換行 ----------
for crlf in ('true', 'false'):
    env = dict(ENV, GIT_CONFIG_COUNT='1', GIT_CONFIG_KEY_0='core.autocrlf', GIT_CONFIG_VALUE_0=crlf)
    run = lambda *a: subprocess.run([PY, str(fresh / 'orchestrator.py'), *a], cwd=fresh, capture_output=True, text=True, encoding='utf-8', env=env, stdin=subprocess.DEVNULL)
    git_ = lambda *a: subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@t', *a], cwd=gd, capture_output=True, text=True, encoding='utf-8', env=env).stdout.strip()
    run('new-project', f'eol-{crlf}'); pd = fresh / 'projects' / f'eol-{crlf}'; gd = pd / 'game'
    git_('add', '-A'); git_('commit', '-m', 'init')
    main_gd = gd / 'main.gd'; raw = main_gd.read_bytes()
    if crlf == 'true':                       # 內容沒變、只有換行不同（例如編輯器存檔時換掉），不算沒 commit 的修改
        main_gd.write_bytes(raw.replace(b'\r\n', b'\n') if b'\r\n' in raw else raw.replace(b'\n', b'\r\n'))
    r = run('code', '--rounds', '1', '--dry-run', '--project', f'eol-{crlf}')
    st, ws = last_run('code-', pd)
    check(f'剛建立、沒有模型的專案可以直接寫程式（git 自動換算換行：{crlf}）', st['state'] == 'approved' and git_('rev-parse', '--abbrev-ref', 'HEAD') == 'main',
          (st['state'], [json.loads(p.read_text('utf-8'))['errors'] for p in ws.rglob('gate-result.json')], r.stdout[-900:]))

finish()
