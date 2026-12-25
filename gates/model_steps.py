"""模型的可選步驟：spec.json 的 steps 有哪些、可以怎麼搭配。協調器和介面都照這裡的規則，只看規格，不執行任何東西。

  "steps": {"uv": "script", "texture": "asset"}      步驟: 誰做
沒有 steps 的舊規格照舊檢查；{} 代表只做粗模，不能有貼圖、骨架、動作。
"""
import base64, json, re
from pathlib import Path
from language import T

STEPS = {'high': T('高模'), 'retopo': T('拓撲'), 'uv': T('展 UV'), 'bake': T('烘焙'), 'texture': T('貼圖'), 'rig': T('綁骨架'), 'anim': T('做動畫')}
WHO = {'script': T('AI 寫腳本'), 'manual': T('你做'), 'asset': T('現成素材')}
MOTION = ('rig', 'anim')                     # 第二段「動作」的步驟；其他都屬於第一段「外形」
PRESETS = {'prop': (T('道具'), ()), 'pattern': (T('有花紋'), ('uv', 'bake', 'texture')), 'moving': (T('會動'), ('rig', 'anim')), 'all': (T('全部'), tuple(STEPS))}
# 檢查的上限，寫在 spec.json 的 checks，沒寫就用這裡的；只有你能改
LIMITS = {'max_bones': 80, 'max_texture': 1024, 'max_uv_overlap': 0.05, 'max_uv_stretch': 0.1, 'max_bake_missing': 0.01, 'uv_tiling': False,
          'max_high_distance': 0.03, 'max_high_missing': 0.05}
HIGH_FILE = 'high.blend'                     # 你或素材提供的高模，放在 inputs/
HIGH_TIMES = 4                               # 高模的面數至少要是低模的幾倍，低於這個就不叫高模
# 動作的容許值，寫在 checks.motion，單位公尺；沒寫就照模型最長的一邊乘上這裡的比例。個別動作寫在 checks.motion.clips.<動作>
MOTION_LIMITS = {'below_ground': (0.035, T('低於地板')), 'loop_gap': (0.01, T('循環的頭尾差')), 'jump': (0.2, T('相鄰兩格的移動')), 'outside': (0.75, T('超出靜止時的範圍')),
                 'stretch': (0.07, T('一條邊被拉長'))}
CLIP_RE = re.compile(r'[A-Za-z][A-Za-z0-9_]*$')
IMAGE_EXTS = ('.png', '.jpg', '.jpeg')       # inputs/ 裡可以放的圖片
SOURCES_MD = 'SOURCES.md'
SOURCES_HEAD = T('| 檔案 | 來源（網址或怎麼來的） | 作者 | 授權 |\n|---|---|---|---|\n')
ONLY_SCRIPT = ('retopo', 'uv', 'bake')        # source 是 script 時，這幾步跟著建模腳本一起做，只能由 AI 做
NEEDS = (('bake', ('uv',), T('沒有 UV，烤出來的圖片不知道貼在哪裡')), ('texture', ('uv',), T('沒有 UV，圖片不知道貼在哪裡')),
         ('retopo', ('high',), T('拓撲是把高模重做成低面數')), ('high', ('retopo', 'bake'), T('不然高模的細節進不了遊戲')))


def steps_of(spec):
    """勾了哪些步驟 {步驟: 誰做}。沒有 steps（舊規格，不檢查步驟）是 None；寫錯的由 step_problems 說明"""
    s = spec.get('steps') if isinstance(spec, dict) else None
    return s if isinstance(s, dict) else None


def choices(step, source):
    """這個步驟可以由誰做。第一個是預設。source 是 manual 時全部在你的 source.blend 裡，AI 不會參與"""
    if step == 'high' and source != 'manual':
        return 'manual', 'asset', 'script'                       # AI 只適合做規則的凹凸，所以預設是你做
    return ('manual', 'asset') if source == 'manual' else ('script',) if step in ONLY_SCRIPT else tuple(WHO)


