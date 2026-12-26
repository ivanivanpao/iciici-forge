"""語言：每種語言都翻齊了（少一句、多一句、{…} 對不起來都不行）、選語言的規則、用英文時檢查一樣嚴。
會用 Blender 和 Godot 截圖，也用 Windows 內建的 Edge 在背景打開介面。補翻譯用 tests/words.py，會列出少了哪些"""
import ast, base64, threading, urllib.request
from common import *
import words as W

HANZI = re.compile('[\u4e00-\u9fff]')
CODES = sorted(f.stem for f in (REAL / 'lang').glob('*.json'))

# ---------- 每一種語言都翻齊 ----------
need = W.words()
check('找得到要翻的句子（抓句子的程式沒有壞掉）', len(need) > 2300 and {Path(f).name for f in need.values()} >= {'orchestrator.py', 'update.py', 'server.py', 'index.html', 'install.ps1', 'hud.gd', 'model_steps.py'}, len(need))
for c in CODES:
    bad = W.problems(c, need)
    check(f'{c}：每一句都翻了，沒有多的，{{…}} 對得起來', not bad, bad[:30])
old = (REAL / 'install.ps1').read_text('utf-8-sig')
check('install.ps1 帶著的翻譯跟 lang/ 一樣（不一樣就執行 tests/words.py）', W.installer(old).replace('\r\n', '\n') == old.replace('\r\n', '\n'))
two = {'_name': 'X', **{k: 'x' for k in list(need)[1:]}, '沒有這一句': 'x'}; f_ = SB / 'lang' / 'xx.json'; f_.write_text(json.dumps(two), 'utf-8')
folder, W.L.FOLDER = W.L.FOLDER, SB / 'lang'
got = W.problems('xx', need); W.L.FOLDER = folder; f_.unlink()
check('少翻一句、多一句、{…} 沒寫，都抓得出來', any(x.startswith('少翻') for x in got) and '用不到了：沒有這一句' in got and any(x.startswith('{…} 對不起來') for x in got), got[:5])


def loose():
    """給人看、卻沒有包 T() 的中文：新寫的句子忘了包，就翻不到"""
    out = []
    say = {'print', 'log', 'exit', 'Stop', 'RuntimeError', 'ValueError', 'SystemExit', 'say', 'error', 'add_argument', 'add_parser', 'ArgumentParser', 'bad'}

    def python(n, f, shown):
        for x in ast.iter_child_nodes(n):
            on = shown
            if isinstance(x, ast.Call):
                name = getattr(x.func, 'id', getattr(x.func, 'attr', ''))
                on = False if name == 'T' else True if name in say else on
            if isinstance(x, ast.Constant) and isinstance(x.value, str) and on and HANZI.search(x.value) and x.value != '參考圖 ':      # 參考圖：紀錄檔裡的鍵
                out.append(f'{f}:{x.lineno} {x.value[:60]}')
            python(x, f, on)
    for f in ('orchestrator.py', 'update.py', 'templates/checks/arch_check.py', 'templates/checks/basics_check.py', *(str(p.relative_to(REAL)) for d in ('gui', 'gates') for p in (REAL / d).rglob('*.py'))):
        python(ast.parse((REAL / f).read_text('utf-8')), f, False)

    def script(s):
        toks = W._script(s, 0)[0]
        for n, (kind, v) in enumerate(toks):
            before = toks[n - 1][1] if n and toks[n - 1][0] == 'code' else ''
            if kind == 'str' and HANZI.search(v) and not re.search(r'(?<![\w$.])T\($', before):
                out.append('index.html ' + v[:60])
            if kind == 'tpl':
                out.extend('index.html ' + x[:60] for x in v[::2] if HANZI.search(x) and not re.search(r'(?<![\w$.])T$', before))
                for x in v[1::2]:
                    script(x)
    script(W.html_script((REAL / 'gui/index.html').read_text('utf-8')))
    return out


check('給人看的句子都包了 T()，不會有一句翻不到', not loose(), loose()[:20])

# ---------- 範本 ----------
bad = []
for c in CODES:
    for f in [p for p in (REAL / 'templates' / c).rglob('*') if p.is_file()]:
        a, b = (REAL / 'templates' / f.relative_to(REAL / 'templates' / c)), f
        if not a.is_file():
            bad.append(f'{b} 沒有對應的原文'); continue
        x, y = a.read_text('utf-8'), b.read_text('utf-8')
        if x.count('【') != y.count('【') or len(re.findall(r'(?m)^\s*- ', x)) != len(re.findall(r'(?m)^\s*- ', y)) or len(re.findall(r'(?m)^#+ ', x)) != len(re.findall(r'(?m)^#+ ', y)):
            bad.append(f'{b.name}：要填的地方、條列或標題的數量跟原文不同')
        code = [re.sub(r'(?m)#.*$', '', re.sub(r'"[^"]*"', '""', s)) for s in (x, y)] if f.suffix == '.gd' else ['', '']
        if code[0] != code[1] or f.suffix == '.json' and [sorted(s) for s in json.loads(x)['shots']] != [sorted(s) for s in json.loads(y)['shots']]:
            bad.append(f'{b.name}：內容跟原文不同')
