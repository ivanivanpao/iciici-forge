"""安裝程式（install.ps1、install.bat）的測試：找電腦上的軟體、安裝視窗、文字問答、官方安裝程式、取消。
每一種狀況都是一台「假的電腦」（一個資料夾），不連網，不碰這台電腦真的軟體。會跳出安裝視窗，不用理它。幾台假電腦同時測，約一分半
設環境變數 FORGE_SHOTS=資料夾 就會把安裝視窗的截圖存到那裡"""
import re
from concurrent.futures import ThreadPoolExecutor
from release_kit import *
import update as U
SHOTS = os.environ.get('FORGE_SHOTS')
PS = [str(SYS / 'System32' / 'WindowsPowerShell' / 'v1.0' / 'powershell.exe'), '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File']


class Pc:
    """一台假的電腦"""
    def __init__(self, name, **more):
        self.d = TMP / name
        for x in ('Program Files', 'Local', 'Home', 'Temp'):
            (self.d / x).mkdir(parents=True)
        self.pc = {'uninstall': [], 'steam': '', 'env': {}, 'path': []}
        self.env = {**os.environ, 'FORGE_FAKE_PC': str(self.d), 'USERPROFILE': str(self.d / 'Home'), 'LOCALAPPDATA': str(self.d / 'Local'), 'TEMP': str(self.d / 'Temp'), 'TMP': str(self.d / 'Temp'), 'FORGE_TOOLS': '', 'FORGE_SOFTWARE': '', **more}
        for k in [k for k, v in self.env.items() if v == '']:
            self.env.pop(k)
        # 官方安裝程式會裝出來的東西
        put_exe(self.d / 'payload/blender-setup/Program Files/Blender Foundation/Blender 5.3/blender.exe', 'blender', '5.3.1')
        put_exe(self.d / 'payload/git-setup/Program Files/Git/cmd/git.exe', 'git', '2.56.1')

    def have(self, id, ver, where, text=None):
        return put_exe(self.d / where, id, ver, text)

    def run(self, *a, input=None, script=None, timeout=300):
        (self.d / 'pc.json').write_text(json.dumps(self.pc), 'utf-8')
        kw = {'input': input.encode()} if input else {'stdin': subprocess.DEVNULL}
        r = subprocess.run([*PS, str(script or V1 / 'install.ps1'), *map(str, a)], capture_output=True, env=self.env, timeout=timeout, **kw)
        return r.returncode, (r.stdout + r.stderr).decode('utf-8', 'replace')

    def survey(self, info=None):
        f = self.d / 'info.json'; f.write_text(json.dumps(info or INFO), 'utf-8')
        rc, out = self.run('-Check', '-Info', f, '-Out', self.d / 'out.json')
        d = json.loads((self.d / 'out.json').read_text('utf-8'))
        assert 'soft' in d, (d, out)
        return {x['id']: x for x in d['soft']} | {'fixed': d['fixed'], 'tools': d['tools']}

    def window(self, steps, timeout=300, kit=None):
        """開真的安裝視窗，照 steps 自己按"""
        f = self.d / 'steps.json'; f.write_text(json.dumps(steps), 'utf-8')
        d, z = kit or (V1, ZIP)
        return self.run('-Zip', z, '-Drive', f, script=d / 'install.ps1', timeout=timeout)

    def left(self):
        """沒清掉的暫存檔"""
        return [*(self.d / 'Temp').glob('iciici-forge-*'), *(self.d / 'Local').rglob('.new-*')]

    def software(self):
        f = self.d / 'Local' / 'iciici-forge' / 'software.json'
        return json.loads(f.read_text('utf-8')) if f.is_file() else {}

    @property
    def app(self):
        return self.d / 'Home' / 'iciici-forge'


def how(x):
    return [o['how'] for o in x['options']]


MINE = {'wait': 'start', 'click': '我要自己選'}              # 第一頁選「我要自己選」


def looks(**kw):
    """截圖時換成一般人會看到的位置（測試資料夾的路徑太長）；不截圖就不換"""
    return [{'set': k, 'to': v} for k, v in kw.items()] if SHOTS else []


HOME = {'dir': 'C:\\Users\\BAO\\iciici-forge', 'tools': 'C:\\Users\\BAO\\AppData\\Local\\iciici-forge\\tools'}


def shot(name):
    return [{'shot': str(Path(SHOTS) / name)}] if SHOTS else []


def ps7(d):
    """從 PowerShell 7 開始時帶著的 PSModulePath：假的 PowerShell 7 模組，內建的 PowerShell 先找到它，但載入不了"""
    m = d / 'ps7' / 'Microsoft.PowerShell.Utility'; m.mkdir(parents=True)
    (m / 'Microsoft.PowerShell.Utility.psd1').write_text("@{ ModuleVersion = '7.0.0.0'; GUID = '1da87e53-152b-403e-98dc-74d7b4d63d59'; PowerShellVersion = '7.0'; CompatiblePSEditions = @('Core'); CmdletsToExport = @('Get-FileHash', 'Add-Type', 'New-Object', 'Write-Host', 'ConvertFrom-Json') }\n", 'ascii')
    return str(m.parent)


