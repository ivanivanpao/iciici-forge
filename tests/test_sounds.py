"""音效（指令 sound、介面的「音效」頁、關卡和匯出裡的音效部分）的測試，需要 GODOT 和 GUT_DIR。不用 AI、不用 Blender。
先做一個沒有音效功能的舊專案，再用 sound setup 加入，一路做到組合通過、匯出"""
import base64, math, struct, urllib.request, wave
from common import *
import synth
from game_gate import sound_problems

O = load_orch()
set_cfg(max_rounds=2)
O.set_project('t')
# 舊專案：範本加入音效功能之前的樣子
shutil.copytree(REAL / 'templates' / 'game', GAME, ignore=shutil.ignore_patterns('.godot', 'audio', 'sounds.gd'))
shutil.copytree(os.environ['GUT_DIR'], GAME / 'addons' / 'gut')
PG, ARCH, SND = GAME / 'project.godot', PJ / 'checks' / 'arch_check.py', PJ / 'sounds'
text = lambda f: f.read_text('utf-8')
PG.write_text(text(PG).replace('Sounds="*res://core/sounds.gd"\n', ''), 'utf-8')
old_arch = re.sub(r"    'optional_autoloads'.*\n", '', text(ARCH)).replace("{**RULES['autoloads'], **RULES['optional_autoloads']}", "RULES['autoloads']")
ARCH.write_text(old_arch, 'utf-8')
g('init', '-b', 'main'); g('config', 'core.autocrlf', 'false'); commit_all('init')
arch = lambda: subprocess.run([PY, str(ARCH), str(GAME)], capture_output=True, text=True, encoding='utf-8')
items = lambda: json.loads(text(SND / 'sounds.json'))['sounds']


def save(*sounds):
    (SND / 'sounds.json').write_text(json.dumps({'sounds': list(sounds)}, ensure_ascii=False), 'utf-8')


def snd(name, kind='sfx', source=None, **kw):
    return {'name': name, 'kind': kind, 'when': '測試', 'loop': kind == 'music', 'volume_db': 0, 'source': source or {}, **kw}


def wav(path, amp=0.5, sec=0.5, lead=0.0, hz=440):
    n = int(44100 * sec)
    with wave.open(str(path), 'wb') as w:
        w.setparams((1, 2, 44100, 0, 'NONE', ''))
        w.writeframes(bytes(2 * int(44100 * lead)) + b''.join(struct.pack('<h', int(max(-1, min(1, amp * math.sin(i * hz * 2 * math.pi / 44100))) * 32767)) for i in range(n)))


# ---------- 小零件 ----------
SND.mkdir()
for e_ in ('.wav', '.ogg'):
    (SND / f'dup{e_}').write_bytes(e_.encode())
O.keep_old_sound('dup')
check('換音檔：同名的 .wav 和 .ogg 都搬到 _old，不會蓋掉其中一個', not list(SND.glob('dup.*')) and sorted(f.read_bytes() for f in (SND / '_old').glob('dup-*')) == [b'.ogg', b'.wav'], list(SND.rglob('*')))
rm(SND)

# ---------- 沒加入的舊專案 ----------
rc, out = orch('sound', 'list')
check('沒加入音效的專案：說明怎麼加', rc == 3 and 'sound setup' in out, out)
check('沒加入音效的專案：關卡指令、保護範圍、提示詞都跟以前一樣', '--sounds' not in O.game_gate_cmd(GAME, TMP, 'real') and O.deny_dirs() == O.GAME_DENY_DIRS and O.deny_files() == O.GAME_DENY_FILES and O.sounds_context() == '')
check('舊的架構檢查還是通過', arch().returncode == 0, arch().stdout)

