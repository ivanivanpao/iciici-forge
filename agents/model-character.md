# 角色（人、動物）的做法
這份不是單獨的角色說明。spec.json 有寫 `"character": true` 的模型，工具才把「外形」附給模型開發者、「動作」附給動作開發者、「審查外形」「審查動作」附給視覺審查者。道具不會用到。
比例、臉、動作的感覺看風格，寫在 model-styles.md。這裡的程式都實際做過角色，可以直接抄進腳本改數字（要先 `import math`、`import bpy`、`from mathutils import Matrix, Quaternion, Vector`）。

## 外形
**有人體素材時**（場景裡有 `High-` 開頭的人），不要自己捏身體，照 `# 這個模型的風格` 的「角色」那一段做。以下是從頭做的方法。

- 先寫下身高和幾個關節的高度（腳踝、膝蓋、臀部、腰、肩膀、脖子、手肘、手腕），全部零件都從這組數字算，比例才不會跑掉。人面向 Blender 的 -Y。
- **一個部位一個物件**，名稱固定：`Head`、`Torso`、`ArmL`、`ArmR`、`HandL`、`HandR`、`LegL`、`LegR`、`FootL`、`FootR`（L 是 +X 那一邊）。跟著同一個部位的小東西接在後面：`Head-hair`、`Head-eyes`、`Torso-collar`。下一段綁骨架是看名稱決定跟哪根骨頭。
- 身體、手臂、腿用「一圈一圈接起來的管子」最好控制；頭、手掌、眼睛用橢圓球；頭髮、眉毛用「中間寬、兩頭尖」的彎管子。
- **手臂斜斜往下伸（大約 45 度）**，手不要貼著身體，兩腿中間留縫。
- 管子在手肘、膝蓋的前後要多放兩圈，彎的時候才不會扁掉。手臂和腿的上端要**伸進身體裡面**，肩膀和臀部才不會有缺口。
- 袖口、褲腳、衣襬換顏色時，用「第幾圈」決定材質，不要用座標判斷：座標會切出鋸齒。
- 臉的五官要貼在頭的表面上：用橢圓球的公式算出那一點的深度，再往外推幾公釐，不要用猜的。
```python
def tube(rings, n=12, side=(1, 0, 0), power=2.0):
    """rings：[(中心, 半寬, 半厚)]，side：寬的方向，power 大一點就比較方。回傳 (頂點, 面)；第 i 圈到下一圈的面是第 i*n 到 i*n+n-1 個"""
    c, v, f = [Vector(r[0]) for r in rings], [], []
    for i, (_, rx, ry) in enumerate(rings):
        t = (c[min(i + 1, len(c) - 1)] - c[max(i - 1, 0)]).normalized()
        a = (Vector(side) - t * t.dot(Vector(side))).normalized()
        b = t.cross(a)
        for k in range(n):
            x, y = math.cos(math.tau * (k + 0.5) / n), math.sin(math.tau * (k + 0.5) / n)
            x, y = math.copysign(abs(x) ** (2 / power), x), math.copysign(abs(y) ** (2 / power), y)
            v.append(c[i] + a * x * rx + b * y * ry)
    for i in range(len(rings) - 1):
        f += [(i * n + k, i * n + (k + 1) % n, i * n + n + (k + 1) % n, i * n + n + k) for k in range(n)]
    return v, f + [tuple(reversed(range(n))), tuple(range(len(v) - n, len(v)))]


def ball(center, r, seg=16, rings=10, push=lambda d, p: p):
    """橢圓球。push(方向, 點) 可以再推一推表面，例如臉頰、鞋底壓平"""
    v, f = [], []
    for i in range(rings + 1):
        for k in range(seg if 0 < i < rings else 1):
            a, b = math.pi * i / rings, math.tau * k / seg
            d = Vector((math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a)))
            v.append(push(d, Vector(center) + Vector((d.x * r[0], d.y * r[1], d.z * r[2]))))
    at = lambda i, k: 0 if i == 0 else len(v) - 1 if i == rings else 1 + (i - 1) * seg + k % seg
    f = [tuple(dict.fromkeys((at(i, k), at(i + 1, k), at(i + 1, k + 1), at(i, k + 1)))) for i in range(rings) for k in range(seg)]
    return v, f


def lock(points, thin, wide, n=10, sides=8, flat=0.5, side=(1, 0, 0)):
    """一束頭髮：照著 points 平滑彎過去，中間寬 wide、兩頭 thin"""
    p, rings = [Vector(x) for x in points], []
    for k in range(n):
        t = k / (n - 1) * (len(p) - 1)
        i = min(int(t), len(p) - 2)
        a, b, c, d, t = p[max(i - 1, 0)], p[i], p[i + 1], p[min(i + 2, len(p) - 1)], t - i
        w = thin + (wide - thin) * math.sin(math.pi * (k + 0.5) / n) ** 0.8
        rings.append((0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - 3 * c + d - a) * t ** 3), w, w * flat))
    return tube(rings, sides, side)


def part(name, shapes, mats, smooth=True, which=lambda face: 0):
    """把幾個形狀合成一個物件。which(面) 回傳用第幾個材質，例如 lambda q: 1 if q.index // 14 >= 9 else 0（14 邊的管子，第 9 圈以後是袖口）"""
    v, f = [], []
    for pv, pf in shapes:
        f += [tuple(i + len(v) for i in q) for q in pf]
        v += pv
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(v, [], f)
    for m in mats:
        mesh.materials.append(m)
    for q in mesh.polygons:
        q.use_smooth, q.material_index = smooth, which(q)
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    return o
```

