"""基本功檢查：新專案的自訂檢查，掛在 flow.config.json 的 extra_checks（{python} ../checks/basics_check.py）

用法：python basics_check.py [遊戲資料夾]        不寫就用目前所在的資料夾；協調器會在遊戲資料夾裡執行它

檢查三件「遊戲做大之後才補會很痛苦」的事：
  - 文字：玩家看得到的字都放在語言表 texts/texts.csv，沒有寫死在程式、場景、資料檔裡；每一句都翻好
  - 按鍵：每個動作都綁了手把
  - 存檔：都經過 core/save_file.gd，才有版本號和備份

這支放在專案的 checks/ 裡：做遊戲時 AI 改不到（改之前會被擋下，事後也會還原）。只檢查用得到的：想改規則就改下面的 RULES，
同時改 prompt.md 的「文字、按鍵、存檔」，兩邊要一致。只看文字、不執行遊戲。只用 Python 標準函式庫。

抓不到的：先存進變數、只有一個英文單字的字（例如 var s := "Crab" 之後才 label.text = s），和畫在圖片上的字。這些由程式審查者看。
"""
import csv, io, json, os, re, sys
from pathlib import Path

sys.path.append(os.environ.get('FORGE_GATES', ''))              # 訊息的翻譯在工具裡；單獨執行這支、找不到工具時就顯示中文
try:
    from language import T
except ImportError:
    def T(text, /, **values):
        return text.format(**values) if values else text

RULES = {
    'table': 'texts/texts.csv',                                 # 語言表。設成 None 就不檢查文字
    'columns': ('zh_TW', 'zh_CN', 'en', 'ja', 'ko'),            # 表裡要有的語言，順序不拘
    'required': ('zh_TW', 'en'),                                # 一定要翻完的語言。其他的可以整欄空白；開始翻了就要翻完，不然玩家會看到兩種語言混在一起
    'gamepad': True,                                            # 每個動作都要能用手把。不支援手把的遊戲改成 False
    'no_gamepad': ('fullscreen',),                              # 不用綁手把的動作
    'save_entry': 'core/save_file.gd',                          # 唯一能寫存檔的檔案。設成 None 就不檢查
}
SKIP_DIRS = {'.godot', '.git', 'build', 'addons', 'test', 'acceptance'}       # 測試的字玩家看不到
SKIP_FILES = {'core/models.gd', 'core/model_slot.gd', 'core/sounds.gd', 'core/test_driver.gd', 'shots.json'}        # 工具放的，AI 改不到
SKIP_PATHS = ('assets/models/', 'assets/audio/')
MAX_SHOW = 40                                                   # 最多列幾項（協調器只把輸出最後一段交給開發者）

KEY = re.compile(r'[A-Z][A-Z0-9_]*')                            # 代號的寫法，例如 MENU_RESUME
SLOT = re.compile(r'\{\w*\}|%[-+0-9.*]*[sdfcoxXv%]')            # 會換成實際內容的位置：{name}、%d
EXCUSE = re.compile(r'#\s*(?:不翻|no-tr)\s*[:：]\s*\S')         # 這一行真的不是給玩家看的：在行尾寫「# 不翻：原因」，程式審查者會看原因對不對
MARKUP = re.compile(r'\[/?[a-z_]+(?:[= ][^\]]*)?\]')            # RichTextLabel 的標記：[b]、[color=red]
SENTENCE = re.compile(r"(?<![\w/.\-])[A-Za-z][A-Za-z']*[,;:]? [A-Za-z][A-Za-z']*(?![\w/\-]|\.\w)")       # 兩個以上的英文單字連在一起，多半是給人看的
SHOWN = {'text', 'tooltip_text', 'placeholder_text', 'title', 'dialog_text', 'ok_button_text', 'cancel_button_text', 'prefix', 'suffix'}          # 這些屬性會直接顯示
SHOW_CALLS = {'set_text', 'append_text', 'add_text', 'add_item', 'add_icon_item', 'add_check_item', 'add_radio_check_item', 'set_item_text', 'set_tooltip_text',
              'set_item_tooltip', 'set_placeholder', 'set_title', 'set_tab_title', 'add_tab', 'add_button', 'add_cancel_button', 'set_dialog_text', 'alert',
              'draw_string', 'draw_multiline_string', 'draw_char', 'window_set_title'}
DEV_CALLS = {'print', 'prints', 'printt', 'printraw', 'printerr', 'print_rich', 'print_verbose', 'push_error', 'push_warning', 'assert', 'load', 'preload',
             'get_node', 'get_node_or_null', 'has_node', 'find_child', 'find_children'}          # 給開發者看的，或是節點、檔案的名稱
