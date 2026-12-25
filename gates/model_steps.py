"""模型的可選步驟：spec.json 的 steps 有哪些、可以怎麼搭配。協調器和介面都照這裡的規則，只看規格，不執行任何東西。

  "steps": {"uv": "script", "texture": "asset"}      步驟: 誰做
沒有 steps 的舊規格照舊檢查；{} 代表只做粗模，不能有貼圖、骨架、動作。
"""
import base64, json, re
from pathlib import Path

STEPS = {'high': '高模', 'retopo': '拓撲', 'uv': '展 UV', 'bake': '烘焙', 'texture': '貼圖', 'rig': '綁骨架', 'anim': '做動畫'}
WHO = {'script': 'AI 寫腳本', 'manual': '你做', 'asset': '現成素材'}
MOTION = ('rig', 'anim')                     # 第二段「動作」的步驟；其他都屬於第一段「外形」
PRESETS = {'prop': ('道具', ()), 'pattern': ('有花紋', ('uv', 'bake', 'texture')), 'moving': ('會動', ('rig', 'anim')), 'all': ('全部', tuple(STEPS))}
# 檢查的上限，寫在 spec.json 的 checks，沒寫就用這裡的；只有你能改
LIMITS = {'max_bones': 80, 'max_texture': 1024, 'max_uv_overlap': 0.05, 'max_uv_stretch': 0.1, 'max_bake_missing': 0.01, 'uv_tiling': False,
          'max_high_distance': 0.03, 'max_high_missing': 0.05}
HIGH_FILE = 'high.blend'                     # 你或素材提供的高模，放在 inputs/
HIGH_TIMES = 4                               # 高模的面數至少要是低模的幾倍，低於這個就不叫高模
# 動作的容許值，寫在 checks.motion，單位公尺；沒寫就照模型最長的一邊乘上這裡的比例。個別動作寫在 checks.motion.clips.<動作>
MOTION_LIMITS = {'below_ground': (0.035, '低於地板'), 'loop_gap': (0.01, '循環的頭尾差'), 'jump': (0.2, '相鄰兩格的移動'), 'outside': (0.75, '超出靜止時的範圍'),
                 'stretch': (0.07, '一條邊被拉長')}
CLIP_RE = re.compile(r'[A-Za-z][A-Za-z0-9_]*$')
IMAGE_EXTS = ('.png', '.jpg', '.jpeg')       # inputs/ 裡可以放的圖片
SOURCES_MD = 'SOURCES.md'
SOURCES_HEAD = '| 檔案 | 來源（網址或怎麼來的） | 作者 | 授權 |\n|---|---|---|---|\n'
ONLY_SCRIPT = ('retopo', 'uv', 'bake')        # source 是 script 時，這幾步跟著建模腳本一起做，只能由 AI 做
NEEDS = (('bake', ('uv',), '沒有 UV，烤出來的圖片不知道貼在哪裡'), ('texture', ('uv',), '沒有 UV，圖片不知道貼在哪裡'),
         ('retopo', ('high',), '拓撲是把高模重做成低面數'), ('high', ('retopo', 'bake'), '不然高模的細節進不了遊戲'))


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
        return [f'steps 要是物件，例如 {{"uv": "script"}}；只做粗模就寫 {{}}']
    bad = [f"steps 沒有「{k}」這個步驟，可以用的是 {'、'.join(STEPS)}" for k in s if k not in STEPS]
    bad += [f"steps.{k}（{STEPS[k]}）要寫誰做：{'、'.join(WHO)}，收到 {v!r}" for k, v in s.items() if k in STEPS and v not in WHO]
    src = 'manual' if spec.get('source') == 'manual' else 'script'
    for k, v in s.items():
        if k in STEPS and v in WHO and v not in choices(k, src):
            bad.append(f"steps.{k} 不能是 {v}：" + ('source 是 manual 時全部由你在 source.blend 做好，只能寫 manual 或 asset' if src == 'manual' else
                       f'「{STEPS[k]}」跟著建模腳本一起做，只能寫 script。要自己做的話，把 source 改成 manual'))
    if len({s[k] == 'script' for k in MOTION if k in s}) == 2:
        bad.append('「綁骨架」和「做動畫」在同一個檔案裡，要由同一邊做：都寫 script，或都不要寫 script')
    for k, need, why in NEEDS:
        if k in s and not any(n in s for n in need):
            bad.append(f"勾了「{STEPS[k]}」就要勾「{'」或「'.join(STEPS[n] for n in need)}」：{why}")
    if 'retopo' in s and not (spec.get('checks') or {}).get('max_triangles'):
        bad.append('勾了「拓撲」就要在 checks.max_triangles 寫低模最多幾個三角形')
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
            bad.append(f'checks.{k} 要是{" true 或 false" if isinstance(LIMITS[k], bool) else "不小於 0 的數字"}，收到 {v!r}')
    return bad


