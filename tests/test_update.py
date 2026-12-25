"""更新（update.py、介面的「工具版本」和「軟體」）的測試：更新前先列出、換軟體、中途斷掉、退回、清舊版，都不能動到使用者的東西。
不連網：GitHub、要下載的軟體和這台電腦裝了什麼都是假的（見 release_kit.py）。約一分鐘。安裝的測試在 test_install.py"""
import re, time, urllib.error, urllib.request
from release_kit import *
import update as U
PC = TMP / 'pc'; os.environ['FORGE_FAKE_PC'] = str(PC)              # 假的電腦：有 Git、Claude Code，沒有 Blender、Godot
put_exe(PC / 'Program Files/Git/cmd/git.exe', 'git', '2.51.0'); put_exe(PC / 'Home/.local/bin/claude.exe', 'claude', '2.1.300')
put_exe(PC / 'payload/blender-setup/Program Files/Blender Foundation/Blender 5.4/blender.exe', 'blender', '5.4.0')
(PC / 'pc.json').write_text(json.dumps({'uninstall': [], 'steam': '', 'env': {}, 'path': []}), 'utf-8')


def why(f, *a, **kw):
    """應該被擋下的動作：回傳原因；沒擋下就是空字串"""
    try:
        f(*a, **kw)
        return ''
    except U.Stop as e:
        return str(e)


def wait_job(get):
    """等介面背景的更新或裝軟體做完，回傳最後的樣子"""
    end = time.time() + 120
    while (s := get())['job']['running'] and time.time() < end:
        time.sleep(0.3)
    return s


def run(d, *a, code=None):
    """用 .venv 外面的 Python 跑 d 的 update.py，跟真的更新視窗一樣。code：先執行的程式（用來模擬中途斷掉）"""
    src = d / '.update' / 'new' / 'update.py' if a[0] == 'apply' else d / 'update.py'
    if code:
        args = ['-c', f'import sys, runpy, importlib.util as I; s = I.spec_from_file_location("upd", {str(src)!r}); U = I.module_from_spec(s); s.loader.exec_module(U)\n{code}\nsys.exit(0 if U.change({a[0]!r}, {str(d)!r}) else 1)']
    else:
        args = ['-I', '-X', 'utf8', str(src), *a, '--root', str(d)]
    r = subprocess.run([sys._base_executable, *args], capture_output=True, stdin=subprocess.DEVNULL, cwd=TMP, timeout=300)
    return r.returncode, (r.stdout + r.stderr).decode('utf-8', 'replace')