TR_CALLS = {'tr', 'atr', 'translate'}
SEE_THROUGH = {'str', 'format', 'String'}                       # 包在這些裡面，還是會顯示出來


def words(s):
    """拿掉會換掉的位置和標記，剩下的字"""
    return MARKUP.sub(' ', SLOT.sub(' ', re.sub(r'\\[ntr]', ' ', s)))


def foreign(s):
    """有沒有英文以外的字（中文、日文、韓文、é…）"""
    return any(c.isalpha() and ord(c) > 127 for c in s)


def loose(s, shown):
    """這個字串像不像寫死的字。shown：確定會顯示出來，有任何字母就算；不確定的時候，有中日韓文或像英文句子才算"""
    s = words(s)
    return any(c.isalpha() for c in s) if shown else foreign(s) or bool(SENTENCE.search(s))


TOKEN = re.compile(r'''(?P<skip>[ \t]+|\\\r?\n|\#[^\n]*)|(?P<str>[&^$%r]?(?:"""(?:\\.|[^\\])*?"""|\'\'\'(?:\\.|[^\\])*?\'\'\'|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'))'''
                   r'''|(?P<name>@?[A-Za-z_]\w*)|(?P<num>\d[\w.]*)|(?P<nl>\n)|(?P<op>:=|==|!=|<=|>=|\+=|&&|\|\||->|.)''', re.S)


def strings(code):
    """GDScript 裡的每個字串：(行號, 內容, 種類)。種類：shown 確定會顯示、tr 是 tr() 的代號、dev 給開發者看或是名稱、other 看不出來"""
    toks, line = [], 1
    for m in TOKEN.finditer(code):
        if m.lastgroup != 'skip':
            toks.append((m.lastgroup, m[0], line))
        line += m[0].count('\n')
    out, stack, target = [], [], ''                             # stack：外面包了哪些括號；target：這一行在設定哪個屬性
    for i, (kind, s, line) in enumerate(toks):
        before, after = toks[i - 1] if i else ('nl', '', 0), toks[i + 1] if i + 1 < len(toks) else ('nl', '', 0)
        value = before[0] in ('str', 'num') or before[0] == 'name' and before[1] not in ('in', 'and', 'or', 'not', 'if', 'else', 'return', 'is', 'as', 'await', 'match') or before[1] in (')', ']', '}')
        if kind == 'nl' and not stack or s == ';':
            target = ''
        elif kind == 'op' and s in '([{':
            stack.append(('call', before[1]) if s == '(' and before[0] == 'name' and value else ('index', '') if s == '[' and value else (s, ''))
        elif kind == 'op' and s in ')]}':
            stack[-1:] = []
        elif kind == 'op' and s in ('=', ':=', '+=') and not stack:
            target = before[1]
        elif kind == 'str':
            mark = s[0] if s[0] in '&^$%r' else ''
            if mark == '%' and value:                           # "…" % "…"：這個 % 是格式化，不是節點的唯一名稱
                mark = ''
            body = s[1:] if s[0] in '&^$%r' else s
            body = body[3:-3] if body[:3] in ('"""', "'''") else body[1:-1]
            calls = [n for k, n in stack if k == 'call']
            inner = [x for x in stack if x[0] in ('call', 'index') and x[1] not in SEE_THROUGH]
            if mark and mark != 'r' or any(n in DEV_CALLS or n.startswith('@') for n in calls) or 'shader_type' in body:
                what = 'dev'
            elif calls and calls[-1] in TR_CALLS and stack[-1][0] == 'call':
                what = 'tr'
            elif before[1] in ('==', '!=') or after[1] in ('==', '!=', 'in'):             # 拿來比對的，不會顯示
                what = 'dev'
            elif stack and stack[-1][0] == '{' and after[1] == ':':     # 字典的鍵
                what = 'other'
            elif inner and inner[-1][1] in SHOW_CALLS or not inner and target in SHOWN:
                what = 'shown'
            else:
                what = 'other'
            out.append((line, body, what))
    return out


SCENE_VALUE = re.compile(r'^([\w/]+) = (.*?)(?=^[\w/]+ = |^\[|\Z)', re.M | re.S)
QUOTED = re.compile(r'"((?:[^"\\]|\\.)*)"')


