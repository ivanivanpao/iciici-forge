"""把外面的模型檔（.glb、.gltf、.fbx、.obj、.blend）轉成工具用的 .blend（指令 import 用）。不用 AI。

  python gates/import_model.py --file <模型檔> --out <資料夾> --options <JSON 檔>

產生 <out>/model.blend 和 <out>/model.json（量到的大小、面數、貼圖、骨架、動作）；做不到的原因寫在 <out>/errors.json。
原始檔只讀不改。真正的轉換在 gates/blender/import_model.py。
"""
import argparse, json, re, shutil
from pathlib import Path
from urllib.parse import unquote
from language import T
from model_gate import run_blender

EXTS = ('.glb', '.gltf', '.fbx', '.obj', '.blend')                                     # 可以匯入的模型檔
SIDE_EXTS = ('.bin', '.mtl', '.png', '.jpg', '.jpeg', '.webp', '.tga', '.bmp', '.tif', '.tiff')      # 跟模型檔放在一起的檔案：貼圖、材質


def collect_gltf(src, work):
    """.gltf 把形狀和貼圖放在別的檔案，路徑寫在裡面。照它寫的位置在 work 排好，回傳 (排好的 .gltf, 錯誤清單)。
    只收 .gltf 所在資料夾裡面的檔案；從網頁選的檔案沒有子資料夾，找不到時改用檔名找"""
    try:
        d = json.loads(src.read_text('utf-8-sig'))
        uris = [x['uri'] for k in ('buffers', 'images') for x in d.get(k) or [] if x.get('uri') and not x['uri'].startswith('data:')]
    except (ValueError, AttributeError, TypeError, KeyError):
        return None, [T('{name} 不是正確的 .gltf', name=src.name)]
    miss, base = [], src.parent.resolve()
    for uri in dict.fromkeys(uris):
        rel = Path(unquote(uri).replace('\\', '/'))
        if rel.is_absolute() or rel.drive or '..' in rel.parts or ':' in str(rel):
            return None, [T('{name} 要讀資料夾外面的檔案（{uri}），沒有匯入', name=src.name, uri=uri)]
        f = next((p for p in (base / rel, base / rel.name) if p.is_file()), None)
        if not f:
            miss.append(rel.name); continue
        to = work / rel
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, to)
    if miss:
        return None, [T('{name} 還需要這些檔案，請跟它一起選（或放在同一個資料夾）：{miss}', name=src.name, miss=T('、').join(miss))]
    shutil.copyfile(src, work / 'model.gltf')
    return work / 'model.gltf', []


def missing_mtl(src):
    """.obj 的顏色和貼圖寫在 .mtl。回傳找不到的 .mtl 檔名"""
    names = []
    with src.open(encoding='utf-8', errors='replace') as f:
        for line in f:
            m = re.match(r'\s*mtllib\s+(.+?)\s*$', line)
            if m:
                names.append(Path(m[1].replace('\\', '/')).name)
    return [n for n in dict.fromkeys(names) if not (src.parent / n).is_file()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--file', required=True); ap.add_argument('--out', required=True); ap.add_argument('--options', required=True)
    a = ap.parse_args()
    src, out = Path(a.file).resolve(), Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    errors, notes = [], []
    if src.suffix.lower() == '.gltf':
        work = out / 'gltf'; work.mkdir(exist_ok=True)
        src, errors = collect_gltf(src, work)
    elif src.suffix.lower() == '.obj':
        notes = [T('沒有找到 {n}，顏色和貼圖不會進來。要的話跟 .obj 一起選，再匯入一次', n=n) for n in missing_mtl(src)]
    if not errors:
        errors = run_blender('import_model.py', [src, out / 'model.blend', out / 'model.json', Path(a.options).resolve()], out / 'import.log', 'IMPORT', T('匯入'))
        errors = [e.partition('IMPORT_FAIL ')[2] for e in errors if 'IMPORT_FAIL ' in e] or errors          # 說得出原因的，只留那一句
    if not errors:
        r = json.loads((out / 'model.json').read_text('utf-8'))
        r['notes'] = notes + r['notes']
        (out / 'model.json').write_text(json.dumps(r, ensure_ascii=False), 'utf-8')
    (out / 'errors.json').write_text(json.dumps(errors, ensure_ascii=False), 'utf-8')
    return 1 if errors else 0


if __name__ == '__main__':
    raise SystemExit(main())