## 動作
- 骨架：`hips` → `chest` → `head`；`chest` → `upper_arm.L` → `forearm.L` → `hand.L`；`hips` → `thigh.L` → `calf.L` → `foot.L`，右邊同樣。關節的位置照 `build_model.py` 的數字。
- 分部位的身體不要用自動權重，照名稱指定跟哪一串骨頭，關節前後幾公分慢慢換手。這樣不會有一片膜，也不會刷到別的部位：
```python
def bind(rig, o, chain, blend=0.03):
    """例如 bind(rig, ArmL, ['upper_arm.L', 'forearm.L'])、bind(rig, Head, ['head'])。身體粗，blend 要大一點（半徑的一半）"""
    bones = rig.data.bones
    groups = [o.vertex_groups.new(name=n) for n in chain]
    for v in o.data.vertices:
        w = [1.0] + [0.0] * (len(chain) - 1)
        for i in range(1, len(chain)):
            a, b = bones[chain[i - 1]], bones[chain[i]]
            along = ((a.tail_local - a.head_local).normalized() + (b.tail_local - b.head_local).normalized()).normalized()
            t = max(0, min(1, (o.matrix_world @ v.co - b.head_local).dot(along) / (2 * blend) + 0.5))
            t = t * t * (3 - 2 * t)
            w[i], w[i - 1] = w[i - 1] * t, w[i - 1] * (1 - t)
        for g, x in zip(groups, w):
            if x > 0.001:
                g.add([v.index], x, 'REPLACE')
    o.parent = rig
    o.modifiers.new('Armature', 'ARMATURE').object = rig
```
- **人體素材做的身體已經有權重**：「外形裡有哪些物件」列得出 `pelvis`、`upperarm_l` 這些權重名稱時，骨頭就用一樣的名稱，不要重算權重，也不要建沒有權重的骨頭。關節位置從權重算：一個點同時跟著上一根和這一根骨頭，兩邊越接近一半，就越靠近關節。
```python
def joint(objects, parent, child):
    """parent、child 是權重名稱，例如 joint(parts, 'upperarm_l', 'lowerarm_l') 是左手肘"""
    total, weight = Vector(), 0.0
    for o in objects:
        names = {g.index: g.name for g in o.vertex_groups}
        for v in o.data.vertices:
            w = {names[g.group]: g.weight for g in v.groups}
            k = min(w.get(parent, 0), w.get(child, 0)) ** 2
            total, weight = total + v.co * k, weight + k
    return total / weight
```
  順序：`pelvis` → `spine_01` → `spine_02` → `spine_03` → `neck_01` → `head`；`spine_03` → `clavicle_l` → `upperarm_l` → `lowerarm_l` → `hand_l` → 手指（`index_01_l` → `index_02_l` → `index_03_l`，還有 `thumb`、`middle`、`ring`、`pinky`）；`pelvis` → `thigh_l` → `calf_l` → `foot_l` → `ball_l`。右邊是 `_r`。`pelvis` 自己放在兩腿根部中間、`spine_01` 的關節下面一點。
