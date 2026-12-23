"""模型的可選步驟：spec.json 的 steps 有哪些、可以怎麼搭配。協調器和介面都照這裡的規則，只看規格，不執行任何東西。

  "steps": {"uv": "script", "texture": "asset"}      步驟: 誰做
沒有 steps 的舊規格照舊檢查；{} 代表只做粗模，不能有貼圖、骨架、動作。
"""
from pathlib import Path

STEPS = {'high': '高模', 'retopo': '拓撲', 'uv': '展 UV', 'bake': '烘焙', 'texture': '貼圖', 'rig': '綁骨架', 'anim': '做動畫'}
WHO = {'script': 'AI 寫腳本', 'manual': '你做', 'asset': '現成素材'}
READY = ('uv', 'bake', 'texture')                                   # 已經做好、可以勾的步驟
MOTION = ('rig', 'anim')                     # 第二段「動作」的步驟；其他都屬於第一段「外形」
PRESETS = {'prop': ('道具', ()), 'pattern': ('有花紋', ('uv', 'bake', 'texture')), 'moving': ('會動', ('rig', 'anim')), 'all': ('全部', tuple(STEPS))}
# 檢查的上限，寫在 spec.json 的 checks，沒寫就用這裡的；只有你能改
LIMITS = {'max_texture': 1024, 'max_uv_overlap': 0.05, 'max_uv_stretch': 0.1, 'max_bake_missing': 0.01, 'uv_tiling': False}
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
    """這個步驟可以由誰做。source 是 manual 時全部在你的 source.blend 裡，AI 不會參與"""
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
    bad += [f'steps.{k}：「{STEPS[k]}」這個步驟還沒做好，先不要勾' for k in s if k in STEPS and k not in READY]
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


# ---------- 你或素材提供的檔案：models/<名稱>/inputs/ ----------
def input_files(d):
    """inputs/ 裡的檔案（不含子資料夾）"""
    f = Path(d) / 'inputs'
    return sorted(p for p in f.iterdir() if p.is_file()) if f.is_dir() else []


def used_inputs(spec, d):
    """這個模型用得到的 inputs/ 檔案。通過之後這些檔案改了，要重新過關；用不到就不管"""
    s = steps_of(spec) or {}
    pick = set()
    if spec.get('source') != 'manual':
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


def input_problems(spec, d):
    """你或素材提供的檔案還沒放好、來源和授權沒寫"""
    s, manual = steps_of(spec) or {}, spec.get('source') == 'manual'
    bad, need = [], []
    if not manual and s.get('texture') in ('manual', 'asset'):
        pics = [p.name for p in used_inputs(spec, d) if p.suffix.lower() in IMAGE_EXTS]
        if not pics:
            bad.append(f"「貼圖」由{WHO[s['texture']]}：請先把圖片（{'、'.join(IMAGE_EXTS)}）放進 inputs/")
        need += pics if s['texture'] == 'asset' else []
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
    return bad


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
            put(m['missing'] <= lim['max_bake_missing'], f"沒有烤到的地方佔 {m['missing']:.1%}（上限 {lim['max_bake_missing']:.1%}）")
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
