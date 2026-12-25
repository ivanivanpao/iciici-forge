"""直接讀 .glb 檔的內容（不用 Blender、Godot）：有哪些圖片、骨架、動作，UV 展得好不好。
量的是最後要發布的那一份，建模腳本影響不到"""
import hashlib, json, math, struct
from pathlib import Path
from language import T

GRID = 256                                   # 量 UV 重疊用的格子：把整張圖切成 256×256 格
STRETCH = 3                                  # 一個面在圖上被拉長超過幾倍，才算變形
COMPONENT = {5120: 'b', 5121: 'B', 5122: 'h', 5123: 'H', 5125: 'I', 5126: 'f'}
SIZE = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def load(path):
    """回傳 (JSON 內容, 二進位區塊)"""
    b = Path(path).read_bytes()
    if b[:4] != b'glTF':
        raise ValueError(T('{name} 不是 .glb 檔', name=Path(path).name))
    n = struct.unpack_from('<I', b, 12)[0]
    return json.loads(b[20:20 + n]), b[28 + n:]


def accessor(j, blob, i):
    """讀一個 accessor，回傳 [(…), …]；一個值的直接是 [值, …]"""
    a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]
    n, f = SIZE[a['type']], '<%d' + COMPONENT[a['componentType']]
    at, size = v.get('byteOffset', 0) + a.get('byteOffset', 0), n * struct.calcsize('<' + COMPONENT[a['componentType']])
    step = v.get('byteStride') or size
    if step == size:
        flat = struct.unpack_from(f % (n * a['count']), blob, at)
        return list(flat) if n == 1 else list(zip(*[iter(flat)] * n))
    rows = [struct.unpack_from(f % n, blob, at + k * step) for k in range(a['count'])]
    return [r[0] for r in rows] if n == 1 else rows


def images(j, blob):
    """[{name, sha256, width, height, data}]。讀不出大小的是 0"""
    out = []
    for n, i in enumerate(j.get('images', []), 1):
        v = j['bufferViews'][i['bufferView']] if 'bufferView' in i else None
        data = blob[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']] if v else b''
        w, h = image_size(data)
        out.append({'name': i.get('name') or T('圖片 {n}', n=n), 'sha256': hashlib.sha256(data).hexdigest(), 'width': w, 'height': h, 'data': data})
    return out


def image_size(b):
    """PNG、JPEG 檔頭寫的 (寬, 高)"""
    if b[:8] == b'\x89PNG\r\n\x1a\n':
        return struct.unpack_from('>II', b, 16)
    i = 2
    while b[:2] == b'\xff\xd8' and i + 9 < len(b):
        size = struct.unpack_from('>H', b, i + 2)[0]
        if b[i + 1] in (0xC0, 0xC1, 0xC2):
            return struct.unpack_from('>HH', b, i + 5)[::-1]
        i += 2 + size
    return 0, 0


def textures(j, m):
    """材質用到哪些圖片 {用途: 圖片編號}。用途：color 顏色、normal 凹凸、其他"""
    p, ext = m.get('pbrMetallicRoughness', {}), m.get('extensions', {})
    slots = {'color': p.get('baseColorTexture'), 'normal': m.get('normalTexture'), 'rough': p.get('metallicRoughnessTexture'), 'ao': m.get('occlusionTexture'), 'glow': m.get('emissiveTexture')}
    slots.update({f'{e}.{k}': v for e, d in ext.items() for k, v in d.items() if isinstance(v, dict) and 'index' in v})
    return {k: j['textures'][t['index']].get('source') for k, t in slots.items() if t}


def is_collision(name):
    return name.split('.')[0].endswith(('-colonly', '-convcolonly'))


def facts(path):
    """模型裡有什麼：{images: [{name, sha256, width, height}], colored: 有沒有圖片當顏色, bumpy: 有沒有圖片當凹凸, bones: 骨頭數, clips: {動作名稱: 秒數}}"""
    j, blob = load(path)
    return {'images': [{k: v for k, v in i.items() if k != 'data'} for i in images(j, blob)],
            'colored': any('color' in textures(j, m) for m in j.get('materials', [])),
            'bumpy': any('normal' in textures(j, m) for m in j.get('materials', [])),
            'bones': len({k for s in j.get('skins', []) for k in s['joints']}),
            'clips': {a.get('name') or T('動作 {n}', n=n): max((j['accessors'][s['input']]['max'][0] for s in a['samplers']), default=0.0) for n, a in enumerate(j.get('animations', []), 1)}}


def look(path):
    """外觀的指紋 {網格名稱: 指紋}，另外有「圖片」：材質設定、UV、圖片內容。形狀由檢視器逐點比對，這裡比不會動到的部分"""
    j, blob = load(path)
    mats = [json.dumps({**m, 'textures': textures(j, m)}, sort_keys=True) for m in j.get('materials', [])]
    out = {'圖片': '|'.join(i['sha256'] for i in images(j, blob))}
    for n in j.get('nodes', []):
        if 'mesh' in n:
            parts = []
            for p in j['meshes'][n['mesh']]['primitives']:
                at, ix = p['attributes'], accessor(j, blob, p['indices']) if 'indices' in p else []
                uv = accessor(j, blob, at['TEXCOORD_0']) if 'TEXCOORD_0' in at else []
                parts.append(repr((mats[p['material']] if 'material' in p else '', len(ix), sorted((round(uv[i][0], 5), round(uv[i][1], 5)) for i in ix) if uv else [])))
            out[n.get('name', '')] = hashlib.sha256('\n'.join(sorted(parts)).encode()).hexdigest()
    return out


def uv_report(path, tiling=False):
    """量 UV。回傳 {no_uv: [沒有 UV 的網格], flat: 沒有攤開的面積比例, outside, overlap, stretch: 比例 0~1, cover: {圖片編號: [[u, v], …]}}。
    有貼圖片的材質才算（各用各的圖，不同材質互相重疊沒關係）；整個模型都沒有圖片時，全部都算。
    cover 是真的有貼到模型上的位置，給檢查圖片內容用。tiling：花紋刻意重複貼，超出範圍和重疊都不算"""
    j, blob = load(path)
    used = [textures(j, m) for m in j.get('materials', [])]
    names = {n['mesh']: n.get('name', '') for n in j.get('nodes', []) if 'mesh' in n and not is_collision(n.get('name', ''))}
    no_uv, grids, area, bad = [], {}, 0.0, {'flat': 0.0, 'outside': 0.0, 'stretch': 0.0}
    for mi, name in names.items():
        for p in j['meshes'][mi]['primitives']:
            mat = p.get('material', -1)
            if any(used) and not (mat >= 0 and used[mat]):
                continue
            if 'TEXCOORD_0' not in p['attributes']:
                no_uv.append(name); continue
            pos, uv = accessor(j, blob, p['attributes']['POSITION']), accessor(j, blob, p['attributes']['TEXCOORD_0'])
            ix = accessor(j, blob, p['indices']) if 'indices' in p else range(len(pos))
            grid = grids.setdefault(mat, [0] * (GRID * GRID))
            for k in range(0, len(ix), 3):
                tri = ix[k:k + 3]
                P, U = [pos[i] for i in tri], [uv[i] for i in tri]
                size, ratio = stretch(P, U)
                area += size
                if ratio is None:
                    bad['flat'] += size; continue
                bad['stretch'] += size * (ratio > STRETCH)
                bad['outside'] += size * any(not -0.001 <= c <= 1.001 for u in U for c in u)
                fill(grid, U)
    cells = [c for g in grids.values() for c in g if c]
    cover = {}
    for mat, g in grids.items():
        pts = [[(x + .5) / GRID, (y + .5) / GRID] for y in range(1, GRID - 1) for x in range(1, GRID - 1)
               if all(g[(y + dy) * GRID + x + dx] for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)))]     # 只取裡面的格子，邊緣會混到旁邊的顏色
        for i in (used[mat].values() if mat >= 0 else ()):
            cover.setdefault(i, []).extend(pts)
    return {'no_uv': sorted(set(no_uv)), **{k: v / area if area else 0.0 for k, v in bad.items() if not (tiling and k == 'outside')}, **({'outside': 0.0} if tiling else {}),
            'overlap': sum(c > 1 for c in cells) / len(cells) if cells and not tiling else 0.0, 'cover': cover}


