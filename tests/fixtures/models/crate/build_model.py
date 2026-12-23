"""測試用的木箱：展 UV，把節點做的木紋烤成圖片再貼上去"""
import math
import bpy


def crate():
    """1 公尺的箱子，UV 已經攤開。回傳 (物件, 材質)"""
    v = [(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (0, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    mesh = bpy.data.meshes.new('Crate')
    mesh.from_pydata(v, [], f)
    o = bpy.data.objects.new('Crate', mesh)
    bpy.context.scene.collection.objects.link(o)
    m = bpy.data.materials.new('wood')
    m.use_nodes = True
    mesh.materials.append(m)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.03)
    bpy.ops.object.mode_set(mode='OBJECT')
    return o, m


def bake(m, size=128):
    """木紋（節點）烤成圖片 crate_color，接到材質的顏色"""
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    w = nt.nodes.new('ShaderNodeTexWave')
    w.inputs['Scale'].default_value = 3
    r = nt.nodes.new('ShaderNodeValToRGB')
    r.color_ramp.elements[0].color = (.12, .05, .02, 1)
    r.color_ramp.elements[1].color = (.5, .27, .1, 1)
    nt.links.new(w.outputs['Color'], r.inputs['Fac'])
    nt.links.new(r.outputs['Color'], b.inputs['Base Color'])
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = bpy.data.images.new('crate_color', size, size)
    nt.nodes.active = t
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.device = 'CPU'
    s.cycles.samples = 1
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, margin=4)
    nt.links.new(t.outputs['Color'], b.inputs['Base Color'])


def build():
    o, m = crate()
    bake(m)
