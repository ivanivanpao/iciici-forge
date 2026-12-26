#!/usr/bin/env python3
"""關卡 1A（模型檢查）：Blender 匯出 .glb → 放進乾淨的 Godot 檢視器量尺寸、截圖 → 對照 spec.json。

  python model_gate.py --source models/tower/build_model.py --spec models/tower/spec.json --out <輸出資料夾>
  python model_gate.py --view <model.glb> --spec models/tower/spec.json      # 開視窗自己看：左鍵拖曳旋轉、滾輪縮放，關掉視窗就結束

--source 是 .py（AI 寫的 build_model.py）或 .blend（人手動做的），走同一套檢查。
輸出 <out>/model.glb、截圖、gate-result.json。全部通過回傳 0，沒過回傳 1。
"""
import argparse, ast, contextlib, hashlib, json, os, shutil, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import glb as GLB, model_steps as MS
import language
from language import T
from godot_common import NO_CONSOLE, NOTES, drop_temp, godot_bin, heavy_slot, own_temp, run_godot, run_tree

HERE = Path(__file__).resolve().parent
BLENDER_TIMEOUT = 600

# ---------- 建模腳本的靜態檢查（執行之前先看一遍原始碼）----------
# 模型只能用程式產生：不讀寫檔案、不連網、不用外部素材、亂數要有固定種子。
# 這是「白名單＋常見寫法」的檢查，刻意繞還是繞得過，所以協調器在檢查期間另外會比對並還原受保護的檔案。
ALLOWED_IMPORTS = {'bpy', 'bmesh', 'mathutils', 'math', 'cmath', 'random', 'colorsys', 'itertools', 'functools', 'operator',
                   'collections', 'dataclasses', 'typing', 'enum', '__future__'}
BANNED_NAMES = {'open', 'exec', 'eval', 'compile', 'getattr', 'globals', 'vars', 'input', 'breakpoint'}
BANNED_ATTRS = {'wm', 'script', 'file', 'libraries', 'handlers', 'timers', 'load', 'load_from_file', 'save', 'save_render', 'filepath', 'filepath_raw'}
BANNED_ATTR_PREFIX = ('import_', 'export_')


def source_violations(path):
    """回傳違規清單（附行號）。語法錯誤不在這裡處理：交給 Blender 執行時報錯，訊息比較完整"""
    try:
        tree = ast.parse(Path(path).read_text('utf-8-sig'))
    except (SyntaxError, ValueError):
        return []
    bad = []
    put = lambda node, msg: bad.append(T('第 {lineno} 行：{msg}', lineno=node.lineno, msg=msg))
    uses_random = seeded = False
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                top = a.name.split('.')[0]
                if top not in ALLOWED_IMPORTS:
                    put(n, T('不能 import {name}（只能用 bpy、bmesh、mathutils 和純計算的標準函式庫）', name=a.name))
                uses_random |= top == 'random'
        elif isinstance(n, ast.ImportFrom):
            top = (n.module or '').split('.')[0]
            if top in ('bpy', 'random'):
                put(n, T('請寫 import {top}，不要用 from {module} import …（檢查程式才看得懂用了什麼）', top=top, module=n.module))
            elif n.level or top not in ALLOWED_IMPORTS:
                put(n, T('不能 import {module}（只能用 bpy、bmesh、mathutils 和純計算的標準函式庫）', module=n.module or T('相對路徑')))
        elif isinstance(n, ast.Name) and (n.id in BANNED_NAMES or (n.id.startswith('__') and n.id != '__name__')):
            put(n, T('不能用 {id}（建模腳本不可以讀寫檔案或動態執行程式）', id=n.id))
        elif isinstance(n, ast.Attribute) and (n.attr in BANNED_ATTRS or n.attr.startswith(BANNED_ATTR_PREFIX) or n.attr.startswith('__')):
            put(n, T('不能用 .{attr}（建模腳本不可以讀寫檔案、載入外部素材）', attr=n.attr))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ('seed', 'Random') \
                and isinstance(n.func.value, ast.Name) and n.func.value.id == 'random':
            if n.args or n.keywords:
                seeded = True
            else:
                put(n, T('random.{attr}() 要給固定的種子，例如 random.{attr}(1)', attr=n.func.attr))
    if uses_random and not seeded:
        bad.append(T('用了 random 卻沒有固定種子：請先 random.seed(數字)，每次做出來的模型才會一樣'))
    return bad