def user_env():
    """Windows 裡這個使用者的環境變數，只拿來比對前後有沒有變，不印出來"""
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as k:
        return [winreg.EnumValue(k, i) for i in range(winreg.QueryInfoKey(k)[1])]


def pc_none():
    """什麼都沒有的電腦：官方安裝程式被關掉、之後補裝"""
    none = Pc('none'); r = none.survey()
    check('全部都沒有：三個都要選，不替使用者決定', all(r[i]['state'] == 'none' and r[i]['default'] == -1 for i in ('blender', 'godot', 'git')), r)
    c = r['claude']
    check('沒有 Claude Code：沒有東西要選，說清楚桌面 app 不行、有官方說明的連結', c['state'] == 'none' and how(c) == [] and any('只裝 Claude 桌面 app 不行' in x for x in c['lines']) and any('會自己找到' in x for x in c['lines']) and c['site'].startswith('https://code.claude.com/'), c)
    check('可以怎麼選照官方有出的：Godot 沒有完整安裝', how(r['blender']) == how(r['git']) == ['full', 'portable', 'skip', 'pick'] and how(r['godot']) == ['portable', 'skip', 'pick'], [how(r[i]) for i in ('blender', 'godot', 'git')])
    check('GUT 和 Python 固定附上，不讓人選', [x['id'] for x in r['fixed']] == ['python', 'gut'] and not any(x['have'] for x in r['fixed']), r['fixed'])

    # ---------- 官方安裝程式被關掉、補裝 ----------
    (none.d / 'cancel').write_text('')
    if SHOTS:
        none.window([{'wait': 'start'}, *looks(**HOME), *shot('1-第一頁-什麼都沒有.png'), {'click': '我要自己選'}, *shot('5-我要自己選.png'), {'scroll': 1}, *shot('6-我要自己選-往下捲.png'), {'open': 'blender'}, *shot('7-選單.png'), {'close': 'blender'},
                     {'pick': 'blender', 'how': 'full'}, {'click': '剩下的都用免安裝版'}, {'click': '下一步'}, {'wait': 'confirm'}, *shot('8-確認.png'), {'click': '取消'}])
    rc, out = none.window([MINE, {'wait': 'choose', 'say': 1}, {'pick': 'blender', 'how': 'full'}, {'pick': 'git', 'how': 'skip'}, {'click': '剩下的都用免安裝版'}, {'click': '下一步'}, {'wait': 'confirm'}, {'click': '開始'},
                           {'wait': 'done|error', 'say': 1}, *looks(root=HOME['dir'], tools=HOME['tools']), *shot('9-有一個沒裝成.png'), {'exit': 1}])
    sw = none.software(); tools = sw.get('tools', {})
    check('Blender 的安裝程式被關掉：其他照裝，完成頁寫清楚少了什麼', 'iciici Forge 裝好了，Blender、Git、Claude Code 還沒有' in out and 'blender 5.3' not in tools and sw.get('last') == {'blender': 'full', 'godot': 'portable', 'git': 'skip'}, (out, sw))
    check('Claude Code 沒有下載也沒有安裝', 'claude' not in tools and not (none.d / 'Home/.local').exists(), (sw, out))
    r = subprocess.run([str(none.app / '.venv/Scripts/python.exe'), 'orchestrator.py', 'new-project', 'try'], cwd=none.app, capture_output=True, env=none.env)
    check('沒有 Git 也能建立專案，會提醒寫遊戲要先裝 Git', r.returncode == 0 and (none.app / 'projects/try/game/project.godot').is_file() and 'Git' in r.stdout.decode('utf-8', 'replace'), (r.stdout + r.stderr).decode('utf-8', 'replace')[-1500:])
    (none.d / 'cancel').unlink()
    rc, out = none.window([MINE, {'wait': 'choose', 'say': 1}, {'pick': 'git', 'how': 'portable'}, {'say': 1}, {'click': '下一步'}, {'wait': 'confirm', 'click': '開始'}, {'wait': 'done|error', 'say': 1}, {'exit': 1}])
    sw = none.software(); tools = sw.get('tools', {}); g = none.survey()['godot']
    check('上次下載的免安裝版，不會說成「你原本的」', g['title'] == '已經下載好，可以用' and g['options'][g['default']]['label'].startswith('用已經下載好的'), g)
    check('再執行一次就是補裝：上次選完整安裝的先幫忙選好，專案沒動', 'next=True' in out and tools.get('blender 5.3', {}).get('how') == 'full' and tools.get('git', {}).get('how') == 'portable' and (none.app / 'projects/try/TASK.md').is_file(), (out, sw))


