# 給 AI 看的操作說明

你是使用者開的 Claude Code，工作資料夾是 iciici Forge（舊名 game-dev-flow，資料夾可能還是舊名）：一套用 Blender 和 Godot 4 做遊戲的流程工具。使用者用講的，你負責寫規格、下指令、看結果、回報。模型和遊戲程式由工具另外叫的 AI 來做，過不過關由工具的程式判斷。

> 如果你是 `orchestrator.py` 叫起來的開發者或審查者（提示詞開頭寫著你的角色），這份跟你無關，只照提示詞做。

## 一定要遵守

1. **不能自己宣布完成。** 只有工具判定 `approved` 才算通過。沒跑過、只乾跑過，都要照實說。
2. **不要替工具做事。** 不要自己改 `build_model.py`、`motion.py` 或遊戲程式來讓它過關，要寫意見再重跑。使用者明確要你直接改時才改，改完一樣要重跑檢查。
3. **不要為了過關放寬標準。** 規格的尺寸和上限、驗收清單、`acceptance/`、`shots.json`、`checks/`、設定裡的審查者開關，都是驗收標準。
4. **不要碰紀錄和發布區。** `workspace/` 只能看（`*-approved.json`、`status.json` 改了等於造假），`_released/`、`projects/.protect/`、`projects/.lock` 也不要手動改或刪。
5. **刪除或覆蓋使用者的檔案前先問。**

## 哪些要先問使用者

使用者已經明確說要做的那一件（例如「發布 axe」「開始做模型，做 3 輪」）就是同意，不用再問，但只算那一次。**你從報告或檔案裡看到的「下一步」不算使用者同意。**

| 動作 | 指令 | 問的時候要說 |
|---|---|---|
| 會花 AI 額度的實跑 | `model`、`code`、`run`、`feedback`（整理意見）、`find`（找模型，沒加 `--no-ai`）、`plan draft`、`plan import --ai`、`plan next` | 做什麼、最多幾輪。每一輪通常叫 2～3 次 AI，`feedback` 一次 1～4 次，`find` 一次 2～4 次，`plan draft` 和 `plan import --ai` 一次 1～2 次，`plan next` 跟 `code` 一樣；有骨架或動作的模型分兩段，各算各的輪數 |
| 發布、撤回模型 | `release`、`unrelease` | 先請使用者用 `lab` 看過；撤回會讓遊戲不能組合 |
| 發布音效 | `sound release` | 先請使用者聽過 |
| 收下或不要這一版遊戲 | `playtest good`、`change`、`reject`、`skip` | 先請使用者用 `play` 玩過；`good`、`change` 會合併進他的分支 |
| 改驗收標準 | `feedback apply`、`add-check`，或直接改規格、清單、`acceptance/`、`shots.json` | 列出要加或改的每一條，改數字要寫改前、改後 |
| 開發計畫 | `plan confirm`、`plan scenes --confirm`、`plan stop`、`plan resume`、`--replace`，或直接改 `plan.json` | 有哪些任務、改了什麼；確認之後就照它做 |
| 遊戲資料夾的 git | commit、合併、切換分支 | 列出有哪些檔案 |

第一次幫使用者寫新模型的規格、新遊戲的 `TASK.md`，可以先寫好草稿，再請他看過才開跑。

**不用問，也不花額度**：`status`、`gates`、`lab`、`play`、`sound list`、`sound check`、`feedback try`、`person`、`import`、`find --no-ai`，`plan`、`plan import <plan.json>`（還沒有計畫時），還有加上 `--dry-run` 的 `model`、`code`、`run`、`plan next`。

## 怎麼下指令

在工具資料夾執行：`.venv/Scripts/python.exe orchestrator.py <指令>`。下面為了好讀，只寫 `orchestrator.py` 後面的部分。