def step_problems(spec):
    """steps 寫錯或搭配不起來的地方。開工前檢查，不合就不叫 AI"""
    if 'steps' not in spec:
        return []
    s = spec['steps']
    if not isinstance(s, dict):
        return [T('steps 要是物件，例如 {"uv": "script"}；只做粗模就寫 {}')]
    bad = [T('steps 沒有「{k}」這個步驟，可以用的是 {steps}', k=k, steps=T('、').join(STEPS)) for k in s if k not in STEPS]
    bad += [T('steps.{k}（{steps}）要寫誰做：{who}，收到 {v!r}', k=k, steps=STEPS[k], who=T('、').join(WHO), v=v) for k, v in s.items() if k in STEPS and v not in WHO]
    src = 'manual' if spec.get('source') == 'manual' else 'script'
    for k, v in s.items():
        if k in STEPS and v in WHO and v not in choices(k, src):
            bad.append(T('steps.{k} 不能是 {v}：', k=k, v=v) + (T('source 是 manual 時全部由你在 source.blend 做好，只能寫 manual 或 asset') if src == 'manual' else
                       T('「{steps}」跟著建模腳本一起做，只能寫 script。要自己做的話，把 source 改成 manual', steps=STEPS[k])))
    if len({s[k] == 'script' for k in MOTION if k in s}) == 2:
        bad.append(T('「綁骨架」和「做動畫」在同一個檔案裡，要由同一邊做：都寫 script，或都不要寫 script'))
    for k, need, why in NEEDS:
        if k in s and not any(n in s for n in need):
            bad.append(T('勾了「{steps}」就要勾「{need}」：{why}', steps=STEPS[k], need=T('」或「').join((STEPS[n] for n in need)), why=why))
    if 'retopo' in s and not (spec.get('checks') or {}).get('max_triangles'):
        bad.append(T('勾了「拓撲」就要在 checks.max_triangles 寫低模最多幾個三角形'))
    return bad


def limits(spec):
    c = spec.get('checks')
    return {k: (c if isinstance(c, dict) else {}).get(k, v) for k, v in LIMITS.items()}


def limit_problems(spec):
    """checks 裡跟步驟有關的上限寫錯"""
    bad = []
    for k, v in limits(spec).items():
        ok = isinstance(v, bool) if isinstance(LIMITS[k], bool) else isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0
        if not ok:
            bad.append(T('checks.{k} 要是{x}，收到 {v!r}', k=k, x=T(' true 或 false') if isinstance(LIMITS[k], bool) else T('不小於 0 的數字'), v=v))
    return bad


VIEW_POINTS = {'dir': T('從哪個方向看'), 'target': T('鏡頭看向哪一點'), 'up': T('畫面上方是哪個方向')}


def view_problems(spec):
    """截圖角度（views）寫錯或還沒填的地方。不先說的話，檢視器會直接出錯，看不出是哪一格"""
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    views, bad = spec.get('views') or [], []
    if not isinstance(views, list) or not all(isinstance(v, dict) and isinstance(v.get('name'), str) and v['name'] for v in views):
        return [T('views 要是清單，每一個角度寫成 {"name": "1-iso", "dir": [1, 0.6, 1], "describe": "應該看到什麼"}')]
    for v in views:
        for k, what in VIEW_POINTS.items():
            p, where = v.get(k), T('截圖角度「{name}」的 {k}（{what}）', name=v['name'], k=k, what=what)
            if p is None and k != 'dir':
                continue
            hole = next(((i, x) for i, x in enumerate(p) if isinstance(x, str) and '【' in x), None) if isinstance(p, list) else None
            if hole:
                bad.append(T('{where}第 {x} 格還沒填，現在是範本的「{hole}」。請換成數字，單位公尺', where=where, x=hole[0] + 1, hole=hole[1]) + (eye_hint(spec) if '眼睛' in hole[1] or 'eye' in hole[1] else ''))
            elif not (isinstance(p, list) and len(p) == 3 and all(map(num, p))) or k != 'target' and not any(p):
                bad.append(T('{where}要是 3 個數字 [x, y, z]{x}，收到 {dumps}', where=where, x='' if k == 'target' else T('，不能都是 0'), dumps=json.dumps(p, ensure_ascii=False)))
    return bad


