# 資料夾結構與約定

## 資料夾

分成兩部分：**工具本身**（在版控裡，`git pull` 更新）和**你的專案**（`projects/`，不在版控裡，更新不會動到）。

```
game-dev-flow/                  ← 工具本身
├── README.md
├── docs/                       ← 說明文件
├── orchestrator.py             ← 協調器（所有指令的入口）
├── gui.bat                     ← 雙擊啟動圖形化介面
├── gui.ps1                     ← 同上，PowerShell 版（右鍵「用 PowerShell 執行」或 .\gui.ps1）
├── gui/                        ← 圖形化介面（server.py 本機伺服器、index.html 網頁）
├── package.json                ← 第二段的網頁遊戲用（three 與 esbuild；根目錄 npm install）
├── requirements.txt            ← Python 套件（playwright）
├── tests/                      ← 工具本身的自動測試（run_tests.py 協調器與介面、test_gates.py 模型關卡、fixtures/ 範例塔、假的 claude：fake_claude.py）
├── lab/                        ← 舊的網頁檢視器，已經不用，階段 4 移除
├── gates/
│   ├── model_gate.py           ← 模型關卡 1A（掃描腳本 → Blender 匯出 → Godot 量尺寸與截圖）；也負責開檢視器
│   ├── godot_common.py         ← 執行 Godot 並判定過不過
│   ├── blender/export_model.py ← 在 Blender 裡檢查並匯出 .glb
│   ├── godot_lab/              ← 模型檢視器（Godot 專案）
│   ├── browser_gate.py         ← 遊戲關卡（抓錯誤／截圖／幀時間）
│   └── guard.py                ← 改檔守門員（hook）：AI 開發者改不該改的檔案時，在改之前就擋下
├── agents/                     ← 各 agent 的指令（工具內建，隨更新換新；介面上只能看）
│   ├── model-dev.md、reviewer-model-visual.md      ← 模型工坊用
│   └── dev.md、reviewer-visual.md、reviewer-code.md ← 遊戲整合用
├── templates/                  ← 新專案的範本：flow.config.json、TASK.md、prompt.md、human-feedback.md、checks/、shots.json
│                                  設定也拿它當預設值，你的設定少了哪項就用這裡的
│
└── projects/                   ← 你的專案，一個遊戲一個資料夾（不進工具的版控）
    ├── .current                ← 目前專案的名稱（介面的下拉選單、指令 use 會改它）
    └── <專案名>/
        ├── flow.config.json    ← 這個遊戲的設定
        ├── prompt.md / TASK.md / human-feedback.md   ← 設計文件／本輪任務／你的意見
        ├── checks/
        │   ├── model-checklist.md   ← 這個遊戲所有模型共通的驗收清單
        │   ├── visual-checklist.md  ← 遊戲的累積式驗收清單
        │   └── arch-check.mjs       ← 架構檢查（掛在 extra_checks）：依賴方向、循環引用、全域變數…；規則在檔案開頭的 RULES
        ├── agents.local/       ← （選用）客製的 agent 指令：放同名檔案就取代 agents/ 裡的那份；
        │                          代價是工具更新那份指令時，你的不會跟著更新
        ├── models/
        │   ├── <名稱>/         ← 在介面「新增模型」建立，每個模型一個資料夾：
        │   │     build_model.py ←  做法是 script：在 Blender 裡產生模型的腳本，唯一會被 AI 改的檔（第 1 輪由 AI 建立）
        │   │     source.blend  ←   做法是 manual：你在 Blender 做的檔案
        │   │     spec.md       ←   模型規格（人話：長什麼樣、座標約定、不可以什麼）
        │   │     spec.json     ←   客觀檢查條件＋截圖角度（範本預設 4 個角度）
        │   │     checklist.md  ←   這個模型專屬的累積清單
        │   │     human-feedback.md  ← 你對這個模型的意見（第一次在介面編輯時才建立）
        │   │     ref*.png／jpg／webp ← （選填）參考圖：開發者與視覺審查者每輪都會看；最多 4 張、每張 5MB 以內
        │   │     reopen.md     ←   （遊戲階段退件時自動產生）
        │   └── _released/<名稱>/    ← 發布區：model.glb、spec.md 與 spec.json（發布當時的規格）、release.json（版本、sha256）、history.jsonl
        ├── <遊戲資料夾>/       ← 你的遊戲程式（名稱在新增專案時取，預設 game；設定的 project_dir），有自己的 git
        │     shots.json        ←   鏡頭清單：每張截圖怎麼擺場景、應該看到什麼
        └── workspace/          ← 執行時自動產生
            ├── model-<名稱>-<時間>/  ← 模型迴圈：messages/、snapshots/（每輪 build_model.py 快照）、shots/（截圖與當輪的 model.glb）、REPORT.md
            ├── <時間>/         ← 遊戲迴圈：messages/、shots/、REPORT.md
            └── lab/<名稱>/     ← `lab` 指令臨時匯出的模型（還沒通過檢查時才會用到）
```

設定裡的路徑（`project_dir`、`shots_spec`、`models_dir`）都是相對於專案資料夾。

## 模型的約定

每個模型有一個來源檔，由 `spec.json` 的 `source` 決定：