def scene_strings(text):
    """場景、資源檔裡的字串：(行號, 內容, 種類)。種類跟 strings() 一樣；寫在場景裡的程式也一起看"""
    out = []
    for m in SCENE_VALUE.finditer(text):
        name, line = m[1].split('/')[-1], text.count('\n', 0, m.start()) + 1
        if m[1] == 'script/source':
            code = m[2].strip()[1:-1].replace('\\"', '"').replace('\\\\', '\\')
            out += [(line + n - 1, s, k) for n, s, k in strings(code)]
        elif not m[1].startswith('metadata/') and name not in ('editor_description', 'resource_name', 'code', 'font_names', 'bbcode_enabled'):
            for q in QUOTED.finditer(m[2]):
                if not re.search(r'(?:NodePath|ExtResource|SubResource|&)\($|&$', m[2][:q.start()]):
                    out.append((line + m[2].count('\n', 0, q.start()), q[1], 'shown' if name in SHOWN else 'other'))
    return out


def json_strings(text):
    """資料檔裡的字串（不含鍵）：敵人、道具的名稱常寫在這裡"""
    return [(text.count('\n', 0, m.start()) + 1, m[1], 'other') for m in QUOTED.finditer(text) if not re.match(r'\s*:', text[m.end():])]


def check_table(path):
    """語言表本身對不對。回傳 (代號的集合, 問題)"""
    name, bad = RULES['table'], []
    if not path.is_file():
        return set(), [T('[語言表] 找不到 {name}', name=name)]
    try:
        text = path.read_text('utf-8-sig')
    except UnicodeDecodeError:
        return set(), [T('[語言表] {name} 不是 UTF-8 編碼。用 Excel 存的話，請選「CSV UTF-8」', name=name)]
    keep = path.with_name(path.name + '.import')
    if not keep.is_file() or 'importer="keep"' not in keep.read_text('utf-8', errors='replace'):
        bad.append(T('[語言表] {name}.import 要寫 importer="keep"（照範本的樣子）：不然匯出的遊戲裡沒有語言表', name=name))
    reader = csv.reader(io.StringIO(text), strict=True)
    rows = []
    try:
        for row in reader:
            rows.append((reader.line_num, row))
    except csv.Error:
        return set(), bad + [T('[語言表] {name}:{line} 的引號沒有成對', name=name, line=reader.line_num)]
    head = [c.strip() for c in rows[0][1]] if rows else []
    miss = [c for c in RULES['columns'] if c not in head[1:]]
    if miss or len(set(head)) != len(head):
        return set(), bad + [T('[語言表] {name} 第一列要是 keys 和每一種語言，不能重複；現在少了：{miss}', name=name, miss=T('、').join(miss) or T('（沒有少，是重複）'))]
    keys, rows = {}, [(n, r) for n, r in rows[1:] if any(c.strip() for c in r)]
    begun = {i for i in range(1, len(head)) if head[i] in RULES['required'] or any(len(r) > i and r[i].strip() for _, r in rows)}
    for n, r in rows:
        if len(r) != len(head):
            bad.append(T('[語言表] {name}:{n} 有 {a} 格，應該是 {b} 格。句子裡有逗號時，整句要用引號包起來', name=name, n=n, a=len(r), b=len(head)))
            continue
        k = r[0]
        if not KEY.fullmatch(k):
            bad.append(T('[語言表] {name}:{n} 的代號「{k}」只能用大寫英文、數字、底線，例如 MENU_RESUME', name=name, n=n, k=k))
        if k in keys:
            bad.append(T('[語言表] {name}:{n} 的代號 {k} 重複了（第 {m} 行已經有）', name=name, n=n, k=k, m=keys[k]))
        keys.setdefault(k, n)
        empty = [head[i] for i in sorted(begun) if not r[i].strip()]
        if empty:
            bad.append(T('[語言表] {name}:{n} 的 {k} 還沒翻：{empty}', name=name, n=n, k=k, empty=T('、').join(empty)))
        slots = {head[i]: sorted(SLOT.findall(r[i])) for i in sorted(begun) if r[i].strip()}
        if len({tuple(v) for v in slots.values()}) > 1:
            bad.append(T('[語言表] {name}:{n} 的 {k}，每種語言的 {{…}} 或 %d 要一樣：{slots}', name=name, n=n, k=k, slots=T('；').join(f"{a} {' '.join(v) or '-'}" for a, v in slots.items())))
    if 'LANGUAGE_NAME' not in keys:
        bad.append(T('[語言表] {name} 少了 LANGUAGE_NAME（這種語言自己的名稱，選單上要用）', name=name))
    return set(keys), bad


