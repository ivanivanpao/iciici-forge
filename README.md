<p align="center">
  <img src="gui/brand/banner.png" alt="iciici Forge：用 AI 做模型、寫遊戲，過不過關由程式判斷" width="800">
</p>

<p align="center"><b>繁體中文</b> · <a href="README.en.md">English</a></p>

**iciici Forge** 是在 Windows 上用 AI 做 3D 遊戲的流程工具。你說明要什麼，Claude Code 在 Blender 做模型、在 Godot 4 寫遊戲；做完由程式檢查，沒過就退回去重做，最後由你看過、玩過才算數。

它是做遊戲的工具，不是遊戲。

> [!NOTE]
> 目前是 0.1 版。一鍵安裝從 [Releases](https://github.com/ivanivanpao/iciici-forge/releases) 下載；想自己裝每個軟體的，看[自己安裝](#自己安裝)。

![總覽：模型、程式、組合三邊的進度，已發布的模型會立在地圖上](docs/images/readme/overview-3d.jpg)

<p align="center"><sub>介面的「總覽」，切到 3D 地圖的樣子。圖中是示範資料。</sub></p>

[能做什麼](#能做什麼)・[流程](#流程)・[模型怎麼來](#模型怎麼來)・[安裝](#安裝)・[開始用](#開始用)・[目前限制](#目前限制)・[文件](#文件)・[授權](#授權)

## 能做什麼

- **做模型**：AI 寫 Blender 腳本做出模型，也可以用現成的或你自己做的。展 UV、貼圖、綁骨架、做動畫這些步驟，看每個模型需要再勾。
- **寫遊戲**：AI 寫 Godot 4 的遊戲程式。模型還沒好也能先寫，用方塊代替。
- **大遊戲一次做一小塊**：把遊戲拆成一個個小任務，AI 做一個、你玩過說可以，才做下一個。小遊戲可以不用。
- **自動檢查**：尺寸、面數、錯誤訊息、測試、截圖都由程式檢查，再請另一個 AI 只看截圖挑毛病。沒過會自動退回去改，改到通過，或到你設定的輪數為止。
- **把試玩意見變成檢查**：你說「跳太低」，工具會整理成量得出來的條件，你確認後，以後每次都會檢查。
- **加音效**：用工具合成短音效，或放自己的音檔並填來源和授權。
- **匯出**：匯出成 Windows 的 `.exe`，並附上素材的來源和授權名單。

先做模型、先寫程式，或兩邊一起做都可以。模型還沒做好的時候，用方塊代替：

| 寫程式時：用方塊代替 | 組合後：換成真的模型 |
|---|---|
| ![方塊版的搬木箱](docs/images/readme/game-blocks.jpg) | ![真模型版的搬木箱](docs/images/readme/game-real.jpg) |

<p align="center"><sub>用這個工具做的小遊戲「搬木箱」，從模型、程式、音效做到匯出 <code>.exe</code>。</sub></p>

## 流程

```mermaid
flowchart TD
    A(["你：寫下要什麼"]) --> M["① 模型<br/>AI 做，或用你選的模型"]
    A --> C["② 程式<br/>AI 寫，模型先用方塊代替"]
    M --> MC{"程式檢查<br/>AI 看截圖"}
    C --> CC{"程式檢查<br/>AI 審查"}
    MC -- 沒過 --> M
    CC -- 沒過 --> C
    MC -- 通過 --> MR(["你：看過，發布"])
    CC -- 通過 --> CR(["你：玩過，收下"])
    MR --> G["③ 組合<br/>換成真的模型，再檢查一次"]
    CR --> G
    G -- 模型有問題 --> M
    G -- 通過 --> P(["你：玩過，收下，匯出 .exe"])
    classDef you fill:#36d399,stroke:#1f9d6c,color:#0b1a14
    class A,MR,CR,P you
```

綠色是你要做的，其他由工具和 AI 做。①② 只是編號，模型和程式誰先做都可以。

三個不會變的原則：

1. **AI 不能自己宣布完成。** 過不過關由程式判斷，AI 也不能改驗收標準，偷改會被擋下或還原。
2. **模型要通過檢查、你看過並發布，遊戲才能用。** 模型有問題就退回去改模型，不在遊戲裡硬補。
3. **你的遊戲不會被直接改掉。** AI 在另一份進度（git 的 `auto/…` 分支）上改，你收下才會合併進來。

完整的流程圖和設計理由在 [docs/workflow.md](docs/workflow.md)。

## 模型怎麼來

每個模型看需求選，同一個遊戲可以混著用。不管哪一種，都要通過同一套檢查。

- **找現成的**：寫一句話，從 Poly Haven、Sketchfab、Quaternius 找可以用的模型，附預覽圖、作者和授權，由你挑。可以請 AI 找，也可以不用 AI 直接搜尋。
- **拿現成的改**：匯入 `.glb`、`.gltf`、`.fbx`、`.obj` 或 `.blend`。太細可以自動減面，或由 AI 重做成面數少的；動作太多可以只留要用的。
- **請 AI 做**：寫規格、選風格，AI 寫 Blender 腳本，改到通過。
- **自己做**：在 Blender 做好存檔，工具幫你檢查，不會改你的檔案。

每一種在檢查時都會請 AI 看截圖，會用到一點額度。找模型時只列 CC0、CC BY 和 Quaternius 的 QAL 授權，QAL 有[使用限制](docs/usage.md#2-第一段做一個模型)。

風格也是每個模型各自選，可以不指定，也可以[自己加](docs/conventions.md#風格style)。這是同一個木箱的三種內建風格，都是用這個工具做的：

| 低面數單色 | 手繪卡通 | 寫實 |
|---|---|---|
| ![低面數單色的木箱](docs/images/style-lowpoly.jpg) | ![手繪卡通的木箱](docs/images/style-cartoon.jpg) | ![寫實的木箱](docs/images/style-realistic.jpg) |

## 安裝

### 需要什麼

- 64 位元的 Windows 10（1809 以後）或 Windows 11
- [Claude Code](https://code.claude.com/docs/en/setup) 和 Claude 的付費方案，要先自己裝好、登入。要的是終端機用的那個（打 `claude` 的），只裝 Claude 桌面 app 不行，兩個可以一起裝。做模型和寫程式都會用到方案的額度
- 最多大約 3 GB 的硬碟空間（看你的電腦已經有哪些軟體），要匯出 `.exe` 再多約 1.4 GB

### 一鍵安裝

1. 到 [Releases](https://github.com/ivanivanpao/iciici-forge/releases/latest) 下載 `install.bat`，雙擊它。`install.bat` 放在哪裡都沒關係，它只是用來打開安裝視窗，裝好後可以刪掉。
2. 安裝視窗先看你的電腦已經有哪些軟體，再讓你選一個：
   - **幫我裝好（建議）**：已經有的用你原本的，缺的幫你下載。按下去之前，同一頁就看得到會下載什麼、多大、裝在哪裡。
   - **我要自己選**：自己決定每個軟體用原本的、免安裝版、官方安裝程式，或先不裝。最後會再列一次，按「開始」才會動手。
3. 預設的位置如下，想換就按旁邊的「換位置…」：
   - iciici Forge 預設裝在你的使用者資料夾：`C:\Users\你的名字\iciici-forge`，你做的遊戲也在裡面的 `projects` 資料夾。
   - 幫你下載的免安裝版軟體，預設放在 `C:\Users\你的名字\AppData\Local\iciici-forge\tools`。
4. 裝好後雙擊桌面的「iciici Forge」。

用到的軟體是 Blender、Godot、Git 和 Claude Code。前三個缺了可以幫你裝；**Claude Code 只檢查有沒有，要自己裝**，沒有它也能先裝其他的。你原本裝的不會被改掉或移除，也不會設定環境變數。每個選項的差別、裝在哪裡、怎麼移除，見 [docs/install.md](docs/install.md)。

### 自己安裝

**1. 先裝好這些**

| 程式 | 版本 | 備註 |
|---|---|---|
| Python | 3.10 | 測試用的版本 |
| Git | | |
| [Claude Code](https://claude.com/claude-code) | | 用你的 Claude 帳號登入，終端機打 `claude --version` 有反應就可以 |
| [Godot](https://godotengine.org/download/windows/) | 4.8 標準版 | 不是 .NET 版 |
| [Blender](https://www.blender.org/download/) | 5.3 | |
| [GUT](https://github.com/bitwes/Gut/releases/tag/v9.7.1) | 9.7.1 | Godot 的測試套件，下載原始碼壓縮檔並解壓縮 |

**2. 下載這個工具並安裝套件**（在終端機執行，只做一次）

```
git clone https://github.com/ivanivanpao/iciici-forge.git
cd iciici-forge
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe gui/app.py --shortcut
```

最後一行會在桌面建立「iciici Forge」捷徑。工具資料夾換了位置，要重新執行這一行。獨立視窗需要 Microsoft Edge WebView2，Windows 11 已經內建。

**3. 告訴工具 Godot、Blender、GUT 在哪裡**（路徑換成你的，設定後重開終端機）

```
setx GODOT "C:\你的路徑\Godot_v4.8-stable_win64_console.exe"
setx BLENDER "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
setx GUT_DIR "C:\你的路徑\Gut-9.7.1\addons\gut"
```

Godot 要選檔名有 `_console` 的那一個，不然工具讀不到它的輸出。

> [!IMPORTANT]
> 電腦裡如果設了環境變數 `ANTHROPIC_API_KEY`，Claude Code 會改成按 API 用量計費。要用訂閱方案就不要設，說明在 [docs/claude-code.md](docs/claude-code.md)。

要匯出 `.exe` 時，再到 Godot 選單「編輯器 > 管理匯出範本」下載同版本的範本。

### 語言

有繁體中文和英文。第一次打開會照 Windows 的語言；之後可以在安裝視窗的右上角，或「設定」最上面換。換了哪些會跟著變、怎麼加一種新的語言，見 [docs/usage.md](docs/usage.md#語言)。

### 更新

- **用 git 下載的**：執行 `git pull`，再執行一次 `.venv/Scripts/python.exe -m pip install -r requirements.txt`。
- **一鍵安裝的**：介面左下角出現「有新版」時點它，會先列出要換什麼、要下載多少，再由你決定。

兩種都不會動到你的遊戲和模型。之後 Godot 或 Blender 換了版本，打開舊專案前會先問你要不要跟著換，換之前會備份。退回上一版等細節在 [docs/install.md](docs/install.md#更新)。

## 開始用

雙擊桌面的「iciici Forge」。想用瀏覽器開，就雙擊 `gui.bat`。

<img align="right" width="300" src="docs/images/readme/new-model.jpg" alt="新增模型的畫面：選誰來做、風格和要多做哪些步驟">

1. 看左下角的「軟體」，都是綠色就可以開始。紅色的按下去，可以補裝或指出它在哪裡。
2. 按上方「＋ 新增專案」。一個遊戲一個專案。
3. 到「① 模型」，選「新增模型」「匯入模型」或「找現成的模型」，把規格裡【】的地方填好。
4. 按「開始做模型」（現成的和自己做的是「檢查模型」）。通過後用檢視器轉著看，滿意就按「發布」。
5. 到「② 程式」選做法：大遊戲「照計畫做」，拆成小任務一個一個來；小遊戲「一次做完」，寫下要什麼就按「開始寫程式」。不用等模型做好。
6. 通過後試玩，滿意就收下，不滿意就寫意見。
7. 兩邊都好了，到「③ 組合」做最後檢查，再匯出 `.exe`。

第一次建議勾「乾跑」走一遍，不會用到 AI 額度；真的要做時，先把輪數設成 1。檢查時會真的開 Godot 視窗截圖，但開在看不見的桌面上，不會擋到你，可以繼續用電腦。

<br clear="right">

**也可以用講的。** 在工具資料夾開 Claude Code，直接說：

- 「幫我做一個斧頭的模型」
- 「幫我找一個現成的木桶」
- 「斧頭為什麼沒過？」

它會照 [CLAUDE.md](CLAUDE.md) 操作這個工具，發布、收下、會用到額度的事會先問你。

**也可以用指令。** 每個指令的用法在 [docs/usage.md](docs/usage.md)。

```
.venv/Scripts/python.exe orchestrator.py new-project my-game   # 建立專案
.venv/Scripts/python.exe orchestrator.py status                # 看目前狀態
.venv/Scripts/python.exe orchestrator.py model axe             # 做模型
.venv/Scripts/python.exe orchestrator.py code                  # 寫程式
.venv/Scripts/python.exe orchestrator.py run                   # 組合
.venv/Scripts/python.exe orchestrator.py export                # 匯出 .exe
```

你的遊戲都在 `projects/<專案名>/`，也可以在新增專案時放到別的位置。

## 目前限制

- **還在開發，用真的 Claude 做過的東西不多**：做完兩個小遊戲和二十幾個模型，有些模型是現成的，或另外在 Blender 做的。其他多半只用自動測試確認過。
- **只支援 Windows**，介面和說明有繁體中文和英文。
- **英文剛做好**：兩種語言的檢查結果一樣，但還沒有讓真的 Claude 用英文寫過報告。
- **審查的 AI 會漏看。** 動作自不自然、好不好玩、聲音好不好聽，程式也判斷不了，要你自己看和玩。
- **沒有附範例遊戲**，要從自己的專案開始。
- **AI 寫的程式會在你的電腦上執行。** 工具會先掃描，也會還原被亂改的檔案，但擋不住所有情況，重要檔案請先備份。

完整清單，包括哪些試過、哪些還沒試，在 [docs/limitations.md](docs/limitations.md)。

## 文件

| 想知道什麼 | 看哪一份 |
|---|---|
| 介面和每個指令怎麼用 | [docs/usage.md](docs/usage.md) |
| 為什麼這樣設計、完整流程圖、名詞 | [docs/workflow.md](docs/workflow.md) |
| 安裝、更新、補裝軟體、退回舊版、移除 | [docs/install.md](docs/install.md) |
| 資料夾、規格檔和風格怎麼寫 | [docs/conventions.md](docs/conventions.md) |
| 做角色 | [docs/characters.md](docs/characters.md) |
| AI 能看什麼、能改什麼、什麼時候會停 | [docs/rules.md](docs/rules.md) |
| 怎麼呼叫 Claude Code、每個角色選模型 | [docs/claude-code.md](docs/claude-code.md) |
| 還不能做什麼、沒試過什麼 | [docs/limitations.md](docs/limitations.md) |
| 每一版改了什麼 | [CHANGELOG.md](CHANGELOG.md) |
| 改工具的介面 | [docs/ui-design.md](docs/ui-design.md) |

## 分支

| 分支 | 內容 |
|---|---|
| `main` | 穩定的 Godot 4＋Blender 版，一般使用選這個 |
| `godot` | 開發中的版本，測試過才會合併進 `main` |
| `web-claude` | 舊的網頁遊戲版，用 Claude Code，不再更新 |
| `web-gemini` | 舊的網頁遊戲版，用 Gemini CLI，不再更新 |

這個工具以前叫 game-dev-flow，舊的分支和較早下載的資料夾還是用舊名。

## 授權

工具是 [MIT 授權](LICENSE)。

**iciici 的名稱、logo 和啟動動畫不包含在 MIT 裡。** 可以照原樣使用和分享；要改成自己的版本公開，請換掉它們，見 [gui/brand/LICENSE.md](gui/brand/LICENSE.md)。

放在這個 repo 裡、別人做的東西：

| 東西 | 用在哪裡 | 授權 |
|---|---|---|
| [Oxanium](https://github.com/sevmeyer/oxanium) 字型 | 介面的英文和數字 | [SIL OFL 1.1](gui/brand/OFL-Oxanium.txt) |
| [three.js](https://github.com/mrdoob/three.js) | 總覽的 3D 地圖 | [MIT](gui/vendor/LICENSE-three.txt) |
| [Poly Haven](https://polyhaven.com) 的木板照片和模型 | 只出現在說明的圖片裡 | CC0，見[圖片來源](docs/images/SOURCES.md) |

不放在 repo 裡、安裝時另外下載的：

| 東西 | 用途 | 授權 |
|---|---|---|
| [Godot](https://godotengine.org) | 執行、檢查和匯出遊戲 | MIT |
| [Blender](https://www.blender.org) | 做模型 | GPL-3.0 |
| [GUT](https://github.com/bitwes/Gut) | 遊戲的單元測試，會複製一份進你的遊戲專案 | MIT |
| [Claude Code](https://claude.com/claude-code) | 執行 AI | Anthropic 的商業條款 |
| [pywebview](https://github.com/r0x0r/pywebview) 6.2.1 | 開獨立視窗 | BSD 3-Clause |
| [pythonnet](https://github.com/pythonnet/pythonnet) 3.1.0 | 讓 Python 使用 Windows 的視窗功能 | MIT |

一鍵安裝還會下載 Python，也可以下載 Git，來源和授權見 [docs/install.md](docs/install.md#從哪裡下載)。最後兩個套件會一起裝進 clr_loader（MIT）、cffi（MIT-0）、pycparser（BSD 3-Clause）、bottle（MIT）、proxy_tools（MIT）、typing_extensions（PSF 2.0）。