VIEW_POINTS = {'dir': '從哪個方向看', 'target': '鏡頭看向哪一點', 'up': '畫面上方是哪個方向'}


def view_problems(spec):
    """截圖角度（views）寫錯或還沒填的地方。不先說的話，檢視器會直接出錯，看不出是哪一格"""
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    views, bad = spec.get('views') or [], []
    if not isinstance(views, list) or not all(isinstance(v, dict) and isinstance(v.get('name'), str) and v['name'] for v in views):
        return ['views 要是清單，每一個角度寫成 {"name": "1-iso", "dir": [1, 0.6, 1], "describe": "應該看到什麼"}']
    for v in views:
        for k, what in VIEW_POINTS.items():
            p, where = v.get(k), f"截圖角度「{v['name']}」的 {k}（{what}）"
            if p is None and k != 'dir':
                continue
            hole = next(((i, x) for i, x in enumerate(p) if isinstance(x, str) and '【' in x), None) if isinstance(p, list) else None
            if hole:
                bad.append(f'{where}第 {hole[0] + 1} 格還沒填，現在是範本的「{hole[1]}」。請換成數字，單位公尺' + (eye_hint(spec) if '眼睛' in hole[1] else ''))
            elif not (isinstance(p, list) and len(p) == 3 and all(map(num, p))) or k != 'target' and not any(p):
                bad.append(f"{where}要是 3 個數字 [x, y, z]{'' if k == 'target' else '，不能都是 0'}，收到 {json.dumps(p, ensure_ascii=False)}")
    return bad


def eye_hint(spec):
    """眼睛大約多高：人的眼睛在身高的 93% 左右。只給參考，由你填"""
    top = ((spec.get('contract') or {}).get('bbox_max') or [None] * 3)[1:2]
    return f'。這個模型高 {top[0]:g} 公尺，一般人的話大約填 {top[0] * .93:.2f}' if top and isinstance(top[0], (int, float)) and top[0] > 0 else ''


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


def asset_rows(d):
    """SOURCES.md 表格裡的素材 {檔案: {source, author, license}}。【…】是還沒填的範本文字，當成空的"""
    f = Path(d) / 'inputs' / SOURCES_MD
    out = {}
    for line in f.read_text('utf-8-sig').splitlines() if f.is_file() else ():
        c = [x.strip().strip('`') for x in line.strip().strip('|').split('|')]
        if line.strip().startswith('|') and len(c) == 4 and c[0] not in ('檔案', '') and set(c[0]) - set('-: '):
            out[c[0]] = {k: '' if '【' in v else v for k, v in zip(('source', 'author', 'license'), c[1:])}
    return out