def eye_hint(spec):
    """眼睛大約多高：人的眼睛在身高的 93% 左右。只給參考，由你填"""
    top = ((spec.get('contract') or {}).get('bbox_max') or [None] * 3)[1:2]
    return T('。這個模型高 {top:g} 公尺，一般人的話大約填 {x:.2f}', top=top[0], x=top[0] * 0.93) if top and isinstance(top[0], (int, float)) and top[0] > 0 else ''


# ---------- 你或素材提供的檔案：models/<名稱>/inputs/ ----------
def input_files(d):
    """inputs/ 裡的檔案（不含子資料夾）"""
    f = Path(d) / 'inputs'
    return sorted(p for p in f.iterdir() if p.is_file()) if f.is_dir() else []


def given_high(spec):
    """高模是不是你或素材提供的 inputs/high.blend（不是的話，就在建模腳本或 source.blend 裡）"""
    return spec.get('source') != 'manual' and (steps_of(spec) or {}).get('high') in ('manual', 'asset')


def used_inputs(spec, d):
    """這個模型用得到的 inputs/ 檔案。通過之後這些檔案改了，要重新過關；用不到就不管"""
    s = steps_of(spec) or {}
    pick = set()
    if spec.get('source') != 'manual':
        if given_high(spec):
            pick |= {p for p in input_files(d) if p.name == HIGH_FILE}
        if s.get('texture') in ('manual', 'asset'):
            pick |= {p for p in input_files(d) if p.suffix.lower() in IMAGE_EXTS}
    if 'asset' in s.values():
        pick |= {p for p in input_files(d) if p.name == SOURCES_MD}
    return sorted(pick)


def table_line(l):
    """表格標題下面那條線（|---|---|）。靠它認出標題列：標題寫什麼語言都可以"""
    return bool(re.fullmatch(r'\|[\s|:-]*-[\s|:-]*', l.strip()))


def asset_rows(d):
    """SOURCES.md 表格裡的素材 {檔案: {source, author, license}}。【…】是還沒填的範本文字，當成空的"""
    f = Path(d) / 'inputs' / SOURCES_MD
    out, lines = {}, f.read_text('utf-8-sig').splitlines() if f.is_file() else []
    for i, line in enumerate(lines):
        c = [x.strip().strip('`') for x in line.strip().strip('|').split('|')]
        if line.strip().startswith('|') and len(c) == 4 and c[0] not in ('檔案', '') and not table_line(line) and not table_line(''.join(lines[i + 1:i + 2])):
            out[c[0]] = {k: '' if '【' in v else v for k, v in zip(('source', 'author', 'license'), c[1:])}
    return out


def set_asset_rows(text, rows):
    """把 {檔案: {source, author, license}} 寫進 SOURCES.md 的內容，回傳新的內容。已經有的那一列直接換掉，沒有的接在表格最後，
    值是 None 就拿掉那一列；你在表格以外寫的文字都不動"""
    for n, r in rows.items():
        if any(c in v for v in (n, *(r or {}).values()) for c in '|\r\n【】`'):
            raise ValueError(T('{n}：檔名和來源、作者、授權裡不能有 |、【】、` 或換行', n=n))
    line = lambda n: '| ' + ' | '.join((n, *(rows[n].get(k, '').strip() for k in ('source', 'author', 'license')))) + ' |'
    name = lambda l: l.strip().strip('|').split('|')[0].strip().strip('`') if l.strip().startswith('|') else None
    out, done = [], set()
    for l in text.splitlines():
        n = name(l)
        if n not in rows or n in done:
            out.append(l)
        else:
            done.add(n)
            out += [line(n)] if rows[n] is not None else []
    new = [line(n) for n in rows if n not in done and rows[n] is not None]
    if new and not any(name(l) == '檔案' or table_line(l) for l in out):
        out += ([''] if out and out[-1].strip() else []) + SOURCES_HEAD.splitlines()
    last = max((i for i, l in enumerate(out) if l.strip().startswith('|')), default=len(out) - 1)
    return '\n'.join(out[:last + 1] + new + out[last + 1:]) + '\n'


