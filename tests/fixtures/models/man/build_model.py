"""測試用的分段方塊人：每個身體部位是一個方塊，全部在同一個網格裡"""
import bpy

PARTS = {      # 名稱: (大小, 中心, 顏色)；motion.py 照同樣的順序，把每 8 個點綁到一根骨頭
    'hips': ((.34, .2, .2), (0, 0, .95), 'pants'), 'torso': ((.42, .24, .5), (0, 0, 1.3), 'shirt'), 'head': ((.26, .26, .28), (0, 0, 1.7), 'skin'),
    'armL': ((.12, .14, .6), (.28, 0, 1.24), 'skin'), 'armR': ((.12, .14, .6), (-.28, 0, 1.24), 'skin'),
    'legL': ((.15, .18, .85), (.095, 0, .425), 'pants'), 'legR': ((.15, .18, .85), (-.095, 0, .425), 'pants'),
}
COLORS = {'pants': (.08, .1, .3), 'shirt': (.6, .1, .08), 'skin': (.75, .45, .3)}


def build():
    v, f, slots = [], [], []
    for size, c, color in PARTS.values():
        i = len(v)
        v += [tuple(c[k] + s[k] * size[k] / 2 for k in range(3)) for s in [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]]
        f += [tuple(i + j for j in q) for q in [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]]
        slots += [list(COLORS).index(color)] * 6
    mesh = bpy.data.meshes.new('Man')
    mesh.from_pydata(v, [], f)
    for name, color in COLORS.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*color, 1)
        mesh.materials.append(m)
    for p, k in zip(mesh.polygons, slots):
        p.material_index = k
    bpy.context.scene.collection.objects.link(bpy.data.objects.new('Man', mesh))
