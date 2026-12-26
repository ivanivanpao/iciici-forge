"""介面（gui/server.py、index.html）的測試。網頁用 Windows 內建的 Edge 在背景打開（不開視窗），另外會開一次 Godot 檢視器"""
import base64, threading, urllib.request
from common import *

O = load_orch()
mcl = PJ / 'checks' / 'model-checklist.md'
add_model('axe', spec_json('axe', [-1, -1, -1], [1, 1, 1]))
add_model('box', spec_json('box', [-3, -3, -3], [3, 3, 3], [{**ISO, 'describe': '方塊'}]), box_py(0.3, 0.3, 0.3))
add_model('photo', json.dumps({**json.loads(spec_json('photo', [-1, -1, -1], [1, 1, 1])), 'steps': {'uv': 'script', 'texture': 'asset'}}))
(add_model('refcar', spec_json('refcar', [-0.15] * 3, [0.15] * 3, [{**ISO, 'describe': '車'}]), box_py(0.3, 0.3, 0.3)) / 'ref.png').write_bytes(png1x1())
# 一個真的發布過的 manual 模型（.blend 用腳本存出來）
mspec = json.loads((TOWER / 'spec.json').read_text('utf-8')); mspec.update(name='handmade', source='manual')
mt = add_model('handmade', json.dumps(mspec, ensure_ascii=False))
code = ("import bpy,runpy;bpy.ops.wm.read_factory_settings(use_empty=True);"
        f"runpy.run_path({str(TOWER / 'build_model.py')!r})['build']();bpy.ops.wm.save_as_mainfile(filepath={str(mt / 'source.blend')!r})")
subprocess.run([os.environ['BLENDER'], '--background', '--factory-startup', '--python-expr', code], capture_output=True, stdin=subprocess.DEVNULL)
orch('model', 'handmade'); orch('release', 'handmade')

# 別處開的工作做到哪裡：從它開工之後才建的紀錄看。排隊要說得出第幾個、那個模型第幾輪；開工前的舊紀錄、別的模型的不算
sys.path.insert(0, str(SB / 'gui')); import server as S
ws_ = PJ / 'workspace'; rec = {'queue-20990101-120000': {'kind': 'queue', 'state': 'running', 'items': [{'name': 'q1', 'state': 'approved'}, {'name': 'q2', 'state': 'running', 'run': 'model-q2-20990101-120500'}]},
                               'model-q2-20990101-120500': {'state': 'running', 'round': 3}, 'model-q2-2-20990101-120600': {'state': 'running', 'round': 9}, 'code-20990101-110000': {'state': 'running', 'round': 7}}
for n_, st_ in rec.items():
    (ws_ / n_ / 'messages').mkdir(parents=True); (ws_ / n_ / 'status.json').write_text(json.dumps(st_), 'utf-8')
(ws_ / 'model-q2-20990101-120500' / 'messages' / 'r03-dev.md').write_text('x', 'utf-8')
now_ = [S.work_now({'cmd': c_, 'project': 't', 'since': '2099-01-01 12:00:00'})[:2] for c_ in ('model q1 q2', 'model q2', 'code', 'gates')]
doing = '第 3 輪，AI 開發者做完了，正在檢查和審查'
check('別處開的工作做到哪裡：排隊到第幾個、第幾輪；舊的紀錄不算', now_ == [(['queue-20990101-120000', 'model-q2-20990101-120500'], '第 2／2 個模型：q2，' + doing), (['model-q2-20990101-120500'], doing), ([], ''), ([], '')], now_)
for n_ in rec:
    shutil.rmtree(ws_ / n_)

# 畫面上的工作名稱：介面和終端機開得出來的每一種指令都要有白話，不能直接顯示指令
words_ = {'plan next': '做下一個任務', 'play': '試玩', 'model axe --rounds 3 --dry-run': '做模型 axe（乾跑）', 'model a b c': '做模型 a、b、c', 'model a b c d': '做模型 a 等 4 個', 'gates --models real': '檢查遊戲（真模型）', 'gates --models placeholder': '檢查遊戲',
          'find low poly barrel': '找現成的模型：low poly barrel', 'person --list': '看有哪些人物素材', 'person joe': '產生人物 joe', 'feedback': '整理意見', 'sound jump': '處理音效 jump', 'code': '寫遊戲', 'something new': 'something new'}
check('工作名稱換成白話；不認得的照原樣', {k: O.job_words(k) for k in words_} == words_, {k: O.job_words(k) for k in words_})
src_ = (SB / 'orchestrator.py').read_text('utf-8')
raw_cmds = [c for c in re.findall(r"add_parser\('([\w-]+)'", src_) if c != 'status' and O.job_words(c + ' x') == c + ' x']
check('每一種指令都有白話的名稱（status 只看狀態，不會變成工作）', not raw_cmds and len(re.findall(r"add_parser\('", src_)) > 10, raw_cmds)

