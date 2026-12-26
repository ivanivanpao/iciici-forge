# 資料夾結構與約定

**繁體中文** · [English](en/conventions.md)

## 資料夾

分成兩部分：**工具本身**（在版控裡，由介面的「工具版本」或 `git pull` 更新）和**你的專案**（`projects/`，不在版控裡，更新不會動到）。

```
iciici-forge/                   ← 工具本身（較早下載的，資料夾叫 game-dev-flow）
├── README.md、README.en.md
├── CLAUDE.md                   ← 給 AI 看的操作說明：在這個資料夾開 Claude Code 會自動讀到；協調器叫的 AI 不讀
├── docs/                       ← 說明文件，docs/en/ 是英文版
├── lang/                       ← 中文以外的語言，一種一個檔案（en.json），怎麼加見 usage.md 的「語言」
├── orchestrator.py             ← 協調器（所有指令的入口）
├── install.bat、install.ps1    ← 一鍵安裝的視窗；也負責找電腦上有哪些軟體。已經裝好的再執行一次就是修復
├── update.py                   ← 裝軟體、更新、退回舊版（見 install.md）；也讓工具找得到選好的 Godot、Blender、GUT、Git、Claude Code
├── release.json                ← 工具的版本、從哪裡更新、需要哪些軟體的哪個版本、從哪裡下載
├── CHANGELOG.md                ← 每一版改了什麼，介面會顯示
├── .github/workflows/release.yml ← 發布：在全新的 Windows 上試裝、測試，過了才建草稿
├── .update/                    ← 更新用的：備份的上一版、你改過的檔案（kept/）。不在版控裡
├── gui.bat                     ← 雙擊用瀏覽器開圖形化介面（獨立視窗用桌面捷徑開，見 usage.md）
├── gui.ps1                     ← 同上，PowerShell 版（右鍵「用 PowerShell 執行」或 .\gui.ps1）
├── gui/                        ← 圖形化介面（server.py 本機伺服器、index.html 網頁、app.py 獨立視窗、map3d.js 總覽的 3D 地圖、vendor/ 別人的程式、brand/ logo、圖示、啟動動畫和字型；外觀規則見 ui-design.md）
├── requirements.txt            ← 需要的 Python 套件（只有獨立視窗用得到）
├── tests/                      ← 工具本身的自動測試（run_tests.py 跑全部、test_*.py 各組測試、words.py 檢查翻譯、fixtures/ 範例塔與小遊戲、假的 claude：fake_claude.py）
├── docs/images/                ← 說明用的圖片，來源和授權見裡面的 SOURCES.md
├── gates/
│   ├── model_gate.py           ← 模型檢查（掃描腳本 → Blender 匯出 → Godot 量尺寸與截圖）；也負責開檢視器
│   ├── model_steps.py          ← 可選步驟的規則（哪些步驟、怎麼搭配）
│   ├── glb.py                  ← 直接讀 .glb 的內容（圖片、骨架、動作）
│   ├── godot_common.py         ← 執行 Godot 並判定過不過
│   ├── aside.py                ← 把檢查和截圖用的視窗開在看不見的桌面上，不打擾你
│   ├── language.py             ← 語言：給人看的文字都經過這裡的 T()
│   ├── import_model.py         ← 把外面的模型檔轉成工具用的 .blend
│   ├── person.py               ← 用 MPFB 產生人物（見 characters.md）
│   ├── blender/                ← 在 Blender 裡執行的部分：export_model.py 檢查並匯出 .glb；import_model.py、person.py、high.py、fewer.py、check_high.py、bake_mark.py 是匯入、產生人物、高模、減面、比對、漏烤檢查
│   ├── godot_lab/              ← 模型檢視器（Godot 專案）
│   ├── game_gate.py            ← 程式檢查和組合檢查（開機、編譯、單元測試、情境測試、截圖）
│   ├── try_gate.py             ← 試跑試玩意見整理出來的情境草稿（只回報，不判定過關）
│   ├── sound_gate.py、sound_probe.gd  ← 音檔檢查（在 Godot 裡量長度、音量、破音、開頭空白）
│   ├── synth.py                ← 合成短音效
│   ├── find_model.py           ← 到素材網站找現成的模型、核對授權（要連哪些網站、收哪些授權寫在這裡）
│   ├── godot_licenses.gd       ← 匯出時拿 Godot 的授權文字
│   ├── export_gate.py          ← 匯出成執行檔，並開一次確認
│   └── guard.py                ← 改檔守門員（hook）：AI 開發者改不該改的檔案、或用 git 指令寫檔時，在執行之前就擋下
├── agents/                     ← 各 agent 的指令（工具內建，隨更新換新；介面上只能看）
│   ├── model-dev.md、motion-dev.md、reviewer-model-visual.md      ← 模型工坊用
│   ├── model-steps.md          ← 每個可選步驟的做法，只把有勾的附給模型開發者
│   ├── model-styles.md、model-character.md ← 每種風格、角色的做法和審查標準，只附有選到的
│   ├── dev.md、reviewer-visual.md、reviewer-code.md ← 遊戲整合用
│   ├── feedback.md             ← 把試玩意見整理成驗收條件
│   ├── planner.md              ← 把想法或寫好的計畫拆成一個個小任務
│   └── finder.md               ← 找現成模型時想關鍵字、挑選
├── templates/                  ← 新專案的範本：flow.config.json、TASK.md、prompt.md、human-feedback.md、checks/、sounds/、game/（最小的 Godot 遊戲）；en/ 是英文版
│                                  設定也拿它當預設值，你的設定少了哪項就用這裡的
│
└── projects/                   ← 你的專案，一個遊戲一個資料夾（不進工具的版控）
    ├── .current                ← 目前專案的名稱（介面的下拉選單、指令 use 會改它）
    ├── .registry.json          ← 放在別的位置的專案在哪裡（用 --path 建立時才有）
    ├── .lock                   ← 工作鎖，有工作在跑時才有
    ├── .protect/               ← 保護快照，和還原前另存的版本（recovered-<時間>/）
    ├── _備份/                  ← 舊專案換 Godot、Blender 版本之前的備份，一個專案一次一個 .zip。不要的自己刪
    ├── .jobs/、.work/          ← 同時跑多個工作時才有：每個工作的登記、AI 改的副本，做完自動清掉
    └── <專案名>/
        ├── engine.json         ← 這個專案用哪一版的 Godot、Blender、GUT 做的，由工具寫，不要改
        ├── flow.config.json    ← 這個遊戲的設定
        ├── prompt.md / TASK.md / human-feedback.md   ← 設計文件／本輪任務／你的意見
        ├── plan.json           ← （選用）開發計畫：拆好的小任務，你確認過才算數
        ├── plans/<代號>.json   ← （選用）遊戲分成好幾個計畫時，第 2 個以後的放這裡
        ├── plan-scenes.json        ← （選用）計畫接在一起時要測的情況，你確認過才會開始組合
        ├── checks/
        │   ├── model-checklist.md   ← 這個遊戲所有模型共通的驗收清單
        │   ├── visual-checklist.md  ← 遊戲的累積式驗收清單
        │   ├── basics_check.py      ← 基本功檢查（掛在 extra_checks）：寫死的字、沒翻的字、沒綁手把的動作、自己寫的存檔；規則在檔案開頭的 RULES。較早建立的專案沒有
        │   └── arch_check.py        ← 架構檢查（掛在 extra_checks）：依賴方向、循環引用、Autoload、模型引用；規則在檔案開頭的 RULES
        ├── agents.local/       ← （選用）客製的 agent 指令：放同名檔案就取代 agents/ 裡的那份（model-styles.md 例外：只取代代號相同的那幾節）；
        │                          代價是工具更新那份指令時，你的不會跟著更新
        ├── models/
        │   ├── <名稱>/         ← 在介面「新增模型」建立，每個模型一個資料夾：
        │   │     build_model.py ←  做法是 script：在 Blender 裡產生模型的腳本，唯一會被 AI 改的檔（第 1 輪由 AI 建立）
        │   │     source.blend  ←   做法是 manual：你在 Blender 做的檔案
        │   │     spec.md       ←   模型規格（人話：長什麼樣、座標約定、不可以什麼）
        │   │     spec.json     ←   客觀檢查條件＋截圖角度（範本預設 6 個角度：兩側、俯視、正面、斜角、背面）
        │   │     checklist.md  ←   這個模型專屬的累積清單
        │   │     human-feedback.md  ← 你對這個模型的意見（第一次在介面編輯時才建立）
        │   │     ref*.png／jpg／webp ← （選填）參考圖：開發者與視覺審查者每輪都會看；最多 4 張、每張 5MB 以內
        │   │     motion.py 或 motion.blend  ← 有勾骨架、動畫才有：第二段，AI 寫的腳本或你在 Blender 做的
        │   │     inputs/       ← （選用）你或素材提供的圖片，和 SOURCES.md（來源、作者、授權）；_old/ 是換掉的舊圖片
        │   │     controls.json ←   （選用）檢視器的操作設定：是不是玩家操作、哪個動作對應哪個操作
        │   │     reopen.md     ←   （遊戲階段退件時自動產生）
        │   └── _released/<名稱>/    ← 發布區：model.glb、spec.md 與 spec.json（發布當時的規格）、release.json（版本、sha256）、history.jsonl
        ├── sounds/             ← 有音效功能的專案才有：sounds.json（清單、來源、授權）、<名稱>.wav／ogg／mp3、_released/（發布區）、_old/（換掉的舊檔）
        ├── <遊戲資料夾>/       ← 你的 Godot 專案（名稱在新增專案時取，預設 game；設定的 project_dir），有自己的 git
        │     main.gd、core/、entities/、systems/、ui/、test/   ← AI 寫
        │     texts/texts.csv                             ← 語言表：玩家看得到的字，AI 寫，你也可以用 Excel 改（存成「CSV UTF-8」）
        │     assets/fonts/                               ← 每種語言用哪個字型
        │     shots.json、acceptance/                     ← 你的驗收標準，AI 不能改
        │     export_presets.cfg                          ← 匯出設定，AI 不能改
        │     build/<時間>/                               ← 匯出的執行檔（不進 git）
        │     core/models.gd、core/model_slot.gd、core/test_driver.gd、core/sounds.gd、addons/gut/、assets/models/、assets/audio/   ← 工具放的，AI 不能改
        └── workspace/          ← 執行時自動產生
            ├── model-<名稱>-<時間>/  ← 模型迴圈：messages/、snapshots/（每輪 build_model.py 快照）、shots/（截圖與當輪的 model.glb）、REPORT.md
            ├── code-<時間>/    ← 寫程式：messages/、shots/、removed/（AI 偷加、被搬出來的檔案）、REPORT.md
            ├── <時間>/         ← 組合：同上；shots/r01-placeholder/ 是用方塊的截圖
            ├── sound-checks.json ← 每個音檔最近一次檢查的結果
            ├── feedback-<時間>/ ← 試玩意見：status.json（草稿和你的決定）、try/（試跑紀錄）、before/（改之前的驗收標準）、REPORT.md
            ├── find-<時間>/    ← 找模型：status.json（候選）、previews/（預覽圖）、REPORT.md
            ├── plan-<時間>/    ← 拆任務、匯入計畫：plan.json（整理出來的草稿）、換掉的舊計畫、messages/、REPORT.md
            ├── plan-progress.json ← 開發計畫做到哪裡、你說過的意見，由工具寫，不要改
            ├── plan-progress-<代號>.json、plan-joined.json ← 有好幾個計畫時：其他計畫的進度、哪些接進遊戲了，由工具寫，不要改
            ├── export-<時間>/  ← 匯出的紀錄：export.log、run.log、export-result.json
            ├── queue-<時間>/   ← 模型排隊：status.json、REPORT.md（總表）
            ├── code-approved.json、game-approved.json  ← 最近一次通過的是哪一份程式、接合規格和模型
            └── lab/<名稱>/     ← `lab` 指令臨時匯出的模型（還沒通過檢查時才會用到）
```