def set_asset_rows(text, rows):
    """把 {檔案: {source, author, license}} 寫進 SOURCES.md 的內容，回傳新的內容。已經有的那一列直接換掉，沒有的接在表格最後，
    值是 None 就拿掉那一列；你在表格以外寫的文字都不動"""
    for n, r in rows.items():
        if any(c in v for v in (n, *(r or {}).values()) for c in '|\r\n【】`'):
            raise ValueError(f'{n}：檔名和來源、作者、授權裡不能有 |、【】、` 或換行')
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
    if new and not any(name(l) == '檔案' for l in out):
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
            bad.append(f"「貼圖」選了「{WHO[s['texture']]}」：請先把圖片（{'、'.join(IMAGE_EXTS)}）放進 inputs/")
        need += pics if s['texture'] == 'asset' else []
    if given_high(spec):
        if not (Path(d) / 'inputs' / HIGH_FILE).is_file():
            bad.append(f"「高模」選了「{WHO[s['high']]}」：請先把高模存成 inputs/{HIGH_FILE}")
        need += [HIGH_FILE] if s['high'] == 'asset' else []
    rows = asset_rows(d)
    if manual and 'asset' in s.values() and not rows:
        bad.append(f'用了現成素材，請在 inputs/{SOURCES_MD} 列出每個素材的來源、作者和授權')
    for n in dict.fromkeys(need + (list(rows) if 'asset' in s.values() else [])):
        miss = [t for k, t in (('source', '來源'), ('author', '作者'), ('license', '授權')) if not rows.get(n, {}).get(k)]
        if miss:
            bad.append(f"素材 {n} 沒有寫{'、'.join(miss)}：請填在 inputs/{SOURCES_MD}")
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
        return ['contract.animations 有寫動作，但沒有勾「做動畫」'] if a else []
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    if not isinstance(a, dict) or not a:
        return ['勾了「做動畫」就要在 contract.animations 寫有哪些動作，例如 {"walk": {"loop": true, "seconds": [0.8, 1.2]}}']
    bad = []
    for n, v in a.items():
        if not CLIP_RE.match(n):
            bad.append(f'contract.animations 的動作名稱「{n}」只能用英文字母、數字、底線，開頭要是字母')
        elif re.match('loop|cycle', n, re.I) or re.search('(loop|cycle)$', n, re.I):
            bad.append(f'contract.animations.{n}：名稱開頭或結尾不能是 loop、cycle（Godot 會自動當成循環），要不要循環寫在 loop')
        t = v.get('seconds') if isinstance(v, dict) else None
        if not isinstance(v, dict) or not isinstance(v.get('loop'), bool) or not (isinstance(t, list) and len(t) == 2 and all(map(num, t)) and 0 < t[0] <= t[1] <= 60):
            bad.append(f'contract.animations.{n} 要寫成 {{"loop": true 或 false, "seconds": [最短, 最長]}}，秒數在 0 到 60 之間')
    m = (spec.get('checks') or {}).get('motion', {})
    if not isinstance(m, dict) or not isinstance(m.get('clips', {}), dict):
        return bad + ['checks.motion 要是物件，例如 {"below_ground": 0.05, "clips": {"dive": {"below_ground": 2}}}']
    for where, d in (('checks.motion', m), *((f'checks.motion.clips.{n}', d) for n, d in m.get('clips', {}).items())):
        bad += [f'{where}.{k} 要是不小於 0 的數字（公尺）' for k in MOTION_LIMITS if isinstance(d, dict) and k in d and not (num(d[k]) and d[k] >= 0)]
        bad += [f"{where} 沒有「{k}」，可以用的是 {'、'.join(MOTION_LIMITS)}" for k in d if k not in MOTION_LIMITS and k != 'clips'] if isinstance(d, dict) else [f'{where} 要是物件']
    return bad + [f'checks.motion.clips.{n}：contract.animations 沒有這個動作' for n in m.get('clips', {}) if n not in a]


def unselected(steps, facts):
    """沒勾的步驟卻出現在模型裡的東西。facts：glb.facts() 量到的內容"""
    if steps is None:
        return []
    bad = []
    if facts['images'] and not {'bake', 'texture'} & set(steps):
        bad.append(f"沒有勾「烘焙」或「貼圖」，模型裡卻有 {len(facts['images'])} 張圖片（{'、'.join(i['name'] for i in facts['images'])}）")
    if facts['bones'] and 'rig' not in steps:
        bad.append(f"沒有勾「綁骨架」，模型裡卻有 {facts['bones']} 根骨頭")
    if facts['clips'] and 'anim' not in steps:
        bad.append(f"沒有勾「做動畫」，模型裡卻有 {len(facts['clips'])} 個動作（{'、'.join(facts['clips'])}）")
    return bad


def missing(steps, facts):
    """勾了卻沒做的步驟"""
    bad = []
    if 'bake' in steps and not facts['images']:
        bad.append('勾了「烘焙」，模型裡卻沒有任何圖片')
    if 'texture' in steps and not facts['colored']:
        bad.append('勾了「貼圖」，卻沒有任何材質用圖片當顏色')
    if {'high', 'bake'} <= set(steps) and not facts['bumpy']:
        bad.append('勾了「高模」和「烘焙」，卻沒有把高模的凹凸烤成圖片、接到材質的 Normal')
    if 'rig' in steps and not facts['bones']:
        bad.append('勾了「綁骨架」，模型裡卻沒有骨頭')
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
        put = lambda ok, msg: (good if ok else bad).append(f"圖片 {i['name']}：{msg}")
        put(0 < max(i['width'], i['height']) <= lim['max_texture'], f"{i['width']}×{i['height']}（上限 {lim['max_texture']}）")
        m = pics.get(str(n))
        if not m:
            bad.append(f"圖片 {i['name']}：沒有貼到模型的任何地方"); continue
        put(m['spread'] >= 0.02, '一片空白，貼到模型上的部分只有一種顏色' if m['spread'] < 0.02 else '有內容，不是空白的')
        if 'bake' in steps and not i.get('given'):
            empty = max(m['missing'], i.get('unbaked', 0))         # 圖片裡全黑或透明的，和烘焙時量到的，取多的那個
            put(empty <= lim['max_bake_missing'], f"沒有烤到的地方佔 {empty:.1%}（上限 {lim['max_bake_missing']:.1%}）")
    return bad, good


