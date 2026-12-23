# 使用說明

安裝步驟在 [README 的「安裝」](../README.md#安裝)。**以下指令裡的 `python`，都是指 `.venv/Scripts/python.exe`**。

安裝的補充說明：
- 做模型要用 Godot 與 Blender，做遊戲要用 Godot，位置由環境變數 `GODOT`、`BLENDER` 決定，或在 `flow.config.json` 填 `godot_bin`、`blender_bin`（優先）。檢查時會跳出 Godot 視窗截圖，**不要最小化**。
- 新增專案會從 `GUT_DIR` 指的資料夾複製 GUT（單元測試套件）進遊戲，版本要是 9.7.1。

## 圖形化介面（不想打指令就用這個）

雙擊根目錄的 `gui.bat`（PowerShell：`.\gui.ps1`，被執行原則擋下時改用 `powershell -ExecutionPolicy Bypass -File .\gui.ps1`；或直接執行 `.venv/Scripts/python.exe gui/server.py`），瀏覽器會自動打開 `http://127.0.0.1:8765/`。下面所有指令與要寫的檔案，都能在介面上完成：

| 分頁 | 能做什麼 |
|---|---|
| 總覽 | 模型、程式、組合三邊的狀態，「下一步」該做什麼（會提醒哪些檔案還有【】沒填、哪一版還沒試玩）；試玩，並決定要不要收下這一版。左下角「環境」顯示 Godot、Blender、GUT、Claude Code 找不找得到 |
| ① 模型 | 新增模型（選 AI 寫腳本，或自己在 Blender 做）；編輯 spec.md／spec.json／checklist.md／human-feedback.md；選參考圖和素材圖片、填素材的來源和授權；做模型（可乾跑）；排隊做多個模型；開檢視器；發布／撤回；加規則 |
| ② 程式 | 看程式能不能開始、過了沒；編輯 prompt.md／TASK.md／human-feedback.md／驗收清單／shots.json；寫程式（可乾跑）；只跑檢查；加規則 |
| ③ 組合 | 看能不能組合、還缺什麼；組合（可乾跑）；用真模型只跑檢查；匯出執行檔 |
| 音效 | 列出遊戲要用的聲音：用工具合成或選檔案、填來源和授權、檢查、試聽、發布 |
| 執行紀錄 | 每次執行的報告、每一輪的訊息、截圖與「應該看到什麼」 |
| 設定 | 每個角色用哪個 AI 模型、輪數、審查者開關、工具位置、遊戲資料夾 |
| 進階 | AI 角色指令（agents/*.md，唯讀；agents.local/ 的客製版可改）、模型通用清單、設定原始檔 |

介面只接受本機連線，只能改你該寫的檔案（build_model.py 等由 AI 管的檔案、工具內建的 agents/ 只能看），也只能執行協調器的既有指令。

關閉介面：在 `gui.bat`（或 `gui.ps1`）開出的視窗按 Ctrl+C。

## 0. 專案：一個遊戲一個資料夾

你的東西都放在 `projects/<專案名>/`：設定、`TASK.md`、`prompt.md`、`human-feedback.md`、驗收清單 `checks/`、`agents.local/`、`models/`、遊戲資料夾、執行紀錄 `workspace/`。**以下文件裡的 `models/…`、`workspace/…`、`flow.config.json` 等路徑，都是指目前專案資料夾裡的。**

```
python orchestrator.py new-project game-example                  # 建立專案，遊戲資料夾叫 game
python orchestrator.py new-project forest --game forest-rpg      # 遊戲資料夾自己取名
python orchestrator.py new-project forest --path "D:/games/forest"  # 放在別的位置
python orchestrator.py use game-example                          # 切換目前專案
python orchestrator.py status --project forest                   # 其他指令加 --project，可以只對某個專案執行一次
```

- 介面上方的下拉選單就是目前專案，旁邊「＋ 新增專案」。有工作在跑時不能切換。
- **預設一次只能跑一個工作**（要同時跑見[下面](#同時跑多個工作)）：介面和終端機、不同專案都一樣，第二個會被擋下並告訴你是哪個工作在跑（終端機的回傳碼是 4）。工作被強制結束的話，下一個工作會自動清掉留下的鎖、先還原檔案再開始。鎖是 `projects/.lock`；如果專案資料夾在電腦之間同步，看到「別台電腦留下的鎖」，確認那台沒有在跑之後再自己刪掉它。
- 新增專案會從 `templates/` 建立設定、任務、清單和 `models/_released/`；遊戲資料夾是一個最小的 Godot 專案（含 GUT、`shots.json`、一個範例情境和單元測試，`.gitignore` 排除 `.godot/`、`build/`），並執行 `git init -b main`（不 commit）。做遊戲前，遊戲資料夾要有第一個 commit。
- **放在別的位置**（`--path`，或介面新增專案時的「位置」）：要寫完整路徑，資料夾必須是空的或還不存在；不能在工具資料夾裡面、不能包住工具、不能跟其他專案互相包住。位置記在 `projects/.registry.json`。那個資料夾之後不見了（例如隨身碟沒插），工具會告訴你原本在哪裡，不會自動重建；搬到新位置的話，改 `projects/.registry.json` 裡的路徑。
- `projects/` 整個不在工具的版控裡，`git pull` 更新工具不會動到它。工具新增的設定項目，你的設定檔裡沒有也沒關係，會用 `templates/flow.config.json` 裡的預設值（在介面的「設定」存檔時，只會寫入你改過的項目，沒動的項目不會被寫進你的設定檔）；工具新增的範本檔，下次執行時會補進專案。

### 同時跑多個工作

在介面的「設定」把「同時最多跑幾個工作」（`max_parallel_jobs`）調到 2 以上，就能一邊做模型 A、一邊做模型 B 或寫程式。

- 每個工作改自己的副本，做完才搬回你的專案；遊戲資料夾會一直留在你的分支，不會切到 `auto/`。
- 介面下方的「輸出」會多一排按鈕，每個工作一個，點了就看那個工作的輸出，「停止」只停正在看的那一個。
- 強制停止模型的工作時，做到一半的那一輪不會搬回來；前面每一輪的版本在 `workspace/model-<名稱>-<時間>/snapshots/`。
- 排隊會變成同時做那麼多個。
- **工作正在用的規格和驗收清單，途中不能改**，存檔時會擋下並告訴你是哪個工作在用。做模型時是那個模型的 spec.md、spec.json、checklist.md、參考圖，和共用的 `checks/model-checklist.md`；寫程式和組合時是 TASK.md、prompt.md、`checks/visual-checklist.md`，和遊戲用到的模型的規格。其他模型的規格、人類意見照常能改。想馬上改，就先停止那個工作。
- 途中要改檔案請用介面；用其他編輯器改、或合併分支，會被當成偷改而還原（還原前的版本在 `projects/.protect/recovered-<時間>/`）。
- 「其中最多幾個同時用 Godot／Blender」（`max_parallel_gates`，預設 1）：檢查和截圖會輪流做，免得電腦吃不消。
- 同時跑越多，AI 額度用得越快。工作在跑時不能切換專案，要對別的專案開工請用終端機加 `--project`。

### 做完會通知你

模型、寫程式、組合、排隊做完或卡住時，會跳一個 Windows 通知，說明做的是什麼、結果如何。排隊做好幾個時，全部做完才通知一次；乾跑不通知。

- 不想要就到介面的「設定」把「做完或卡住時跳 Windows 通知」取消（設定檔裡是 `notify_windows`）。
- 沒看到的話，先檢查 Windows 的「請勿打擾」有沒有開。通知會顯示成由 Windows PowerShell 送出，因為用的是 Windows 內建的功能，沒有另外安裝東西。
- 想改用別的方式（例如傳到手機），用 `notify_cmd` 填自己的指令。

### 看用了多少額度

每次叫 AI 之後，輸出會印一行「用量」；做完的報告（`REPORT.md`）最後有一張表，列出每個角色用了多少，介面的「執行紀錄」也看得到每次的合計。

- 金額是 Claude Code 在你的電腦上依價目表**估算**的，不是帳單。用訂閱方案時，可以拿來比較哪一次、哪個角色用得多。
- 訂閱方案的額度還剩幾成，工具查不到，請看 Claude 的用量頁。
- 逾時被中斷的那一次查不到用量，會寫「查不到」。乾跑沒有叫 AI，所以沒有用量。

## 1. 看目前狀態

```
python orchestrator.py status
```

列出每個模型：最近一次迴圈結果、有沒有發布、發布的版本、工坊版本是否比發布版新；以及程式（關卡 1B）、整體（關卡 2）各自過了沒、沒過的原因。

## 2. 第一段：做一個模型

先建立模型：在介面「① 模型」按「新增模型」，會產生 `models/<名稱>/` 與 spec.md、spec.json、checklist.md 範本，把 spec.md、spec.json 裡【】的地方填完（總覽頁會提醒哪些還沒填）。以下用 `axe` 當例子。`spec.json` 各欄位的意思見 [conventions.md](conventions.md#specjson)。

**兩種做法**，由 `spec.json` 的 `source` 決定：
- `script`（預設）：AI 寫 `build_model.py`，反覆改到通過。
- `manual`：你在 Blender 做好，存成 `models/<名稱>/source.blend`。跑 `model` 時不叫模型 AI，只檢查一次並給視覺審查者看；沒過就在報告列出問題，由你改完再跑一次。

**風格**：新增模型時選（低面數單色、手繪卡通、寫實，或不指定），每個模型各選各的。AI 照選的風格做，審查者也照那個風格的標準看；不指定就照 spec.md 的文字。也可以自己加風格，見 [conventions.md](conventions.md#風格style)。

**粗模以外多做哪些步驟**：新增模型時勾選（高模、拓撲、展 UV、烘焙、貼圖、綁骨架、做動畫…），每一步可以選 AI 做、你做、用現成素材。四個快速選項是「道具、有花紋、會動、全部」。不需要的不用勾：塔、簡單道具都不勾；有木紋的箱子勾「有花紋」；會開的門只勾「做動畫」；有現成高模的，存成 `inputs/high.blend` 再勾高模、拓撲、展 UV、烘焙。規則和檢查項目見 [conventions.md](conventions.md#可選步驟steps)。

有勾骨架或動畫的，會先做外形、通過後自動接著做動作，每一段各有自己的輪數上限；最少叫 4 次 AI（兩段各一次製作、一次審查）。

**參考圖（選填）**：想讓 AI 照著某張圖做，在模型頁的「參考圖」按「選擇圖片」，會自動取成 `ref` 開頭的檔名放進 `models/<名稱>/`。也可以自己放，檔名要用 `ref` 開頭（例如 `ref.png`、`ref-side.jpg`）。
- 格式 png／jpg／webp，最多 4 張、每張 5MB 以內；超過的會在終端機警告並略過，不會讓流程失敗。
- 模型開發者每輪動手前會看；視覺審查者拿角度最接近的截圖比對整體輪廓、比例、配色，**不會**因為細節沒有照片那麼多就挑錯。
- 要參考圖的哪些地方、哪些不用照做，寫在 spec.md 的「參考圖」段落。參考圖跟 spec.md 衝突時以 spec.md 為準。
- 介面的模型頁會顯示目前的參考圖。換了圖，下一輪一定會重新檢查與審查，不會沿用上一輪的結果。
- 每輪多看幾張圖，AI 用量會增加；發布的模型不會帶參考圖。

**素材圖片（選填）**：想把照片真的貼到模型上（例如實拍木紋），新增模型時勾「展 UV」和「貼圖」，貼圖選「現成素材」（自己拍的選「你做」）。模型頁會多一區「素材」：
- 按「選擇圖片」，圖片會放進 `models/<名稱>/inputs/`，檔名照原本的（png／jpg，每張 40MB 以內；檔名裡的空白和特殊符號會換成 `-`）。
- 每張圖片下面填來源、作者、授權，按「儲存來源和授權」，會寫進 `inputs/SOURCES.md`；直接改那個檔案也可以，兩邊是同一份。現成素材三格都要填，沒填齊不能開工。工具只檢查有沒有填，授權是不是真的，要自己看下載頁。
- 換掉同名的圖片會先問你；換掉或移除的圖片都搬到旁邊的 `_old/`，不會刪除。

```
python orchestrator.py model axe --dry-run --rounds 1    # 先乾跑一輪驗證流程
python orchestrator.py model axe                         # 真的跑
```

- `model axe`：對 `models/axe/` 跑模型迴圈
- `--dry-run`：AI 的部分用假回覆，關卡是真的跑（不消耗訂閱額度，但**這種通過不能發布**）
- `--rounds N`：最多幾輪（不寫用 `model_max_rounds`）；分外形、動作兩段的，每一段各算各的

結束後看 `workspace/model-axe-<時間>/REPORT.md`。

### 排隊做多個模型

```
python orchestrator.py model axe pickaxe shovel --rounds 3    # 照順序一個一個做
```

- 介面：「① 模型」左邊勾選要做的模型，勾的順序就是做的順序。看得到做到哪一個，還沒開始的可以移除。
- 開始前會顯示幾個模型、最多共幾輪，先估計用量。整段期間都算同一個工作，別的工作插不進來。
- 某一個沒過、卡住，或規格沒填好：記下原因，繼續做下一個。
- 找不到 Godot 或 Blender、Claude 沒登入或額度用完、某個模型每一輪 AI 都執行失敗：整個排隊停下，因為後面的也會失敗。
- 按「停止」會停掉目前這個，後面的不再開始。
- **不會自動發布**，通過的一樣要你看過再發布。總表在 `workspace/queue-<時間>/REPORT.md`。

## 3. 人類檢查點：自己轉著看，再發布

```
python orchestrator.py lab axe          # 開 Godot 檢視器視窗，操作方式見下面；關掉視窗就結束
python orchestrator.py release axe      # 你滿意了才發布
```

檢視器有兩種畫面，按 **Tab** 切換：

| 畫面 | 看得到什麼 | 用途 |
|---|---|---|
| 展示畫面（打開時先看到） | 天空、陽光、影子、乾淨的地面，光線跟新遊戲的預設畫面一樣 | 看做出來的效果 |
| 檢查畫面 | 灰背景、方格地板、座標箭頭、1.8 公尺人形 | 找問題、看大小和方向；審查用的截圖是這一種 |

操作：左鍵拖曳旋轉、滾輪縮放、數字鍵播動作（0 停止）。展示畫面還可以用右鍵拖曳轉動陽光（左右是方向，上下是高低），或按 ← →。

`release` 會檢查：最近一次迴圈是通過的、不是 dry-run、且通過之後來源檔（build_model.py 或 source.blend，有動作的還有 motion.py 或 motion.blend）、spec.json、spec.md、驗收清單（模型專屬的與 `checks/model-checklist.md`）、`inputs/` 裡用到的檔案、參考圖都沒有再被改動（新增或刪除參考圖也算）。任何一項不符就拒絕，並列出是哪些檔案。通過之後改了規格，就要重跑一次迴圈。

發布的是**審查過的那一份 `model.glb`**，不會重新匯出。發布時也會把當時的 `spec.md`、`spec.json` 存一份到 `models/_released/<名稱>/`，做遊戲時給 AI 看的是這份。之後你改工坊裡的 `spec.md`，不會影響已發布的版本。

不滿意：把意見寫進 `models/axe/human-feedback.md`，穩定的規則存起來，再跑一次：

```
python orchestrator.py add-check "斧頭刀口要與握柄平行，不是垂直" --model axe
```

（`--model axe`：存進這個模型專屬的清單；不加就是存進遊戲的清單。寫法要「看圖就能判斷」，不要寫「要好看」。）

## 4. 第二段：寫程式（模型用方塊代替）

```
python orchestrator.py gates                       # 只跑客觀關卡，不呼叫 AI
python orchestrator.py code --dry-run --rounds 1   # 乾跑：AI 用假回覆，關卡是真的跑
python orchestrator.py code                        # AI 反覆修改你的 Godot 遊戲
```

- 模型**不用**先做好或發布，只要 `uses_models` 列的模型都有填好的 `spec.json`：遊戲會照接合規格產生粉紅色方塊代替。
- 客觀關卡（1B）依序是：匯入 → 開機（要印出 `BOOT_OK`）→ 全部腳本可編譯 → 單元測試 `test/unit/` → 情境測試 `acceptance/`、`test/scenarios/` → 照 `shots.json` 截圖，另外加上自訂檢查 `extra_checks`（預設是架構檢查）。任何一行 Godot 錯誤訊息都算沒過。
- `gates` 的過關條件一樣，在遊戲的暫時副本裡跑，不會在你的遊戲資料夾留下檔案；檢查時遊戲改了受保護的檔案會還原，並算沒過；全部通過回傳碼才是 0。`gates --models real` 改用已發布的真模型。
- 通過後先試玩，滿意就收下，才進下一步。

### 試玩：好不好玩，要你自己玩過才知道

關卡只能確認「沒壞」。方塊版通過之後先玩玩看，再做模型比較不會白做。

在介面的「總覽」按「試玩」，或是：

```
python orchestrator.py play                                 # 開遊戲視窗，玩最近通過檢查的那一版，不呼叫 AI
python orchestrator.py playtest good                        # 好玩，收下這一版
python orchestrator.py playtest change --note "跳太低"       # 收下這一版，但要改（接著用下面的 feedback 整理）
python orchestrator.py playtest reject                      # 這一版不要
```

- 試玩開的是暫存副本，不切換你的分支、不動你的遊戲資料夾；還沒收下的版本也能玩。玩的時候可以繼續做別的事，也可以有其他工作在跑。`--models placeholder`、`--models real` 可以指定玩方塊版或真模型版。
- **收下**：把 AI 的這一版放進你的遊戲（把 `auto/…` 分支接到你原本的分支後面），之後都以它為底。你的分支在 AI 開工之後有別的新修改、或有還沒 commit 的檔案，就會停下來說明，不會硬合併。要等其他工作都結束。
- **收下，但要改**：除了收下，還會接著整理你的意見（見下一節）。不想整理，就按「不用整理，原話交給 AI」（指令加 `--raw`）：你的話原樣加進 `human-feedback.md`，下一次「寫程式」交給 AI，但沒有程式會檢查它有沒有改好。要先收下才能接著改；沒有收下的話，下一次會從你原本的分支重做，看不到這一版。
- **這一版不要**：你的遊戲維持原樣。`auto/…` 分支還在，不會刪掉。
- 還沒試玩就做模型或匯出，只會提醒一聲，照樣可以開始。不想要提醒：同一版按「這一版不用提醒」；整個專案到「設定」取消「提醒我先試玩」（設定檔裡是 `playtest_reminder`）。
- 遊戲印出的錯誤記在 `workspace/playtest-<時間>/REPORT.md`。遊戲是 AI 寫的程式，執行時跟你有一樣的權限；試玩前後會比對工具本身、檢查程式和驗收情境，被改過會警告，但不會自動還原（分不出是不是你自己改的）。

### 試玩意見變成驗收條件

「跳太低」這種話，AI 改完你還是得自己再玩一次才知道改好沒。這一步把它變成程式能檢查的條件，以後每次檢查都會照它判斷，不會又退回去。

1. **整理**（用 AI，通常呼叫 1 次，最多 4 次）：AI 看著你剛玩的那一版，把每一句整理成下面其中一種。它只有唯讀工具，什麼都改不了。

   | 種類 | 例子 | 寫到哪裡 |
   |---|---|---|
   | 驗收情境 | 「跳太低」→ 跳躍最高點至少 2 公尺 | `acceptance/<名稱>.gd` |
   | 視覺驗收清單 | 「分數被擋住」→ 左上角的分數完整露出 | `checks/visual-checklist.md`，需要時在 `shots.json` 多一張截圖 |
   | 這次的任務 | 「手感怪怪的」：量不出來，下次試玩你再確認 | 只寫進 `TASK.md` |
   | 模型的意見 | 「塔太胖」 | `models/<名稱>/human-feedback.md` |
   | 要問你 | 看不懂，或跟現有條件衝突 | 不寫。按「回答」補一句再重新整理 |

2. **試跑**（工具，不用 AI）：每個情境在你剛玩的那一版跑兩次，告訴你量到多少。
   - **現在沒過**：抓得到你說的問題，正是要的。
   - **現在就會過**：沒抓到問題，多半是數字太寬鬆，改一下再試跑。
   - **跑不起來、兩次結果不一樣**：AI 會重寫一次；還是不行就不能採用。
3. **你確認**：在「總覽」的「確認驗收條件」逐條勾選，可以改數字（要先「用新數字再試跑」）、看程式碼；會取代舊條件的，新舊都列出來。按「確認」之前，驗收標準完全不會變。
4. **寫進去**：工具一次寫好、在遊戲資料夾存一個 commit；中途失敗就全部改回去。前三種還會列在 `TASK.md` 的「試玩意見」那一段（下次確認時換掉）。改之前的內容另存在 `workspace/feedback-<時間>/before/`。
5. 接著「寫程式」，會以你收下的那一版為底來改。新的一版通過後，「試玩」會列出你上次說的每一句，讓你對照改好了沒。

```
python orchestrator.py feedback                              # 整理並試跑（不寫 --note 就用試玩卡片存的意見）
python orchestrator.py feedback try --numbers "1.min_height=2.5"   # 改第 1 條的數字再試跑
python orchestrator.py feedback apply --pick 1,3             # 第 1、3 條寫進驗收標準
```

試跑只證明「現在這一版沒過」，不保證量的就是你說的那件事。確認前看一下量到的數字合不合理。

## 5. 第三段：組合（用已發布的真模型）

```
python orchestrator.py run
```

- 開工前檢查，任何一項不符就不開始並說明原因：用到的模型都已發布、發布後接合規格沒改過；你目前分支上的程式就是通過關卡 1B 的那一份（還沒合併會告訴你合併哪個分支），通過後程式和接合規格都沒改過。乾跑的通過不算，除非這次也是乾跑。
- 第 1 輪先直接檢查，不叫遊戲 AI：模型是不是發布的那一份 → 方塊 → 真模型。過了就完成；沒過才讓 AI 改程式。
- 用方塊會過、換成真模型就沒過，報告會標「接合問題」。多半是遊戲照方塊的樣子寫死了。

以下 `code` 和 `run` 都一樣：
- 遊戲資料夾還沒用 git 的話，會自動 `git init`，並把目前的檔案存成第一個版本（分支 `main`）。
- 遊戲資料夾有還沒 commit 的修改，會直接擋下並列出是哪些檔案。請先自己 commit，工具不會替你存。
- 開始時記下你原本的分支（例如 `main`），另開分支 `auto/code-<時間>`（寫程式）或 `auto/<時間>`（組合）給 AI 改，每輪一個 commit。**你原本的分支不會被動到。**
- 結束時（不管通過、失敗、出錯、或在命令列按 Ctrl+C）會自動切回你原本的分支。AI 的修改留在 `auto/<時間>`。
- 在介面按「停止」是強制結束，工具來不及切回去，遊戲資料夾會暫時停在 `auto/<時間>`。下次再開始時，工具會先發現「上次沒收尾」，把留下的修改存進那個 `auto/` 分支，再切回你原本的分支，然後才開始。
- 強制結束時，工具也來不及還原「AI 開發者這一輪改過的受保護檔案」（見 [rules.md](rules.md) 的保護機制）。介面按「停止」後會馬上照硬碟上的快照改回來，執行紀錄裡會列出還原了哪些檔案。如果是關掉視窗或當機，下次開始任何工作時會先還原。被改回來之前的版本另存在 `projects/.protect/recovered-<時間>/`，萬一那是你停止後自己改的，可以從那裡拿回來。
- 結束後看 `workspace/<時間>/REPORT.md`（寫程式是 `workspace/code-<時間>/`），再用上面的「試玩」親自玩，滿意才收下。

### 音效

在介面的「音效」頁做。每個音效的步驟：**加進清單 → 放音檔 → 自動檢查 → 你聽 → 發布**。寫程式不用等：還沒發布的會用短嗶聲代替；「組合」之前才要全部發布。

- **音檔從哪來**：
  - **工具合成**（只有短音效）：選種類（跳、得分、按鈕、受傷、爆炸、發射、升級），一次聽 5 個，不喜歡就「再產生 5 個」。復古遊戲風，不用 AI、沒有外部素材。清單會記下種類和編號，同樣的編號一定做出一樣的檔案。
  - **自己的檔案**：WAV、OGG、MP3，最大 30 MB。短音效建議 WAV，音樂建議 OGG。
- **來源和授權**：下載的素材要填作品名稱、網址、授權、取得日期；要標作者的授權還要填作者。只收 CC0、CC BY、OGA-BY；不可商用（NC）、要求相同方式分享（SA）、GPL、來源不明的不收。工具只能檢查有沒有填，不能確認網站上寫的是真的。
  找素材可以從 [Kenney](https://kenney.nl/assets)（CC0）開始；[Freesound](https://freesound.org/)、[OpenGameArt](https://opengameart.org/) 每個檔案的授權不同，要逐個看。
- **檢查**（用 Godot，不用 AI）：讀得出來、不是無聲、沒有破音、開頭沒有長空白、長度合理（短音效 15 秒內、音樂 2 秒到 15 分鐘）。**好不好聽、音量搭不搭，要你自己聽**，試玩時也要留意。
- **發布**：遊戲只會用發布過的。之後換了音檔，要重新檢查、聽過、再發布；舊音檔搬到 `sounds/_old/`，不會刪除。
- 寫程式的 AI 只能播清單上的聲音：名稱寫錯、清單上的沒用到、不用 `Sounds` 自己播，都不會通過。
- 改了什麼要重跑：

  | 改了 | 要重跑 |
  |---|---|
  | 名稱、種類、循環 | 寫程式、組合 |
  | 音量、換音檔並發布 | 組合 |
  | 說明、來源 | 都不用 |

**舊專案**（在有這個功能之前建立的）不受影響。想用的話，在「音效」頁按「加入音效功能」（或 `python orchestrator.py sound setup`）：遊戲多 `core/sounds.gd`、`assets/audio/sounds.json` 和 `project.godot` 裡的一行，`checks/arch_check.py` 允許 `Sounds`，並存成一個 commit。你改過 `arch_check.py`、工具不知道加在哪裡時，會停下告訴你要加哪一行，什麼都不動。`prompt.md` 不會自動改，請自己在「程式架構」補上 Sounds。

```
python orchestrator.py sound list                            # 每個音效的狀態
python orchestrator.py sound synth jump --recipe jump --seed 3   # 合成
python orchestrator.py sound check jump                      # 檢查
python orchestrator.py sound release jump                    # 你聽過之後發布
```

### 匯出成執行檔

```
python orchestrator.py export
```

- 第一次要先下載 Godot 的匯出範本：Godot 選單「編輯器 > 管理匯出範本」，版本要跟你的 Godot 一樣。
- 只有通過關卡 2（`run`），而且之後程式、接合規格、模型都沒再改過的版本才能匯出。遊戲資料夾有還沒 commit 的修改也會擋下。
- 在暫時副本裡匯出，然後開一次執行檔（會跳出遊戲視窗，幾秒後自動關閉），要印出 `BOOT_OK`、沒有任何錯誤才算成功。
- 旁邊會有 `CREDITS.txt`：音效和模型素材（`inputs/SOURCES.md`）的來源和授權，加上 Godot 和它用到的元件的授權文字。給別人玩時要一起附上。你自己放進遊戲的圖片、字型，來源工具不知道，請自己補。
- 成品在遊戲資料夾的 `build/<時間>/<專案名>.exe`，單一檔案，每次匯出一個新資料夾，不會蓋掉舊的。測試、驗收情境、GUT 不會包進去。
- 要改圖示、版本等設定，用 Godot 改 `export_presets.cfg`；設定名稱要留著 `Windows Desktop`，`exclude_filter` 裡的 `test/*, acceptance/*, addons/gut/*` 不能拿掉。

## 6. 組合時發現模型有問題

審查者最後附的 JSON 裡，每筆缺陷都要標 `target`（`"遊戲"` 或 `"模型"`）。有 `"target": "模型", "model": "axe"`、而且嚴重度高或中的缺陷時，協調器會：

1. 把缺陷寫進 `models/axe/reopen.md`
2. 自動撤回 axe 的發布（`release.revoked.*.json`）
3. 停止遊戲迴圈，報告狀態 `blocked_on_model`

接著你重跑 `model axe`（開發者第 1 輪就會看到退件內容，通過後退件檔自動改名為 `reopen.done.*`），再 `release axe`，然後才能再做一次遊戲。

撤回發布用：`python orchestrator.py unrelease axe`。

## 7. 換成你自己的模型／遊戲

- 新模型：在介面「新增模型」，寫 `spec.md`、`spec.json`（客觀檢查條件＋截圖角度）。遊戲要用的模型，名稱要在 `flow.config.json` 的 `uses_models` 裡（新增時可以勾選順便加入；遊戲用到哪些，就要先發布哪些）。
- 新遊戲：新增一個專案（見第 0 節），每個遊戲各自有設定、模型和紀錄。
- 遊戲與模型要遵守的約定、鏡頭清單 `shots.json` 的格式，見 [conventions.md](conventions.md)。

## 8. 改了工具之後：跑自動測試

改了 `orchestrator.py`、`gates/`、`gui/` 之後，跑一次確認之前修好的行為沒被改壞：

```
.venv/Scripts/python.exe tests/run_tests.py              # 全部
.venv/Scripts/python.exe tests/run_tests.py lock gates   # 只跑 tests/test_lock.py、tests/test_gates.py
```

會跳出 Godot 視窗截圖，不要最小化。介面的網頁用 Windows 內建的 Edge 在背景測試。

- 每一組測試（`tests/test_*.py`）各自在系統暫存區建一份工具副本，用「假的 claude」（`tests/fake_claude.py`）跑實際流程。**不呼叫真的 Claude、不消耗訂閱額度、不動你真正的專案和遊戲。** 同時跑幾組由環境變數 `JOBS` 決定（預設 3）。
- 每一組印出 `PASS` 或 `FAIL`，沒過的項目會列出來，最後一行是總結。
- 全部通過會自動刪掉副本；有失敗會保留副本並印出位置，方便查原因。
- 如果是**故意**改變某個行為（例如改了退件規則），測試也要跟著改，不然會顯示失敗。
