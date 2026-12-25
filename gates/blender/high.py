"""高模的共用部分：export_model.py（做模型時）和 check_high.py（檢查時）用同一種方式載入，兩邊看到的高模才會一樣。
量兩個模型差多遠的方法也放這裡：fewer.py（自動減面）和 check_high.py 用同一套"""
import itertools, math
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PREFIX = 'High-'                             # 名稱這樣開頭的物件是高模：只用來烘焙和比對，不會匯出


def high_objects():
    return [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.name.startswith(PREFIX)]


def load_high(path, everything=True):
    """把 .blend 裡的高模放進現在的場景，每個都套用修改器、縮放和位置，名稱是「High-原本的名稱」。不執行 .blend 內嵌的腳本。
    everything：全部的網格都算高模（inputs/high.blend）；False 只拿名稱是 High- 開頭的（你的 source.blend）"""
    with bpy.data.libraries.load(str(path)) as (src, dst):
        dst.objects = list(src.objects)
    came = [o for o in dst.objects if o]
    temp = bpy.data.collections.new('high-temp')
    bpy.context.scene.collection.children.link(temp)
    for o in came:
        temp.objects.link(o)
        for m in o.modifiers:                # 雕刻的細節照算圖用的層數，不是編輯時看到的層數
            if m.type in ('MULTIRES', 'SUBSURF'):
                m.levels = max(m.levels, m.render_levels)
    bpy.context.view_layer.update()
    graph, out = bpy.context.evaluated_depsgraph_get(), []
    for o in [o for o in came if o.type == 'MESH' and (everything or o.name.startswith(PREFIX))]:
        mesh = bpy.data.meshes.new_from_object(o.evaluated_get(graph), depsgraph=graph)
        mesh.transform(o.matrix_world)
        out.append((PREFIX + o.name.removeprefix(PREFIX), mesh))
    for o in came:
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(temp)
    made = []
    for name, mesh in out:
        if mesh.polygons:
            h = bpy.data.objects.new(name, mesh)
            bpy.context.scene.collection.objects.link(h); made.append(h)
    bpy.context.view_layer.update()
    return made


def drop_high():
    """拿掉高模。匯出、存 shape.blend 之前用"""
    for o in high_objects():
        for c in o.children:                 # 低模掛在高模下面：留在原本的位置
            place = c.matrix_world.copy(); c.parent = None; c.matrix_world = place
        bpy.data.objects.remove(o)


def tris(objects):
    """[物件, 頂點(世界座標), 三角形的頂點編號, 三角形的迴圈編號]"""
    out = []
    for o in objects:
        m = o.data; m.calc_loop_triangles()
        v, t, l = np.empty(len(m.vertices) * 3, 'f'), np.empty(len(m.loop_triangles) * 3, 'i'), np.empty(len(m.loop_triangles) * 3, 'i')
        m.vertices.foreach_get('co', v); m.loop_triangles.foreach_get('vertices', t); m.loop_triangles.foreach_get('loops', l)
        w = np.array(o.matrix_world)
        out.append((o, v.reshape(-1, 3) @ w[:3, :3].T + w[:3, 3], t.reshape(-1, 3), l.reshape(-1, 3)))
    return out


def sample(meshes, n):
    """照面積平均取點：[(第幾個物件, 第幾個三角形, 重心座標, 位置)]。固定種子，每次結果一樣"""
    r = np.random.default_rng(1)
    corners = [v[t] for _, v, t, _ in meshes]
    area = np.concatenate([np.linalg.norm(np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]), axis=1) for c in corners])
    pick = np.sort(r.choice(len(area), n, p=area / area.sum()))
    b = np.sort(r.random((n, 2)), axis=1); b = np.stack([b[:, 0], b[:, 1] - b[:, 0], 1 - b[:, 1]], 1)
    starts, out = np.cumsum([0, *map(len, corners)]), []
    for k, i in enumerate(pick):
        m = int(np.searchsorted(starts, i, 'right') - 1); t = int(i - starts[m])
        out.append((m, t, b[k], b[k] @ corners[m][t]))
    return out


def trees(meshes):
    return [BVHTree.FromPolygons(v.tolist(), t.tolist(), all_triangles=True) for _, v, t, _ in meshes]


def nearest(found, p):
    """最近的表面：(距離, 那裡的面朝哪個方向)"""
    hit = min((t.find_nearest(Vector(p)) for t in found), key=lambda h: h[3] if h[3] is not None else math.inf)
    return hit[3], hit[1]


SEEN = .01                                   # 四面八方有這麼多比例看得到外面，才算看得到。0 的話，隔著 1 公釐板縫的內壁也會算


def visible(meshes, points, rays=256):
    """每個取樣點從外面看不看得到。從那一點往四面八方射線（面的兩側都算），碰不到任何面的夠多（SEEN）就是看得到。
    points：同一組 meshes 的 sample()。桶子的內壁、埋在別的零件裡的面、板縫深處都看不到；開口的碗、杯子裡面看得到"""
    found = trees(meshes)
    size = max(float(np.ptp(np.concatenate([v for _, v, _, _ in meshes]), axis=0).max()), 1e-9)
    k = np.arange(rays) + .5
    a, z = k * math.pi * (3 - math.sqrt(5)), 1 - 2 * k / rays              # 平均分布在球面上的方向；固定的，每次結果一樣
    ways = [Vector(d) for d in np.stack([np.cos(a) * np.sqrt(1 - z * z), np.sin(a) * np.sqrt(1 - z * z), z], 1).tolist()]
    out, need = [], math.ceil(rays * SEEN)
    for m, t, _, p in points:
        q = meshes[m][1][meshes[m][2][t]]
        n = Vector(np.cross(q[1] - q[0], q[2] - q[0])).normalized() * size * 1e-4      # 離開表面一點點，才不會打到自己
        near, far = Vector(p) + n, Vector(p) - n
        free = (d for d in ways if all(f.ray_cast(near if d.dot(n) > 0 else far, d)[0] is None for f in found))
        out.append(sum(1 for _ in itertools.islice(free, need)) == need)
    return np.array(out)


def gaps(meshes, to, n):
    """meshes 的表面離 to（trees）多遠。回傳 (每個取樣點的距離, 每個取樣點從外面看不看得到)"""
    points = sample(meshes, n)
    return np.array([nearest(to, p)[0] for *_, p in points]), visible(meshes, points)


def outer95(away, seen):
    """外面看得到的地方，95% 相差多少以內。全部都看不到就全部算"""
    return float(np.percentile(away[seen] if seen.any() else away, 95))