def input_problems(spec, d):
    """你或素材提供的檔案還沒放好、來源和授權沒寫"""
    s, manual = steps_of(spec) or {}, spec.get('source') == 'manual'
    bad, need = [], []
    if not manual and s.get('texture') in ('manual', 'asset'):
        pics = [p.name for p in used_inputs(spec, d) if p.suffix.lower() in IMAGE_EXTS]
        if not pics:
            bad.append(T('「貼圖」選了「{who}」：請先把圖片（{image_exts}）放進 inputs/', who=WHO[s['texture']], image_exts=T('、').join(IMAGE_EXTS)))
        need += pics if s['texture'] == 'asset' else []
    if given_high(spec):
        if not (Path(d) / 'inputs' / HIGH_FILE).is_file():
            bad.append(T('「高模」選了「{who}」：請先把高模存成 inputs/{high_file}', who=WHO[s['high']], high_file=HIGH_FILE))
        need += [HIGH_FILE] if s['high'] == 'asset' else []
    rows = asset_rows(d)
    if manual and 'asset' in s.values() and not rows:
        bad.append(T('用了現成素材，請在 inputs/{sources_md} 列出每個素材的來源、作者和授權', sources_md=SOURCES_MD))
    for n in dict.fromkeys(need + (list(rows) if 'asset' in s.values() else [])):
        miss = [t for k, t in (('source', T('來源')), ('author', T('作者')), ('license', T('授權'))) if not rows.get(n, {}).get(k)]
        if miss:
            bad.append(T('素材 {n} 沒有寫{miss}：請填在 inputs/{sources_md}', n=n, miss=T('、').join(miss), sources_md=SOURCES_MD))
    return bad


# ---------- 模型放進遊戲 ----------
# Godot 預設會把 .glb 裡的圖片拆成另外的檔案放在旁邊；3 是留在模型裡。Godot 匯入時會補上其他欄位
IMAGES_INSIDE = 'gltf/embedded_image_handling=3'
GLB_IMPORT = f'[remap]\n\nimporter="scene"\nimporter_version=1\ntype="PackedScene"\n\n[params]\n\n{IMAGES_INSIDE}\n'


# ---------- 對照 .glb 的內容 ----------
def animations(spec):
    """要有哪些動作 {名稱: {loop, seconds}}：寫在接合規格裡，遊戲程式也照它"""
    return (spec.get('contract') or {}).get('animations') or {} if 'anim' in (steps_of(spec) or {}) else {}


def motion_limits(spec, clip, size):
    """這個動作的容許值（公尺）。size：模型最長的一邊"""
    m = (spec.get('checks') or {}).get('motion') or {}
    own = {**m, **((m.get('clips') or {}).get(clip) or {})}
    return {k: own.get(k, ratio * size) for k, (ratio, _) in MOTION_LIMITS.items()}