# workspace 裡放一個網頁檔：介面不能把它提供出去（AI 寫的網頁打開後，能用網址裡的 token 操作介面）
lab = PJ / 'workspace' / 'lab'; lab.mkdir(parents=True, exist_ok=True)
(lab / 't.html').write_text('<!doctype html><script>fetch("/api/overview")</script>', 'utf-8')
(lab / 't.md').write_text('# 報告', 'utf-8')
# 副本的網頁最後加一段測試用的程式：像人一樣點一點，把結果寫在網頁上，再用 page_dom 讀出來
idx = SB / 'gui' / 'index.html'
idx.write_text(idx.read_text('utf-8').replace('</body>', '''<pre id="probe"></pre><script>
const perrs = []; addEventListener('error', e => perrs.push(e.message)); addEventListener('unhandledrejection', e => perrs.push(String(e.reason)));
window.confirm = () => false; window.alert = t => perrs.push('alert: ' + t);
(async () => {
  const wait = async f => { for (let i = 0; i < 100 && !f(); i++) await new Promise(r => setTimeout(r, 100)); }, r = {};
  await wait(() => OV && document.querySelector('.mcard'));
  const intro = $('intro'); r.intro = [!!intro && !intro.hidden, $('intro-on').checked]; if (intro) intro.click(); await wait(() => !$('intro')); r.introGone = !$('intro');
  $('intro-on').click(); r.introOff = localStorage.getItem('gdf-intro'); $('intro-on').click();
  r.tabs = [...document.querySelectorAll('#nav button')].map(b => b.dataset.tab);
  r.env = [...document.querySelectorAll('#env .tag')].map(x => x.textContent + (x.classList.contains('ok') ? '+' : '-'));
  r.stages = [...document.querySelectorAll('.stage')].map(x => x.innerText.replace(/\\s+/g, ' ').trim());
  document.querySelector('.mcard[data-name="box"]').click(); r.model = CUR_MODEL; r.boxHead = $('m-head').innerText;
  pickModel('photo'); r.srcNames = [...document.querySelectorAll('#m-inputs .src b')].map(b => b.textContent);
  const box = document.querySelector('#m-inputs [data-k=license]'); r.srcLicense = box.value; box.value = 'CC0'; box.oninput();
  pickModel('box'); r.noInputs = !$('m-inputs') && $('m-head').innerText.includes('選擇圖片'); pickModel('photo'); r.srcKept = document.querySelector('#m-inputs [data-k=license]').value;
  await saveSources(); r.srcSaved = OV.models.find(m => m.name === 'photo').inputs;
  pickModel('handmade'); r.manualHead = $('m-head').innerText; r.manualFiles = [...document.querySelectorAll('#m-editor .tabs button')].map(b => b.textContent);
  pickModel('box'); goTab('models'); const typed = $('m-check'); typed.focus(); typed.value = '刀口'; $('m-dry').checked = true; await loadOverview(); r.typing = [$('m-check') === typed, HEAD_LATE];
  typed.blur(); renderModelHead(); r.typed = [$('m-check') !== typed, $('m-check').value, $('m-dry').checked, HEAD_LATE]; pickModel('refcar'); r.fresh = [$('m-check').value, $('m-dry').checked];
  pickModel('axe'); [...document.querySelectorAll('#m-editor .tabs button')].find(b => b.textContent.startsWith('human-feedback')).click(); const ro = document.querySelector('#m-editor .ro');
  await wait(() => ro.textContent.includes('讀取失敗')); r.unread = [ro.textContent, document.querySelector('#m-editor .sv').disabled, document.querySelector('#m-editor textarea').readOnly, unsaved()];
  const real = api; let slow = true; window.api = api = async (p, b) => { const x = await real(p, b); if (slow && p.includes('spec.md')) await new Promise(s => setTimeout(s, 600)); return x; };
  const tab = t => [...document.querySelectorAll('#m-editor .tabs button')].find(b => b.textContent.startsWith(t)), ed = () => document.querySelector('#m-editor textarea').value;
  tab('spec.md').click(); tab('checklist.md').click(); await new Promise(s => setTimeout(s, 1500)); r.race = ed(); slow = false;
  SHOWN = 'other'; await loadOverview(); r.moved = [$('ov-error').textContent, $('ov-body').hidden]; SHOWN = ''; await loadOverview();
  r.md = md('1. 甲\\n2. 乙\\n\\n3. 丙\\n\\n- 丁');
  // 「軟體」頁：狀態照實寫；展開後預設不換；缺了會擋下來並帶到這一頁
  document.querySelector('#env button').click(); await wait(() => SOFT && $('dlg-soft').open && $('s-foot').innerText); r.soft = [$('s-body').innerText, $('s-foot').innerText];
  { const s0 = SOFT, one = (id, name, state, more) => ({id, name, state, need: '9.9', what: '做事', less: '不能做事', how: 'full', path: 'C:\\\\a\\\\b.exe', place: 'C:\\\\a', version: '9.9.1', why: '你有 1.0', ...more});
    SOFT = {soft: [one('blender', 'Blender', 'ok'), one('godot', 'Godot', 'lost'), one('git', 'Git', 'none')], old: [{name: 'x', id: 'godot', title: 'Godot 1.0', mb: 5, note: '現在不能清，「搬木箱」這個遊戲還在用它', busy: ['搬木箱']}], able: {no: '甲、乙', yes: '丙'}, job: {running: false, log: [], error: ''}};
    renderSoft(); r.softBad = [$('s-body').innerText, document.querySelectorAll('#s-body .b.p').length, document.querySelectorAll('#s-body table button').length];
    WAYS = [{id: 'blender', options: [{how: 'own', path: 'C:\\\\A\\\\B.exe', help: ''}, {how: 'pick', help: ''}, {how: 'portable', mb: 400, help: ''}, {how: 'full', mb: 300, help: ''}, {how: 'skip', help: ''}]}]; wayOf = 'blender'; wayPick = null; renderSoft();
    r.ways = [[...document.querySelectorAll('#s-body .ways label > span')].map(x => x.firstChild.textContent), $('s-go').disabled]; document.querySelectorAll('[name=way]')[2].click(); r.ways.push($('s-go').disabled);
    WAYS[0].options.unshift({how: 'own', path: 'C:\\\\T\\\\b.exe', help: ''}); SOFT.old = [{name: 'C:\\\\T', id: 'blender', title: 'Blender 9.9', mb: 5, note: '', busy: []}]; renderSoft(); r.ways.push([...document.querySelectorAll('#s-body .ways label > span')].map(x => x.firstChild.textContent));
    closeWays(); SOFT = {...SOFT, old: [], soft: [one('claude', 'Claude Code', 'none', {need: '', note: '只裝 Claude 桌面 app 不行', site: 'https://code.claude.com/docs/en/setup'})]}; renderSoft(); r.site = [$('s-body').innerText, $('s-foot').innerText, ($('s-body').querySelector('.soft a') || {}).href, $('s-body').querySelectorAll('button').length];
    SOFT.soft[0].state = 'ok'; renderSoft(); r.site.push($('s-body').querySelectorAll('button').length);
    SOFT = s0; $('dlg-soft').close(); }
  { const e0 = OV.env, g0 = OV.engine; OV.env = {...e0, Blender: '找不到 Blender'}; r.need = [ready('model'), $('q-title').textContent, ready('gates')]; $('dlg-need').close(); OV.env = {...e0, 'Claude Code': '找不到 Claude Code，要 AI 做的工作不能用。'}; ready('code', true); r.needAi = [$('q-text').innerText, $('q-link').href, $('q-site').hidden, $('q-soft').hidden]; $('dlg-need').close(); OV.env = {...OV.env, Git: '找不到 Git'}; ready('code', true); r.needBoth = [$('q-text').innerText, $('q-site').hidden, $('q-soft').hidden]; $('dlg-need').close(); OV.env = e0;
    OV.engine = {pending: ['Godot：4.7 → 4.8'], lines: ['Godot：4.7 → 4.8'], keep: '', backups: [{file: 'a.zip', at: '2026-01-02T03:04:05', why: '換版本之前', mb: 3}]};
    r.engine = [ready('gates'), $('dlg-engine').open, $('e-title').textContent, $('e-body').innerText, [...document.querySelectorAll('#e-foot button')].map(b => b.innerText)]; $('dlg-engine').close();
    ENGINE_ASKED = ''; askEngine(); r.engine.push($('dlg-engine').open); $('dlg-engine').close(); askEngine(); r.engine.push($('dlg-engine').open); OV.engine = g0; }
  // 會動的模型：動作還沒做、門、名稱看得懂、看不懂，各是什麼樣子
  { const m = OV.models.find(m => m.name === 'box'), old = [m.clips, m.controls, OV.game_input], crab = ['idle', 'slide_left', 'slide_right', 'special', 'swing_left', 'swing_right', 'walk', 'walk_forward'];
    OV.game_input = {actions: [{name: 'dash', label: '空白鍵', taken: [1]}], move: 'W A S D', aim: true};
    const look = (clips, controls) => { m.clips = clips; m.controls = controls; drawModelHead(m); return document.querySelectorAll('#m-head .steps .card')[1].innerText; };
    const mine = {...guessControls(crab), player: true}; r.who = [look([], null), look(['close', 'open'], null), look(crab, null), look(crab, mine), mine];
    pickModel('box'); look(['a', 'b', 'c'], null); m.character = true; setPlayer(true); r.whoAsk = [$('dlg-ctl').open, $('ctl-title').textContent, $('ctl-rows').offsetParent === null]; $('dlg-ctl').close(); m.character = false;
    [m.clips, m.controls, OV.game_input] = old; drawModelHead(m); }
  goTab('code'); r.code = $('c-status').innerText;
  // 還沒做過遊戲、也沒有計畫：先選做法；選了「一次做完」才出現本輪任務，換回照計畫做就收起來
  { const shown = id => $(id).offsetParent !== null, now = () => [shown('g-task'), shown('pl-top'), [...$('ft').querySelectorAll('tbody tr, .ft-r')].map(e => e.innerText).join().includes('TASK.md')], pick = async i => { $('way').querySelectorAll('button')[i].click(); await wait(() => shown(['pl-top', 'g-task'][i])); };
    r.way = [$('way').innerText, wayOfGame(OV), now()]; await pick(1); r.way.push(wayOfGame(OV), now()); await pick(0); r.way.push(wayOfGame(OV), now()); }
  // 檔案的白話說明：每個檔案一列，打開、改、存檔後內容真的寫進去
  { r.files = $('ft').textContent; const b = [...$('ft').querySelectorAll('button')]; r.fileButtons = b.length;
    const mine = b.find(x => x.dataset.path === 'human-feedback.md'), host = mine.closest('.ft-r').querySelector('.ft-e'); mine.click(); await new Promise(s => setTimeout(s, 300)); await wait(() => !host.querySelector('.sv').disabled);
    const t = host.querySelector('textarea'), was = t.value; t.value = was + '　鏡頭不要晃'; t.dispatchEvent(new Event('input')); r.fileSaved = [await host._save(), (await api('/api/file?path=human-feedback.md')).content]; t.value = was; t.dispatchEvent(new Event('input')); await host._save(); mine.click(); r.fileClosed = host.hidden; }
  goTab('combine'); r.run = $('r-status').innerText;
  for (const n of ['refcar', 'box']) { const c = document.querySelector(`#q-pick input[value="${n}"]`); c.checked = true; c.onchange(); }
  r.order = [...Q_ORDER]; r.pick = $('q-pick').innerText; r.queue = $('q-now').innerText;
  goTab('overview'); await setMap(true); await wait(() => !mapOn || MAP && MAP.standing.length); r.map = [mapOn, MAP ? MAP.standing : [], $('ov-map').hidden, $('ov-flow').hidden, $('ov-error').innerText, localStorage.getItem('gdf-map')];
  // 觸控板兩指縮放：瀏覽器送的是帶 ctrlKey 的 wheel。地圖上只縮放地圖，指著的模型留在原地；別的地方擋下來，一般捲動不擋
  const pinch = (el, d, ctrl, at = [0, 0]) => { const e = new WheelEvent('wheel', {ctrlKey: ctrl, deltaY: d, clientX: at[0], clientY: at[1], bubbles: true, cancelable: true}); el.dispatchEvent(e); return e.defaultPrevented; };
  const still = () => new Promise(s => setTimeout(s, 300));
  r.pinch = [pinch(document.querySelector('header'), -20, true), pinch(document.querySelector('main'), -20, true), pinch(document.querySelector('main'), -20, false), getComputedStyle(document.documentElement).overscrollBehaviorX];
  if (MAP) {
    const c = document.querySelector('#map-view canvas'), a = MAP.at('handmade'), z = [MAP.view.zoom];
    pinch(c, -100 * Math.log(1.5), true, a); await still(); z.push(MAP.view.zoom); const b = MAP.at('handmade'), stay = [Math.round(Math.hypot(a[0] - b[0], a[1] - b[1]) / 3), MAP.view.off > 0];
    pinch(c, -40, false, a); await still(); z.push(MAP.view.zoom); pinch(c, 40, true, a); pinch(c, 40, true, a); await still(); r.mapZoom = [z.map(x => +x.toFixed(2)), stay, MAP.view.off]; MAP.reset();
  }
  await setMap(false); r.flat = [MAP, $('ov-map').hidden, $('ov-flow').hidden, $('map-view').childElementCount];
  // 別處在跑工作：輸出列說得出來、沒有停止按鈕、存檔前會提醒；中斷的紀錄說得清楚
  { const now = api, said = []; confirm = t => { said.push(t); return false; }; const far = {id: 'out-1', cmd: '寫遊戲（專案 t）', label: '寫遊戲', running: true, view: false, outside: true, progress: '第 2 輪', started: new Date(Date.now() - 65 * 6e4 - new Date().getTimezoneOffset() * 6e4).toISOString().slice(0, 19)};
    api = async (p, b) => p.startsWith('/api/job?') ? {...far, total: 0, lines: ['進度：第 2 輪'], own_copy: false, step: [], jobs: [far]} : now(p, b);
    await wait(() => !polling); CUR_JOB = ''; await pollJob(); r.chip = $('c-jobs').innerText; r.names = ['model-my-axe-20261226-101232', 'code-20261226-101232-2', '20261226-101232', 'gates-only', 'playtest-20261226-101232', 'other'].map(runName); r.states = ['approved', 'max_rounds', 'stalled', 'needs_fix', 'shape_ok', 'need_motion', 'blocked_on_model', 'error', 'stopped', 'done', 'draft', 'applied', 'imported'].filter(x => !RUN_STATES[x]); r.outside = [$('c-state').innerText, $('c-stop').style.display, $('c-log').textContent, await okToWrite('存檔', '存的檔案'), said]; api = now; confirm = () => false;
    r.live = [true, false, null].map(live => gameRunText({id: 'x', state: 'running', rounds: 1, round: 2, live}).replace(/<[^>]*>/g, '').trim()); }
  await loadSettings(); r.settings = $('s-form').innerText; r.errors = perrs;
  $('probe').textContent = JSON.stringify(r);
})();
</script></body>'''), 'utf-8')
# FAKE_SCENARIO=model_slow：介面啟動的工作裡，假開發者會偷改清單後一直不結束（測「按停止」用；其他介面測試不會啟動工作）
srv = subprocess.Popen([PY, str(SB / 'gui' / 'server.py'), '--no-browser', '--port', '8799'], cwd=SB, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8',
                       env=dict(ENV, FAKE_SCENARIO='model_slow'))