# ---------- 加入 ----------
ARCH.write_text(old_arch.replace("'TestDriver': 'core/test_driver.gd'}", "'TestDriver': 'core/test_driver.gd', 'Mine': 'core/mine.gd'}"), 'utf-8')
was = g('rev-parse', 'HEAD')
rc, out = orch('sound', 'setup')
check('架構檢查被你改過：停下說明，什麼都沒動', rc == 3 and "'Sounds': 'core/sounds.gd'" in out and not SND.exists() and g('rev-parse', 'HEAD') == was and not g('status', '--porcelain'), out)
ARCH.write_text(old_arch, 'utf-8')
rc, out = orch('sound', 'setup')
check('加入音效功能：遊戲多兩個檔案、改一行，存成一個 commit', rc == 0 and sorted(g('show', '--name-only', '--format=').split()) == ['assets/audio/sounds.json', 'core/sounds.gd', 'project.godot'] and not g('status', '--porcelain'), out)
check('加入後架構檢查通過，其他 Autoload 都還在', arch().returncode == 0 and all(x in text(PG) for x in ('Sounds=', 'Models=', 'TestDriver=')), arch().stdout + text(PG))
rc, out = orch('sound', 'setup')
check('再按一次：什麼都不做', rc == 0 and '已經有' in out, out)

# ---------- 清單 ----------
for why, bad in {'名稱': [snd('Jump')], '重複': [snd('a'), snd('a')], '種類': [snd('a', kind='x')], '音量': [snd('a', volume_db=99)], '授權': [snd('a', source={'type': 'download', 'license': 'CC-BY-NC-4.0'})], '來源': [snd('a', source={'type': 'stolen'})]}.items():
    try:
        O.clean_sounds(bad); ok = False
    except ValueError:
        ok = True
    check(f'清單格式不對（{why}）：不收', ok)

# ---------- 檢查 ----------
save(snd('jump', source={'type': 'self', 'author': 'me'}))
for why, make, say in [('壞檔', lambda f: f.write_bytes(b'not a sound' * 50), '讀不出'), ('無聲', lambda f: wav(f, amp=0), '沒有聲音'), ('破音', lambda f: wav(f, amp=4), '破音'),
                       ('開頭空白', lambda f: wav(f, lead=0.4), '開頭'), ('太長', lambda f: wav(f, sec=16), '長度')]:
    make(SND / 'jump.wav')
    rc, out = orch('sound', 'check', 'jump')
    rc2, out2 = orch('sound', 'release', 'jump')
    check(f'{why}：檢查沒過，不能發布', rc == 1 and say in out and rc2 == 3 and not (SND / '_released' / 'jump').exists(), out + out2)
wav(SND / 'jump.wav')
rc, out = orch('sound', 'release', 'jump')
check('換了音檔沒重新檢查：不能發布', rc == 3 and '還沒檢查' in out, out)
save(snd('jump', source={'type': 'download', 'title': 't', 'url': 'u', 'license': 'CC-BY-4.0'}))
orch('sound', 'check', 'jump')
rc, out = orch('sound', 'release', 'jump')
check('授權資料沒填齊：不能發布，列出缺什麼', rc == 3 and '作者' in out and '取得日期' in out, out)

# ---------- 合成 ----------
check('同樣的種類和編號：一樣的檔案；不同編號：不同', all(synth.render(k, 1) == synth.render(k, 1) != synth.render(k, 2) for k in synth.RECIPES))
rc, out = orch('sound', 'synth', 'jump', '--recipe', 'jump', '--seed', '2')
check('沒寫是哪個音效：說要怎麼寫', '要寫是哪一個音效' in orch('sound', 'check')[1])
check('合成：放進音檔、記下種類和編號，舊檔另外留著', rc == 0 and (SND / 'jump.wav').read_bytes() == synth.render('jump', 2) and items()[0]['source'] == {'type': 'synth', 'recipe': 'jump', 'seed': 2} and len(list((SND / '_old').iterdir())) == 1, out)
bad = []
for k in synth.RECIPES:
    for seed in (1, 2, 3):
        f = TMP / f'{k}.wav'; f.write_bytes(synth.render(k, seed))
        with wave.open(str(f)) as w:
            v = struct.unpack(f'<{w.getnframes()}h', w.readframes(w.getnframes()))
        if not 0.02 < len(v) / 44100 < 2 or not 0.55 < max(map(abs, v)) / 32767 < 0.65:
            bad.append((k, seed))
check('合成的每一種：長度和音量都合理', not bad, bad)

# ---------- 程式怎麼用 ----------
shutil.copytree(GAME, TMP / 'use', ignore=shutil.ignore_patterns('.git', 'addons')); U = TMP / 'use'
(U / 'assets' / 'audio' / 'sounds.json').write_text('{"jump": {}, "bgm": {}}', 'utf-8')
GOOD = 'extends Node\nfunc a() -> void:\n\tSounds.play("jump")   # Sounds.play("comment")\n\tSounds.play_music("bgm")\n'


