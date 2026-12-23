"""測試用的石頭：高模減面變成低模，再把高模的凹凸烤成圖片"""
import bpy


def low_poly(high, faces=600):
    """高模複製一份再減面，展好 UV。回傳 (低模, 材質)"""
    o = high.copy()
    o.data = high.data.copy()
    o.name = 'Rock'
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    o.modifiers.new('fewer', 'DECIMATE').ratio = faces / len(high.data.polygons)
    bpy.ops.object.modifier_apply(modifier='fewer')
    bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new('stone')
    m.use_nodes = True
    o.data.materials.clear()
    o.data.materials.append(m)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=.02)
    bpy.ops.object.mode_set(mode='OBJECT')
    return o, m


def bake(high, low, m):
    """把高模的凹凸烤成 rock_normal，接到材質"""
    nt = m.node_tree
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = bpy.data.images.new('rock_normal', 512, 512, is_data=True)
    nt.nodes.active = t
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.device = 'CPU'
    s.cycles.samples = 1
    high.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    bpy.ops.object.bake(type='NORMAL', use_selected_to_active=True, cage_extrusion=.05, max_ray_distance=.1, margin=4)
    n = nt.nodes.new('ShaderNodeNormalMap')
    nt.links.new(t.outputs['Color'], n.inputs['Color'])
    nt.links.new(n.outputs['Normal'], nt.nodes['Principled BSDF'].inputs['Normal'])
    return t.image


def build():
    high = bpy.data.objects['High-rock']
    low, m = low_poly(high)
    bake(high, low, m)
