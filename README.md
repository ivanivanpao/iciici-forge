# iciici Forge

> iciici Game Lab 的遊戲開發工具。舊名 game-dev-flow，較早下載的資料夾還是舊名，不影響使用。

兩段式遊戲開發自動流程：模型先在獨立工坊做完、通過客觀檢查與 AI 審查、人工確認發布後，遊戲才能使用。用 Claude Code 無頭模式協調多個 agent。

這是一套「怎麼開發遊戲」的流程工具，不是遊戲內容。

> **核心規則**：模型要先在獨立環境做完、測試沒問題、你確認並「發布」，遊戲才能使用。遊戲裡發現模型本身有問題，不准在遊戲裡硬補，要退回模型工坊。

> **`godot` 分支施工中**：正在改成 Godot 4＋Blender 版，照 [docs/godot/2-改法.md](docs/godot/2-改法.md) 分階段做。
> - 已完成：模型工坊改用 Blender 做模型、Godot 檢查（階段 1）；遊戲程式改成 Godot 專案、模型用方塊代替就能先寫程式、工作鎖、專案可以放在任意位置（階段 2）；兩邊都過關才能組合（階段 3）；介面分成三區、模型排隊、移除網頁版（階段 4）；匯出成執行檔（階段 5）；同時跑多個工作（階段 6）。
> - 真的 Claude 跑過一次小範例（2026-12-23）：一個模型和一個按鍵計數遊戲，做模型、寫程式、組合各一輪就通過。實際匯出 `.exe` 測過。
> - 要用完整的網頁版，請切到 `main`。

## 流程概覽

```
【第一段：模型工坊】自動重複，直到通過
  AI 寫 Blender 腳本（或你自己在 Blender 做）→ 客觀檢查＋多角度截圖 → 只看截圖的 AI 審查
    │
    ▼
【人工確認】你用檢視器轉著看，滿意才「發布」
    │
    ▼
【第二段：寫程式】指令 code，自動重複，AI 只在 auto/code-<時間> 分支上改
  AI 改 Godot 遊戲（模型用粉紅色方塊代替，不用等模型做好）
  → 開機、編譯、單元測試、情境測試、截圖、架構檢查 → 視覺審查＋程式審查
  過了就先試玩方塊版（只提醒，不強制），滿意才收下；你的意見可以變成驗收條件
    │
    ▼
【第三段：組合】指令 run，用已發布的真模型
  先直接檢查，過了就不用叫 AI；沒過才讓 AI 改程式
    │
    ├─ 模型本身有問題 → 撤回發布，退回模型工坊
    ▼
【你】親自試玩，滿意才收下（合併回你的分支）
```

模型和程式可以分頭進行，兩邊都過了再組合。

完整流程圖與設計理由見 [docs/workflow.md](docs/workflow.md)。

## 特色

- **停止條件寫在程式裡**：過不過關由協調器判斷，不交給 AI 自己說「完成了」。
- **客觀關卡先過，再給 AI 審查**：尺寸、三角形數、Godot 錯誤訊息、單元測試、情境測試、程式架構都由程式檢查。
- **只看畫面的審查者**：視覺審查者在隔離資料夾裡只看得到截圖與清單，看不到程式碼和開發者的自評；結論以固定格式的 JSON 回報。
- **AI 改不了驗收標準**：改檔前用 hook 擋下，做完再比對還原，兩層保護。
- **不動你的分支**：做遊戲時 AI 只在 `auto/<時間>` 分支上改，你試玩滿意、按「收下這一版」才會合併。
- **累積式驗收清單**：你每抓到一個「看起來不對」的錯就存一條，之後每一輪都會被檢查。
- **模型兩種做法、同一套檢查**：AI 寫 `build_model.py`，或你自己在 Blender 做 `source.blend`；都由 Blender 匯出成 `.glb`，再放進 Godot 量尺寸、截圖。
- **步驟看需要勾選**：高模、拓撲、展 UV、烘焙、貼圖、綁骨架、做動畫，每個模型自己決定做哪些、由誰做；勾了沒做、沒勾卻做了都不會過。會動的模型先固定外形，再做動作，動作逐格檢查。
- **幫你找現成的模型**：寫一句話，從 Poly Haven、Sketchfab、Quaternius 找 CC0、CC BY 和 QAL（Quaternius 自己的授權，可商用、不能單獨轉賣或公開模型檔）的模型，附預覽圖、授權和連結，由你挑。授權由程式核對，匯入後一樣要過檢查。
- **音效有來源、有檢查**：用工具合成，或放自己的音檔並填授權；檢查通過、你聽過並發布才會進遊戲，匯出時附上 `CREDITS.txt`。
- **程式不用等模型**：模型還沒做好時，遊戲用照接合規格產生的方塊代替，照樣能寫、能測。
- **預設一次只跑一個工作**：介面和終端機共用一個工作鎖，不會兩個工作互相蓋掉檔案。設定 `max_parallel_jobs` 調高後，不同的模型和遊戲可以同時做，每個工作改自己的副本。

## 快速開始

### 一鍵安裝