def pc_some():
    """有一部分、版本不合的電腦"""
    some = Pc('some')
    some.env = {k: v for k, v in some.env.items() if k.upper() != 'PSMODULEPATH'} | {'PSModulePath': ps7(some.d)}      # 這一台從 PowerShell 7 直接執行 install.ps1
    some.have('blender', '4.2.1', 'Program Files/Blender Foundation/Blender 4.2/blender.exe')
    some.have('git', '2.51.0', 'Program Files/Git/cmd/git.exe'); some.have('claude', '2.1.300', 'Home/.local/bin/claude.exe')
    r = some.survey()
    check('Blender 版本不合：寫出有哪一版、需要哪一版，不會動它', r['blender']['state'] == 'old' and r['blender']['title'] == '你有 4.2.1，但這裡需要 5.3' and '不會動它，兩個版本可以一起放' in r['blender']['lines'] and r['blender']['default'] == -1, r['blender'])
    check('Git 有了：預設用原本的；Claude Code 有了：可以用，不用選', all(r[i]['state'] == 'ok' for i in ('git', 'claude')) and r['git']['options'][r['git']['default']]['how'] == 'own' and how(r['claude']) == [], (r['git'], r['claude']))

    rc, out = some.window([MINE, {'wait': 'choose', 'click': '剩下的都用免安裝版'}, {'set': 'tools', 'to': str(some.app / 'tools')}, {'say': 1}, {'exit': 1}])
    check('免安裝版不能放在 iciici Forge 自己的資料夾裡，先說清楚', 'next=False' in out and '紅字那一欄要改一下' in out, out)

    # ---------- 記得上次選的 ----------
    def with_last(last, **tools):
        f = some.d / 'Local' / 'iciici-forge' / 'software.json'; f.parent.mkdir(exist_ok=True); f.write_text(json.dumps({'last': last, 'tools': tools}), 'utf-8')
        r = some.survey()['blender']
        return r['options'][r['default']]['how'] if r['default'] >= 0 else ''
    got = [with_last({'blender': h}) for h in ('full', 'portable', 'skip', 'own')]
    check('照上次的裝法先選好；上次用原本的、現在版本不合：請使用者選', got == ['full', 'portable', 'skip', ''], got)
    mine = some.have('blender', '5.3.1', 'X/blender.exe')
    check('記下來的位置還能用就繼續用', with_last({'blender': 'full'}, **{'blender 5.3': {'how': 'full', 'path': str(mine), 'version': '5.3.1'}}) == 'own')
    (some.d / 'Local' / 'iciici-forge' / 'software.json').unlink(); shutil.rmtree(some.d / 'X')

    # ---------- 安裝視窗：版本不合、只有一部分 ----------
    rc, out = some.window([{'wait': 'start', 'say': 1}, *looks(**HOME), *shot('2-第一頁-有一部分.png'), {'tall': 640}, {'places': 1}, {'tall': 960}, {'click': '我要自己選'}, {'click': '上一步'}, MINE, {'wait': 'choose', 'say': 1}, {'boxes': 1}, {'tall': 640}, {'places': 1}, {'tall': 960}, {'more': 'git'}, {'boxes': 1}, {'close': 'git'}, {'click': '下一步'}, {'pick': 'blender', 'how': 'full'}, {'pick': 'godot', 'how': 'portable'},
                           {'say': 1}, {'click': '下一步'}, {'wait': 'confirm', 'say': 1}, {'click': '取消'}])
    seen = [x for x in out.splitlines() if x.startswith('DRIVE 位置 ')]
    check('視窗很矮也不用往下捲，就看得到會裝在哪、可以換；第一頁連「幫我裝好」也看得到', len(seen) == 5 and all('看得到=True' in x for x in seen) and (SHOTS or f' dir 看得到=True {some.app}' in out), out)
    first = next((x for x in out.splitlines() if x.startswith('DRIVE start')), '')
    check('第一頁寫出會下載哪幾個、多大、哪些不用下載', '安裝 iciici Forge' in first and 'Blender 5.3.1、Godot 4.8，還有它自己要用的 Python、GUT' in first and 'MB，裝好後約佔' in first and first.endswith('| Claude Code、Git'), first)
    check('已經有的不顯示選單，按「想換別的…」才出現', 'DRIVE 選單 blender=Visible godot=Visible git=Collapsed' in out and 'DRIVE 選單 blender=Visible godot=Visible git=Visible' in out, out)
    check('沒選完不能按下一步，寫出還差哪個', '按不到「下一步」' in out and '還有 Blender、Godot 沒選' in out, out)
    check('選完就能到確認頁', 'DRIVE confirm' in out and '確認後才會開始下載' in out, out)
    check('按「開始」之前取消：什麼都沒裝，暫存的也刪了', rc == 0 and not some.app.exists() and not some.software() and not (some.d / 'Local' / 'iciici-forge' / 'tools').exists() and not some.left(), (rc, out))

    rc, out = some.window([MINE, {'wait': 'choose', 'click': '剩下的都用免安裝版'}, {'pick': 'blender', 'how': 'full'}, {'say': 1}, {'click': '下一步'}, {'wait': 'confirm', 'click': '開始'}, {'wait': 'done|error', 'say': 1}, *looks(root=HOME['dir'], tools=HOME['tools']), *shot('10-全部都好了.png'), {'exit': 1}])
    sw = some.software(); tools = sw.get('tools', {})
    check('安裝：iciici Forge 裝好、檔案都在', rc == 0 and 'DRIVE done' in out and (some.app / '.venv/Scripts/python.exe').is_file() and photo(some.app) == photo(V1), out)
    check('完整安裝的 Blender：打開官方安裝程式，裝好後記住在哪裡', tools.get('blender 5.3', {}).get('how') == 'full' and 'Blender Foundation' in tools['blender 5.3']['path'] and sw['last']['blender'] == 'full', sw)
    check('免安裝版的 Godot 放在自己的資料夾', tools.get('godot 4.8', {}).get('how') == 'portable' and Path(tools['godot 4.8']['path']).is_file(), sw)
    check('原本就有的 Git 只記住位置，沒有另外下載；Claude Code 不記位置', tools.get('git', {}).get('how') == 'own' and 'claude' not in tools and 'claude' not in sw['last'] and not list((some.d / 'Local/iciici-forge/tools').glob('git-*')), sw)
    check('4.2 的 Blender 沒有動；暫存檔都清掉了', (some.d / 'Program Files/Blender Foundation/Blender 4.2/blender.exe').is_file() and not some.left() and not list((some.d / 'Local/iciici-forge/tools').glob('.*')), out)
    code = "import orchestrator as O, os, shutil; print(os.environ['GODOT'], os.environ['BLENDER'], shutil.which('git'), shutil.which('claude'), O.gut_source(), sep='|')"
    r = subprocess.run([str(some.app / '.venv/Scripts/python.exe'), '-c', code], cwd=some.app, capture_output=True, env=some.env)
    got = r.stdout.decode('utf-8', 'replace').strip().split('|')
    check('裝好的工具用的就是選的那幾份', [x.lower() for x in got[:4]] == [*(tools.get(k, {}).get('path', '').lower() for k in ('godot 4.8', 'blender 5.3', 'git')), str(some.d / 'Home/.local/bin/claude.exe').lower()], (got, r.stderr[-800:], sw))


