"""測試用的門動作：不用骨架，整個零件轉動。開門時把手先轉一下"""
import math
import bpy


def turn(o, action, axis, keys):
    o.animation_data_create()
    o.animation_data.action = action
    for frame, angle in keys:
        o.rotation_euler[axis] = math.radians(angle)
        o.keyframe_insert('rotation_euler', frame=frame)


def animate():
    bpy.context.scene.render.fps = 30
    door, knob = bpy.data.objects['Door'], bpy.data.objects['Knob']
    opening, closing = bpy.data.actions.new('open'), bpy.data.actions.new('close')
    turn(knob, opening, 1, [(1, 0), (8, 60), (31, 0)])
    turn(door, opening, 2, [(1, 0), (8, 0), (31, 90)])
    turn(door, closing, 2, [(1, 90), (31, 0)])