- 先跑 `status`，看目前專案、每個模型、程式和組合的狀態。
- 指令都針對目前專案。只對別的專案做一次，加 `--project <專案名>`；要切換用 `use <專案名>`。下面的路徑都在專案資料夾裡，預設是 `projects/<專案名>/`，用 `--path` 建立的在別處（看 `projects/.registry.json`）。
- `model`、`code`、`run` 可能跑很久，要**在背景執行**，不要設短的逾時，也不要中途強制結束。
- 使用者要開介面：請他雙擊桌面的「iciici Forge」捷徑。沒有捷徑就執行 `.venv/Scripts/python.exe gui/app.py --shortcut`（缺套件先裝 `requirements.txt`，裝之前先問）；獨立視窗打不開時改用 `gui.bat`。**不要替他關掉介面**，從介面開始的工作會跟著停。
- `lab`、`play` 會開視窗，等使用者關掉才結束，也要在背景執行，並告訴使用者視窗開了。
- 檢查和截圖用的 Godot 視窗開在看不見的桌面上，使用者看不到是正常的，可以繼續用電腦。截圖變黑或開不起來時，設環境變數 `FORGE_SHOW_WINDOWS=1` 再跑，視窗會開在使用者的桌面上，這時提醒他**不要最小化**。
- 預設一次只能跑一個工作。回傳碼 4 是別的工作正在跑，等它結束，不要刪鎖。
- 工作在跑的時候不要改專案裡的檔案，會被當成偷改而還原。
- **回傳碼 0 不代表通過**：`model`、`code`、`run` 沒過關也可能是 0，一定要看報告。
- 語言：工具說的話照使用者在「設定」選的語言（沒選過照 Windows）。只想這一次換，設環境變數 `FORGE_LANG=en` 或 `zh-Hant`。英文說明在 `docs/en/`，使用者用英文時給他那一份的連結。
- 輸出的中文變亂碼時，先設環境變數 `PYTHONIOENCODING=utf-8`。

## 想做什麼，照什麼順序

**先做模型、先做玩法，或兩邊一起做，都可以。** 工具沒有規定，看這個專案需要什麼，由使用者決定：你可以說明各自的好處和代價、給建議，但不要說成一定要先試玩方塊版，也不要因為他先做模型就勸阻。只有「組合」要兩邊都好了才能做。下面每一節各自獨立，不是先後順序。

### 開一個新遊戲

1. `new-project <專案名>`（英數字、底線、連字號；要放別處加 `--path "完整路徑"`）。
2. 跟使用者談清楚，填 `prompt.md`（設計文件）、`TASK.md`（這次要做什麼）和遊戲資料夾的 `shots.json`、`acceptance/`。【】是還沒填的地方，全部要填掉。範本已經有多語言、手把、暫停選單和存檔的底子（見 [docs/conventions.md](docs/conventions.md) 的「文字、按鍵、存檔」），不用再叫 AI 做；要不要加繁中、英文以外的語言，問使用者。
3. 遊戲資料夾要有第一個 commit（先問）。

### 做一個模型

1. 建立模型。使用者可以在介面按「新增模型」；你可以在工具資料夾執行下面這行，效果一樣（名稱、標題換掉）：

   ```
   .venv/Scripts/python.exe -c "import sys; sys.path[:0] = ['gui', '.']; import server; print(server.new_model({'name': 'axe', 'title': '斧頭', 'source': 'script', 'style': '', 'steps': {}, 'add_to_uses': True}))"
   ```

   - `source`：`script` 由 AI 寫腳本，`manual` 由使用者在 Blender 做。
   - `style`：風格代號，空字串是不指定。`steps`：要多做的步驟，例如 `{'uv': 'script', 'texture': 'asset'}`。可以填什麼，看 [docs/conventions.md](docs/conventions.md) 的「風格」和「可選步驟」。
   - `add_to_uses`：遊戲會用到就填 `True`。
   - `character`：是角色（人、動物）才加 `'character': True`，AI 會另外拿到角色的做法和審查標準。道具不要加。見下面「做角色」。
2. 把 `models/<名稱>/spec.md`、`spec.json` 裡的【】填完，請使用者看過。尺寸單位是公尺，Y 向上。
3. `model <名稱> --dry-run --rounds 1`：先乾跑，確認流程會動。還沒有 `build_model.py` 時關卡不會過，這是正常的。
4. 問過之後 `model <名稱>`（`--rounds N` 限制輪數；寫多個名稱就排隊做）。
5. 通過後，會動的模型先問使用者：這是玩家控制的角色嗎？是的話請他在介面的模型頁選「是」（按鍵會自動配好），或你寫進 `models/<名稱>/controls.json`（寫法見 [docs/conventions.md](docs/conventions.md) 的「玩家操作的角色」），`lab` 就能像遊戲那樣操作；不是就不用寫，`lab` 裡可以選動作播放。這個檔案不是驗收標準，改了不用重新檢查。
6. `lab <名稱>` 給使用者看，他說可以才 `release <名稱>`。`--allow-dry-run` 只供測試工具用，不要加。