def animation_problems(spec):
    """接合規格的 animations 和 checks.motion 寫錯的地方"""
    s, c = steps_of(spec), spec.get('contract')
    a = c.get('animations') if isinstance(c, dict) else None
    if s is None:
        return []
    if 'anim' not in s:
        return [T('contract.animations 有寫動作，但沒有勾「做動畫」')] if a else []
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    if not isinstance(a, dict) or not a:
        return [T('勾了「做動畫」就要在 contract.animations 寫有哪些動作，例如 {"walk": {"loop": true, "seconds": [0.8, 1.2]}}')]
    bad = []
    for n, v in a.items():
        if not CLIP_RE.match(n):
            bad.append(T('contract.animations 的動作名稱「{n}」只能用英文字母、數字、底線，開頭要是字母', n=n))
        elif re.match('loop|cycle', n, re.I) or re.search('(loop|cycle)$', n, re.I):
            bad.append(T('contract.animations.{n}：名稱開頭或結尾不能是 loop、cycle（Godot 會自動當成循環），要不要循環寫在 loop', n=n))
        t = v.get('seconds') if isinstance(v, dict) else None
        if not isinstance(v, dict) or not isinstance(v.get('loop'), bool) or not (isinstance(t, list) and len(t) == 2 and all(map(num, t)) and 0 < t[0] <= t[1] <= 60):
            bad.append(T('contract.animations.{n} 要寫成 {{"loop": true 或 false, "seconds": [最短, 最長]}}，秒數在 0 到 60 之間', n=n))
    m = (spec.get('checks') or {}).get('motion', {})
    if not isinstance(m, dict) or not isinstance(m.get('clips', {}), dict):
        return bad + [T('checks.motion 要是物件，例如 {"below_ground": 0.05, "clips": {"dive": {"below_ground": 2}}}')]
    for where, d in (('checks.motion', m), *((f'checks.motion.clips.{n}', d) for n, d in m.get('clips', {}).items())):
        bad += [T('{where}.{k} 要是不小於 0 的數字（公尺）', where=where, k=k) for k in MOTION_LIMITS if isinstance(d, dict) and k in d and not (num(d[k]) and d[k] >= 0)]
        bad += [T('{where} 沒有「{k}」，可以用的是 {motion_limits}', where=where, k=k, motion_limits=T('、').join(MOTION_LIMITS)) for k in d if k not in MOTION_LIMITS and k != 'clips'] if isinstance(d, dict) else [T('{where} 要是物件', where=where)]
    return bad + [T('checks.motion.clips.{n}：contract.animations 沒有這個動作', n=n) for n in m.get('clips', {}) if n not in a]


def unselected(steps, facts):
    """沒勾的步驟卻出現在模型裡的東西。facts：glb.facts() 量到的內容"""
    if steps is None:
        return []
    bad = []
    if facts['images'] and not {'bake', 'texture'} & set(steps):
        bad.append(T('沒有勾「烘焙」或「貼圖」，模型裡卻有 {count} 張圖片（{images}）', count=len(facts['images']), images=T('、').join((i['name'] for i in facts['images']))))
    if facts['bones'] and 'rig' not in steps:
        bad.append(T('沒有勾「綁骨架」，模型裡卻有 {bones} 根骨頭', bones=facts['bones']))
    if facts['clips'] and 'anim' not in steps:
        bad.append(T('沒有勾「做動畫」，模型裡卻有 {count} 個動作（{clips}）', count=len(facts['clips']), clips=T('、').join(facts['clips'])))
    return bad


def missing(steps, facts):
    """勾了卻沒做的步驟"""
    bad = []
    if 'bake' in steps and not facts['images']:
        bad.append(T('勾了「烘焙」，模型裡卻沒有任何圖片'))
    if 'texture' in steps and not facts['colored']:
        bad.append(T('勾了「貼圖」，卻沒有任何材質用圖片當顏色'))
    if {'high', 'bake'} <= set(steps) and not facts['bumpy']:
        bad.append(T('勾了「高模」和「烘焙」，卻沒有把高模的凹凸烤成圖片、接到材質的 Normal'))
    if 'rig' in steps and not facts['bones']:
        bad.append(T('勾了「綁骨架」，模型裡卻沒有骨頭'))
    return bad


