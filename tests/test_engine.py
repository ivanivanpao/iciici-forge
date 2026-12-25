"""專案用哪一版的 Godot、Blender、GUT（engine 指令）：工具換版本後先問、備份、換、先用舊的、還原；沒有 Git 時能做什麼。不叫 AI"""
from common import *
import zipfile

make_game(GAME)
shutil.copytree(TOWER, PJ / 'models' / 'tower'); set_cfg(uses_models=['tower'])
RELEASE = json.loads((SB / 'release.json').read_text('utf-8'))
GODOT, BLENDER = os.environ['GODOT'], os.environ['BLENDER']


def tool_uses(**need):
    """假裝工具更新了，改用別的版本"""
    r = json.loads(json.dumps(RELEASE))
    for t in r['tools']:
        t['need'] = need.get(t['id'], t.get('need')) if t.get('need') else None
    (SB / 'release.json').write_text(json.dumps(r), 'utf-8')


def engine():
    return json.loads((PJ / 'engine.json').read_text('utf-8'))


def tree(d):
    return {f.relative_to(d).as_posix(): f.read_bytes() for f in d.rglob('*') if f.is_file() and not {'.git', '.godot', 'workspace', '__pycache__'} & set(f.relative_to(d).parts)}


def backups():
    return sorted((SB / 'projects' / '_備份').glob('t-*.zip'))


rc, out = orch('status')
check('舊專案第一次打開：記下目前的版本，不問', rc == 0 and {k: engine()[k] for k in ('godot', 'blender', 'gut')} == {'godot': '4.8', 'blender': '5.3', 'gut': '9.7.1'} and '請先決定' not in out, (out, engine()))
check('記下遊戲裡由工具提供的檔案', set(engine()['files']) == {f'core/{x}.gd' for x in ('models', 'model_slot', 'test_driver', 'sounds')}, engine())

# ---------- 工具改用新版 ----------
tool_uses(godot='4.9', blender='5.4')
driver, slot = SB / 'templates/game/core/test_driver.gd', GAME / 'core/model_slot.gd'
old_driver = driver.read_text('utf-8'); driver.write_text(old_driver + '\n# 新版\n', 'utf-8')
tpl_slot = SB / 'templates/game/core/model_slot.gd'; tpl_slot.write_text(tpl_slot.read_text('utf-8') + '\n# 新版\n', 'utf-8')
slot.write_text(slot.read_text('utf-8') + '\n# 我改過的\n', 'utf-8'); commit_all('我改過')
before, head = tree(PJ), g('rev-parse', 'HEAD')
for cmd in (('gates',), ('code', '--dry-run'), ('play',), ('model', 'x', '--dry-run'), ('export',)):
    rc, out = orch(*cmd)
    check(f'{cmd[0]}：換版本之前先停下來問，專案沒動', rc == 3 and 'Godot：4.8 → 4.9' in out and 'Blender：5.3 → 5.4' in out and 'engine keep' in out and tree(PJ) == before, out)
rc, out = orch('status')
check('只看狀態不會被擋', rc == 0 and '請先決定' not in out, out)