- **用整個模型的方向轉骨頭**，不要猜骨頭自己的軸朝哪裡：x 是前後擺（正的往後）、y 是左右歪、z 是左右轉。
```python
def turn(b, x=0, y=0, z=0):
    """b：pose bone；度。同一個影格可以呼叫好幾次，會疊上去"""
    rest = b.bone.matrix_local.to_3x3()
    r = Matrix.Rotation(math.radians(z), 3, 'Z') @ Matrix.Rotation(math.radians(y), 3, 'Y') @ Matrix.Rotation(math.radians(x), 3, 'X')
    b.rotation_mode = 'QUATERNION'
    b.rotation_quaternion = (rest.inverted() @ r @ rest).to_quaternion() @ b.rotation_quaternion


def twist(b, deg):
    """繞著骨頭自己的長度轉，例如轉手腕。前臂、手掌不要用 turn 的 z 轉：手肘是彎的，整隻手會甩到身體前面"""
    b.rotation_quaternion = b.rotation_quaternion @ Quaternion((0, 1, 0), math.radians(deg))


def ground(rig, hips, soles, up=0.0):
    """擺好姿勢後最後呼叫：上下移動臀部，讓最低的腳底剛好踩在地上。soles：[(腳的骨頭, 靜止時腳底的點)]，腳尖、腳跟各一個；up：跳起來多高"""
    bpy.context.view_layer.update()
    low = min((rig.pose.bones[n].matrix @ rig.data.bones[n].matrix_local.inverted() @ Vector(p)).z for n, p in soles)
    b = rig.pose.bones[hips]
    rest = b.bone.matrix_local.to_3x3()
    b.location = rest.inverted() @ (rest @ b.location + Vector((0, 0, up - low)))


def clip(rig, name, length, step, pose):
    """pose(bones, t) 擺一個姿勢，t 從 0 到 1。循環的動作，t = 0 和 1 要一樣"""
    rig.animation_data_create()
    rig.animation_data.action = bpy.data.actions.new(name)
    for f in sorted({*range(0, length, step), length}):
        for b in rig.pose.bones:
            b.rotation_mode, b.rotation_quaternion, b.location = 'QUATERNION', (1, 0, 0, 0), (0, 0, 0)
        pose(rig.pose.bones, f / length)
        for b in rig.pose.bones:
            b.keyframe_insert('rotation_quaternion', frame=f)
            b.keyframe_insert('location', frame=f)


def keys(t, *pairs):
    """關鍵姿勢之間平順過去，pairs 是 (時間, 值)"""
    for (a, x), (b, y) in zip(pairs, pairs[1:]):
        if t <= b:
            k = max(0, (t - a) / (b - a))
            return x + (y - x) * k * k * (3 - 2 * k)
    return pairs[-1][1]
```
- 手臂靜止時是斜的，每個動作都要先放下來：左手 `turn(upper_arm.L, y=30)`、右手 `y=-30` 左右。寬大的衣服少放一點，手才不會插進身體。舉手是反方向，寫實的人舉高時讓鎖骨也分擔 10 到 15 度，肩膀才不會被拉長。
- **走路**一定要彎膝蓋，兩隻腳差半圈。下面 p 是這隻腳走到哪裡（0 腳跟著地、0.5 換腳、之後把腳收到前面），A 是步伐（度），LIFT 是收腿時膝蓋彎多少：
```python
def leg(b, side, p, A, LIFT):
    thigh = keys(p, (0, A), (0.5, -A * 0.8), (0.62, -A * 0.5), (0.88, A * 1.1), (1, A))
    knee = keys(p, (0, 4), (0.12, 14), (0.35, 4), (0.5, 12), (0.70, LIFT), (0.92, 6), (1, 4))
    foot = keys(p, (0, 14), (0.10, 0), (0.38, 0), (0.55, -24), (0.75, 0), (1, 14))       # 腳跟先著地，離地時踮腳尖
    turn(b['thigh.' + side], x=-thigh)
    turn(b['calf.' + side], x=knee)
    turn(b['foot.' + side], x=thigh - knee - foot)
```
  手臂跟同一邊的腿反方向擺，臀部和胸口往相反方向轉一點，最後呼叫 `ground()`。
- 站著不能完全不動：胸口、手臂跟著呼吸慢慢起伏，手比胸口晚一點點。

## 審查外形
這個模型是角色，另外看這幾點：
- 頭、身體、手腳的比例有沒有歪；左右有沒有一樣。明顯不對是**中**，看不出是人（或規格寫的動物）是**高**。
- 肩膀、臀部、脖子、手腕有沒有缺口、斷開或突出一塊：**中**。
- 眼睛、眉毛、嘴巴、頭髮有沒有貼在頭上：飄在前面、陷進去、左右高低不同是**中**。
- 袖口、髮際線這些分界有沒有鋸齒：明顯是**中**，近看才看得到是**低**。
- 手臂斜斜張開是為了接下來做動作，不是缺陷。

## 審查動作
這個模型是角色，另外看這幾點：
- 走路：膝蓋有沒有彎、手臂是不是跟同一邊的腿反方向擺、踩地的腳是不是平的。直著兩條腿像圓規一樣走是**中**。
- 膝蓋、手肘有沒有往反方向彎：**高**。
- 肩膀、手肘、膝蓋、臀部彎的時候有沒有扁掉或拉長、衣服有沒有破：明顯是**中**。
- 手有沒有插進身體、臉：**中**。
- 站著的時候要看得出一點點起伏；完全不動是**低**。