def unbaked(marks, name, points):
    """貼到模型上的位置有多少沒烤到（0~1）。marks：Blender 烘焙時記下的 bake.json；這張圖不是直接烤出來的，回傳 0，只看圖片內容"""
    m = marks.get(name) or next((v for k, v in marks.items() if Path(k).stem == name), None)
    if not m or not points:
        return 0
    w, h, bits = m['width'], m['height'], base64.b64decode(m['empty'])
    at = [(h - 1 - min(int(v * h), h - 1)) * w + min(int(u * w), w - 1) for u, v in points]      # 記錄是由下往上排，模型的 UV 是由上往下
    return sum(bits[k >> 3] >> (7 - (k & 7)) & 1 for k in at) / len(at)


def check_images(steps, lim, facts, pics):
    """圖片的大小和內容。pics：檢視器量到的 {圖片編號: {spread, missing}}。回傳 (沒過的, 通過的)"""
    bad, good = [], []
    for n, i in enumerate(facts['images']):
        put = lambda ok, msg: (good if ok else bad).append(T('圖片 {name}：{msg}', name=i['name'], msg=msg))
        put(0 < max(i['width'], i['height']) <= lim['max_texture'], T('{width}×{height}（上限 {max_texture}）', width=i['width'], height=i['height'], max_texture=lim['max_texture']))
        m = pics.get(str(n))
        if not m:
            bad.append(T('圖片 {name}：沒有貼到模型的任何地方', name=i['name'])); continue
        put(m['spread'] >= 0.02, T('一片空白，貼到模型上的部分只有一種顏色') if m['spread'] < 0.02 else T('有內容，不是空白的'))
        if 'bake' in steps and not i.get('given'):
            empty = max(m['missing'], i.get('unbaked', 0))         # 圖片裡全黑或透明的，和烘焙時量到的，取多的那個
            put(empty <= lim['max_bake_missing'], T('沒有烤到的地方佔 {empty:.1%}（上限 {max_bake_missing:.1%}）', empty=empty, max_bake_missing=lim['max_bake_missing']))
    return bad, good


def check_uv(lim, r):
    """UV 展得好不好。r：glb.uv_report() 量到的內容"""
    bad, good = [], []
    put = lambda ok, msg: (good if ok else bad).append(T('展 UV：') + msg)
    put(not r['no_uv'], T('這些網格沒有 UV：{no_uv}', no_uv=T('、').join(r['no_uv'])) if r['no_uv'] else T('每個網格都有 UV'))
    put(r['flat'] <= 0.001, T('沒有攤開的面佔 {flat:.1%}（必須是 0）', flat=r['flat']))
    if not lim['uv_tiling']:
        put(r['outside'] <= 0.001, T('超出圖片範圍的面佔 {outside:.1%}（必須是 0；花紋刻意重複貼的話，由人在 checks.uv_tiling 設成 true）', outside=r['outside']))
        put(r['overlap'] <= lim['max_uv_overlap'], T('重疊 {overlap:.1%}（上限 {max_uv_overlap:.0%}）', overlap=r['overlap'], max_uv_overlap=lim['max_uv_overlap']))
    put(r['stretch'] <= lim['max_uv_stretch'], T('拉長變形超過 3 倍的面佔 {stretch:.1%}（上限 {max_uv_stretch:.0%}）', stretch=r['stretch'], max_uv_stretch=lim['max_uv_stretch']))
    return bad, good


