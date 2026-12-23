"""烘焙前由工具在圖片鋪上固定的記號，烘焙後還看得到記號的地方就是漏烤。在 Blender 裡使用。

只看「全黑或透明」的話，腳本先鋪別的底色、或烤完再調整顏色，就查不出漏烤。
記號只在烘焙的當下存在：烤完馬上換回原本該有的樣子，不會留在圖片裡，也不會影響腳本的結果。
"""
import base64
import bpy
import numpy as np

MARK = np.float32([250, 3, 251, 255]) / 255  # 很刺眼的紫紅色，不會有人剛好烤出一模一樣的
NEAR = 0.5 / 255
marks = {}                                   # {圖片的編號: 哪些像素還沒烤到}


def targets(objects):
    """這次會烤進哪些圖片：每個材質最後點選的那個圖片節點"""
    out = []
    for o in objects:
        for s in o.material_slots:
            for n in s.material.node_tree.nodes if s.material and s.material.node_tree else ():
                if n.type == 'TEX_IMAGE' and n.show_texture and n.image and n.image.source != 'TILED' and n.image.channels == 4 and n.image not in out:
                    out.append(n.image)
    return out


def read(img):
    p = np.empty(len(img.pixels), np.float32)
    img.pixels.foreach_get(p)
    return p.reshape(-1, 4)


def write(img, p):
    img.pixels.foreach_set(p.ravel())
    img.update()


def install():
    """之後腳本呼叫 bpy.ops.object.bake 都會先鋪記號。要在開好場景之後呼叫"""
    ops = bpy.ops.object
    real = ops.bake

    def bake(*args, **kw):
        scene, active = bpy.context.scene, bpy.context.view_layer.objects.active
        use = lambda key: kw.get(key, getattr(scene.render.bake, key))
        if use('target') != 'IMAGE_TEXTURES' or use('save_mode') != 'INTERNAL':
            return real(*args, **kw)
        todo = []
        for img in targets([active] if use('use_selected_to_active') and active else bpy.context.selected_objects):
            old, empty = read(img), marks.get(img.session_uid)
            if use('use_clear'):                              # Blender 清空圖片時用的顏色：凹凸是平的，其他是黑的
                flat = kw.get('type', scene.cycles.bake_type) == 'NORMAL' and use('normal_space') == 'TANGENT'
                old[:] = (*((.5, .5, 1) if flat else (0, 0, 0)), 0 if img.depth in (32, 128) else 1)
            if use('use_clear') or empty is None or len(empty) != len(old):
                empty = np.ones(len(old), bool)               # 重烤，或第一次烤這張圖：整張都還沒烤到
            write(img, np.where(empty[:, None], MARK, old))
            todo.append((img, old, empty))
        try:
            return real(*args, **{**kw, 'use_clear': False})  # 清空已經做過了，再清一次會蓋掉記號
        finally:
            for img, old, empty in todo:
                now = read(img)
                left = empty & (np.abs(now - MARK)[:, :3] < NEAR).all(axis=1)
                write(img, np.where(left[:, None], old, now))
                marks[img.session_uid] = left
    bake.poll = real.poll
    ops.bake = bake
    bpy.ops.object = ops                                      # 每次取用 bpy.ops.object 都會拿到新的一份，要固定成這一份


def report():
    """{圖片名稱: {width, height, empty: 每個像素一個位元，1 是漏烤}}，像素由下往上一列一列排"""
    out = {}
    for img in bpy.data.images:
        left = marks.get(img.session_uid)
        if left is not None and img.size[0] * img.size[1] == len(left):
            out[img.name] = {'width': img.size[0], 'height': img.size[1], 'empty': base64.b64encode(np.packbits(left).tobytes()).decode()}
    return out