def check_uv(lim, r):
    """UV 展得好不好。r：glb.uv_report() 量到的內容"""
    bad, good = [], []
    put = lambda ok, msg: (good if ok else bad).append('展 UV：' + msg)
    put(not r['no_uv'], f"這些網格沒有 UV：{'、'.join(r['no_uv'])}" if r['no_uv'] else '每個網格都有 UV')
    put(r['flat'] <= 0.001, f"沒有攤開的面佔 {r['flat']:.1%}（必須是 0）")
    if not lim['uv_tiling']:
        put(r['outside'] <= 0.001, f"超出圖片範圍的面佔 {r['outside']:.1%}（必須是 0；花紋刻意重複貼的話，由人在 checks.uv_tiling 設成 true）")
        put(r['overlap'] <= lim['max_uv_overlap'], f"重疊 {r['overlap']:.1%}（上限 {lim['max_uv_overlap']:.0%}）")
    put(r['stretch'] <= lim['max_uv_stretch'], f"拉長變形超過 3 倍的面佔 {r['stretch']:.1%}（上限 {lim['max_uv_stretch']:.0%}）")
    return bad, good


def high_fits(spec, objects):
    """高模的大小、位置對不對得上接合規格。不合的話低模怎麼做都不會過，所以開工前就說。objects：check_high.py 列出的（Blender 座標）"""
    if not objects:
        return [f'inputs/{HIGH_FILE} 裡沒有網格']
    lo, hi = [min(o['min'][i] for o in objects) for i in range(3)], [max(o['max'][i] for o in objects) for i in range(3)]
    lo, hi = [lo[0], lo[2], -hi[1]], [hi[0], hi[2], -lo[1]]                  # 換成 Godot 座標
    c = spec['contract']
    slack = c.get('tolerance', 0.05) + limits(spec)['max_high_distance'] * max(b - a for a, b in zip(c['bbox_min'], c['bbox_max']))
    if all(abs(a - b) <= slack for a, b in zip(lo + hi, c['bbox_min'] + c['bbox_max'])):
        return []
    show = lambda v: '[' + ', '.join(f'{x:.2f}' for x in v) + ']'
    return [f"高模的大小或位置跟接合規格對不上：高模是 {show(lo)} 到 {show(hi)}，規格是 {show(c['bbox_min'])} 到 {show(c['bbox_max'])}（Godot 座標）。請在 Blender 調整高模，或改規格"]


def check_high(spec, r):
    """低模像不像高模、凹凸有沒有烤好。r：check_high.py 在乾淨的 Blender 裡量到的"""
    if not r['objects']:
        return ['勾了「高模」，卻沒有名稱是 High- 開頭的高模'], []
    lim, bad, good = limits(spec), [], []
    put = lambda ok, msg: (good if ok else bad).append('高模：' + msg)
    ok = r['triangles'] >= HIGH_TIMES * r['low_triangles']
    put(ok, f"高模 {r['triangles']} 個三角形，匯出的低模 {r['low_triangles']} 個（高模至少要是低模的 {HIGH_TIMES} 倍）" + ('' if ok else '，可能把高模也匯出了'))
    for k, what in (('low', '低模的表面離高模'), ('high', '高模的表面離低模')):
        v = r['distance'][k]['p95'] / r['size']
        out = r['distance'][k].get('hidden') or 0
        put(v <= lim['max_high_distance'], f"{what}：外面看得到的面，95% 的地方在 {v:.1%} 以內（佔最長邊的比例，上限 {lim['max_high_distance']:.1%}" + (f'；另外 {out:.0%} 是外面看不到的，不算' if out >= .005 else '') + '）' + ('' if v <= lim['max_high_distance'] else '，低模走樣了'))
    b = r['bake']
    if 'bake' in steps_of(spec) and b:                           # 沒有凹凸圖片由 missing() 說明
        put(b['missing'] <= lim['max_high_missing'], f"該有凹凸的地方，{b['missing']:.1%} 烤出來是平的（上限 {lim['max_high_missing']:.0%}）" + ('' if b['missing'] <= lim['max_high_missing'] else '，烘焙漏了，cage_extrusion 可能太小'))
        put(b['wrong'] <= lim['max_high_missing'], f"烤到背面的佔 {b['wrong']:.1%}（上限 {lim['max_high_missing']:.0%}）")
    return bad, good