def pc_odd():
    """裝在奇怪位置的電腦；不開視窗的裝法；install.bat"""
    odd = Pc('odd')
    odd.pc['uninstall'] = [{'name': 'Blender', 'location': str(odd.d / 'D/我的 Blender')}, {'name': 'Git', 'location': str(odd.d / 'D/Git')}]
    odd.have('blender', '5.3.0', 'D/我的 Blender/blender.exe'); odd.have('blender', '5.3.2', 'Lib/steamapps/common/Blender/blender.exe'); odd.have('git', '2.20.1', 'D/Git/cmd/git.exe')
    (odd.d / 'Steam/steamapps').mkdir(parents=True); odd.pc['steam'] = str(odd.d / 'Steam')
    (odd.d / 'Steam/steamapps/libraryfolders.vdf').write_text('"libraryfolders"\n{\n "0"\n {\n  "path"  "%s"\n }\n}\n' % str(odd.d / 'Lib').replace('\\', '\\\\'), 'utf-8')
    odd.have('godot', '4.8', 'Local/Microsoft/WinGet/Packages/GodotEngine.GodotEngine.Mono_x/Godot_v4.8-stable_mono_win64_console.exe', '4.8.stable.mono.official.6b1d9928d')
    odd.have('claude', '2.1.300', 'npm/claude.exe'); odd.pc['path'] = [str(odd.d / 'npm')]
    r = odd.survey()
    check('裝在別的位置、Steam 別的硬碟的都找得到；好幾個都能用就用最新的，其他可以換', [o['path'].replace('\\', '/').split('odd/')[1] for o in r['blender']['options'] if o['how'] == 'own'] == ['Lib/steamapps/common/Blender/blender.exe', 'D/我的 Blender/blender.exe'] and r['blender']['default'] == 0, r['blender'])
    check('寫 C# 用的 .NET 版 Godot 不能用，說得出原因', r['godot']['state'] == 'old' and '.NET' in r['godot']['title'], r['godot'])
    check('太舊的 Git 不能用', r['git']['state'] == 'old' and '2.28 以上' in r['git']['title'], r['git'])
    check('PATH 裡的 Claude Code 找得到', r['claude']['state'] == 'ok', r['claude'])
    f = odd.d / 'Local' / 'iciici-forge' / 'software.json'; f.parent.mkdir(exist_ok=True); saved = odd.pc['path']; odd.pc['path'] = []
    f.write_text(json.dumps({'last': {'claude': 'own'}, 'tools': {'claude': {'how': 'own', 'path': str(odd.d / 'npm/claude.exe'), 'version': '2.1.300'}}}), 'utf-8'); kept = odd.survey()['claude']
    f.write_text(json.dumps({'last': {'claude': 'own'}, 'tools': {'claude': {'how': 'own', 'path': str(odd.d / 'gone/claude.exe'), 'version': '2.1.300'}}}), 'utf-8'); gone = odd.survey()['claude']
    f.unlink(); odd.pc['path'] = saved
    check('0.1.0 記過 Claude Code 的位置：還在就能用，不在了就當成沒有，不會出錯', kept['state'] == 'ok' and gone['state'] == 'none' and how(kept) == how(gone) == [], (kept, gone))
    odd.pc['env'] = {'GODOT': str(odd.have('godot', '4.8.1', 'E/godot.exe'))}
    U.patient((odd.d / 'D/我的 Blender/blender.exe').write_bytes, b'x'); U.patient((odd.d / 'Lib/steamapps/common/Blender/blender.exe').unlink)      # 剛執行完的 .exe，Windows 會再握著一下
    r = odd.survey()
    check('原本設好的環境變數會讀，不用重設', r['godot']['state'] == 'ok' and r['godot']['found'][0]['from'] == 'env', r['godot'])
    check('檔案在、但是打不開：不當成可以用', r['blender']['state'] == 'old' and '打不開' in r['blender']['title'], r['blender'])

    # ---------- 不開視窗 ----------
    text = Pc('text'); text.have('git', '2.51.0', 'Program Files/Git/cmd/git.exe')
    rc, out = text.run('-Text', '-Zip', ZIP, input='2\n\n9\n3\n1\n\n\n\nn\n')
    check('文字問答：問一樣的問題，輸入錯的會再問，Claude Code 不用選，最後不要就什麼都不裝', 'Blender：' in out and 'Claude Code：你之後自己安裝' in out and '桌面 app 不行' in out and '請輸入上面的數字' in out and '共下載約' in out and '你的電腦沒有任何改變' in out and not text.app.exists(), out)
    rc, out = text.run('-Text', '-Zip', ZIP, input='x\n\nn\n')
    check('文字問答也能只按 Enter 就選「幫我裝好」，動手前會先列出來', '請輸入上面的數字' in out and f'裝在 {text.app}' in out and '免安裝版（下載' in out and '共下載約' in out and '你的電腦沒有任何改變' in out and not text.app.exists(), out)
    dl = text.d / '下載'; dl.mkdir()
    for f in ('install.bat', 'install.ps1'):
        shutil.copy(V1 / f, dl)
    rc, out = text.run('-Text', '-Zip', ZIP, input='2\n\n9\n3\n1\n\n\n\nn\n', script=dl / 'install.ps1')
    check('預設裝在使用者資料夾，跟 install.bat 放在哪裡沒有關係，也會說清楚', f'iciici Forge 會裝在 {text.app}（跟 install.bat 放在哪裡沒有關係）' in out and sorted(os.listdir(dl)) == ['install.bat', 'install.ps1'], out)
    d = tree('bat', '0.1.0'); (d / 'release.json').write_text(json.dumps(INFO), 'utf-8')
    (text.d / 'pc.json').write_text(json.dumps(text.pc), 'utf-8')
    r = subprocess.run(['cmd', '/c', r'.\install.bat', '-Zip', str(ZIP), '-Dir', str(text.d / '裝 這裡'), '-Yes'], cwd=d, capture_output=True, stdin=subprocess.DEVNULL, env=text.env, timeout=300)
    out = r.stdout.decode('utf-8', 'replace'); hows = {k: v['how'] for k, v in text.software().get('tools', {}).items()}
    check('install.bat -Yes：不停下來問，有的用原本的，沒有的用免安裝版', r.returncode == 0 and (text.d / '裝 這裡/.venv').is_dir() and hows == {'blender 5.3': 'portable', 'godot 4.8': 'portable', 'git': 'own'} and '請自己安裝' in out, (out[-2500:], hows))
    (TMP / 'busy').mkdir(); (TMP / 'busy' / 'a.txt').write_text('我的', 'utf-8')
    rc, out = text.run('-Yes', '-Zip', ZIP, '-Dir', TMP / 'busy')
    check('資料夾裡有別的東西：不裝，裡面的東西沒動', rc == 1 and '已經有別的東西' in out and os.listdir(TMP / 'busy') == ['a.txt'], out)

    # ---------- install.bat ----------
    b = (REAL / 'install.bat').read_bytes()
    check('install.bat 只有英文、install.ps1 有 BOM（不然舊的 PowerShell 會把中文讀成亂碼）', b.isascii() and (REAL / 'install.ps1').read_bytes().startswith(b'\xef\xbb\xbf'))
    d = TMP / 'ps7bat'; d.mkdir(); shutil.copy(REAL / 'install.bat', d)       # 從 PowerShell 7 開啟時會帶著它的 PSModulePath，內建的 PowerShell 就找不到 Get-FileHash
    (d / 'install.ps1').write_text("$ErrorActionPreference = 'Stop'\nif ((Get-FileHash -LiteralPath $PSCommandPath).Hash.Length -eq 64) { 'HASH-OK' }\n", 'ascii')
    env7 = {**{k: v for k, v in os.environ.items() if k.upper() != 'PSMODULEPATH'}, 'PSModulePath': ps7(d)}      # Windows 的變數名稱不分大小寫，要先拿掉原本的，不然會傳進兩個
    r = subprocess.run(['cmd', '/c', r'.\install.bat'], cwd=d, capture_output=True, stdin=subprocess.DEVNULL, timeout=120, env=env7)      # .\：有的環境設了不從目前資料夾找程式
    check('install.bat 從 PowerShell 7 開啟也能用', b'HASH-OK' in r.stdout, (r.stdout + r.stderr).decode('utf-8', 'replace')[-600:])


