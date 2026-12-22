"""參考實作：接合規格與已發布模型怎麼送進遊戲（之後併進 orchestrator.py）。

contracts：models/*/spec.json 的 contract → game/assets/models/contracts.json（關卡 1B 前執行）
models   ：_released/<名稱>/model.glb → game/assets/models/<名稱>/model.glb（關卡 2 前執行）
verify   ：遊戲裡的 .glb 指紋要跟 release.json 一樣
"""
import hashlib, json, shutil
from pathlib import Path


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sync_contracts(models_dir, game, names):
    data = {n: json.loads((Path(models_dir) / n / 'spec.json').read_text('utf-8'))['contract'] for n in sorted(names)}
    dst = Path(game) / 'assets' / 'models' / 'contracts.json'
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf-8')


def sync_models(released, game, names):
    for n in names:
        dst = Path(game) / 'assets' / 'models' / n
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(released) / n / 'model.glb', dst / 'model.glb')


def verify_models(released, game, names):
    bad = []
    for n in names:
        rel, f = Path(released) / n / 'release.json', Path(game) / 'assets' / 'models' / n / 'model.glb'
        if not rel.exists():
            bad.append(f'模型 {n} 尚未發布')
        elif not f.exists() or sha256(f) != json.loads(rel.read_text('utf-8'))['sha256']:
            bad.append(f'模型 {n} 跟發布的版本不一樣')
    return bad