check('其他語言的專案範本跟原文一樣完整', not bad, bad)

# ---------- 選哪一種 ----------
check('測試不會寫到這台電腦真正的語言設定', W.L.SAVED == TMP / 'language.txt', W.L.SAVED)
have = W.L.languages()
check('Windows 是中文就用中文，其他都用英文', [W.L.pick(x, have) for x in ('zh-TW', 'zh-CN', 'en-US', 'ja-JP', '')] == ['zh-Hant', 'zh-Hant', 'en', 'en', 'en'], have)
os.environ.pop('FORGE_LANG'); W.L.save('en'); saved = W.L.current(); (TMP / 'language.txt').write_text('壞掉', 'utf-8'); broken = W.L.current(); (TMP / 'language.txt').unlink(); os.environ['FORGE_LANG'] = 'zh-Hant'
check('記得選過的；記錄壞掉就重新看 Windows，不會打不開', saved == 'en' and broken in have, (saved, broken))
W.L.use('en'); a = W.L.T('沒有這一句 {x}', x=1); b = W.L.page('<p title="取消">取消 <b>x</b></p><!-- 取消 --><script>"取消"</script>'); W.L.use('zh-Hant')
check('沒翻到的句子照原文顯示；網頁裡的註解和程式不換', a == '沒有這一句 1' and '<!-- 取消 --><script>"取消"</script>' in b and 'title="Cancel"' in b, (a, b))

# ---------- 用英文做一次 ----------
EN = {'FORGE_LANG': 'en'}
allowed = re.compile(r'「量到：」|高, 中|遊戲 or 模型|_備份|測試 資料夾')


def left(text):
    """英文畫面上剩下的中文"""
    return [x for x in text.splitlines() if HANZI.search(allowed.sub('', x.replace(str(TMP), '')))][:8]


rc, out = orch('new-project', 'hello', **EN); p = SB / 'projects' / 'hello'
check('用英文建立專案：訊息、任務、清單、截圖說明都是英文', rc == 0 and not left(out) and '## Completion criteria' in (p / 'TASK.md').read_text('utf-8') and not HANZI.search((p / 'prompt.md').read_text('utf-8') + (p / 'game/shots.json').read_text('utf-8') + (p / 'game/acceptance/start.gd').read_text('utf-8')), out)
rc, out = orch('status', **EN)
check('status 是英文', rc == 0 and not left(out), left(out))
rc, out = orch('--help', **EN)
check('指令的說明是英文', rc == 0 and not left(out), left(out))

orch('use', 't')
sys.path.insert(0, str(SB / 'gui')); import server as S
S.set_language('en')
try:
    S.new_model({'name': 'chest', 'title': 'Chest', 'source': 'script', 'style': 'lowpoly', 'steps': {'rig': 'script', 'anim': 'script'}, 'add_to_uses': False})
    d = PJ / 'models' / 'chest'; spec, md = (d / 'spec.json').read_text('utf-8'), (d / 'spec.md').read_text('utf-8')
    O = S.orch()
    check('用英文新增模型：規格是英文，還沒填的地方一樣擋得下來', not HANZI.search(spec + md) and '【' in spec and '【' in md, (spec, md))
    check('英文規格的「## Motion」一樣只算動作的部分', O.MOTION_SECTION.search(md) is not None, md)
finally:
    S.set_language('zh-Hant')
rc, out = orch('model', 'chest', '--rounds', '1', **EN)
check('英文規格沒填完：一樣不能開工，說明是英文', not list((PJ / 'workspace').glob('model-chest-*')) and "Can't start yet" in out and not left(out), out)

# 檢查的結果跟中文一模一樣，只有字不同
ENV['FORGE_LANG'] = 'zh-Hant'
bad_spec = json.loads(spec_json('box', [-3, -3, -3], [3, 3, 3], [{**ISO, 'describe': 'box'}])); good_spec = json.loads(spec_json('ok', [-0.15] * 3, [0.15] * 3, [{**ISO, 'describe': 'box'}]))
res = {}
for lang in ('zh-Hant', 'en'):
    ENV['FORGE_LANG'] = lang
    res[lang] = [gate_model(f'{n}-{lang}', box_py(0.3, 0.3, 0.3) + more, s)[0] for n, s, more in (('bad', bad_spec, ''), ('good', good_spec, ''), ('ban', good_spec, '\nimport socket\n'))]
