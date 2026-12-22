#!/usr/bin/env python3
"""關卡 1A（模型檢查）：Blender 匯出 .glb → 放進乾淨的 Godot 檢視器量尺寸、截圖 → 對照 spec.json。

  python model_gate.py --source models/tower/build_model.py --spec models/tower/spec.json --out <輸出資料夾>

輸出 <out>/model.glb、截圖、gate-result.json（欄位跟原本的 model_gate.py 一樣，協調器不用改讀法）。
"""
import argparse, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from godot_common import run_godot

HERE = Path(__file__).resolve().parent


def blender_cmd():
    """BLENDER 指向 blender 執行檔。BLENDER_PY 指向裝了 bpy 模組的 python（沒有完整 Blender 的測試環境用）"""
    if os.environ.get('BLENDER_PY'):
        return [os.environ['BLENDER_PY'], str(HERE / 'blender' / 'export_model.py'), '--']
    exe = os.environ.get('BLENDER') or shutil.which('blender')
    if not exe:
        raise SystemExit('找不到 Blender：請設定環境變數 BLENDER')
    return [exe, '--background', '--factory-startup', '--python-exit-code', '1', '--python', str(HERE / 'blender' / 'export_model.py'), '--']


def check_spec(st, spec):
    checks, c = spec.get('checks', {}), spec['contract']
    bad, good = [], []
    put = lambda ok, msg: (good if ok else bad).append(msg)
    tol = c.get('tolerance', 0.05)                               # 程式是照接合規格寫的，模型一定要對得上
    for key in ('bbox_min', 'bbox_max'):
        for ax, v, want in zip('xyz', st[key], c[key]):
            put(abs(v - want) <= tol, f'接合規格 {key}.{ax} = {v}（要求 {want} ± {tol}）')
    if c.get('collision'):
        put(st['collision_shapes'] > 0, f"碰撞形狀數 {st['collision_shapes']}（接合規格要求有碰撞）")
    for key, label in (('size', '尺寸'), ('bbox_min', '包圍盒最小角'), ('bbox_max', '包圍盒最大角')):
        for ax, v, r in zip('xyz', st[key], checks.get(key) or []):
            if r is not None:
                put(r[0] <= v <= r[1], f'{label}.{ax} = {v}（要求 {r[0]} ~ {r[1]}）')
    for key, stat, label in (('max_triangles', 'triangles', '三角形數'), ('max_materials', 'materials', '材質數'), ('max_meshes', 'meshes', '網格數')):
        if key in checks:
            put(st[stat] <= checks[key], f'{label} {st[stat]}（上限 {checks[key]}）')
    put(st['nan_meshes'] == 0, f"含無效頂點的網格數 {st['nan_meshes']}（必須是 0）")
    return bad, good


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--source', required=True); ap.add_argument('--spec', required=True); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    (out / 'gate-result.json').unlink(missing_ok=True); (out / 'model.glb').unlink(missing_ok=True)   # 不能讀到上一次的結果
    spec = json.loads(Path(a.spec).read_text('utf-8'))
    res = {'ok': False, 'errors': [], 'failed_checks': [], 'passed_checks': [], 'stats': None, 'shots': [], 'violations': []}

    r = subprocess.run(blender_cmd() + [str(Path(a.source).resolve()), str(out / 'model.glb')], capture_output=True, timeout=600)
    log = (r.stdout + r.stderr).decode('utf-8', 'replace')
    (out / 'blender.log').write_text(log, 'utf-8')
    if r.returncode or 'MODEL_OK' not in log or not (out / 'model.glb').exists():
        lines = [l for l in log.splitlines() if l.startswith('MODEL_FAIL') or 'Error' in l]
        res['errors'] += ['Blender 匯出失敗：' + l[:400] for l in lines] or ['Blender 匯出失敗，看 blender.log']
    else:
        lab = Path(tempfile.mkdtemp(prefix='flow-lab-'))            # 每次用全新的副本，不會殘留上一個模型的匯入快取
        try:
            shutil.copytree(HERE / 'godot_lab', lab, dirs_exist_ok=True, ignore=shutil.ignore_patterns('.godot', 'incoming'))
            (lab / 'incoming').mkdir()
            shutil.copy(out / 'model.glb', lab / 'incoming' / 'model.glb')
            imp = run_godot(lab, ['--import'], out / 'import.log')
            res['errors'] += imp['errors']
            if imp['ok']:
                g = run_godot(lab, ['--resolution', '900x700', '--', f'--spec={Path(a.spec).resolve()}', f'--out={out}'], out / 'lab.log', r'LAB_OK', window=True)
                res['errors'] += g['errors']
                if g['ok']:
                    d = json.loads((out / 'lab.json').read_text('utf-8'))
                    res['stats'], res['shots'] = d['stats'], d['shots']
                    res['failed_checks'], res['passed_checks'] = check_spec(d['stats'], spec)
        finally:
            shutil.rmtree(lab, ignore_errors=True)
    res['ok'] = not res['errors'] and not res['failed_checks'] and res['stats'] is not None
    (out / 'gate-result.json').write_text(json.dumps(res, ensure_ascii=False, indent=2), 'utf-8')
    print(json.dumps({k: res[k] for k in ('ok', 'errors', 'failed_checks', 'stats')}, ensure_ascii=False))
    return 0 if res['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