設定裡的路徑（`project_dir`、`shots_spec`、`models_dir`）都是相對於專案資料夾。

## 模型的約定

每個模型有一個來源檔，由 `spec.json` 的 `source` 決定：

| `source` | 來源檔 | 誰做 | 什麼時候選 |
|---|---|---|---|
| `script`（沒寫 `source` 就當作這個） | `build_model.py` | AI 寫，反覆修到通過 | 請 AI 從頭做，或照現成的高模重做成面數少的 |
| `manual` | `source.blend` | 現成的，或你在 Blender 做的。工具只檢查一次、不改你的檔案 | 找到合適的現成模型、拿現成的改，或想自己做 |

每個模型看需求選，沒有哪一種是預設的做法，同一個遊戲可以混著用。建築、道具、角色都可以用任何一種；角色各種風格試過的做法見 [characters.md](characters.md)。

兩種走同一套檢查：

1. 單位公尺。縮放要套用（Blender 按 Ctrl+A > Scale）。每個可見的網格都要有材質。
2. 座標用 Godot 的：Y 向上。**Blender 的 -Y 匯出後是 Godot 的 +Z**。
3. 要碰撞的話，把碰撞用的網格命名成 `Hit-convcolonly`，匯入後會變成看不見的碰撞體。
4. `build_model.py` 要有 `build()`；不讀寫檔案、不連網、不用外部素材、亂數要有固定種子。

