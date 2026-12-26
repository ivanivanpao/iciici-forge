"""新專案內建的基本功：語言表、手把、存檔版本，和看守它們的 templates/checks/basics_check.py。最後用整個範本跑一次 Godot 關卡"""
import zipfile
from common import *

BASICS = REAL / 'templates' / 'checks' / 'basics_check.py'
TPL = REAL / 'templates' / 'game'
n_ = 0


def basics(files, lang='zh-Hant'):
    """範本加上 files（{相對路徑: 內容}，None 是刪掉），執行基本功檢查，回傳 (回傳碼, 輸出)"""
    global n_
    n_ += 1
    d = TMP / f'basics-{n_}'
    shutil.copytree(TPL, d, ignore=shutil.ignore_patterns('.godot'))
    for name, text in files.items():
        p = d / name; p.parent.mkdir(parents=True, exist_ok=True)
        p.unlink() if text is None else p.write_text(text, 'utf-8')
    r = subprocess.run([PY, str(BASICS), str(d)], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60, env={**ENV, 'FORGE_GATES': str(REAL / 'gates'), 'FORGE_LANG': lang})
    return r.returncode, r.stdout + r.stderr


def blocked(label, files, *words):
    rc, out = basics(files)
    check('擋下：' + label, rc == 1 and all(w in out for w in words), out)


def fine(label, files):
    rc, out = basics(files)
    check('不誤判：' + label, rc == 0, out)


gd = lambda body: {'ui/hud.gd': 'extends CanvasLayer\n\nfunc _ready() -> void:\n' + ''.join(f'\t{l}\n' for l in body.split('\n'))}

# ---------- 寫死的字 ----------
fine('範本本身', {})
blocked('程式直接寫中文', gd('$Label.text = "分數"'), '[文字] ui/hud.gd:4', '「分數」')
blocked('程式直接寫英文，只有一個字也算', gd('$Label.text = "Score"'), 'ui/hud.gd:4', '「Score」')
blocked('夾在格式化、條件、陣列、字串相加裡', gd('$Label.text = "Lv %d" % 3\n$Label.text = "On" if visible else tr("MENU_RESUME")\n$Label.text = "%s %d" % ["Wave", 2]\n$Label.text = str(3) + " coins"'), *(f'ui/hud.gd:{i}' for i in (4, 5, 6, 7)))
blocked('用函式設定的字', gd('$List.add_item("Easy")\n$Label.set_text("Hard")\ndraw_string(font, at, "Boss")'), 'hud.gd:4', 'hud.gd:5', 'hud.gd:6')
blocked('先存進變數或常數', gd('var title := "遊戲結束"\nvar hint := "Press any key"\nvar more := """第一行\n第二行"""'), '「遊戲結束」', '「Press any key」', '「第一行')
blocked('場景檔裡的字', {'ui/hud.tscn': '[gd_scene format=3]\n\n[node name="Hud" type="Label"]\ntext = "Start"\ntooltip_text = "第一行\n第二行"\n'}, 'ui/hud.tscn:4', 'ui/hud.tscn:5')
blocked('場景檔裡的程式', {'ui/hud.tscn': '[gd_scene format=3]\n\n[sub_resource type="GDScript" id="1"]\nscript/source = "extends Label\nfunc _ready():\n\ttext = \\"Hello\\"\n"\n'}, 'ui/hud.tscn:6', '「Hello」')
blocked('資源檔、資料檔裡的名稱', {'data/crab.tres': '[gd_resource type="Resource" format=3]\n\n[resource]\ndisplay_name = "大螃蟹"\n', 'data/items.json': '{\n "can": {"name": "鐵罐", "about": "An old can."}\n}'}, 'data/crab.tres:4', '「鐵罐」', '「An old can.」')
blocked('用了語言表沒有的代號', {**gd('$Label.text = tr("NO_SUCH_KEY")\n$Label.text = "HUD_SCORE"')}, 'hud.gd:4', '「NO_SUCH_KEY」', '「HUD_SCORE」')
blocked('「不翻」沒有寫原因', gd('var a := "給人看的"  # 不翻'), '「給人看的」')
fine('代號、數字、符號、只有變數的格式', gd('$Label.text = "MENU_RESUME"\n$Label.text = tr("MENU_LANGUAGE").format({"name": player})\n$Label.text = "%d / %d" % [1, 2]\n$Label.text = "[b]%s[/b] ★" % tr("MENU_QUIT")\n$Label.text = ""'))
fine('給開發者看的訊息、節點、路徑、比對用的字、註解、事件名稱', gd(
    'push_warning("存檔壞了")\nprint("Something went wrong here")\nvar a := get_node("Main Camera")\nvar b := $"My Label"\nif name == "Big Boss": pass\nvar c := load("res://a b/c.tres")  # 這是註解 "字"\n'
    '$Label.text = data["name"]\n$Label.text = names.get("title")\nplay(&"walk fast")\nvar d := "一個工具用的字"  # 不翻：內部比對用的'))