def kit(name, info):
    """release.json 換過內容的安裝檔 (資料夾, 壓縮檔)"""
    d = tree(name, '0.1.0'); (d / 'release.json').write_text(json.dumps(info), 'utf-8')
    z = TMP / f'{name}.zip'; z.write_bytes(pack(d))
    return d, z


def pc_easy():
    """只按「幫我裝好」的人"""
    easy = Pc('easy'); old = easy.have('blender', '4.2.1', 'Program Files/Blender Foundation/Blender 4.2/blender.exe'); easy.have('git', '2.51.0', 'Program Files/Git/cmd/git.exe')
    rc, out = easy.window([{'wait': 'start', 'set': 'dir', 'to': str(TMP / 'easy' / 'pc.json')}, {'click': '幫我裝好'}, {'exit': 1}])
    check('換到不能裝的位置：按不到「幫我裝好」，沒有動手', '按不到「幫我裝好」' in out and not easy.software(), out)
    rc, out = easy.window([{'wait': 'start', 'click': '幫我裝好'}, {'wait': 'work'}, *shot('3-正在安裝.png'), {'wait': 'done|error', 'say': 1}, *looks(root=HOME['dir'], tools=HOME['tools']), *shot('4-完成.png'), {'detail': 1}, *shot('4-完成-展開細節.png'), {'exit': 1}])
    sw = easy.software(); hows = {k: v['how'] for k, v in sw.get('tools', {}).items()}
    check('只按一下「幫我裝好」就裝好：有的用原本的，缺的用免安裝版', 'iciici Forge 裝好了，Claude Code 還沒有' in out and hows == {'blender 5.3': 'portable', 'godot 4.8': 'portable', 'git': 'own'} and photo(easy.app) == photo(V1), (out, sw))
    check('原本版本不合的 Blender 沒有動，也沒有打開官方安裝程式', old.is_file() and not (easy.d / 'Program Files/Blender Foundation/Blender 5.3').exists(), out)
    rc, out = easy.window([{'wait': 'start', 'say': 1}, {'exit': 1}])
    first = next((x for x in out.splitlines() if x.startswith('DRIVE start')), '')
    check('都有了再執行一次：只寫會下載 iciici Forge，不會再抓一次軟體', '| iciici Forge | 裝好後約佔 160 MB | Blender、Godot、Git' in first, first)