### spec.json

```json
{
  "name": "tower",
  "source": "script",
  "steps": {},
  "ground_y": 0,
  "contract": { "bbox_min": [-1, 0, -1], "bbox_max": [1, 4, 1], "collision": true, "tolerance": 0.05 },
  "checks": { "max_triangles": 500, "max_materials": 3 },
  "views": [ { "name": "1-iso", "dir": [1, 0.6, 1], "describe": "這張圖應該看到什麼" } ]
}
```

| 欄位 | 意思 |
|---|---|
| `steps` | 粗模以外多做哪些步驟，見下面「可選步驟」。`{}` 是只做粗模 |
| `style` | 選填，這個模型的風格，見下面「風格」。沒寫就是不指定 |
| `character` | 選填，`true` 是角色（人、動物），見下面「角色」。沒寫就不是 |
| `contract` | 接合規格，**遊戲依賴它**，改了要重新通過、重新發布 |
| `contract.bbox_min`、`bbox_max` | 包住可見模型的最小方框的兩個角（公尺）。尺寸和原點位置都由它決定 |
| `contract.collision` | 要不要碰撞 |
| `contract.tolerance` | 允許的誤差（公尺），不寫是 0.05 |
| `ground_y` | 檢視器的地板高度，不寫是 0 |
| `checks` | 選填：`max_triangles`、`max_materials`、`max_meshes` |
| `checks` 的步驟上限 | 選填，不寫就用括號裡的：`max_texture` 圖片邊長（1024）、`max_uv_overlap` UV 重疊比例（0.05）、`max_uv_stretch` 變形的面佔多少（0.1）、`max_bake_missing` 沒烤到的比例（0.01）、`uv_tiling` 花紋刻意重複貼（false；設成 true 就不檢查超出範圍和重疊） |
| `views` | 截圖角度清單，**至少要有一個**。空的會在開工前擋下，因為沒有截圖就沒有東西可以審查。`dir`、`target`、`up` 還是範本的【】，或不是 3 個數字，也會在開工前說是哪一個角度的第幾格 |
| `views[].dir` | 從哪個方向看。選填 `up`（畫面上方）、`target`（看向哪一點）、`dist`（距離，公尺）、`axes`／`human`（false 就不顯示座標軸／人形。人形站在 -x 那一側，從 -x 看時會擋住模型，預設角度已經關掉） |
| `views[].describe` | 這張圖應該看到什麼（給視覺審查者對照） |

門的位置、握把這類方框表達不了的約定，寫在 spec.md。

### 你提供的檔案（inputs/）

步驟寫 `manual` 或 `asset` 時，把檔案放進 `models/<名稱>/inputs/`，工具會先載入 Blender，AI 的腳本只用檔名取用，不能自己讀檔。

