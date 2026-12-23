"""測試用的平滑人形動作：權重由 Blender 自動算"""
import math
import bpy

BONES = {      # 名稱: (父層, 頭, 尾)
    'hips': (None, (0, 0, .9), (0, 0, 1.05)), 'spine': ('hips', (0, 0, 1.05), (0, 0, 1.55)), 'head': ('spine', (0, 0, 1.55), (0, 0, 1.84)),
    'arm.L': ('spine', (.2, 0, 1.46), (.73, 0, 1.46)), 'arm.R': ('spine', (-.2, 0, 1.46), (-.73, 0, 1.46)),
    'leg.L': ('hips', (.12, 0, .85), (.12, 0, 0)), 'leg.R': ('hips', (-.12, 0, .85), (-.12, 0, 0)),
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
    man.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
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


def walk(b, f):
    s = math.sin(f / 30 * math.tau) * .5
    b['leg.L'].rotation_euler.x, b['leg.R'].rotation_euler.x = s, -s
    b['arm.L'].rotation_euler.x, b['arm.R'].rotation_euler.x = -s, s
    b['hips'].location.y = -.85 * (1 - math.cos(s))


def animate():
    bpy.context.scene.render.fps = 30
    rig = rig_up(bpy.data.objects['Man'])
    clip(rig, 'walk', range(0, 31, 2), walk)
