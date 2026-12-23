"""測試用的方塊人動作：綁 7 根骨頭，做站著、走路、揮手"""
import math
import bpy

BONES = {      # 名稱: (父層, 頭, 尾)，順序跟 build_model.py 的 PARTS 一樣
    'hips': (None, (0, 0, .9), (0, 0, 1.05)), 'spine': ('hips', (0, 0, 1.05), (0, 0, 1.55)), 'head': ('spine', (0, 0, 1.55), (0, 0, 1.84)),
    'arm.L': ('spine', (.28, 0, 1.5), (.28, 0, .95)), 'arm.R': ('spine', (-.28, 0, 1.5), (-.28, 0, .95)),
    'leg.L': ('hips', (.095, 0, .85), (.095, 0, 0)), 'leg.R': ('hips', (-.095, 0, .85), (-.095, 0, 0)),
}


def rig_up(man):
    data = bpy.data.armatures.new('Rig')
    rig = bpy.data.objects.new('Rig', data)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    for name, (parent, head, tail) in BONES.items():
        b = data.edit_bones.new(name)
        b.head, b.tail = head, tail
        if parent:
            b.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    for i, name in enumerate(BONES):
        man.vertex_groups.new(name=name).add(range(i * 8, i * 8 + 8), 1, 'REPLACE')
    man.parent = rig
    man.modifiers.new('Armature', 'ARMATURE').object = rig
    return rig


def clip(rig, name, frames, pose):
    """每個關鍵影格先把全部骨頭歸零，再擺姿勢"""
    rig.animation_data_create()
    action = bpy.data.actions.new(name)
    rig.animation_data.action = action
    for frame in frames:
        for b in rig.pose.bones:
            b.rotation_mode, b.rotation_euler, b.location = 'XYZ', (0, 0, 0), (0, 0, 0)
        pose(rig.pose.bones, frame)
        for b in rig.pose.bones:
            b.keyframe_insert('rotation_euler', frame=frame)
            b.keyframe_insert('location', frame=frame)


def idle(b, f):
    b['spine'].rotation_euler.x = math.sin(f / 60 * math.tau) * .03


def walk(b, f):
    s = math.sin(f / 30 * math.tau) * .5
    b['leg.L'].rotation_euler.x, b['leg.R'].rotation_euler.x = s, -s
    b['arm.L'].rotation_euler.x, b['arm.R'].rotation_euler.x = -s, s
    b['hips'].location.y = -.85 * (1 - math.cos(s))


def wave(b, f):
    b['arm.R'].rotation_euler.z = -2.2 * min(1, f / 8, (40 - f) / 8)
    b['arm.R'].rotation_euler.x = .25 * math.sin(f * .6)


def animate():
    bpy.context.scene.render.fps = 30
    rig = rig_up(bpy.data.objects['Man'])
    clip(rig, 'idle', range(0, 61, 5), idle)
    clip(rig, 'walk', range(0, 31, 2), walk)
    clip(rig, 'wave', range(0, 41, 2), wave)