def pc_fail():
    """下載失敗、取消到一半"""
    # ---------- 下載失敗、取消到一半 ----------
    go = [{'wait': 'start', 'click': '幫我裝好'}]
    lost = Pc('lost'); gone = json.loads(json.dumps(INFO)); next(t for t in gone['tools'] if t['id'] == 'godot')['url'] = BASE + '/gone.zip'
    rc, out = lost.window([*go, {'wait': 'done|error', 'say': 1}, {'exit': 1}], kit=kit('gone', gone))
    check('某個軟體下載不到：說是哪一個，其他照裝', 'Godot、Claude Code 還沒有' in out and lost.app.joinpath('.venv').is_dir(), out)
    half = Pc('half'); bad = json.loads(json.dumps(INFO)); next(t for t in bad['tools'] if t['id'] == 'python')['sha256'] = '0' * 64
    rc, out = half.window([*go, {'wait': 'done|error', 'say': 1}, *shot('11-沒有裝完.png'), {'exit': 1}], kit=kit('bad', bad))
    check('裝到一半停掉：說原因，做到一半的刪掉', 'DRIVE error' in out and not half.app.exists() and not list((half.d / 'Local').rglob('.new-*')), out)
    rc, out = half.window([*go, {'wait': 'work'}, {'wait': 'work'}, {'wait': 'work', 'say': 1}, {'exit': 1}])
    left = half.left()
    check('途中關掉視窗：沒有留下半個安裝和暫存檔', 'DRIVE work' in out and not half.app.exists() and not left, (out, left))
    # 上面那個要剛好碰到才會出錯，這裡直接做出來：要關的程式已經不在了、要刪的檔案正被別的程式開著
    text = (V1 / 'install.ps1').read_text('utf-8-sig')
    parts = [re.search(rf'(?ms)^( *)function {f}\b.*?^\1\}}', text)[0] for f in ('Remove-Tree', 'Stop-Child')]
    held = TMP / 'held'; held.mkdir(); (held / 'a.txt').write_text('x', 'utf-8')
    f = TMP / 'close.ps1'; f.write_text('\n'.join(["$ErrorActionPreference = 'Stop'", *parts,
        "$s = @{ child = [pscustomobject]@{ HasExited = $false; Id = 999999 } }; $s.child | Add-Member ScriptMethod WaitForExit { $true }; Stop-Child",
        f"$h = [IO.File]::Open('{held}\\a.txt', 'Open', 'Read', 'None'); Remove-Tree '{held}'; $h.Close(); Remove-Tree '{held}'; 'OK'"]), 'utf-8-sig')
    r = subprocess.run([*PS, str(f)], capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
    check('要關的程式剛好結束、暫存檔還被用著：安裝視窗不會當掉', r.stdout.strip() == b'OK' and not held.exists(), (r.stdout + r.stderr).decode('utf-8', 'replace'))
    # 關的時候還一直有新的程式開起來（一個開一個，共 60 個）：漏掉一個，它就會把檔案寫回剛清掉的資料夾。正在啟動的那個也不能跳出錯誤視窗，Windows 會記下跳過幾次
    f = TMP / 'chain.py'; f.write_text("import subprocess, sys, time\nn = int(sys.argv[1])\nif n: subprocess.Popen([sys.executable, '-I', '-S', __file__, str(n - 1), sys.argv[2]])\ntime.sleep(60)\n", 'utf-8')
    key = 'chain-' + os.urandom(4).hex()
    count = f"@(Get-CimInstance Win32_Process | Where-Object {{ $_.ProcessId -ne $PID -and $_.CommandLine -like '*{key}*' }}).Count"
    g = TMP / 'chain.ps1'; g.write_text('\n'.join(["$ErrorActionPreference = 'Stop'", parts[1],
        f"$s = @{{ child = Start-Process -PassThru -WindowStyle Hidden -FilePath '{sys._base_executable}' -ArgumentList '-I', '-S', '\"{f}\"', 60, '{key}' }}; [void]$s.child.Handle; Start-Sleep -Milliseconds 400",
        f"$t = Get-Date; $before = {count}; Stop-Child; Start-Sleep -Milliseconds 1500; $pop = @(Get-WinEvent -FilterHashtable @{{ LogName = 'System'; ProviderName = 'Application Popup'; StartTime = $t }} -ErrorAction SilentlyContinue | Where-Object {{ $_.Message -like '*0xc0000142*' }}).Count",
        f"\"$($before -gt 1) $({count}) $pop\""]), 'utf-8-sig')
    r = subprocess.run([*PS, str(g)], capture_output=True, stdin=subprocess.DEVNULL, timeout=120)
    check('關視窗的同時又有新的程式開起來：全部關掉，一個都不漏，也不跳出錯誤視窗', r.stdout.split() == [b'True', b'0', b'0'], (r.stdout + r.stderr).decode('utf-8', 'replace'))
    code = "import msvcrt, subprocess, sys; sys.path.insert(0, '.'); sys.argv = ['update.py', 'x']; import update\ntry: update.main()\nexcept SystemExit: pass\nsubprocess.run([sys.executable, '-c', 'import msvcrt; print(msvcrt.SetErrorMode(0) & 1)'])"
    r = subprocess.run([sys.executable, '-c', code], cwd=REAL, capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
    check('安裝程式開的小程式啟動失敗時，不會跳出要人按「確定」的視窗', r.stdout.strip() == b'1', (r.stdout + r.stderr).decode('utf-8', 'replace'))


def pc_english():
    """安裝視窗第一頁換成英文"""
    en = Pc('english', FORGE_LANG=''); en.have('git', '2.51.0', 'Program Files/Git/cmd/git.exe'); en.have('blender', '4.2.1', 'Program Files/Blender Foundation/Blender 4.2/blender.exe')
    file = en.d / 'Local' / 'iciici-forge' / 'language.txt'
    to = [{'lang': 'zh-Hant'}, {'lang': 'en'}, {'say': 1}, {'places': 1}]      # 換過去再換回來也要全部換掉
    rc, out = en.window([{'wait': 'start'}, *to, *looks(**HOME), *shot('en-1-first.png'), {'click': 'Let me choose'}, {'wait': 'choose', 'say': 1}, *shot('en-2-choose.png'), {'scroll': 1}, *shot('en-2-choose-end.png'), {'open': 'blender'}, *shot('en-3-menu.png'),
                         {'pick': 'blender', 'how': 'full'}, {'click': 'Portable version for all'}, {'click': 'Next'}, {'wait': 'confirm', 'say': 1}, *shot('en-4-confirm.png'), {'click': 'Cancel'}])
    said = '\n'.join(x for x in out.splitlines() if x.startswith('DRIVE ') and '位置' not in x)
    check('換成英文：第一頁、自己選、確認頁都是英文，沒有剩下中文', 'Install iciici Forge' in said and 'Blender 5.3.1, Godot 4.8' in said and 'DRIVE choose' in said and 'DRIVE confirm' in said and not re.search('[\u3000-\u9fff\uff00-\uffef]', said), out)
    check('語言選單上寫的是語言的名字', re.findall('選單=([^\r\n]*)', out) == ['繁體中文', 'English'], out)
    check('只換語言、沒有安裝：不留下紀錄', rc == 0 and not file.exists(), out)
    rc, out = en.window([{'wait': 'start'}, *to, {'click': 'Install it for me now'}, {'wait': 'work'}, *shot('en-5-installing.png'), {'wait': 'done|error', 'say': 1}, *looks(root=HOME['dir'], tools=HOME['tools']), *shot('en-6-done.png'), {'detail': 1}, *shot('en-6-done-details.png'), {'exit': 1}])
    said = '\n'.join(x for x in out.splitlines() if x.startswith('DRIVE done'))
    check('用英文裝好，記住選的語言，工具接著也用英文', 'iciici Forge is installed, but Claude Code is still missing' in said and file.is_file() and file.read_text('utf-8') == 'en', out)
    r = subprocess.run([str(en.app / '.venv/Scripts/python.exe'), 'orchestrator.py', 'new-project', 'try'], cwd=en.app, capture_output=True, env=en.env)
    got = (r.stdout + r.stderr).decode('utf-8', 'replace')
    check('裝好後用指令也是英文', r.returncode == 0 and 'Created' in got and not re.search('[\u4e00-\u9fff]', got.replace(str(TMP), '')), got)
    rc, out = en.run('-Text', '-Lang', 'en', '-Zip', ZIP, input='\nn\n')
    check('不開視窗也能用 -Lang 換語言', 'Please check. Nothing has been downloaded yet' in out and 'Cancelled. Nothing on your computer was changed.' in out and '繁體中文: install.bat -Text -Lang zh-Hant' in out, out)


def safe(f):
    try:
        f()
    except Exception:
        import traceback
        check(f'{f.__doc__}：測試本身沒有出錯', False, traceback.format_exc()[-2500:])


try:
    before = user_env()
    V1 = tree('v1', '0.1.0')
    zip_py = python_zip(); WEB['/python.zip'] = zip_py
    INFO = release_info('0.1.0', python={'url': BASE + '/python.zip', 'sha256': sha(zip_py), 'inside': 'tools', 'file': 'python.exe'})
    if SHOTS:                                                       # 截圖要看得到真的大小和版本
        INFO['version'] = json.loads((REAL / 'release.json').read_text('utf-8'))['version']
        real = {t['id']: t for t in json.loads((REAL / 'release.json').read_text('utf-8'))['tools']}
        for x in INFO['tools']:
            x.update(version=x['version'] if x['id'] == 'python' else real[x['id']]['version'], mb=real[x['id']]['mb'], disk=real[x['id']]['disk'])
            if x.get('full'):
                x['full']['mb'] = real[x['id']]['full']['mb']
    (V1 / 'release.json').write_text(json.dumps(INFO), 'utf-8')
    ZIP = TMP / 'iciici-forge-0.1.0.zip'; ZIP.write_bytes(pack(V1))
    if SHOTS:
        Path(SHOTS).mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(1 if SHOTS else 3) as ex:              # 截圖是截螢幕，兩個視窗疊在一起會截到別人
        list(ex.map(safe, (pc_some, pc_none, pc_easy, pc_odd, pc_english, pc_fail)))
    check('裝了這麼多次，使用者的環境變數跟一開始完全一樣', user_env() == before, '有變，內容不印出來')
except Exception:
    import traceback
    check('測試本身沒有出錯', False, traceback.format_exc()[-2500:])
finish()
