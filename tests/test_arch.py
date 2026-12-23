"""架構檢查（templates/checks/arch_check.py）的測試。不跑 Godot"""
from common import *

ARCH = SB / 'templates' / 'checks' / 'arch_check.py'
arch_n = 0


def arch(files):
    """在新的暫時遊戲資料夾放入範本和 files（{相對路徑: 內容}），執行架構檢查，回傳 (回傳碼, 輸出)"""
    global arch_n
    arch_n += 1
    d = TMP / f'arch-{arch_n}'
    shutil.copytree(REAL / 'templates' / 'game', d)
    for name, text in files.items():
        p = d / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, 'utf-8')
    r = subprocess.run([PY, str(ARCH), str(d)], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
    return r.returncode, r.stdout + r.stderr


# 符合 prompt.md「程式架構」的小遊戲
GOOD = {
    'main.gd': 'extends Node3D\nconst Chopping = preload("res://systems/chopping.gd")\nfunc _ready() -> void:\n\tadd_child(Chopping.new())\n\tprint("BOOT_OK")\n',
    'core/rng.gd': 'class_name Rng\nextends RefCounted\n# res://systems/chopping.gd 這行是註解，不算\n',
    'entities/tree.gd': 'class_name TreeEntity\nextends Node3D\nsignal chopped\nvar rng := Rng.new()\nfunc _ready() -> void:\n\tadd_child(Models.create("tree"))\n',
    'systems/chopping.gd': 'class_name Chopping\nextends Node\nvar trees: Array[TreeEntity] = []\n',
    'entities/tree.tscn': '[gd_scene format=3]\n[ext_resource type="Script" path="res://entities/tree.gd" id="1"]\n[node name="Tree" type="Node3D"]\nscript = ExtResource("1")\n',
}
rc, out = arch(GOOD)
check('#17 架構檢查：照規範分層的遊戲 → 通過（註解裡的路徑不算）', rc == 0 and '通過' in out, out)


def blocked(label, files, *words):
    rc, out = arch({**GOOD, **files})
    check('#17 架構檢查：' + label, rc == 1 and all(w in out for w in words), out)


blocked('core/ 引用 systems/ → 不通過，附檔案與行號', {'core/rng.gd': 'extends RefCounted\nconst C = preload("res://systems/chopping.gd")\n'}, '[分層]', 'core/rng.gd:2')
blocked('用 class_name 引用上層也會被抓到', {'entities/tree.gd': 'class_name TreeEntity\nextends Node3D\nvar owner_system: Chopping\n'}, '[分層]', 'entities/tree.gd:3', 'Chopping')
blocked('extends 路徑、相對路徑也會被抓到', {'core/a.gd': 'extends "res://entities/tree.gd"\n', 'core/b.gd': 'extends Node\nvar x = load("../systems/chopping.gd")\n'}, 'core/a.gd:1', 'core/b.gd:2')
blocked('場景檔引用上層也會被抓到', {'entities/tree.tscn': GOOD['entities/tree.tscn'] + '[ext_resource type="Script" path="res://systems/chopping.gd" id="2"]\n'}, '[分層]', 'entities/tree.tscn')
blocked('循環引用 → 不通過', {'systems/a.gd': 'extends Node\nconst B = preload("b.gd")\n', 'systems/b.gd': "extends Node\nvar a = load('res://systems/a.gd')\n"}, '[循環引用]', 'systems/a.gd', 'systems/b.gd')
blocked('models.gd 以外直接引用 .glb → 不通過（腳本）', {'entities/tree.gd': 'extends Node3D\nvar m = load("res://assets/models/tree/model.glb")\n'}, '[模型]', 'entities/tree.gd:2')
blocked('models.gd 以外直接引用 .glb → 不通過（場景）', {'main.tscn': '[gd_scene format=3]\n[ext_resource type="PackedScene" path="res://assets/models/tree/model.glb" id="1"]\n'}, '[模型]', 'main.tscn:2')
blocked('用 uid:// 繞路引用 .glb → 不通過', {'assets/models/tree/model.glb.import': '[remap]\nuid="uid://abc123"\n', 'entities/tree.gd': 'extends Node3D\nvar m = load("uid://abc123")\n'}, '[模型]', 'entities/tree.gd:2')
blocked('用 uid:// 繞路引用上層 → 不通過', {'systems/chopping.gd.uid': 'uid://sys1\n', 'core/rng.gd': 'extends RefCounted\nconst C = preload("uid://sys1")\n'}, '[分層]', 'core/rng.gd:2')
blocked('systems/ 引用 ui/ → 不通過（要用 signal 通知介面）', {'ui/hud.gd': 'class_name Hud\nextends CanvasLayer\n', 'systems/chopping.gd': 'class_name Chopping\nextends Node\nvar hud: Hud\n'}, '[分層]', 'systems/chopping.gd:3', 'ui/')
rc, out = arch({**GOOD, 'ui/hud.gd': 'extends CanvasLayer\nvar chopping: Chopping\n'})
check('#17 架構檢查：ui/ 可以引用 systems/', rc == 0, out)
PG = (REAL / 'templates' / 'game' / 'project.godot').read_text('utf-8')
blocked('新增 Autoload → 不通過', {'project.godot': PG.replace('[autoload]\n', '[autoload]\nEvents="*res://core/events.gd"\n')}, '[Autoload]', 'Events')
blocked('把 TestDriver 換成別的檔案 → 不通過', {'project.godot': PG.replace('core/test_driver.gd', 'core/fake.gd')}, '[Autoload]', 'TestDriver')
blocked('遊戲自己印測試結果 → 不通過', {'main.gd': 'extends Node\nfunc _ready() -> void:\n\tprint("RESULT checks=1 failures=0")\n'}, '[測試標記]', 'main.gd:3')
rc, out = arch({**GOOD, 'acceptance/x.gd': 'extends RefCounted\nvar m = "res://assets/models/tree/model.glb"\n'})
check('#17 架構檢查：acceptance/ 是你寫的，不受這份規則限制', rc == 0, out)
r = subprocess.run([PY, str(ARCH), str(TMP)], capture_output=True, text=True, encoding='utf-8')
check('#17 架構檢查：不是 Godot 專案 → 說明原因', r.returncode == 2 and 'project.godot' in r.stdout + r.stderr, r.stdout + r.stderr)

make_game(GAME)
O = load_orch()
x = O.gate_extra()
check('#17 專案的 checks/ 有架構檢查，範本設定的指令在遊戲資料夾跑得起來', (PJ / 'checks' / 'arch_check.py').read_bytes() == ARCH.read_bytes()
      and [i['rc'] for i in x] == [0] and '通過' in x[0]['output'] and TPL_CFG['extra_checks'] == ['{python} ../checks/arch_check.py'], x)
finish()