def check_text(root, files):
    keys, bad = check_table(root / RULES['table'])
    for r, text in files.items():
        kind = Path(r).suffix
        skip = {n for n, x in enumerate(text.split('\n'), 1) if kind == '.gd' and EXCUSE.search(x)}
        found = strings(text) if kind == '.gd' else json_strings(text) if kind == '.json' else scene_strings(text)
        for line, s, what in found:
            if what == 'dev' or s in keys or line in skip:
                continue
            if what == 'tr' or what == 'shown' and KEY.fullmatch(s) and '_' in s:
                if s:
                    bad.append(T('[文字] {r}:{line} 用了代號「{s}」，語言表 {table} 裡沒有', r=r, line=line, s=s[:60], table=RULES['table']))
            elif loose(s, what == 'shown'):
                bad.append(T('[文字] {r}:{line} 寫死了「{s}」', r=r, line=line, s=re.sub(r'\s+', ' ', s)[:60]))
    return bad


ACTION = re.compile(r'^"?([\w./ -]+?)"?=\{(.*?)^\}', re.M | re.S)
RAW_KEY = re.compile(r'\bInput\s*\.\s*(is_key_pressed|is_physical_key_pressed|is_key_label_pressed|is_joy_button_pressed)\b')


def check_gamepad(root, files):
    bad, text = [], (root / 'project.godot').read_text('utf-8', errors='replace')
    m = re.search(r'^\[input\]$(.*?)(?=^\[\w+\]$|\Z)', text, re.M | re.S)
    acts = {a[1]: a[2] for a in ACTION.finditer(m[1])} if m else {}
    for a in ('ui_accept', 'ui_cancel'):
        if a not in acts:
            bad.append(T('[手把] project.godot 的 [input] 少了 {a}：Godot 內建的只有鍵盤，選單會沒辦法用手把操作。請照範本加回去', a=a))
    for a, events in acts.items():
        if a not in RULES['no_gamepad'] and 'InputEventJoypad' not in events:
            bad.append(T('[手把] project.godot 的動作「{a}」沒有綁手把（InputEventJoypadButton 或 InputEventJoypadMotion）', a=a))
    for r, code in files.items():
        for m in RAW_KEY.finditer(no_comments(code)) if r.endswith('.gd') else ():
            bad.append(T('[手把] {r}:{line} 用 Input.{m} 直接讀按鍵：請在 project.godot 加動作，再用 Input.is_action_pressed("動作")', r=r, line=code.count('\n', 0, m.start()) + 1, m=m[1]))
    return bad


WRITES = re.compile(r'\bFileAccess\s*\.\s*open\w*\s*\([^\n]*\b(?:WRITE|READ_WRITE|WRITE_READ)\b|\bResourceSaver\b|\bConfigFile\b')


def check_save(root, files):
    return [T('[存檔] {r}:{line} 自己寫檔案：存檔要用 SaveFile（{entry}），才有版本號、舊存檔升級和備份', r=r, line=code.count('\n', 0, m.start()) + 1, entry=RULES['save_entry'])
            for r, code in files.items() if r.endswith('.gd') and r != RULES['save_entry'] for m in WRITES.finditer(no_comments(code))]


def no_comments(code):
    """把註解換成空白，字串裡的 # 不算"""
    return TOKEN.sub(lambda m: ' ' * len(m[0]) if m.lastgroup == 'skip' and m[0][0] == '#' else m[0], code)


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding='utf-8')
    root = Path(sys.argv[1] if len(sys.argv) > 1 else '.').resolve()
    if not (root / 'project.godot').is_file():
        print(T('基本功檢查：{root} 不是 Godot 專案（沒有 project.godot）', root=root), file=sys.stderr)
        return 2
    files = {}
    for d, dirs, names in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
        for n in sorted(names):
            r = (Path(d) / n).relative_to(root).as_posix()
            if Path(n).suffix in ('.gd', '.tscn', '.tres', '.json') and r not in SKIP_FILES and not r.startswith(SKIP_PATHS):
                text = (Path(d) / n).read_text('utf-8', errors='replace')
                files[r] = text
    problems = [p for on, check in ((RULES['table'], check_text), (RULES['gamepad'], check_gamepad), (RULES['save_entry'], check_save)) if on for p in check(root, files)]
    problems = list(dict.fromkeys(problems))
    if problems:
        print(T('基本功檢查不通過（{count} 項）：', count=len(problems)))
        for p in problems[:MAX_SHOW]:
            print('- ' + p)
        if len(problems) > MAX_SHOW:
            print(T('- ……還有 {x} 項沒列出', x=len(problems) - MAX_SHOW))
        if RULES['table']:
            print(T('玩家看得到的字要放進語言表 {table}，程式和場景改用代號，例如 tr("MENU_RESUME")。給開發者看的訊息用 push_warning 或 print；其他真的不用翻的，在那一行最後寫「# 不翻：原因」', table=RULES['table']))
        print(T('（規則在 checks/basics_check.py 開頭的 RULES）'))
        return 1
    print(T('基本功檢查通過（掃描 {count} 個檔案）', count=len(files)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