def stretch(P, U):
    """(這個面的面積, 在圖上被拉長幾倍)。1 是沒有變形；沒有攤開（在圖上沒有面積）是 None"""
    a, b = [[P[k][i] - P[0][i] for i in range(3)] for k in (1, 2)]
    aa, bb, ab = sum(x * x for x in a), sum(x * x for x in b), sum(x * y for x, y in zip(a, b))
    size = math.sqrt(max(aa * bb - ab * ab, 0)) / 2
    (s1, t1), (s2, t2) = [(U[k][0] - U[0][0], U[k][1] - U[0][1]) for k in (1, 2)]
    det = s1 * t2 - s2 * t1
    if size < 1e-12:                         # 沒有面積的面：看不到，不用管
        return 0.0, 1.0
    if abs(det) < 1e-10:
        return size, None
    # du、dv 是圖上往右、往下走一步，在模型表面移動的方向；兩者的長度差越多、越不垂直，圖就越歪
    du = [(t2 * x - t1 * y) / det for x, y in zip(a, b)]
    dv = [(s1 * y - s2 * x) / det for x, y in zip(a, b)]
    e, g, f = sum(x * x for x in du), sum(x * x for x in dv), sum(x * y for x, y in zip(du, dv))
    root = math.sqrt(max((e - g) ** 2 / 4 + f * f, 0)); hi, lo = (e + g) / 2 + root, (e + g) / 2 - root
    return size, math.sqrt(hi / lo) if lo > hi * 1e-8 else float('inf')


def fill(grid, U):
    """把一個面蓋到的格子各加 1（格子的中心在面裡才算）"""
    (ax, ay), (bx, by), (cx, cy) = [(u * GRID, v * GRID) for u, v in U]
    d = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    if not d or max(map(abs, (ax, ay, bx, by, cx, cy))) > GRID * 50:
        return
    for y in range(math.floor(min(ay, by, cy)), math.floor(max(ay, by, cy)) + 1):
        for x in range(math.floor(min(ax, bx, cx)), math.floor(max(ax, bx, cx)) + 1):
            X, Y = x + .5 - ax, y + .5 - ay
            u, v = (X * (cy - ay) - Y * (cx - ax)) / d, ((bx - ax) * Y - (by - ay) * X) / d
            if u > 1e-6 and v > 1e-6 and u + v < 1 - 1e-6:
                grid[(y % GRID) * GRID + x % GRID] += 1