- 介面的模型頁可以直接選圖片、填來源和授權，會放進這個資料夾、寫進 `SOURCES.md`。
- 貼圖：放 png 或 jpg。沒勾烘焙的話，每一張都一定要用到。
- 用到別人的素材（`asset`）時，在 `inputs/SOURCES.md` 每個檔案寫一列，**四格都要填**，沒寫齊不能開工。匯出遊戲時會寫進 `CREDITS.txt`。

```
| 檔案 | 來源（網址或怎麼來的） | 作者 | 授權 |
|---|---|---|---|
| wood.png | https://… | 作者名 | CC0 |
```

- 通過之後換了這些檔案，要重新過關。

### 風格（style）

每個模型自己選，新增模型時在介面選，之後可以在 spec.json 改（`"style": "realistic"`）。**不寫就是不指定**：照 spec.md 的文字做，舊的模型都是這樣。

| 代號 | 名稱 | 大概的樣子 |
|---|---|---|
| `lowpoly` | 低面數單色 | 稜角分明、只用單純的顏色，不放圖片 |
| `cartoon` | 手繪卡通 | 形狀圓胖、顏色鮮豔，花紋像筆刷畫的 |
| `realistic` | 寫實 | 用實拍的材質照片，有凹凸、反光差異和小倒角 |

同一個木箱用三種風格做出來的樣子（[圖片來源](images/SOURCES.md)）：

| 低面數單色 | 手繪卡通 | 寫實 |
|---|---|---|
| ![低面數單色的木箱](images/style-lowpoly.jpg) | ![手繪卡通的木箱](images/style-cartoon.jpg) | ![寫實的木箱](images/style-realistic.jpg) |

這些圖只給人參考，不會交給 AI，模型不會被做成跟圖一樣。