def high_fits(spec, objects):
    """高模的大小、位置對不對得上接合規格。不合的話低模怎麼做都不會過，所以開工前就說。objects：check_high.py 列出的（Blender 座標）"""
    if not objects:
        return [T('inputs/{high_file} 裡沒有網格', high_file=HIGH_FILE)]
    lo, hi = [min(o['min'][i] for o in objects) for i in range(3)], [max(o['max'][i] for o in objects) for i in range(3)]
    lo, hi = [lo[0], lo[2], -hi[1]], [hi[0], hi[2], -lo[1]]                  # 換成 Godot 座標
    c = spec['contract']
    slack = c.get('tolerance', 0.05) + limits(spec)['max_high_distance'] * max(b - a for a, b in zip(c['bbox_min'], c['bbox_max']))
    if all(abs(a - b) <= slack for a, b in zip(lo + hi, c['bbox_min'] + c['bbox_max'])):
        return []
    show = lambda v: '[' + ', '.join(f'{x:.2f}' for x in v) + ']'
    return [T('高模的大小或位置跟接合規格對不上：高模是 {lo} 到 {hi}，規格是 {bbox_min} 到 {bbox_max}（Godot 座標）。請在 Blender 調整高模，或改規格', lo=show(lo), hi=show(hi), bbox_min=show(c['bbox_min']), bbox_max=show(c['bbox_max']))]


def check_high(spec, r):
    """低模像不像高模、凹凸有沒有烤好。r：check_high.py 在乾淨的 Blender 裡量到的"""
    if not r['objects']:
        return [T('勾了「高模」，卻沒有名稱是 High- 開頭的高模')], []
    lim, bad, good = limits(spec), [], []
    put = lambda ok, msg: (good if ok else bad).append(T('高模：') + msg)
    ok = r['triangles'] >= HIGH_TIMES * r['low_triangles']
    put(ok, T('高模 {triangles} 個三角形，匯出的低模 {low_triangles} 個（高模至少要是低模的 {high_times} 倍）', triangles=r['triangles'], low_triangles=r['low_triangles'], high_times=HIGH_TIMES) + ('' if ok else T('，可能把高模也匯出了')))
    for k, what in (('low', T('低模的表面離高模')), ('high', T('高模的表面離低模'))):
        v = r['distance'][k]['p95'] / r['size']
        out = r['distance'][k].get('hidden') or 0
        put(v <= lim['max_high_distance'], T('{what}：外面看得到的面，95% 的地方在 {v:.1%} 以內（佔最長邊的比例，上限 {max_high_distance:.1%}', what=what, v=v, max_high_distance=lim['max_high_distance']) + (T('；另外 {out:.0%} 是外面看不到的，不算', out=out) if out >= .005 else '') + '）' + ('' if v <= lim['max_high_distance'] else T('，低模走樣了')))
    b = r['bake']
    if 'bake' in steps_of(spec) and b:                           # 沒有凹凸圖片由 missing() 說明
        put(b['missing'] <= lim['max_high_missing'], T('該有凹凸的地方，{missing:.1%} 烤出來是平的（上限 {max_high_missing:.0%}）', missing=b['missing'], max_high_missing=lim['max_high_missing']) + ('' if b['missing'] <= lim['max_high_missing'] else T('，烘焙漏了，cage_extrusion 可能太小')))
        put(b['wrong'] <= lim['max_high_missing'], T('烤到背面的佔 {wrong:.1%}（上限 {max_high_missing:.0%}）', wrong=b['wrong'], max_high_missing=lim['max_high_missing']))
    return bad, good


def check_clips(spec, facts):
    """動作的名稱、長度、要不要循環跟接合規格一致，不多也不少"""
    want, bad, good = animations(spec), [], []
    have = {n.removesuffix('-loop'): (sec, n.endswith('-loop')) for n, sec in facts['clips'].items()}
    miss, extra = [n for n in want if n not in have], [n for n in have if n not in want]
    if miss:
        bad.append(T('少了這些動作：{miss}（有的是：{have}）', miss=T('、').join(miss), have=T('、').join(have) or T('沒有任何動作')))
    if extra:
        bad.append(T('多了規格沒有的動作：{extra}', extra=T('、').join(extra)))
    for n in want:
        if n in have:
            (sec, loop), (lo, hi) = have[n], want[n]['seconds']
            (good if lo - 0.02 <= sec <= hi + 0.02 and loop == want[n]['loop'] else bad).append(
                T('動作 {n}：{sec:.2f} 秒{x}（要求 {lo} ~ {hi} 秒{x2}）', n=n, sec=sec, x=T('、循環') if loop else '', lo=lo, hi=hi, x2=T('、循環') if want[n]['loop'] else T('、不循環')))
    return bad, good


