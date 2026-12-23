"""測試用的門：門板和把手，門板的原點在轉軸上"""
import bpy


def box(name, lo, hi, color):
    v = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*color, 1)
    mesh.materials.append(m)
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    return o


def build():
    door = box('Door', (0, -.03, 0), (.9, .03, 2), (.45, .25, .1))
    knob = box('Knob', (-.04, -.12, -.04), (.04, .12, .04), (.8, .7, .2))
    knob.location = (.8, 0, 1)
    knob.parent = door