ENV['FORGE_LANG'] = 'zh-Hant'
shape = {k: [(r.get('ok'), len(r.get('failed_checks') or []), len(r.get('violations') or []), len(r.get('passed_checks') or [])) for r in v] for k, v in res.items()}
check('模型關卡：用英文時過不過、錯幾項跟中文一樣', shape['zh-Hant'] == shape['en'] and [x[0] for x in shape['en']] == [False, True, False], shape)
text = json.dumps([[r.get(k) for k in ('errors', 'failed_checks', 'violations', 'passed_checks')] for r in res['en']], ensure_ascii=False)
check('模型關卡：英文的結果沒有中文', not left(text), left(text))

add_model('refcar', json.dumps(good_spec | {'name': 'refcar'}), box_py(0.3, 0.3, 0.3), '# car')
clear_calls(); rc, out = orch('model', 'refcar', '--rounds', '1', **EN); st, run_dir = last_run('model-refcar-'); calls = fake_calls()
check('用英文做模型：照樣通過；請 AI 用英文寫，嚴重度等程式要讀的字不變', st['state'] == 'approved' and calls and all('一律用 English 寫' in c['prompt'] and '嚴重度（「高」「中」「低」）' in c['prompt'] for c in calls), (st, out[-800:]))
check('中文時提示詞跟以前一樣，沒有多那一段', '一律用' not in (orch('model', 'refcar', '--rounds', '1')[1] + ''.join(c['prompt'] for c in fake_calls()[len(calls):])))
rep = (run_dir / 'REPORT.md').read_text('utf-8')
check('英文的報告', '# ' in rep and not [x for x in left(rep) if '假' not in x], left(rep))
rc, out = orch('release', 'refcar', **EN)
check('英文也能發布', rc == 0 and (PJ / 'models/_released/refcar/release.json').is_file() and not left(out), out)

# ---------- 介面 ----------
idx = SB / 'gui' / 'index.html'
idx.write_text(idx.read_text('utf-8').replace('</body>', '''<pre id="probe"></pre><script>
const perrs = []; addEventListener('error', e => perrs.push(e.message)); addEventListener('unhandledrejection', e => perrs.push(String(e.reason)));
window.confirm = () => false; window.alert = t => perrs.push('alert: ' + t);
(async () => {
  const wait = async f => { for (let i = 0; i < 100 && !f(); i++) await new Promise(r => setTimeout(r, 100)); }, seen = {}, spill = [];
  await wait(() => OV && document.querySelector('.mcard')); const intro = $('intro'); if (intro) intro.click(); await wait(() => !$('intro'));
  for (const b of document.querySelectorAll('#nav button')) { b.click(); await new Promise(r => setTimeout(r, 600)); seen[b.dataset.tab] = document.body.innerText;
    for (const x of document.querySelectorAll('section.on *')) if (!x.children.length && x.textContent.trim() && x.clientWidth && x.scrollWidth > x.clientWidth + 1 && getComputedStyle(x).overflowX === 'visible') spill.push(b.dataset.tab + '：' + x.textContent.trim().slice(0, 40)); }
  $('probe').textContent = btoa(unescape(encodeURIComponent(JSON.stringify({seen, spill, errs: perrs, lang: document.documentElement.lang, pick: $('lang').value, langs: [...$('lang').options].map(o => o.value)}))));
})();
</script></body>'''), 'utf-8')


def page(lang):
    S.set_language(lang)
    srv, url = S.open_server()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        dom = page_dom(url)
        m = re.search(r'<pre id="probe">([^<]+)</pre>', dom)
        return json.loads(base64.b64decode(m[1]).decode('utf-8')) if m else {'dom': dom[-1500:]}
    finally:
        srv.shutdown(); S.set_language('zh-Hant')


r = page('en')
own = re.compile(r'繁體中文|t／|方塊')                            # 語言選單上的名稱、測試專案自己的內容
rest = {k: [x for x in v.splitlines() if HANZI.search(own.sub('', x))][:6] for k, v in r.get('seen', {}).items()}
check('介面換成英文：每一頁都打得開，沒有剩下中文', r.get('lang') == 'en' and r.get('pick') == 'en' and r['langs'] == ['zh-Hant', *CODES] and not r['errs'] and len(rest) >= 6 and not any(rest.values()), (rest, {k: v for k, v in r.items() if k != 'seen'}))
check('英文比較長，也不會超出自己的格子、疊到旁邊的字', r.get('spill') == [], r.get('spill'))
finish()