try:
    port = int(re.search(r'127\.0\.0\.1:(\d+)', srv.stdout.readline()).group(1))
    html = urllib.request.urlopen(f'http://127.0.0.1:{port}/').read().decode('utf-8')
    token = re.search(r"const TOKEN = '([^']+)'", html).group(1)
    def http_status(path, token_q=True):
        try:
            r = urllib.request.urlopen(f'http://127.0.0.1:{port}{path}' + (f'?t={token}' if token_q else ''))
            return r.status, r.headers.get('Content-Type')
        except urllib.error.HTTPError as e:
            return e.code, None
    check('#4 執行紀錄裡的網頁檔不會被提供出去；報告照常看得到', http_status('/ws/lab/t.html')[0] == 404 and http_status('/ws/lab/t.md')[0] == 200, http_status('/ws/lab/t.html'))
    check('logo、啟動動畫、字型：網頁拿得到；資料夾裡的其他檔案、外面的檔案拿不到', [http_status(f'/brand/{f}', token_q=False) for f in ('logo.png', 'icon.png', 'intro.mp4', 'oxanium.woff2')] == [(200, 'image/png'), (200, 'image/png'), (200, 'video/mp4'), (200, 'font/woff2')]
          and http_status('/brand/LICENSE.md')[0] == 404 and http_status('/brand/..%2Fserver.py')[0] == 404 and http_status('/brand/../server.py')[0] in (403, 404) and '__START__' not in html, None)
    # 3D 地圖：只拿得到發布的（或通過、等你發布的）那一份；要 token；檔案被改過就不給
    def model_file(name, tok=token):
        try:
            return urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/model/{name}', headers={'X-Token': tok})).read()
        except urllib.error.HTTPError as e:
            return e.code
    glb_ = PJ / 'models' / '_released' / 'handmade' / 'model.glb'; rel_ = glb_.with_name('release.json'); good_ = glb_.read_bytes()
    ov_glb = lambda: {m['name']: m['glb'] for m in json.loads(urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/api/overview', headers={'X-Token': token})).read())['models']}
    check('3D 地圖：程式和發布的模型拿得到；沒帶 token、還沒做的、不存在的、別的檔案都拿不到', [http_status(f, token_q=False) for f in ('/map3d.js', '/vendor/three.js')] == [(200, 'text/javascript; charset=utf-8')] * 2
          and http_status('/vendor/README.md', token_q=False)[0] in (403, 404) and model_file('handmade') == good_ and [model_file('handmade', ''), model_file('axe'), model_file('nope'), model_file('..%2Fhandmade')] == [403, 404, 404, 404]
          and ov_glb()['axe'] is None and len(ov_glb()['handmade']) == 12, ov_glb())
    rel_.rename(rel_.with_suffix('.off')); ready_ = model_file('handmade'); rel_.with_suffix('.off').rename(rel_)
    glb_.write_bytes(good_ + b'x'); touched_ = model_file('handmade'); glb_.write_bytes(good_)
    check('3D 地圖：通過、還沒發布的看得到審查過的那一份；發布的檔案被改過就不給', ready_ == good_ and touched_ == 404, (len(ready_) if isinstance(ready_, bytes) else ready_, touched_))
    with urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/brand/intro.mp4', headers={'Range': 'bytes=4-7'})) as part:
        got = (part.status, part.read(), part.headers.get('Content-Range'))
    check('啟動動畫可以分段讀取（瀏覽器播影片會跳著讀）', got[:2] == (206, b'ftyp') and got[2].startswith('bytes 4-7/'), got)
    ov = json.loads(urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/api/overview', headers={'X-Token': token})).read())
    refm = {m['name']: m['refs'] for m in ov['models']}
    check('#13 介面總覽列出模型的參考圖', refm.get('refcar') == [{'file': 'ref.png', 'skip': None}] and refm.get('box') == [], refm)
    check('#13 介面拿得到參考圖（image/png）', http_status('/ref/refcar/ref.png') == (200, 'image/png'), http_status('/ref/refcar/ref.png'))
    check('#13 介面拿不到模型資料夾裡的其他檔案', http_status('/ref/refcar/spec.md')[0] == 404 and http_status('/ref/refcar/..%2Fbox%2Fbuild_model.py')[0] == 404)
    check('#13 沒帶 token 拿不到參考圖', http_status('/ref/refcar/ref.png', token_q=False)[0] == 403)

    def api(path, body=None):
        req = urllib.request.Request(f'http://127.0.0.1:{port}{path}', headers={'X-Token': token, 'Content-Type': 'application/json'},
                                     data=json.dumps(body).encode('utf-8') if body is not None else None)
        try:
            r = urllib.request.urlopen(req)
            return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            said_[threading.get_ident()] = e.read().decode('utf-8', 'replace')[:300]; return e.code, None
    said_ = {}                                       # 每個執行緒最後一次被擋下的原因
    code_, f_ = api('/api/file?path=agents/dev.md')
    check('#14 介面看得到工具內建的 agents/，但標示不能寫', code_ == 200 and f_['writable'] is False, (code_, f_))
    dev_before = (SB / 'agents' / 'dev.md').read_text('utf-8')
    check('#14 介面改不了工具內建的 agents/', api('/api/file', {'path': 'agents/dev.md', 'content': 'x'})[0] == 403
          and (SB / 'agents' / 'dev.md').read_text('utf-8') == dev_before)
    code_, _ = api('/api/file', {'path': 'agents.local/dev.md', 'content': '# 我的開發者'})
    check('#14 介面可以寫 agents.local/ 的客製版，並列在清單裡',
          code_ == 200 and (PJ / 'agents.local' / 'dev.md').read_text('utf-8') == '# 我的開發者' and api('/api/lists')[1]['agents_local'] == ['dev.md'])
    code_, c_ = api('/api/config')
    check('#14 介面的設定頁拿到的是合併後的設定（少的項目有預設值）', code_ == 200 and c_.get('model_viewport') == TPL_CFG['model_viewport'], c_)
    rm(PJ / 'agents.local')

    # 網頁會同時送好幾個要求（畫面自動更新時你正好按存檔）
    from concurrent.futures import ThreadPoolExecutor
    until = time.time() + 6; odd_ = []
    def hammer(k):
        n = 0
        while time.time() < until:
            n += 1
            c, r = api('/api/overview') if k % 2 else api('/api/file', {'path': 'models/box/human-feedback.md', 'content': f'{k}-{n}\n' * 2000}) if k % 4 else api('/api/config', {'changes': {'max_rounds': 3}})
            if c != 200 or k % 2 and (r.get('error') or not r.get('models')):
                odd_.append((k, c, r.get('error') if r else said_.get(threading.get_ident())))
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(hammer, range(6)))
    check('總覽更新的同時存檔、改設定：都成功，不會讀到一半', not odd_, (len(odd_), odd_[:3]))
    (PJ / 'models' / 'box' / 'human-feedback.md').unlink()
    raw_ = CFG_FILE.read_bytes(); lost_ = []
    for n in range(4, 24):                           # 兩個要求同時改不同的項目
        with ThreadPoolExecutor(2) as ex:
            list(ex.map(lambda k: api('/api/config', {'changes': {k: n}}), ('max_rounds', 'model_max_rounds')))
        c_ = json.loads(CFG_FILE.read_text('utf-8'))
        if (c_['max_rounds'], c_['model_max_rounds']) != (n, n):
            lost_.append((n, c_['max_rounds'], c_['model_max_rounds']))
    CFG_FILE.write_bytes(raw_)
    check('兩個要求同時改設定：兩邊改的都留著', not lost_, lost_[:3])

    # 終端機有工作在跑時匯入：先說不能開始，不會留下一個空的模型
    up_ = urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/api/import/upload?name=a.glb&batch=', b'glTF', {'X-Token': token}))
    with O.JobLock('model x', 't'):
        code_, _ = api('/api/import', {'name': 'toosoon', 'batch': json.loads(up_.read())['batch'], 'file': 'a.glb', 'mine': True})
    check('終端機有工作在跑時從介面匯入：擋下，沒有先建好模型', code_ == 400 and not (PJ / 'models' / 'toosoon').exists(), code_)

    # 開著兩個視窗，另一個視窗換了專案：這一頁的內容不能存進別的專案
    t2 = SB / 'projects' / 't2'; t2.mkdir(); shutil.copy(CFG_FILE, t2); (t2 / 'TASK.md').write_text('# 乙的任務', 'utf-8')
    (SB / 'projects' / '.current').write_text('t2', 'utf-8')
    def from_page(path, body):
        try:
            return urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}{path}', json.dumps(body).encode(), {'X-Token': token, 'X-Project': 't'})).status, ''
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())['error']
    no_ = [from_page(*x) for x in (('/api/file', {'path': 'TASK.md', 'content': '# 甲的任務'}), ('/api/config', {'changes': {'max_rounds': 9}}), ('/api/cmd', {'cmd': 'gates'}))]
    back_ = from_page('/api/project/use', {'name': 't'})
    check('別的視窗換了專案：舊的那一頁不能存檔、改設定、開始工作，並說原因；選單照樣切得回來', all(c == 400 and '換成 t2' in e for c, e in no_) and (t2 / 'TASK.md').read_text('utf-8') == '# 乙的任務'
          and (t2 / 'flow.config.json').read_bytes() == CFG_FILE.read_bytes() and back_[0] == 200 and from_page('/api/config', {'changes': {'max_rounds': cfg['max_rounds']}})[0] == 200, (no_, back_))
    rm(t2)

    # #22 介面存設定：只寫入改過的項目，你檔案裡沒寫的項目（model_viewport、models.model_code）繼續用工具的預設值
    raw_before = (PJ / 'flow.config.json').read_text('utf-8')
    code_, _ = api('/api/config', {'changes': {'max_rounds': 7, 'reviewers.code': False}})
    raw_ = json.loads((PJ / 'flow.config.json').read_text('utf-8'))
    check('#22 介面存設定：只寫入改過的項目，沒動的項目不會被寫進設定檔',
          code_ == 200 and raw_['max_rounds'] == 7 and raw_['reviewers']['code'] is False and 'model_viewport' not in raw_ and 'model_code' not in raw_['models'], raw_)
    code_, _ = api('/api/newmodel', {'name': 'gm1', 'add_to_uses': True})
    raw_ = json.loads((PJ / 'flow.config.json').read_text('utf-8'))
    check('#22 新增模型並加進遊戲用到的模型：只改 uses_models', code_ == 200 and raw_['uses_models'] == ['gm1'] and 'model_viewport' not in raw_, raw_)
    gspec = json.loads((PJ / 'models' / 'gm1' / 'spec.json').read_text('utf-8'))
    check('S1 新增模型的範本有接合規格待填；沒填好不會開工', gspec['source'] == 'script' and '【' in gspec['contract']['bbox_min'][0] and O.spec_problems(PJ / 'models' / 'gm1'), gspec)
    check('S1 介面總覽：帶出做法與發布狀態，剛發布的沒有警告',
          {m['name']: m['source'] for m in ov['models']}.get('handmade') == 'manual' and
          next(m for m in ov['models'] if m['name'] == 'handmade')['released'] == {'version': 1, 'dry_run': False, 'tampered': False, 'newer': False}, ov['models'])
    check('#22 設定項目名稱不合法 → 拒絕，不存檔', api('/api/config', {'changes': {'a..b': 1}})[0] == 400 and api('/api/config', {'config': {}})[0] == 400)
    views_ = json.loads((PJ / 'models' / 'gm1' / 'spec.json').read_text('utf-8'))['views']
    check('新增模型的預設角度有 6 個：兩側、俯視、正面、斜角、背面', [v['dir'] for v in views_] == [[1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 0.6, 1], [0, 0, -1], [-1, 0, 0]]
          and len({v['name'] for v in views_}) == 6 and [v.get('human', True) for v in views_] == [True] * 5 + [False], views_)
    api('/api/newmodel', {'name': 'gm2', 'source': 'manual'})
    check('S4 新增模型可以選自己在 Blender 做；做法亂填會被拒絕', json.loads((PJ / 'models' / 'gm2' / 'spec.json').read_text('utf-8'))['source'] == 'manual'
          and api('/api/newmodel', {'name': 'gm3', 'source': 'x'})[0] == 400 and not (PJ / 'models' / 'gm3').exists())
    check('新增模型：步驟預設是空的（只做粗模）；搭配不起來的勾選會被拒絕，沒有建立資料夾', gspec['steps'] == {}
          and api('/api/newmodel', {'name': 'gm3', 'steps': {'texture': 'script'}})[0] == 400 and not (PJ / 'models' / 'gm3').exists()
          and {m['name']: m['steps'] for m in api('/api/overview')[1]['models']}.items() >= {'gm1': {}, 'handmade': None}.items())
    api('/api/newmodel', {'name': 'gm3', 'steps': {'uv': 'script', 'texture': 'asset', 'anim': 'manual'}})
    s3, m3 = json.loads((PJ / 'models' / 'gm3' / 'spec.json').read_text('utf-8')), next(m for m in api('/api/overview')[1]['models'] if m['name'] == 'gm3')
    check('新增模型：勾了做動畫、用素材的，會多出要填的動作、動作說明和 SOURCES.md；沒填好不會開工', '【' in next(iter(s3['contract']['animations'])) and '\n## 動作\n' in (PJ / 'models' / 'gm3' / 'spec.md').read_text('utf-8')
          and m3['motion'] == {'file': 'motion.blend', 'exists': False} and '請先把圖片' in m3['inputs']['problems'][0] and O.spec_problems(PJ / 'models' / 'gm3'), (s3, m3))
    put = lambda text: api('/api/file', {'path': 'models/gm1/controls.json', 'content': text})[0]
    one = lambda: next(m for m in api('/api/overview')[1]['models'] if m['name'] == 'gm1')
    was = (one()['controls'], one()['clips'], m3['clips'])
    mine = {'player': True, 'idle': 'idle', 'forward': 'walk', 'buttons': []}
    check('檢視器的操作設定：存得進去、介面讀得到，不會動；沒設定過是空的，還沒取名的動作不列；寫壞的不給存，已經壞掉的也打得開', was == (None, [], []) and put(json.dumps(mine)) == 200 and one()['controls'] == mine and put('{') == 400 and one()['controls'] == mine
          and (PJ / 'models' / 'gm1' / 'controls.json').write_text('{', 'utf-8') and one()['controls'] == {} and api('/api/overview')[1]['game_input']['move'] == 'W A S D', (was, one()['controls'], api('/api/overview')[1]['game_input']))
    (PJ / 'models' / 'gm1' / 'controls.json').unlink()
    api('/api/newmodel', {'name': 'gm4', 'style': 'cartoon'})
    s4, ov4 = json.loads((PJ / 'models' / 'gm4' / 'spec.json').read_text('utf-8')), api('/api/overview')[1]
    check('新增模型：可以選風格，沒選就不寫；亂填會被拒絕；介面帶得出名稱和建議', s4['style'] == 'cartoon' and s4['steps'] == {} and 'style' not in gspec and api('/api/newmodel', {'name': 'gm5', 'style': 'x'})[0] == 400 and not (PJ / 'models' / 'gm5').exists()
          and {m['name']: m['style'] for m in ov4['models']}.items() >= {'gm1': None, 'gm4': '手繪卡通', 'handmade': None}.items() and all(s['name'] and s['tip'] for s in ov4['steps']['styles'].values()), (s4, ov4['steps']['styles']))
    pics = {k: s['picture'] for k, s in ov4['steps']['styles'].items()}
    check('風格示範圖：內建三種都有圖，沒帶 token 拿不到，別的路徑也拿不到', pics == {'lowpoly': True, 'cartoon': True, 'realistic': True} and all(http_status(f'/style/{k}') == (200, 'image/jpeg') for k in pics)
          and http_status('/style/lowpoly', token_q=False)[0] == 403 and http_status('/style/nope')[0] == 404 and http_status('/style/..%2F..%2Freadme')[0] == 404, pics)
    mine = PJ / 'agents.local' / 'model-styles.md'; old_mine = mine.read_text('utf-8') if mine.exists() else None; mine.parent.mkdir(exist_ok=True)
    mine.write_text('## clay 黏土風\n### 做法\n圓圓的\n\n## cartoon 我的卡通\n### 做法\n黑色描邊\n', 'utf-8')
    own = api('/api/overview')[1]['steps']['styles']
    check('風格示範圖：自己加的、自己改掉的風格沒有圖，一樣可以選', {k: s['picture'] for k, s in own.items()} == {'lowpoly': True, 'cartoon': False, 'realistic': True, 'clay': False} and http_status('/style/cartoon')[0] == 404
          and api('/api/newmodel', {'name': 'gm6', 'style': 'clay'})[0] == 200, own)
    mine.unlink() if old_mine is None else mine.write_text(old_mine, 'utf-8')
    api('/api/newmodel', {'name': 'gm7', 'style': 'cartoon', 'character': True, 'steps': {'rig': 'script', 'anim': 'script'}})
    api('/api/newmodel', {'name': 'gm8', 'style': 'realistic', 'character': True, 'steps': {'high': 'asset', 'retopo': 'script', 'uv': 'script', 'texture': 'script'}})
    s7, s8 = (json.loads((PJ / 'models' / n / 'spec.json').read_text('utf-8')) for n in ('gm7', 'gm8'))
    who = {m['name']: (m['character'], m['person']) for m in api('/api/overview')[1]['models']}
    check('新增模型：標成角色會寫進規格、上限放寬、多一張臉的近看；用現成人體素材的還會放好人物設定；沒標的跟以前一樣', s7['character'] is s8['character'] is True and s7['contract']['collision'] is False and s4['contract']['collision'] is True and 'character' not in s4 and s4['checks'] == gspec['checks'] and len(s4['views']) == 6
          and len(s7['views']) == 7 and s7['checks']['max_triangles'] == 15000 and s8['checks']['max_texture'] == 2048 and O.step_problems(s8) == [] and who['gm4'] == (False, False) and who['gm7'] == (True, False) and who['gm8'] == (True, True), (s7, s8, who))
    check('人物設定可以在介面改；產生人物只收已經有的模型', api('/api/file', {'path': 'models/gm8/person.json', 'content': '{}'})[0] == 200 and api('/api/cmd', {'cmd': 'person', 'name': 'nope'})[0] == 400)
    code_, _ = api('/api/file', {'path': 'models/gm3/inputs/SOURCES.md', 'content': 'x'})
    check('介面可以改 inputs/SOURCES.md，不能改 inputs/ 的其他檔案', code_ == 200 and api('/api/file', {'path': 'models/gm3/inputs/a.md', 'content': 'x'})[0] == 403)
    rm(PJ / 'models' / 'gm3')
    (PJ / 'flow.config.json').write_text(raw_before, 'utf-8'); rm(PJ / 'models' / 'gm1'); rm(PJ / 'models' / 'gm2')
    check('S4 .blend 不能當文字開啟', api('/api/file?path=models/handmade/source.blend')[0] in (400, 403, 404))

    # ---------- 選擇圖片：參考圖、素材 ----------
    b64 = lambda d: base64.b64encode(d).decode()
    pic = lambda kind, name, data=png1x1(), **more: api('/api/model/picture', {'model': 'photo', 'kind': kind, 'name': name, 'data': b64(data), **more})
    pd = PJ / 'models' / 'photo'
    got = [pic('ref', '我的 照片.PNG'), pic('ref', 'side view.png'), pic('ref', 'ref-top.png')]
    check('選擇圖片：參考圖自動取成 ref 開頭的檔名，工具認得', [g[1] for g in got] == [{'saved': n} for n in ('ref.png', 'ref-side-view.png', 'ref-top.png')] and [p.name for p in O.ref_images(pd)[0]] == ['ref.png', 'ref-side-view.png', 'ref-top.png'], got)
    pic('ref', 'four.png')
    check('選擇圖片：參考圖第 5 張、太大、內容不是圖片、格式不收、模型不存在，都擋下', [pic('ref', 'five.png')[0], pic('ref', 'ref.png', b'x' * (O.REF_MAX_BYTES + 1), replace=True)[0], pic('input', 'a.png', b'MZ hello')[0], pic('input', 'a.webp')[0],
          pic('input', 'a.png', b'')[0], api('/api/model/picture', {'model': '../photo', 'kind': 'input', 'name': 'a.png', 'data': b64(png1x1())})[0], api('/api/model/picture', {'model': 'photo', 'kind': '..', 'name': 'a.png', 'data': b64(png1x1())})[0]] == [400] * 7
          and len(O.ref_images(pd)[0]) == 4 and not (pd / 'inputs').exists())
    other = png1x1() + b'2'
    got = [pic('input', '../../wood|a.png'), pic('input', 'wood.png'), pic('input', 'wood.png', other), pic('input', 'wood.png', other, replace=True)]
    check('選擇圖片：素材放進 inputs/，檔名裡的路徑和特殊字元拿掉；同名的先問，換掉的舊檔搬到 _old', [g[1] for g in got] == [{'saved': 'wood-a.png'}, {'saved': 'wood.png'}, {'exists': 'wood.png'}, {'saved': 'wood.png'}]
          and (pd / 'inputs' / 'wood.png').read_bytes() == other and (pd / 'inputs' / '_old' / 'wood.png').read_bytes() == png1x1() and sorted(p.name for p in pd.parent.parent.rglob('wood*')) == ['wood-a.png', 'wood.png', 'wood.png'], got)
    check('介面拿得到素材圖片，拿不到 inputs/ 的其他檔案', http_status('/input/photo/wood.png') == (200, 'image/png') and http_status('/input/photo/SOURCES.md')[0] == 404 and http_status('/input/photo/..%2Fspec.json')[0] == 404
          and http_status('/input/photo/wood.png', token_q=False)[0] == 403)
    removed = [api('/api/model/picture/remove', {'model': 'photo', 'kind': k, 'name': n})[0] for k, n in (('input', 'wood-a.png'), ('ref', 'ref-four.png'), ('input', '../spec.json'), ('ref', 'spec.json'))]
    check('移除圖片：搬到 _old，不刪除；不是圖片的檔案不能移除', removed == [200, 200, 400, 400] and (pd / 'inputs' / '_old' / 'wood-a.png').exists() and (pd / '_old' / 'ref-four.png').exists() and (pd / 'spec.json').exists(), removed)

    # ---------- 素材授權的欄位 ----------
    inp = lambda: next(m for m in api('/api/overview')[1]['models'] if m['name'] == 'photo')['inputs']
    src = pd / 'inputs' / 'SOURCES.md'
    save = lambda rows: api('/api/model/sources', {'model': 'photo', 'rows': rows})[0]
    check('素材授權：還沒填會列出缺什麼', '素材 wood.png 沒有寫來源、作者、授權' in inp()['problems'][0], inp())
    src.write_text('# 我的筆記\n\n| 檔案 | 來源（網址或怎麼來的） | 作者 | 授權 |\n|---|---|---|---|\n| `old.png` | 自己拍的 | 我 | CC0 |\n\n最後一行不要動\n', 'utf-8')
    code_ = save({'wood.png': {'source': 'https://example.org/w', 'author': '小明', 'license': ''}})
    check('素材授權：填好的欄位寫進原本的表格，自己寫的字都還在；少一格仍不能開工', code_ == 200 and src.read_text('utf-8') == '# 我的筆記\n\n| 檔案 | 來源（網址或怎麼來的） | 作者 | 授權 |\n|---|---|---|---|\n| `old.png` | 自己拍的 | 我 | CC0 |\n'
          '| wood.png | https://example.org/w | 小明 |  |\n\n最後一行不要動\n' and inp()['problems'] == ['素材 wood.png 沒有寫授權：請填在 inputs/SOURCES.md'], (src.read_text('utf-8'), inp()['problems']))
    save({'old.png': None})
    check('素材授權：拿掉一列；內容有 | 或換行、格式不對時不存', 'old.png' not in src.read_text('utf-8') and inp()['rows'] == {'wood.png': {'source': 'https://example.org/w', 'author': '小明', 'license': ''}}
          and [save({'wood.png': {'author': 'a|b'}}), save({'wood.png': {'author': 'a\nb'}}), save({'wood.png': {'x': 'a'}}), save([])] == [400] * 4, inp())

    # ---------- 匯入模型 ----------
    before_ = set((TMP / 'temp').glob('flow-gate-import-*'))       # 上面被擋下的那一批：可以再按一次匯入，所以會留著
    def upload(name, data, batch=''):
        req = urllib.request.Request(f'http://127.0.0.1:{port}/api/import/upload?name={urllib.request.quote(name)}&batch={batch}', headers={'X-Token': token}, data=data)
        try:
            return json.loads(urllib.request.urlopen(req).read())
        except urllib.error.HTTPError as e:
            return e.code
    obj = b'mtllib toy.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 1\nusemtl red\nf 1 3 2\nf 1 2 4\nf 1 4 3\nf 2 3 4\n'
    up = upload('../toy.obj', obj); bid = up['batch'] if isinstance(up, dict) else ''
    more = upload('toy.mtl', b'newmtl red\nKd 1 0 0\n', bid)
    check('匯入模型：收得到模型檔和一起的材質檔；格式不收、是空的、編號不對都擋下', bid and more == {'batch': bid} and [upload('a.exe', b'x'), upload('a.glb', b''), upload('a.glb', b'x', 'nope')] == [400] * 3 and not list(SB.rglob('toy.obj')), (up, more))
    imp = lambda **k: api('/api/import', {'batch': bid, 'file': 'toy.obj', 'name': 'toy', 'title': '玩具', 'size': '0.5', **k})
    bad = [imp()[0], imp(mine=True, name='../x')[0], imp(mine=True, size='-1')[0], imp(mine=True, file='nope.obj')[0], imp(mine=True, name='')[0]]
    check('匯入模型：沒填授權、名稱或大小不對、沒選檔案都擋下，沒有建立模型', bad == [400] * 5 and not (PJ / 'models' / 'toy').exists(), bad)
    code_, r_ = imp(mine=True)
    wait_for(lambda: not api('/api/job')[1]['running'], 120); j_ = api('/api/job')[1]
    toy = json.loads((PJ / 'models' / 'toy' / 'spec.json').read_text('utf-8')); inp_ = next(m for m in api('/api/overview')[1]['models'] if m['name'] == 'toy')
    check('匯入模型：建好模型、轉好檔案、規格填好大小，模型頁看得到來源和授權', code_ == 200 and r_['created'] == 'toy' and j_['rc'] == 0 and inp_['has_source'] and inp_['source'] == 'manual' and toy['contract']['bbox_max'][1] == 0.5 and inp_['inputs']['rows']['toy.obj']['author'] == '自己', (r_, j_['lines'][-8:], toy))
    check('匯入模型：用完的暫存檔會刪掉', wait_for(lambda: set((TMP / 'temp').glob('flow-gate-import-*')) <= before_, 10))
    keep = (PJ / 'models' / 'toy' / 'source.blend').read_bytes(); bid = upload('toy.obj', obj)['batch']
    check('匯入模型：同名的先問，沒有答應就不動', imp(mine=True)[1] == {'exists': 'toy'} and (PJ / 'models' / 'toy' / 'source.blend').read_bytes() == keep)
    # 做一個面數少的：數字不對、沒有這個模型都擋下；原本就很少的，工作會說明最多能填多少，檔案不動
    few = [api('/api/import', {'again': True, 'name': n, 'faces': f})[0] for n, f in (('toy', 5), ('toy', '3000'), ('toy', True), ('toy', None), ('nope', 3000))] + [imp(mine=True, faces=1.5)[0]]
    code_, r_ = api('/api/import', {'again': True, 'name': 'toy', 'faces': 3000, 'ai': True})
    wait_for(lambda: not api('/api/job')[1]['running'], 120); j_ = api('/api/job')[1]
    check('做一個面數少的：數字不對、沒有這個模型都擋下；面數本來就不多會說明，檔案不動', few == [400] * 6 and code_ == 200 and j_['rc'] == 3 and '4 倍以上' in ''.join(map(str, j_['lines'])) and (PJ / 'models' / 'toy' / 'source.blend').read_bytes() == keep, (few, r_, j_['lines'][-6:]))
    rm(PJ / 'models' / 'toy')

    rule = api('/api/cmd', {'cmd': 'add-check', 'text': '-刀口要平行', 'model': 'axe'})
    check('加入規則：用「-」開頭也可以', rule[0] == 200 and rule[1]['rc'] == 0 and '- -刀口要平行（' in (PJ / 'models' / 'axe' / 'checklist.md').read_text('utf-8'), rule)

    # #23 名稱有引號、括號的資料夾（可能是 AI 建的）不會出現在介面上，避免變成網頁裡的程式碼
    bad_m, bad_r = PJ / 'models' / "x'),alert(1),('", PJ / 'workspace' / "r'),alert(1),('"
    bad_m.mkdir(); (bad_m / 'spec.json').write_text('{}', 'utf-8'); bad_r.mkdir()
    ov_, runs_ = api('/api/overview')[1], api('/api/runs')[1]
    check('#23 名稱有引號、括號的模型資料夾、紀錄資料夾不會出現在介面上',
          ov_ and runs_ is not None and all("'" not in m['name'] for m in ov_['models']) and all("'" not in r['id'] for r in runs_), (ov_ and [m['name'] for m in ov_['models']], runs_))
    rm(bad_m); rm(bad_r)

    # #18 介面按「停止」：協調器被強制結束、來不及還原 → 介面馬上照快照把受保護的檔案改回來
    mcl_before = mcl.read_bytes()
    api('/api/cmd', {'cmd': 'model', 'name': 'axe', 'rounds': 1})
    for _ in range(120):                       # 等假開發者偷改清單（最多 60 秒）
        if mcl.read_bytes() != mcl_before:
            break
        time.sleep(0.5)
    tampered = mcl.read_bytes() != mcl_before
    code_, s_ = api('/api/job/stop', {})
    j_ = api('/api/job')[1]
    check('#18 介面按停止：開發者這一輪改過的受保護檔案馬上改回來，並寫進紀錄',
          tampered and s_ and s_.get('stopped') and mcl.read_bytes() == mcl_before and any('已把開發者這一輪改過' in l for l in j_['lines']),
          (tampered, s_, j_ and j_['lines'][-5:]))
    api('/api/cmd', {'cmd': 'lab', 'name': 'handmade'})
    for _ in range(60):                        # 等檢視器視窗開起來
        j_ = api('/api/job')[1]
        if any('檢視器已開啟' in l for l in j_['lines']) or not j_['running']:
            break
        time.sleep(0.5)
    time.sleep(3)
    j_ = api('/api/job')[1]
    check('S1 介面開檢視器：視窗開著時工作還在跑，沒有錯誤', j_['running'] and '檢視器已開啟' in j_['lines'][-1], j_['lines'][-5:])
    check('S1 檢視器開著時不能發布，訊息說得出原因', api('/api/cmd', {'cmd': 'release', 'name': 'handmade'})[0] == 400)
    api('/api/job/stop', {})
    left = lambda: list((TMP / 'temp').glob('flow-lab-*/project.godot'))
    def closed():                              # 檢視器還開著的話，它的暫存資料夾刪不掉
        for f in left():
            shutil.rmtree(f.parent, ignore_errors=True)
        return not left()
    check('S1 按停止：檢視器視窗也關掉', wait_for(closed, 10) if os.name == 'nt' else True)
    # 別處（終端機）開的工作：介面看得到在做什麼、第幾輪，停不了它；被強制結束後說得出是中斷
    mcl_before = mcl.read_bytes()
    p_ = start('model', 'axe', '--rounds', '1', scenario='model_slow')
    axe_ = lambda: next(m for m in api('/api/overview')[1]['models'] if m['name'] == 'axe')['run']
    try:
        wait_for(lambda: mcl.read_bytes() != mcl_before)
        j_, live_, runs_ = api('/api/job')[1], axe_(), api('/api/runs')[1]
        check('別處開的工作：輸出列看得到是哪個專案的什麼工作、第幾輪', j_['running'] and j_.get('outside') and j_['cmd'] == '做模型 axe（專案 t）' and j_['progress'] == '第 1 輪' and '進度：第 1 輪' in j_['lines']
              and [x['cmd'] for x in j_['jobs'] if x['running']] == ['做模型 axe（專案 t）'] and j_['step'] == [[[f"model-axe-{live_['run_id']}"], '第 1 輪']], j_)
        check('總覽和執行紀錄分得出真的在跑', live_['state'] == 'running' and live_['live'] is True and live_['round'] == 1 and [r['live'] for r in runs_ if r['id'] == f"model-axe-{live_['run_id']}"] == [True], live_)
        check('別處開的工作不能從介面停止', api('/api/job/stop', {'id': j_['id']})[1] == {'stopped': False} and api('/api/job/stop', {})[1] == {'stopped': False} and p_.poll() is None)
    finally:
        kill(p_); p_.communicate()
    j_, live_ = api('/api/job')[1], axe_()
    check('別處的工作被強制結束：不再說在跑，紀錄說得出是中斷', not j_['running'] and not any(x['running'] for x in j_['jobs']) and j_['step'] == [] and live_['state'] == 'running' and live_['live'] is False, (j_, live_))
    orch('add-check', '收拾上一個工作'); check('（收拾）下一個工作把偷改的清單改回來', mcl.read_bytes() == mcl_before)
    code_, ov_ = api('/api/overview')
    check('#16 介面總覽帶出目前專案與專案清單', code_ == 200 and ov_['project'] == 't' and ov_['projects'] == ['t'], ov_ and ov_.get('projects'))
    code_, r_ = api('/api/project/new', {'name': 't2', 'game': 'g2'})
    check('#16 介面新增專案：建好並切換過去', code_ == 200 and (SB / 'projects' / '.current').read_text('utf-8') == 't2'
          and (SB / 'projects' / 't2' / 'g2' / 'shots.json').exists(), r_)
    check('#16 切到新專案後，畫面上的模型清單是新專案的（空的）', api('/api/overview')[1]['models'] == [])
    check('#16 介面新增專案：名稱不合法 → 拒絕', api('/api/project/new', {'name': '../x'})[0] == 400 and not (SB / 'x').exists())
    code_, _ = api('/api/project/use', {'name': 't'})
    check('#16 介面切換回原本的專案', code_ == 200 and api('/api/overview')[1]['project'] == 't')
    # ---------- 用真的瀏覽器打開網頁 ----------
    raw_before = (PJ / 'flow.config.json').read_text('utf-8')
    api('/api/config', {'changes': {'uses_models': ['handmade']}})
    odd = PJ / 'models' / 'axe' / 'human-feedback.md'; odd.write_bytes('刀口太鈍'.encode('cp950'))      # 不是 UTF-8 的檔案：介面讀不懂
    dom = page_dom(f'http://127.0.0.1:{port}/')
    m_ = re.search(r'<pre id="probe">(.+?)</pre>', dom, re.S)
    import html as html_
    r = json.loads(html_.unescape(m_[1])) if m_ else {}
    check('S4 網頁打得開、沒有任何錯誤', r and r['errors'] == [], r.get('errors') if r else dom[-1500:])
    r = r or dict.fromkeys(('srcNames', 'srcLicense', 'noInputs', 'srcKept', 'srcSaved', 'tabs', 'env', 'stages', 'model', 'boxHead', 'manualHead', 'manualFiles', 'code', 'run', 'order', 'pick', 'queue', 'settings'), '')
    check('專案在別的地方換掉了：這一頁說清楚是哪個專案的內容，並請你重新整理', r and '還是 other 的內容' in r['moved'][0] and '重新整理' in r['moved'][0] and r['moved'][1] is True, r.get('moved'))
    check('啟動動畫：打開就播，點一下就進主畫面；設定頁可以關，預設開', r.get('intro') == [True, True] and r.get('introGone') is True and r.get('introOff') == 'off', {k: r.get(k) for k in ('intro', 'introGone', 'introOff')})
    check('#23 介面的模型卡片從 data- 屬性讀名稱，點了照常選到模型', r['model'] == 'box', r['model'])
    check('素材的欄位：一個檔案一組；換到別的模型再回來，沒存的修改還在；存檔後可以開工', r['srcNames'] == ['wood.png'] and r['srcLicense'] == '' and r['noInputs'] is True and r['srcKept'] == 'CC0' and r['srcSaved'] and r['srcSaved']['problems'] == []
          and r['srcSaved']['rows']['wood.png']['license'] == 'CC0', {k: r[k] for k in ('srcNames', 'srcLicense', 'noInputs', 'srcKept', 'srcSaved')})
    check('正在打字時不重畫模型頁；打好的字、勾選在重畫後還在，換一個模型就是空的', (r.get('typing'), r.get('typed'), r.get('fresh')) == ([True, True], [True, '刀口', True, False], ['', False]), {k: r.get(k) for k in ('typing', 'typed', 'fresh')})
    check('讀不懂的檔案：說原因，不能存（不會把原本的內容蓋掉）', r.get('unread') and 'UTF-8' in r['unread'][0] and r['unread'][1:] == [True, True, False] and odd.read_bytes() == '刀口太鈍'.encode('cp950'), r.get('unread'))
    check('很快地連點兩個檔案：顯示的是最後點的那一份（以前會是先點的，存檔就存錯檔案）', r.get('race') == (PJ / 'models' / 'axe' / 'checklist.md').read_text('utf-8'), r.get('race'))
    check('報告裡有編號的清單照原本的號碼顯示', r.get('md') == '<ol start="1"><li>甲</li><li>乙</li></ol>\n<ol start="3"><li>丙</li></ol>\n<ul><li>丁</li></ul>', r.get('md'))
    check('S4 分成模型、程式、組合三區，各自顯示狀態', r['tabs'][1:4] == ['models', 'code', 'combine'] and len(r['stages']) == 3 and '1／1 個已發布' in r['stages'][0]
          and '還不能開始' in r['stages'][1] and '還不能開始' in r['stages'][2], (r['tabs'], r['stages']))
    check('S4 程式和組合各自說得出為什麼還不能開始', '還不能開始' in r['code'] and '還不能開始' in r['run'] and str(GAME.name) in r['code'], (r['code'], r['run']))
    w_ = r.get('way') or ['', None]
    check('「② 程式」：還沒選做法時只問要怎麼做；選哪個就只出現哪個的「本輪任務」', '照計畫做' in w_[0] and '一次做完' in w_[0] and w_[1:] == ['', [False, False, False], 'once', [True, False, False], 'plan', [False, True, False]], w_)
    check('「② 程式」：AI 會參考的四個檔案都說明是什麼、什麼時候要改、不改會怎樣', all(x in r.get('files', '') for x in ('設計文件', '你的意見', '驗收清單', '截圖清單', '什麼時候要改')) and r.get('fileButtons') == 4, (r.get('files'), r.get('fileButtons')))
    check('「② 程式」：檔案在同一頁打開、改、存檔，再按一次收起來', '鏡頭不要晃' in str((r.get('fileSaved') or ['', ''])[1]) and r.get('fileClosed') is True, r.get('fileSaved'))
    check('S4 左下角的軟體：Blender、Godot、Claude Code、Git 都正常；GUT 正常時不列', r['env'] == ['Blender+', 'Godot+', 'Claude Code+', 'Git+'], r['env'])
    s_ = r.get('soft') or ['', '']
    check('「軟體」頁：按左下角的名字就打開，四個都正常就說不用做任何事', '都正常，不用做任何事' in s_[0] and all(n in s_[0] for n in ('Blender 5.3', 'Godot 4.8', 'Claude Code', 'Git')) and '關閉' in s_[1], s_)
    s_ = r.get('site') or ['', '', '']
    check('「軟體」頁：Claude Code 只顯示有沒有，沒有按鈕要選；沒有的話說桌面 app 不行，給官方說明的連結', s_[3:] == [0, 0] and '找不到 Claude Code' in s_[0] and '桌面 app 不行' in s_[0] and '會自己找到' in s_[0] and '裝法' not in s_[1] and str(s_[2]).startswith('https://code.claude.com/'), s_)
    s_ = r.get('softBad') or ['', 0, 0]
    check('「軟體」頁：找不到的說原本在哪裡、什麼不能做；綠色按鈕只有一個；還有遊戲在用的舊版沒有「清掉」', '找不到 Godot、找不到 Git' in s_[0] and '原本在 C:' in s_[0] and '重新安裝…' in s_[0] and s_[0].count('現在不能：') == 1 and '現在不能：甲、乙' in s_[0] and '現在可以：丙' in s_[0] and '搬木箱' in s_[0] and s_[1:] == [1, 0], s_)
    check('要 AI 做、但沒有 Claude Code：說現在找不到，不是壞掉，也說桌面 app 不行，直接給官方說明的連結', '現在找不到' in r['needAi'][0] and '桌面 app 不行' in r['needAi'][0] and r['needAi'][1].startswith('https://code.claude.com/') and r['needAi'][2:] == [False, True], r.get('needAi'))
    check('還缺別的：連結和「到軟體處理」都有', 'Git 到「軟體」可以補裝' in r['needBoth'][0] and r['needBoth'][1:] == [False, False], r.get('needBoth'))
    who, ask = r.get('who') or [''] * 5, '這是玩家控制的角色嗎？'
    check('會動的模型：動作還沒做、門都不問；像會走路的才問，預設是「不是」；選「是」會照名稱配好按鍵並列出來', ask not in who[0] + who[1] and '動作' not in who[0] and '點選播放' in who[1] and ask in who[2] and '改按鍵' not in who[2] and '打開檢視器試試看' in who[2]
          and all(t in ' '.join(who[3].split()) for t in ('W A S D 走路', '空白鍵 衝刺', '左鍵 攻擊', 'E special', '改按鍵')) and (who[4]['idle'], who[4]['forward'], who[4]['side'], who[4]['face']) == ('idle', 'walk_forward', 'walk', 'mouse'), who)
    check('會動的模型：從名稱看不出站著、走路，才開視窗問，而且只問這兩個', r.get('whoAsk') == [True, '哪個是站著、哪個是走路？', True], r.get('whoAsk'))
    check('「變更…」：先選好「維持現在這樣」，選了別的才能按確定；已經在用的那一個不重複列', r.get('ways') == [['維持現在這樣（完整安裝）', '改用電腦上另一個 Blender 9.9（不用下載）', '換成免安裝版（下載約 400 MB）'], True, False, ['維持現在這樣（完整安裝）', '換回之前下載的免安裝版（不用下載）', '改用電腦上另一個 Blender 9.9（不用下載）']], r.get('ways'))
    check('缺 Blender 時做模型：說「這個需要 Blender」；檢查遊戲用不到就不擋', r.get('need') == [False, '這個需要 Blender', True], r.get('need'))
    e_ = r.get('engine') or [None] * 7
    check('舊專案還沒決定換不換版本：先問，不直接開始；自動跳出來的只問一次', e_[0] is False and e_[1] is True and '要不要換成新版' in e_[2] and '4.7 → 4.8' in e_[3] and '回到這個備份' in e_[3] and e_[4] == ['等一下再決定', '先繼續用舊的', '備份並換'] and e_[5:] == [True, False], e_)
    check('S4 自己做的模型：只顯示 source.blend 的檔名，沒有輪數，按鈕是「檢查模型」', 'source.blend' in r['manualHead'] and '檢查模型' in r['manualHead'] and '最多' not in r['manualHead'].split('自己看')[0]
          and not any('build_model' in f or '.blend' in f for f in r['manualFiles']) and '開始做模型' in r['boxHead'], (r['manualHead'], r['manualFiles']))
    check('S4 排隊：照勾選的順序，看得到第幾個', r['order'] == ['refcar', 'box'] and '第 1 個' in r['pick'] and '第 2 個' in r['pick'], (r['order'], r['pick']))
    # 沒有顯示卡、不能畫 3D 的瀏覽器（在背景跑的 Edge 可能就是）：退回平面，並說明原因
    m3 = r.get('map') or [None] * 6
    check('3D 地圖：發布的模型立起來，切回平面就關掉；這個瀏覽器不能畫 3D 時退回平面', (m3 == [True, ['handmade'], False, True, '', '3d'] or m3[:4] == [False, [], True, False] and '3D 地圖打不開' in m3[4]) and r.get('flat') == [None, True, False, 0], (r.get('map'), r.get('flat')))
    check('觸控板兩指縮放：整個介面不會被縮放，一般捲動照常，左右滑不會換頁', r.get('pinch') == [True, True, False, 'none'], r.get('pinch'))
    check('在 3D 地圖上兩指縮放：放大地圖，指著的模型留在原地；一般捲動不縮放；縮回來就回到中間', m3[0] is not True or r.get('mapZoom') == [[1, 1.5, 1.5], [0, True], 0], r.get('mapZoom'))
    o_ = r.get('outside') or [''] * 4 + [['']]
    check('工作和紀錄的名稱是白話，加上開始時間', re.fullmatch(r'▶ 寫遊戲 (\d\d-\d\d )?\d\d:\d\d', r.get('chip', '').strip()) and r.get('names') == [['做模型 my-axe', '12-26 10:12'], ['寫遊戲', '12-26 10:12'], ['組合遊戲', '12-26 10:12'], ['檢查遊戲', ''], ['試玩', '12-26 10:12'], ['other', '']], (r.get('chip'), r.get('names')))
    check('執行紀錄的結果都有白話，不會顯示英文代號', r.get('states') == [], r.get('states'))
    check('別處開的工作：輸出列寫出進度和跑了多久，沒有停止按鈕；存檔前會提醒', '執行中：寫遊戲（專案 t）' in o_[0] and '第 2 輪' in o_[0] and '從別處開始的' in o_[0] and '1 小時 5 分鐘' in o_[0] and o_[1] == 'none' and '進度：第 2 輪' in o_[2]
          and o_[3] is False and '不是從這個介面開始的' in o_[4][0], o_)
    check('紀錄寫著還在做的：真的在跑、中斷了、分不出來，三種說法不同', r.get('live') == ['進行中，第 2 輪 看紀錄', '做到一半中斷了 做完 1 輪 看紀錄', '進行中（或中途被停止） 做完 1 輪 看紀錄'], r.get('live'))
    check('S4 設定頁沒有網頁版的項目', '截圖' in r['settings'] and not re.search('webgpu|瀏覽器|建置|幀時間', r['settings'], re.I), r['settings'][-600:])
    (PJ / 'flow.config.json').write_text(raw_before, 'utf-8')
finally:
    srv.terminate(); srv.wait()

finish()
