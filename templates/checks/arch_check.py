"""架構檢查：專案的自訂檢查，掛在 flow.config.json 的 extra_checks（{python} ../checks/arch_check.py）

用法：python arch_check.py [遊戲資料夾]        不寫就用目前所在的資料夾；協調器會在遊戲資料夾裡執行它

只檢查「結構規則」：模型從哪裡拿、資料夾之間的依賴方向、循環引用、Autoload、測試結果有沒有被冒充。
刻意不限制檔案行數：遊戲變大程式一定變多，行數設上限只會逼 AI 亂拆檔案。檔案是不是太雜，交給程式審查者判斷。

這支放在專案的 checks/ 裡：做遊戲時 AI 改不到（改之前會被擋下，事後也會還原），它沒辦法靠改規則過關。
想改架構：同時改下面的 RULES 和 prompt.md 的「程式架構」，兩邊要一致。只用 Python 標準函式庫。
"""
import os, re, sys
from pathlib import Path

sys.path.append(os.environ.get('FORGE_GATES', ''))              # 訊息的翻譯在工具裡；單獨執行這支、找不到工具時就顯示中文
try:
    from language import T
except ImportError:
    def T(text, /, **values):
        return text.format(**values) if values else text

RULES = {
    # 分層：左邊資料夾裡的檔案，不准引用右邊這些資料夾
    'forbid': {'core': ('entities', 'systems', 'ui'), 'entities': ('systems', 'ui'), 'systems': ('ui',)},
    'no_cycles': True,                            # 腳本之間不准循環引用（A preload B，B 又 preload A）
    'models_entry': 'core/models.gd',             # 唯一能寫出 assets/models/ 的檔案；其他地方用 ModelSlot 或 Models.create("名稱")
    # 允許的 Autoload（全域都拿得到的節點）和它指向的檔案；要新增的話由你加在這裡
    'autoloads': {'Models': 'core/models.gd', 'TestDriver': 'core/test_driver.gd'},
    'optional_autoloads': {'Sounds': 'core/sounds.gd'},       # 可以有、也可以沒有：有音效功能的遊戲才有
    'result_marker': 'core/test_driver.gd',       # 唯一能印出測試結果標記的檔案，避免遊戲程式自己印「測試通過」
}
SKIP_DIRS = {'.godot', '.git', 'build', 'addons'}
SKIP_PATHS = ('assets/models/', 'assets/audio/', 'acceptance/')    # 模型、音效由工具放進來；acceptance/ 是你寫的驗收情境，不受這份規則限制
TEXT_EXTS = ('.gd', '.tscn', '.tres', '.godot', '.cfg', '.gdshader', '.json')
MAX_SHOW = 40                                     # 最多列幾項（協調器只把輸出最後一段交給開發者）

STR = r'''(?:"((?:[^"\\\n]|\\.)*)"|'((?:[^'\\\n]|\\.)*)')'''
REF_RE = re.compile(r'(?<![\w.])(?:(?:preload|load)\s*\(\s*|extends\s+)' + STR)
CLASS_RE = re.compile(r'^\s*(?:@\w+(?:\([^)]*\))?\s*)*class_name\s+(\w+)', re.M)
AUTOLOAD_RE = re.compile(r'^\s*(\w+)\s*=\s*"\*?([^"]+)"', re.M)