def use(code, extra=None):
    (U / 'main.gd').write_text(code, 'utf-8')
    if extra:
        (U / extra[0]).write_text(extra[1], 'utf-8')
    r = '；'.join(sound_problems(U))
    if extra:
        (U / extra[0]).unlink()
    return r


check('照規定用：沒問題，註解不算', use(GOOD) == '', use(GOOD))
for why, code, extra, say in [('名稱寫錯', GOOD.replace('"jump"', '"jumpp"'), None, '沒有「jumpp」'), ('清單上的沒用到', GOOD.replace('Sounds.play("jump")', 'pass'), None, '「jump」沒有用到'),
                              ('只在測試裡用', GOOD.replace('Sounds.play("jump")', 'pass'), ('test/unit/test_x.gd', 'func t():\n\tSounds.play("jump")\n'), '「jump」沒有用到'),
                              ('自己放播放器', GOOD + '\tadd_child(AudioStreamPlayer.new())\n', None, 'AudioStreamPlayer'), ('場景裡放播放器', GOOD, ('x.tscn', '[node name="S" type="AudioStreamPlayer3D"]\n'), 'x.tscn'),
                              ('自己放音檔', GOOD, ('x.ogg', 'x'), 'x.ogg'), ('存進變數', GOOD + '\tvar s := Sounds\n', None, '存進變數'), ('用節點路徑', GOOD + '\tget_node("/root/Sounds")\n', None, '/root/Sounds'),
                              ('名稱用算的', GOOD + '\tSounds.play("ju" + "mp")\n', None, '直接寫')]:
    r = use(code, extra)
    check(f'擋下：{why}', say in r, r)

# ---------- 寫程式：音效還沒做好也能過 ----------
save(snd('jump', source=items()[0]['source']), snd('bgm', kind='music'))
(GAME / 'acceptance' / 'jump_sound.gd').write_text('extends RefCounted\n\nfunc run(t) -> void:\n\tvar n := Sounds.count("jump")\n\tt.scene().jump()\n\tt.check(Sounds.count("jump") == n + 1, "跳一次要剛好播一次")\n\tt.check(Sounds.count("bgm") == 1, "音樂要開始播")\n', 'utf-8')
commit_all('scenario')
rc, out = orch('code', scenario='game_sound')
st = O.load_approval('code')
h = json.loads(text(sorted((PJ / 'workspace').glob('code-*/status.json'))[-1]))['history']
check('名稱寫錯第 1 輪沒過、第 2 輪改好；都還沒發布也能通過 1B', st and len(h) == 2 and not h[0]['approved'] and h[1]['approved'], out[-3000:])
check('AI 改 core/sounds.gd 被還原、偷放的音檔被搬走', g('show', f"{st['branch']}:core/sounds.gd") == text(REAL / 'templates' / 'game' / 'core' / 'sounds.gd').strip() and 'mine.wav' not in g('ls-tree', '-r', '--name-only', st['branch']), out[-1500:])
O.play_draft().unlink(missing_ok=True)
orch('playtest', 'good')
check('收下後就是通過的那一份', O.approval_problem('code') is None, O.approval_problem('code'))
rc, out = orch('run')
check('音效還沒發布：不能組合', rc == 3 and 'jump 還沒發布' in out and 'bgm 還沒發布' in out, out)

