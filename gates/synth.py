#!/usr/bin/env python3
"""合成短音效（復古遊戲風），只用 Python 內建功能，不用 AI、也沒有外部素材。

  python synth.py --recipe jump --seed 3 --out jump.wav

同樣的種類和編號（seed）一定做出一樣的檔案，所以清單只要記下這兩個，就能重做。
要改變已經有的種類，請新增一個種類，不要改舊的，不然以前記下的編號會變成別的聲音。
"""
import argparse, io, math, random, struct, sys, wave
from language import T

RATE = 44100
# 每一種的參數範圍：wave 波形、f0 起始頻率、f1 結束頻率（相對 f0 的倍數）、hold 維持秒數、fall 變小聲的秒數、
# step 中途跳一次音高的倍數（1 就是不跳）、vib 顫音幅度、noise 雜音比例
RECIPES = {
    'jump': (T('跳'), dict(wave=('square', 'triangle'), f0=(220, 420), f1=(1.6, 2.6), hold=(0.03, 0.08), fall=(0.10, 0.20), step=(1, 1), vib=(0, 0), noise=(0, 0))),
    'coin': (T('得分、撿到東西'), dict(wave=('square', 'triangle', 'sine'), f0=(700, 1200), f1=(1, 1), hold=(0.05, 0.10), fall=(0.20, 0.40), step=(1.25, 1.6), vib=(0, 0), noise=(0, 0))),
    'click': (T('按鈕'), dict(wave=('square', 'sine', 'triangle'), f0=(500, 1100), f1=(0.6, 1.1), hold=(0.01, 0.02), fall=(0.03, 0.07), step=(1, 1), vib=(0, 0), noise=(0, 0.05))),
    'hit': (T('受傷、撞到'), dict(wave=('saw', 'square'), f0=(180, 380), f1=(0.25, 0.5), hold=(0.02, 0.05), fall=(0.10, 0.22), step=(1, 1), vib=(0, 0), noise=(0.3, 0.6))),
    'explosion': (T('爆炸'), dict(wave=('saw', 'triangle'), f0=(60, 130), f1=(0.3, 0.6), hold=(0.08, 0.18), fall=(0.45, 0.95), step=(1, 1), vib=(0, 0.1), noise=(0.75, 0.95))),
    'laser': (T('發射'), dict(wave=('saw', 'square', 'sine'), f0=(900, 1700), f1=(0.12, 0.35), hold=(0.03, 0.08), fall=(0.10, 0.22), step=(1, 1), vib=(0, 0), noise=(0, 0.05))),
    'powerup': (T('升級、過關'), dict(wave=('square', 'triangle'), f0=(260, 460), f1=(1.5, 2.2), hold=(0.15, 0.30), fall=(0.20, 0.40), step=(1.2, 1.5), vib=(0.02, 0.08), noise=(0, 0))),
}
PEAK = 0.6              # 最大音量：留一點空間，好幾個聲音一起播才不會破音


def params(recipe, seed):
    """種類＋編號 → 固定的一組參數"""
    r = random.Random(f'{recipe}:{int(seed)}')
    return {k: r.choice(v) if k == 'wave' else round(r.uniform(*v), 4) for k, v in RECIPES[recipe][1].items()}


def shape(kind, x):
    x %= 1.0
    return {'square': 1.0 if x < 0.5 else -1.0, 'saw': 2 * x - 1, 'triangle': 4 * abs(x - 0.5) - 1, 'sine': math.sin(2 * math.pi * x)}[kind]


def render(recipe, seed):
    """回傳 WAV 檔的內容（單聲道、16 位元、44.1 kHz）"""
    p, rnd = params(recipe, seed), random.Random(f'noise:{recipe}:{int(seed)}')
    total = p['hold'] + p['fall']
    n, phase, low, out = int(total * RATE), 0.0, 0.0, []
    for i in range(n):
        t = i / RATE; u = t / total
        hz = p['f0'] * (1 + (p['f1'] - 1) * u) * (p['step'] if t > p['hold'] else 1) * (1 + p['vib'] * math.sin(2 * math.pi * 12 * t))
        phase += hz / RATE
        low += (rnd.uniform(-1, 1) - low) * (0.6 - 0.45 * u)         # 雜音越來越悶，聽起來才像爆炸、撞擊
        amp = min(1.0, i / 90, (n - i) / 90) * (1.0 if t < p['hold'] else (1 - (t - p['hold']) / p['fall']) ** 2)       # 頭尾各淡 2 毫秒，不會有啪的一聲
        out.append(amp * ((1 - p['noise']) * shape(p['wave'], phase) + p['noise'] * low * 1.8))
    top = max(map(abs, out))
    f = io.BytesIO()
    with wave.open(f, 'wb') as w:
        w.setparams((1, 2, RATE, 0, 'NONE', ''))
        w.writeframes(b''.join(struct.pack('<h', round(v / top * PEAK * 32767)) for v in out))
    return f.getvalue()


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--recipe', choices=RECIPES, required=True); ap.add_argument('--seed', type=int, required=True); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    with open(a.out, 'wb') as f:
        f.write(render(a.recipe, a.seed))
    print(params(a.recipe, a.seed))
