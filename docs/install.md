# 安裝、更新和發布新版

<!-- 發布狀態：第一版發布後，刪掉下面這一段 -->
> **還沒有正式發布**，下面的下載連結目前不能用。現在想用，請照 [README 的「自己安裝」](../README.md#自己安裝)。

## 一鍵安裝

需要 64 位元的 Windows 10（1809 以後）或 Windows 11，和大約 4 GB 的硬碟空間。不需要系統管理員權限。

1. 到 [Releases](https://github.com/ivanivanpao/iciici-forge/releases/latest) 下載 `install.bat`，雙擊它。
   Windows 可能會說「已保護您的電腦」，因為這個檔案沒有付費的簽章：按「其他資訊」→「仍要執行」。不放心的話，先用記事本打開看內容。
2. 直接按 Enter 裝在 `使用者資料夾\iciici-forge`，或輸入別的完整路徑。建議不要放在 OneDrive 裡，同步會拖慢速度，也可能鎖住檔案。
3. 等它下載（最多約 1 GB）。最後會問要不要登入 Claude，照畫面用瀏覽器登入。
4. 雙擊桌面的「iciici Forge」。

中途失敗或關掉都可以直接再執行一次，已經裝好的程式不會重新下載。

### 裝了什麼、放在哪裡

| 程式 | 版本 | 從哪裡下載 | 授權 |
|---|---|---|---|
| Python | 3.10.11 | nuget.org（Python 官方的套件） | PSF |
| Git（Portable） | 2.56.1.2 | GitHub 的 git-for-windows | GPL-2.0 |
| Godot 標準版 | 4.8 | GitHub 的 godotengine | MIT |
| Blender | 5.3.1 | download.blender.org | GPL-3.0 |
| GUT | 9.7.1 | GitHub 的 bitwes/Gut | MIT |
| Claude Code | 最新版 | Anthropic 官方的安裝程式 | Anthropic 的商業條款 |

- 前五個的版本、網址和核對用的 SHA-256 寫在 `release.json`，下載後都會核對，不符就不裝。Claude Code 是執行它自己的安裝程式，之後也由它自己更新。
- 前五個放在 `%LOCALAPPDATA%\iciici-forge\tools\`，每個版本各一個資料夾。**不改系統設定，也不影響你原本裝的版本**：只有這個工具找得到它們。
- 你的電腦已經有的就不重裝：Git 和 Claude Code 只要指令找得到；Godot、Blender、GUT 要環境變數 `GODOT`、`BLENDER`、`GUT_DIR` 有設定，而且版本符合。
- 想用別的 Godot 或 Blender，在專案的 `flow.config.json` 填 `godot_bin`、`blender_bin`（最優先）。
- 要匯出 `.exe`，還是要自己在 Godot 下載匯出範本（約 1.4 GB），見 [usage.md](usage.md#匯出成執行檔)。

### 移除

1. 先把 `iciici-forge\projects\` 裡的遊戲搬到別的地方。**它在工具資料夾裡，會跟著一起刪掉。**
2. 刪掉 `iciici-forge` 資料夾、桌面捷徑，和 `%LOCALAPPDATA%\iciici-forge`（下載的程式和視窗設定）。
3. Claude Code 是獨立的程式，要移除請看[它的說明](https://code.claude.com/docs/en/setup#uninstall-claude-code)。

## 更新

介面左下角會顯示版本，有新版時旁邊會出現「有新版」。點它：

1. **下載新版**：下載、核對、裝好新版需要的程式和套件。這時現在這一版完全沒有動，介面還能看，但不能開始工作。
2. **換成新版**：介面會關掉，另外開一個視窗換檔案、試跑，做完自動打開。

| 你擔心的 | 工具怎麼做 |
|---|---|
| 我的遊戲、模型、設定會不會被蓋掉 | 不會。只換工具自己的檔案；新版的壓縮檔裡如果有 `projects/` 的東西，會直接拒絕更新 |
| 我改過工具的檔案 | 會換成新版，你的那一份另存在 `.update/kept/<版本>-<時間>/`，並告訴你有哪些。AI 角色指令請改放專案的 `agents.local/`，就不會被換掉 |
| 新版跑不起來 | 換完先試跑，沒過就自動改回原本的版本，並顯示原因 |
| 換到一半斷電 | 下次打開介面時先改回原本的版本。如果連捷徑都打不開，再執行一次 `install.bat` 就會修好，專案不會動 |
| 新版不好用 | 「工具版本」裡按「回到 v…」。只留前一版，所以只能退一次；專案保持現在的內容 |
| 新版要用新的 Godot | 一起裝好，舊的留著，退回舊版時照樣能用。不要的舊版可以自己從 `%LOCALAPPDATA%\iciici-forge\tools\` 刪掉 |

- 有工作在跑就不能更新，更新時也不能開始工作。
- 每天最多自動查一次，只向 GitHub 問最新版是哪一版，不會送出你的資料，也不會自己更新。可以在「工具版本」關掉。
- 也可以用指令：`.venv/Scripts/python.exe update.py check`、`prepare`、`apply`、`rollback`。`apply` 和 `rollback` 要先關掉介面。
- **用 `git clone` 下載的**不走這一套，請用 `git pull`，再執行 `.venv/Scripts/python.exe -m pip install -r requirements.txt`。

### 為什麼用 GitHub Releases

| 做法 | 好處 | 壞處 |
|---|---|---|
| **GitHub Releases＋介面裡更新**（採用） | 使用者不用懂 git；只有正式發布的版本才會送到使用者；免費；GitHub 會提供每個檔案的 SHA-256 | 更新和退回要自己寫（`update.py`）；沒有簽章，第一次執行 Windows 會警告 |
| 叫使用者 `git pull` | 幾乎不用寫 | 要會用 git；改過檔案就會衝突；拿到的是開發到一半的內容；Godot 等版本變了不會跟著裝；不能簡單退回 |
| 做成 `setup.exe`（Inno Setup、MSI） | 最像一般軟體 | 沒有買簽章一樣會警告；更新還是要自己寫；多一套打包工具要維護 |
| winget | 一行指令安裝和更新 | 每一版都要送微軟的公開清單審查；不會處理退回和使用者改過的檔案 |

之後真的有很多人用，再考慮買簽章和上 winget，不用改掉現在的做法。

## 發布新版（給維護的人）

1. 改 `release.json` 的 `version`（三個數字，例如 `0.2.0`）。需要的程式換版本時，一起改它的網址和 SHA-256。
2. 在 `CHANGELOG.md` 最上面加一節 `## 0.2.0`，寫使用者看得懂的說明，介面會照樣顯示。
3. 在 `godot` 分支提交、測試過，合併進 `main` 之後，在 `main` 打標籤並推上去：

   ```
   git tag v0.2.0
   git push origin main v0.2.0
   ```

4. GitHub 會在一台全新的 Windows 上照使用者的方式安裝、跑安裝和更新的測試（`.github/workflows/release.yml`），都過了才建立**草稿**。
5. 到 GitHub 的 Releases 頁看過草稿，按 **Publish release**。按下去之後，使用者才看得到新版。

- 只想試裝、不發布：推一個 `try-` 開頭的標籤，例如 `try-1`。
- 發布了才發現有問題：把那一版刪掉或改成 Pre-release，還沒更新的人就不會再看到它；再發一個號碼更大的修正版，已經更新的人才收得到。
- 發布帳號要開兩步驟驗證：工具相信這個 repo 發布的內容，帳號被盜等於能把程式送到每個使用者的電腦。
