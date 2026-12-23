"""介面（gui/server.py、index.html）的測試。不需要真的瀏覽器視窗，但會開一次 Godot 檢視器"""
import urllib.request
from common import *

O = load_orch()
mcl = PJ / 'checks' / 'model-checklist.md'
add_model('axe', spec_json('axe', [-1, -1, -1], [1, 1, 1]))
add_model('box', spec_json('box', [-3, -3, -3], [3, 3, 3], [{**ISO, 'describe': '方塊'}]), box_py(0.3, 0.3, 0.3))
(add_model('refcar', spec_json('refcar', [-0.15] * 3, [0.15] * 3, [{**ISO, 'describe': '車'}]), box_py(0.3, 0.3, 0.3)) / 'ref.png').write_bytes(png1x1())
# 一個真的發布過的 manual 模型（.blend 用腳本存出來）
mspec = json.loads((TOWER / 'spec.json').read_text('utf-8')); mspec.update(name='handmade', source='manual')
mt = add_model('handmade', json.dumps(mspec, ensure_ascii=False))
code = ("import bpy,runpy;bpy.ops.wm.read_factory_settings(use_empty=True);"
        f"runpy.run_path({str(TOWER / 'build_model.py')!r})['build']();bpy.ops.wm.save_as_mainfile(filepath={str(mt / 'source.blend')!r})")
subprocess.run([os.environ['BLENDER'], '--background', '--factory-startup', '--python-expr', code], capture_output=True, stdin=subprocess.DEVNULL)
orch('model', 'handmade'); orch('release', 'handmade')

# ---------- GUI：檢視器頁面隔離 ----------
lab = PJ / 'workspace' / 'lab'; lab.mkdir(parents=True, exist_ok=True)
(lab / 't.html').write_text("""<!doctype html><html><body><script>
(async () => { const r = {origin: self.origin, secure: isSecureContext, gpu: !!navigator.gpu, adapter: false, api: 'not-tried'};
  try { r.adapter = !!(navigator.gpu && await navigator.gpu.requestAdapter()); } catch (e) {}
  try { const t = new URLSearchParams(location.search).get('t');
        const x = await fetch('/api/overview', {headers: {'X-Token': t}}); r.api = 'reached ' + x.status; } catch (e) { r.api = 'blocked'; }
  window.__r = r; })();
</script></body></html>""", 'utf-8')
# FAKE_SCENARIO=model_slow：介面啟動的工作裡，假開發者會偷改清單後一直不結束（測「按停止」用；其他介面測試不會啟動工作）
srv = subprocess.Popen([PY, str(SB / 'gui' / 'server.py'), '--no-browser', '--port', '8799'], cwd=SB, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8',
                       env=dict(ENV, FAKE_SCENARIO='model_slow'))