def strip_gd(text, strings=False):
    """把 GDScript 的註解換成空白（strings=True 時連字串內容也清掉），保留換行，行號才對得上"""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '#':
            while i < n and text[i] != '\n':
                out.append(' '); i += 1
        elif c in '"\'':
            q = c * 3 if text.startswith(c * 3, i) else c
            j = i + len(q)
            while j < n and not text.startswith(q, j) and not (len(q) == 1 and text[j] == '\n'):
                j += 2 if text[j] == '\\' else 1
            j = min(n, j + (len(q) if text.startswith(q, j) else 0))
            seg = text[i:j]
            out.append(re.sub(r'[^\n]', ' ', seg) if strings else seg); i = j
        else:
            out.append(c); i += 1
    return ''.join(out)


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding='utf-8')
    root = Path(sys.argv[1] if len(sys.argv) > 1 else '.').resolve()
    if not (root / 'project.godot').is_file():
        print(T('架構檢查：{root} 不是 Godot 專案（沒有 project.godot）', root=root), file=sys.stderr)
        return 2
    texts = {}                                    # 相對路徑 → 內容（註解已去掉）
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            p = Path(dirpath) / f
            r = p.relative_to(root).as_posix()
            if p.suffix in TEXT_EXTS and not r.startswith(SKIP_PATHS):
                t = p.read_text('utf-8', errors='replace')
                texts[r] = strip_gd(t) if p.suffix == '.gd' else t
    # Godot 也可以用 uid://… 引用檔案：先換回實際路徑，下面每一條規則才繞不過去（只換同一行的文字，行號不變）
    uids = {}
    for p in root.rglob('*.uid'):
        uids[p.read_text('utf-8', errors='replace').strip()] = p.relative_to(root).as_posix()[:-4]
    for p in root.rglob('*.import'):
        for u in re.findall(r'^uid="(uid://\w+)"', p.read_text('utf-8', errors='replace'), re.M):
            uids[u] = p.relative_to(root).as_posix()[:-7]
    for r, t in texts.items():
        for u in re.findall(r'^\[gd_(?:scene|resource)[^\]]*\buid="(uid://\w+)"', t):
            uids[u] = r
    texts = {r: re.sub(r'uid://\w+', lambda m: 'res://' + uids[m[0]] if m[0] in uids else m[0], t) for r, t in texts.items()}
    problems = []
    line = lambda text, i: text.count('\n', 0, i) + 1
    layer = lambda r: r.split('/')[0] if '/' in r else ''
    forbidden = lambda a, b: layer(b) in RULES['forbid'].get(layer(a), ())

    # Autoload 只能是清單裡的
    al = re.search(r'^\[autoload\](.*?)(?=^\[|\Z)', texts.get('project.godot', ''), re.M | re.S)
    autoloads = dict(AUTOLOAD_RE.findall(al[1])) if al else {}
    autoloads = {n: p.replace('res://', '') for n, p in autoloads.items()}
    for name, target in RULES['autoloads'].items():
        if autoloads.get(name) != target:
            problems.append(T('[Autoload] project.godot 的 Autoload「{name}」要指向 res://{target}，現在是 {name2}。關卡靠它執行測試，不能改', name=name, target=target, name2=autoloads.get(name) or T('沒有設定')))
    allowed = {**RULES['autoloads'], **RULES['optional_autoloads']}
    for name, target in autoloads.items():
        if allowed.get(name) != target and name not in RULES['autoloads']:
            problems.append(T('[Autoload] project.godot 新增了 Autoload「{name}」：只允許 {allowed}。請改用 signal 或由 main.gd 把物件傳進去；真的需要時，請在報告裡說明，由人類加進 checks/arch_check.py', name=name, allowed=T('、').join(allowed)))
    # 用名稱就能引用的東西：class_name 和 Autoload
    named = dict(autoloads)
    code_only = {}
    for r, t in texts.items():
        if r.endswith('.gd'):
            code_only[r] = strip_gd(t, strings=True)
            named.update({m: r for m in CLASS_RE.findall(code_only[r])})

    graph = {r: [] for r in code_only}
    for r, t in texts.items():
        for m in re.finditer(r'assets[/\\]+models', t):
            if r != RULES['models_entry']:
                problems.append(T('[模型] {r}:{t} 直接寫了 assets/models：場景請放 ModelSlot 節點，程式請用 Models.create("名稱")', r=r, t=line(t, m.start())))
        for m in re.finditer(r'RESULT\s+checks|All tests passed', t):
            if r != RULES['result_marker']:
                problems.append(T('[測試標記] {r}:{t} 出現測試結果的標記「{m}」：只有 {result_marker} 可以印', r=r, t=line(t, m.start()), m=m[0], result_marker=RULES['result_marker']))
        for m in re.finditer(r'res://([^"\'\s:]+)', t):          # 任何地方寫出的路徑都看得出依賴方向，場景檔也算
            if forbidden(r, m[1]):
                problems.append(T('[分層] {r}:{t} 引用了 {m}：{r2}/ 不能引用 {m2}/（依賴方向見 prompt.md 的「程式架構」）', r=r, t=line(t, m.start()), m=m[1], r2=layer(r), m2=layer(m[1])))
        if r not in code_only:
            continue
        for m in REF_RE.finditer(t):
            spec = m[1] if m[1] is not None else m[2]
            if '://' in spec and not spec.startswith('res://'):
                continue
            target = spec[6:] if spec.startswith('res://') else os.path.normpath((Path(r).parent / spec).as_posix()).replace('\\', '/')
            if not spec.startswith('res://') and forbidden(r, target):
                problems.append(T('[分層] {r}:{t} 引用了 {target}：{r2}/ 不能引用 {target2}/（依賴方向見 prompt.md 的「程式架構」）', r=r, t=line(t, m.start()), target=target, r2=layer(r), target2=layer(target)))
            if target in graph:
                graph[r].append(target)
        for m in re.finditer(r'(?<![\w.])[A-Za-z_]\w*', code_only[r]):
            target = named.get(m[0])
            if target and target != r and forbidden(r, target):
                problems.append(T('[分層] {r}:{t} 用到 {m}（{target}）：{r2}/ 不能引用 {target2}/（依賴方向見 prompt.md 的「程式架構」）', r=r, t=line(t, m.start()), m=m[0], target=target, r2=layer(r), target2=layer(target)))
        m = re.search(r'^\s*(?:class_name\s+\w+\s+)?extends\s+(\w+)', code_only[r], re.M)
        if m and named.get(m[1]) in graph:
            graph[r].append(named[m[1]])

    if RULES['no_cycles']:                        # 深度優先走訪，遇到「還在走訪路徑上」的檔案就是一個環；同一組檔案只報一次
        state, seen = {}, set()
        for start in graph:
            if state.get(start):
                continue
            stack, path = [(start, iter(graph[start]))], [start]
            state[start] = 1
            while stack:
                u, it = stack[-1]
                v = next(it, None)
                if v is None:
                    state[u] = 2; stack.pop(); path.pop()
                elif state.get(v) == 1:
                    cyc = path[path.index(v):]
                    if frozenset(cyc) not in seen:
                        seen.add(frozenset(cyc))
                        problems.append(T('[循環引用] ') + ' → '.join([*cyc, cyc[0]]) + T('：把共用的部分抽到下層，或改用 signal 溝通'))
                elif not state.get(v):
                    state[v] = 1; stack.append((v, iter(graph[v]))); path.append(v)

    problems = list(dict.fromkeys(problems))      # 同一行被兩種寫法抓到時只留一筆
    if problems:
        print(T('架構檢查不通過（{count} 項）：', count=len(problems)))
        for p in problems[:MAX_SHOW]:
            print('- ' + p)
        if len(problems) > MAX_SHOW:
            print(T('- ……還有 {x} 項沒列出', x=len(problems) - MAX_SHOW))
        print(T('（規則在 checks/arch_check.py 開頭的 RULES）'))
        return 1
    print(T('架構檢查通過（掃描 {count} 個檔案）', count=len(texts)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