到 [Releases](https://github.com/ivanivanpao/iciici-forge/releases/latest) 下載 `install.bat`，雙擊它，照畫面做就好。它會把工具和需要的程式（Python、Git、Godot、Blender、GUT、Claude Code）都裝好，不需要系統管理員權限，也不影響你原本裝的版本。你要準備的只有 Claude 的付費帳號。

會裝什麼、放在哪裡、怎麼移除，見 [docs/install.md](docs/install.md)。裝好就跳到[開始用](#開始用)。

> 還沒有發布第一版之前，Releases 頁是空的，請先照下面的方式自己安裝。

### 自己安裝

想改工具的程式，或想自己管理版本，就用 git 下載，再照下面做。

#### 需要

- Python（測試環境是 3.10）、Git
- [Claude Code](https://claude.com/claude-code)（終端機打 `claude --version` 有反應），用你的訂閱登入
- [Godot](https://godotengine.org/download/windows/) 4.8 標準版（不是 .NET 版）
- [Blender](https://www.blender.org/download/) 5.3
- [GUT](https://github.com/bitwes/Gut) 9.7.1（Godot 的單元測試套件，MIT 授權）：下載 [v9.7.1](https://github.com/bitwes/Gut/releases/tag/v9.7.1) 的原始碼壓縮檔並解壓縮

#### 安裝

在專案根目錄執行（只做一次）：

```
python -m venv .venv                                          # 建立專案專用的 Python 虛擬環境
.venv/Scripts/python.exe -m pip install -r requirements.txt   # 安裝獨立視窗用的套件（裝在 .venv 裡，不影響電腦的 Python）
.venv/Scripts/python.exe gui/app.py --shortcut                # 在桌面建立「iciici Forge」捷徑
```

流程本身只用 Python 內建的功能，套件只有獨立視窗用得到。獨立視窗還需要 Microsoft Edge WebView2，Windows 11 已經內建。不想裝套件的話，後面兩行可以跳過，改用瀏覽器開介面。工具資料夾搬了位置，要重新執行第三行。

告訴工具 Godot、Blender 和 GUT 在哪裡（路徑換成你的；設定後要重開終端機才會生效）：

```
setx GODOT "C:\你的路徑\Godot_v4.8-stable_win64_console.exe"
setx BLENDER "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
setx GUT_DIR "C:\你的路徑\Gut-9.7.1\addons\gut"
```

- `setx`：把環境變數存進你的 Windows 使用者設定，前面是名稱、後面是值。
- Godot 要指向檔名帶 `_console` 的那一個，否則讀不到它的輸出。
- `GUT_DIR` 指向解壓縮後裡面的 `addons\gut` 資料夾。新增專案時會複製一份進你的遊戲（授權檔也一起）。
- 要匯出成執行檔的話，在 Godot 選單「編輯器 > 管理匯出範本」下載跟你的 Godot 同版本的範本（下載約 1.4 GB，做遊戲時用不到）。
- 想做**寫實的人**，要另外在 Blender 安裝免費的 MPFB 外掛和素材包，見 [docs/characters.md](docs/characters.md)。其他模型用不到。
- Godot、Blender 不想用環境變數，也可以在專案的 `flow.config.json` 填 `godot_bin`、`blender_bin`（優先於環境變數）。

> 電腦裡如果設了環境變數 `ANTHROPIC_API_KEY`，`claude -p` 會改用它，變成按 API 用量計費。用訂閱就不要設。詳見 [docs/claude-code.md](docs/claude-code.md)。

### 開始用

雙擊桌面的「iciici Forge」捷徑，會開出獨立的視窗。想用瀏覽器開的話，雙擊 `gui.bat`（`http://127.0.0.1:8765/`），或對 `gui.ps1` 按右鍵「用 PowerShell 執行」。打開之後：
1. 按上方「＋ 新增專案」：一個遊戲一個專案，專案名稱和遊戲資料夾名稱由你取，也可以指定放在哪個資料夾。
2. 在「① 模型」按「新增模型」，填完規格後按「開始做模型」；要做好幾個就勾選後「開始排隊」。檢查時會跳出 Godot 視窗截圖，不要最小化。
3. 模型還在做也可以先到「② 程式」寫遊戲，兩邊都過關後到「③ 組合」。左下角的「環境」有紅色的話，滑鼠移上去看缺什麼。

也可以用講的：在這個資料夾開 Claude Code，說「幫我做一個斧頭的模型」「幫我找一個現成的木桶」「斧頭為什麼沒過」，它會照 [CLAUDE.md](CLAUDE.md) 操作這套工具，重要的決定會先問你。

也可以用指令：

```
.venv/Scripts/python.exe orchestrator.py new-project game-example       # 建立專案（並設為目前專案）
.venv/Scripts/python.exe orchestrator.py status                          # 看目前狀態
.venv/Scripts/python.exe orchestrator.py model axe --dry-run --rounds 1  # 先乾跑一輪（不消耗額度）
.venv/Scripts/python.exe orchestrator.py model axe                       # 做模型（寫多個名稱就照順序排隊做）
.venv/Scripts/python.exe orchestrator.py lab axe                         # 開檢視器自己看
.venv/Scripts/python.exe orchestrator.py release axe                     # 滿意就發布
.venv/Scripts/python.exe orchestrator.py code                            # 寫程式（模型用方塊代替）
.venv/Scripts/python.exe orchestrator.py run                             # 組合（用已發布的模型）
.venv/Scripts/python.exe orchestrator.py export                          # 匯出成 Windows 執行檔
```

指令都針對「目前專案」；要操作別的專案，在指令後面加 `--project <專案名>`，或用 `use <專案名>` 切換。

你的東西都在 `projects/<專案名>/` 裡（或你指定的位置），一個遊戲一個資料夾：

```
projects/game-example/
├── flow.config.json、TASK.md、prompt.md、human-feedback.md、checks/   ← 從 templates/ 建立
├── agents.local/      （選用）這個遊戲客製的 AI 角色指令
├── models/            這個遊戲的模型
├── game/              你的遊戲：Godot 專案（名稱由你取，有自己的 git）
└── workspace/         執行紀錄
```

`projects/` 整個不在工具的版控裡。

### 更新

一鍵安裝的：介面左下角的版本旁邊出現「有新版」時，點它照著做。你的專案、模型和設定不會動，更新失敗會自動改回來，也可以自己回到上一版。做法見 [docs/install.md](docs/install.md#更新)。

用 git 下載的：

```
git pull
.venv/Scripts/python.exe -m pip install -r requirements.txt   # 套件有更新時才會動到
```

只會更新工具本身，`projects/` 裡的東西都不會被動到。工具新增的設定項目，你的設定檔裡沒有也會自動用預設值。想客製 AI 角色指令，放進專案的 `agents.local/`（見 [docs/conventions.md](docs/conventions.md)），不要直接改 `agents/`，否則更新時會衝突（一鍵安裝的會被換掉，原本的另存一份）。

## 文件

| 文件 | 內容 |
|---|---|
| [docs/workflow.md](docs/workflow.md) | 為什麼分兩段、完整流程圖、名詞解釋 |
| [CLAUDE.md](CLAUDE.md) | 給 AI 看的操作說明：要做什麼、下哪個指令、沒過怎麼辦、哪些要先問你 |
| [docs/install.md](docs/install.md) | 一鍵安裝、更新、退回舊版、移除；怎麼發布新版 |
| [CHANGELOG.md](CHANGELOG.md) | 每一版改了什麼 |
| [docs/usage.md](docs/usage.md) | 介面與所有指令的用法：做模型、發布、做遊戲、退件、跑測試 |
| [docs/rules.md](docs/rules.md) | 各角色能看能改什麼、保護機制、停止規則 |
| [docs/characters.md](docs/characters.md) | 做角色：三種風格的做法、寫實的人怎麼產生、試過的方法 |
| [docs/conventions.md](docs/conventions.md) | 資料夾結構、模型與遊戲的約定、鏡頭清單 shots.json 格式 |
| [docs/ui-design.md](docs/ui-design.md) | 介面的外觀規則：顏色、外形、動畫、用到的字型 |
| [docs/claude-code.md](docs/claude-code.md) | 協調器怎麼呼叫 Claude Code、登入與計費、審查結果格式、各角色選模型 |
| [docs/limitations.md](docs/limitations.md) | 已知限制 |

## 目前狀態

- 真的 Claude 只跑過一次小範例，退件後重做和同時跑多個工作還沒用真的 Claude 跑過；流程邏輯用假的 claude 測過（`tests/run_tests.py`）。第一次實跑請先 `--rounds 1`。
- 專案裡沒有範例模型與範例遊戲，要從「新增模型」和你自己的遊戲開始。
- 審查者是 AI，會漏看；最後一關一定是你親自看、親自玩。

其他限制見 [docs/limitations.md](docs/limitations.md)。

## 授權

工具是 [MIT 授權](LICENSE)。`gui/brand/` 裡的 logo 和啟動動畫是 iciici 的品牌素材，**不包含在 MIT 裡**，見 [gui/brand/LICENSE.md](gui/brand/LICENSE.md)。介面的英文和數字用 [Oxanium](https://github.com/sevmeyer/oxanium) 字型，也放在這個資料夾，照 SIL OFL 1.1 使用（條款：[OFL-Oxanium.txt](gui/brand/OFL-Oxanium.txt)）。總覽的 3D 地圖用 [three.js](https://github.com/mrdoob/three.js)（MIT），放在 `gui/vendor/`。

獨立視窗用到的套件由 `pip` 下載安裝，不放在這個 repo 裡：

| 套件 | 版本 | 用途 | 授權 |
|---|---|---|---|
| [pywebview](https://github.com/r0x0r/pywebview) | 6.2.1 | 開視窗；內附 Microsoft 的 WebView2 連接元件 | BSD 3-Clause |
| [pythonnet](https://github.com/pythonnet/pythonnet) | 3.1.0 | 讓 Python 使用 Windows 的視窗功能 | MIT |

它們會一起裝進 clr_loader（MIT）、cffi（MIT-0）、pycparser（BSD 3-Clause）、bottle（MIT）、proxy_tools（MIT）、typing_extensions（PSF 2.0）。