### 找現成的模型

使用者可以在介面按「找現成的模型」。你來做的話：

1. `find "低面數的木桶"`：AI 想關鍵字、挑選，會用到額度，要先問。不想用額度就自己把要找的翻成英文，執行 `find "low poly wooden barrel" --no-ai`。要限制面數加 `--faces 3000`。
2. 把候選唸給使用者聽：名稱、授權、作者、面數、「注意」和網址；預覽圖在 `workspace/find-<時間>/previews/`，用 Read 開來看。**由使用者挑，不要替他決定。** 寫「不確定」的就照實說不確定。
3. 照「做一個模型」的第 1 步建立模型（`source` 填 `manual`），再執行 `import <名稱> --found 2`（第 2 個）。來源、作者、授權會自動填，請使用者確認。Poly Haven 的會自動下載；其他網站請使用者自己下載，再執行 `import <名稱> "<檔案>" --found 2`。
4. 之後跟匯入的模型一樣，要通過檢查、使用者看過才發布。

- 只列 CC0、CC BY 和 Quaternius 的 QAL。QAL 可商用，但不能單獨轉賣或公開模型檔：挑到時要告訴使用者，遊戲專案會公開（例如公開的 GitHub）就建議改用 CC0 的。
- Kenney、Fab 不准程式讀取，只給搜尋連結。**不要自己去抓這些網站，也不要替使用者登入或下載。**
- 有「授權可疑」的提醒要轉告使用者。

### 匯入使用者給的模型檔

使用者可以在介面按「匯入模型」。你來做的話：先照「做一個模型」的第 1 步建立（`source` 填 `manual`），再執行 `import <名稱> "<檔案>" --source "來源" --author "作者" --license "授權" --size <公尺>`。不叫 AI，也不改原始檔。

- 來源、作者、授權和實際大小要問使用者，不要自己猜；他自己做的加 `--mine`。
- 已經有檔案時會停下。問過使用者再加 `--replace`，舊的搬到 `_old/`。
- 印出來的提醒（面數超過上限、缺貼圖…）要轉告使用者。**不要自己調高上限**。
- 會動的角色常有很多動作，每一個都要過檢查。先執行 `import <名稱> "<檔案>" --list-clips` 唸給使用者聽，問要留哪些，匯入時加 `--clips Idle,Walk`。已經匯入的可以不寫檔案：`import <名稱> --clips Idle,Walk`（規格的 `contract.animations` 會一起改，舊檔搬到 `_old/`）。**不要為了過關自己決定拿掉哪個動作**。
- 太細了要做一個面數少的：加 `--faces <最多幾個三角形>`，數字由使用者決定。預設是自動減面，不用 AI，之後跑 `model` 檢查。已經匯入的可以不寫檔案：`import <名稱> --faces 3000`。
- 自動減面走樣，或之後要會動：再加 `--ai`，原本的會變成高模 `inputs/high.blend`，`source` 改成 `script`。之後跑 `model` 才會叫 AI，要先問。
- 之後照「做一個模型」的第 2 步繼續。

### 做角色（人、動物）

順序跟「做一個模型」一樣，只多這幾點，細節看 [docs/characters.md](docs/characters.md)：

