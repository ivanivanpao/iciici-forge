#!/usr/bin/env python3
"""
iciici Forge 的圖形化操作介面（本機網頁伺服器，只用 Python 標準函式庫）

用法：.venv/Scripts/python.exe gui/server.py   （或雙擊專案根目錄的 gui.bat）
啟動後會自動用瀏覽器打開 http://127.0.0.1:<埠號>/
要用獨立視窗開（沒有網址列和分頁），執行 gui/app.py：它開的是同一個伺服器和網頁

安全設計：
  - 只綁定 127.0.0.1，區網其他電腦連不進來
  - 檢查 Host 標頭，擋掉 DNS rebinding（惡意網站把自己的網域指到 127.0.0.1）
  - 每次啟動產生一組隨機 token，嵌在頁面裡；所有 API 都要帶 token，其他網站的頁面拿不到它
  - 只能讀寫白名單內的檔案（你該寫的規格、任務、清單、設定、agents.local/ 的客製角色說明）；
    build_model.py 等 AI 管的檔案、工具內建的 agents/ 只能看
  - 按鈕只會執行 orchestrator.py 的既有指令，參數都經過檢查。
    但設定檔裡的 extra_checks、notify_cmd 本來就是「會被執行的指令」，能改設定就等於能決定執行什麼
  - workspace 裡只提供報告、紀錄和截圖，不提供網頁檔（AI 寫的網頁打開後能操作這個介面）
"""
import argparse, base64, datetime, hashlib, importlib, json, os, re, secrets, shutil, subprocess, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

sys.dont_write_bytecode = True                 # 匯入 orchestrator 時不要產生 __pycache__ 資料夾

ROOT = Path(__file__).resolve().parent.parent
GUI = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / 'gates')]
import language
from language import T
from godot_common import Leash
import update

TOKEN = secrets.token_urlsafe(24)
START = secrets.token_hex(8)                                    # 這次啟動的編號：網頁靠它判斷啟動動畫播過了沒
BRAND = {'logo.png': 'image/png', 'icon.png': 'image/png', 'intro.mp4': 'video/mp4', 'oxanium.woff2': 'font/woff2'}       # gui/brand/ 裡提供給網頁的檔案
SCRIPTS = ('/map3d.js', '/vendor/three.js')                     # 3D 地圖的程式，切到 3D 才會要
NAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,40}$')     # 模型名稱：英數字、底線、連字號
SWITCH, LOADED = threading.RLock(), None                       # 切換目前專案時用的鎖、上次讀進來的 orchestrator.py 的時間（見 orch）
ALLOWED_HOSTS = set()                                          # 啟動後依實際埠號填入


# ---------- 目前專案 ----------
# 介面所有頁面都針對「目前專案」（projects/.current）；切換專案就是改這個檔案，跟指令 use 一樣
def orch(reload=False):
    """匯入協調器並切到目前專案。reload：重讀程式與設定（總覽用，才會拿到最新狀態）"""
    global LOADED
    import orchestrator as O
    with SWITCH:                                                # 網頁會同時送好幾個要求，一個一個切，才不會讀到切到一半的狀態
        if reload and LOADED != (LOADED := (ROOT / 'orchestrator.py').stat().st_mtime_ns):      # 程式有換過才重讀
            O = importlib.reload(O)
        cur = O.current_project()
        if cur:
            O.set_project(cur)
    return O


def set_language(code):
    """換介面和訊息的語言，並記住。已經在跑的工作照原本的語言跑完"""
    if code not in language.languages():
        raise ValueError(T('沒有這種語言'))
    language.save(code); os.environ.pop('FORGE_LANG', None)
    with SWITCH:
        language.use(code)
        for m in ('glb', 'model_steps', 'model_gate', 'import_model', 'find_model', 'synth', 'person', 'update', 'orchestrator'):       # 有些文字在匯入時就定下來了，重新匯入才會換
            if m in sys.modules:
                importlib.reload(sys.modules[m])
        orch()


def pdir():
    """目前專案的資料夾；還沒有專案就丟出錯誤（訊息會顯示在介面上）"""
    O = orch()
    if not O.current_project():
        raise ValueError(T('還沒有專案，請先在上方按「新增專案」'))
    return O.P


def ws_dir():
    """目前專案的執行紀錄資料夾"""
    return pdir() / 'workspace'


# ---------- 設定與路徑 ----------
def cfg():
    """目前專案實際使用的設定（範本預設值＋你的設定），跟協調器讀到的一樣"""
    pdir()
    return orch().CFG


def models_dir():
    pdir()
    return orch().MODELS


def model_names():
    try:
        d = models_dir()
    except ValueError:                       # 還沒有專案
        return []
    # 只列名稱合法的資料夾：名稱會放進網頁，奇怪的字元（引號、括號）不讓它出現在畫面上
    return sorted(p.name for p in d.iterdir() if p.is_dir() and not p.name.startswith('_') and NAME_RE.match(p.name)) if d.exists() else []


def inside(p, base):
    try:
        Path(p).resolve().relative_to(Path(base).resolve())
        return True
    except ValueError:
        return False


def shots_spec_path():
    """遊戲的鏡頭清單（位置由設定決定）；必須在專案資料夾內且是 .json"""
    try:
        s, p0 = cfg().get('shots_spec'), pdir()
    except Exception:
        return None
    if not s:
        return None
    p = (p0 / s).resolve()
    return p if inside(p, p0) and p.suffix == '.json' else None


MODEL_EDITABLE = ('spec.md', 'spec.json', 'checklist.md', 'human-feedback.md', 'person.json', 'controls.json')
MODEL_READONLY = ('build_model.py', 'motion.py', 'reopen.md')


def resolve_file(rel, write=False):
    """把網頁傳來的相對路徑轉成實際路徑；不在白名單就回傳 None。
    agents/ 是工具內建的（在工具資料夾），其他檔案都在目前專案的資料夾裡"""
    rel = (rel or '').replace('\\', '/').strip('/')
    if not rel or '..' in rel.split('/'):
        return None
    parts = rel.split('/')
    if parts[0] == 'agents':
        base = ROOT
    else:
        try:
            base = pdir()
        except ValueError:
            return None
    p = (base / rel).resolve()
    if not inside(p, base):
        return None
    ok_write = (
        rel in ('prompt.md', 'TASK.md', 'human-feedback.md', 'flow.config.json')
        or (len(parts) == 2 and parts[0] in ('checks', 'agents.local') and parts[1].endswith('.md'))
        or (len(parts) == 3 and parts[0] == 'models' and NAME_RE.match(parts[1]) and parts[2] in MODEL_EDITABLE)
        or (len(parts) == 4 and parts[0] == 'models' and NAME_RE.match(parts[1]) and parts[2:] == ['inputs', 'SOURCES.md'])
        or (shots_spec_path() is not None and p == shots_spec_path())
    )
    ok_read = (ok_write or (len(parts) == 3 and parts[0] == 'models' and NAME_RE.match(parts[1]) and parts[2] in MODEL_READONLY)
               or (len(parts) == 2 and parts[0] == 'agents' and parts[1].endswith('.md')))     # 工具內建的角色說明：只能看，客製請放 agents.local/
    if write:
        return p if ok_write else None
    return p if ok_read else None


def write_text(p, text):
    """保留網頁送來的換行（\\n），不轉成 Windows 的 \\r\\n，避免整份檔案在 git 裡變成大量差異"""
    p.parent.mkdir(parents=True, exist_ok=True)
    import orchestrator as O
    with O.user_write(p):                    # user_write：同時跑多個工作時，讓它們知道這是你改的，不要還原；工作正在用的規格和清單會擋下
        O.swap_in(p, text.encode('utf-8'))


def raw_cfg():
    """專案自己的 flow.config.json 原樣內容（不合併範本預設值）。改設定時以它為底，只改有變的項目，
    你檔案裡沒寫的項目就繼續用工具的預設值"""
    f = pdir() / 'flow.config.json'
    return json.loads(orch().patient(lambda: f.read_text('utf-8-sig')))       # patient：另一個要求可能正好在換這個檔案，Windows 會說存取被拒


def save_raw_cfg(c):
    write_text(pdir() / 'flow.config.json', json.dumps(c, ensure_ascii=False, indent=2) + '\n')


