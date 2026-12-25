"""匯出（指令 export、gates/export_gate.py）的測試，需要 GODOT、BLENDER、GUT_DIR。電腦裝了 Godot 匯出範本時會真的匯出 .exe 並開一次，沒裝就只測到「說得出缺範本」"""
import ctypes, zipfile
from common import *

O = load_orch()
add_model('tower', (TOWER / 'spec.json').read_text('utf-8'), (TOWER / 'build_model.py').read_text('utf-8'), '# 塔')
set_cfg(uses_models=['tower'])
make_game(GAME)


def refused(label, *words):
    rc, out = orch('export')
    check('S5 不能匯出：' + label, rc == 3 and all(w in out for w in words) and not list((PJ / 'workspace').glob('export-*')) and not (GAME / 'build').exists(), out[-600:])


refused('模型沒有發布', 'tower', '尚未發布')
rc, out = orch('model', 'tower', '--rounds', '1', scenario='model_tower'); assert rc == 0, out
rc, out = orch('release', 'tower'); assert rc == 0, out
rc, out = orch('code', '--rounds', '1', scenario='game_ok'); g('merge', last_run('code-')[0]['branch'])
refused('還沒通過關卡 2', '還沒通過關卡 2')
rc, out = orch('run', '--rounds', '1', scenario='ok'); assert last_run('')[0]['state'] == 'approved', out
(GAME / 'main.gd').write_text((GAME / 'main.gd').read_text('utf-8') + '# x\n', 'utf-8')
refused('有還沒 commit 的修改', 'commit')
commit_all('改過')
refused('通過之後程式又改過', '又改過')
g('revert', '--no-edit', 'HEAD')

has_tpl = any(Path(os.environ['APPDATA'], 'Godot', 'export_templates').glob('*/windows_release_x86_64.exe'))
(GAME / 'secret.txt').write_text('x', 'utf-8'); (GAME / '.git' / 'info' / 'exclude').write_text('secret.txt\n', 'utf-8')
code_page = lambda: (ctypes.windll.kernel32.GetConsoleCP(), ctypes.windll.kernel32.GetConsoleOutputCP())
cp_was = code_page()
rc, out = orch('export')
check('匯出並開起遊戲之後，終端機的編碼沒有被改掉（改掉的話，路徑有中文的 .cmd 會打不開）', code_page() == cp_was, (cp_was, code_page()))
if has_tpl:
    exes = list((GAME / 'build').glob('*/t.exe'))
    check('S5 匯出 .exe 並開起來：BOOT_OK、沒有錯誤', rc == 0 and len(exes) == 1 and '開一次匯出的遊戲 通過' in out, out[-1500:])
    rc, out = orch('export')
    check('S5 再匯出一次：放在新的資料夾，舊的還在', rc == 0 and len(list((GAME / 'build').glob('*/t.exe'))) == 2 and exes[0].exists(), out[-600:])
else:
    check('S5 沒有匯出範本 → 說得出缺什麼、去哪裡下載，沒有留下半個成品', rc == 1 and '匯出範本' in out and '管理匯出範本' in out and not (GAME / 'build').exists(), out[-1500:])
    print('     （這台電腦沒裝 Godot 匯出範本，沒有測到真的 .exe）')
check('S5 匯出不會動到你的遊戲資料夾', not g('status', '--porcelain') and g('rev-parse', '--abbrev-ref', 'HEAD') == 'main', g('status', '--porcelain'))

# ---------- 不需要範本的部分：只包遊戲內容，看裡面有什麼 ----------
game = TMP / 'pack'; shutil.copytree(GAME, game, ignore=shutil.ignore_patterns('.git', '.godot', 'build')); O.CFG['uses_models'] = ['tower']; O.sync_contracts(game); O.sync_models(game)
# 以前用過、後來從 uses_models 拿掉的模型，跟你自己放的素材
add_model('oldone', spec_json('oldone', [-1] * 3, [1] * 3))
for d_ in ('oldone', 'mine'):
    shutil.copytree(game / 'assets' / 'models' / 'tower', game / 'assets' / 'models' / d_)
O.drop_unused(game)
check('匯出：已經沒有用到的模型不會跟著給出去，你自己放的還在', sorted(p.name for p in (game / 'assets' / 'models').iterdir() if p.is_dir()) == ['mine', 'tower'])
(TMP / 'nomodel').mkdir(); O.drop_unused(TMP / 'nomodel')                 # 沒有模型的遊戲可能沒有 assets/models 資料夾：不能因此匯出失敗


def pack(out_name):
    r = subprocess.run([PY, str(SB / 'gates' / 'export_gate.py'), '--game', str(game), '--out', str(TMP / out_name), '--name', 't', '--pack'], capture_output=True, text=True, encoding='utf-8', env=ENV)
    return r.returncode, json.loads((TMP / out_name / 'export-result.json').read_text('utf-8'))


rc, res = pack('p1'); names = zipfile.ZipFile(TMP / 'p1' / 't.zip').namelist()
check('S5 包出來的遊戲開得起來', rc == 0 and [s['ok'] for s in res['steps']] == [True] * 4, res)
check('S5 測試、驗收情境、GUT、鏡頭清單不在正式版裡；接合規格和模型在', not [n for n in names if re.match(r'(test|acceptance|addons/gut)/|shots\.json', n)]
      and 'assets/models/contracts.json' in names and any('model.glb' in n for n in names), names)
main_gd = (game / 'main.gd').read_text('utf-8')
(game / 'main.gd').write_text(main_gd.replace('BOOT_OK', 'NOPE'), 'utf-8')
rc, res = pack('p2')
check('S5 匯出的遊戲沒有正常啟動 → 判失敗', rc == 1 and any('BOOT_OK' in e for e in res['errors']), res)
(game / 'main.gd').write_text(main_gd, 'utf-8')
cfg_p = game / 'export_presets.cfg'; cfg_p.write_text(cfg_p.read_text('utf-8').replace('acceptance/*, ', ''), 'utf-8')
rc, res = pack('p3')
check('S5 匯出設定沒有排除測試用的檔案 → 不匯出', rc == 1 and 'acceptance/*' in ''.join(res['errors']) and not (TMP / 'p3' / 't.zip').exists(), res)
finish()