# ---------- Blender ----------
def blender_cmd(script='export_model.py'):
    """BLENDER 指向 blender 執行檔。BLENDER_PY 指向裝了 bpy 模組的 python（沒有完整 Blender 的測試環境用）"""
    if os.environ.get('BLENDER_PY'):
        return [os.environ['BLENDER_PY'], str(HERE / 'blender' / script), '--']
    exe = os.environ.get('BLENDER') or shutil.which('blender')
    if not exe:
        raise SystemExit(T('找不到 Blender：請設定環境變數 BLENDER'))
    return [exe, '--background', '--factory-startup', '--python-exit-code', '1', '--python', str(HERE / 'blender' / script), '--']


def run_blender(script, args, log_file, mark, what):
    """在 Blender 裡執行 gates/blender/ 的一支程式，回傳錯誤清單（空的代表成功）。mark：成功會印 <mark>_OK，失敗印 <mark>_FAIL"""
    try:
        r = run_tree(blender_cmd(script) + [str(a) for a in args], BLENDER_TIMEOUT, **NO_CONSOLE)
        log, rc = (r.stdout + r.stderr).decode('utf-8', 'replace'), r.returncode
    except subprocess.TimeoutExpired as e:
        log, rc = ((e.stdout or b'') + (e.stderr or b'')).decode('utf-8', 'replace'), 124
    log_file.write_text(log, 'utf-8')
    if rc == 124:
        return [T('Blender 逾時（{blender_timeout} 秒），已強制結束', blender_timeout=BLENDER_TIMEOUT)]
    if rc or f'{mark}_OK' not in log:
        lines = [l for l in log.splitlines() if l.startswith(f'{mark}_FAIL') or 'Error' in l]
        return [T('{what}失敗：', what=what) + l[:400] for l in lines] or [T('{what}失敗，看 {name}', what=what, name=log_file.name)]
    return []


def export_glb(source, glb, log_file, spec, stage='full', shape=None, home=None):
    """用 Blender 檢查並匯出 .glb，回傳錯誤清單（空的代表成功）。home：inputs/ 所在的模型資料夾"""
    glb.unlink(missing_ok=True)
    spec = Path(spec).resolve()
    args = [Path(source).resolve(), glb, spec, stage, Path(home or spec.parent).resolve() / 'inputs', *([Path(shape).resolve() / 'shape.blend'] if shape else [])]
    return run_blender('export_model.py', args, log_file, 'MODEL', T('Blender 匯出')) or ([] if glb.exists() else [T('Blender 匯出失敗，看 blender.log')])


HIGH_SHOT = {'name': 'high', 'file': 'high.png', 'describe': T('高模和低模並排：左邊兩個是高模，右邊兩個是這次的低模（凹凸是圖片做的；高模自己有凹凸圖片的話也會套用），下面一排是從背後看。都換成灰色，只比形狀和凹凸，左右要看起來一樣')}


def measure_high(source, spec_file, spec, home, out):
    """在乾淨的 Blender 裡比對高模和匯出的 model.glb。回傳 (錯誤清單, 量到的內容)"""
    mine = out / 'high.blend'                                # AI 腳本做的高模，匯出時存的；比完就刪，檔案很大
    if MS.given_high(spec):
        src, which = home / 'inputs' / MS.HIGH_FILE, 'all'
    else:
        src, which = Path(source).resolve() if spec.get('source') == 'manual' else mine, 'named'
    try:
        errors = run_blender('check_high.py', [src, which, out / 'high.json', out / 'model.glb', Path(spec_file).resolve(), out / 'high.png'], out / 'high.log', 'HIGH', T('高模比對'))
        return errors, None if errors else json.loads((out / 'high.json').read_text('utf-8'))
    finally:
        mine.unlink(missing_ok=True)