- 建立時加 `'character': True`。要會動，`steps` 加 `'rig': 'script', 'anim': 'script'`，並在 `spec.json` 的 `contract.animations` 寫動作名稱。
- 低面數（`lowpoly`）、卡通（`cartoon`）可以讓 AI 從頭做。
- **寫實（`realistic`）的人不要叫 AI 從頭做**，試過像假人。`steps` 寫 `{'high': 'asset', 'retopo': 'script', 'uv': 'script', 'texture': 'script', 'rig': 'script', 'anim': 'script'}`，再用現成的人體素材產生：
  1. `person --list`：看有哪些頭髮、衣服、皮膚可以選。說缺少 MPFB 或素材包時，請使用者照 docs/characters.md 安裝，不要自己下載。
  2. 照使用者要的樣子改 `models/<名稱>/person.json`（性別、年齡、身高、頭髮、衣服）。
  3. `person <名稱>`：產生 `inputs/high.blend`，填好來源和授權，舊的搬到 `inputs/_old/`。不叫 AI。有印出授權的提醒，要轉告使用者。
  4. 請使用者用 Blender 打開 `inputs/high.blend` 看過，再問要不要跑 `model`。

### 寫遊戲程式

不用等模型做好，沒做好的會用粉紅色方塊代替。已經發布的模型，`play` 時看得到真的（程式檢查照舊用方塊，真模型接起來對不對由 `run` 檢查）；要看方塊加 `--models placeholder`。

1. `gates`：先看現在的遊戲過不過得了檢查。
2. 問過之後 `code`。AI 只在 `auto/code-<時間>` 分支上改，結束會切回使用者的分支。
3. 通過後 `play` 給使用者玩，照他的決定下 `playtest good`、`playtest change --note "原話"` 或 `playtest reject`。
4. 他選 `change`：問過之後 `feedback` 整理意見 → 把草稿逐條唸給他聽（量到多少、現在過不過）→ 要改數字用 `feedback try --numbers "1.名稱=2.5"` → 他確認後 `feedback apply --pick 1,3` → 再問一次，跑 `code`。

### 加音效

`sound list` 看清單和狀態（舊專案先問過再 `sound setup`）→ 在 `sounds/sounds.json` 的 `sounds` 陣列加一筆，例如 `{"name": "jump", "kind": "sfx", "when": "跳起來的時候"}`（`kind` 是 `sfx` 或 `music`）→ `sound synth <名稱> --recipe jump --seed 3` 合成，或請使用者放音檔並填來源和授權 → `sound check <名稱>` → 使用者聽過 → `sound release <名稱>`。

### 更新工具

1. `.venv/Scripts/python.exe update.py check`：看有沒有新版、改了什麼、哪些軟體要跟著換，不用問。說「用 git 下載的」就改用 `git pull`，也要先問。
2. 使用者說要更新，請他點介面左下角的版本，看過清單再按「下載並更新」。他要你做的話：先把要換的軟體唸給他聽，問每一個要怎麼裝，再執行 `update.py prepare --with godot=portable --with blender=full`（沒寫的照上次的裝法；沒有工作在跑才行）。然後請他關掉介面，執行 `update.py apply`，它會另外開一個視窗，做完才能再打開介面。
3. 新版不好用：`update.py rollback` 回到上一版，先問。專案不會動。
4. 更新後指令回傳碼 3、說專案還沒決定要不要換版本：把它印的內容告訴使用者，**由他決定**。`engine upgrade` 先備份再換，`engine keep` 繼續用舊的，`engine restore "<備份檔>"` 回到備份。這三個都要先問；`engine` 只看狀態，不用問。

### 缺軟體、換軟體

1. `.venv/Scripts/python.exe update.py software`：看 Blender、Godot、Claude Code、Git 正不正常、在哪裡，不用問。
2. 缺了或不能用：請使用者按介面左下角的軟體名字處理。他要你做的話，**先問要哪一種裝法**，再執行 `update.py software --with blender=<裝法>`：`portable` 免安裝版、`full` 打開官方安裝程式由他自己按、`skip` 先不裝，或程式的完整路徑。不要自己決定要裝，也不要自己去網路上下載安裝。Claude Code 不能用 `--with` 指定，工具不幫忙裝，請使用者照官方說明自己裝終端機用的那個（只有 Claude 桌面 app 不行），裝好後會自己找到：https://code.claude.com/docs/en/setup
3. `update.py clean` 列出可以清掉的舊版，不用問；`update.py clean "<路徑>"` 會刪除，先問。

### 大遊戲：照開發計畫，一次做一個小任務

