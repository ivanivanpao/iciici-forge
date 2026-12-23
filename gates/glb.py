"""直接讀 .glb 檔的內容（不用 Blender、Godot）：有哪些圖片、骨架、動作。量的是最後要發布的那一份，建模腳本影響不到"""
import json, struct
from pathlib import Path


def load(path):
    """回傳 (JSON 內容, 二進位區塊)"""
    b = Path(path).read_bytes()
    if b[:4] != b'glTF':
        raise ValueError(f'{Path(path).name} 不是 .glb 檔')
    n = struct.unpack_from('<I', b, 12)[0]
    return json.loads(b[20:20 + n]), b[28 + n:]


def facts(path):
    """模型裡有什麼：{images: [{name}], bones: 骨頭數, clips: [動作名稱]}"""
    j, _ = load(path)
    return {'images': [{'name': i.get('name') or f'圖片 {n}'} for n, i in enumerate(j.get('images', []), 1)],
            'bones': len({k for s in j.get('skins', []) for k in s['joints']}),
            'clips': [a.get('name') or f'動作 {n}' for n, a in enumerate(j.get('animations', []), 1)]}