# ---------- Godot 檢視器 ----------
class Lab:
    """檢視器專案的一次性副本：每次用全新的，不會殘留上一個模型的匯入快取。用 with 開，結束自動刪掉"""
    def __init__(self, glb, shape=None):
        self.glb, self.shape = glb, shape                    # shape：通過的外形，只審查動作時用來比對

    def __enter__(self):
        self.dir = own_temp('flow-lab-')
        shutil.copytree(HERE / 'godot_lab', self.dir, dirs_exist_ok=True, ignore=shutil.ignore_patterns('.godot', 'incoming'))
        (self.dir / 'incoming').mkdir()
        shutil.copy(self.glb, self.dir / 'incoming' / 'model.glb')
        shutil.copy(HERE.parent / 'gui' / 'brand' / 'oxanium.woff2', self.dir / 'ui.woff2')     # 給人看的操作介面用，跟工具同一種字型
        if language.code != language.HOME:           # 視窗上的操作說明用你選的語言
            shutil.copy(language.FOLDER / f'{language.code}.json', self.dir / 'words.json')
        if self.shape:
            shutil.copy(self.shape, self.dir / 'incoming' / 'shape.glb')
        return self.dir

    def __exit__(self, *_):
        drop_temp(self.dir)


def view(glb, spec, viewport, game=None):
    """開檢視器視窗給人看，等到視窗關掉。回傳錯誤清單。
    規格旁邊有 controls.json（誰是玩家操作、按哪個鍵做哪個動作）就帶進去；game 是遊戲資料夾，用它的按鍵設定"""
    with Lab(glb) as lab:
        for f, name in ((Path(spec).parent / 'controls.json', 'controls.json'), (Path(game or lab / 'none') / 'project.godot', 'game_input.cfg')):
            if f.is_file():
                shutil.copy(f, lab / name)
        imp = run_godot(lab, ['--import'], lab / 'import.log')
        if not imp['ok']:
            return imp['errors']
        # 視窗跟著這支程式：協調器結束時不關（它用 keep 開這支），但你按「停止」把這支結束掉時，視窗一定會跟著關，不會變成沒人管的視窗
        r = run_tree([godot_bin(), '--path', str(lab), '--resolution', viewport, '--', f'--spec={Path(spec).resolve()}'], **NO_CONSOLE)
        return [] if r.returncode == 0 else [T('檢視器結束時回傳碼 {returncode}：', returncode=r.returncode) + (r.stdout + r.stderr).decode('utf-8', 'replace')[-800:]]


def check_spec(st, spec):
    checks, c = spec.get('checks', {}), spec['contract']
    bad, good = [], []
    put = lambda ok, msg: (good if ok else bad).append(msg)
    tol = c.get('tolerance', 0.05)                               # 程式是照接合規格寫的，模型一定要對得上
    for key in ('bbox_min', 'bbox_max'):
        for ax, v, want in zip('xyz', st[key], c[key]):
            put(abs(v - want) <= tol, T('接合規格 {key}.{ax} = {v}（要求 {want} ± {tol}）', key=key, ax=ax, v=v, want=want, tol=tol))
    if c.get('collision'):
        put(st['collision_shapes'] > 0, T('碰撞形狀數 {collision_shapes}（接合規格要求有碰撞）', collision_shapes=st['collision_shapes']))
    for key, label in (('size', T('尺寸')), ('bbox_min', T('包圍盒最小角')), ('bbox_max', T('包圍盒最大角'))):
        for ax, v, r in zip('xyz', st[key], checks.get(key) or []):
            if r is not None:
                put(r[0] <= v <= r[1], T('{label}.{ax} = {v}（要求 {r} ~ {r2}）', label=label, ax=ax, v=v, r=r[0], r2=r[1]))
    for key, stat, label in (('max_triangles', 'triangles', T('三角形數')), ('max_materials', 'materials', T('材質數')), ('max_meshes', 'meshes', T('網格數'))):
        if key in checks:
            put(st[stat] <= checks[key], T('{label} {st}（上限 {checks}）', label=label, st=st[stat], checks=checks[key]))
    put(bool(spec.get('views')), T('截圖角度 {count} 個（至少要有 1 個，不然沒有截圖可以審查）', count=len(spec.get('views') or [])))
    put(st['nan_meshes'] == 0, T('含無效頂點的網格數 {nan_meshes}（必須是 0）', nan_meshes=st['nan_meshes']))
    return bad, good


def for_stage(spec, stage):
    """只做外形的那一段：骨架、動畫還沒開始做，當成沒有勾"""
    if stage != 'shape':
        return spec
    return {**spec, 'steps': {k: v for k, v in spec['steps'].items() if k not in MS.MOTION}, 'contract': {k: v for k, v in spec['contract'].items() if k != 'animations'}}