fine('測試、驗收情境裡的字', {'test/unit/test_x.gd': 'extends GutTest\nvar a := "中文說明"\n', 'acceptance/x.gd': 'extends RefCounted\nvar a := "中文說明"\n'})
fine('節點名稱、屬性、動畫名稱', {'ui/hud.tscn': '[gd_scene format=3]\n\n[node name="我的 節點" type="Label"]\nanchor = NodePath("../Big Boss/Left Arm")\ntext = "MENU_PAUSED"\n'})

# ---------- 語言表 ----------
TABLE = (TPL / 'texts' / 'texts.csv').read_text('utf-8-sig')
table = lambda *rows: {'texts/texts.csv': TABLE + ''.join(r + '\n' for r in rows)}
check('範本的語言表：五種語言都有欄位，繁中和英文翻好了，用 Excel 打開不會亂碼', TABLE.splitlines()[0] == 'keys,zh_TW,zh_CN,en,ja,ko' and (TPL / 'texts' / 'texts.csv').read_bytes()[:3] == b'\xef\xbb\xbf')
fine('多一句、有逗號的句子用引號包好', table('HUD_HI,"你好，{name}",,"Hi, {name}",,'))
blocked('英文沒翻', table('HUD_HI,你好,,,,'), 'texts.csv:9', 'HUD_HI', 'en')
blocked('日文只翻了一句', table('HUD_HI,你好,,Hi,やあ,'), 'MENU_QUIT', 'ja')
blocked('{…} 對不起來、%d 少一個', table('HUD_A,第 {n} 天,,Day {m},,', 'HUD_B,%d 分,,min,,'), 'HUD_A', '{m}', 'HUD_B')
blocked('代號重複、寫法不對', table('MENU_QUIT,離開,,Quit,,', 'menu quit,離開,,Quit,,'), 'MENU_QUIT 重複了', '「menu quit」')
blocked('逗號沒有用引號包起來', table('HUD_HI,你好,,Hi, there,,'), '有 7 格')
blocked('引號沒有成對', table('HUD_HI,"你好,,Hi,,'), '引號沒有成對')
blocked('少一種語言的欄位', {'texts/texts.csv': TABLE.replace(',ja,ko', ',ja')}, 'ko')
blocked('語言表不見了', {'texts/texts.csv': None}, '找不到 texts/texts.csv')
blocked('語言表會被 Godot 轉成別的格式', {'texts/texts.csv.import': '[remap]\n\nimporter="csv_translation"\n'}, 'importer="keep"')
p_ = TMP / 'big5'; shutil.copytree(TPL, p_); (p_ / 'texts/texts.csv').write_bytes(TABLE.encode('big5'))
r = subprocess.run([PY, str(BASICS), str(p_)], capture_output=True, text=True, encoding='utf-8', env=ENV)
check('擋下：用 Excel 存成別的編碼，說得出要選哪一種', r.returncode == 1 and 'CSV UTF-8' in r.stdout, r.stdout + r.stderr)

# ---------- 手把、存檔 ----------
PG = (TPL / 'project.godot').read_text('utf-8')
JUMP = '\njump={\n"deadzone": 0.5,\n"events": [Object(InputEventKey,"keycode":32,"script":null)]\n}\n'
blocked('新動作只綁鍵盤', {'project.godot': PG + JUMP}, '[手把]', '「jump」')
fine('新動作鍵盤、手把都有', {'project.godot': PG + JUMP.replace(')]', '), Object(InputEventJoypadButton,"button_index":0,"script":null)]')})
blocked('把範本的確認鍵拿掉', {'project.godot': PG.replace('ui_accept={', 'other={')}, 'ui_accept')
blocked('程式直接讀鍵盤', gd('if Input.is_key_pressed(KEY_E): pass'), '[手把] ui/hud.gd:4')
blocked('自己寫存檔', {'systems/progress.gd': 'extends Node\nfunc a() -> void:\n\tvar f := FileAccess.open("user://a.json", FileAccess.WRITE)\n\tvar c := ConfigFile.new()\n'}, '[存檔] systems/progress.gd:3', 'progress.gd:4')
fine('讀檔、用 SaveFile 存', {'systems/progress.gd': 'extends Node\n# FileAccess.open("x", FileAccess.WRITE)\nfunc a() -> void:\n\tvar f := FileAccess.open("res://data/a.json", FileAccess.READ)\n\tSaveFile.new("user://a.json").write({})\n'})
rc, out = basics(gd('$Label.text = "分數"\nInput.is_key_pressed(KEY_E)'), 'en')
check('英文的訊息：一樣擋下，除了被抓到的字都是英文', rc == 1 and not re.search('[\u4e00-\u9fff]', out.replace('分數', '').replace('不翻', '')) and 'ui/hud.gd:4' in out, out)