# ---------- 先繼續用舊的 ----------
(TMP / 'software.json').write_text(json.dumps({'tools': {'godot 4.8': {'how': 'portable', 'path': GODOT}, 'blender 5.3': {'how': 'portable', 'path': BLENDER}, 'godot 4.9': {'how': 'portable', 'path': str(TMP / 'none.exe')}}}), 'utf-8')
rc, out = orch('engine', 'keep')
check('先繼續用舊的：記住決定，之後不再問', rc == 0 and 'Godot 4.8' in out and engine()['godot'] == '4.8' and '請先決定' not in orch('gates')[1], out)
O = load_orch()
env = O.tool_env()
check('用舊的時，打開的是舊版的 Godot、Blender', (env['GODOT'], env['BLENDER']) == (GODOT, BLENDER), (env.get('GODOT'), env.get('BLENDER')))
check('清舊版時知道這個專案還在用', O.engine_users() == {'godot 4.8': ['t'], 'blender 5.3': ['t']}, O.engine_users())
reg = SB / 'projects' / '.registry.json'; was = reg.read_text('utf-8') if reg.is_file() else None
reg.write_text(json.dumps({**json.loads(was or '{}'), 'usb': str(TMP / '沒接上的隨身碟' / 'usb')}), 'utf-8')
check('專案的資料夾找不到（隨身碟沒接上）：清舊版時知道有這個專案', load_orch().engine_users().get('?') == ['usb'], load_orch().engine_users())
reg.write_text(was, 'utf-8') if was else reg.unlink()
(TMP / 'software.json').write_text('{}', 'utf-8')
bad = O.tool_problems()
check('舊版不在了：說清楚，不會偷偷用新版打開', len(bad) == 2 and '找不到 Godot 4.8（這個專案還在用舊的）' in bad[0] and 'GODOT' not in O.tool_env(), bad)
tool_uses(godot='5.0')
check('工具又更新、又不一樣了：再問一次', orch('gates')[0] == 3)
tool_uses(godot='4.9', blender='5.4')

# ---------- 備份並換 ----------
(PJ / 'workspace' / '舊紀錄').mkdir(parents=True); (PJ / 'workspace' / '舊紀錄' / 'a.txt').write_text('紀錄', 'utf-8')
(GAME / '.godot').mkdir(exist_ok=True); (GAME / '.godot' / 'cache.bin').write_bytes(b'x')
(GAME / 'dirty.txt').write_text('還沒 commit', 'utf-8')
plugin = GAME / 'addons/gut/plugin.cfg'; text = plugin.read_text('utf-8')
plugin.write_text(text.replace('9.7.1', '9.6.0'), 'utf-8'); (GAME / 'addons/gut/gone.gd').write_text('舊版 GUT 才有的', 'utf-8'); g('add', 'addons'); g('commit', '-m', '舊的 GUT')
e = engine(); e['gut'] = '9.6.0'; (PJ / 'engine.json').write_text(json.dumps(e), 'utf-8')
before = tree(PJ)
rc, out = orch('engine', 'upgrade')
z = zipfile.ZipFile(backups()[-1]) if backups() else None
names = z.namelist() if z else []
check('備份整個專案，連執行紀錄、git 都有，不含會重新產生的', {'project/game/project.godot', 'project/game/dirty.txt', 'project/workspace/舊紀錄/a.txt', 'project/game/.git/HEAD', 'project/engine.json'} <= set(names) and not any('.godot/' in n for n in names), names[:20])
check('GUT 整個換成新的，舊版才有的檔案不留下', plugin.read_text('utf-8') == text and not (GAME / 'addons/gut/gone.gd').exists() and not (GAME / 'addons/.gut-old').exists(), out)
check('由工具提供、沒改過的檔案換成新的；我改過的沒動，也有說', (GAME / 'core/test_driver.gd').read_text('utf-8').endswith('# 新版\n') and '我改過的' in slot.read_text('utf-8') and '你改過、沒有換的檔案：core/model_slot.gd' in out, out)
check('只 commit 換掉的檔案，我還沒 commit 的不動', g('status', '--porcelain') == '?? dirty.txt' and set(g('diff', '--name-only', 'HEAD~1', 'HEAD').split('\n')) == {'addons/gut/plugin.cfg', 'addons/gut/gone.gd', 'core/test_driver.gd'}, (g('status', '--porcelain'), g('show', '--stat')))
check('換完記下新版本，並自動跑一次遊戲檢查', rc == 0 and (engine()['godot'], engine()['blender'], engine()['gut']) == ('4.9', '5.4', '9.7.1') and '用新版跑一次遊戲檢查' in out and '遊戲檢查通過' in out, out[-1500:])
check('換完就不再問', '請先決定' not in orch('engine')[1] and orch('engine', 'upgrade')[1].count('不用換') == 1)