try:
    port = int(re.search(r'127\.0\.0\.1:(\d+)', srv.stdout.readline()).group(1))
    html = urllib.request.urlopen(f'http://127.0.0.1:{port}/').read().decode('utf-8')
    token = re.search(r"const TOKEN = '([^']+)'", html).group(1)
    hdr = urllib.request.urlopen(f'http://127.0.0.1:{port}/ws/lab/t.html?t={token}').headers.get('Content-Security-Policy')
    check('#4 檢視器頁面有 sandbox 標頭', hdr == 'sandbox allow-scripts', hdr)

    def http_status(path, token_q=True):
        try:
            r = urllib.request.urlopen(f'http://127.0.0.1:{port}{path}' + (f'?t={token}' if token_q else ''))
            return r.status, r.headers.get('Content-Type')
        except urllib.error.HTTPError as e:
            return e.code, None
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
            return e.code, None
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

    # #22 介面存設定：只寫入改過的項目，你檔案裡沒寫的項目（model_viewport、models.model_code）繼續用工具的預設值
    raw_before = (PJ / 'flow.config.json').read_text('utf-8')
    code_, _ = api('/api/config', {'changes': {'max_rounds': 7, 'perf.target_avg_ms': 20}})
    raw_ = json.loads((PJ / 'flow.config.json').read_text('utf-8'))
    check('#22 介面存設定：只寫入改過的項目，沒動的項目不會被寫進設定檔',
          code_ == 200 and raw_['max_rounds'] == 7 and raw_['perf']['target_avg_ms'] == 20 and 'model_viewport' not in raw_ and 'model_code' not in raw_['models'], raw_)
    code_, _ = api('/api/newmodel', {'name': 'gm1', 'add_to_uses': True})
    raw_ = json.loads((PJ / 'flow.config.json').read_text('utf-8'))
    check('#22 新增模型並加進遊戲用到的模型：只改 uses_models', code_ == 200 and raw_['uses_models'] == ['gm1'] and 'model_viewport' not in raw_, raw_)
    gspec = json.loads((PJ / 'models' / 'gm1' / 'spec.json').read_text('utf-8'))
    check('S1 新增模型的範本有接合規格待填；沒填好不會開工', gspec['source'] == 'script' and '【' in gspec['contract']['bbox_min'][0] and O.spec_problems(PJ / 'models' / 'gm1'), gspec)
    check('S1 介面總覽：帶出做法與發布狀態，剛發布的沒有警告',
          {m['name']: m['source'] for m in ov['models']}.get('handmade') == 'manual' and
          next(m for m in ov['models'] if m['name'] == 'handmade')['released'] == {'version': 1, 'dry_run': False, 'tampered': False, 'newer': False}, ov['models'])
    check('#22 設定項目名稱不合法 → 拒絕，不存檔', api('/api/config', {'changes': {'a..b': 1}})[0] == 400 and api('/api/config', {'config': {}})[0] == 400)
    (PJ / 'flow.config.json').write_text(raw_before, 'utf-8'); rm(PJ / 'models' / 'gm1')

    # #23 名稱有引號、括號的資料夾（可能是 AI 用 node 建的）不會出現在介面上，避免變成網頁裡的程式碼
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
    code_, ov_ = api('/api/overview')
    check('#16 介面總覽帶出目前專案與專案清單', code_ == 200 and ov_['project'] == 't' and ov_['projects'] == ['t'], ov_ and ov_.get('projects'))
    code_, r_ = api('/api/project/new', {'name': 't2', 'game': 'g2'})
    check('#16 介面新增專案：建好並切換過去', code_ == 200 and (SB / 'projects' / '.current').read_text('utf-8') == 't2'
          and (SB / 'projects' / 't2' / 'g2' / 'shots.json').exists(), r_)
    check('#16 切到新專案後，畫面上的模型清單是新專案的（空的）', api('/api/overview')[1]['models'] == [])
    check('#16 介面新增專案：名稱不合法 → 拒絕', api('/api/project/new', {'name': '../x'})[0] == 400 and not (SB / 'x').exists())
    code_, _ = api('/api/project/use', {'name': 't'})
    check('#16 介面切換回原本的專案', code_ == 200 and api('/api/overview')[1]['project'] == 't')
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.launch(headless=True, channel='chromium', args=['--enable-unsafe-webgpu'])
        pg = br.new_page(); pg.goto(f'http://127.0.0.1:{port}/ws/lab/t.html?t={token}')
        pg.wait_for_function('window.__r', timeout=20000); r = pg.evaluate('window.__r')
        pg2 = br.new_page(); perrs = []; pg2.on('pageerror', lambda e: perrs.append(str(e)))
        pg2.goto(f'http://127.0.0.1:{port}/')
        ok_api = pg2.evaluate(f"fetch('/api/overview', {{headers: {{'X-Token': '{token}'}}}}).then(x => x.status)")
        # 按鈕改成從 data- 屬性讀名稱之後，點模型卡片照常能選到模型
        pg2.wait_for_selector('.mcard[data-name="box"]', state='attached', timeout=15000)
        pg2.evaluate("document.querySelector('.mcard[data-name=\"box\"]').click()")
        cur_model = pg2.evaluate('CUR_MODEL')
        br.close()
    check('#23 介面的模型卡片從 data- 屬性讀名稱，點了照常選到模型、頁面沒有錯誤', cur_model == 'box' and not perrs, (cur_model, perrs))
    check('#4 隔離後的頁面呼叫不到介面 API', r['api'] == 'blocked' and r['origin'] == 'null', r)
    check('#4 對照組：介面本身照常能呼叫 API', ok_api == 200, ok_api)
    check('#4 隔離後的頁面仍是安全環境、WebGPU 仍可用（檢視器照常能跑）', r['secure'] and r['gpu'], r)
    print('     （隔離頁面拿不拿得到顯示卡：', r['adapter'], '）')
finally:
    srv.terminate(); srv.wait()

finish()