# ---------- 新專案才有，以前的專案不變 ----------
check('以前建立的專案不會多這一項檢查', not (load_orch(), (PJ / 'checks' / 'basics_check.py').exists())[1] and TPL_CFG['extra_checks'] == ['{python} ../checks/arch_check.py'])
rc, out = orch('new-project', 'fresh'); P = SB / 'projects' / 'fresh'; D = P / 'game'
check('新專案有基本功檢查，設定會執行它', rc == 0 and (P / 'checks/basics_check.py').read_bytes() == BASICS.read_bytes()
      and json.loads((P / 'flow.config.json').read_text('utf-8'))['extra_checks'] == ['{python} ../checks/arch_check.py', '{python} ../checks/basics_check.py'], out)

# ---------- 整個範本真的跑一次：單元測試、手把操作選單、中英文截圖 ----------
extra = TMP / 'extra.json'; extra.write_text(json.dumps([f'"{PY}" "{P / "checks" / f}"' for f in ('arch_check.py', 'basics_check.py')]), 'utf-8')
(D / 'test/scenarios/open_menu.gd').write_text('extends RefCounted\nfunc run(t) -> void:\n\tt.scene().get_node("Pause").set_paused(true)\n\tawait t.frames(5)\n\tt.check(tr_ok(), "語言不對：" + TranslationServer.get_locale())\n\nfunc tr_ok() -> bool:\n\treturn TranslationServer.translate("MENU_QUIT") in ["離開遊戲", "Quit game"]\n', 'utf-8')
# 情境測試沒有視窗，切不了；截圖那一輪才有，所以也排進截圖清單
(D / 'test/scenarios/menu_fullscreen.gd').write_text('extends RefCounted\nfunc run(t) -> void:\n\tvar w: Window = t.get_window()\n\tvar b: Button = t.scene().get_node("PauseMenu").get_node("%Fullscreen")\n\tt.scene().get_node("Pause").set_paused(true)\n\tt.check(b.is_visible_in_tree(), "選單上看不到按鈕")\n'
    '\tif DisplayServer.get_name() == "headless":\n\t\treturn\n\tfor full: bool in [true, false]:\n\t\tb.pressed.emit()\n\t\tawait t.frames(30)\n\t\tt.check((w.mode == Window.MODE_EXCLUSIVE_FULLSCREEN) == full, "視窗沒有切換")\n\t\tt.check(b.text == ("MENU_WINDOWED" if full else "MENU_FULLSCREEN"), "按鈕的字不對：" + b.text)\n', 'utf-8')
(D / 'shots.json').write_text(json.dumps({'shots': [{'name': 'zh', 'scenario': 'open_menu', 'describe': 'x'}, {'name': 'en', 'scenario': 'open_menu', 'language': 'en', 'describe': 'x'}, {'name': 'full', 'scenario': 'menu_fullscreen', 'describe': 'x'}]}), 'utf-8')
user = Path(os.environ['APPDATA']) / 'Godot' / 'app_userdata' / 'fresh'
r = subprocess.run([PY, str(SB / 'gates/game_gate.py'), '--game', str(D), '--out', str(TMP / 'out'), '--models', 'placeholder', '--viewport', '640x360', '--extra', str(extra)], capture_output=True, env=ENV, timeout=600)
res = json.loads((TMP / 'out/gate-result.json').read_text('utf-8'))
check('新專案什麼都還沒改，全部檢查都過', res['ok'] and len(res['shots']) == 3 and any(s['name'] == '情境 pause_menu' for s in res['steps']), res)
check('單元測試真的跑了語言、存檔、按鍵三組', all(f'test_{x}.gd' in (TMP / 'out/unit.log').read_text('utf-8') for x in ('language', 'save_file', 'controls')))
a, b = png_pixels(TMP / 'out/zh.png'), png_pixels(TMP / 'out/en.png')
check('截圖可以指定語言：中文和英文的選單畫出來不一樣', a[:2] == b[:2] == (640, 360) and a[2] != b[2])
check('檢查時不會碰到玩家真正的存檔，用完也不留東西', not list(user.glob('settings.json*')) and not list((TMP / 'temp').glob('flow-game-*')), list((TMP / 'temp').iterdir()))
(D / 'shots.json').write_text(json.dumps({'shots': [{'name': 'zh', 'scenario': 'open_menu', 'language': '../x', 'describe': 'x'}]}), 'utf-8')
sys.path.insert(0, str(REAL / 'gates')); import game_gate
check('截圖的語言寫錯會說出來', any('language' in x for x in game_gate.load_shots(D, D / 'shots.json')[1]))

r = subprocess.run([PY, str(SB / 'gates/export_gate.py'), '--game', str(D), '--out', str(TMP / 'pack'), '--name', 't', '--pack'], capture_output=True, text=True, encoding='utf-8', env=ENV, timeout=600)
names = zipfile.ZipFile(TMP / 'pack' / 't.zip').namelist()
check('匯出的遊戲帶著語言表，也開得起來', r.returncode == 0 and 'texts/texts.csv' in names and not [x for x in names if x.startswith('test/')], (r.stdout, names))
finish()