# ---------- 還原 ----------
(GAME / 'new.txt').write_text('換完之後做的', 'utf-8')
now = tree(PJ); first = backups()[0].name
rc, out = orch('engine', 'restore')
check('回到換之前：每個檔案都跟當時一樣', rc == 0 and tree(PJ) == before and g('log', '-1', '--format=%s') == '舊的 GUT' and (PJ / 'workspace/舊紀錄/a.txt').is_file(), (out, sorted(set(tree(PJ).items()) ^ set(before.items()))[:3]))
check('還原之前的樣子也有備份，還能再換回去', len(backups()) == 2 and orch('engine', 'restore', backups()[-1].name)[0] == 0 and tree(PJ) == now, [b.name for b in backups()])
check('旁邊沒有留下暫存的資料夾', sorted(x.name for x in PJ.parent.iterdir() if x.is_dir()) == ['.protect', '_備份', 't'], os.listdir(PJ.parent))
rc, out = orch('engine', 'restore', '../../x.zip')
check('只能用這個專案的備份', rc == 3 and tree(PJ) == now, out)
with open(GAME / 'new.txt', 'rb') as held:                  # 有程式正開著遊戲裡的檔案
    rc, out = orch('engine', 'restore', first)
check('有檔案正在用、換不了：說原因，專案跟原本一樣', rc == 3 and '沒有還原' in out and tree(PJ) == now, out)

# ---------- 沒有 Git ----------
path = os.pathsep.join(p for p in os.environ['PATH'].split(os.pathsep) if p and not any((Path(p) / f).is_file() for f in ('git.exe', 'git.cmd', 'bash.exe')) )
real = os.environ['PATH']; (SB / 'release.json').write_text(json.dumps(RELEASE), 'utf-8')
nogit = {'PATH': path, 'ProgramFiles': str(TMP), 'LOCALAPPDATA': str(TMP / 'temp')}
rc, out = orch('new-project', 'n', **nogit)
check('沒有 Git 也能建立專案，會說寫遊戲要先裝', rc == 0 and (SB / 'projects/n/game/project.godot').is_file() and '找不到 Git' in out and '現在可以先做模型' in out, out)
rc, out = orch('code', '--dry-run', **nogit)
check('沒有 Git：寫遊戲會先停下來，說要裝 Git', rc != 0 and '找不到 Git' in out and 'Traceback' not in out, out)
rc, out = orch('status', **nogit)
check('沒有 Git：看狀態不會當掉', rc == 0 and 'Traceback' not in out, out)
os.environ['PATH'] = path; os.environ.pop('CLAUDE_CODE_GIT_BASH_PATH', None)
quoted = '"C:/a b/python.exe" gate.py --out x'
check('沒有 Git Bash：自我檢查改用 PowerShell 的寫法', O.no_bash() and O.shell_rule(quoted) == ('& ' + quoted, f'PowerShell(& {quoted})', 'PowerShell') and O.shell_rule('C:/a/python.exe x')[0] == 'C:/a/python.exe x')
f = O.agent_settings({'allow_files': []}); hook = json.loads(f.read_text('utf-8'))['hooks']['PreToolUse'][0]['hooks'][0]; f.unlink()
r = subprocess.run([hook['command'], *hook.get('args', [])], input=b'{"tool_name":"Edit","tool_input":{"file_path":"C:/x.txt"}}', capture_output=True, env={**os.environ, 'FLOW_GUARD_RULES': '{}'})
check('沒有 Git Bash：改檔守門員直接執行，照樣擋得下', r.returncode == 2 and 'args' in hook, (hook, r.stderr))
os.environ['PATH'] = real
check('有 Git Bash：寫法跟以前一樣', not O.no_bash() and O.shell_rule(quoted) == (quoted, f'Bash({quoted})', 'Bash'))
finish()
