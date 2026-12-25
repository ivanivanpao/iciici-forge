"""畫面和訊息的語言。所有給人看的文字都經過這裡的 T()

  - 程式裡直接寫中文：T('找不到 {name}', name=x)。中文就是原文，也是查翻譯用的鍵
  - 其他語言一種一個檔案，放在 lang/，例如 lang/en.json：{"_name": "English", "找不到 {name}": "Can't find {name}"}
    要加一種語言，複製 en.json 改名（例如 ja.json）翻完就好，不用改程式
  - 沒有翻到的句子會照原文顯示中文，不會出錯。少翻、多翻、{…} 對不起來，tests/test_language.py 會抓出來
  - 給 AI 看的提示詞、程式拿來判斷的字（嚴重度「高／中／低」、還沒填的【】、「量到：」）不翻，不要包 T()

選了什麼語言記在 %LOCALAPPDATA%/iciici-forge/language.txt（不放在工具資料夾：AI 工作時那裡的檔案一變就會被當成偷改）。
沒選過就看 Windows 用什麼語言。環境變數 FORGE_LANG 優先，介面用它告訴自己開的程式。
"""
import json, os, re
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / 'lang'
SAVED = Path(os.environ.get('FORGE_LANG_FILE') or Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'iciici-forge' / 'language.txt')      # install.ps1 也寫這個檔案
HOME = 'zh-Hant'                                         # 程式裡寫的原文
code, words = HOME, {}


def languages():
    """可以選的語言：{代號: 名稱}"""
    out = {HOME: '繁體中文'}
    for f in sorted(FOLDER.glob('*.json')):
        try:
            out[f.stem] = json.loads(f.read_text('utf-8'))['_name']
        except (OSError, ValueError, KeyError):          # 改壞的語言檔不列出來，不影響其他語言
            pass
    return out


def windows():
    """Windows 顯示用的語言，例如 'zh-TW'、'en-US'；不是 Windows 就看 LANG"""
    if os.name != 'nt':
        return os.environ.get('LANG', '').replace('_', '-')
    import ctypes
    b = ctypes.create_unicode_buffer(85)
    ctypes.windll.kernel32.LCIDToLocaleName(ctypes.windll.kernel32.GetUserDefaultUILanguage(), b, 85, 0)
    return b.value


def pick(name, have):
    """'zh-TW' → 'zh-Hant'、'en-US' → 'en'；沒有那種語言就用英文"""
    if name in have:
        return name
    short = name.split('-')[0].lower()
    return HOME if short == 'zh' else next((c for c in have if c.split('-')[0].lower() == short), 'en' if 'en' in have else HOME)


def current():
    """現在該用哪一種"""
    have = languages()
    for get in (lambda: os.environ.get('FORGE_LANG'), lambda: SAVED.read_text('utf-8').strip()):
        try:
            c = get()
        except (OSError, ValueError):
            c = None
        if c in have:
            return c
    return pick(windows(), have)


def use(c):
    """換成這種語言（只影響這個程式）"""
    global code, words
    code = c if c in languages() else HOME
    words = {} if code == HOME else json.loads((FOLDER / f'{code}.json').read_text('utf-8'))


def save(c):
    """記住使用者選的語言，下次打開也用它"""
    SAVED.parent.mkdir(parents=True, exist_ok=True)
    SAVED.write_text(c, 'utf-8')


def T(text, /, **values):
    """把中文原文換成現在的語言，再填進 {…}"""
    s = words.get(text) or text
    if not values:
        return s
    try:
        return s.format(**values)
    except (KeyError, IndexError, ValueError):           # 翻譯的 {…} 寫錯了：用原文，訊息不能不見
        return text.format(**values)


# ---------- 網頁 ----------
HAN = re.compile('[\u4e00-\u9fff，。、；：（）「」！？]')
TAG = r'<(?:"[^"]*"|[^">])*>'
INLINE = re.compile(r'</?(?:b|i|code|kbd|a|br)\b(?:"[^"]*"|[^">])*>')              # 夾在句子中間的標籤：跟著句子一起翻，不從中間切開


def sentences(html):
    """找出網頁裡給人看的中文：[(開始, 結束)]。一段文字算一句，標籤的 title、placeholder、aria-label、alt、label 也算"""
    out, run = [], []

    def close():
        a, b = (run[0][0], run[-1][1]) if run else (0, 0)
        run.clear()
        while True:                                      # 去掉頭尾的空白，和把整句包起來的標籤
            s = html[a:b]
            m = re.match(r'(\s*)(?:<(b|i|code|kbd|a)\b(?:"[^"]*"|[^">])*>)?', s)
            if m[2] and re.search(rf'</{m[2]}>\s*$', s) and s.count(f'<{m[2]}') == 1:
                a, b = a + m.end(), a + s.rindex(f'</{m[2]}>')
                continue
            a, b = a + len(s) - len(s.lstrip()), a + len(s.rstrip())
            break
        if HAN.search(re.sub(TAG, '', html[a:b])):
            out.append((a, b))

    for m in re.finditer(r'<!--.*?-->|<(script|style)\b.*?</\1>|<(?:"[^"]*"|[^">])*>|[^<]+', html, re.S):
        if m[0][0] == '<' and not INLINE.fullmatch(m[0]):
            close()
            out += [] if m[1] or m[0].startswith('<!') else [m2.span(1) for m2 in ATTR.finditer(html, *m.span()) if HAN.search(m2[1])]
        else:
            run.append(m.span())
    close()
    return sorted(out)


ATTR = re.compile(r'\b(?:title|placeholder|aria-label|alt|label)="([^"]*)"')


def page(html):
    """把網頁裡寫死的中文換成現在的語言。<script> 裡的字由網頁自己的 T() 換"""
    if code == HOME:
        return html
    for a, b in reversed(sentences(html)):
        html = html[:a] + T(html[a:b]) + html[b:]
    return html


def template(path):
    """範本檔案的這種語言的版本：templates/TASK.md → templates/en/TASK.md；沒有就用原本的"""
    path = Path(path); root = next(p for p in path.parents if p.name == 'templates')
    p = root / code / path.relative_to(root)
    return p if code != HOME and p.is_file() else path


use(current())