def check_clips(spec, facts):
    """動作的名稱、長度、要不要循環跟接合規格一致，不多也不少"""
    want, bad, good = animations(spec), [], []
    have = {n.removesuffix('-loop'): (sec, n.endswith('-loop')) for n, sec in facts['clips'].items()}
    miss, extra = [n for n in want if n not in have], [n for n in have if n not in want]
    if miss:
        bad.append(f"少了這些動作：{'、'.join(miss)}（有的是：{'、'.join(have) or '沒有任何動作'}）")
    if extra:
        bad.append(f"多了規格沒有的動作：{'、'.join(extra)}")
    for n in want:
        if n in have:
            (sec, loop), (lo, hi) = have[n], want[n]['seconds']
            (good if lo - 0.02 <= sec <= hi + 0.02 and loop == want[n]['loop'] else bad).append(
                f"動作 {n}：{sec:.2f} 秒{'、循環' if loop else ''}（要求 {lo} ~ {hi} 秒{'、循環' if want[n]['loop'] else '、不循環'}）")
    return bad, good


def check_motion(spec, size, clips, ground):
    """逐格量到的動作。clips：檢視器量的 {動作: {low, low_at, gap, jump, jump_at, outside, moved, stretch}}；size：模型最長的一邊；ground：地板或模型最低點"""
    bad, good = [], []
    for n, m in clips.items():
        lim = motion_limits(spec, n, size)
        put = lambda ok, msg: (good if ok else bad).append(f'動作 {n}：{msg}')
        put(m['moved'] >= 0.002 * size, f"動的幅度最大 {m['moved']:.3f} 公尺" + ('，幾乎沒有在動' if m['moved'] < 0.002 * size else ''))
        put(ground - m['low'] <= lim['below_ground'], f"最低點 {m['low']:.3f}，在第 {m['low_at']:.2f} 秒（最多可以低於 {ground:g} 公尺的地板 {lim['below_ground']:.3f} 公尺）")
        if animations(spec).get(n, {}).get('loop'):
            put(m['gap'] <= max(lim['loop_gap'], m['jump'] if m['jump'] <= lim['jump'] else 0), f"循環的頭尾差 {m['gap']:.3f} 公尺（上限 {lim['loop_gap']:.3f}，或平常一格的移動量）")
        put(m['jump'] <= lim['jump'], f"相鄰兩格最多移動 {m['jump']:.3f} 公尺，在第 {m['jump_at']:.2f} 秒（上限 {lim['jump']:.3f}）")
        put(m['stretch'] <= lim['stretch'], f"表面最多被拉長 {m['stretch']:.3f} 公尺（上限 {lim['stretch']:.3f}）" + ('，可能有點的權重刷到別的骨頭' if m['stretch'] > lim['stretch'] else ''))
        put(m['outside'] <= lim['outside'], f"最遠超出靜止時的範圍 {m['outside']:.3f} 公尺（上限 {lim['outside']:.3f}）")
    return bad, good


def check_joints(spec, size, joints, ties=()):
    """每根骨頭彎 60 度，表面有沒有被扯開。joints：{骨頭: 邊拉長了幾公尺}；ties：[[沒有接好的骨頭, 動作裡一直跟著的骨頭], …]，檢查時一起動"""
    lim, bad, good = motion_limits(spec, '', size)['stretch'], [], []
    good += [f'關節 {a} 沒有接在 {b} 底下，但每個動作裡都跟著它走：彎 {b} 時讓它一起動' for a, b in ties]
    for n, v in joints.items():
        (good if v <= lim else bad).append(f"關節 {n} 彎 60 度：表面最多被拉長 {v:.3f} 公尺（上限 {lim:.3f}）" + ('，可能有點的權重刷到別的骨頭' if v > lim else ''))
    return bad, good


def check_same_shape(r):
    """做動作前後，外形一點都不能變。r：{moved: 位置不同的點數, most: 最多差幾公尺, look: [外觀不同的網格]}"""
    if r['moved']:
        return [f"做動作之後外形變了：有 {r['moved']} 個點的位置跟通過的外形不同，最多差 {r['most']:.3f} 公尺。靜止時的姿勢、位置要跟外形一樣"], []
    if r['look']:
        return [f"做動作之後外觀變了（材質、UV 或圖片）：{'、'.join(r['look'])}"], []
    return [], ['靜止時的外形、材質跟通過的外形完全相同']