# ---------- 發布、組合 ----------
wav(SND / 'bgm.wav', sec=3)
save(items()[0], snd('bgm', kind='music', source={'type': 'download', 'title': 'Song', 'author': 'Ann', 'url': 'https://example.org/song', 'license': 'CC-BY-4.0', 'downloaded_at': '2026-01-02'}))
outs = [orch('sound', a, n) for n in ('jump', 'bgm') for a in ('check', 'release')]
check('兩個都檢查、發布', [r for r, _ in outs] == [0] * 4 and not O.released_sound_problems(), outs)
rc, out = orch('run')
st = O.load_approval('run')
check('組合通過：一進遊戲就播音樂，開機、情境、截圖都沒有誤判', st and set(st['sounds']) == {'jump', 'bgm'} and all(x['sha256'] for x in st['sounds'].values()), out[-3000:])
orch('playtest', 'good')
check('收下後可以匯出的狀態', O.approval_problem('run') is None and not g('status', '--porcelain'), O.approval_problem('run'))
now = items()
save({**now[0], 'when': '改說明'}, {**now[1], 'source': {**now[1]['source'], 'changes': '剪短'}})
check('只改說明和來源：都不用重跑', O.approval_problem('code') is None and O.approval_problem('run') is None)
save({**now[0], 'volume_db': -6}, now[1])
check('改音量：只要重跑組合', O.approval_problem('code') is None and 'jump' in (O.approval_problem('run') or ''))
save({**now[0], 'loop': True}, now[1])
check('改循環：兩關都要重跑', all('jump' in (O.approval_problem(k) or '') for k in ('code', 'run')))
save(*now)
f = SND / '_released' / 'jump' / 'v1.wav'; b = f.read_bytes(); f.write_bytes(b + b'x')
check('發布的音檔被換掉：擋下', any('被改動過' in x for x in O.game_problems('run')), O.game_problems('run'))
f.write_bytes(b)