def check_motion(spec, size, clips, ground):
    """逐格量到的動作。clips：檢視器量的 {動作: {low, low_at, gap, jump, jump_at, outside, moved, stretch}}；size：模型最長的一邊；ground：地板或模型最低點"""
    bad, good = [], []
    for n, m in clips.items():
        lim = motion_limits(spec, n, size)
        put = lambda ok, msg: (good if ok else bad).append(T('動作 {n}：{msg}', n=n, msg=msg))
        put(m['moved'] >= 0.002 * size, T('動的幅度最大 {moved:.3f} 公尺', moved=m['moved']) + (T('，幾乎沒有在動') if m['moved'] < 0.002 * size else ''))
        put(ground - m['low'] <= lim['below_ground'], T('最低點 {low:.3f}，在第 {low_at:.2f} 秒（最多可以低於 {ground:g} 公尺的地板 {below_ground:.3f} 公尺）', low=m['low'], low_at=m['low_at'], ground=ground, below_ground=lim['below_ground']))
        if animations(spec).get(n, {}).get('loop'):
            put(m['gap'] <= max(lim['loop_gap'], m['jump'] if m['jump'] <= lim['jump'] else 0), T('循環的頭尾差 {gap:.3f} 公尺（上限 {loop_gap:.3f}，或平常一格的移動量）', gap=m['gap'], loop_gap=lim['loop_gap']))
        put(m['jump'] <= lim['jump'], T('相鄰兩格最多移動 {jump:.3f} 公尺，在第 {jump_at:.2f} 秒（上限 {jump2:.3f}）', jump=m['jump'], jump_at=m['jump_at'], jump2=lim['jump']))
        put(m['stretch'] <= lim['stretch'], T('表面最多被拉長 {stretch:.3f} 公尺（上限 {stretch2:.3f}）', stretch=m['stretch'], stretch2=lim['stretch']) + (T('，可能有點的權重刷到別的骨頭') if m['stretch'] > lim['stretch'] else ''))
        put(m['outside'] <= lim['outside'], T('最遠超出靜止時的範圍 {outside:.3f} 公尺（上限 {outside2:.3f}）', outside=m['outside'], outside2=lim['outside']))
    return bad, good


def check_joints(spec, size, joints, ties=()):
    """每根骨頭彎 60 度，表面有沒有被扯開。joints：{骨頭: 邊拉長了幾公尺}；ties：[[沒有接好的骨頭, 動作裡一直跟著的骨頭], …]，檢查時一起動"""
    lim, bad, good = motion_limits(spec, '', size)['stretch'], [], []
    good += [T('關節 {a} 沒有接在 {b} 底下，但每個動作裡都跟著它走：彎 {b} 時讓它一起動', a=a, b=b) for a, b in ties]
    for n, v in joints.items():
        (good if v <= lim else bad).append(T('關節 {n} 彎 60 度：表面最多被拉長 {v:.3f} 公尺（上限 {lim:.3f}）', n=n, v=v, lim=lim) + (T('，可能有點的權重刷到別的骨頭') if v > lim else ''))
    return bad, good


def check_same_shape(r):
    """做動作前後，外形一點都不能變。r：{moved: 位置不同的點數, most: 最多差幾公尺, look: [外觀不同的網格]}"""
    if r['moved']:
        return [T('做動作之後外形變了：有 {moved} 個點的位置跟通過的外形不同，最多差 {most:.3f} 公尺。靜止時的姿勢、位置要跟外形一樣', moved=r['moved'], most=r['most'])], []
    if r['look']:
        return [T('做動作之後外觀變了（材質、UV 或圖片）：{look}', look=T('、').join(r['look']))], []
    return [], [T('靜止時的外形、材質跟通過的外形完全相同')]
