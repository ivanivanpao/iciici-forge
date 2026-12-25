"""照 person.json 產生寫實的人物（指令 person 用）。

  python gates/person.py --out <資料夾> [--recipe <person.json>]

有 --recipe：產生 <out>/high.blend 和 <out>/person.json（大小、用到的素材和授權）。沒有：把可以選的素材列進 <out>/list.json。
"""
import argparse, json
from pathlib import Path
from language import T
from model_gate import run_blender

FILE = 'person.json'
# 新增寫實角色時的範本。素材的名稱是官方 CC0 素材包裡的
START = {'gender': 'male', 'age': 25, 'height': 1.72, 'muscle': 0.55, 'weight': 0.5, 'race': {'asian': 1}, 'skin': 'young_asian_male', 'eye_color': 'brownlight',
         'hair': 'short04', 'eyebrows': 'eyebrow001', 'eyelashes': 'eyelashes01', 'clothes': ['male_casualsuit05', 'shoes06']}


def recipe_problems(r):
    """person.json 寫錯的地方。素材的名稱要進 Blender 才查得到"""
    if not isinstance(r, dict):
        return [T('{file} 最外層要是物件 {{…}}', file=FILE)]
    bad = [T('{file} 缺少 {k}', file=FILE, k=k) for k in START if k not in r] + [T('{file} 沒有「{k}」這一項，可以寫的是 {start}', file=FILE, k=k, start=T('、').join(START)) for k in r if k not in START]
    if bad:
        return bad
    num = lambda v, a, b: isinstance(v, (int, float)) and not isinstance(v, bool) and a <= v <= b
    text = lambda v: isinstance(v, str) and v.strip()
    rules = (('gender', r['gender'] in ('male', 'female'), T('只能寫 male（男）或 female（女）')), ('age', num(r['age'], 18, 90), T('要是 18 到 90（素材的衣服是大人的尺寸）')),
             ('height', num(r['height'], 1.4, 2.1), T('是身高，要是 1.4 到 2.1 公尺')), ('muscle', num(r['muscle'], 0, 1), T('要是 0 到 1（0.5 是普通）')), ('weight', num(r['weight'], 0, 1), T('要是 0 到 1（0.5 是普通）')),
             ('race', isinstance(r['race'], dict) and r['race'] and set(r['race']) <= {'asian', 'caucasian', 'african'} and all(num(v, 0, 1) for v in r['race'].values()) and sum(r['race'].values()) > 0,
              T('是臉型的比例，例如 {"asian": 1} 或 {"asian": 0.5, "caucasian": 0.5}，可以寫 asian、caucasian、african')),
             ('skin', text(r['skin']), T('要寫一種皮膚的名稱')), ('clothes', isinstance(r['clothes'], list) and r['clothes'] and all(map(text, r['clothes'])), T('要是名稱的清單，至少一件')),
             *((k, r[k] is None or text(r[k]), T('要寫名稱，不要的話寫 null')) for k in ('hair', 'eyebrows', 'eyelashes', 'eye_color')))
    return [T('{file} 的 {k} {why}', file=FILE, k=k, why=why) for k, ok, why in rules if not ok]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True); ap.add_argument('--recipe')
    a = ap.parse_args()
    out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    args = [out / 'person.json', Path(a.recipe).resolve(), out / 'high.blend'] if a.recipe else [out / 'list.json']
    errors = run_blender('person.py', args, out / 'person.log', 'PERSON', T('產生人物'))
    errors = [e.partition('PERSON_FAIL ')[2] for e in errors if 'PERSON_FAIL ' in e] or errors          # 說得出原因的，只留那一句
    (out / 'errors.json').write_text(json.dumps(errors, ensure_ascii=False), 'utf-8')
    return 1 if errors else 0


if __name__ == '__main__':
    raise SystemExit(main())