不是一定要用，小遊戲照上面的「寫遊戲程式」就好。介面上兩種都在「② 程式」，最上面選「照計畫做」或「一次做完」。完整說明在 [docs/usage.md](docs/usage.md) 的「開發計畫」。

1. `plan`：看有沒有計畫、做到哪裡、下一步是什麼。
2. 沒有計畫時，問使用者要哪一種：請 AI 拆（`plan draft --idea "…"`）、匯入他寫好的（`plan import <檔案> --ai`），或你跟他談好之後，照 [docs/conventions.md](docs/conventions.md) 的「開發計畫」寫成 `plan.json` 格式的檔案再 `plan import <檔案>`（不花額度）。整理他寫好的計畫時，照原本的內容、分段和順序，不要自己加玩法。做模型也可以排成任務（寫 `model`），放前面還是後面、後面的任務要不要等它（`wait`），問使用者。
3. 請使用者到介面的「② 程式」看過、改好。**確認要由他決定**，他說可以才 `plan confirm`。
4. 輪到做模型的任務時，不用 `plan next`：照「做一個模型」做，發布了就自動完成。使用者不想等，就把那個任務的 `wait` 改成 `false`，請他再確認一次。
5. 輪到寫程式的任務：問過之後 `plan next`，只做一個任務。通過後請他用 `play` 玩，照他的決定下 `playtest good`（收下，任務完成）、`playtest change --raw --note "原話"`（收下，同一個任務再改）或 `playtest reject --note "原話"`（從頭重做）。**他還沒玩過、沒收下，不要做下一個**，也不要替他按試玩來騙過檢查。
6. 卡住時先把原因告訴他，問他要怎麼改，再 `plan next --note "他的話"`。不要自己加 `--again` 一直重試。
7. 計畫的內容、完成標準就是驗收標準，要改先問，改完要再確認一次。`plan stop`（先不照計畫做，等於介面上改選「一次做完」）、換掉計畫的 `--replace` 也要先問。

**好幾個計畫**：單獨玩得起來的部分可以分成自己的計畫，各自試玩過才組合（說明在 usage.md 的「把遊戲分成好幾個計畫」）。**要不要分、怎麼分由使用者決定。**
- 第一個計畫是遊戲本體（`--plan main`）。加新的：`plan draft --plan stack --idea "…"`（代號是新的就會加一個），或 `plan import <檔案> --plan stack`。
- 有兩個以上時，`plan` 的動作和 `code` 都要加 `--plan <代號>`；`plan` 不加就列出每一個的進度。
- 拿掉加錯的：`plan drop --plan stack`，先問。
- 一次只有一版等使用者試玩。他決定之前，別的計畫也不能開始。
- 組合：問使用者這次要接哪幾個，再 `run --plans stack,foe`（`--plans main` 是只檢查現在的遊戲）。可以先接一部分。按鍵撞在一起時問他要不要換，不要自己加 `--same-keys`。
- 開始接之前，`plan scenes --plan foe` 把「接在一起要測的情況」逐條唸給他聽，問有沒有漏掉的。要改就寫成 JSON 檔（一條一筆 `{"id": "1", "text": "…"}`，新加的不寫 `id`）再 `plan scenes --plan foe <檔案>`。**他說可以才加 `--confirm`**，不要替他確認。這份清單是驗收標準。
- 他玩過組合版說要改：問是哪個部分不對，用 `playtest change --note "原話" --back stack`（不要就 `reject`）。不確定、或接在一起才壞，寫 `--back join`。加出來的「修正」任務要他看過才 `plan confirm`。

### 組合和匯出

1. 用到的模型和音效都發布、程式也收下之後，問過再跑 `run`。
2. 通過後 `play`，使用者滿意再 `playtest good`。
3. `export` 匯出 `.exe`，在遊戲資料夾的 `build/<時間>/`。給別人玩要附上旁邊的 `CREDITS.txt`。

## 沒過的時候

先看報告 `workspace/<這次的紀錄>/REPORT.md`，它有原因和下一步；紀錄資料夾的名稱是：

