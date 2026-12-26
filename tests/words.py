"""找出所有給人看的句子，跟 lang/ 的翻譯比對。改了句子、加了新的語言之後執行：

  .venv\\Scripts\\python.exe tests/words.py          列出少翻的、用不到的、{…} 對不起來的，並更新 install.ps1 裡帶著的那一份
  .venv\\Scripts\\python.exe tests/words.py ja       lang/ja.json 還沒有的話，先開一個只有原文的空檔案

test_language.py 用同一套來檢查，少翻一句就不會過。
"""
import ast, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / 'gates')]
import language as L

# 原文裡會變的部分（T(變數)），掃程式看不到，要列在這裡。大多是檔案裡的資料，直接從那裡讀
CHINESE = re.compile('[\u3000-\u9fff\uff00-\uffef]')            # 中文字和全形的標點
SEVERITY = ('高', '中', '低')
SOFT_TEXT = ('what', 'about', 'less', 'only', 'note', 'help', 'change')


# ---------- 從每種檔案抓出原文 ----------
def python_words(text):
    """T('…')。同一個檔案裡 T(變數) 的變數如果是寫死的清單，原文要另外列（見 data_words）"""
    return [x.args[0].value for x in ast.walk(ast.parse(text)) if isinstance(x, ast.Call) and getattr(x.func, 'id', getattr(x.func, 'attr', '')) == 'T' and x.args and isinstance(x.args[0], ast.Constant) and isinstance(x.args[0].value, str)]


def _script(s, i, inside=False):
    """切 JavaScript：[('code', 文字) | ('str', 原樣) | ('tpl', [文字, 運算式, 文字, …])]。inside 時切到對應的 } 為止"""
    out, buf, depth = [], '', 0

    def flush():
        nonlocal buf
        if buf:
            out.append(('code', buf)); buf = ''
    while i < len(s):
        c = s[i]
        if s.startswith('//', i) or s.startswith('/*', i):
            j = s.find('\n', i) if s[i + 1] == '/' else s.index('*/', i) + 2
            i = len(s) if j < 0 else j; continue
        if c in '\'"':
            j = i + 1
            while s[j] != c:
                j += 2 if s[j] == '\\' else 1
            flush(); out.append(('str', s[i:j + 1])); i = j + 1; continue
        if c == '`':
            flush(); parts, text = [], ''; i += 1
            while s[i] != '`':
                if s[i] == '\\':
                    text += s[i:i + 2]; i += 2
                elif s.startswith('${', i):
                    j = _script(s, i + 2, True)[1]; parts += [text, s[i + 2:j]]; text = ''; i = j + 1
                else:
                    text += s[i]; i += 1
            out.append(('tpl', parts + [text])); i += 1; continue
        if c == '/' and ((buf.rstrip() or ('x' if out else ''))[-1:] in '(,=:[!&|?{};+' or re.search(r'\breturn\s*$', buf)):      # 正規表示式，不是除號
            j, group = i + 1, False
            while s[j] != '/' or group:
                if s[j] == '\\':
                    j += 1
                group = s[j] == '[' or group and s[j] != ']'
                j += 1
            buf += '/x/'; i = j + 1; continue
        if inside and c == '}':
            if not depth:
                break
            depth -= 1
        depth += inside and c == '{'
        buf += c; i += 1
    flush()
    return out, i


def script_words(s):
    """網頁裡的 T('…') 和 T`…${x}…`（變數依序寫成 {0}、{1}）"""
    def plain(x):
        return re.sub(r'\\(u([0-9a-fA-F]{4})|.)', lambda m: chr(int(m[2], 16)) if m[2] else {'n': '\n', 't': '\t'}.get(m[1], m[1]), x, flags=re.S)
    out, toks = [], _script(s, 0)[0]
    for n, (kind, v) in enumerate(toks):
        before = toks[n - 1][1] if n and toks[n - 1][0] == 'code' else ''
        if kind == 'str' and re.search(r'(?<![\w$.])T\($', before):
            out.append(plain(v[1:-1]))
        if kind == 'tpl':
            if re.search(r'(?<![\w$.])T$', before):
                out.append(plain(''.join(x if i % 2 == 0 else f'{{{i // 2}}}' for i, x in enumerate(v))))
            for x in v[1::2]:
                out += script_words(x)
    return out


def html_script(html):
    """網頁裡的程式：最後那一段 <script>，和寫在按鈕上的「onclick=…」"""
    a, b = html.rindex('<script>') + 8, html.rindex('</script>')
    return html[a:b] + ';' + ';'.join(re.findall(r'\son[a-z]+="([^"]*)"', html[:a]))


def html_words(html):
    return [html[x:y] for x, y in L.sentences(html)] + script_words(html_script(html))


def installer_words(text):
    """install.ps1 的 T '…' 和 T "…"（只有 `n 要換行才用雙引號）"""
    out = []
    for one, two in re.findall(r"""(?<![\w-])T (?:'((?:[^']|'')*)'|"((?:[^"`]|`.)*)")""", text):
        out.append(one.replace("''", "'") if one else two.replace('`n', '\n').replace('`"', '"').replace('`$', '$').replace('``', '`'))
    return out


