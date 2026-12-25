"""
改檔守門員（Claude Code 的 PreToolUse hook）

AI 開發者每次要用 Edit／Write 這類工具改檔、或用 Bash 執行指令「之前」，Claude Code 會先執行這支程式，問「可不可以」。
  - 結束碼 0：放行
  - 結束碼 2：擋下；印到 stderr 的文字會直接回給 AI，它當場就知道要換做法

規則由協調器（orchestrator.py 的 run_agent）放在環境變數 FLOW_GUARD_RULES（JSON 字串）：
  allow_files：可以改的檔案（完整路徑）
  allow_dirs ：這些資料夾裡的檔案都可以改
  deny_files ：就算在 allow_dirs 裡也不能改的檔案（例如遊戲資料夾裡的鏡頭清單）
  deny_dirs  ：就算在 allow_dirs 裡，這些資料夾裡的檔案也都不能改（例如驗收情境 acceptance/）
  hint       ：被擋下時告訴 AI 它能改什麼
  commands   ：一字不差就放行的指令（自己檢查用的那一個）
  scope      ：照開發計畫做時才有，這個任務可以動的檔案（寫法見 in_scope，從 allow_dirs 算起）；不在裡面的也不能改

指令只管 git：允許清單寫的是「git diff 開頭都可以」，但 git diff、git log 加上 --output 就能把內容寫進任何檔案，
所以有用到 git 的指令，要是單純的 git status／diff／log 才放行。其他指令能不能跑，照 Claude Code 自己的允許清單。

注意：
  - 這支程式自己出錯（沒有規則、讀不懂輸入）時一律擋下（拿不準就不放行）。
  - 它只擋得到 Claude 的改檔工具，擋不到其他寫檔方式（例如遊戲腳本執行時自己寫檔），
    所以協調器「做完後比對、還原」的機制（Protect）仍然保留，當最後一道防線。
"""
import json, os, re, shlex, sys
from language import T


def norm(p, base=None):
    """轉成可以直接比較的完整路徑：相對路徑以 base 為起點、解開 .. 與捷徑、Windows 不分大小寫"""
    if base and not os.path.isabs(p):
        p = os.path.join(base, p)
    return os.path.normcase(os.path.realpath(p))


def inside(p, d):
    """p 是否在資料夾 d 裡面（兩者都要先經過 norm）"""
    try:
        return os.path.commonpath([p, d]) == d
    except ValueError:                   # 不同磁碟機（例如 C: 與 D:）沒有共同路徑
        return False


def in_scope(path, patterns):
    """path（相對路徑，用 /）符不符合其中一條寫法，不分大小寫。寫法：
    main.gd 一個檔案；systems/crab 或 systems/crab/ 整個資料夾；data/*.json 那一層的 .json；systems/** 底下全部"""
    path = path.replace('\\', '/').lower()
    for p in patterns:
        p = p.lower().rstrip('/')
        r = ''.join({'**/': '(?:.*/)?', '**': '.*', '*': '[^/]*', '?': '[^/]'}.get(x) or re.escape(x) for x in re.findall(r'\*\*/|\*\*|\*|\?|[^*?]+', p))
        if re.fullmatch(r + ('' if re.search(r'[*?]', p.rsplit('/', 1)[-1]) else r'(?:/.*)?'), path):
            return True
    return False


def allowed(path, rules):
    if path in {norm(f) for f in rules.get('deny_files', [])} or any(inside(path, norm(d)) for d in rules.get('deny_dirs', [])):
        return False
    if path in {norm(f) for f in rules.get('allow_files', [])}:
        return True
    base = next((norm(d) for d in rules.get('allow_dirs', []) if inside(path, norm(d))), None)
    return base is not None and (not rules.get('scope') or in_scope(os.path.relpath(path, base), rules['scope']))


GIT_WORD = re.compile(r'''(?:^|[\s;&|(/\\"'])git(?:\.exe)?(?=$|[\s"'])''', re.I)     # 指令裡有沒有用到 git（.git/ 這種路徑不算）
GIT_READ = re.compile(r'''git (?:status|diff|log)(?: [\w ./:=@^~,+%"'-]*)?''')           # 只准這些字元：萬用字元、變數、括號、反斜線都可能變出別的參數


def git_read_only(cmd):
    """有用到 git 的指令是不是單純在看東西。可以用 | && ; 接別的指令，但不能把輸出存成檔案"""
    cmd = re.sub(r'\s2>(?:&1|/dev/null)(?=\s|$)', '', cmd)
    if '>' in cmd:
        return False
    for part in re.split(r'&&|\|\||[;|]', cmd):
        if not GIT_WORD.search(part):
            continue
        if not GIT_READ.fullmatch(part.strip()):
            return False
        try:
            words = shlex.split(part)
        except ValueError:                                   # 引號沒有成對
            return False
        if any(w.startswith('--ou') for w in words):         # git 接受縮寫，--outpu=x 也算 --output=x
            return False
    return True


def block(msg):
    print(msg, file=sys.stderr)
    return 2


def main():
    sys.stderr.reconfigure(encoding='utf-8')            # 錯誤訊息有中文；Windows 預設編碼不是 UTF-8
    try:
        rules = json.loads(os.environ['FLOW_GUARD_RULES'])
        data = json.loads(sys.stdin.buffer.read().decode('utf-8-sig'))   # Claude Code 從標準輸入傳 JSON 進來（utf-8-sig：開頭有 BOM 也讀得懂）
        ti = data.get('tool_input') or {}
        cmd = ti.get('command')
        if cmd is not None:                                          # 執行指令的工具
            if cmd.strip() in rules.get('commands', []) or not GIT_WORD.search(cmd) or git_read_only(cmd):
                return 0
            return block(T('git 只能用來看：git status、git diff、git log，不能加 --output、不能用 > 存成檔案，也不要用萬用字元或變數。要看的內容會直接印出來。'))
        raw = ti.get('file_path') or ti.get('notebook_path')         # Edit／Write 用 file_path，NotebookEdit 用 notebook_path
        if not raw:
            return block(T('看不出這次要改哪個檔案（工具：{tool_name}），先擋下。{hint}', tool_name=data.get('tool_name'), hint=rules.get('hint', '')))
        if allowed(norm(raw, data.get('cwd')), rules):
            return 0
        return block(T('不能改這個檔案：{raw}。這是驗收標準或工具本身，就算改了也會被還原。{hint}', raw=raw, hint=rules.get('hint', '')))
    except Exception as e:                               # 守門員自己出錯：擋下，不放行
        return block(T('改檔檢查程式出錯，這次修改先擋下：{name}: {e}', name=type(e).__name__, e=e))


if __name__ == '__main__':
    sys.exit(main())
