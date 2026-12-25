"""在 Blender 裡執行：照設定用 MPFB（MakeHuman 的 Blender 外掛）產生一個穿好衣服、有貼圖和骨架的人，存成高模。AI 不會用到這支。

  blender --background --factory-startup --python-exit-code 1 --python person.py -- <結果.json> [<person.json> <輸出.blend>]

只給結果.json：列出這台電腦有哪些頭髮、衣服、皮膚、眼睛顏色可以選。
MPFB 是另外安裝的外掛（GPL-3），這支只呼叫它，沒有把它的程式放進來。安裝方法在 docs/characters.md。
結果最後一行印 PERSON_OK 或 PERSON_FAIL。
"""
import importlib, json, re, sys, traceback
from pathlib import Path
import bpy
import addon_utils
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language import T

args = sys.argv[sys.argv.index('--') + 1:]
# 設定裡的名稱 → (MPFB 的資料夾, 副檔名)
PARTS = {'hair': ('hair', 'mhclo'), 'clothes': ('clothes', 'mhclo'), 'skin': ('skins', 'mhmat'), 'eyebrows': ('eyebrows', 'mhclo'), 'eyelashes': ('eyelashes', 'mhclo'), 'eye_color': ('eyes', 'mhmat')}
INSTALL = T('安裝方法在 docs/characters.md')


def mpfb():
    name = next((m.__name__ for m in addon_utils.modules() if re.fullmatch(r'bl_ext\.\w+\.mpfb', m.__name__)), None)
    if not name:
        raise ValueError(T('這個 Blender 沒有安裝 MPFB 外掛。{install}', install=INSTALL))
    bpy.ops.preferences.addon_enable(module=name)
    return [getattr(importlib.import_module(f'{name}.services.{c.lower()}'), c) for c in ('AssetService', 'HumanService', 'LocationService')]


def licences(folder):
    """素材包附的說明 {素材名稱: (作者, 授權)}"""
    out = {}
    for f in sorted(Path(folder).glob('*.json')) if Path(folder).is_dir() else ():
        for k, v in json.loads(f.read_text('utf-8')).items():
            if isinstance(v, dict):
                out[k.lower().replace(' ', '_')] = (str(v.get('author') or '').strip(), str(v.get('license') or '').strip())
    return out


def licence_of(path, packs):
    """(作者, 授權)。先看素材包的說明，沒有就看素材檔案開頭的註解；都沒寫就是空的"""
    for n in (path.stem, path.parent.name):
        if packs.get(n.lower().replace(' ', '_'), ('', ''))[1]:
            return packs[n.lower().replace(' ', '_')]
    head = '\n'.join(l for l in path.read_text('utf-8', 'replace').splitlines()[:60] if l.lstrip().startswith('#'))
    kind = next((n for n, r in (('CC0', r'CC-?0'), ('AGPL-3', r'AGPL|Affero'), ('CC-BY-SA', r'CC[- ]BY[- ]SA'), ('CC-BY', r'CC[- ]BY')) if re.search(r, head, re.I)), '')
    who = re.search(r'(?im)^#\s*author[: ]+(.+)$', head)
    return (who[1].strip() if who else ''), kind


def library(assets, places):
    """這台電腦有的素材 {hair: {名稱: {path, fragment, author, license}}}"""
    packs, out = licences(places.get_user_data('packs')), {}
    for part, (folder, ext) in PARTS.items():
        out[part] = {}
        for a in assets.get_asset_list(folder, ext).values():
            p = Path(a['full_path'])
            who, kind = licence_of(p, packs)
            out[part][p.stem] = {'path': str(p), 'fragment': a['fragment'], 'author': who, 'license': kind}
    if not any(out[k] for k in ('hair', 'clothes', 'skin')):
        raise ValueError(T('MPFB 裝好了，但是還沒有素材包（頭髮、衣服、皮膚）。{install}', install=INSTALL))
    return out


def pick(have, part, name):
    if name not in have[part]:
        raise ValueError(T('person.json 的 {part}：沒有「{name}」。可以寫：{have}', part=part, name=name, have=T('、').join(sorted(have[part])) or T('（素材包裡沒有這一類）')))
    return have[part][name]


