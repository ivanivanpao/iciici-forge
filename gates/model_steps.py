"""模型的可選步驟：spec.json 的 steps 有哪些、可以怎麼搭配。協調器和介面都照這裡的規則，只看規格，不執行任何東西。

  "steps": {"uv": "script", "texture": "asset"}      步驟: 誰做
沒有 steps 的舊規格照舊檢查；{} 代表只做粗模，不能有貼圖、骨架、動作。
"""
STEPS = {'high': '高模', 'retopo': '拓撲', 'uv': '展 UV', 'bake': '烘焙', 'texture': '貼圖', 'rig': '綁骨架', 'anim': '做動畫'}
WHO = {'script': 'AI 寫腳本', 'manual': '你做', 'asset': '現成素材'}
READY = ()                                   # 已經做好、可以勾的步驟
MOTION = ('rig', 'anim')                     # 第二段「動作」的步驟；其他都屬於第一段「外形」
PRESETS = {'prop': ('道具', ()), 'pattern': ('有花紋', ('uv', 'bake', 'texture')), 'moving': ('會動', ('rig', 'anim')), 'all': ('全部', tuple(STEPS))}
ONLY_SCRIPT = ('retopo', 'uv', 'bake')        # source 是 script 時，這幾步跟著建模腳本一起做，只能由 AI 做
NEEDS = (('bake', ('uv',), '沒有 UV，烤出來的圖片不知道貼在哪裡'), ('texture', ('uv',), '沒有 UV，圖片不知道貼在哪裡'),
         ('retopo', ('high',), '拓撲是把高模重做成低面數'), ('high', ('retopo', 'bake'), '不然高模的細節進不了遊戲'))


def steps_of(spec):
    """勾了哪些步驟 {步驟: 誰做}。沒有 steps（舊規格，不檢查步驟）是 None；寫錯的由 step_problems 說明"""
    s = spec.get('steps') if isinstance(spec, dict) else None
    return s if isinstance(s, dict) else None


def choices(step, source):
    """這個步驟可以由誰做。source 是 manual 時全部在你的 source.blend 裡，AI 不會參與"""
    return ('manual', 'asset') if source == 'manual' else ('script',) if step in ONLY_SCRIPT else tuple(WHO)


def step_problems(spec):
    """steps 寫錯或搭配不起來的地方。開工前檢查，不合就不叫 AI"""
    if 'steps' not in spec:
        return []
    s = spec['steps']
    if not isinstance(s, dict):
        return [f'steps 要是物件，例如 {{"uv": "script"}}；只做粗模就寫 {{}}']
    bad = [f"steps 沒有「{k}」這個步驟，可以用的是 {'、'.join(STEPS)}" for k in s if k not in STEPS]
    bad += [f"steps.{k}（{STEPS[k]}）要寫誰做：{'、'.join(WHO)}，收到 {v!r}" for k, v in s.items() if k in STEPS and v not in WHO]
    bad += [f'steps.{k}：「{STEPS[k]}」這個步驟還沒做好，先不要勾' for k in s if k in STEPS and k not in READY]
    src = 'manual' if spec.get('source') == 'manual' else 'script'
    for k, v in s.items():
        if k in STEPS and v in WHO and v not in choices(k, src):
            bad.append(f"steps.{k} 不能是 {v}：" + ('source 是 manual 時全部由你在 source.blend 做好，只能寫 manual 或 asset' if src == 'manual' else
                       f'「{STEPS[k]}」跟著建模腳本一起做，只能寫 script。要自己做的話，把 source 改成 manual'))
    if len({s[k] == 'script' for k in MOTION if k in s}) == 2:
        bad.append('「綁骨架」和「做動畫」在同一個檔案裡，要由同一邊做：都寫 script，或都不要寫 script')
    for k, need, why in NEEDS:
        if k in s and not any(n in s for n in need):
            bad.append(f"勾了「{STEPS[k]}」就要勾「{'」或「'.join(STEPS[n] for n in need)}」：{why}")
    return bad


def unselected(steps, facts):
    """沒勾的步驟卻出現在模型裡的東西。facts：glb.facts() 量到的內容"""
    if steps is None:
        return []
    bad = []
    if facts['images'] and not {'bake', 'texture'} & set(steps):
        bad.append(f"沒有勾「烘焙」或「貼圖」，模型裡卻有 {len(facts['images'])} 張圖片（{'、'.join(i['name'] for i in facts['images'])}）")
    if facts['bones'] and 'rig' not in steps:
        bad.append(f"沒有勾「綁骨架」，模型裡卻有 {facts['bones']} 根骨頭")
    if facts['clips'] and 'anim' not in steps:
        bad.append(f"沒有勾「做動畫」，模型裡卻有 {len(facts['clips'])} 個動作（{'、'.join(facts['clips'])}）")
    return bad