try:
    # ---------- 小零件 ----------
    check('版本號比大小照數字，不是照文字', U.number('v0.10.0') > U.number('0.9.9') and U.number('1.0') is None and U.number('v1.0.0-beta') is None)
    bad = ['projects/a.txt', '../a', 'a/../../b', '/etc/x', 'C:/x', 'a\\b', '.venv/x', '.git/config', 'PROJECTS/a', 'projects./a', '.update/x', 'a:b']
    check('新版裡不准有使用者的資料夾、也不准跑到外面', not any(map(U.safe, bad)) and all(map(U.safe, ['gui/a.py', 'a.md', 'docs/圖.png'])), [b for b in bad if U.safe(b)])
    info = U.release(REAL)
    check('release.json：每個程式都寫了官方網址、核對方式、授權', all(t['url'].startswith('https://') and (len(t.get('sha256', '')) == 64 or t['sha256_url'].startswith('https://')) and t['license'] for t in info['tools']))
    orch = (REAL / 'orchestrator.py').read_text('utf-8')
    check('release.json 的 GUT 跟協調器要的版本一樣', re.search(r"GUT_VERSION = '([^']+)'", orch)[1] == next(t['version'] for t in info['tools'] if t['id'] == 'gut'))

    # ---------- 第一次安裝 ----------
    v1 = tree('v1', '0.1.0')
    app = TMP / '我的 forge'
    r = subprocess.run([sys._base_executable, '-I', '-X', 'utf8', str(v1 / 'update.py'), 'install', '--from', str(v1), '--root', str(app), '--yes'], capture_output=True, stdin=subprocess.DEVNULL)
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    soft = lambda d=app, **kw: {x['id']: x for x in U.software(d, **kw)}
    check('不開視窗的安裝：有的用原本的，沒有的用免安裝版，都記下來', {k: (x['state'], x['how']) for k, x in soft().items()} == {'blender': ('ok', 'portable'), 'godot': ('ok', 'portable'), 'claude': ('ok', 'own'), 'git': ('ok', 'own')}, soft())
    check('安裝：檔案、.venv、Godot 都裝好', r.returncode == 0 and photo(app) == photo(v1) and U.venv_python(app).exists() and (TMP / 'tools' / 'godot-4.8' / 'bin' / 'godot.exe').is_file(), out[-1500:])
    check('安裝後沒有留下暫存檔', not list((TMP / 'tools').glob('.new-*')) and not (app / '.update' / 'new').exists() and not (app / '.update' / 'journal.json').exists())
    check('桌面捷徑有建（測試時建在測試資料夾）', (TMP / 'iciici Forge.lnk').is_file() and '已在桌面建立' in out, out[-600:])
    check('剛裝好沒有上一版可以回去', U.back_to(app) == '')
    (TMP / 'full').mkdir(); (TMP / 'full' / 'a.txt').write_text('我的', 'utf-8')
    check('裝到有別的東西的資料夾：拒絕，裡面的東西沒動', '已經有別的東西' in why(U.install, v1, TMP / 'full', True) and os.listdir(TMP / 'full') == ['a.txt'])
    (TMP / 'repo' / '.git').mkdir(parents=True)
    check('用 git 下載的：不更新，說明要用 git pull', 'git pull' in why(U.prepare, TMP / 'repo') and 'git pull' in why(U.install, v1, TMP / 'repo', True))

    # ---------- 免安裝版壞了、完整安裝沒有真的裝 ----------
    v1i = U.release(app); bl, go = (next(t for t in U.wanted(v1i) if t['id'] == i) for i in ('blender', 'godot'))
    exe = U.tool_path(go); Path(f'{exe}.txt').write_text('壞了', 'utf-8')
    U.take(go, {'how': 'portable'}, v1i, lambda s: None, app)
    check('免安裝版的檔案在、但是打不開：重裝會真的重新下載', soft()['godot']['state'] == 'ok' and soft()['godot']['path'] == str(exe), soft()['godot'])
    broken = {**go, 'version': '4.8.9', 'url': BASE + '/bad.zip', 'sha256': sha(d := zipped({'godot-in/bin/godot.exe': FAKE_EXE}))}; WEB['/bad.zip'] = d
    check('下載的打不開：說原因，不記成裝好了', '不能用' in why(U.take, broken, {'how': 'portable'}, v1i, lambda s: None, app) and soft()['godot']['version'] == '4.8', soft()['godot'])
    U.rmtree(TMP / 'tools' / 'godot-4.8.9')
    (PC / 'cancel').write_text('')
    check('選完整安裝、但是關掉了安裝程式：原本的免安裝版還是免安裝版', '沒有裝' in why(U.take, bl, {'how': 'full'}, v1i, lambda s: None, app) and soft()['blender']['how'] == 'portable', soft()['blender'])
    (PC / 'cancel').unlink()
    check('安裝程式說好了、但是沒有裝出東西：不會把免安裝版當成剛裝好的', '沒有裝' in why(U.take, bl, {'how': 'full'}, v1i, lambda s: None, app) and soft()['blender']['how'] == 'portable', soft()['blender'])
    check('查不到核對用的 SHA-256：說原因，不是印出程式錯誤', '查不到' in why(U.checksum, {'sha256_url': BASE + '/none.txt'}, 'x.msi'))
    lost = TMP / 'tools' / 'godot-4.1'; (lost / 'bin').mkdir(parents=True); (lost.parent / '.old-godot-4.0').mkdir()
    note = next(x['note'] for x in U.leftovers(app, {'?': ['隨身碟的遊戲']}) if x['name'] == str(lost)); U.clean(str(lost), app)
    check('有專案的資料夾現在找不到：清舊版前會提醒；之前沒刪乾淨的一起清掉', '「隨身碟的遊戲」' in note and not lost.exists() and not list(lost.parent.glob('.old-*')), note)

    # ---------- Claude Code：能用 claude 指令就是有，不用選也不記位置 ----------
    cl = next(t for t in U.wanted(v1i) if t['id'] == 'claude'); real = PC / 'Home/.local/bin/claude.exe'; away = real.with_name('x.exe'); pcj = PC / 'pc.json'; was = pcj.read_text('utf-8')
    U.patient(real.rename, away); shutil.copy(f'{real}.txt', f'{away}.txt')
    check('沒有 Claude Code：就是沒有，不用選，也不擋安裝和更新', soft()['claude']['state'] == 'none' and U.choose(cl, {'claude': {'how': 'own', 'path': 'x'}}, 'none') == {'how': 'keep'} and not any(t['id'] == 'claude' for t, _ in U.changes(v1i, app)))
    check('不能指定 Claude Code 的位置：說會自己找到', '會自己找到' in why(U.take, cl, {'how': 'own', 'path': str(away)}, v1i, lambda s: None, app))
    put_exe(PC / 'npm/claude.exe', 'claude', '2.1.301'); pcj.write_text(json.dumps({**json.loads(was), 'path': [str(PC / 'npm')]}), 'utf-8')
    env = {'PATH': os.environ['PATH']}; U.use_installed(env, app)
    check('剛裝好、程式自己的 PATH 還沒更新：讀 Windows 的設定就找得到，也叫得起來', soft()['claude']['version'] == '2.1.301' and shutil.which('claude', path=env['PATH']).lower() == str(PC / 'npm/claude.exe').lower(), (soft()['claude'], env))
    pcj.write_text(was, 'utf-8'); d = U.records(); d['tools']['claude'] = {'how': 'own', 'path': str(away), 'version': '2.1.300'}; d['last']['claude'] = 'own'; U.save(U.SOFT, d)
    kept = soft()['claude']; d['tools']['claude']['path'] = str(PC / 'gone.exe'); U.save(U.SOFT, d); gone = soft()['claude']
    check('0.1.0 記過的位置：還在就能用，不在了就當成沒有', (kept['state'], kept['path'], gone['state'], gone['path']) == ('ok', str(away), 'none', ''), (kept, gone))
    d['tools'].pop('claude'); d['last'].pop('claude'); U.save(U.SOFT, d); U.patient(away.rename, real)

    # ---------- 缺好幾個軟體時，合起來說能做什麼 ----------
    four, need = ('blender', 'godot', 'git', 'claude'), {j['name']: set(j['need']) for j in v1i['jobs']}
    bad = []
    for n in range(16):
        miss = {x for i, x in enumerate(four) if n >> i & 1}; a = U.able(v1i, miss)
        no, yes = [set(filter(None, a[k].replace('（模型先用方塊代替）', '').split('、'))) for k in ('no', 'yes')]
        if no & yes or no | yes != set(need) or any((need[x] & miss != set()) != (x in no) for x in need) or ('方塊' in a['yes']) != (miss == {'blender'}):
            bad.append((miss, a))
    check('十六種缺法：每件事只會說「不能」或「可以」其中一邊，沒有漏掉、沒有矛盾', not bad, bad)
    lone = {t['id']: t['less'] for t in U.wanted(v1i)}
    check('選單裡單獨一個軟體的說明，跟合起來算的一致，也不說「可以」', lone == {x: '不能' + U.able(v1i, {x})['no'] for x in four}, lone)

    # ---------- 找得到裝好的程式 ----------
    env = {'PATH': os.environ['PATH'], 'GODOT': '別的'}
    U.use_installed(env, app)
    check('工具找得到安裝程式裝的 Godot', env['GODOT'] == str(TMP / 'tools' / 'godot-4.8' / 'bin' / 'godot.exe'), env['GODOT'])
    gut = next(t for t in info['tools'] if t['id'] == 'gut')
    g = TMP / 'gut'; g.mkdir(); (g / 'plugin.cfg').write_text('[plugin]\nversion="9.7.1"\n', 'utf-8')
    os.environ['GUT_DIR'] = str(g); ok = U.own_copy(gut)
    (g / 'plugin.cfg').write_text('[plugin]\nversion="9.0.0"\n', 'utf-8'); old = U.own_copy(gut); os.environ.pop('GUT_DIR')
    check('使用者自己裝好、版本對的就沿用；版本不對就另外裝', ok == str(g) and old is None, (ok, old))

    # ---------- 使用者的東西 ----------
    game = app / 'projects' / 'g'; (game / 'models').mkdir(parents=True)
    for f, t in {'flow.config.json': '{"max_rounds": 9}', 'TASK.md': '我的任務', 'models/a.glb': 'x' * 5000}.items():
        (game / f).write_text(t, 'utf-8')
    (app / 'my-notes.txt').write_text('自己放的', 'utf-8')
    (app / 'agents' / 'dev.md').write_text('我改過的', 'utf-8')
    mine = photo(app)

    # ---------- 找新版 ----------
    check('還沒發布過：說得出來，不出錯', U.check(app)['error'] == '還沒有發布過任何版本')
    v2 = tree('v2', '0.2.0', blender='5.4.0', more={'new-only.md': '新版才有', 'agents/dev.md': '新版的', 'gui/extra/deep.txt': 'x'}, drop=['old-only.md'], req='v2', godot='4.9')
    publish(v2, '0.2.0')
    d = U.check(app)
    check('找得到新版和說明', U.newer(app, d)['version'] == '0.2.0' and '改了' in d['latest']['notes'] and not d['error'], d)
    pre = U.preview(app); ch = {x['id']: x for x in pre['change']}
    check('更新前先列出：哪些要換、從哪一版到哪一版、上次怎麼裝的，還沒有下載任何東西', {k: (x['was'], x['need'], x['last']) for k, x in ch.items()} == {'godot': ('4.8', '4.9', 'portable'), 'blender': ('5.3', '5.4', 'portable')}
          and [x['name'] for x in pre['same']] == ['Claude Code', 'Git'] and pre['fixed'] == [] and all(x['options'][x['default']]['how'] == 'portable' for x in ch.values()) and not (TMP / 'tools' / 'godot-4.9').exists(), pre)
    real, U.fetch = U.fetch, lambda url: (U.save(U.STATE, {**(U.load(U.STATE) or {}), 'auto': False}), real(url))[1]
    U.check(app); U.fetch = real
    check('查新版的途中關掉「每天自動看一次」：查完還是關的', U.load(U.STATE).get('auto') is False, U.load(U.STATE)); U.save(U.STATE, {**U.load(U.STATE), 'auto': True})
    publish(v1, '0.1.0'); check('一樣的版本不算新版', U.newer(app, U.check(app)) is None and '最新版' in why(U.prepare, app))

    # ---------- 準備 ----------
    publish(v2, '0.2.0', digest='sha256:' + '0' * 64)
    check('下載的內容不對：不更新', 'SHA-256 不符' in why(U.prepare, app) and photo(app) == mine)
    publish(v2, '0.2.0', digest='')
    check('GitHub 沒給 SHA-256：不更新', '沒有提供' in why(U.prepare, app))
    publish(v2, '0.3.0', tag='v0.3.0')
    check('內容跟標示的版本不一樣：不更新', '不一樣' in why(U.prepare, app))
    publish(zipped({'iciici-forge/release.json': '{}', 'iciici-forge/projects/g/TASK.md': '壞'}), '0.2.0')
    check('新版想寫進 projects/：拒絕', '不該有的檔案' in why(U.prepare, app) and photo(app) == mine)
    publish(v2, '0.2.0')
    lock = app / 'projects' / '.lock'
    sys.path.insert(0, str(app)); import orchestrator as O; sys.path.remove(str(app))
    with O.JobLock('model axe', 'g'):
        check('有工作在跑：不更新，說是哪個工作', 'model axe' in why(U.prepare, app))
    last = U.records(); U.save(U.SOFT, {**last, 'last': {}})
    text = why(U.prepare, app); U.save(U.SOFT, last)
    check('要換的軟體沒有選裝法、也沒有上次的紀錄：停下來問，不自己決定', 'Blender' in text and 'Godot' in text and photo(app) == mine and not (TMP / 'tools' / 'godot-4.9').exists(), text)
    lines = []
    U.prepare(app, lines.append, {'blender': {'how': 'full'}})
    check('Blender 這次改選完整安裝：打開官方安裝程式，記住裝在哪裡；Godot 照上次的裝法', U.records()['tools'].get('blender 5.4', {}).get('how') == 'full' and U.records()['tools'].get('godot 4.9', {}).get('how') == 'portable', U.records())
    rc, out = run(app, 'prepare')
    check('用指令準備更新：成功時回傳碼是 0', rc == 0 and '準備好了' in out, (rc, out[-600:]))
    env = {'PATH': os.environ['PATH']}; U.use_installed(env, app)
    check('準備好之後、換上去之前：用的還是舊的 Godot 和 Blender', '4.8' in env['GODOT'] and '5.3' in env['BLENDER'], env)
    check('準備好新版：下載、解開、裝新的 Godot，現在這一版完全沒動', photo(app) == mine and (app / '.update' / 'ready.json').exists() and (TMP / 'tools' / 'godot-4.9').is_dir() and not lock.exists(), lines)
    check('套件清單變了，就先建好新的 .venv', U.venv_python(app / '.update' / 'new').exists())
    ready = TMP / 'ready'; shutil.copytree(app / '.update', ready, symlinks=True)      # 之後要從「準備好了」重來好幾次

    def again():
        U.rmtree(app / '.update'); shutil.copytree(ready, app / '.update', symlinks=True)

    # ---------- 中途斷掉、新版壞掉 ----------
    n = len(U.listing(app / '.update' / 'new'))
    cuts = {'剛開始換檔案': 'U.put', '刪舊檔案': 'U.drop', '換 .venv': 'U.patient', '試跑': 'U.subprocess.run'}
    for label, f in cuts.items():
        cond = {'U.put': f'k[0] == {n // 2}', 'U.drop': 'True', 'U.patient': "a[0] is U.os.rename and str(a[2]).endswith('.venv') and 'old' not in str(a[2])", 'U.subprocess.run': "'selftest' in a[0]"}[f]
        rc, out = run(app, 'apply', code=f'import os\nreal = {f}; k = [0]\ndef cut(*a, **kw):\n    k[0] += 1\n    if {cond}: os._exit(9)\n    return real(*a, **kw)\n{f} = cut')
        half = photo(app) != mine
        rc2, out2 = run(app, 'repair')
        check(f'{label}的時候斷電：下次改回原本的版本，一個檔案都沒少', rc == 9 and half and rc2 == 0 and photo(app) == mine and U.venv_python(app).exists() and U.installed(app)['version'] == '0.1.0', (rc, half, rc2, out[-600:], out2[-600:]))
        again()
    s = subprocess.run([sys._base_executable, '-c', f"import sys; sys.path.insert(0, {str(app)!r}); import update as U; print(U.startup()[0] or 'ok'); U.save(U.ROOT / '.update' / 'journal.json', {{}}); (U.ROOT / '.update' / 'running').touch(); print(U.startup()[0])\nwith U.Only(U.ROOT): print(U.startup()[0])"], capture_output=True, text=True)
    check('介面啟動時分得出：可以開、上次更新中斷了、正在更新', s.stdout.split() == ['ok', 'broken', 'busy'], s.stdout + s.stderr)
    again()
    p = app / '.update' / 'new' / 'gui' / 'server.py'; p.write_text(p.read_text('utf-8') + '\nraise RuntimeError("新版壞了")\n', 'utf-8')
    rc, out = run(app, 'apply')
    check('新版跑不起來：自動改回舊版，說得出原因', rc == 1 and '新版壞了' in out and photo(app) == mine and subprocess.run([str(U.venv_python(app)), '-c', '']).returncode == 0, out[-1500:])
    check('失敗之後要重新準備，不會拿用過的再換一次', not (app / '.update' / 'ready.json').exists())
    again()

    # ---------- 正在用的時候 ----------
    with U.Only(app):
        rc, out = run(app, 'apply')
        check('兩個更新視窗同時開：第二個停下', rc == 1 and '另一個視窗正在更新' in out and photo(app) == mine, out)
    if True:
        p = subprocess.Popen([str(U.venv_python(app)), '-c', 'import time; time.sleep(60)'])
        time.sleep(2)
        check('介面還開著：說得出來', U.in_use(app) and '還有 iciici Forge' in why(U.wait_idle, app, 1, lambda _: 0))
        subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True); p.wait()
        check('關掉就可以了', U.wait_idle(app, 10, lambda _: 0) is None)

    # ---------- 更新 ----------
    rc, out = run(app, 'apply')
    now = photo(app)
    check('更新：新檔案有了、舊檔案拿掉了', rc == 0 and {k: v for k, v in now.items() if k in photo(v2)} == photo(v2) and 'old-only.md' not in now and U.installed(app)['version'] == '0.2.0', out[-1500:])
    own = [k for k in mine if k.startswith('projects/') or k == 'my-notes.txt']
    old = {x['title']: x for x in U.leftovers(app, {'godot 4.8': ['搬木箱']})}
    check('更新後留下來的舊版：列得出來；還有遊戲在用的不能清', set(old) == {'Blender 5.3.1', 'Godot 4.8'} and old['Godot 4.8']['busy'] == ['搬木箱'] and '搬木箱' in old['Godot 4.8']['note'] and not old['Blender 5.3.1']['busy'], old)
    outside = PC / 'Program Files/Blender Foundation/Blender 5.4'
    bad = [why(U.clean, n, app, {'godot 4.8': ['搬木箱']}) for n in (old['Godot 4.8']['name'], str(outside), str(TMP / 'tools'), str(app / 'projects'))]
    check('只清得掉列出來的：在用的、自己裝的、別的資料夾都拒絕', all(bad) and (TMP / 'tools' / 'godot-4.8').is_dir() and outside.is_dir() and game.is_dir(), bad)
    check('你的專案、設定、自己放的檔案都沒動', len(own) == 4 and all(now.get(k) == mine[k] for k in own), own)
    kept = list((app / '.update' / 'kept').rglob('dev.md'))
    check('你改過的工具檔案：換成新版，原本的另存一份', len(kept) == 1 and kept[0].read_text('utf-8') == '我改過的' and (app / 'agents' / 'dev.md').read_text('utf-8') == '新版的', kept)
    res = U.load(U.RESULT)
    check('結果寫下來給介面看', res and res['ok'] and '0.1.0' in res['text'] and '0.2.0' in res['text'] and res['kept'], res)
    env = {'PATH': os.environ['PATH']}; U.use_installed(env, app)
    check('新版用新的 Godot，舊的還留著', '4.9' in env['GODOT'] and (TMP / 'tools' / 'godot-4.8').is_dir())

    U.clean(old['Blender 5.3.1']['name'], app, {})
    check('清掉一個舊版：只少了那一個', not (TMP / 'tools' / 'blender-5.3.1').exists() and (TMP / 'tools' / 'godot-4.8').is_dir() and [x['title'] for x in U.leftovers(app, {})] == ['Godot 4.8'], U.leftovers(app, {}))

    # ---------- 回到上一版 ----------
    whole = TMP / 'whole'; shutil.copytree(app, whole, symlinks=True)
    rc, out = run(whole, 'rollback', code='import os\nreal = U.put; k = [0]\ndef cut(*a):\n    k[0] += 1\n    if k[0] == 3: os._exit(9)\n    return real(*a)\nU.put = cut')
    rc2, out2 = run(whole, 'repair')
    check('回到上一版的途中斷電：下次打開會接著改完，不會新舊混在一起', rc == 9 and rc2 == 0 and photo(whole) == mine and U.installed(whole)['version'] == '0.1.0', (rc, rc2, out2[-900:]))
    U.rmtree(whole)
    (game / 'TASK.md').write_text('更新後又改了', 'utf-8')
    rc, out = run(app, 'rollback')
    want = {**mine, 'projects/g/TASK.md': sha('更新後又改了'.encode())}
    check('回到上一版：工具跟更新前一模一樣（包含你改過的），專案保持現在的內容', rc == 0 and photo(app) == want and U.venv_python(app).exists() and U.release(app)['version'] == '0.1.0', out[-1500:])
    env = {'PATH': os.environ['PATH']}; U.use_installed(env, app)
    check('舊版要的 Blender 已經清掉了：回到上一版時會再下載回來', '5.3' in env.get('BLENDER', '') and Path(env['BLENDER']).is_file(), env.get('BLENDER'))
    check('舊版用舊的 Godot；只能退一次', '4.8' in env['GODOT'] and U.back_to(app) == '' and run(app, 'rollback')[0] == 1)

    # ---------- 重新安裝＝修復 ----------
    (app / 'orchestrator.py').write_text('壞掉 (', 'utf-8'); U.rmtree(app / '.venv')
    r = subprocess.run([sys._base_executable, '-I', '-X', 'utf8', str(v1 / 'update.py'), 'install', '--from', str(v1), '--root', str(app), '--yes'], capture_output=True, stdin=subprocess.DEVNULL)
    check('檔案壞了、.venv 不見了：重新執行安裝就修好，專案沒動', r.returncode == 0 and (app / 'orchestrator.py').read_bytes() == (v1 / 'orchestrator.py').read_bytes() and U.venv_python(app).exists()
          and photo(app)['projects/g/TASK.md'] == want['projects/g/TASK.md'], (r.stdout + r.stderr).decode('utf-8', 'replace')[-1500:])

    # ---------- 介面 ----------
    srv = subprocess.Popen([str(U.venv_python(app)), str(app / 'gui' / 'server.py'), '--no-browser', '--port', '8890'], cwd=app, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', stdin=subprocess.DEVNULL)
    try:
        url = srv.stdout.readline().split('：')[1].strip()
        threading.Thread(target=srv.stdout.read, daemon=True).start()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        token = re.search(r"TOKEN = '([^']+)'", opener.open(url, timeout=20).read().decode())[1]

        def api(body=None, path='update'):
            q = urllib.request.Request(url + 'api/' + path, None if body is None else json.dumps(body).encode(), {'X-Token': token, 'Content-Type': 'application/json'})
            try:
                return json.loads(opener.open(q, timeout=60).read())
            except urllib.error.HTTPError as e:
                return json.loads(e.read())
        st = api({'do': 'check'})
        check('介面：看得到現在的版本和新版', st['version'] == '0.1.0' and st['newer'] and st['newer']['version'] == '0.2.0' and st['result'], st)
        check('介面：還沒準備好不能換', '還沒有準備好' in api({'do': 'apply'}).get('error', ''))
        api({'do': 'auto', 'on': False}); check('介面：可以關掉每天檢查', api()['auto'] is False and U.load(U.STATE)['auto'] is False)
        pre = api({'do': 'preview'})
        check('介面：更新前先列出要換什麼（新版要的已經有了，就不用再換）', pre.get('version') == '0.2.0' and [x['name'] for x in pre['same']] == ['Blender', 'Godot', 'Claude Code', 'Git'] and pre['change'] == [], pre)
        api({'do': 'prepare', 'choices': {}})
        end = time.time() + 120
        while api()['job']['running'] and time.time() < end:
            time.sleep(0.5)
        st = api()
        check('介面：下載並準備好新版', st['ready'] == '0.2.0' and not st['job']['error'] and st['job']['log'], st['job'])
        done = lambda: wait_job(lambda: api(path='software'))
        s = done(); by = {x['id']: x for x in s['soft']}
        check('介面的「軟體」：四個都正常，看得到怎麼裝的、在哪裡', [x['name'] for x in s['soft']] == ['Blender', 'Godot', 'Claude Code', 'Git'] and all(x['state'] == 'ok' and x['place'] for x in s['soft']), s)
        opts = {x['id']: x for x in api({'do': 'options'}, 'software')['soft']}
        check('介面：可以換的裝法列得出來', [o['how'] for o in opts['blender']['options']][-3:] == ['full', 'portable', 'skip'] or 'full' in [o['how'] for o in opts['blender']['options']], opts['blender'])
        check('介面：Claude Code 不能選位置', '不用選' in api({'do': 'set', 'id': 'claude', 'how': 'own', 'path': str(PC / 'Home/.local/bin/claude.exe')}, 'software').get('error', ''))
        fine = put_exe(PC / '別的位置/godot.exe', 'godot', '4.8.1'); wrong = put_exe(PC / '別的位置/old.exe', 'godot', '4.2')
        api({'do': 'set', 'id': 'godot', 'how': 'own', 'path': str(wrong)}, 'software'); s = done()
        check('介面：自己指定的版本不合，不換，說得出原因', '4.2' in s['job']['error'] and {x['id']: x['path'] for x in s['soft']}['godot'] == by['godot']['path'], s['job'])
        api({'do': 'set', 'id': 'godot', 'how': 'own', 'path': str(fine)}, 'software'); s = done(); now = {x['id']: x for x in s['soft']}['godot']
        check('介面：換成自己裝的 Godot；原本下載的變成可以清掉的舊版', not s['job']['error'] and (now['how'], now['path']) == ('own', str(fine)) and 'Godot 4.8' in [x['title'] for x in s['old']], s)
        api({'do': 'clean', 'name': str(fine.parent)}, 'software')
        x = next(x for x in s['old'] if x['title'] == 'Godot 4.8'); s = api({'do': 'clean', 'name': x['name']}, 'software')
        check('介面：清得掉舊版，自己裝的不會被清', fine.is_file() and not (TMP / 'tools' / 'godot-4.8').exists() and 'Godot 4.8' not in [x['title'] for x in s['old']], s)
        U.patient(fine.unlink); s = api(path='software'); lost = {x['id']: x for x in s['soft']}['godot']
        check('介面：軟體被搬走了，說得出原本在哪裡', lost['state'] == 'lost' and '別的位置' in lost['place'], lost)
        api({'do': 'set', 'id': 'godot', 'how': 'portable'}, 'software'); s = done()
        check('介面：重新安裝就好了', {x['id']: x['state'] for x in s['soft']}['godot'] == 'ok' and (TMP / 'tools' / 'godot-4.8').is_dir(), s)
        api({'do': 'seen'}); check('介面：結果看過就不再顯示', api()['result'] is None)
    finally:
        srv.kill(); srv.wait()
        subprocess.run(['taskkill', '/T', '/F', '/PID', str(srv.pid)], capture_output=True)
except Exception:
    import traceback
    check('測試本身沒有出錯', False, traceback.format_exc()[-2500:])
finish()