| `source` | 來源檔 | 誰做 | 適合 |
|---|---|---|---|
| `script`（預設） | `build_model.py` | AI 寫，反覆修到通過 | 建築、道具等規則形狀 |
| `manual` | `source.blend` | 你在 Blender 做，工具只檢查一次、不改你的檔案 | 角色、有機形狀 |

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
  "ground_y": 0,
  "contract": { "bbox_min": [-1, 0, -1], "bbox_max": [1, 4, 1], "collision": true, "tolerance": 0.05 },
  "checks": { "max_triangles": 500, "max_materials": 3 },
  "views": [ { "name": "1-iso", "dir": [1, 0.6, 1], "describe": "這張圖應該看到什麼" } ]
}
```

| 欄位 | 意思 |
|---|---|
| `contract` | 接合規格，**遊戲依賴它**，改了要重新通過、重新發布 |
| `contract.bbox_min`、`bbox_max` | 包住可見模型的最小方框的兩個角（公尺）。尺寸和原點位置都由它決定 |
| `contract.collision` | 要不要碰撞 |
| `contract.tolerance` | 允許的誤差（公尺），不寫是 0.05 |
| `ground_y` | 檢視器的地板高度，不寫是 0 |
| `checks` | 選填：`max_triangles`、`max_materials`、`max_meshes` |
| `views[].dir` | 從哪個方向看。選填 `up`（畫面上方）、`target`（看向哪一點）、`dist`（距離，公尺）、`axes`／`human`（false 就不顯示座標軸／人形） |
| `views[].describe` | 這張圖應該看到什麼（給視覺審查者對照） |

門的位置、握把這類方框表達不了的約定，寫在 spec.md。

## 遊戲的約定

1. 暴露測試介面（如 `window.__game`），讓關卡能擺場景、截圖。
2. 所有隨機用可指定種子的亂數，否則每輪截圖不同。
3. 不載入外部素材（關卡會偵測並判不通過）。
4. 建置指令一個就能跑完，結果是一個可直接開啟的 HTML。
5. 只准 WebGPU：用 `three/webgpu` 的 `WebGPURenderer`，`await renderer.init()` 後確認 `renderer.backend.isWebGPUBackend`，再設定 `window.__renderBackend = 'webgpu'`。關卡會檢查這個值（`flow.config.json` 的 `require_webgpu`，預設開啟）。瀏覽器不支援時要顯示訊息並停止，不退回 WebGL。

6. 原始碼照 `prompt.md` 的「程式架構」分模組（預設 `src/main.js`、`src/models.js`、`core/`、`entities/`、`systems/`、`debug/`）。依賴方向、循環引用、全域變數、模型從哪裡引用、`main.js` 只做組裝，由 `checks/arch-check.mjs` 檢查（新專案預設掛在 `extra_checks` 的 `node ../checks/arch-check.mjs`）；職責混雜、複製貼上這類程式判斷不了的，交給程式審查者。不限制檔案行數。換架構時，`prompt.md` 那一節和 `arch-check.mjs` 開頭的 `RULES` 要一起改。

> 下面這段是網頁版的寫法，階段 2、3 會換成 Godot 的。模型現在發布成 `.glb`，這個寫法暫時接不起來。

遊戲裡引用模型的寫法（只能引用 `_released`，而且集中在 `src/models.js`）。遊戲資料夾和 `models/` 在同一個專案資料夾裡，路徑從檔案所在位置往上找，例如 `game/src/models.js`：

```js
import * as THREE from 'three/webgpu';
import { build as buildAxe, meta as axeMeta } from '../../models/_released/axe/model.js';
export const createAxe = () => buildAxe(THREE);   // THREE 由遊戲傳入，模型自己不 import 任何東西
export { axeMeta };
```

其他檔案從 `src/models.js` 拿模型（例如 `import { createAxe } from '../models.js'`）。模型改版、座標約定變了，只要改這一個檔案。

直接 import 工坊裡的 `models/axe/model.js` 會被「模型檢查」判為違規；在 `src/models.js` 以外的檔案 import `_released` 會被架構檢查判為違規。

## 鏡頭清單（shots.json）

```json
{
  "ready": "window.__game && window.__game.ready",
  "settle_ms": 1500,
  "shots": [
    { "name": "01-overview", "setup": "window.__game.setCamera([4, 3, 4], [0, 0, 0])", "wait_ms": 800,
      "describe": "整個場景：樹在左邊、玩家拿著斧頭站在中間" }
  ],
  "perf": { "seconds": 8 }
}
```

| 欄位 | 意思 |
|---|---|
| `ready` | 一段 JS，結果為真才算遊戲就緒（最多等 `ready_timeout_ms`，預設 60000） |
| `settle_ms` | 就緒後再等多久才開始截圖（預設 1500） |
| `shots[].name` | 截圖檔名 |
| `shots[].setup` | 選填：截圖前在頁面執行的 JS（擺鏡頭、觸發動作、凍結動畫…，用遊戲自己暴露的測試介面；上面的 `setCamera` 只是例子） |
| `shots[].wait_ms` | 執行 setup 後等多久再拍（預設 800） |
| `shots[].describe` | 這張圖應該看到什麼（給視覺審查者對照） |
| `perf` | 選填：量幀時間。`seconds` 量幾秒（預設 8），也可以加 `setup` |
| `ignore_console` | 選填：要忽略的 console 訊息（正規表示式清單） |
