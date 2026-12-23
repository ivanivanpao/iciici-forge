"""測試用的高模石頭（約 8 萬個三角形），存成 high.blend。HIGH_OUT 由測試給"""
import bpy
from mathutils import noise


def rock(name='rock'):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=7, radius=.5)
    o = bpy.context.object
    o.name = name
    for v in o.data.vertices:
        p = v.co.copy()
        v.co = p * (1 + .25 * noise.noise(p * 3) + .04 * noise.noise(p * 20))
        v.co.z += .556                       # 底部放在地板上
    return o