def data_words():
    """寫在資料檔裡、顯示時才翻的：release.json 的軟體說明和「能做什麼」、風格的名稱和建議、嚴重度"""
    out, info = list(SEVERITY), json.loads((ROOT / 'release.json').read_text('utf-8'))

    def walk(x):
        for k, v in x.items():
            out.extend([v] if k in SOFT_TEXT and v else [])
            if isinstance(v, dict):
                walk(v)
    for t in [*info['tools'], info['claude']]:
        walk(t)
    out += [j['name'] for j in info['jobs']]
    text = (ROOT / 'agents/model-styles.md').read_text('utf-8')
    out += re.findall(r'^## \S+ (.+)$', text, re.M)
    out += [m.strip() for m in re.findall(r'^### (?:角色)?建議\n(.*?)(?=^#|\Z)', text, re.M | re.S)]
    return out


def soft_words():
    """安裝視窗自己也要用的資料檔文字"""
    n = data_words(); return n[len(SEVERITY):n.index('建立專案')]


def words():
    """{原文: 在哪個檔案}"""
    out = {}
    files = ['orchestrator.py', 'update.py', 'templates/checks/arch_check.py', 'templates/checks/basics_check.py', *(str(f.relative_to(ROOT)) for d in ('gui', 'gates') for f in sorted((ROOT / d).rglob('*.py')))]
    got = {f: python_words((ROOT / f).read_text('utf-8')) for f in files}
    got['gui/index.html'] = html_words((ROOT / 'gui/index.html').read_text('utf-8'))
    for f in sorted((ROOT / 'gates/godot_lab').glob('*.gd')):
        got[f'gates/godot_lab/{f.name}'] = re.findall(r'_t\("([^"]*)"\)', f.read_text('utf-8'))
    got['install.ps1'] = installer_words((ROOT / 'install.ps1').read_text('utf-8-sig'))
    got['release.json、agents/model-styles.md'] = data_words()
    for f, w in got.items():
        for k in w:
            if CHINESE.search(k):
                out.setdefault(k, f)
    return out


# ---------- 比對 ----------
def names(s):
    return sorted(re.findall(r'\{[A-Za-z_0-9][^{}\s"]*\}', s.replace('{{', '').replace('}}', '')))


def problems(code, need=None):
    """一種語言的問題，一行一個"""
    need = need or words()
    got = json.loads((L.FOLDER / f'{code}.json').read_text('utf-8'))
    out = [] if got.get('_name') else ['少了 "_name"（選單上顯示的語言名稱）']
    out += [f'少翻（{f}）：{k}' for k, f in need.items() if not got.get(k)]
    out += [f'用不到了：{k}' for k in got if k != '_name' and k not in need]
    for k, v in got.items():
        if k in need and v:
            if names(k) != names(v):
                out.append(f'{{…}} 對不起來：{k} → {v}')
            if any(k.count(x) != v.count(x) for x in ('\n', '<b>', '<br>', '<code>', '%d')):
                out.append(f'換行或標籤的數量不同：{k} → {v}')
    return [x.replace('\n', '⏎') for x in out]


# ---------- install.ps1 帶著的那一份 ----------
START, END = "$translations = @'\n", "\n'@ | ConvertFrom-Json"


def installer(text):
    """install.ps1 該有的內容：把用得到的句子從 lang/ 抄進去"""
    text = text.replace('\r\n', '\n')
    need = dict.fromkeys(k for k in installer_words(text) + soft_words() if CHINESE.search(k))
    data = {}
    for f in sorted(L.FOLDER.glob('*.json')):
        got = json.loads(f.read_text('utf-8')); data[f.stem] = {'_name': got['_name']} | {k: got[k] for k in need if got.get(k)}
    a = text.index(START) + len(START); b = text.index(END, a)
    return (text[:a] + json.dumps(data, ensure_ascii=False, indent=1) + text[b:]).replace('\n', '\r\n')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    need = words()
    for code in sys.argv[1:]:
        f = L.FOLDER / f'{code}.json'
        if not f.exists():
            f.write_text(json.dumps({'_name': code} | dict.fromkeys(need, ''), ensure_ascii=False, indent=1) + '\n', 'utf-8', newline='\n')
            print(f'開好了 {f}：把每一句的翻譯填在冒號後面')
    bad = 0
    for f in sorted(L.FOLDER.glob('*.json')):
        p = problems(f.stem, need); bad += len(p)
        print(f'{f.stem}：{len(need)} 句，{len(p)} 個問題', *p, sep='\n  ')
    f = ROOT / 'install.ps1'; old = f.read_text('utf-8-sig'); new = installer(old)
    if new.replace('\r\n', '\n') != old:
        f.write_text(new, 'utf-8-sig', newline=''); print('install.ps1 裡的翻譯更新了')
    sys.exit(bool(bad))