- 選了之後，模型 AI 只會拿到那一種風格的做法，審查者也只照那一種的標準看，不會拿寫實的標準去嫌低面數的模型。
- 風格**只影響做法和審查**，不會自動勾步驟，也不會改檢查上限；要配哪些步驟，選了之後介面會寫建議。
- **自己加風格**：在專案的 `agents.local/model-styles.md` 寫一節，格式照 [agents/model-styles.md](../agents/model-styles.md)：`## 代號 名稱`，底下是 `### 建議`、`### 做法`、`### 審查`；`### 角色做法`、`### 角色審查`、`### 動作做法`、`### 動作審查` 這幾個可以不寫。代號跟內建的一樣，就是改掉內建的那一種。自己寫的風格沒有示範圖。
- 寫實要放的照片（顏色、凹凸、粗糙度）可以從 [Poly Haven](https://polyhaven.com/textures)、[ambientCG](https://ambientcg.com) 下載，兩個網站的素材都是 CC0。凹凸圖選 OpenGL 格式（檔名常有 `nor_gl`）。

- 有勾做動畫的模型，做動作的 AI 和審查動作的 AI 也會拿到這個風格的動作感覺（例如卡通要誇張有彈性、寫實要小而有重量）。

### 角色（character）

新增模型時勾「這是角色」，或在 spec.json 寫 `"character": true`。**沒寫就跟以前一樣，道具不會拿到任何角色的說明。** 標成角色之後：

- 做外形的 AI 多拿到 [agents/model-character.md](../agents/model-character.md) 的做法（身體怎麼分部位、怎麼做手腳和頭髮），加上這個風格的「角色做法」；做動作的 AI 拿到綁骨架、走路的做法。
- 視覺審查者多拿到角色的審查標準（比例、五官、關節有沒有缺口，走路膝蓋有沒有彎）。
- 從介面新增時，面數等檢查上限會先放寬、碰撞先關掉（通常由遊戲程式放一個膠囊），並多一個臉的近看角度。

低面數和卡通角色可以讓 AI 從頭做；**寫實的人不建議從頭做**，先用現成的人體素材產生，再讓 AI 整理和做動作。怎麼做、試過哪些方法、哪些不行，見 [characters.md](characters.md)。

### 可選步驟（steps）

新增模型時在介面勾選，之後可以在 spec.json 改。寫法是「步驟: 誰做」：

```json
"steps": { "uv": "script", "texture": "asset" }
```

| 步驟 | 名稱 | 規則 |
|---|---|---|
| `high` | 高模 | 要搭配拓撲或烘焙，不然細節進不了遊戲。預設由你做 |
| `retopo` | 拓撲 | 要搭配高模，並在 `checks.max_triangles` 寫面數上限 |
| `uv` | 展 UV | |
| `bake` | 烘焙 | 要搭配展 UV |
| `texture` | 貼圖 | 要搭配展 UV |
| `rig` | 綁骨架 | |
| `anim` | 做動畫 | 可以不綁骨架，例如會開的門 |

| 誰做 | 意思 |
|---|---|
| `script` | AI 寫腳本 |
| `manual` | 你做 |
| `asset` | 現成素材 |

- `source` 是 `manual` 時，全部由你在 `source.blend` 做好，所以只能寫 `manual` 或 `asset`。
- 搭配不起來的勾選，開工前就會停下，不會叫 AI。
- **沒勾卻做了也不會過**：沒勾貼圖、烘焙卻有圖片，沒勾骨架卻有骨頭，沒勾動畫卻有動作。
- 展 UV、烘焙、貼圖檢查：每個面都有 UV、沒有超出圖片範圍、沒有重疊、沒有拉長變形；圖片大小在上限內、不是空白、沒有漏烤的地方（烘焙前工具會先在圖片鋪上固定的記號，烤完還留著記號的就是漏烤，所以先鋪別的底色也查得出來）。有勾展 UV 時會多拍一張棋盤格（`uv-checker`）給審查者和你看。
- 骨架、動畫檢查：見下面「會動的模型」。
- 用 Blender 節點做的花紋（雜訊、波紋、漸層…）匯出後會不見，要先烘焙成圖片，沒烘焙會被擋。
- **沒有 `steps` 的舊規格照原本的方式檢查**，通過和發布紀錄都還有效。替舊模型加上 `steps` 等於改規格，要重新過關、重新發布。

### 高模、拓撲

高模是細節很多的版本，只拿來烘焙和比對，**不會放進遊戲**。遊戲用的是低模，凹凸由圖片做出來。

- **你或素材提供的高模**：存成 `models/<名稱>/inputs/high.blend`，檔案裡的網格都算高模。用素材的話，一樣要在 `SOURCES.md` 寫來源和授權；其他格式（`.obj`、`.fbx`、`.glb`）用「匯入模型」選「太細了，做一個面數少的」和「由 AI 重做線條」，會轉好放進來，見 [usage.md](usage.md#2-第一段做一個模型)。
- 高模要照接合規格的大小和位置擺好（底部放在地板上）。開工前工具會先打開來看，大小、位置對不上就停下，不叫 AI。
- **AI 自己做的高模**（`script`）：只適合木紋、石頭這類規則的凹凸。
- `source` 是 `manual` 的：高模、低模都放在 `source.blend`，高模的名稱用 `High-` 開頭，例如 `High-rock`。

檢查（在另一個乾淨的 Blender 裡量，建模腳本影響不到）：

| 檢查什麼 | 上限（寫在 `checks`，只有你能改） |
|---|---|
| 高模的面數至少是低模的 4 倍（高模混進匯出檔也會被這條擋下） | |
| 低模和高模的表面，外面看得到的面，95% 的地方相差不超過最長邊的多少 | `max_high_distance`，沒寫是 0.03 |
| 該有凹凸的地方，最多多少比例烤成平的、或烤到背面（取 40000 點量） | `max_high_missing`，沒寫是 0.05 |

「外面看得到」由程式判斷：從表面的那一點往四面八方看，有 1% 以上的方向沒有被擋住。桶子的內壁、埋在別的零件裡的面、板縫深處都不算；碗、杯子這種開口的，裡面照算。很深的瓶子（深度超過瓶口半徑的 5 倍左右），底部可能不會算到，要看截圖。

另外會拍一張 `high.png`：左邊高模、右邊低模，都換成灰色（只留凹凸圖片，高模自己的也留），給審查者和你比對。

**很大的檔案**：超過 32 MB 的 `.blend`，AI 工作時不整份備份，改成鎖住、只記指紋，所以那段時間你在 Blender 也存不了這個檔案，等這一輪結束就可以。資料夾放在 OneDrive 裡的話，大檔案也會同步上傳。

### 會動的模型（骨架、動畫）

勾了綁骨架或做動畫，製作會分成兩段：

1. **外形**：跟平常一樣做到通過，然後固定下來。
2. **動作**：接著寫 `motion.py`（AI）或等你做 `motion.blend`。動作沒過只重做動作，外形不重做、不重新審查。

要有哪些動作寫在接合規格，**遊戲程式照它寫**，改了兩邊都要重新過關：

```json
"contract": {
  "animations": {
    "walk": { "loop": true, "seconds": [0.8, 1.2] },
    "wave": { "loop": false, "seconds": [1.0, 2.0] }
  }
}
```

- 名稱用英文、數字、底線，開頭和結尾不能是 `loop`、`cycle`。要不要循環寫 `loop`，`seconds` 是最短和最長幾秒。
- 每個動作的樣子寫在 `spec.md` 的 `## 動作` 這一節（用英文介面建立的寫 `## Motion`，兩種都認得）。**只改這一節，或只在 `human-feedback.md` 的 `## 動作` 寫意見，外形不用重做。**
- 想先看外形再決定要不要做動作：在 spec.json 最外層加 `"pause_after_shape": true`。
- `manual`（你做動作）：外形通過後，報告會寫要打開哪個 `shape.blend`，做完另存成 `models/<名稱>/motion.blend` 再跑一次。不能改形狀、材質和靜止時的位置。
- AI 綁好之後想自己修權重：用 Blender 打開那次紀錄的 `workspace/model-<名稱>-<時間>/shots/r<最後一輪>/motion.blend`，修好另存成 `models/<名稱>/motion.blend`，把 `rig`、`anim` 改成 `manual` 再跑一次。外形不會重做。
- 來源是 `source.blend` 的，骨架和動作都在同一個檔案裡，一次檢查。
- 會走路的角色建議 `"collision": false`：模型裡的碰撞體不會跟著動，由遊戲照接合規格的尺寸做角色的碰撞。

### 玩家操作的角色（controls.json）

`models/<名稱>/controls.json` 告訴檢視器這個模型是不是玩家操作、哪個動作對應哪個操作。平常在模型頁的「這是玩家控制的角色嗎？」選就好。沒有這個檔案，或 `player` 不是 `true`，檢視器就只有選動作播放。只有檢視器會讀它，跟檢查、發布、遊戲都沒有關係。

```json
{
  "player": true,
  "idle": "idle", "forward": "walk_forward", "side": "walk_side",
  "speed": 5, "forward_pace": 1.2, "side_pace": 1.7,
  "face": "mouse",
  "buttons": [
    { "name": "橫滑", "clips": ["slide_left", "slide_right"], "input": "dash", "travel": "side", "distance": 3, "cooldown": 2.5 },
    { "name": "攻擊", "clips": ["swing_left", "swing_right"], "input": "attack" }
  ]
}
```

| 欄位 | 意思 |
|---|---|
| `idle`、`forward` | 站著、往前走的動作，一定要有。往後走是把 `forward` 倒著播 |
| `side` | 往自己的左邊走的動作，往右就倒著播。不寫就用 `forward` |
| `speed` | 全速每秒走幾公尺。不寫就照模型的大小估 |
| `forward_pace`、`side_pace` | 這個走路動作照原速播，等於每秒走幾公尺。走得比較快時會跟著播快一點，最多 3 倍，腳才不會滑。不寫就當成全速剛好是原速 |
| `face` | `move` 面向走的方向（不寫就是這個），`mouse` 面向滑鼠指的地方（手把用右搖桿） |
| `buttons` | 一個操作一筆。`clips` 寫兩個就每按一次換一個；`input` 是遊戲 `project.godot` 裡的按鍵動作名稱，遊戲還沒有就自動安排一個 |
| `key` | 不用遊戲的按鍵，自己選一個：`left`（滑鼠左鍵）、`space`、`e`、`q`、`f`、`c` |
| `travel`、`distance` | 做這個動作時身體移動幾公尺：`forward` 往前、`steer` 往走的方向、`side` 往左或右（`clips` 第一個是往左，第二個是往右）。`distance` 不寫就是模型最長邊的 1.5 倍 |
| `cooldown` | 隔幾秒才能再按一次。不寫就沒有限制 |

走路的按鍵用遊戲的 `move_left`、`move_right`、`move_up`、`move_down`，瞄準用 `aim_left` 那四個；遊戲沒有就用 WASD、方向鍵和手把的搖桿。模型裡沒有的動作會略過；`idle`、`forward` 沒有的話，檢視器會說明原因，改成選動作播放。

### 動作的檢查

程式逐格量（每秒 30 格）的項目和容許值。不寫就照「模型最長的一邊 × 比例」；要改寫在 `checks.motion`，單位公尺，只有你能改：

| 名稱 | 檢查什麼 | 比例 |
|---|---|---|
| `below_ground` | 最多可以低於地板多少 | 0.035 |
| `loop_gap` | 循環的頭尾最多差多少（或平常一格的移動量） | 0.01 |
| `jump` | 相鄰兩格最多移動多少 | 0.2 |
| `outside` | 最遠可以超出靜止時的範圍多少 | 0.75 |
| `stretch` | 表面的一條邊最多被拉長多少（權重刷錯、手腳黏在身體上時會很大） | 0.07 |

```json
"checks": { "max_bones": 80, "motion": { "below_ground": 0.05, "clips": { "dive": { "below_ground": 2 } } } }
```

另外也檢查：動作不多不少、長度和循環跟規格一致、真的有在動、每個點都有跟著骨頭、骨頭數上限、**靜止時的外形跟通過的外形完全相同**。每個動作會拍 6 個時間點拼成一張 `anim-<動作>.png`；有骨架的另外拍一張 `joints.png`，把影響最大的 6 根骨頭各彎 60 度，看關節有沒有塌掉。

有些下載的角色，腳的骨頭沒有接在小腿底下（用 IK 控制腳的骨架，匯出後就是這樣），只彎小腿時腳會留在原地。工具會看動作：腳的位置在每個動作的每一格都跟著小腿、表面也連在一起，彎小腿時就讓腳一起動，並在結果裡寫出來。拉長的上限不變；沒有動作，或動作裡沒有跟著的，照樣算沒過。

程式量不出「手穿過身體」「動作不自然」，要靠審查者看連續圖，**最後請你在檢視器按數字鍵播放來看**。

## 遊戲的約定

1. 主場景啟動完成時印 `BOOT_OK`，不能有任何 Godot 錯誤訊息。
2. 所有隨機用固定種子的亂數，否則每輪截圖不同。
3. 模型只從 `core/models.gd` 拿：場景放 `ModelSlot` 節點並填 `model_name`，程式用 `Models.create("名稱")`。播動作用 `Models.play(節點, "walk")`，要等它播完寫 `await Models.play(節點, "wave").animation_finished`；用方塊代替時有同名、同長度的空動作。尺寸從 `Models.contracts["名稱"]` 讀，不要照方塊寫死。
4. 每個新功能至少一個測試：單元測試 `test/unit/test_*.gd`（GUT），或情境 `test/scenarios/*.gd`。
5. 新專案的範本已經有全螢幕（`systems/screen.gd`）：匯出的遊戲一打開就是全螢幕，F11 或暫停選單切換（Esc 是暫停，不離開全螢幕），按視窗的最大化也會變成全螢幕。用編輯器執行、試玩、截圖時先是視窗。以前建立的專案不會自動加上。
6. 執行時要存檔用 `user://`，不要寫進遊戲資料夾。新專案的範本已經有多語言、手把和存檔的底子，見下面「文字、按鍵、存檔」。
7. 原始碼照 `prompt.md` 的「程式架構」分層（`core/`、`entities/`、`systems/`、`ui/`，`main.gd` 只做組裝），由 `checks/arch_check.py` 檢查；職責混雜、複製貼上這類程式判斷不了的，交給程式審查者。不限制檔案行數。換架構時，`prompt.md` 那一節和 `arch_check.py` 開頭的 `RULES` 要一起改。

### 文字、按鍵、存檔

新專案的範本已經做好，由 `checks/basics_check.py` 檢查，違反就不通過。以前建立的專案不受影響，也不會自動加上。

**文字**

- 玩家看得到的字都在 `texts/texts.csv`，一列一句、一欄一種語言（繁中 `zh_TW`、簡中 `zh_CN`、英文 `en`、日文 `ja`、韓文 `ko`）。程式和場景只寫代號，例如 `MENU_RESUME`；要填數字、名稱的寫 `tr("HUD_SCORE").format({"n": 3})`。
- 繁中和英文每一句都要翻。其他三種先留空，整欄空白的語言在遊戲裡選不到；開始填了就要填完。
- 要多支援一種：把那一欄填完就好，不用改程式。這五種以外的，再加一欄，並在 `systems/language.gd` 的 `FONTS` 加那種語言的字型。
- 第一次打開照電腦的語言，沒有那種語言就用英文；之後記住玩家選的。
- 字型用玩家電腦裡 Windows 內建的（微軟正黑體、微軟雅黑體、Yu Gothic UI、Malgun Gothic、Segoe UI），`assets/fonts/` 只寫了名稱，**沒有附字型檔**，所以沒有授權要附。想讓每台電腦看起來都一樣，要自己放可以附進遊戲的字型，例如 [Noto Sans CJK](https://github.com/notofonts/noto-cjk)（SIL OFL 1.1），再改 `assets/fonts/` 裡的 `.tres`，並記下來源和授權。不要把 Windows 的字型檔複製進遊戲，它的授權不准。

**按鍵**

| 動作 | 鍵盤 | 手把（Xbox 的叫法） |
|---|---|---|
| 移動 `move_left`、`move_right`、`move_up`、`move_down` | WASD、方向鍵 | 左搖桿、十字鍵 |
| 確認 `ui_accept` | Enter、空白鍵 | A |
| 取消 `ui_cancel` | Esc | B |
| 暫停 `pause` | Esc、P | Start |
| 全螢幕 `fullscreen` | F11 | 沒有，從暫停選單切換 |

- 每個動作都要綁手把，不用的寫進 `RULES` 的 `no_gamepad`。
- Esc 打開和關掉暫停選單，B 只會關掉它。Esc 不會離開全螢幕，要用 F11 或暫停選單裡的「切換成視窗」。
- Esc 同時是取消和暫停：自己加的選單收到取消要攔下按鍵（照 `ui/pause_menu.gd`），不然關掉它的同一下會打開暫停選單。

**存檔**

- 一律用 `core/save_file.gd` 的 `SaveFile`，寫法在檔案開頭。範本只用它存了玩家的設定（`systems/settings.gd`），遊戲進度要存什麼由你的遊戲決定。
- 存檔裡有版本號。以後改了格式，版本加 1、多寫一個升級函式和一個測試，舊存檔打開時就會一版一版升上來；升級前的原檔會留著。
- 每次存檔都留上一份當備份。存檔壞了就讀備份，壞掉的那份另外留著。比遊戲新的存檔不會被蓋掉。

**例外**：真的不是給玩家看的字，或真的要自己寫檔案，在那一行最後寫 `# 不翻：原因`。整項不需要的話，改 `basics_check.py` 開頭的 `RULES`，`prompt.md` 那一節也要一起改。

工具檢查和截圖時，會讓遊戲以為是第一次打開（不讀也不改你自己玩的存檔），語言跟著工具的語言。你按「試玩」時用的是你自己的存檔。

### 聲音

只能用 `Sounds`（`core/sounds.gd`）播，名稱照 `sounds/sounds.json`，直接寫字串：

| 寫法 | 用途 |
|---|---|
| `Sounds.play("jump")` | 播一次音效；清單標了循環的會一直播，用 `Sounds.stop("jump")` 停 |
| `Sounds.play_at("boom", global_position)` | 有位置的音效，2D、3D 都可以 |
| `Sounds.play_music("bgm")`、`Sounds.stop_music()` | 背景音樂，一次一首 |
| `Sounds.count("jump")` | 播過幾次，給測試和情境用，例如「跳一次剛好播一次」 |

### 情境（acceptance/ 是你的，test/scenarios/ 是 AI 的）

情境就是「自動操作遊戲並檢查結果」的小腳本，兩個資料夾的格式一樣：

```gdscript
extends RefCounted

func run(t) -> void:
	Input.action_press("interact")
	await t.frames(10)
	Input.action_release("interact")
	t.check(t.scene().get_node("UI/Label").text == "count: 1", "按一次鍵，次數應該是 1")
```

`t.scene()` 是主場景，`t.frames(n)` 等 n 個物理幀，`t.check(條件, 沒過時的說明)`。一個情境至少要檢查一件事，沒檢查也算沒過。

## 開發計畫（plan.json）

用法見 [usage.md](usage.md#開發計畫把大遊戲拆成小任務一次做一個)。放在專案資料夾，平常用介面改就好；也可以自己寫好再匯入（`plan import plan.json`，不用 AI）。不是一定要有。

```json
{
  "title": "第一個能玩的版本",
  "goal": "一隻螃蟹在沙灘上走路、打跳跳蝦",
  "questions": [],
  "stages": [
    {
      "title": "走路和打鬥",
      "question": "橫著走好玩嗎？",
      "tasks": [
        {
          "id": "t1",
          "title": "螃蟹橫著走",
          "do": ["左右每秒 4 公尺，前後每秒 2 公尺", "數字放 data/balance.json"],
          "dont": ["還不要做攻擊和敵人"],
          "files": ["entities/crab/", "data/balance.json", "main.gd", "main.tscn"],
          "done": ["按住右 1 秒，往右移動 3.5～4.5 公尺"],
          "tests": ["test/scenarios/crab_walk.gd"]
        }
      ]
    }
  ]
}
```

| 欄位 | 說明 |
|---|---|
| `title`、`goal` | 計畫名稱、做完會怎樣（`goal` 可以空著） |
| `questions` | AI 不確定、要問你的。你看過就可以清掉 |
| `stages` | 段落，照順序做。`question` 是玩完要回答的問題，可以空著 |
| `id` | 任務的代號，用來對應進度，不要改。沒寫會自動補 |
| `do`、`dont`、`done` | 要做的事、不做什麼、怎樣算完成，一條一筆，都不能空 |
| `files` | 可以動的檔案，相對於遊戲資料夾。`systems/crab/` 是整個資料夾，可以用 `*`（例如 `data/*.json`），但不能寫成全部都能動。AI 本來就不能改的（`acceptance/`、`shots.json`…）不能列 |
| `tests` | 要附的測試：`test/unit/test_名稱.gd` 或 `test/scenarios/名稱.gd`，AI 寫。也可以列你自己寫好的 `acceptance/名稱.gd` |

做模型的任務多寫 `model`，不用寫 `files`、`tests`：

```json
{ "title": "螃蟹的模型", "model": "crab", "wait": true, "do": ["低面數的紅色螃蟹，大約 1 公尺寬", "動作：站著、橫著走、揮鉗子"] }
```

| 欄位 | 說明 |
|---|---|
| `model` | 模型代號，也就是 `models/` 裡的資料夾名稱。還沒建立也可以先寫；同一個模型只能排一次 |
| `wait` | `true`（沒寫也是）：排在後面的任務要等它發布才開始。`false`：可以同時做 |
| `do` | 要做成什麼樣，不能空。建立模型時照它寫規格 |
| `dont`、`done` | 可以不寫。`done` 是你看模型時要確認的，程式不會檢查 |

它算不算完成由程式看：已經發布、發布檔沒被改過、接合規格沒再改過，而且列在 `uses_models`。

改了 `do`、`dont`、`files`、`done`、`tests` 就算不同的任務，之前做到一半的不算；只改 `title` 沒關係。進度記在 `workspace/plan-progress.json`，不要手動改。

### 好幾個計畫（plans/<代號>.json）

`plan.json` 是第一個計畫（遊戲本體，指令裡叫 `main`）。其他的放在 `plans/<代號>.json`，格式一樣，進度在 `workspace/plan-progress-<代號>.json`。代號用小寫英文和數字，2～20 個字，第一個是英文。

| 東西 | 規定 |
|---|---|
| 試玩場 | `playgrounds/<代號>/try.tscn`，由這個計畫的第一個任務做出來。`playgrounds/<代號>/` 不用寫進 `files`，每個任務都能改 |
| 情境測試 | 檔名用 `<代號>_` 開頭，例如 `test/scenarios/stack_fall.gd`，工具會在它的試玩場裡跑。遊戲本體的不能用別的計畫的代號開頭 |
| `files` | 不能跟別的計畫重疊；遊戲本體以外的不能列 `main.gd`、`main.tscn` |
| 按鍵、文字 | `project.godot` 只能在 `[input]` 加 `<代號>_` 開頭的動作；`texts/texts.csv` 只能加 `<大寫代號>_` 開頭的代號 |

計畫之間的約定寫在最外層，跟 `stages` 並排，沒有就不用寫：

```json
"gives": [{ "id": "tower", "text": "疊起來的塔。count 說現在幾層，疊上去時發出 changed(幾層)", "scene": "systems/stack/tower.tscn",
            "methods": [{ "name": "count", "args": [], "returns": "int" }], "signals": [{ "name": "changed", "args": ["int"] }] }],
"needs": ["main.hero"]
```

| 東西 | 規定 |
|---|---|
| `gives` | 給別的計畫用的。`scene` 是這個計畫自己的 `.tscn`；型別照 GDScript 寫。負責做它的任務要附 `test/scenarios/part_<代號>_<id>.gd` |
| `needs` | 需要別的計畫的，寫成 `代號.id`，遊戲本體是 `main.id`。遊戲本體不能有 `needs`。還沒有小測試的話，第一個任務要附 |
| 替身 | `playgrounds/<自己的代號>/stand_ins/<代號>_<id>.tscn` |
| 怎麼拿 | 試玩場裡 `preload("res://core/parts.gd").create("stack.tower")`。`core/parts.gd`、`core/parts.json` 由工具放，AI 不能改 |

## 鏡頭清單（shots.json）

```json
{
  "shots": [
    { "name": "01-after-press", "scenario": "press_key",
      "describe": "畫面中間有一座塔，左上角文字是 count: 1" }
  ]
}
```

| 欄位 | 意思 |
|---|---|
| `name` | 截圖檔名：文字、數字、底線、連字號，不能重複 |
| `scenario` | 跑完哪個情境後拍（`acceptance/` 或 `test/scenarios/` 的檔名，不含 `.gd`） |
| `describe` | 這張圖應該看到什麼（給視覺審查者對照） |
| `language` | （選填）用哪種語言拍，例如 `"en"`；沒寫就跟著工具的語言。英文通常比較長，重要的畫面可以多拍一張 |

截圖大小由設定的 `viewport` 決定。至少要有一張。