def recipe(R, have, humans, tall):
    info = humans._create_default_human_info_dict()
    age = R['age']
    info['phenotype'].update(gender={'female': 0.0, 'male': 1.0}[R['gender']], muscle=R['muscle'], weight=R['weight'], height=tall,
                             age=(age - 1) / 48 if age < 25 else 0.5 + (age - 25) / 130,            # MakeHuman 的刻度：0 是 1 歲、0.5 是 25 歲、1 是 90 歲
                             race={k: R['race'].get(k, 0) / sum(R['race'].values()) for k in ('asian', 'caucasian', 'african')})
    info.update(name='Person', rig='game_engine', eyes='low-poly/low-poly.mhclo', skin_mhmat=pick(have, 'skin', R['skin'])['fragment'], skin_material_type='MAKESKIN',
                clothes=[pick(have, 'clothes', c)['fragment'] for c in R['clothes']],
                **{k: pick(have, k, R[k])['fragment'] if R[k] else '' for k in ('hair', 'eyebrows', 'eyelashes')})
    return info


def box(objects):
    graph = bpy.context.evaluated_depsgraph_get()
    p = [o.matrix_world @ v.co for o in objects for v in o.evaluated_get(graph).data.vertices]
    return [[f(v[i] for v in p) for i in range(3)] for f in (min, max)]


def grow(R, have, humans):
    """產生人物，回傳身高（鞋底到頭頂，不含頭髮）。MPFB 的身高是 0 到 1 的刻度，不是公尺，所以量了再調，到差 1 公分以內"""
    low, high, tall = 0.0, 1.0, 0.5
    for _ in range(8):
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        body = humans.deserialize_from_dict(recipe(R, have, humans, tall), humans.get_default_deserialization_settings())
        bpy.context.view_layer.update()
        floor = box([o for o in bpy.data.objects if o.type == 'MESH'])[0][2]          # 鞋底。穿鞋時身體沒有腳（藏在鞋子裡的部分會拿掉）
        got = box([body])[1][2] - floor
        if abs(got - R['height']) < 0.01:
            break
        low, high = (tall, high) if got < R['height'] else (low, tall)
        tall = (low + high) / 2
    for o in bpy.data.objects:
        if not o.parent:
            o.location.z -= floor                                                     # 鞋底剛好踩在地上
    bpy.context.view_layer.update()
    return got


def eye_color(path):
    """眼睛的材質固定用素材包裡的第一種，把圖片換成選的顏色"""
    m = re.search(r'(?m)^diffuseTexture\s+(.+)$', Path(path).read_text('utf-8', 'replace'))
    new = Path(path).parent / Path(m[1].strip()).name if m else None
    old = [n for o in bpy.data.objects if o.type == 'MESH' for s in o.material_slots if s.material and s.material.node_tree for n in s.material.node_tree.nodes
           if n.type == 'TEX_IMAGE' and n.image and n.image.name.split('.')[0].endswith('_eye')]
    if not (new and new.is_file() and old):
        raise ValueError(T('換不了眼睛的顏色，找不到圖片：{name}', name=Path(path).name))
    for n in old:
        n.image = bpy.data.images.load(str(new), check_existing=True)


def main():
    out = Path(args[0]).resolve()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assets, humans, places = mpfb()
    have = library(assets, places)
    if len(args) == 1:
        out.write_text(json.dumps({k: {n: {'author': a['author'], 'license': a['license']} for n, a in v.items()} for k, v in have.items()}, ensure_ascii=False), 'utf-8')
        return
    R = json.loads(Path(args[1]).read_text('utf-8-sig'))
    height = grow(R, have, humans)
    if R['eye_color']:
        eye_color(pick(have, 'eye_color', R['eye_color'])['path'])
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.file.pack_all()
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    lo, hi = box(meshes)
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(args[2]).resolve()), compress=True)
    used = [('hair', R['hair']), ('skin', R['skin']), ('eyebrows', R['eyebrows']), ('eyelashes', R['eyelashes']), ('eye_color', R['eye_color']), *(('clothes', c) for c in R['clothes'])]
    out.write_text(json.dumps({'height': height, 'min': lo, 'max': hi, 'objects': [o.name for o in meshes],
                               'assets': [{'name': n, 'author': have[k][n]['author'], 'license': have[k][n]['license']} for k, n in used if n]}, ensure_ascii=False), 'utf-8')


try:
    main()
    print('PERSON_OK', flush=True)
except Exception as e:
    if not isinstance(e, ValueError):
        traceback.print_exc()
    print('PERSON_FAIL ' + str(e).replace('\n', ' '), flush=True)
    sys.exit(1)
