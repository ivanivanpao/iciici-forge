"""塔：原點在底部中心，正面朝 Blender 的 -Y（匯出後是 Godot 的 +Z）。單位是公尺。"""
import bpy


def material(name, color):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*color, 1)
    return m


def box(name, size, center, mat=None):
    x, y, z = [s / 2 for s in size]
    cx, cy, cz = center
    v = [(cx + a * x, cy + b * y, cz + c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(v, [], f)
    if mat:
        mesh.materials.append(mat)
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    return o


def build():
    box('Base', (2, 2, 0.5), (0, 0, 0.25), material('stone', (0.12, 0.13, 0.15)))
    box('Body', (1.5, 1.5, 3.5), (0, 0, 2.25), material('blue', (0.1, 0.3, 0.7)))
    box('Door', (0.6, 0.1, 1.2), (0, -0.78, 1.1), material('door', (0.9, 0.35, 0.05)))
    box('Hit-convcolonly', (2, 2, 4), (0, 0, 2))      # 只當碰撞用，匯入後看不見