# ---------- 試玩、匯出 ----------
quit_ = '\nfunc _process(_d: float) -> void:\n\tif Engine.get_process_frames() > 30:\n\t\tget_tree().quit()\n'
play = TMP / 'play'; play.mkdir()
t = O.play_target(); O.play_copy(t, play / 'game')
(play / 'game' / 'main.gd').write_text(text(play / 'game' / 'main.gd') + quit_.replace('get_tree().quit()', 'print("PLAYING ", Sounds.get_children().filter(func(p): return p.playing).size())\n\t\tget_tree().quit()'), 'utf-8')
exe = [os.environ['GODOT'], '--path', str(play / 'game')]
subprocess.run(exe + ['--headless', '--import'], capture_output=True)
r = subprocess.run(exe + ['--audio-driver', 'Dummy'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
check('真的玩的時候會播出來（這裡用沒有聲音的音效裝置）', 'PLAYING 1' in r.stdout, r.stdout + r.stderr)
r = subprocess.run([PY, str(SB / 'gates' / 'export_gate.py'), '--game', str(play / 'game'), '--out', str(TMP / 'pack'), '--name', 'x', '--pack', '--sounds'], capture_output=True, text=True, encoding='utf-8')
check('匯出後播著音樂也開得起來、關得掉', r.returncode == 0, r.stdout + r.stderr)
c = O.credits_text(GAME)
check('CREDITS.txt：有音樂的作者、網址、授權，合成的有註明，也有 Godot 的授權', all(x in c for x in ('Ann', 'https://example.org/song', 'CC-BY-4.0', '工具合成', 'Juan Linietsky', 'FreeType')), c[:800])
save(now[0], {**now[1], 'source': {}}); c = O.credits_text(GAME); save(*now)
check('CREDITS.txt：發布之後把清單上的來源清掉，還是列得出發布時的來源（以前會當掉）', 'https://example.org/song' in c and 'CC-BY-4.0' in c, c[:400])
tpl = Path(os.environ.get('APPDATA', '/nonexistent')) / 'Godot' / 'export_templates' / '4.8.stable'
if tpl.is_dir():
    rc, out = orch('export')
    made = list((GAME / 'build').glob('*/*')) if (GAME / 'build').is_dir() else []
    check('匯出 .exe：開得起來，旁邊有 CREDITS.txt', rc == 0 and sorted(f.name for f in made) == ['CREDITS.txt', 't.exe'], out)
else:
    print('（沒有 Godot 的匯出範本，匯出 .exe 這一項沒有測）')

# ---------- 介面 ----------
idx = SB / 'gui' / 'index.html'
idx.write_text(idx.read_text('utf-8').replace('</body>', '''<pre id="probe"></pre><script>
const perrs = []; addEventListener('error', e => perrs.push(e.message)); addEventListener('unhandledrejection', e => perrs.push(String(e.reason)));
window.confirm = () => true; window.alert = t => perrs.push('alert: ' + t);
(async () => {
  const r = {}; for (let i = 0; i < 100 && !(OV && OV.sounds); i++) await new Promise(s => setTimeout(s, 100));
  goTab('sounds'); r.text = $('snd-list').innerText; r.values = [...document.querySelectorAll('[data-k="name"]')].map(x => x.value);
  trySynth(0); r.tries = [...document.querySelectorAll('.tries audio')].map(a => new URL(a.src).pathname); SND_TRY.jump.from += 5; renderSounds(true); r.more = document.querySelector('.tries b').textContent;
  addSound(); const n = SND.length - 1; SND[n].name = 'coin'; SND[n].when = '撿到'; await loadOverview(); r.kept = SND.length;
  await saveSounds(); r.saved = OV.sounds.list.map(s => s.name); r.next = $('ov-next').textContent; r.errors = perrs;
  $('probe').textContent = JSON.stringify(r);
})();
</script></body>'''), 'utf-8')
srv = subprocess.Popen([PY, str(SB / 'gui' / 'server.py'), '--no-browser', '--port', '8850'], cwd=SB, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', env=ENV)
try:
    base = 'http://127.0.0.1:' + re.search(r'127\.0\.0\.1:(\d+)', srv.stdout.readline()).group(1)
    token = re.search(r"const TOKEN = '([^']+)'", urllib.request.urlopen(base).read().decode('utf-8')).group(1)

    def api(path, body=None, raw=False):
        try:
            r = urllib.request.urlopen(urllib.request.Request(base + path, None if body is None else json.dumps(body).encode('utf-8'), {'X-Token': token}), timeout=120).read()
            return r if raw else json.loads(r.decode('utf-8'))
        except urllib.error.HTTPError as e:
            return json.loads(e.read().decode('utf-8'))
    m = re.search(r'<pre id="probe">(\{.*?)</pre>', page_dom(base), re.S)
    r = json.loads(__import__('html').unescape(m[1])) if m else {}
    check('介面：列出音效、狀態和來源', r.get('values') == ['jump', 'bgm'] and '已發布 v1' in r.get('text', '') and '工具合成' in r.get('text', ''), r)
    check('介面：一次 5 個合成的可以試聽，再按換下一批', r.get('tries') == [f'/sound/synth/jump/{n}' for n in range(1, 6)] and r.get('more') == '6', r)
    check('介面：新增並存檔，沒存之前不會被重新整理蓋掉；提醒還沒發布', r.get('kept') == 3 and r.get('saved') == ['jump', 'bgm', 'coin'] and 'coin' in r.get('next', '') and r.get('errors') == [], r)
    check('介面：試聽的就是合成出來的那個檔案', api(f'/sound/synth/coin/4?t={token}', raw=True) == synth.render('coin', 4))
    check('介面：沒有 token 不能聽', 'error' in api('/sound/file/jump', raw=True))
    r = api('/api/cmd', {'cmd': 'sound', 'action': 'synth', 'name': 'coin', 'recipe': 'coin', 'seed': 4})
    check('介面：選一個合成的，馬上檢查', r.get('rc') == 0 and [s['state'] for s in api('/api/overview')['sounds']['list']] == ['released', 'released', 'ready'], r)
    r = api('/api/cmd', {'cmd': 'sound', 'action': 'release', 'name': 'coin'})
    check('介面：發布', r.get('rc') == 0 and api('/api/overview')['sounds']['list'][2]['state'] == 'released', r)
    r = api('/api/sounds/upload', {'name': 'coin', 'ext': '.wav', 'data': base64.b64encode((SND / 'bgm.wav').read_bytes()).decode()})
    s = api('/api/overview')['sounds']['list'][2]
    check('介面：上傳別的檔案，來源要重填、要重新檢查，已發布的還是舊的', r.get('saved') and s['state'] == 'unchecked' and s['missing'] and s['version'] == 1 and O.released_sound_problems() == [], s)
    O.set_project('t')
    check('換了檔案還沒發布：CREDITS 列的還是遊戲裡那個檔案的來源', re.search(r'coin（撿到）\n  由開發工具合成', O.credits_text(GAME)))
    check('介面：不收的格式、不在清單上的名稱擋下', all('error' in api('/api/sounds/upload', {'name': n, 'ext': e, 'data': 'YQ=='}) for n, e in (('coin', '.exe'), ('../x', '.wav'))))
finally:
    kill(srv)
finish()