def look_inside(spec, glb, out):
    """量 .glb 的內容，並把圖片和「有貼到模型的位置」交給檢視器去看圖片內容。沒有 steps 的舊規格不量，回傳 None"""
    steps = MS.steps_of(spec)
    if steps is None:
        return None
    m = {'facts': GLB.facts(glb), 'uv': GLB.uv_report(glb, MS.limits(spec)['uv_tiling']) if 'uv' in steps else None}
    if m['facts']['images'] and m['uv']:
        d = out / 'textures'
        shutil.rmtree(d, ignore_errors=True); d.mkdir()
        todo, marks = {}, json.loads((out / 'bake.json').read_text('utf-8')) if (out / 'bake.json').exists() else {}
        for n, i in enumerate(GLB.images(*GLB.load(glb))):
            pts = m['uv']['cover'].get(n)
            if pts:
                m['facts']['images'][n]['unbaked'] = MS.unbaked(marks, i['name'], pts)
                f = d / (str(n) + ('.png' if i['data'][:4] == b'\x89PNG' else '.jpg'))
                f.write_bytes(i['data'])
                todo[n] = {'file': str(f), 'points': pts}
        (out / 'textures.json').write_text(json.dumps(todo), 'utf-8')
    return m


def check_steps(spec, m, inputs, lab, shape=None):
    """對照勾選的步驟檢查。m：look_inside() 量到的；inputs：你或素材提供的檔案；lab：檢視器量到的；shape：(通過的外形, 這次的模型)"""
    if m is None:
        return [], []
    steps, lim, f, st = MS.steps_of(spec), MS.limits(spec), m['facts'], lab['stats']
    bad, good = MS.unselected(steps, f), []
    if not bad:
        good.append(T('沒勾的步驟沒有出現在模型裡（圖片、骨架、動作）'))
    bad += MS.missing(steps, f)
    given = {hashlib.sha256(p.read_bytes()).hexdigest(): p.name for p in inputs if p.suffix.lower() in MS.IMAGE_EXTS}
    for i in f['images']:
        i['given'] = given.pop(i['sha256'], None)
    if given and 'bake' not in steps:                            # 有勾烘焙的話，圖片可能是拿去烤進另一張圖
        bad.append(T('提供的圖片沒有用到：{values}', values=T('、').join(given.values())))
    parts = [MS.check_uv(lim, m['uv'])] if m['uv'] else []
    parts += [MS.check_images(steps, lim, f, lab.get('textures', {}))] if f['images'] and m['uv'] else []
    if 'rig' in steps:
        msg = [T('骨頭 {bones} 根（上限 {max_bones}）', bones=f['bones'], max_bones=lim['max_bones'])]
        parts.append(([], msg) if f['bones'] <= lim['max_bones'] else (msg, []))
        parts.append(MS.check_joints(spec, max(st['size']), lab.get('joints', {}), lab.get('ties', [])))
    if 'anim' in steps:
        ground = min(spec.get('ground_y', 0), st['bbox_min'][1])         # 靜止時就在地板下的模型（例如掛在下面的燈），從它自己的最低點算
        parts += [MS.check_clips(spec, f), MS.check_motion(spec, max(st['size']), lab.get('clips', {}), ground)]
    if shape:
        old, new = map(GLB.look, shape)
        parts.append(MS.check_same_shape({**lab['shape'], 'look': sorted(k for k in {*old, *new} if old.get(k) != new.get(k))}))
    return bad + [x for b, _ in parts for x in b], good + [x for _, g in parts for x in g]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--source'); ap.add_argument('--spec', required=True); ap.add_argument('--out')
    ap.add_argument('--viewport', default='900x700'); ap.add_argument('--view', metavar='GLB')
    ap.add_argument('--game', metavar=T('資料夾'), help=T('開檢視器時：遊戲資料夾，操作的按鍵照它的設定'))
    ap.add_argument('--stage', choices=('full', 'shape', 'motion'), default='full', help=T('full 一次檢查全部；shape 只做外形，另存 shape.blend；motion 接著做動作'))
    ap.add_argument('--home', metavar=T('資料夾'), help=T('inputs/ 所在的模型資料夾；沒寫就是 --spec 所在的資料夾'))
    ap.add_argument('--high', metavar='BLEND', help=T('只列出高模裡有什麼，寫進 <out>/high.json'))
    ap.add_argument('--shape', metavar=T('資料夾'), help=T('只做動作時：通過的外形放在哪裡（model.glb、shape.blend）'))
    a = ap.parse_args()
    if a.view:
        errors = view(a.view, a.spec, a.viewport, a.game)
        print('\n'.join(errors))
        return 1 if errors else 0
    if a.high and a.out:
        out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
        errors = run_blender('check_high.py', [Path(a.high).resolve(), 'all', out / 'high.json'], out / 'high.log', 'HIGH', T('高模讀取'))
        print('\n'.join(errors))
        return 1 if errors else 0
    if not a.source or not a.out:
        ap.error(T('要給 --source 和 --out（或用 --view 開檢視器、--high 看高模）'))
    if (a.stage == 'motion') != bool(a.shape):
        ap.error(T('--stage motion 要跟 --shape 一起用'))
    out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    for old in ('gate-result.json', 'model.glb', 'lab.json', 'textures.json', 'bake.json', 'high.json', 'high.png', 'high.blend'):    # 不能讀到上一次的結果
        (out / old).unlink(missing_ok=True)
    spec = for_stage(json.loads(Path(a.spec).read_text('utf-8-sig')), a.stage)
    shape = Path(a.shape).resolve() / 'model.glb' if a.shape else None
    home = Path(a.home or Path(a.spec).parent).resolve()
    res = {'ok': False, 'errors': [], 'failed_checks': [], 'passed_checks': [], 'stats': None, 'shots': [], 'violations': []}

    res['errors'] = MS.view_problems(spec)
    if not res['errors'] and Path(a.source).suffix == '.py':
        res['violations'] = source_violations(a.source)          # 有違規就不執行，避免腳本真的去讀寫檔案或連網
    if not res['errors'] and not res['violations']:
        res['errors'] = export_glb(a.source, out / 'model.glb', out / 'blender.log', a.spec, a.stage, a.shape, home)
        high = None
        if not res['errors'] and 'high' in (MS.steps_of(spec) or {}) and a.stage != 'motion':
            res['errors'], high = measure_high(a.source, a.spec, spec, home, out)
        if not res['errors']:
            inside = look_inside(spec, out / 'model.glb', out)
            with Lab(out / 'model.glb', shape) as lab:
                (lab / 'spec.json').write_text(json.dumps(spec), 'utf-8')      # 只做外形時，跟原本的規格不一樣
                imp = run_godot(lab, ['--import'], out / 'import.log')
                res['errors'] += imp['errors']
                if imp['ok']:
                    g = run_godot(lab, ['--resolution', a.viewport, '--', f'--spec={lab / "spec.json"}', f'--out={out}'], out / 'lab.log', r'LAB_OK', window=True)
                    res['errors'] += g['errors']
                    if g['ok']:
                        d = json.loads((out / 'lab.json').read_text('utf-8'))
                        res['stats'], res['shots'] = d['stats'], d['shots'] + ([HIGH_SHOT] if high and high['objects'] else [])
                        for bad, good in (check_spec(d['stats'], spec), check_steps(spec, inside, MS.used_inputs(spec, home), d, shape and (shape, out / 'model.glb')), *([MS.check_high(spec, high)] if high else [])):
                            res['failed_checks'] += bad; res['passed_checks'] += good
    res['ok'] = not res['errors'] and not res['failed_checks'] and not res['violations'] and res['stats'] is not None
    res['notes'] = NOTES
    (out / 'gate-result.json').write_text(json.dumps(res, ensure_ascii=False, indent=2), 'utf-8')
    print(json.dumps({k: res[k] for k in ('ok', 'errors', 'violations', 'failed_checks', 'stats')}, ensure_ascii=False))
    return 0 if res['ok'] else 1


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); sys.stderr.reconfigure(encoding='utf-8')     # 訊息有中文；Windows 預設編碼不是 UTF-8
    with contextlib.nullcontext() if '--view' in sys.argv else heavy_slot():       # 檢視器是你開來看的，不用排隊
        sys.exit(main())