def apply_changes(c, changes):
    """把 {"models.game_dev": "…", …} 這種「用點分隔的路徑: 新值」套進設定 c（中間缺的層會補上）"""
    if not isinstance(changes, dict):
        raise ValueError(T('設定格式錯誤'))
    for path, v in changes.items():
        ks = path.split('.') if isinstance(path, str) else []
        if not ks or not all(re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', k) for k in ks):
            raise ValueError(T('設定項目名稱不正確：{path!r}', path=path))
        a = c
        for k in ks[:-1]:
            if not isinstance(a.get(k), dict):
                a[k] = {}
            a = a[k]
        a[ks[-1]] = v
    return c


UNSAFE_CHARS_RE = re.compile(r'[\'"<>`\\&]')            # 執行紀錄的資料夾、檔案名稱有這些字元就不列（會放進網頁；中文檔名照常列出）


def safe_name(s):
    return bool(s) and not UNSAFE_CHARS_RE.search(s)


def controls_of(d):
    """檢視器的操作設定 models/<名稱>/controls.json。沒有這個檔案是 None；讀不懂是空的，重新設定會蓋掉它"""
    f = d / 'controls.json'
    if not f.exists():
        return None
    try:
        c = json.loads(f.read_text('utf-8-sig'))
        return c if isinstance(c, dict) else {}
    except (OSError, ValueError):
        return {}


def clip_names(d):
    """這個模型現在有哪些動作（名稱照接合規格）。規格寫了、動作還沒做的不算：打開檢視器也看不到"""
    mf = orch().motion_file(d)
    if not (mf or orch().source_file(d)).exists():
        return []
    try:
        return [n for n in orch().animations(json.loads((d / 'spec.json').read_text('utf-8-sig'))) if '【' not in n]
    except (OSError, ValueError, AttributeError):
        return []


SPARE_KEYS = [(1, 2), (32, 0), (69, 3), (81, 1), (70, 10), (67, 9)]      # 跟 moves.gd 的 SPARE 一樣：左鍵、空白鍵、E、Q、F、C，和手把的按鈕


def key_label(kind, code):
    if kind == 'button_index':
        return {1: '左鍵', 2: '右鍵', 3: '中鍵'}.get(code, '滾輪' if code in (4, 5) else str(code))
    return {32: '空白鍵', 4194305: 'Esc', 4194306: 'Tab', 4194309: 'Enter', 4194319: '←', 4194320: '↑', 4194321: '→', 4194322: '↓', 4194325: 'Shift', 4194326: 'Ctrl', 4194328: 'Alt'}.get(code, chr(code) if 32 < code < 127 else '?')


def game_input(game):
    """遊戲的按鍵（project.godot 的 [input]）：actions 是角色的招式（走路、瞄準、暫停、全螢幕和 Godot 內建的不算），label 是鍵的名稱，taken 是用掉了哪幾個備用的鍵"""
    try:
        part = re.search(r'(?ms)^\[input\]\s*$(.*?)(?=^\[\w+\]\s*$|\Z)', (Path(game) / 'project.godot').read_text('utf-8'))
    except OSError:
        part = None
    found = {}
    for name, body in re.findall(r'(?ms)^(\w+)=\{(.*?)^\}', part[1] if part else ''):
        keys = found[name] = []                              # [(種類, 欄位, 代碼)]
        for kind, args in re.findall(r'Object\(InputEvent(Key|MouseButton|JoypadButton),([^)]*)\)', body):
            code = {f: int(v) for f, v in re.findall(r'"(physical_keycode|keycode|button_index)":(\d+)', args)}
            field = 'button_index' if kind != 'Key' else 'physical_keycode' if code.get('physical_keycode') else 'keycode'
            keys.append((kind, field, code.get(field, 0)))
    label = lambda n: next((key_label(f, c) for k, f, c in found.get(n, []) if k != 'JoypadButton'), '')
    hit = lambda n: [i for i, (a, pad) in enumerate(SPARE_KEYS) if any(c == (pad if k == 'JoypadButton' else a) and (k != 'Key') == (k == 'JoypadButton' or a < 16) for k, f, c in found.get(n, []))]
    walk = [label(n) for n in ('move_up', 'move_left', 'move_down', 'move_right')]
    return {'actions': [{'name': n, 'label': label(n) or n, 'taken': hit(n)} for n in found if found[n] and not re.match(r'ui_|move_|aim_|camera_|pause$|fullscreen$', n)],
            'move': ' '.join(walk) if all(walk) else 'W A S D', 'aim': 'aim_left' in found}


def has_placeholder(p):
    """檔案裡還有【……】代表範本還沒填"""
    try:
        return '【' in p.read_text('utf-8')
    except Exception:
        return False


# ---------- 狀態總覽 ----------
def env_state(O):
    """需要的工具找不找得到：{名稱: 問題說明，沒問題是空字串}"""
    bad = O.tool_problems() if O.CFG else [T('找不到 {n}', n=n) for n, v in (('Godot', 'GODOT'), ('Blender', 'BLENDER')) if not os.environ.get(v)]
    claude = (O.CFG or {}).get('claude_bin') or 'claude'
    if not shutil.which(claude):             # 介面打開之後才裝好的，也要自己找到
        update.use_installed()
    bad = [b.split(T('，或在 flow.config.json 填 {key}').split('{')[0])[0] for b in bad]           # 設定檔的寫法留給指令看，介面上只說按哪裡
    out = {'Blender': next((b for b in bad if 'Blender' in b), ''), 'Godot': next((b for b in bad if 'Godot' in b), ''),
           'Claude Code': '' if shutil.which(claude) else T('找不到 Claude Code，要 AI 做的工作不能用。要的是終端機用的那個，只裝 Claude 桌面 app 不行'), 'Git': '' if shutil.which('git') else O.NO_GIT}
    for x in soft_list(run=False):           # 找得到，但版本不合或打不開。專案自己指定了別的，或還在用舊版的，不看這個
        own = O.CFG and (O.CFG.get(f"{x['id']}_bin") not in (None, '', x['id']) or x['id'] in O.ENGINE_BASE and x['id'] in O.engine_diff())
        if x['state'] == 'old' and not out.get(x['name']) and not own:
            out[x['name']] = T('{name} 不能用：{why}（{path}）。到「軟體」換一個', name=x['name'], why=x['why'], path=x['path'])
    try:
        O.gut_source()
    except ValueError as e:                  # GUT 是固定附上的，正常的時候不用列出來
        out['GUT'] = str(e)
    return out


def soft_list(run=True):
    """用到的四個軟體的狀態（見 update.software）；工具資料夾沒有 release.json 就是空的"""
    try:
        return update.software(run=run)
    except update.Stop:
        return []


def engine_state(O):
    """這個專案用哪一版的 Godot、Blender，要不要請使用者決定"""
    diff, pend = O.engine_diff(), O.engine_pending()
    old = [O.ENGINE_NAMES[k] + ' ' + a for k, (a, _) in diff.items() if k in O.ENGINE_BASE]
    return {'pending': O.engine_lines(pend) if pend else [], 'keep': T('、').join(old) if diff and not pend else '', 'lines': O.engine_lines(diff) if diff else [], 'backups': O.engine_backups()}


def latest_game_run(ws, kind):
    """寫程式（code）或組合（run）最近一次的紀錄"""
    pat = re.compile((r'code-' if kind == 'code' else '') + r'\d{8}-\d{6}(-\d+)?$')
    ds = [d for d in ws.iterdir() if pat.fullmatch(d.name) and (d / 'status.json').exists()] if ws.exists() else []
    if not ds:
        return None
    d = max(ds, key=lambda d: d.stat().st_ctime)
    try:
        st = json.loads((d / 'status.json').read_text('utf-8'))
    except ValueError:
        return None
    return {'id': d.name, 'state': st.get('state'), 'dry_run': bool(st.get('dry_run')), 'rounds': len(st.get('history', [])), 'round': st.get('round', 0), 'branch': st.get('branch'), 'base': st.get('base'),
            'integration': any(h.get('integration') for h in st.get('history', []))}


def stage_state(O, kind):
    """程式（code，關卡 1B）或整體（run，關卡 2）的狀態。blocked：現在不能開始的原因；ok：目前分支上的版本已經通過；why：還沒通過的原因"""
    try:
        blocked = O.game_problems(kind)
        if kind == 'run' and not blocked:
            blocked = [p for p in [O.approval_problem('code'), O.plan_wait()] if p]
        why = O.approval_problem(kind) if not O.game_problems('code') else T('還不能開始')
    except Exception as e:                       # 例如遊戲資料夾還沒有 git：顯示原因，不讓整頁壞掉
        blocked, why = [str(e)], str(e)
    return {'blocked': blocked, 'ok': not blocked and not why, 'why': why or '', 'run': latest_game_run(O.WS, kind)}


def playtest_state(O):
    """試玩：最近通過的那一版玩過沒、你決定了什麼、還沒送出的意見、該不該提醒"""
    try:
        return {'now': O.play_state(), 'feedback': O.feedback_state(), 'draft': O.read(O.play_draft()), 'remind': bool(O.CFG.get('playtest_reminder', True)), 'before_export': O.play_note()}
    except Exception as e:                       # 紀錄檔壞掉也不讓整頁壞掉
        return {'now': None, 'feedback': None, 'draft': '', 'remind': False, 'before_export': '', 'error': str(e)}


def plan_states(O, alive):
    """每一個計畫的狀態，第一個是遊戲本體。沒有計畫時也有一筆（exists 是 False），畫面才知道要顯示怎麼開始"""
    out = []
    for pid in O.plan_ids() or ['']:
        with O.on_plan(pid):
            out.append({**plan_state(O, alive), 'id': pid})
    return out


def plan_state(O, alive):
    """一個計畫：內容、每個任務做到哪裡、下一步"""
    try:
        v = O.plan_view()
        t, last = v['tasks'].get(v['current']) or {}, v['last'] or {}
        if t.get('state') == 'broken' and alive(t['run']) is not False:          # 紀錄寫著還在做，而且工作真的還在跑
            t.update(state='running', text=O.PLAN_STATE['running'], why='')
            v['next'] = T('正在做第 {n} 個任務「{title}」', n=t['n'], title=t['title'])
        if last.get('state') == 'running' and alive(last['run']) is False:
            last.update(state='error', error=T('做到一半中斷了'))
        v['play'] = O.plan_waiting(O.play_target()) is not None         # 「試玩」那一版就是現在這個任務做出來的
        return v
    except Exception as e:                   # 計畫檔壞掉也要看得到其他頁面
        return {'exists': O.plan_file().is_file(), 'on': False, 'error': str(e), 'tasks': {}, 'plan': None, 'last': None, 'idea': '', 'problems': [], 'notes': []}


def sounds_state(O):
    """音效頁和總覽用：清單、每個音效到哪一步、檢查結果、可以選的授權和合成種類"""
    if not O.sounds_on():
        return {'on': False, 'list': []}
    import synth                             # gates/synth.py（協調器已經把 gates/ 加進搜尋路徑）
    out = {'on': True, 'list': [], 'states': O.SOUND_STATE, 'licenses': O.SOUND_LICENSES, 'sources': {k: [v[0], list(v[1])] for k, v in O.SOUND_SOURCES.items()},
           'fields': O.SOUND_FIELDS, 'recipes': {k: v[0] for k, v in synth.RECIPES.items()}}
    try:
        checks = O.sound_checks()
        for s in O.sound_list():
            f, rel = O.sound_audio(s['name']), O.sound_released(s['name'])
            c = checks.get(s['name']) or {}
            sha = O.sha256(f) if f else None
            out['list'].append({**s, 'state': O.sound_state(s), 'file': f.name if f else None, 'sha': sha and sha[:12], 'version': rel and rel['version'], 'missing': O.sound_source_problems(s),
                                'check': {k: c.get(k) for k in ('errors', 'length', 'peak_db')} if c.get('sha256') == sha and sha else None})
    except Exception as e:                   # 清單改壞了也要看得到其他頁面
        out['error'] = str(e)
    return out


PICTURE_MAGIC = {'.png': b'\x89PNG\r\n\x1a\n', '.jpg': b'\xff\xd8\xff', '.jpeg': b'\xff\xd8\xff', '.webp': b'RIFF'}
INPUT_MAX_BYTES = 40 * 1024 * 1024           # 素材圖片每張上限；參考圖的上限在協調器（REF_MAX_BYTES）


# ---------- 匯入模型 ----------
IMPORT_MAX_BYTES = 1024 * 1024 * 1024                          # 一次匯入的檔案加起來最多 1 GB
IMPORTS = {}                                                   # 編號 → 選好的檔案放在哪個暫存資料夾；匯入結束就刪掉


def receive_import(batch, name, size, stream):
    """收一個從網頁選的檔案（模型檔，或跟它一起的貼圖、材質），直接寫到暫存資料夾，不整個讀進記憶體。batch 空的代表新的一批"""
    import import_model as IM                                  # gates/import_model.py
    from godot_common import own_temp
    f = Path(str(name).replace('\\', '/')).name
    if not f or f.startswith('.') or re.search(r'[<>:"|?*\x00-\x1f]', f) or Path(f).suffix.lower() not in IM.EXTS + IM.SIDE_EXTS:
        raise ValueError(T('{f}：不收這種檔案。模型檔可以是 {exts}', f=f, exts=T('、').join(IM.EXTS)))
    if batch and batch not in IMPORTS:
        raise ValueError(T('這一批檔案已經不在了，請重新選擇檔案'))
    have = sum(p.stat().st_size for p in IMPORTS[batch].iterdir()) if batch else 0
    if size <= 0 or have + size > IMPORT_MAX_BYTES:
        raise ValueError(T('{f}：是空的，或全部加起來超過 {x} GB', f=f, x=IMPORT_MAX_BYTES // 1024 ** 3))
    if not batch:
        batch = secrets.token_hex(8); IMPORTS[batch] = own_temp('flow-gate-import-')
    left = size
    with (IMPORTS[batch] / f).open('wb') as o:
        while left:
            part = stream.read(min(left, 1 << 20))
            if not part:
                raise ValueError(T('{f}：檔案沒有傳完', f=f))
            o.write(part); left -= len(part)
    return {'batch': batch}


def drop_import(batch):
    from godot_common import drop_temp
    d = IMPORTS.pop(batch, None)
    if d:
        drop_temp(d)


def picked_file(b):
    """網頁選好、已經上傳的模型檔"""
    import import_model as IM
    batch, f = b.get('batch'), Path(str(b.get('file') or '')).name
    if batch not in IMPORTS or Path(f).suffix.lower() not in IM.EXTS or not (IMPORTS[batch] / f).is_file():
        raise ValueError(T('請先選擇模型檔'))
    return IMPORTS[batch] / f


def import_clips(b):
    """模型檔裡有哪些動作，給你勾要留哪些。again：看這個模型現在的檔案。只讀，不用等工作結束"""
    O = orch()
    if b.get('again'):
        f = O.source_file(model_dir(b.get('name')))
        if f.suffix != '.blend' or not f.is_file():
            raise ValueError(T('這個模型還沒有匯入過檔案'))
        return O.file_clips(f)
    return O.file_clips(picked_file(b))


def clip_args(b):
    """勾了哪些動作；沒有選就是全部留下"""
    from model_steps import CLIP_RE
    c = b.get('clips')
    if c is None:
        return []
    if not isinstance(c, list) or not c or not all(isinstance(n, str) and CLIP_RE.match(n) for n in c):
        raise ValueError(T('至少要留一個動作'))
    return ['--clips=' + ','.join(c)]


def start_import(b):
    """匯入模型：需要的話先建立模型，再用背景工作轉檔。同名的模型已經存在時，沒有 replace 就先不動，回傳 exists 讓網頁問你。
    faces：做一個最多這麼多三角形的，ai 是由 AI 做；again：用這個模型現在的檔案，不用重新選檔"""
    O, batch, name = orch(), b.get('batch'), (b.get('name') or '').strip()
    faces = b.get('faces')
    if faces is not None and (type(faces) is not int or not 20 <= faces <= 1000000):
        raise ValueError(T('最多幾個三角形要填 20 到 1000000 的整數'))
    fewer = [f'--faces={faces}', *(['--ai'] if b.get('ai') else [])] if faces else []
    clips = clip_args(b)
    if b.get('again'):
        if name not in model_names() or not fewer and not clips:
            raise ValueError(T('請選一個模型，並填最多幾個三角形，或選要留哪些動作'))
        return {'created': name, 'id': start_job(['import', name, *fewer, *clips], f'import {name}', [name])}
    f, found = Path(str(b.get('file') or '')).name, b.get('found')
    if found:                                                  # 找模型挑的，工具自己下載：不用選檔
        if not re.fullmatch(r'find-[\d-]+:\d{1,2}', str(found)) or not O.found_item(found)['auto']:
            raise ValueError(T('這一個不能自動下載，請到它的網頁下載後再選檔案'))
    else:
        picked_file(b)
    if not NAME_RE.match(name):
        raise ValueError(T('名稱只能用英文字母、數字、底線、連字號（例如 hammer）'))
    text, mine = {k: str(b.get(k) or '').strip() for k in ('source', 'author', 'license')}, bool(b.get('mine'))
    if not mine and not all(text.values()):
        raise ValueError(T('別人做的模型，來源、作者、授權三格都要填。自己做的請勾「我自己做的」'))
    size = float(b['size']) if b.get('size') not in (None, '') else None
    if size is not None and not 0.001 <= size <= 1000:
        raise ValueError(T('大小要在 0.001 到 1000 公尺之間'))
    if O.max_jobs() == 1 and (job_running() or O.busy_note()):  # 先看能不能開始（終端機開的工作也算），才不會建了模型卻沒有匯入
        raise RuntimeError(T('有工作正在跑，等它結束再匯入'))
    if name in model_names():
        if not b.get('replace'):
            return {'exists': name}
    else:
        new_model({**{k: b.get(k) for k in ('name', 'title', 'style', 'character', 'add_to_uses')}, 'source': 'manual'})
    args = ['import', name, *([f'--found={found}'] if found else [str(IMPORTS[batch] / f)]), *fewer, *clips, *(f'--{k}={v}' for k, v in text.items() if v), *(['--mine'] if mine else []), *([f'--size={size}'] if size else []),
            '--by', 'longest' if b.get('by') == 'longest' else 'height', *(['--keep-place'] if b.get('place') is False else []), *(['--no-collision'] if b.get('collision') is False else []), *(['--replace'] if b.get('replace') else [])]
    return {'created': name, 'id': start_job(args, f'import {name}', [name], None if found else lambda: drop_import(batch))}


def model_dir(name):
    if name not in model_names():
        raise ValueError(T('找不到模型 {name}', name=name))
    return models_dir() / name


def put_aside(O, p):
    """換掉或移除圖片時，舊的搬到旁邊的 _old/，不刪除"""
    if p.exists():
        old = p.parent / '_old'; old.mkdir(exist_ok=True)
        to, n = old / p.name, 2
        while to.exists():
            to, n = old / f'{p.stem}-{n}{p.suffix}', n + 1
        with O.user_write(p, to):
            p.rename(to)


def picture_place(O, d, kind, name):
    """選的圖片要存成哪個檔案。參考圖的檔名一定是 ref 開頭；素材用原本的檔名"""
    f = Path(str(name).replace('\\', '/')).name
    stem, ext = re.sub(r'[\s|【】\'"<>`\\&#%?*:]+', '-', Path(f).stem).strip('-. '), Path(f).suffix.lower()
    import model_steps as S
    exts = O.REF_EXTS if kind == 'ref' else S.IMAGE_EXTS
    if ext not in exts:
        raise ValueError(T('{f}：只收 {exts}', f=f, exts=T('、').join((e[1:] for e in exts))))
    if kind != 'ref':
        return d / 'inputs' / ((stem or 'image') + ext)
    if stem.lower().startswith('ref'):
        return d / (stem + ext)
    taken = {p.stem.lower() for p in d.iterdir()}
    return d / (f"ref-{stem or 'image'}{ext}" if 'ref' in taken else 'ref' + ext)


def add_picture(b):
    """從介面選一張圖片放進模型資料夾。kind：ref 參考圖、input 素材。已經有同名的檔案時，沒有 replace 就先不換，回傳 exists 讓網頁問你"""
    O = orch(); d, kind = model_dir(b.get('model')), b.get('kind')
    if kind not in ('ref', 'input'):
        raise ValueError(T('圖片的用途只能是 ref 或 input'))
    data = base64.b64decode(b.get('data') or '', validate=True)
    p = picture_place(O, d, kind, b.get('name') or '')
    top = O.REF_MAX_BYTES if kind == 'ref' else INPUT_MAX_BYTES
    if not data or len(data) > top:
        raise ValueError(T('{name}：是空的，或超過 {x} MB', name=b.get('name'), x=top // 1024 // 1024))
    if not data.startswith(PICTURE_MAGIC[p.suffix.lower()]):
        raise ValueError(T('{name}：內容不是 {suffix} 圖片', name=b.get('name'), suffix=p.suffix[1:]))
    if kind == 'ref' and not p.exists() and len(O.ref_images(d)[0]) >= O.REF_MAX:
        raise ValueError(T('參考圖最多 {ref_max} 張，請先移除一張', ref_max=O.REF_MAX))
    if p.exists():
        if p.read_bytes() == data:
            return {'saved': p.name}
        if not b.get('replace'):
            return {'exists': p.name}
        put_aside(O, p)
    p.parent.mkdir(exist_ok=True)
    with O.user_write(p):
        p.write_bytes(data)
    return {'saved': p.name}


def remove_picture(b):
    """從模型移除一張參考圖或素材：搬到 _old/，不刪除"""
    O = orch(); d = model_dir(b.get('model'))
    p = picture_file(O, d, b.get('kind'), b.get('name'))
    if not p:
        raise ValueError(T('找不到這張圖片'))
    put_aside(O, p)
    return {'saved': True}


def picture_file(O, d, kind, name):
    """模型的參考圖或素材圖片；不在清單上的檔案一律回傳 None"""
    import model_steps as S
    if kind == 'ref':
        use, skip = O.ref_images(d)
        return d / name if name in [p.name for p in use] + [f for f, _ in skip] else None
    return next((p for p in S.input_files(d) if kind == 'input' and p.name == name and p.suffix.lower() in S.IMAGE_EXTS), None)


def save_sources(b):
    """素材的來源、作者、授權：把網頁填的欄位寫進 inputs/SOURCES.md"""
    O = orch(); d, rows = model_dir(b.get('model')), b.get('rows')
    import model_steps as S
    keys = {'source', 'author', 'license'}
    if not isinstance(rows, dict) or not all(isinstance(n, str) and n.strip() and (r is None or isinstance(r, dict) and set(r) <= keys and all(isinstance(v, str) for v in r.values())) for n, r in rows.items()):
        raise ValueError(T('素材來源的格式錯誤'))
    f = d / 'inputs' / S.SOURCES_MD
    write_text(f, S.set_asset_rows(f.read_text('utf-8-sig') if f.is_file() else SOURCES_MD().format(title=d.name, head=S.SOURCES_HEAD), rows))
    return {'saved': True}


def inputs_state(O, d):
    """模型用到你或素材提供的檔案時：inputs/ 裡有什麼、還缺什麼；用不到是 None"""
    import model_steps as S
    if not {'manual', 'asset'} & set((O.model_steps(d) or {}).values()) and not (d / 'inputs' / S.SOURCES_MD).is_file():      # 匯入的模型沒有勾步驟，也要看得到來源和授權
        return None
    try:
        steps = O.model_steps(d) or {}
        files = [{'name': p.name, 'image': p.suffix.lower() in S.IMAGE_EXTS, 'v': int(p.stat().st_mtime)} for p in S.input_files(d) if p.name != S.SOURCES_MD]
        return {'files': files, 'rows': S.asset_rows(d), 'problems': S.input_problems(json.loads(O.read(d / 'spec.json')), d), 'licenses': O.SOUND_LICENSES,
                'pictures': steps.get('texture') in ('manual', 'asset') and O.source_kind(d) != 'manual', 'asset': 'asset' in steps.values()}
    except (ValueError, OSError) as e:       # 檔案改壞了也要看得到其他頁面
        return {'files': [], 'rows': {}, 'problems': [str(e)], 'licenses': O.SOUND_LICENSES, 'pictures': False, 'asset': False}


def style_picture(O, key):
    """內建風格的示範圖 docs/images/style-<代號>.jpg，只給人看。自己加的、或在 agents.local/ 改掉的風格沒有圖（內建的圖不是它的樣子）"""
    p = ROOT / 'docs' / 'images' / f'style-{key}.jpg'
    return p if key in O.model_styles() and key not in O.model_styles(own=True) and p.is_file() else None


def map_glb(O, name, st, rel):
    """3D 地圖上這個模型要放哪個檔案：發布的那一份；還沒發布、但通過檢查的，用審查過的那一份。回傳 (檔案, sha256)，沒有就是 None"""
    if rel:
        home, sha = O.RELEASED / name, rel['sha256']
        f = home / 'model.glb'
    elif st and st['state'] == 'approved' and st.get('glb'):
        home, sha = O.WS / f"model-{name}-{st['run_id']}", st['glb']['sha256']
        f = home / st['glb']['file']
    else:
        return None
    return (f, sha) if inside(f, home) and f.is_file() else None


def overview():
    out = {'env': {}, 'env_old': [], 'site': ((update.load(ROOT / 'release.json') or {}).get('claude') or {}).get('site', '')}
    try:
        import orchestrator as O           # 專案資料夾可能不在（隨身碟沒插）：先給清單，讓你還能切換到別的專案
        out['projects'], out['project'] = O.project_names(), O.current_project()
        out['env'] = env_state(O)
        O = orch(reload=True)              # 每次重讀，才會拿到最新的設定與狀態
        out['env'] = env_state(O)          # 有專案時再查一次：設定檔裡可能填了 godot_bin、blender_bin
        out['env_old'] = [x['name'] for x in soft_list(run=False) if x['state'] == 'old' and out['env'].get(x['name'])]      # 找得到但不能用的
    except Exception as e:
        if type(e) is ValueError:          # 協調器說明的原因（例如找不到專案資料夾）；JSON 格式錯誤是 ValueError 的子類別，走下面
            out['error'] = str(e)
            return out
        out['error'] = T('讀取設定失敗（專案的 flow.config.json 格式錯誤？）：{e}', e=e)
        return out
    if not out['project']:
        return out                         # 還沒有專案：介面只顯示「新增專案」
    c = O.CFG
    uses = c.get('uses_models', [])
    import model_steps as S              # gates/model_steps.py（協調器已經把 gates/ 加進搜尋路徑）
    out['steps'] = {'names': S.STEPS, 'who': S.WHO, 'presets': {k: [v[0], v[1]] for k, v in S.PRESETS.items()},
                    'styles': {k: {'name': v['name'], 'tip': v['tip'], 'char_tip': v['char_tip'], 'picture': style_picture(O, k) is not None} for k, v in O.model_styles().items()},
                    'choices': {src: {k: S.choices(k, src) for k in S.STEPS} for src in O.SOURCES}}
    models = []
    for name in model_names():
        d = O.MODELS / name
        st, rel = O.latest_model_run(name), O.released_info(name)
        r = None
        if rel:
            rf = O.RELEASED / name / 'model.glb'
            r = {'version': rel['version'], 'dry_run': bool(rel.get('dry_run')),
                 'tampered': not (rf.exists() and O.sha256(rf) == rel['sha256']),
                 'newer': not O.sources_same(d, rel)}
        glb = map_glb(O, name, st, rel)
        mf = O.motion_file(d)
        use, skip = O.ref_images(d)
        refs = [{'file': p.name, 'skip': None} for p in use] + [{'file': f, 'skip': why} for f, why in skip]
        models.append({'name': name, 'source': O.source_kind(d), 'steps': O.model_steps(d), 'style': (O.model_style(d) or {}).get('name'), 'character': O.is_character(d), 'clips': clip_names(d), 'controls': controls_of(d), 'person': (d / 'person.json').exists(), 'in_uses': name in uses, 'refs': sorted(refs, key=lambda r: r['file']),
                       'run': {'state': st['state'], 'run_id': st['run_id'], 'dry_run': bool(st.get('dry_run')), 'rounds': len(st.get('history', [])), 'round': st.get('round', 0)} if st else None,
                       'source_file': O.source_file(d).name, 'released': r, 'glb': glb and glb[1][:12], 'reopen': (d / 'reopen.md').exists(), 'has_source': O.source_file(d).exists(),
                       'motion': {'file': mf.name, 'exists': mf.exists()} if mf else None, 'inputs': inputs_state(O, d), 'todo': [f for f in ('spec.md', 'spec.json') if has_placeholder(d / f)]})
    proj = O.PROJECT
    sp = shots_spec_path()
    code, run, alive = stage_state(O, 'code'), stage_state(O, 'run'), live_runs(O.PNAME)
    for name, r in [(f"model-{m['name']}-{m['run']['run_id']}", m['run']) for m in models if m['run']] + [(s['run']['id'], s['run']) for s in (code, run) if s['run']]:
        r['live'] = alive(name) if r['state'] == 'running' else False
    out['plans'] = plan_states(O, alive)
    try:
        out['join'] = {'rows': O.join_states(), 'clash': O.key_clash(O.plan_ids()[1:]), 'cubes': O.cube_models()} if O.plan_ids()[1:] else None
    except Exception as e:                   # 紀錄壞掉也要看得到其他頁面
        out['join'] = {'rows': [], 'clash': [], 'cubes': [], 'error': str(e)}
    out['game_input'] = game_input(proj)
    out.update({
        'models': models, 'uses_models': uses,
        'playtest': playtest_state(O), 'sounds': sounds_state(O),
        'code': code, 'run': run, 'queue': latest_queue(),
        'engine': engine_state(O),
        'game': {'project_dir': c.get('project_dir'), 'project_exists': proj.exists(),
                 'shots_spec': c.get('shots_spec'), 'shots_exists': bool(sp and sp.exists())},
        'todo': [f for f in ('prompt.md', *(() if any(p['on'] for p in out['plans']) else ('TASK.md',))) if has_placeholder(O.P / f)] + (['shots.json'] if sp and has_placeholder(sp) else []),
    })
    return out


def latest_queue():
    """最近一次模型排隊的內容；沒有就是 None"""
    ds = sorted((d for d in ws_dir().glob('queue-*') if (d / 'status.json').exists()), key=lambda d: d.stat().st_ctime)
    if not ds:
        return None
    try:
        q = json.loads((ds[-1] / 'status.json').read_text('utf-8'))
    except ValueError:                       # 正好寫到一半
        return None
    gone = orch().queue_removed(ds[-1])
    if q['state'] == 'running' and live_runs(orch().PNAME)(ds[-1].name) is False:       # 做到一半被強制結束，紀錄還沒補完
        q['state'] = 'stopped'
    return {'id': ds[-1].name, 'state': q['state'], 'error': q.get('error'), 'dry_run': q.get('dry_run'),
            'items': [{**i, 'state': 'removed' if i['state'] == 'waiting' and i['name'] in gone else i['state']} for i in q['items']]}


def queue_remove(name):
    """把還沒開始的模型移出目前的排隊"""
    q = latest_queue()
    item = next((i for i in q['items'] if i['name'] == name), None) if q else None
    if not (q and q['state'] == 'running' and item):
        raise ValueError(T('目前沒有在排隊做這個模型'))
    if item['state'] != 'waiting':
        raise ValueError(T('{name} 已經開始或做完了，不能移除。要停下整個排隊請按「停止」', name=name))
    f = ws_dir() / q['id'] / 'removed.json'
    write_text(f, json.dumps(sorted({*orch().queue_removed(f.parent), name}), ensure_ascii=False))
    return {'removed': name}


# ---------- 背景工作 ----------
# 平常一次只跑一個；設定 max_parallel_jobs 大於 1 時可以同時跑幾個，各自有輸出、可以各自停止
JOBS = []                                    # 從介面啟動過的工作，舊的在前面；結束的只留最近幾個
KEEP_JOBS = 12
LOCK = threading.Lock()
CLOSING = False                              # 正在關閉介面：不再開始新的工作


def is_running(j):
    return j['proc'].poll() is None


def running_jobs():
    return [j for j in JOBS if is_running(j)]


def job_running():
    """有沒有工作在跑。試玩只是開遊戲視窗，不算：玩的時候照樣能存檔、開始別的工作"""
    return any(not j['view'] for j in running_jobs())


# 別處（例如終端機）也能開始工作，它們都登記在協調器的工作鎖裡（projects/.lock、projects/.jobs/）。
# 介面讀登記檔和執行紀錄，才知道現在在做什麼、第幾輪。這裡只讀不改，也不能停止別處的工作
def holders():
    """登記中、還在跑或判斷不出來的工作 [(狀態, 內容)]，介面自己開的也算。沒有登記檔就馬上回傳，不用拿小鎖"""
    import orchestrator as O
    if not O.LOCK_FILE.exists() and not any(O.JOBS_DIR.glob('*.json')):
        return []
    with O.lock_mutex():
        return [(x[0], x[2]) for x in (O.holder_state(O.LOCK_FILE), *O.list_jobs()) if x[0] in ('busy', 'unknown')]


def is_outside(d):
    return d.get('pid') != os.getpid() and d.get('gui') not in (START, *(j['id'] for j in JOBS))


READ = {}                                    # 讀過的 status.json：{資料夾: (檔案時間, 內容)}


def read_status(folder):
    """網頁每 1.5 秒問一次，檔案有變才重讀：Windows 上正在讀的檔案，別的程式換不掉，讀得越少越不會擋到正在跑的工作"""
    f = folder / 'status.json'
    t = f.stat().st_mtime_ns
    if READ.get(folder, (0,))[0] != t:
        if len(READ) > 20:
            READ.clear()
        READ[folder] = (t, json.loads(f.read_text('utf-8')))
    return READ[folder][1]


def work_now(d):
    """登記的工作 d 做到哪裡，從執行紀錄看：(這次工作的紀錄名稱, 進度說明, 最近那一份 status.json)。找不到就是 ([], '', {})"""
    import orchestrator as O
    kind, *names = d['cmd'].split()
    head = {'model': f'model-{names[0]}-' if len(set(names)) == 1 else 'queue-', 'code': 'code-', 'run': '', 'export': 'export-', 'feedback': 'feedback-', 'find': 'find-', 'plan': 'code-' if names == ['next'] else 'plan-'}.get(kind)
    if head is None:
        return [], '', {}
    try:
        ws, pat = O.project_path(d['project']) / 'workspace', re.compile(re.escape(head) + r'(\d{8}-\d{6})(?:-(\d+))?')
        found = [(m[1], int(m[2] or 1), m[0]) for m in map(pat.fullmatch, os.listdir(ws)) if m and m[1] >= re.sub(r'[-:]', '', d['since']).replace(' ', '-')]
        name = max(found)[2]                 # 開工之後才建的紀錄，最新的那一份
        st = read_status(ws / name)
        if st.get('kind') == 'queue':
            n, item = next(((n, i) for n, i in enumerate(st['items'], 1) if i['state'] == 'running'), (0, {}))
            text, run = T('第 {n}／{count} 個模型：{name}', n=n, count=len(st['items']), name=item['name']) if n else '', item.get('run')
            if run and (ws / run / 'status.json').is_file():
                st = read_status(ws / run)
                return [name, run], T('，').join(filter(None, (text, round_text(ws / run, st)))), st
            return [name], text, st
        return [name], round_text(ws / name, st), st
    except (OSError, ValueError, KeyError):  # 還沒寫第一份紀錄、正好寫到一半，或專案的資料夾不在
        return [], '', {}


def round_text(folder, st):
    n = st.get('round')
    return '' if not n else T('第 {n} 輪', n=n) + (T('，AI 開發者做完了，正在檢查和審查') if (folder / 'messages' / f'r{n:02d}-dev.md').exists() else '')


def live_runs(project):
    """回傳一個函式：給紀錄名稱，回答它是真的在跑（True）、做到一半被中斷（False），還是判斷不出來（None）"""
    held = holders()
    names = {n for state, d in held if state == 'busy' and d['project'] == project for n in work_now(d)[0]}
    return lambda name: True if name in names else None if any(state == 'unknown' for state, _ in held) else False


def outside_job(d, names, text, st):
    """別處開的工作，欄位跟介面自己開的一樣。後面三個是 work_now 的結果"""
    lines = [T('這個工作不是從這個介面開始的（例如從終端機），所以這裡只有進度，沒有完整的輸出。要停止，請到開始它的地方按 Ctrl+C。'), '',
             T('開始時間：{since}', since=d['since']), T('進度：') + (text or T('還讀不到'))] + ([T('執行紀錄：{names}', names=T('、').join(names))] if names else []) + \
            [T('第 {round} 輪：', round=h['round']) + (T('客觀檢查通過') if h.get('gate') else T('客觀檢查沒過')) for h in st.get('history', []) if 'gate' in h]
    import orchestrator as O
    words = O.job_words(d['cmd'])
    return {'id': f"out-{d['pid']}-{re.sub(r'[^0-9]', '', d['since'])}", 'label': words, 'cmd': words + (T('（專案 {project}）', project=d['project']) if d['project'] else ''), 'running': True, 'view': False, 'rc': None,
            'started': d['since'].replace(' ', 'T'), 'ended': None, 'outside': True, 'progress': text, 'lines': lines}


def child_env(**more):
    return dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUNBUFFERED='1', FORGE_LANG=language.code, **more)


def start_job(args, label, names=(), after=None):
    """在背景跑協調器的指令，回傳工作編號。label：這個工作的指令，畫面上會換成白話（job_words）。after：跑完（或被停止）之後要做的事"""
    with LOCK:
        if CLOSING:
            raise RuntimeError(T('介面正在關閉，不能開始新的工作'))
        O = orch()
        label = O.job_words(label)
        needs = O.job_needs(args[0], list(names), O.PNAME)
        view = args[0] == 'play'
        if view:
            if any(j['view'] for j in running_jobs()):
                raise RuntimeError(T('試玩的遊戲視窗已經開著了'))
        elif O.max_jobs() == 1:
            if job_running():
                raise RuntimeError(T('已經有工作在跑：') + next(j for j in running_jobs() if not j['view'])['cmd'])
            busy = O.busy_note()             # 從終端機啟動的工作也擋得到；真正的把關在協調器的工作鎖
            if busy:
                raise RuntimeError(busy)
        else:
            state, who = O.lock_holder()
            if state in ('busy', 'unknown'):
                raise RuntimeError(T('已經有工作在跑：{who}', who=who))
            O.check_free(needs['resources'], needs.get('counted', True) and args[0] != 'lab')
        full = with_project(args)
        jid = secrets.token_hex(4)
        p = subprocess.Popen([sys.executable, str(ROOT / 'orchestrator.py'), *full], cwd=ROOT, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', env=child_env(FLOW_GUI=jid))
        Leash(p)                             # 介面被強制結束或當掉時，系統會一起結束這個工作，不會留在背景（受保護的檔案下次開始工作時還原）。不用放手：工作自己結束就沒事了
        job = {'id': jid, 'proc': p, 'label': label, 'cmd': T('{label}（專案 {full}）', label=label, full=full[-1]), 'view': view, 'log': [], 'started': datetime.datetime.now().isoformat(timespec='seconds'), 'ended': None, 'rc': None}
        JOBS.append(job)
        for old in [j for j in JOBS if not is_running(j)][:-KEEP_JOBS]:
            JOBS.remove(old)

    def pump():
        for line in p.stdout:
            job['log'].append(line.rstrip('\n'))
        p.wait()
        job['rc'] = p.returncode
        job['ended'] = datetime.datetime.now().isoformat(timespec='seconds')
        if after:
            after()
    threading.Thread(target=pump, daemon=True).start()
    return jid


def find_job(jid):
    """指定的工作；沒指定就是最近啟動、還在跑的那個，都沒在跑就是最近一個"""
    if jid:
        return next((j for j in JOBS if j['id'] == jid), None)
    return (running_jobs() or JOBS or [None])[-1]


def job_info(jid, since):
    import orchestrator as O          # 不用 orch()：目前專案的資料夾不見了，也要看得到輸出
    held = [(d, work_now(d)) for state, d in holders() if state == 'busy']
    outs = [outside_job(d, *now) for d, now in held if is_outside(d)]
    j = find_job(jid)
    out = next((x for x in outs if x['id'] == jid), None) if jid else outs[0] if outs and not (j and is_running(j)) else None      # 沒指定：先看介面自己開的，沒有在跑的才看別處的
    d = {**out, 'total': 0} if out else {'id': j['id'], 'running': is_running(j), 'cmd': j['cmd'], 'rc': j['rc'], 'started': j['started'], 'ended': j['ended'], 'total': len(j['log']), 'lines': j['log'][since:]} if j else \
        {'id': None, 'running': False, 'cmd': None, 'rc': None, 'started': None, 'ended': None, 'total': 0, 'lines': []}
    # own_copy：現在是「每個工作改自己的副本」，你在介面存檔不會被還原
    # step：所有工作做到哪裡，變了網頁才重讀總覽
    return {**d, 'own_copy': O.BASE_DIR.exists(), 'step': [now[:2] for _, now in held],
            'jobs': [{'id': x['id'], 'label': x['label'], 'cmd': x['cmd'], 'running': is_running(x), 'view': x['view'], 'rc': x['rc'], 'started': x['started']} for x in JOBS] + [{k: v for k, v in x.items() if k != 'lines'} for x in outs]}


def stop_job(jid=None):
    j = find_job(jid)
    if not j or not is_running(j):
        return False
    p, O = j['proc'], orch()
    mine = lambda d: d.get('gui') == j['id']                    # 排隊同時做幾個時，它開的每個模型也算
    shared = any(mine(d) for _, _, d, _ in O.list_jobs())       # 登記在「同時跑多個工作」的清單裡
    if os.name == 'nt':
        # /T：連同它啟動的子程序（claude、Godot、Blender）一起結束；/F：強制結束
        subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True)
    else:
        p.terminate()
    j['log'].append(T('（已由介面手動停止）'))
    if j['view']:                                               # 試玩沒有拿鎖、也沒有保護快照，不用還原
        return True
    # 強制結束時協調器來不及還原受保護的檔案（開發者這一輪可能改過驗收清單等）：等它真的結束，照硬碟上的快照改回來
    # 還原時要先拿到工作鎖（會順便清掉被停止的工作留下的鎖），免得跟剛啟動的工作撞在一起
    try:
        p.wait(timeout=30)
        if shared:
            changed, keep = O.clean_stopped(mine)
        for i in range(0 if shared else 20):
            try:
                with O.JobLock(T('停止後還原'), O.PNAME) as lock:
                    changed, keep = lock.recovered
                    O.close_stopped_queues()      # 停的是排隊：把總表補完
                break
            except O.LockBusy:                # 剛結束的程序還沒完全消失，等一下再試
                if i == 19:
                    raise
                time.sleep(0.5)
        if changed:
            j['log'].append(T('已把開發者這一輪改過的受保護檔案改回停止前的內容：') + T('、').join(changed))
            if keep:
                j['log'].append(T('（改回來之前的版本存在 {keep}）', keep=keep))
    except Exception as e:
        j['log'].append(T('還原受保護的檔案失敗：{e}。下次開始任何工作時會再試一次。', e=e))
    return True


def stop_all():
    """關閉介面前，把還在跑的工作和試玩視窗都停掉，之後也不能再開始新的"""
    global CLOSING
    with LOCK:                               # 等正在啟動的那個工作登記好，才不會漏掉它
        CLOSING = True
    n = 0
    for j in running_jobs():
        n += stop_job(j['id'])
    return n


def with_project(args):
    """協調器指令明確加上目前專案（不靠 projects/.current，避免執行途中被切換）"""
    pdir()
    i = args.index('--') if '--' in args else len(args)          # 「--」後面的都當成文字，參數要放在它前面
    return [*args[:i], '--project', orch().current_project(), *args[i:]]


def run_quick(args, timeout=300):
    """短指令（release、unrelease、add-check）直接等它跑完"""
    r = subprocess.run([sys.executable, str(ROOT / 'orchestrator.py'), *with_project(args)], cwd=ROOT, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=child_env(FLOW_GUI=START), timeout=timeout)
    return {'rc': r.returncode, 'output': (r.stdout or '') + (r.stderr or '')}


def rounds_arg(v):
    if v in (None, '', 0):
        return []
    n = int(v)
    if not 1 <= n <= 50:
        raise ValueError(T('輪數要在 1 到 50 之間'))
    return ['--rounds', str(n)]


def plan_which(b):
    """網頁說的是哪一個計畫（空字串是遊戲本體）；不認得就不做"""
    which = b.get('which') or ''
    if which and which not in orch().plan_ids():
        raise ValueError(T('找不到這個計畫，請重新整理'))
    return which


def plan_new(b):
    """加一個計畫：先建一份空的，任務再用 AI 拆、匯入或自己寫"""
    O, pid, title = orch(), str(b.get('id') or '').strip(), ' '.join(str(b.get('title') or '').split())
    if not title or len(title) > 200:
        raise ValueError(T('請寫計畫名稱'))
    why = O.plan_id_problem(pid)
    if why:
        raise ValueError(why)
    with O.on_plan(pid):
        O.plan_write(O.plan_clean({'title': title, 'stages': []}))
    return {'id': pid}


def plan_cmd(b):
    """開發計畫的動作。做下一個、請 AI 拆會用到額度，網頁會先問"""
    act, note = b.get('action'), ' '.join(str(b.get('note') or '').split())
    which = ['--plan', plan_which(b) or orch().BODY]
    if act == 'next':
        if len(note) > 4000:
            raise ValueError(T('意見太長了（最多 4000 字）'))
        args = ['plan', 'next', *which, *rounds_arg(b.get('rounds')), *(f'--{k}' for k in ('again', 'fresh') if b.get(k)), *(['--dry-run'] if b.get('dry') else []), *([f'--note={note}'] if note else [])]
        return {'started': True, 'id': start_job(args, 'plan next')}
    if act == 'draft':
        return {'started': True, 'id': start_job(['plan', 'draft', *which, *(['--replace'] if b.get('replace') else [])], 'plan draft')}
    if act == 'import':                       # 檔案內容由網頁讀好送來，先放暫存資料夾，匯入完就刪
        files = b.get('files')
        if not (isinstance(files, list) and 1 <= len(files) <= 20 and all(isinstance(f, dict) and isinstance(f.get('text'), str) for f in files)) or sum(len(f['text']) for f in files) > 300000:
            raise ValueError(T('請選 1 到 20 個文字檔，合計不超過 30 萬字'))
        from godot_common import own_temp, drop_temp
        d, paths = own_temp('flow-gate-import-'), []
        try:
            for f in files:
                n = Path(str(f.get('name')).replace('\\', '/')).name
                if not re.fullmatch(r'[^<>:"|?*\x00-\x1f.-][^<>:"|?*\x00-\x1f]*\.(md|txt|json)', n, re.I) or d / n in paths:
                    raise ValueError(T('{n}：只收 .md、.txt、.json，而且不能同名', n=n))
                (d / n).write_text(f['text'], 'utf-8'); paths.append(d / n)
            args = ['plan', 'import', *map(str, paths), *which, *(['--replace'] if b.get('replace') else [])]
            if len(paths) == 1 and paths[0].suffix.lower() == '.json':
                try:
                    return run_quick(args)
                finally:
                    drop_temp(d)
            return {'started': True, 'id': start_job([*args, '--ai'], 'plan import', after=lambda: drop_temp(d))}
        except Exception:
            drop_temp(d); raise
    if act == 'confirm':
        if not re.fullmatch(r'[0-9a-f]{12}', str(b.get('version'))):
            raise ValueError(T('請重新整理，看過計畫再確認'))
        return run_quick(['plan', 'confirm', *which, '--version', b['version']])
    if act == 'scenes':
        return run_quick(['plan', 'scenes', *which, '--confirm', '--version', str(b.get('version') or '')])
    if act in ('stop', 'resume', 'drop'):
        return run_quick(['plan', act, *which])
    raise ValueError(T('不支援的動作'))


def plan_scenes(b):
    """存接在一起要測的情況。base：你打開時看到的那一份"""
    O, pid = orch(), plan_which(b)
    if not pid or O.scenes_print(O.join_scenes(pid)) != b.get('base'):
        raise ValueError(T('清單剛剛在別的地方改過，所以沒有存。請先把你改的複製起來，再重新整理'))
    return {'print': O.scenes_print(O.scenes_save(pid, b.get('rows')))}


def plan_save(b):
    """存你在網頁上改的計畫。存了還不算數，要按「確認計畫」。base：你打開時看到的那一份，途中在別處改過就不蓋掉"""
    with orch().on_plan(plan_which(b)):
        return plan_save_one(b)


def plan_save_one(b):
    O = orch()
    old, g = O.plan_load(), O.plan_progress()
    if (O.plan_print(old) if old else '') != (b.get('base') or ''):
        raise ValueError(T('計畫剛剛在別的地方改過，所以沒有存。請先把你改的複製起來，再重新整理'))
    new = O.plan_clean(b.get('plan'), [*g['tasks'], *(t['id'] for t in (O.plan_tasks(old) if old else []))])
    ids = [t['id'] for t in O.plan_tasks(new)]
    lost = [i for i in O.plan_done(g) if i not in ids]
    if lost:
        raise ValueError(T('已經完成的任務不能刪掉'))
    new = O.plan_stamp(new, old)
    write_text(O.plan_file(), json.dumps(new, ensure_ascii=False, indent=2) + '\n')
    return {'print': O.plan_print(new), 'ids': ids}


def do_cmd(b):
    cmd = b.get('cmd')
    name = b.get('name')
    if cmd == 'model' and isinstance(b.get('names'), list):       # 排隊：照順序做好幾個
        names = b['names']
        if not names or len(names) != len(set(map(str, names))) or not all(isinstance(n, str) and NAME_RE.match(n) and n in model_names() for n in names):
            raise ValueError(T('排隊的模型名稱不正確'))
        args = ['model', *names] + rounds_arg(b.get('rounds')) + (['--dry-run'] if b.get('dry') else [])
        return {'started': True, 'id': start_job(args, ' '.join(args), names)}
    if cmd == 'person' and b.get('list'):
        return {'started': True, 'id': start_job(['person', '--list'], 'person --list')}
    if cmd in ('model', 'lab', 'release', 'unrelease', 'person'):
        if not (isinstance(name, str) and NAME_RE.match(name) and name in model_names()):
            raise ValueError(T('模型名稱不正確'))
    if cmd == 'model':
        args = ['model', name] + rounds_arg(b.get('rounds')) + (['--dry-run'] if b.get('dry') else [])
        return {'started': True, 'id': start_job(args, ' '.join(args), [name])}
    if cmd == 'person':                       # 照 person.json 產生寫實的人，不用 AI
        return {'started': True, 'id': start_job(['person', name], f'person {name}', [name])}
    if cmd in ('code', 'run'):
        args = [cmd] + rounds_arg(b.get('rounds')) + (['--dry-run'] if b.get('dry') else [])
        if cmd == 'run' and b.get('plans') is not None:             # 組合好幾個計畫：畫面上勾的
            if not (isinstance(b['plans'], list) and all(i in orch().plan_ids()[1:] for i in b['plans'])):
                raise ValueError(T('找不到這個計畫，請重新整理'))
            args += ['--plans', ','.join(b['plans']) or 'main'] + (['--same-keys'] if b.get('same_keys') else [])
        return {'started': True, 'id': start_job(args, ' '.join(args))}
    if cmd == 'plan':
        return plan_cmd(b)
    if cmd == 'gates':
        mode = b.get('models') or 'placeholder'
        if mode not in ('placeholder', 'real'):
            raise ValueError(T('models 只能是 placeholder 或 real'))
        return {'started': True, 'id': start_job(['gates', '--models', mode], f'gates --models {mode}')}
    if cmd == 'engine':                       # 專案要不要跟著換成新版的 Godot、Blender
        act, f = b.get('action'), str(b.get('file') or '')
        if act not in ('upgrade', 'keep', 'restore') or f and f not in [x['file'] for x in orch().engine_backups()]:
            raise ValueError(T('不支援的動作'))
        if act == 'keep':
            r = run_quick(['engine', act]); return {**r, 'tell': bool(r['rc'] or orch().tool_problems())}      # 舊版不在了：要跳出來說
        return {'started': True, 'id': start_job(['engine', act, *([f] if f else [])], f'engine {act}')}
    if cmd == 'play':
        return {'started': True, 'id': start_job(['play'], 'play')}
    if cmd == 'playtest':
        v, ver = b.get('verdict'), b.get('version')
        if v not in orch().PLAY_TEXT or not re.fullmatch(r'[0-9a-f]{12}', str(ver)):
            raise ValueError(T('試玩的決定不正確'))
        back = b.get('back') or ''
        if back and back not in ('join', 'main', *orch().plan_ids()):
            raise ValueError(T('找不到這個計畫，請重新整理'))
        return run_quick(['playtest', v, '--version', ver] + (['--raw'] if b.get('raw') else []) + (['--back', back] if back else []))         # 意見用已經存好的草稿
    if cmd == 'feedback':
        act, fid, num, pick = b.get('action') or 'draft', b.get('id'), b.get('numbers') or '', b.get('pick') or ''
        if act == 'draft':
            return {'started': True, 'id': start_job(['feedback'], 'feedback')}
        if act not in ('try', 'apply') or not re.fullmatch(r'feedback-[\d-]+', str(fid)) or not re.fullmatch(r'(\d+\.\w+=-?\d+(\.\d+)?,?)*', str(num)) or not re.fullmatch(r'[\d,]*', str(pick)):
            raise ValueError(T('意見的參數不正確'))
        args = ['feedback', act, '--id', fid, '--numbers=' + num]
        if act == 'try':
            return {'started': True, 'id': start_job(args, 'feedback try')}
        return run_quick(args + ['--pick', pick])
    if cmd == 'sound':
        act = b.get('action')
        if act == 'setup':
            return run_quick(['sound', 'setup'])
        if act not in ('synth', 'check', 'release') or not orch().SOUND_NAME_RE.match(str(name)):
            raise ValueError(T('音效的參數不正確'))
        return run_quick(['sound', act, name] + (['--recipe', str(b.get('recipe')), '--seed', str(int(b.get('seed') or 0))] if act == 'synth' else []))
    if cmd == 'find':                         # 找現成的模型；ai 才會用到額度
        text, faces = ' '.join(str(b.get('text') or '').split()).lstrip('-'), b.get('faces')
        if not 1 <= len(text) <= 200:
            raise ValueError(T('請寫要找什麼（200 字以內）'))
        if faces is not None and (type(faces) is not int or not 20 <= faces <= 10000000):
            raise ValueError(T('最多幾個面要填 20 到 10000000 的整數'))
        return {'started': True, 'id': start_job(['find', text, *([] if b.get('ai') else ['--no-ai']), *([f'--faces={faces}'] if faces else [])], 'find ' + text)}
    if cmd == 'export':
        return {'started': True, 'id': start_job(['export'], 'export')}
    if cmd in ('release', 'unrelease'):
        if job_running() and orch().max_jobs() == 1:
            raise RuntimeError(T('有工作正在跑（檢視器視窗還開著也算），等它結束再發布或撤回'))
        return run_quick([cmd, name])
    if cmd == 'lab':
        # 開 Godot 檢視器視窗（不是網頁）。當成背景工作跑：需要時會先匯出模型，過程與錯誤都看得到；關掉視窗才算結束
        return {'started': True, 'id': start_job(['lab', name], f'lab {name}', [name])}
    if cmd == 'add-check':
        text = (b.get('text') or '').strip()
        if not text or len(text) > 500 or '\n' in text:
            raise ValueError(T('規則要是一行文字（500 字以內）'))
        m = b.get('model')
        args = ['add-check']
        if m:
            if not (NAME_RE.match(m) and m in model_names()):
                raise ValueError(T('模型名稱不正確'))
            args += ['--model', m]
        return run_quick([*args, '--', text])           # --：規則用「-」開頭時，才不會被當成參數
    raise ValueError(T('不支援的指令'))


# ---------- 新增模型（產生待填的規格範本）----------
SPEC_MD = lambda: T('# 模型規格：{title}（{name}）\n\n【一句話：這是什麼東西、大概多大。例如：一把單手長度約 1 公尺的鐵鎚。】\n\n**用途**：【在遊戲裡怎麼被使用，例如：玩家由上往下敲。】\n\n**必須長得像**\n- 【整體輪廓：由哪些零件組成。】\n- 【最容易做錯、一定要對的特徵。寫成看圖就能判斷的句子。】\n\n**座標約定（遊戲依賴它；用 Godot 的座標：公尺、Y 向上。尺寸和原點位置的數字寫在 spec.json 的 contract）**\n- 【原點在哪裡（例如底部中心、手握處）；長軸沿哪個方向（例如 -z）。】\n- 【正面、尖端、刃口朝哪個方向。】\n\n**不可以**：【例如：零件懸空、握柄過粗、比例失真。】\n\n**參考圖（選填）**：（沒有參考圖就留著這行。有的話，把圖片放進這個資料夾，檔名用 ref 開頭，例如 ref.png、ref-side.jpg；\npng／jpg／webp，最多 4 張、每張 5MB 以內。再把這行改成要參考圖的哪些地方、哪些不用照做，例如：照 ref.png 的車頭形狀和紅色，輪子細節不用那麼多。）\n')

SPEC_MD_MOTION = lambda: T('\n## 動作\n【每個動作長什麼樣子、快慢、哪些零件在動；名稱要跟 spec.json 的 contract.animations 一樣。\n這一節（到下一個 ## 標題為止）只給做動作的那一段看，之後只改這裡，外形不用重做】\n')

SOURCES_MD = lambda: T('# {title}用到的素材\n\n你自己做的檔案不用列。用到別人的素材，每個檔案寫一列；沒寫齊不能開工，匯出遊戲時會一起寫進 CREDITS.txt。\n\n{head}')

def spec_json():
    return {
        "name": None,
        "source": "script",
        "steps": {},
        "ground_y": 0,
        "contract": {
            "bbox_min": [T('【最小 x】'), T('【最小 y】'), T('【最小 z】')],
            "bbox_max": [T('【最大 x】'), T('【最大 y】'), T('【最大 z】')],
            "collision": True,
            "tolerance": 0.05
        },
        "checks": {
            "max_triangles": 2000,
            "max_materials": 6,
            "max_meshes": 12
        },
        "views": [
            {"name": "1-side", "dir": [1, 0, 0], "dist": "fit", "describe": T('【側面（從 +x 看）應該看到什麼】')},
            {"name": "2-top", "dir": [0, 1, 0], "up": [0, 0, -1], "dist": "fit", "describe": T('【俯視（從 +y 往下看，-z 朝上）應該看到什麼】')},
            {"name": "3-front", "dir": [0, 0, 1], "dist": "fit", "describe": T('【正面（從 +z 看）應該看到什麼】')},
            {"name": "4-iso", "dir": [1, 0.6, 1], "dist": "fit", "describe": T('【斜 45 度整體應該看到什麼】')},
            {"name": "5-back", "dir": [0, 0, -1], "dist": "fit", "describe": T('【背面（從 -z 看）應該看到什麼】')},
            {"name": "6-other-side", "dir": [-1, 0, 0], "dist": "fit", "human": False, "describe": T('【另一側（從 -x 看）應該看到什麼】')}
        ]
    }

# 角色的檢查上限：道具的上限對人來說太低。ASSET 是用現成人體素材做的（身體、衣服、鞋子、頭髮、眼睛各有自己的圖片，髮絲和衣服的 UV 會重疊）
CHARACTER_CHECKS = {'max_triangles': 15000, 'max_materials': 12, 'max_meshes': 24}
CHARACTER_ASSET = {'max_triangles': 26000, 'max_materials': 8, 'max_meshes': 8, 'max_texture': 2048, 'max_uv_overlap': 0.35}
CHARACTER_VIEW = lambda: {"name": "7-face", "dir": [0.3, 0.1, 1], "dist": 0.9, "target": [0, T('【眼睛的高度】'), 0], "describe": T('【臉的近看應該看到什麼】')}


def new_model(b):
    name = (b.get('name') or '').strip()
    title = (b.get('title') or '').strip() or name
    if not NAME_RE.match(name):
        raise ValueError(T('名稱只能用英文字母、數字、底線、連字號（例如 hammer）'))
    source = b.get('source') or 'script'
    if source not in ('script', 'manual'):
        raise ValueError(T('做法只能是 script 或 manual'))
    spec = spec_json(); spec.update(name=name, source=source, steps=b.get('steps') or {})
    O, style = orch(), b.get('style') or ''
    if style:
        if style not in O.model_styles():
            raise ValueError(T('沒有「{style}」這種風格', style=style))
        spec = {k: v for key, val in spec.items() for k, v in ([(key, val), ('style', style)] if key == 'source' else [(key, val)])}      # 寫在 source 後面
    who = bool(b.get('character'))
    person = who and style == 'realistic' and source == 'script' and spec['steps'].get('high') == 'asset'
    if who:
        spec = {k: v for key, val in spec.items() for k, v in ([('character', True), (key, val)] if key == 'steps' else [(key, val)])}
        spec['checks'], spec['views'] = dict(CHARACTER_ASSET if person else CHARACTER_CHECKS), [*spec['views'], CHARACTER_VIEW()]
        spec['contract']['collision'] = False          # 會動的角色，碰撞通常由遊戲程式放一個膠囊，不用模型做
    bad = O.step_problems(spec)
    if bad:
        raise ValueError('\n'.join(bad))
    d = models_dir() / name
    if d.exists():
        raise ValueError(T('models/{name} 已經存在', name=name))
    d.mkdir(parents=True)
    write_text(d / 'spec.md', SPEC_MD().format(name=name, title=title) + (SPEC_MD_MOTION() if {'rig', 'anim'} & set(spec['steps']) else ''))
    if 'anim' in spec['steps']:
        spec['contract']['animations'] = {T('【動作名稱，用英文，例如 walk】'): {'loop': True, 'seconds': [0.8, 1.2]}}
    write_text(d / 'spec.json', json.dumps(spec, ensure_ascii=False, indent=2) + '\n')
    write_text(d / 'checklist.md', T('# {title}的專屬驗收清單（累積式）\n', title=title))
    if {'manual', 'asset'} & set(spec['steps'].values()):
        import model_steps as S
        write_text(d / 'inputs' / S.SOURCES_MD, SOURCES_MD().format(title=title, head=S.SOURCES_HEAD))
    if person:
        import person as PN                            # gates/person.py
        write_text(d / PN.FILE, json.dumps(PN.START, ensure_ascii=False, indent=2) + '\n')
    if b.get('add_to_uses'):
        with SWITCH:                                   # 讀出來、改、存回去要一口氣做完，見 /api/config
            uses = list(cfg().get('uses_models', []))
            if name not in uses:
                c = raw_cfg()                          # 只改 uses_models 這一項，不把其他預設值寫進你的檔案
                c['uses_models'] = uses + [name]
                save_raw_cfg(c)
    return {'created': name}


# ---------- 執行紀錄 ----------
def list_runs():
    try:
        ws = ws_dir()
    except ValueError:                       # 還沒有專案
        return []
    if not ws.exists():
        return []
    runs, alive = [], live_runs(orch().PNAME)
    for d in ws.iterdir():
        if not d.is_dir() or d.name == 'lab' or not safe_name(d.name):
            continue
        st = {}
        if (d / 'status.json').exists():
            try:
                st = json.loads((d / 'status.json').read_text('utf-8'))
            except Exception:
                pass
        kind = 'model' if d.name.startswith('model-') else 'queue' if d.name.startswith('queue-') else 'gates' if d.name == 'gates-only' else 'code' if d.name.startswith('code-') else 'export' if d.name.startswith('export-') else 'playtest' if d.name.startswith('playtest-') else 'feedback' if d.name.startswith('feedback-') else 'find' if d.name.startswith('find-') else 'plan' if d.name.startswith('plan-') else 'run'
        runs.append({'id': d.name, 'kind': kind, 'state': st.get('state'), 'live': alive(d.name) if st.get('state') == 'running' else False, 'dry_run': st.get('dry_run'),
                     'cost': sum(u.get('cost_usd') or 0 for u in st.get('usage') or []), 'rounds': len(st.get('history', [])), 'mtime': d.stat().st_mtime})
    return sorted(runs, key=lambda r: -r['mtime'])


def run_files(run_id):
    ws = ws_dir()
    d = (ws / run_id).resolve()
    if not inside(d, ws) or not d.is_dir():
        raise ValueError(T('找不到這筆紀錄'))
    files = [str(p.relative_to(d)).replace('\\', '/') for p in sorted(d.rglob('*'))
             if p.is_file() and p.suffix in ('.md', '.json', '.png') and p.name != 'status.json']
    files = [f for f in files if safe_name(f)]       # 名稱有引號等字元的檔案不列
    return {'id': run_id, 'files': files}


# ---------- 更新工具 ----------
UPD = {'running': False, 'what': '', 'log': [], 'error': ''}    # 正在下載和準備新版（what 是 update），或裝軟體（soft）：做到哪、哪裡失敗
CLOSE = None                                                   # 關掉介面的函式：獨立視窗和瀏覽器版各自填


def update_info():
    return {**update.status(), 'job': {**UPD, 'log': UPD['log'][-40:]}}


def update_work(what, do):
    """在背景做一件更新或裝軟體的事，一次一件。這段時間拿著工作鎖，不能開始別的工作"""
    def work():
        try:
            do(UPD['log'].append)
        except Exception as e:
            UPD['error'] = str(e) or repr(e)             # 有的錯誤沒有說明文字，空的會被當成做好了
        UPD['running'] = False
    with LOCK:
        if UPD['running']:
            raise RuntimeError(T('上一件還沒做完，等它結束再試一次'))
        if job_running():
            raise RuntimeError(T('有工作正在跑，等它結束再試一次'))
        UPD.update(running=True, what=what, log=[], error='')
    threading.Thread(target=work, daemon=True).start()


# ---------- 用到的軟體 ----------
def how_choice(c):
    if not isinstance(c, dict) or c.get('how') not in update.HOW or c['how'] == 'own' and not (isinstance(c.get('path'), str) and Path(c['path']).is_file()):
        raise ValueError(T('裝法不正確'))
    return {'how': c['how'], 'path': c.get('path') or ''}


def short_place(path):
    """顯示用：軟體所在的資料夾，自己的使用者資料夾縮寫成 …"""
    d = Path(path).parent
    d = d.parent if d.name == 'cmd' else d
    home = str(Path.home())
    return '…' + str(d)[len(home):] if os.path.normcase(str(d)).startswith(os.path.normcase(home + os.sep)) else str(d)


def engine_users():
    try:
        return orch().engine_users()
    except Exception:                        # 專案的設定壞了也要能看軟體
        return {}


def software_info():
    soft = [{**x, 'place': short_place(x['path']) if x['path'] else ''} for x in soft_list()]
    try:
        old = update.leftovers(ROOT, engine_users())
    except (update.Stop, OSError):
        old = []
    able = update.able(update.release(), [x['id'] for x in soft if x['state'] != 'ok']) if soft else {}
    return {'soft': soft, 'able': able, 'old': old, 'job': {**UPD, 'log': UPD['log'][-40:]}}


def do_software(b):
    do, id = b.get('do'), b.get('id')
    info = update.release()
    t = next((t for t in update.wanted(info) if t['id'] == id), None)
    if do in ('options', 'pick', 'set') and not t and do != 'options':
        raise ValueError(T('沒有這個軟體'))
    if do in ('pick', 'set') and t.get('site'):
        raise ValueError(T('{name} 不用選，裝好後會自己找到', name=t['name']))
    if do == 'options':                      # 找一遍電腦上有哪些、可以怎麼裝，要幾秒鐘
        return {'soft': update.search(info)['soft']}
    if do == 'pick':                         # 開 Windows 的選檔視窗。換新版時照新版要的版本檢查
        lt = update.newer() if b.get('next') else None
        return update.pick(id, lt['info'] if lt else info)
    if do == 'set':
        c = how_choice(b)

        def work(say):
            with update.no_jobs(ROOT):
                update.take(t, c, info, say)
            update.use_installed()
            say(T('{name} 弄好了', name=t['name']) if c['how'] != 'skip' else T('{name} 先不裝', name=t['name']))
        update_work('soft', work)
    elif do == 'clean':
        if job_running() or UPD['running']:
            raise RuntimeError(T('有工作正在跑，等它結束再清'))
        update.clean(str(b.get('name')), ROOT, engine_users())
        UPD['error'] = ''                    # 之前換裝法失敗的訊息，不要蓋掉這次的結果
    else:
        raise ValueError(T('不支援的動作'))
    return software_info()


def do_update(b):
    do = b.get('do')
    if do == 'check':
        update.check()
    elif do == 'auto':
        update.save(update.STATE, {**(update.load(update.STATE) or {}), 'auto': bool(b.get('on'))})
    elif do == 'preview':                    # 更新前先列出要換什麼、要下載多少。不下載
        return update.preview()
    elif do == 'prepare':
        choices = {str(k): how_choice(c) for k, c in (b.get('choices') or {}).items()}
        update_work('update', lambda say: update.prepare(say=say, choices=choices))
    elif do == 'seen':                       # 更新的結果看過了
        update.RESULT.unlink(missing_ok=True)
    elif do in ('apply', 'rollback'):        # 要換掉正在用的檔案：開另一個視窗做，這邊先回應網頁，再把自己關掉
        st = update.status()
        if UPD['running'] or running_jobs():
            raise RuntimeError(T('有工作或試玩視窗還開著，等它結束再更新'))
        if not (st['ready'] if do == 'apply' else st['back']):
            raise ValueError(T('還沒有準備好的新版') if do == 'apply' else T('沒有上一版可以回去'))
        update.launch(do, 'app' if b.get('app') else 'browser')
        threading.Timer(0.5, CLOSE).start()
        return {'closing': True}
    else:
        raise ValueError(T('不支援的動作'))
    return update_info()


# ---------- HTTP ----------
class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass                                 # 不在終端機印每個請求

    def _send(self, code, body, ctype='application/json; charset=utf-8', extra_headers=None):
        data = body if isinstance(body, bytes) else (json.dumps(body, ensure_ascii=False) if not isinstance(body, str) else body).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _send_part(self, data, ctype):
        """送檔案，支援分段讀取（Range）：瀏覽器播影片時會跳過用不到的部分，只要求後面那一段"""
        m = re.fullmatch(r'bytes=(\d+)-(\d*)', self.headers.get('Range') or '')
        if not m:                                     # 沒要求分段，或是用不到的寫法：整個送
            return self._send(200, data, ctype, {'Accept-Ranges': 'bytes'})
        a, b = int(m[1]), min(int(m[2] or len(data)), len(data) - 1)
        if a > b:
            return self._send(416, b'', ctype, {'Content-Range': f'bytes */{len(data)}'})
        self._send(206, data[a:b + 1], ctype, {'Accept-Ranges': 'bytes', 'Content-Range': f'bytes {a}-{b}/{len(data)}'})

    def _guard(self, need_token=True, token_in_query=False):
        if self.headers.get('Host') not in ALLOWED_HOSTS:
            self._send(403, {'error': T('Host 不允許')}); return False
        if need_token:
            t = parse_qs(urlparse(self.path).query).get('t', [''])[0] if token_in_query else self.headers.get('X-Token')
            if not secrets.compare_digest(t or '', TOKEN):
                self._send(403, {'error': T('token 錯誤，請用啟動時開啟的網址重新整理')}); return False
        return True

    def _body(self):
        n = int(self.headers.get('Content-Length') or 0)
        return json.loads(self.rfile.read(n).decode('utf-8') or '{}') if n else {}

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == '/favicon.ico':                 # 瀏覽器會自動要網站小圖示；沒有就回空的，避免 console 出現 403
            self.send_response(204); self.end_headers(); return
        if u.path == '/':
            if not self._guard(need_token=False):
                return
            words = json.dumps({'code': language.code, 'all': language.languages(), 'words': language.words}, ensure_ascii=False).replace('<', '\\u003c')
            html = (GUI / 'index.html').read_text('utf-8').replace('__TOKEN__', TOKEN).replace('__START__', START).replace('lang="zh-Hant"', f'lang="{language.code}"', 1)
            html = language.page(html).replace('__LANGUAGE__', words)
            return self._send(200, html, 'text/html; charset=utf-8')
        if u.path.startswith('/brand/'):              # logo 和啟動動畫，不是機密，不用 token
            if self._guard(need_token=False):
                name = u.path[7:]
                try:
                    self._send_part((GUI / 'brand' / name).read_bytes(), BRAND[name]) if name in BRAND else self._send(404, {'error': T('找不到')})
                except ConnectionError:               # 影片還沒傳完就按了跳過
                    pass
                except OSError:
                    self._send(404, {'error': T('找不到')})
            return
        if u.path in SCRIPTS:
            return self._send(200, (GUI / u.path[1:]).read_bytes(), 'text/javascript; charset=utf-8') if self._guard(need_token=False) else None
        if u.path.startswith('/model/'):
            return self._serve_model(unquote(u.path[7:]))
        if u.path.startswith('/ws/'):
            return self._serve_ws(unquote(u.path[4:]))
        if u.path.startswith('/style/'):              # 風格的示範圖；圖片無法帶標頭，所以 token 放網址
            if self._guard(token_in_query=True):
                p = style_picture(orch(), unquote(u.path[7:]))
                self._send(200, p.read_bytes(), 'image/jpeg') if p else self._send(404, {'error': T('找不到')})
            return
        if u.path.startswith('/sound/'):
            return self._serve_sound(unquote(u.path[7:]))
        if u.path.startswith(('/ref/', '/input/')):
            kind, _, rest = u.path[1:].partition('/')
            return self._serve_picture(kind, unquote(rest))
        if not self._guard():
            return
        try:
            if u.path == '/api/overview':
                return self._send(200, overview())
            if u.path == '/api/file':
                p = resolve_file(q.get('path'))
                if not p:
                    return self._send(403, {'error': T('這個檔案不能從介面開啟')})
                return self._send(200, {'path': q.get('path'), 'exists': p.exists(), 'content': orch().read(p),
                                        'writable': resolve_file(q.get('path'), write=True) is not None})
            if u.path == '/api/config':
                return self._send(200, cfg())
            if u.path == '/api/job':
                since = int(q.get('since', 0))
                return self._send(200, job_info(q.get('id'), since))
            if u.path == '/api/find':                    # 最近一次找模型的結果
                pdir()
                return self._send(200, {'found': orch().find_latest()})
            if u.path == '/api/update':
                return self._send(200, update_info())
            if u.path == '/api/software':
                return self._send(200, software_info())
            if u.path == '/api/runs':
                return self._send(200, list_runs())
            if u.path == '/api/run':
                return self._send(200, run_files(q.get('id', '')))
            if u.path == '/api/lists':
                return self._send(200, {'agents': sorted(p.name for p in (ROOT / 'agents').glob('*.md')),
                                        'agents_local': sorted(p.name for p in (pdir() / 'agents.local').glob('*.md')),
                                        'checks': sorted(p.name for p in (pdir() / 'checks').glob('*.md'))})
            self._send(404, {'error': T('沒有這個路徑')})
        except Exception as e:
            self._send(400, {'error': str(e)})

    def _serve_ws(self, rel):
        """唯讀提供目前專案 workspace 裡的報告、紀錄、截圖（圖片無法帶標頭，所以 token 放網址）"""
        if not self._guard(token_in_query=True):
            return
        try:
            ws = ws_dir()
        except ValueError:
            return self._send(404, {'error': T('找不到')})
        p = (ws / rel).resolve()
        if not inside(p, ws) or not p.is_file() or p.suffix not in ('.png', '.jpg', '.webp', '.md', '.json'):
            return self._send(404, {'error': T('找不到')})
        ctype = {'.md': 'text/plain; charset=utf-8', '.json': 'application/json; charset=utf-8', '.jpg': 'image/jpeg', '.webp': 'image/webp'}.get(p.suffix, 'image/png')
        self._send(200, p.read_bytes(), ctype)

    def _serve_model(self, name):
        """唯讀提供 3D 地圖要立起來的模型。檔案被改過就不給：畫面上的要跟你看過、發布的是同一份"""
        if not self._guard():
            return
        try:
            O = orch()
            got = map_glb(O, name, O.latest_model_run(name), O.released_info(name)) if NAME_RE.match(name) and name in model_names() else None
            data = got and got[0].read_bytes()
            if not got or hashlib.sha256(data).hexdigest() != got[1]:
                return self._send(404, {'error': T('沒有可以看的模型，或檔案被改過')})
        except Exception as e:
            return self._send(400, {'error': str(e)})
        self._send(200, data, 'model/gltf-binary')

    def _serve_picture(self, kind, rel):
        """唯讀提供模型的參考圖（/ref/<模型>/<檔名>）和素材圖片（/input/<模型>/<檔名>），給模型頁預覽用；圖片無法帶標頭，所以 token 放網址。
        只認協調器認得的參考圖檔名（ref 開頭的 png／jpg／webp）和 inputs/ 裡的圖片，模型資料夾裡的其他檔案一律拿不到"""
        if not self._guard(token_in_query=True):
            return
        parts = rel.split('/')
        if len(parts) != 2 or not NAME_RE.match(parts[0]) or parts[0] not in model_names():
            return self._send(404, {'error': T('找不到')})
        d = models_dir() / parts[0]
        try:
            p = picture_file(orch(), d, kind, parts[1])
        except Exception as e:
            return self._send(400, {'error': T('讀取設定失敗：{e}', e=e)})
        if not p:
            return self._send(404, {'error': T('找不到')})
        ctype = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp'}[p.suffix.lower()]
        self._send(200, p.read_bytes(), ctype)

    def _serve_sound(self, rel):
        """試聽：/sound/file/<名稱> 是你放的音檔，/sound/synth/<種類>/<編號> 是當場合成的（不存檔）。網頁的播放器無法帶標頭，所以 token 放網址"""
        if not self._guard(token_in_query=True):
            return
        p = rel.split('/')
        try:
            O = orch()
            if len(p) == 3 and p[0] == 'synth':
                import synth
                if p[1] in synth.RECIPES and re.fullmatch(r'[1-9]\d{0,5}', p[2]):
                    return self._send(200, synth.render(p[1], int(p[2])), 'audio/wav')
            if len(p) == 2 and p[0] == 'file' and p[1] in [s['name'] for s in O.sound_list()]:
                f = O.sound_audio(p[1])
                if f:
                    return self._send(200, f.read_bytes(), {'.wav': 'audio/wav', '.ogg': 'audio/ogg', '.mp3': 'audio/mpeg'}[f.suffix])
        except Exception as e:
            return self._send(400, {'error': str(e)})
        self._send(404, {'error': T('找不到')})

    def do_POST(self):
        if not self._guard():
            return
        u = urlparse(self.path)
        try:
            shown = self.headers.get('X-Project')        # 網頁上顯示的是哪個專案。別的視窗或指令換過專案時，不能把這一頁的內容存進另一個專案
            if shown and u.path not in ('/api/project/use', '/api/project/new', '/api/job/stop', '/api/update', '/api/software', '/api/language'):
                import orchestrator as O
                if shown != O.current_project():
                    raise ValueError(T('目前專案已經換成 {current_project}，這一頁還是 {shown} 的內容，所以沒有執行。要繼續做 {shown}，請先在上方選單切回來；沒存的內容請先複製起來', current_project=O.current_project(), shown=shown))
            if u.path == '/api/import/upload':           # 模型檔可能很大：內容是檔案本身，不是 JSON
                pdir(); q = {k: v[0] for k, v in parse_qs(u.query).items()}
                return self._send(200, receive_import(q.get('batch'), q.get('name', ''), int(self.headers.get('Content-Length') or 0), self.rfile))
            b = self._body()
            if u.path == '/api/file':
                p = resolve_file(b.get('path'), write=True)
                if not p:
                    return self._send(403, {'error': T('這個檔案不能從介面修改')})
                text = b.get('content', '')
                if p.suffix == '.json':
                    try:
                        json.loads(text)
                    except json.JSONDecodeError as e:
                        return self._send(400, {'error': T('JSON 格式錯誤，沒有存檔：第 {lineno} 行第 {colno} 欄 {msg}', lineno=e.lineno, colno=e.colno, msg=e.msg)})
                write_text(p, text)
                return self._send(200, {'saved': True})
            if u.path == '/api/config':
                # 只收「有改的項目」：以你原本的檔案為底套上去，沒改的項目不會被寫進檔案（繼續用工具的預設值）
                with SWITCH:                                 # 讀出來、改、存回去要一口氣做完：兩個要求同時改設定，才不會蓋掉對方的
                    save_raw_cfg(apply_changes(raw_cfg(), b.get('changes')))
                return self._send(200, {'saved': True})
            if u.path == '/api/cmd':
                return self._send(200, do_cmd(b))
            if u.path == '/api/language':
                set_language(b.get('code'))
                return self._send(200, {'code': language.code})
            if u.path == '/api/update':
                return self._send(200, do_update(b))
            if u.path == '/api/software':
                return self._send(200, do_software(b))
            if u.path == '/api/playtest/draft':          # 意見草稿：隨時可以存，不用等工作結束
                text = b.get('text')
                if not isinstance(text, str) or len(text) > 20000:
                    raise ValueError(T('意見太長了（最多 20000 字）'))
                f = ws_dir() / 'playtest-draft.md'
                f.parent.mkdir(exist_ok=True)
                f.write_text(text, 'utf-8')
                return self._send(200, {'saved': True})
            if u.path == '/api/plan/save':
                return self._send(200, plan_save(b))
            if u.path == '/api/plan/scenes':
                return self._send(200, plan_scenes(b))
            if u.path == '/api/plan/new':
                return self._send(200, plan_new(b))
            if u.path == '/api/plan/idea':               # 想法草稿：跟意見草稿一樣隨時可以存
                text = b.get('text')
                if not isinstance(text, str) or len(text) > 20000:
                    raise ValueError(T('想法太長了（最多 20000 字）。寫成檔案再匯入，可以更長'))
                with orch().on_plan(plan_which(b)):
                    orch().plan_idea().parent.mkdir(exist_ok=True)
                    orch().plan_idea().write_text(text, 'utf-8')
                return self._send(200, {'saved': True})
            if u.path == '/api/feedback/seen':           # 上次的意見你看過了，不用再列出來
                st = orch().feedback_latest()
                if st and st['run'] == b.get('id'):
                    (ws_dir() / st['run'] / 'seen.txt').write_text('', 'utf-8')
                return self._send(200, {'saved': True})
            if u.path in ('/api/model/picture', '/api/model/picture/remove', '/api/model/sources'):
                pdir()
                return self._send(200, {'picture': add_picture, 'remove': remove_picture, 'sources': save_sources}[u.path.rsplit('/', 1)[1]](b))
            if u.path == '/api/sounds/save':
                pdir(); O = orch()
                if not O.sounds_on():
                    raise ValueError(T('這個專案還沒有音效功能'))
                O.save_sounds(b.get('sounds'))
                return self._send(200, {'saved': True})
            if u.path == '/api/sounds/upload':
                from sound_gate import MAX_BYTES
                pdir(); O = orch()
                data = base64.b64decode(b.get('data') or '', validate=True)
                if not data or len(data) > MAX_BYTES:
                    raise ValueError(T('音檔是空的，或超過 {x} MB。音樂請用 .ogg', x=MAX_BYTES // 1024 // 1024))
                O.set_sound(str(b.get('name')), data, str(b.get('ext')).lower())
                return self._send(200, {'saved': True})
            if u.path == '/api/job/stop':
                return self._send(200, {'stopped': stop_job(b.get('id'))})
            if u.path == '/api/queue/remove':
                return self._send(200, queue_remove(b.get('name')))
            if u.path == '/api/import':
                pdir()
                return self._send(200, start_import(b))
            if u.path == '/api/import/clips':
                pdir()
                return self._send(200, import_clips(b))
            if u.path == '/api/newmodel':
                return self._send(200, new_model(b))
            if u.path in ('/api/project/use', '/api/project/new'):
                # 工作在跑的時候換專案，畫面會跟正在跑的工作對不上；等它結束再換
                if job_running():
                    raise RuntimeError(T('有工作正在跑，等它結束再切換或新增專案'))
                import orchestrator as O          # 不用 orch()：目前專案的資料夾不見了，也要能切換到別的專案
                with O.JobLock(T('切換或新增專案')):
                    if u.path == '/api/project/use':
                        O.use_project(str(b.get('name') or ''))
                        return self._send(200, {'project': b.get('name')})
                    p, (git_ok, git_out) = O.new_project(str(b.get('name') or '').strip(), str(b.get('game') or 'game').strip(), str(b.get('path') or '').strip() or None)
                return self._send(200, {'project': O.current_project(), 'path': str(p), 'git_ok': git_ok, 'git_output': git_out[-300:]})
            self._send(404, {'error': T('沒有這個路徑')})
        except Exception as e:
            self._send(400, {'error': str(e)})


def open_server(first=8765):
    """建立伺服器（還沒開始服務），回傳 (伺服器, 網址)。瀏覽器版和獨立視窗版（app.py）共用"""
    ThreadingHTTPServer.allow_reuse_address = os.name != 'nt'      # Windows 上開著它，兩個介面會占到同一個埠號，網頁分不清連到哪一個
    ThreadingHTTPServer.request_queue_size = 64       # 預設只讓 5 個連線排隊；網頁一打開會同時要影片、圖片和資料，超過就被拒絕
    srv = None
    for port in range(first, first + 20):             # 埠號被占用就往後找
        try:
            srv = ThreadingHTTPServer(('127.0.0.1', port), H)
            break
        except OSError:
            continue
    if not srv:
        raise RuntimeError(T('找不到可用的埠號'))
    port = srv.server_address[1]
    ALLOWED_HOSTS.update({f'127.0.0.1:{port}', f'localhost:{port}'})
    return srv, f'http://127.0.0.1:{port}/'


def show_project():
    """啟動時印出目前專案，順便補上專案缺的檔案；在背景看有沒有新版（一天最多一次）"""
    threading.Thread(target=update.auto_check, daemon=True).start()
    threading.Thread(target=soft_list, daemon=True).start()           # 先問過每個軟體的版本，總覽才看得出版本不合
    try:
        O = orch()                                # 切到目前專案時，會從 templates/ 補上專案缺的檔案
        if not O.current_project():
            print(T('還沒有專案：請在介面上方按「新增專案」'), flush=True)
        else:
            print(T('目前專案：{current_project}', current_project=O.current_project()), flush=True)
            if O.CREATED:
                print(T('已從 templates/ 補上這個專案缺的檔案：') + T('、').join(O.CREATED), flush=True)
    except Exception as e:
        print(T('讀取專案設定失敗（flow.config.json 格式錯誤？）：{e}', e=e), flush=True)


def main():
    ap = argparse.ArgumentParser(description=T('iciici Forge 的圖形化介面'))
    ap.add_argument('--port', type=int, default=8765)
    ap.add_argument('--no-browser', action='store_true', help=T('不要自動開瀏覽器'))
    a = ap.parse_args()
    state, text = update.startup()
    if state:
        if state == 'broken':
            update.launch('repair', 'browser')
        sys.exit(text)
    try:
        srv, url = open_server(a.port)
    except RuntimeError as e:
        sys.exit(str(e))
    print(T('iciici Forge 介面已啟動：{url}\n關閉介面：在這個視窗按 Ctrl+C', url=url), flush=True)
    global CLOSE
    CLOSE = srv.shutdown
    show_project()
    if not a.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if stop_all():
            print(T('已停止還在跑的工作。'))
        srv.server_close()


if __name__ == '__main__':
    main()