| 指令 | 資料夾 |
|---|---|
| `model` | `model-<名稱>-<時間>/`，排隊的總表在 `queue-<時間>/` |
| `code` | `code-<時間>/` |
| `run` | `<時間>/` |
| `feedback` | `feedback-<時間>/` |
| `plan draft`、`plan import` | `plan-<時間>/`（`plan next` 跟 `code` 一樣在 `code-<時間>/`） |
| `find` | `find-<時間>/` |
| `export` | `export-<時間>/` |

細節在同一個資料夾：`messages/` 是每一輪 AI 說了什麼、檢查哪裡沒過，`shots/` 是截圖（用 Read 開來看），`status.json` 的 `state` 是結果。

| `state` 或現象 | 意思 | 怎麼接著做 |
|---|---|---|
| `approved` | 通過 | 請使用者看過或玩過，再決定發布或收下 |
| `max_rounds` | 輪數用完還沒過 | 看最後一輪卡在哪。有進步就問要不要再跑；沒進步先寫意見 |
| `stalled` | 卡住：連續幾輪沒改動或錯在同一處 | 直接重跑多半一樣。先找出原因，常見的是規格互相矛盾或寫得不清楚，跟使用者討論 |
| `needs_fix` | 使用者在 Blender 做的檔案沒過 | 把要修的地方告訴他，改好再跑 `model` |
| `shape_ok` | 外形通過，先停下來 | 請他看外形，滿意再跑同一個指令做動作 |
| `need_motion` | 等使用者在 Blender 做動作 | 報告寫了要開哪個檔案、存成什麼 |
| `blocked_on_model` | 組合時發現模型有問題，已自動撤回發布 | 缺陷在 `models/<名稱>/reopen.md`。重做模型 → 看過 → 發布 → 再 `run` |
| `error` | 出錯停止 | 看報告的錯誤訊息；沒登入或額度用完就告訴使用者，不要一直重試 |
| 「還不能開始」 | 開工條件不符，還沒叫 AI | 照列出的原因逐項處理 |
| 找不到 Godot、Blender、GUT | 軟體被移除、搬走了，或還沒裝 | 看上面的「缺軟體、換軟體」；GUT 不見了，請使用者再執行一次 `install.bat` 修復；自己裝的看 [README 的安裝](README.md#安裝)，剛設定完要重開終端機和 Claude Code |

把意見交給下一輪的 AI：模型寫在 `models/<名稱>/human-feedback.md`（只改動作就寫在 `## 動作` 標題下），遊戲寫在專案的 `human-feedback.md`。寫看得出來的事實，例如「刀口要跟握柄平行」，不要寫「好看一點」。以後每次都要檢查的規則，問過使用者再用 `add-check "規則" --model <名稱>`（遊戲的規則不加 `--model`）。

## 回報

用使用者的語言，先說結果，再說原因和下一步：過了沒、卡在哪一關、截圖看到什麼、用了幾輪和多少額度（報告最後的「用量」）、需要他決定什麼。

## 要改工具本身的時候

使用者要你改 `orchestrator.py`、`update.py`、`gates/`、`gui/`、`agents/`、`templates/`，才是改工具，跟做遊戲是兩回事。做遊戲時不要順手改這些。改完跑相關的測試：`.venv/Scripts/python.exe tests/run_tests.py <組名>`（不花額度），不要為了通過而刪測試或放寬檢查。新增或改了指令，這份也要一起更新。

給人看的字用 `T('中文原文')` 包起來，翻譯寫進 `lang/en.json`，再執行 `.venv/Scripts/python.exe tests/words.py` 看有沒有少翻（安裝視窗要用的會自動放進 `install.ps1`），最後跑 `language` 這一組。給 AI 的提示詞、程式拿來判斷的字（「高」「中」「低」、【】、「量到：」）不要包。說明改了中文，`docs/en/` 和 `README.en.md` 也要一起改。

## 更多說明

- [docs/usage.md](docs/usage.md)：每個指令的完整用法
- [docs/install.md](docs/install.md)：安裝、更新、退回舊版、發布新版
- [docs/conventions.md](docs/conventions.md)：資料夾、`spec.json`、`shots.json`、情境的寫法
- [docs/rules.md](docs/rules.md)：誰能改什麼、什麼時候會停
- [docs/workflow.md](docs/workflow.md)：流程圖和名詞
- [docs/limitations.md](docs/limitations.md)：已知限制
