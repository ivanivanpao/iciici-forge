# iciici Forge 的安裝程式：雙擊 install.bat 會執行它。已經裝過的話，再執行一次就是修復、補裝或更新
#
# 流程：看電腦上有什麼 → 使用者選要怎麼裝 → 列出來確認 → 按「開始」才下載、安裝。
# 按「開始」之前只會跟 GitHub 查最新版是哪一版，不下載軟體，也不改任何東西。不需要系統管理員權限（選「完整安裝」時，官方安裝程式可能需要）
#
# 平常用的參數
#   -Dir   裝在哪裡
#   -Zip   用已經下載好的安裝檔（iciici-forge-版本.zip），不查 GitHub
#   -Text  不開視窗，用文字一題一題問。視窗打不開時會自動改用這個
#   -Yes   不要停下來問：有的就用原本的，沒有的用免安裝版
#   -Lang  用什麼語言，例如 en、zh-Hant。沒寫就照之前選的，沒選過就看 Windows 用什麼語言
# 給 update.py 和安裝視窗用的
#   -Check  只檢查，結果寫到 -Out。有給 -Info 就照那份 release.json，沒有就問 GitHub
#   -Pick   開選檔視窗，請使用者指出某個軟體在哪裡，結果寫到 -Out
#   -Work   照 -Work 那份選好的內容動手
# 測試用：-Drive 照檔案裡的步驟自己按、自己截圖；環境變數 FORGE_FAKE_PC 是一台假的電腦（資料夾），只在那裡面找軟體

param([string]$Dir = '', [string]$Zip = '', [switch]$Text, [switch]$Yes, [switch]$Check, [string]$Pick = '', [string]$Info = '', [string]$Out = '', [string]$Work = '', [string]$Drive = '', [string]$Lang = '')
$ErrorActionPreference = 'Stop'
# 從 PowerShell 7 直接執行這個檔案時會帶著它的模組位置，Windows 內建的 PowerShell 就找不到自己的指令（例如 Get-FileHash）
if ($PSVersionTable.PSEdition -ne 'Core') { $env:PSModulePath = "$env:ProgramFiles\WindowsPowerShell\Modules;$PSHOME\Modules" }
$ProgressPreference = 'SilentlyContinue'                                           # 內建的進度條會讓下載慢很多
$utf8 = New-Object System.Text.UTF8Encoding $false
[Console]::OutputEncoding = $utf8
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12     # 舊的 PowerShell 預設連不上 GitHub
Add-Type -AssemblyName System.IO.Compression.FileSystem
$repo = if ($env:FORGE_REPO) { $env:FORGE_REPO } else { 'ivanivanpao/iciici-forge' }
$data = Join-Path $env:LOCALAPPDATA 'iciici-forge'                                 # 跟 update.py 的 DATA、SOFT 一樣
$recordFile = if ($env:FORGE_SOFTWARE) { $env:FORGE_SOFTWARE } else { Join-Path $data 'software.json' }

function Read-Json([string]$File) {
    if (Test-Path -LiteralPath $File) { try { return Get-Content -LiteralPath $File -Raw -Encoding UTF8 | ConvertFrom-Json } catch { } }
    return $null
}
function Save-Json([string]$File, $Data) { [IO.File]::WriteAllText($File, (ConvertTo-Json $Data -Depth 9), $utf8) }

# ---------- 語言 ----------
# 程式裡寫的中文就是原文，用 T 換成別的語言。翻譯的原稿在 lang/；這個檔案常常單獨下載，所以自己帶著用得到的那幾句。
# 下面這一段不要手動改：改了句子或 lang/ 之後，執行 .venv\Scripts\python.exe tests/words.py 重新產生
$translations = @'
{
 "en": {
  "_name": "English",
  "打開後沒有回報版本，這裡沒辦法用": "it didn't report a version when opened, so it can't be used here",
  "是寫 C# 用的 .NET 版，這裡要用一般版的 {0}": "it's the .NET version for writing C#. Please use the standard version of {0}",
  "是 {0}，但這裡需要 {1}": "it's {0}, but {1} is needed",
  "是 {0}，但這裡需要 {1} 以上": "it's {0}, but {1} or newer is needed",
  " 以上": " or newer",
  "已經下載好，可以用": "Already downloaded, ready to use",
  "已經有，可以用": "You already have it, ready to use",
  "版本 {0}{1}": "Version {0}{1}",
  "，在 {0}": ", in {0}",
  "找到了，但是打不開": "Found, but it doesn't open",
  "你有的是 .NET 版，這裡需要一般版的 {0}": "You have the .NET version, but the standard version of {0} is needed",
  "你有 {0}，但這裡需要 {1}": "You have {0}, but {1} is needed",
  "在 {0}": "In {0}",
  "不會動它，兩個版本可以一起放": "It won't be touched. Both versions can stay side by side",
  "這台電腦沒有找到": "It wasn't found on this computer",
  "需要 {0} 版{1}": "Version {0}{1} is needed",
  "以上": " or newer",
  "做模型、寫遊戲要用它。": "It's needed for making models and writing the game.",
  "{0}。": "{0}.",
  "{0}裝好後會自己找到，不用回來設定。": "Once it's {0}installed, it will be found automatically. No need to come back and set anything up.",
  "重新": "re",
  "有微軟商店版的 Blender，但它不能給其他程式用，請另外選一種": "You have Blender from the Microsoft Store, but other programs can't use that one. Please choose another option",
  "Godot 執行檔": "Godot program",
  "用已經下載好的": "Use the one already downloaded",
  "用我原本的": "Use the one I have",
  "不用下載。在 {0}": "No download needed. In {0}",
  "完整安裝（下載 {0} MB）": "Full install (downloads {0} MB)",
  "免安裝版（下載 {0} MB）": "Portable version (downloads {0} MB)",
  "解壓縮到一個資料夾，只給 iciici Forge 用。你不用按任何東西": "Unpacked into a folder, only for iciici Forge. You don't have to press anything",
  "先不裝": "Not now",
  "{0}。之後可以補裝": "{0}. You can add it later",
  "其實我有{0}，只是沒找到{1}": "I do have{0}, it just wasn't found{1}",
  "很少用到。按了會請你選出 {0} 這個檔案": "Rarely needed. You'll be asked to choose the file {0}",
  "用電腦上另一個 {0}{1}": "Use another {0} on this computer{1}",
  "下載回來的檔案不完整，或內容跟官方的不一樣，所以沒有安裝。請再試一次；一直這樣的話，可能是網路或防毒軟體擋住了。\n（{0}，SHA-256 不符）": "The downloaded file is incomplete, or differs from the official one, so it wasn't installed. Please try again. If it keeps happening, your network or antivirus software may be blocking it.\n({0}, SHA-256 doesn't match)",
  "這不是 iciici Forge 的安裝檔：{0}": "This is not an iciici Forge install file: {0}",
  "最新的發布裡沒有安裝檔，或 GitHub 沒有提供它的 SHA-256": "The latest release has no install file, or GitHub didn't give its SHA-256",
  "要寫完整的位置，例如 D:\\iciici-forge": "Please enter the full location, for example D:\\iciici-forge",
  "不能直接放在磁碟機的最上層，請指定一個資料夾": "It can't go directly at the top of a drive. Please choose a folder",
  "找不到 {0} 這個磁碟機": "There is no drive {0}",
  "這個資料夾是用 git 下載的，請用 git pull 更新，或換一個位置": "This folder was downloaded with git. Please update it with git pull, or choose another location",
  "這個資料夾裡已經有別的東西，請換一個空的": "This folder already has other things in it. Please choose an empty one",
  "要寫完整的位置，例如 D:\\forge-tools": "Please enter the full location, for example D:\\forge-tools",
  "不能放在 iciici Forge 自己的資料夾裡，請換一個位置": "It can't be inside the folder of iciici Forge itself. Please choose another location",
  "{0} 槽的空間不夠：大約需要 {1} GB，剩下 {2} GB": "Not enough space on drive {0}: about {1} GB is needed, {2} GB is free",
  "下載 iciici Forge v{0}": "Downloading iciici Forge v{0}",
  "下載的內容寫的是 v{0}，不是剛才查到的 v{1}。請重新執行一次": "The download says it is v{0}, not the v{1} that was just found. Please run this again",
  "下載 Python {0}（約 {1} MB）": "Downloading Python {0} (about {1} MB)",
  "選出你的 {0}": "Choose your {0}",
  "{0}|{1}*.exe;{2}*.cmd|所有程式|*.exe;*.cmd": "{0}|{1}*.exe;{2}*.cmd|All programs|*.exe;*.cmd",
  "沒有完成：{0}": "Not finished: {0}",
  "需要 64 位元的 Windows 10（1809 以後）或 Windows 11": "64-bit Windows 10 (1809 or later) or Windows 11 is needed",
  "iciici Forge 安裝程式": "iciici Forge Setup",
  "正在看你的電腦有什麼（還沒有下載軟體，也沒有改動任何東西）": "Checking what your computer has (no software has been downloaded and nothing has been changed yet)",
  "\n1) 幫我裝好（建議）\n   已經有的就用你原本的，缺的幫你下載。按下去之前會再列一次": "\n1) Install it for me (recommended)\n   Uses what you already have and downloads what's missing. You'll see a list first",
  "2) 我要自己選\n   自己決定每個軟體怎麼裝、放在哪裡": "2) Let me choose\n   Decide how each program is installed and where it goes",
  "選哪一個？輸入數字，直接按 Enter 是 1": "Which one? Enter the number, or just press Enter for 1",
  "請輸入上面的數字": "Please enter one of the numbers above",
  "\n{0}：{1}": "\n{0}: {1}",
  "  官方的安裝說明：{0}": "  Official installation guide: {0}",
  "  選哪一個？輸入數字{0}": "  Which one? Enter the number{0}",
  "，直接按 Enter 是 {0}": ", or just press Enter for {0}",
  "  請輸入上面的數字": "  Please enter one of the numbers above",
  "  程式的完整位置（可以把檔案拖進這個視窗）": "  Full location of the program (you can drag the file into this window)",
  "  這個不能用：{0}": "  This one can't be used: {0}",
  "用你指定的 {0}": "Use the {0} you chose",
  "\niciici Forge 會裝在 {0}（跟 install.bat 放在哪裡沒有關係）": "\niciici Forge will be installed in {0} (it doesn't matter where install.bat is)",
  "直接按 Enter 就裝在這裡，或輸入別的完整位置": "Press Enter to install it here, or enter another full location",
  "免安裝版的軟體放在 {0}\n直接按 Enter 就放在這裡，或輸入別的完整位置": "Portable software goes in {0}\nPress Enter to put it here, or enter another full location",
  "{0}（{1}）": "{0} ({1})",
  "免安裝版的軟體{0}（{1}）": "Folder for portable software: {0} ({1})",
  "\n確認一下，還沒有開始下載：": "\nPlease check. Nothing has been downloaded yet:",
  "  iciici Forge v{0}，裝在 {1}，桌面會多一個捷徑": "  iciici Forge v{0}, installed in {1}, with a shortcut on your desktop",
  "  {0}：{1}{2}": "  {0}: {1}{2}",
  "用你原本的": "Uses the one you have",
  "你之後自己安裝": "You install it yourself later",
  "。會改到 Windows：{0}": ". Changes Windows: {0}",
  "  Python、GUT：只給 iciici Forge 用，放在免安裝版的資料夾": "  Python, GUT: only for iciici Forge, kept in the folder for portable software",
  "  共下載約 {0} MB": "  About {0} MB to download",
  "開始就按 Enter，不要就輸入 n": "Press Enter to start, or type n to cancel",
  "已取消，你的電腦沒有任何改變。": "Cancelled. Nothing on your computer was changed.",
  "{0} 還沒有。\n現在不能：{1}\n現在可以：{2}": "{0}: not there yet.\nNot possible yet: {1}\nPossible now: {2}",
  "、": ", ",
  "要補裝 {0}：打開 iciici Forge，按左下角「軟體」那一區的紅色名字": "To add {0}: open iciici Forge and click the red name under “Software” at the bottom left",
  "{0} 請自己安裝。{1}。官方說明：{2}": "Please install {0} yourself ({1}). Official guide: {2}",
  "\n沒有完成：{0}": "\nNot finished: {0}",
  "可以直接再執行一次，已經下載好的軟體不會重新下載。": "You can simply run it again. Software that is already downloaded won't be downloaded again.",
  "\n按 Enter 關閉": "\nPress Enter to close",
  "請選一種": "Please choose one",
  "安裝視窗出錯了：{0}\n{1}": "Something went wrong in the setup window: {0}\n{1}",
  "安裝視窗出錯了：{0}\n\n{1}": "Something went wrong in the setup window: {0}\n\n{1}",
  "正在看你的電腦有什麼": "Checking what your computer has",
  "大約要半分鐘。只是檢查，還沒有下載軟體，也沒有改動任何東西。": "This takes about half a minute. It's only a check: no software has been downloaded and nothing has been changed yet.",
  "取消": "Cancel",
  "檢查到一半停掉了": "The check stopped halfway",
  "現在沒辦法繼續": "Can't continue right now",
  "你的電腦沒有任何改變。": "Nothing on your computer was changed.",
  "如果是網路的問題，確認網路正常後再試一次。": "If it's a network problem, check your connection and try again.",
  "關閉": "Close",
  "再試一次": "Try again",
  "，還有它自己要用的 {0}": ", plus these for its own use: {0}",
  "{0}裝好後約佔 {1}": "{0}takes about {1} once installed",
  "共約 {0} MB，": "About {0} MB to download, ",
  "會下載": "Will download",
  "{0}：{1}。會另外下載一份，你原本的不會動。": "{0}: {1}. Another copy will be downloaded. Yours won't be touched.",
  "不用下載": "No download",
  "{0}，你已經有了": "{0}: you already have it",
  "iciici Forge 裝在": "iciici Forge goes in",
  "iciici Forge 要裝在哪個資料夾": "Choose the folder for iciici Forge",
  "下載的軟體放在": "Downloads go in",
  "下載的軟體要放在哪個資料夾": "Choose the folder for the downloaded software",
  "換位置{0}": "Change{0}",
  "{0}：換位置": "{0}: change location",
  "跟 install.bat 放在哪裡沒有關係": "It doesn't matter where install.bat is",
  "這裡已經有 iciici Forge v{0}，會換成 v{1}。你的遊戲和模型不會動。": "iciici Forge v{0} is already here and will be replaced by v{1}. Your games and models won't be touched.",
  "{0}\n清出空間，或換到別的位置。": "{0}\nFree up some space, or choose another location.",
  "幫我裝好，現在開始": "Install it for me now",
  "我要自己選": "Let me choose",
  "幫我裝好（建議）": "Install it for me (recommended)",
  "已經有的軟體就用你原本的，缺的幫你下載。下載的只給 iciici Forge 用，不裝進 Windows。桌面會多一個捷徑。": "Uses the software you already have and downloads what's missing. Downloads are only for iciici Forge and aren't installed into Windows. You get a shortcut on your desktop.",
  "自己決定每個軟體怎麼裝、放在哪裡，或先不裝。": "Decide how each program is installed and where it goes, or leave some out for now.",
  "另外還需要 {0}：幫你做事的 AI，要有付費的 Claude 帳號。它要你自己安裝，這裡裝完會告訴你怎麼做。": "You also need {0}, the AI that does the work. It requires a paid Claude account, and you install it yourself. You'll see how once setup is finished.",
  "安裝 iciici Forge": "Install iciici Forge",
  "已經看過你的電腦，還沒有下載或改動任何東西。下面選一個就好。": "Your computer has been checked. Nothing has been downloaded or changed yet. Just choose one below.",
  "還有 {0} 沒選。不想煩惱就按上面這個，只是先幫你選好，下一頁確認後才會下載": "Still to choose: {0}. If you're not sure, press the button above. It only chooses for you, and downloading starts after you confirm on the next page",
  "紅字那一欄要改一下": "Please fix the field marked in red",
  "都選好了，按「下一步」再確認一次": "All chosen. Press “Next” to check once more",
  "這個不能用：{0}\n\n{1}": "This one can't be used: {0}\n\n{1}",
  "會打開 {0} 的安裝程式，由你自己按": "{0}'s own installer opens, and you click through it",
  "看官方的安裝說明": "See the official install guide",
  "iciici Forge 會裝在": "iciici Forge goes in",
  "免安裝版的軟體會放在": "Portable software goes in",
  "免安裝版的軟體要放在哪個資料夾": "Choose the folder for portable software",
  "install.bat 放在哪裡都沒關係，不影響這兩個位置。不想換就不用動。": "It doesn't matter where install.bat is, these two locations stay the same. If you don't want to change them, leave them as they are.",
  "缺的軟體有兩種裝法，都是官方版本": "There are two ways to install what's missing. Both are the official version",
  "完整安裝": "Full install",
  "跟一般軟體一樣裝進 Windows，開始功能表找得到。": "Installed into Windows like any other software. You'll find it in the Start menu.",
  "適合：你自己平常也想打開來用": "Good if: you also want to open it yourself",
  "要移除：Windows 的「設定 > 應用程式」": "To remove: “Settings > Apps” in Windows",
  "免安裝版": "Portable version",
  "同一個官方軟體，解壓縮到一個資料夾就能用，不裝進 Windows，開始功能表也找不到。": "The same official software, just unpacked into a folder. It isn't installed into Windows and isn't in the Start menu.",
  "適合：只要 iciici Forge 能用就好": "Good if: it only has to work for iciici Forge",
  "要移除：刪掉那個資料夾": "To remove: delete that folder",
  "{0} 要怎麼裝": "How to install {0}",
  "想換別的{0}": "Choose another{0}",
  "{0} 想換別的": "Choose another {0}",
  "另外會放一個小東西（約 {0} MB，只給 iciici Forge 用，不裝進 Windows）": "One small extra comes along (about {0} MB, only for iciici Forge, not installed into Windows)",
  "另外會放兩個小東西（共約 {0} MB，只給 iciici Forge 用，不裝進 Windows）": "Two small extras come along (about {0} MB in total, only for iciici Forge, not installed into Windows)",
  "Python：讓 iciici Forge 能執行。你原本有 Python 也不受影響。": "Python: makes iciici Forge run. If you have your own Python, it isn't affected.",
  "GUT：自動檢查遊戲有沒有壞掉。": "GUT: checks automatically whether the game still works.",
  "下一步": "Next",
  "剩下的都用免安裝版": "Portable version for all the rest",
  "缺的請在右邊選一種裝法，全部選好就能按「下一步」。下一頁會再列一次，確認了才開始下載。": "Please choose how to install what's missing on the right. Once everything is chosen, you can press “Next”. The next page shows a list, and downloading only starts after you confirm.",
  "需要的軟體你都有了，直接按「下一步」就好。想換別的才要改。": "You already have all the software you need, so just press “Next”. Only change something if you want a different one.",
  "自己選每個軟體怎麼裝": "Choose how to install each program",
  "上一步": "Back",
  "軟體": "Software",
  "要做什麼": "What happens",
  "放在哪裡": "Where it goes",
  "會改到 Windows 嗎": "Changes Windows?",
  "會": "Yes",
  "不會": "No",
  "換成": "Switch to: ",
  "安裝": "Install",
  "桌面多一個捷徑": "Adds a shortcut to your desktop",
  "這裡不會下載或安裝它": "It isn't downloaded or installed here",
  "下載 {0} MB，接著打開 {1} 的安裝程式，由你自己按": "Downloads {0} MB, then opens the {1} installer for you to go through",
  "在它的安裝程式裡選": "You choose it in its installer",
  "下載 {0} MB，解壓縮就好": "Downloads {0} MB and unpacks it",
  "免安裝版的資料夾": "Folder for portable software",
  "不變": "Not changed",
  "用之前下載好的": "Uses the one downloaded before",
  "之後可以在 iciici Forge 裡補裝": "You can add it later in iciici Forge",
  "iciici Forge 自己要用的": "For the use of iciici Forge itself",
  "免安裝版的資料夾：{0}": "Folder for portable software: {0}",
  "你不用另外設定任何東西。iciici Forge 會自己記住每個軟體在哪裡。": "You don't have to set anything up. iciici Forge remembers where each program is.",
  "清出空間，或按「上一步」換到別的位置。": "Free up some space, or press “Back” and choose another location.",
  "開始": "Start",
  "確認後才會開始下載": "Downloading only starts after you confirm",
  "共下載約 {0} MB。按「開始」之前，你的電腦還沒有任何改變。": "About {0} MB to download. Until you press “Start”, nothing on your computer is changed.",
  "還沒開始": "Not started",
  "進行中": "Running",
  "好了": "Done",
  "沒有裝": "Not installed",
  "準備中": "Getting ready",
  "詳細過程": "Details",
  "正在安裝": "Installing",
  "下載的時間要看網路。可以把視窗縮小，去做別的事。": "How long the download takes depends on your network. You can minimize this window and do something else.",
  "這一步做到一半不能取消，請等它做完。如果開著別的安裝程式，請在那邊按": "This step can't be cancelled halfway, please wait until it's done. If another installer is open, please go through it there",
  "下載 {0}：{1}／{2} MB": "Downloading {0}: {1} of {2} MB",
  "沒有裝完": "Not completely installed",
  "已經下載好的軟體會留著，再試一次時不用重新下載。": "Software that is already downloaded is kept, so it won't be downloaded again when you retry.",
  "安裝程式停掉了，沒有留下原因": "The installer stopped without giving a reason",
  "裝在 {0}，你做的遊戲也會放在裡面。{1}": "Installed in {0}. The games you make are kept there too. {1}",
  "之後雙擊桌面的「iciici Forge」就能打開。": "From now on, double-click “iciici Forge” on your desktop to open it.",
  "現在不能：{0}": "Not possible yet: {0}",
  "現在可以：{0}": "Possible now: {0}",
  "{0} 沒有裝成：{1}": "{0} was not installed: {1}",
  "沒有裝：": "Not installed: ",
  "要補裝 {0}：按下面的「現在補裝」。之後想補，就打開 iciici Forge，按左下角「軟體」那一區的紅色名字。": "To add {0}: press “Install now” below. To do it later, open iciici Forge and click the red name under “Software” at the bottom left.",
  "{0}自己安裝 {1}": "{0}install {1} yourself",
  "另外，": "Also: ",
  "還差一步：": "One more step: ",
  "照官方說明安裝、登入就好，iciici Forge 會自己找到。": "Just follow the official guide to install it and sign in. iciici Forge will find it automatically.",
  "裝好之前不能：{0}": "Not possible until then: {0}",
  "現在就可以：{0}": "Possible now: {0}",
  "結果": "Result",
  "以後想移除的話": "If you want to remove it later",
  "免安裝版，之前就放好了": "Portable version, was already there",
  "免安裝版，放好了": "Portable version, ready",
  "整個 iciici Forge 都不用了，再刪掉左邊的資料夾": "When you no longer need iciici Forge at all, delete the folder on the left",
  "完整安裝，裝好了": "Full install, done",
  "Windows 的「設定 > 應用程式」": "“Settings > Apps” in Windows",
  "放好了": "Ready",
  "跟 {0} 同一個資料夾": "Same folder as {0}",
  "一起刪掉就好": "Delete them together",
  "這次沒有動它們，不用處理": "They weren't touched, nothing to do",
  "你選了先不裝": "You chose not to install it now",
  "沒有東西要移除": "Nothing to remove",
  "{0}，裝好了": "{0}, installed",
  "先把裡面 projects 資料夾的遊戲搬走，再刪掉整個資料夾和桌面的捷徑": "First move your games out of the projects folder inside it, then delete the whole folder and the desktop shortcut",
  "裝了什麼、放在哪裡、以後怎麼移除": "What was installed, where it is, and how to remove it later",
  "獨立視窗現在還不能用：{0}": "It can't open in its own window yet: {0}",
  "在那之前會用瀏覽器打開。": "Until then, it opens in your browser.",
  "桌面捷徑沒有建成功。之後要打開，雙擊 {0} 裡的 gui.bat。": "The desktop shortcut could not be created. To open it, double-click gui.bat in {0}.",
  "iciici Forge 裝好了，{0} 還沒有": "iciici Forge is installed, but {0} is still missing",
  "iciici Forge 裝好了": "iciici Forge is installed",
  "可以先打開來看，但有些事要補齊才能做。": "You can open it and look around, but some things only work once everything is there.",
  "按「打開 iciici Forge」就可以開始。": "Press “Open iciici Forge” to begin.",
  "現在補裝 {0}": "Install now: {0}",
  "打開 iciici Forge": "Open iciici Forge",
  "這一步做到一半不能取消，請等它做完。如果開著別的安裝程式，請先在那邊做完或關掉。": "This step can't be cancelled halfway, please wait until it's done. If another installer is open, please finish or close it first.",
  "要停止安裝嗎？\n\n做到一半的會刪掉，已經裝好的軟體會留著，下次不用重新下載。": "Stop installing?\n\nAnything half done is deleted. Software that is already installed stays, so it won't be downloaded again next time.",
  "安裝視窗打開中。這個黑色視窗請先留著，裝完會自己關掉。": "Opening the setup window. Please leave this black window open, it closes by itself when everything is done.",
  "安裝視窗打不開（{0}），改用文字問一樣的問題。\n": "The setup window can't be opened ({0}), so the same questions are asked here as text.\n",
  "幫遊戲留存檔點": "Keeps save points of your game",
  "幫遊戲留存檔點，AI 改壞了可以退回。你不用會用它": "Keeps save points of your game, so you can go back if the AI breaks something. You don't need to know how to use it",
  "不能寫遊戲、組合遊戲": "You can't write or assemble games",
  "裝進 Windows，之後你也能自己用 Git。途中 Windows 可能會跳出視窗問要不要允許，要按「是」": "Installed into Windows, so you can use Git yourself too. Windows may ask whether to allow it. Press “Yes”",
  "其他程式也能用 Git；安裝途中可以改": "Other programs can use Git too. You can change this during installation",
  "執行和檢查遊戲": "Runs and checks the game",
  "免費的遊戲引擎，執行和檢查遊戲": "Free game engine that runs and checks the game",
  "不能做模型、看模型、寫遊戲、組合遊戲、試玩、匯出遊戲": "You can't make or view models, or write, assemble, play or export games",
  "Godot 官方只有免安裝版，解壓縮就能用": "Godot only comes as a portable version. Unpack it and it's ready",
  "做模型": "Make a model",
  "免費的 3D 軟體，AI 用它做模型": "Free 3D software the AI uses to make models",
  "不能做模型、匯入模型、看模型": "You can't make, import or view models",
  "裝進 Windows，之後你也能自己打開 Blender。途中 Windows 會跳出視窗問要不要允許，要按「是」": "Installed into Windows, so you can open Blender yourself too. Windows will ask whether to allow it. Press “Yes”",
  "開始功能表多一個 Blender；雙擊 .blend 檔（Blender 的存檔）會用它打開": "Adds Blender to the Start menu. Double-clicking a .blend file (Blender's save file) opens it",
  "幫你做事的 AI": "The AI that does the work",
  "幫你做事的 AI，要有付費的 Claude 帳號": "The AI that does the work. It requires a paid Claude account",
  "不能做模型、寫遊戲、組合遊戲": "You can't make models, or write or assemble games",
  "要的是在終端機（打指令的視窗）輸入 claude 來用的那個。只裝 Claude 桌面 app 不行，兩個可以一起裝": "You need the one that runs when you type claude in a terminal (the window for typing commands). The Claude desktop app alone isn't enough. You can have both"
 }
}
'@ | ConvertFrom-Json

$langs = [ordered]@{ 'zh-Hant' = '繁體中文' }
foreach ($p in $translations.PSObject.Properties) { $langs[$p.Name] = $p.Value._name }
$langFile = if ($env:FORGE_LANG_FILE) { $env:FORGE_LANG_FILE } else { Join-Path $data 'language.txt' }      # 跟 gates/language.py 的 SAVED 一樣
$envLang = $env:FORGE_LANG; $chose = [bool]$Lang                                                             # $chose：使用者自己選過，裝好後要記下來
$words = @{}

function Set-Lang([string]$Code) {
    $script:Lang = $Code; $env:FORGE_LANG = $Code                                                            # 接著開的程式也用這種語言
    $script:words = New-Object System.Collections.Hashtable ([StringComparer]::Ordinal)
    if ($translations.$Code) { foreach ($p in $translations.$Code.PSObject.Properties) { $script:words[$p.Name] = $p.Value } }
}
function T([string]$Text) {
    # 換成現在的語言，再把 {0}、{1}… 換成後面的參數；沒有翻到就用原文
    $out = if ($words[$Text]) { $words[$Text] } else { $Text }
    for ($i = 0; $i -lt $args.Count; $i++) { $out = $out.Replace("{$i}", "$($args[$i])") }
    return $out
}
function Get-Lang {
    # 規則跟 gates/language.py 的 current、pick 一樣
    $saved = if (Test-Path -LiteralPath $langFile) { [IO.File]::ReadAllText($langFile).Trim() }
    foreach ($x in $Lang, $env:FORGE_LANG, $saved) { if ($x -and $langs.Contains($x)) { return $x } }
    $name = [Globalization.CultureInfo]::CurrentUICulture.Name
    if ($langs.Contains($name)) { return $name }
    $short = ($name -split '-')[0]
    if ($short -eq 'zh') { return 'zh-Hant' }
    foreach ($x in $langs.Keys) { if (($x -split '-')[0] -eq $short) { return $x } }
    return 'en'
}
Set-Lang (Get-Lang)

function Test-Same([string]$A, [string]$B) { return $A.TrimEnd('\') -eq $B.TrimEnd('\') }      # Windows 的路徑不分大小寫，-eq 也不分

$record = Read-Json $recordFile
$toolDirs = @(@(if ($env:FORGE_TOOLS) { $env:FORGE_TOOLS } elseif ($record -and $record.dirs) { $record.dirs } else { Join-Path $data 'tools' }) | Where-Object { $_ })

# ---------- 這台電腦有什麼 ----------
$fake = $env:FORGE_FAKE_PC
if ($fake) {
    $pc = Read-Json (Join-Path $fake 'pc.json')
    $programs = @(Join-Path $fake 'Program Files'); $local = Join-Path $fake 'Local'; $userHome = Join-Path $fake 'Home'
    $pathDirs = @($pc.path | Where-Object { $_ }); $steam = "$($pc.steam)"
} else {
    $programs = @($env:ProgramFiles, ${env:ProgramFiles(x86)} | Where-Object { $_ }); $local = $env:LOCALAPPDATA; $userHome = $HOME
    # 剛裝好的軟體要重開機或重新登入，新的 PATH 才會生效：直接讀 Windows 裡的設定就不用等
    $pathDirs = @(($env:PATH, [Environment]::GetEnvironmentVariable('PATH', 'User'), [Environment]::GetEnvironmentVariable('PATH', 'Machine')) -join ';' -split ';' | Where-Object { $_ } | Select-Object -Unique)
    $steam = "$((Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath)"
}

function Get-EnvPath([string]$Name) {
    if ($fake) { return "$($pc.env.$Name)" }
    foreach ($scope in 'Process', 'User', 'Machine') { $v = [Environment]::GetEnvironmentVariable($Name, $scope); if ($v) { return $v } }
}

function Get-Uninstall([string]$Pattern) {
    # Windows「設定 > 應用程式」那份清單裡寫的安裝位置
    if ($fake) { return @($pc.uninstall | Where-Object { $_.name -match $Pattern } | ForEach-Object { $_.location }) }
    $keys = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*', 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
    return @(Get-ItemProperty $keys -ErrorAction SilentlyContinue | Where-Object { "$($_.DisplayName)" -match $Pattern -and $_.InstallLocation } | ForEach-Object { $_.InstallLocation })
}

function Get-SteamApps {
    # Steam 可以把遊戲裝在好幾個硬碟，位置寫在 libraryfolders.vdf
    if (-not $steam) { return @() }
    $dirs = @($steam)
    $vdf = Join-Path $steam 'steamapps\libraryfolders.vdf'
    if (Test-Path -LiteralPath $vdf) { $dirs += [regex]::Matches((Get-Content -LiteralPath $vdf -Raw -Encoding UTF8), '"path"\s+"([^"]+)"') | ForEach-Object { $_.Groups[1].Value -replace '\\\\', '\' } }
    return @($dirs | ForEach-Object { Join-Path $_ 'steamapps\common' })
}

function Find-Files([string[]]$Patterns) {
    foreach ($p in $Patterns) { if ($p) { Get-Item -Path $p -ErrorAction SilentlyContinue | Where-Object { -not $_.PSIsContainer } | ForEach-Object { $_.FullName } } }
}

function Get-Places($t) {
    # 可能放著這個軟體的位置：[{ path, from }]。只看常見的位置，不會掃描整個硬碟
    $list = New-Object System.Collections.ArrayList
    $add = { param($paths, $from) foreach ($p in @($paths)) { if ($p) { [void]$list.Add(@{ path = "$p"; from = $from }) } } }
    $key = if ($t.env -and $t.need) { "$($t.id) $($t.need)" } else { $t.id }
    if ($record -and $record.tools.$key -and -not $t.site) { & $add $record.tools.$key.path 'record' }
    if ($t.file) { & $add (Find-Files @($toolDirs | ForEach-Object { Join-Path $_ "$($t.id)-*\$($t.file -replace '/', '\')" })) 'tools' }
    if ($t.env) { & $add (Get-EnvPath $t.env) 'env' }
    $apps = Get-SteamApps
    switch ($t.id) {
        'blender' {
            & $add (Get-Uninstall '^Blender' | ForEach-Object { Join-Path $_ 'blender.exe' }) 'windows'
            & $add (Find-Files @($programs | ForEach-Object { Join-Path $_ 'Blender Foundation\*\blender.exe' })) 'windows'
            & $add ($apps | ForEach-Object { Join-Path $_ 'Blender\blender.exe' }) 'steam'
        }
        'godot' {
            & $add ($apps | ForEach-Object { Join-Path $_ 'Godot Engine\godot.windows.opt.tools.64.exe' }) 'steam'
            & $add (Find-Files @(@($programs[0], (Join-Path $local 'Microsoft')) | ForEach-Object { Join-Path $_ 'WinGet\Packages\GodotEngine.GodotEngine*\Godot*_win64_console.exe'; Join-Path $_ 'WinGet\Packages\GodotEngine.GodotEngine*\Godot*_win64.exe' })) 'winget'
        }
        'git' {
            & $add (Get-Uninstall '^Git( version .*)?$' | ForEach-Object { Join-Path $_ 'cmd\git.exe' }) 'windows'
            & $add (Join-Path $programs[0] 'Git\cmd\git.exe') 'windows'
            & $add (Join-Path $local 'Programs\Git\cmd\git.exe') 'windows'
        }
    }
    & $add ($pathDirs | ForEach-Object { foreach ($x in '.exe', '.cmd') { [IO.Path]::Combine($_.Trim('"'), $t.id + $x) } }) 'path'
    if ($t.site) {                                       # Claude Code：能用 claude 指令就是有；再來是官方安裝程式放的位置；0.1.0 記過的最後才看
        & $add (Join-Path $userHome '.local\bin\claude.exe') 'windows'
        if ($record) { & $add $record.tools.$key.path 'record' }
    }
    $seen = @{}
    foreach ($x in $list) {
        try { if (-not (Test-Path -LiteralPath $x.path -PathType Leaf)) { continue } } catch { continue }
        $x.path = (Get-Item -LiteralPath $x.path).FullName
        if ($t.id -eq 'git' -and $x.path -match '^(.+?)\\(mingw64\\)?bin\\git\.exe$' -and (Test-Path -LiteralPath "$($Matches[1])\cmd\git.exe")) { $x.path = "$($Matches[1])\cmd\git.exe" }      # 同一份 Git 裡有好幾個 git.exe
        if ($seen[$x.path.ToLower()]) { continue }
        $seen[$x.path.ToLower()] = $true
        $x
    }
}

$asked = @{}
function Get-VersionText([string]$Path) {
    # 執行一次，問它是哪一版。打不開、太久沒回應都當成沒有。問過的記著：檢查結果每種語言各做一份，不用重新問
    if ($asked.ContainsKey($Path)) { return $asked[$Path] }
    $asked[$Path] = ''
    try {
        $si = New-Object Diagnostics.ProcessStartInfo $Path, '--version'
        $si.UseShellExecute = $false; $si.RedirectStandardOutput = $true; $si.RedirectStandardError = $true; $si.RedirectStandardInput = $true; $si.CreateNoWindow = $true
        $p = [Diagnostics.Process]::Start($si)
        $p.StandardInput.Close()
        $text = $p.StandardOutput.ReadToEndAsync(); [void]$p.StandardError.ReadToEndAsync()
        if (-not $p.WaitForExit(60000)) { $p.Kill(); return '' }
        if ($p.ExitCode -eq 0) { $asked[$Path] = $text.Result.Trim() }
    } catch { }
    return $asked[$Path]
}

function Get-Verdict($t, [string]$Text) {
    # 版本合不合用。update.py 的 judge 是同一套規則，要改就兩邊一起改
    $m = [regex]::Match($Text, $t.ver, 'Multiline')
    if (-not $m.Success) { return @{ ok = $false; version = ''; why = (T '打開後沒有回報版本，這裡沒辦法用') } }
    $v = $m.Groups[1].Value
    if ($Text -like '*.mono.*') { return @{ ok = $false; version = $v; why = (T '是寫 C# 用的 .NET 版，這裡要用一般版的 {0}' $t.need) } }
    if ($t.accept -and -not [regex]::IsMatch($Text, $t.accept, 'Multiline')) { return @{ ok = $false; version = $v; why = (T '是 {0}，但這裡需要 {1}' $v $t.need) } }
    if ($t.min -and [version](($v -split '\.')[0..1] -join '.') -lt [version]$t.min) { return @{ ok = $false; version = $v; why = (T '是 {0}，但這裡需要 {1} 以上' $v $t.need) } }
    return @{ ok = $true; version = $v; why = '' }
}

function Get-Home([string]$Path) {
    # 顯示用：軟體的資料夾，不寫到 cmd\git.exe 那麼細
    $d = Split-Path $Path
    if ((Split-Path $d -Leaf) -eq 'cmd') { $d = Split-Path $d }
    return $d
}

function Test-Mine([string]$Path) {
    # 是不是 iciici Forge 之前自己下載的免安裝版
    return [bool]@($toolDirs | Where-Object { $Path.StartsWith("$($_.TrimEnd('\'))\", [StringComparison]::OrdinalIgnoreCase) })
}

function Get-Soft($t) {
    # 一個軟體的檢查結果和可以怎麼選。介面的更新視窗、「軟體」頁也用這一份
    $found = @(Get-Places $t | Select-Object -First $(if ($t.site) { 1 } else { 99 }) | ForEach-Object { $r = Get-Verdict $t (Get-VersionText $_.path); @{ path = $_.path; from = $_.from; ok = $r.ok; version = $r.version; why = $r.why } })
    $good = @($found | Where-Object { $_.ok } | Sort-Object @{ e = { $_.from -ne 'record' } }, @{ e = { [version]($_.version + '.0' * [Math]::Max(0, 2 - ($_.version -split '\.').Count)) }; Descending = $true })
    $need = "$($t.need)$(if ($t.min) { (T ' 以上') })"
    $lines = @()
    if ($good) {
        $state = 'ok'; $title = if (Test-Mine $good[0].path) { (T '已經下載好，可以用') } else { (T '已經有，可以用') }
        $lines = @((T '版本 {0}{1}' $good[0].version $(if (-not $t.site) { (T '，在 {0}' $(Get-Home $good[0].path)) })))
    } elseif ($found) {
        $bad = @($found | Sort-Object @{ e = { -not $_.version } })[0]
        $state = 'old'
        $title = if (-not $bad.version) { (T '找到了，但是打不開') } elseif ($bad.why -like '*.NET*') { (T '你有的是 .NET 版，這裡需要一般版的 {0}' $need) } else { (T '你有 {0}，但這裡需要 {1}' $bad.version $need) }
        $lines = @((T '在 {0}' $(Get-Home $bad.path))) + @(if ($t.env) { (T '不會動它，兩個版本可以一起放') })
    } else {
        $state = 'none'; $title = (T '這台電腦沒有找到'); $lines = @(if ($need) { (T '需要 {0} 版{1}' $t.need $(if ($t.min) { (T '以上') })) })
    }
    if ($t.site -and -not $good) { $lines += (T '做模型、寫遊戲要用它。'), (T '{0}。' (T $t.note)), (T '{0}裝好後會自己找到，不用回來設定。' $(if ($found) { (T '重新') })) }        # 不幫忙裝的（Claude Code）：只說有沒有，不用選，也不擋其他軟體
    if ($t.id -eq 'blender' -and -not $good -and -not $fake -and (Get-Command Get-AppxPackage -ErrorAction SilentlyContinue)) {
        try { if (Get-AppxPackage -Name 'BlenderFoundation.Blender*') { $lines += (T '有微軟商店版的 Blender，但它不能給其他程式用，請另外選一種') } } catch { }
    }
    $exe = if ($t.exe) { $t.exe } elseif ($t.id -eq 'godot') { (T 'Godot 執行檔') } else { "$($t.id).exe" }
    $options = @(foreach ($g in $good | Select-Object -First 4) {
        $label = if (Test-Mine $g.path) { (T '用已經下載好的') } else { (T '用我原本的') }
        @{ how = 'own'; mine = (Test-Mine $g.path); path = $g.path; mb = 0; disk = 0; label = "$label$(if ($good.Count -gt 1) { " $($g.version)" })"; help = (T '不用下載。在 {0}' $(Get-Home $g.path)) }
    })
    if ($t.full) { $options += @{ how = 'full'; path = ''; mb = $t.full.mb; disk = $t.disk; label = (T '完整安裝（下載 {0} MB）' $t.full.mb); help = (T $t.full.help) } }
    if ($t.url -and -not ($good | Where-Object { $_.path -like "*\$($t.id)-$($t.version)\*" -and $_.from -in 'tools', 'record' })) { $options += @{ how = 'portable'; path = ''; mb = $t.mb; disk = $t.disk; label = (T '免安裝版（下載 {0} MB）' $t.mb); help = (T '解壓縮到一個資料夾，只給 iciici Forge 用。你不用按任何東西') } }
    if (-not $good) { $options += @{ how = 'skip'; path = ''; mb = 0; disk = 0; label = (T '先不裝'); help = (T '{0}。之後可以補裝' (T $t.less)) } }
    $options += @{ how = 'pick'; path = ''; mb = 0; disk = 0; label = (T '其實我有{0}，只是沒找到{1}' $(if ($t.need) { " $need" }) $([char]0x2026)); help = (T '很少用到。按了會請你選出 {0} 這個檔案' $exe) }
    if ($good) { $options[-1].label = (T '用電腦上另一個 {0}{1}' $t.name $([char]0x2026)) }
    if ($t.site) { $options = @() }
    # 先選好哪一個：現在用的還能用就繼續用；不能用就照上次的裝法；第一次就用找到的；都沒有的話不替使用者決定
    $last = if ($record) { $record.last.$($t.id) }
    $pick = -1
    if ($good -and ($good[0].from -eq 'record' -or $last -notin 'full', 'portable')) { $pick = 0 }
    elseif ($last -in 'full', 'portable', 'skip') { for ($i = 0; $i -lt $options.Count; $i++) { if ($options[$i].how -eq $last) { $pick = $i } } }
    if ($pick -lt 0 -and $good) { $pick = 0 }
    if ($t.site) { $pick = -1 }
    return @{ id = $t.id; name = $t.name; version = "$($t.version)"; need = "$($t.need)"; what = (T $t.what); about = (T $t.about); less = (T $t.less); only = (T $t.only); site = "$($t.site)"; note = (T $t.note); change = (T $t.full.change)
              state = $state; title = $title; lines = @($lines | Where-Object { $_ }); found = @($found); options = @($options); default = $pick }
}

function Get-Wanted($rel) { return @(foreach ($id in 'blender', 'godot', 'claude', 'git') { if ($id -eq 'claude') { $rel.claude } else { $rel.tools | Where-Object { $_.id -eq $id -and $_.need } } }) | Where-Object { $_ } }

function Get-Survey($rel) {
    $fixed = @(foreach ($t in $rel.tools | Where-Object { -not $_.need }) {
        $have = [bool]@($toolDirs | Where-Object { Test-Path -LiteralPath (Join-Path $_ "$($t.id)-$($t.version)\$($t.file)") })
        @{ id = $t.id; name = $t.name; version = $t.version; mb = $t.mb; disk = $t.disk; have = $have }
    })
    return @{ version = $rel.version; soft = @(Get-Wanted $rel | ForEach-Object { Get-Soft $_ }); fixed = $fixed; tools = $toolDirs[0] }
}

# ---------- 最新版 ----------
function Get-Checked([string]$Url, [string]$File, [string]$Sha256) {
    Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $File
    if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash -ne $Sha256) { throw (T "下載回來的檔案不完整，或內容跟官方的不一樣，所以沒有安裝。請再試一次；一直這樣的話，可能是網路或防毒軟體擋住了。`n（{0}，SHA-256 不符）" $Url) }
}

function Get-Latest {
    # 回傳 { info: 那一版的 release.json, zip: 本機的檔案, asset: 要下載的 }。只抓一個小檔案，不下載安裝檔
    if ($Zip) {
        $path = (Resolve-Path -LiteralPath $Zip).ProviderPath
        $z = [IO.Compression.ZipFile]::OpenRead($path)
        try {
            $e = @($z.Entries | Where-Object { $_.FullName -match '^[^/]+/release\.json$' })[0]
            if (-not $e) { throw (T '這不是 iciici Forge 的安裝檔：{0}' $path) }
            $r = New-Object IO.StreamReader($e.Open(), $utf8)
            $rel = $r.ReadToEnd() | ConvertFrom-Json; $r.Close()
        } finally { $z.Dispose() }
        return @{ info = $rel; zip = $path; asset = $null }
    }
    $api = Invoke-RestMethod -UseBasicParsing -Uri "https://api.github.com/repos/$repo/releases/latest" -Headers @{ 'User-Agent' = 'iciici-forge-install' }
    $got = foreach ($pattern in '^iciici-forge-[\d.]+\.zip$', '^release\.json$') {
        $a = @($api.assets | Where-Object { $_.name -match $pattern })[0]
        if (-not $a -or "$($a.digest)" -notmatch '^sha256:[0-9a-f]{64}$') { throw (T '最新的發布裡沒有安裝檔，或 GitHub 沒有提供它的 SHA-256') }
        @{ url = $a.browser_download_url; sha256 = $a.digest.Substring(7); mb = [Math]::Max(1, [Math]::Round($a.size / 1MB)) }
    }
    $f = [IO.Path]::GetTempFileName()
    try { Get-Checked $got[1].url $f $got[1].sha256; $rel = Read-Json $f } finally { Remove-Item -LiteralPath $f -Force }
    return @{ info = $rel; zip = ''; asset = $got[0] }
}

function Test-Target([string]$Path) {
    # 這個位置能不能裝；可以就是空字串
    if (-not $Path -or $Path -match '[<>|?*"]' -or $Path -notmatch '^[A-Za-z]:[\\/]') { return (T '要寫完整的位置，例如 D:\iciici-forge') }
    if ($Path.TrimEnd('\', '/').Length -le 2) { return (T '不能直接放在磁碟機的最上層，請指定一個資料夾') }
    if (-not (Test-Path -LiteralPath ($Path.Substring(0, 3)))) { return (T '找不到 {0} 這個磁碟機' $($Path.Substring(0, 2))) }
    if (Test-Path -LiteralPath (Join-Path $Path '.git')) { return (T '這個資料夾是用 git 下載的，請用 git pull 更新，或換一個位置') }
    if ((Test-Path -LiteralPath $Path) -and -not (Test-Path -LiteralPath (Join-Path $Path 'release.json')) -and @(Get-ChildItem -LiteralPath $Path -Force | Where-Object { $_.Name -ne '.update' })) { return (T '這個資料夾裡已經有別的東西，請換一個空的') }
    return ''
}
function Test-Tools([string]$Path, [string]$Root) {
    # 免安裝版能不能放在這裡；可以就是空字串。放在 iciici Forge 的資料夾裡的話，安裝時會被當成別人的東西擋下來
    if ($Path -notmatch '^[A-Za-z]:\\.' -or $Path -match '[<>|?*"]') { return (T '要寫完整的位置，例如 D:\forge-tools') }
    if (-not (Test-Path -LiteralPath ($Path.Substring(0, 3)))) { return (T '找不到 {0} 這個磁碟機' $($Path.Substring(0, 2))) }
    if ("$($Path.TrimEnd('\'))\".StartsWith("$($Root.TrimEnd('\'))\", [StringComparison]::OrdinalIgnoreCase)) { return (T '不能放在 iciici Forge 自己的資料夾裡，請換一個位置') }
    return ''
}
function Format-Path([string]$Path) {
    try { $p = [IO.Path]::GetFullPath($Path.Trim().Trim('"')) } catch { return $Path }
    if ($p.Length -gt 3) { $p = $p.TrimEnd('\') }                                   # 結尾的 \ 會讓後面的參數黏在一起
    return $p
}

function Get-Room([string]$Path) {
    # 那顆硬碟還有多少 MB；看不出來就當成夠
    try { return (New-Object IO.DriveInfo ($Path.Substring(0, 1))).AvailableFreeSpace / 1MB } catch { return [double]::MaxValue }
}

function Get-Lack($plan, $survey) {
    # 空間不夠的硬碟；夠就是空字串。算法：下載的檔案＋裝好後的大小
    $use = @{}
    $count = { param($path, $mb) $d = $path.Substring(0, 1).ToUpper(); $use[$d] = $use[$d] + $mb }
    & $count $plan.dir 200
    foreach ($t in $survey.fixed) { if (-not $t.have) { & $count $plan.tools ($t.mb + $t.disk) } }
    foreach ($s in $survey.soft) {
        $o = $plan.picked[$s.id]
        if ($o.how -eq 'portable') { & $count $plan.tools ($o.mb + $o.disk) }
        if ($o.how -eq 'full') { & $count $env:SystemDrive ($o.mb * 2 + $o.disk) }
    }
    $bad = foreach ($d in $use.Keys) { $free = Get-Room "${d}:"; if ($free -lt $use[$d]) { (T '{0} 槽的空間不夠：大約需要 {1} GB，剩下 {2} GB' $d $([Math]::Round($use[$d] / 1024, 1)) $([Math]::Round($free / 1024, 1))) } }
    return @($bad) -join "`n"
}

function Remove-Tree([string]$Path) {
    # 用 rd 刪：Blender 有些檔案的路徑太長，Remove-Item 刪不掉。剛關掉的程式可能還握著檔案，刪不掉就等一下再試
    $ErrorActionPreference = 'Continue'         # 只管這個函式裡面：rd 印出錯誤的話，PowerShell 會當成整個程式出錯
    for ($n = 0; $n -lt 8 -and $Path -and (Test-Path -LiteralPath $Path); $n++) {
        if ($n) { Start-Sleep -Milliseconds 300 }
        & "$env:SystemRoot\System32\cmd.exe" /c "rd /s /q `"\\?\$Path`"" 2>$null
    }
}

# ---------- 動手 ----------
function Invoke-Work($plan) {
    # plan：{ dir, tools, tmp, zip, asset, version, choices, result, yes }。回傳碼 0 才是裝好
    New-Item -ItemType Directory -Force -Path $plan.tmp | Out-Null
    $file = "$($plan.zip)"
    if (-not $file) {
        $file = Join-Path $plan.tmp 'forge.zip'
        if (-not (Test-Path -LiteralPath $file)) {
            Write-Host (T '下載 iciici Forge v{0}' $plan.version)
            Get-Checked $plan.asset.url "$file.part" $plan.asset.sha256
            Move-Item -LiteralPath "$file.part" -Destination $file
        }
    }
    $src = Join-Path $plan.tmp 'src'
    Remove-Tree $src
    [IO.Compression.ZipFile]::ExtractToDirectory($file, $src)
    $src = @(Get-ChildItem -LiteralPath $src -Directory)[0].FullName
    $rel = Read-Json (Join-Path $src 'release.json')
    if ($rel.version -ne $plan.version) { throw (T '下載的內容寫的是 v{0}，不是剛才查到的 v{1}。請重新執行一次' $rel.version $plan.version) }

    $p = @($rel.tools | Where-Object { $_.id -eq 'python' })[0]
    $py = @(@($plan.tools) + $toolDirs | ForEach-Object { Join-Path $_ "python-$($p.version)\$($p.file)" } | Where-Object { Test-Path -LiteralPath $_ })[0]      # 位置和 update.py 的 tool_path 一樣
    if (-not $py) {
        Write-Host (T '下載 Python {0}（約 {1} MB）' $p.version $p.mb)
        $f = Join-Path $plan.tmp 'python.zip'
        Get-Checked $p.url $f $p.sha256
        New-Item -ItemType Directory -Force -Path $plan.tools | Out-Null
        $home310 = Join-Path $plan.tools "python-$($p.version)"
        $new = Join-Path $plan.tools ('.new-' + [Guid]::NewGuid().ToString('N').Substring(0, 8))      # 解開後再改名：有那個資料夾就代表是完整的
        try {
            [IO.Compression.ZipFile]::ExtractToDirectory($f, $new)
            Remove-Tree $home310                                                    # 上次沒裝完整的
            Move-Item -LiteralPath (Join-Path $new $p.inside) -Destination $home310
        } finally { Remove-Tree $new }
        $py = Join-Path $home310 $p.file
    }
    $planFile = Join-Path $plan.tmp 'plan.json'
    Save-Json $planFile @{ tools = $plan.tools; choices = $plan.choices; result = $plan.result }
    # 下載到一半的檔案都放在 tmp 裡，取消時一起刪掉
    $env:TEMP = $env:TMP = $plan.tmp
    $more = @(if ($plan.yes) { '--yes' })
    & $py -I -X utf8 (Join-Path $src 'update.py') install --from $src --root $plan.dir --plan $planFile @more | Out-Host
    $code = $LASTEXITCODE
    if ($code -eq 0 -and $plan.lang) { New-Item -ItemType Directory -Force -Path (Split-Path $langFile) | Out-Null; [IO.File]::WriteAllText($langFile, $plan.lang, $utf8) }      # 介面和其他指令也用同一種語言
    return $code
}

function New-Plan([string]$Dir, [string]$Tools, $latest, $choices) {
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('iciici-forge-' + [Guid]::NewGuid().ToString('N').Substring(0, 8))
    return @{ dir = $Dir; tools = $Tools; tmp = $tmp; zip = $latest.zip; asset = $latest.asset; version = $latest.info.version; choices = $choices; result = (Join-Path $tmp 'result.json'); lang = $(if ($chose) { $Lang } else { '' }) }
}

# ---------- 給別人叫的 ----------
if ($Check -or $Pick) {
    try {
        $latest = if ($Info) { @{ info = Read-Json $Info } } else { Get-Latest }
        if ($Check) {
            $now = Get-Survey $latest.info
            $all = @{ $Lang = $now }                                                # 安裝視窗第一頁可以換語言：先把每一種都準備好，換的時候不用再等一次
            if (-not $Info) { $first = $Lang; foreach ($x in $langs.Keys) { if ($x -ne $first) { Set-Lang $x; $all[$x] = Get-Survey $latest.info } }; Set-Lang $first }
            Save-Json $Out (@{ latest = $(if ($Info) { $null } else { $latest }); all = $(if ($Info) { $null } else { $all }) } + $now)
        } else {
            $t = Get-Wanted $latest.info | Where-Object { $_.id -eq $Pick }
            Add-Type -AssemblyName System.Windows.Forms
            $dlg = New-Object System.Windows.Forms.OpenFileDialog
            $dlg.Title = (T '選出你的 {0}' $t.name); $dlg.Filter = (T '{0}|{1}*.exe;{2}*.cmd|所有程式|*.exe;*.cmd' $t.name $t.id $t.id)
            $top = New-Object System.Windows.Forms.Form -Property @{ TopMost = $true }        # 沒有這個的話，選檔視窗會開在介面後面
            $path = if ($dlg.ShowDialog($top) -eq 'OK') { $dlg.FileName } else { '' }
            $r = if ($path) { Get-Verdict $t (Get-VersionText $path) } else { @{ ok = $false; version = ''; why = '' } }
            Save-Json $Out (@{ path = $path } + $r)
        }
        exit 0
    } catch {
        if ($Out) { Save-Json $Out @{ error = "$($_.Exception.Message)" } }
        Write-Host "$($_.Exception.Message)"
        exit 1
    }
}
if ($Work) {
    try { exit (Invoke-Work (Read-Json $Work)) } catch { Write-Host (T '沒有完成：{0}' $_.Exception.Message); exit 1 }
}

# ---------- 開始 ----------
if (-not [Environment]::Is64BitOperatingSystem -or [Environment]::OSVersion.Version.Build -lt 17763) {
    Write-Host (T '需要 64 位元的 Windows 10（1809 以後）或 Windows 11') -ForegroundColor Red
    exit 1
}
$here = $PSScriptRoot -and (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'release.json')) -and (Test-Path -LiteralPath (Join-Path $PSScriptRoot '.update'))      # 從裝好的工具資料夾裡執行：就是要修復或更新那一份
$Dir = if ($Dir) { Format-Path $Dir } elseif ($here) { $PSScriptRoot } else { Join-Path $HOME 'iciici-forge' }

function Get-ChoiceTable($picked) {
    $c = @{}
    foreach ($id in $picked.Keys) { $c[$id] = @{ how = $picked[$id].how; path = "$($picked[$id].path)" } }
    return $c
}
function Get-Download($plan, $survey, $latest) {
    # 總共要下載多少 MB
    $mb = if ($latest.asset) { $latest.asset.mb } else { 0 }
    foreach ($t in $survey.fixed) { if (-not $t.have) { $mb += $t.mb } }
    foreach ($o in $plan.picked.Values) { $mb += $o.mb }
    return $mb
}

function Get-Easy($survey) {
    # 「幫我裝好」的選法：能用的就用原本的，缺的用免安裝版（官方沒有出的才用完整安裝）
    $c = @{}
    foreach ($x in $survey.soft) { if (-not $x.site) { $c[$x.id] = if ($x.state -eq 'ok') { $x.options[0] } else { @(foreach ($how in 'portable', 'full') { $x.options | Where-Object { $_.how -eq $how } })[0] } } }
    return $c
}

function Start-Text {
    # 不開視窗，用文字問一樣的問題
    $code = 1; $plan = $null
    try {
        Write-Host (T 'iciici Forge 安裝程式') -ForegroundColor Cyan
        if (-not $Yes) { foreach ($x in $langs.Keys) { if ($x -ne $Lang) { Write-Host "$($langs[$x]): install.bat -Text -Lang $x" -ForegroundColor DarkGray } } }
        Write-Host (T '正在看你的電腦有什麼（還沒有下載軟體，也沒有改動任何東西）')
        $latest = Get-Latest
        $survey = Get-Survey $latest.info
        $picked = @{}; $tools = $survey.tools; $easy = $null
        if (-not $Yes) {
            Write-Host (T "`n1) 幫我裝好（建議）`n   已經有的就用你原本的，缺的幫你下載。按下去之前會再列一次")
            Write-Host (T "2) 我要自己選`n   自己決定每個軟體怎麼裝、放在哪裡")
            do { $in = (Read-Host (T '選哪一個？輸入數字，直接按 Enter 是 1')).Trim(); if ($in -notin '', '1', '2') { Write-Host (T '請輸入上面的數字') } } until ($in -in '', '1', '2')
            if ($in -ne '2') { $easy = Get-Easy $survey }
        }
        foreach ($s in $survey.soft) {
            Write-Host (T "`n{0}：{1}" $s.name $s.about) -ForegroundColor Cyan
            Write-Host "  $($s.title)"
            foreach ($x in $s.lines) { Write-Host "  $x" }
            if ($s.site) { if ($s.state -ne 'ok') { Write-Host (T '  官方的安裝說明：{0}' $s.site) }; continue }
            if ($Yes -or $easy) {
                $o = if ($easy) { $easy[$s.id] } elseif ($s.default -ge 0) { $s.options[$s.default] } else { @(foreach ($how in 'portable', 'full') { $s.options | Where-Object { $_.how -eq $how } })[0] }
                Write-Host "  → $($o.label)"
                $picked[$s.id] = $o
                continue
            }
            for ($i = 0; $i -lt $s.options.Count; $i++) { Write-Host "  $($i + 1)) $($s.options[$i].label)"; Write-Host "     $($s.options[$i].help)" -ForegroundColor DarkGray }
            while (-not $picked[$s.id]) {
                $in = (Read-Host (T '  選哪一個？輸入數字{0}' $(if ($s.default -ge 0) { (T '，直接按 Enter 是 {0}' $($s.default + 1)) }))).Trim()
                $n = if (-not $in -and $s.default -ge 0) { $s.default } elseif ($in -match '^\d$') { [int]$in - 1 } else { -1 }
                if ($n -lt 0 -or $n -ge $s.options.Count) { Write-Host (T '  請輸入上面的數字'); continue }
                $o = $s.options[$n]
                if ($o.how -eq 'pick') {
                    $path = (Read-Host (T '  程式的完整位置（可以把檔案拖進這個視窗）')).Trim().Trim('"')
                    if (-not $path) { continue }
                    $r = Get-Verdict (Get-Wanted $latest.info | Where-Object { $_.id -eq $s.id }) (Get-VersionText $path)
                    if (-not $r.ok) { Write-Host (T '  這個不能用：{0}' $r.why) -ForegroundColor Yellow; continue }
                    $o = @{ how = 'own'; path = $path; mb = 0; disk = 0; label = (T '用你指定的 {0}' $r.version) }
                }
                $picked[$s.id] = $o
            }
        }
        if (-not $Yes -and -not $easy) {
            while ($true) {
                Write-Host (T "`niciici Forge 會裝在 {0}（跟 install.bat 放在哪裡沒有關係）" $Dir)
                $in = Read-Host (T '直接按 Enter 就裝在這裡，或輸入別的完整位置')
                if ($in.Trim()) { $script:Dir = Format-Path $in }
                $why = Test-Target $Dir
                if (-not $why) { break }
                Write-Host $why -ForegroundColor Yellow
                $script:Dir = Join-Path $HOME 'iciici-forge'
            }
            while ($true) {
                $in = Read-Host (T "免安裝版的軟體放在 {0}`n直接按 Enter 就放在這裡，或輸入別的完整位置" $tools)
                $to = if ($in.Trim()) { Format-Path $in } else { $tools }
                $why = Test-Tools $to $Dir
                if (-not $why) { $tools = $to; break }
                Write-Host $why -ForegroundColor Yellow
            }
        }
        $why = Test-Target $Dir
        if ($why) { throw (T '{0}（{1}）' $why $Dir) }
        $why = Test-Tools $tools $Dir
        if ($why) { throw (T '免安裝版的軟體{0}（{1}）' $why $tools) }
        $plan = New-Plan $Dir $tools $latest (Get-ChoiceTable $picked)
        $plan.picked = $picked
        $lack = Get-Lack $plan $survey
        if ($lack) { throw $lack }
        Write-Host (T "`n確認一下，還沒有開始下載：") -ForegroundColor Cyan
        Write-Host (T '  iciici Forge v{0}，裝在 {1}，桌面會多一個捷徑' $latest.info.version $Dir)
        foreach ($s in $survey.soft) { Write-Host (T '  {0}：{1}{2}' $s.name $(if (-not $s.site) { $picked[$s.id].label } elseif ($s.state -eq 'ok') { (T '用你原本的') } else { (T '你之後自己安裝') }) $(if ($picked[$s.id].how -eq 'full' -and $s.change) { (T '。會改到 Windows：{0}' $s.change) })) }
        Write-Host (T '  Python、GUT：只給 iciici Forge 用，放在免安裝版的資料夾')
        Write-Host (T '  共下載約 {0} MB' $(Get-Download $plan $survey $latest))
        if (-not $Yes -and (Read-Host (T '開始就按 Enter，不要就輸入 n')).Trim() -match '^[nN]') { Write-Host (T '已取消，你的電腦沒有任何改變。'); return 0 }
        $code = Invoke-Work $plan
        $r = Read-Json $plan.result
        $miss = @($r.soft | Where-Object { $_ -and (-not $_.ok -or $_.how -in 'skip', 'none') })
        if ($miss) {
            $self = @($survey.soft | Where-Object { $_.site -and $_.id -in @($miss.id) })
            Write-Host (T "{0} 還沒有。`n現在不能：{1}`n現在可以：{2}" $(@($miss.name) -join (T '、')) $r.able.no $r.able.yes) -ForegroundColor Yellow
            $names = @($miss | Where-Object { $_.id -notin @($self.id) } | ForEach-Object { $_.name }) -join (T '、')
            if ($names) { Write-Host (T '要補裝 {0}：打開 iciici Forge，按左下角「軟體」那一區的紅色名字' $names) -ForegroundColor Yellow }
            foreach ($x in $self) { Write-Host (T '{0} 請自己安裝。{1}。官方說明：{2}' $x.name $x.note $x.site) -ForegroundColor Yellow }
        }
    } catch {
        Write-Host (T "`n沒有完成：{0}" $_.Exception.Message) -ForegroundColor Red
        Write-Host (T '可以直接再執行一次，已經下載好的軟體不會重新下載。')
    } finally {
        if ($plan) { Remove-Tree $plan.tmp }
    }
    if ($code -eq 0 -and -not $Yes) { [void](Read-Host (T "`n按 Enter 關閉")) }                   # 失敗時由 install.bat 停住
    return $code
}

if ($Text -or $Yes) { exit (Start-Text) }

# ---------- 安裝視窗 ----------
$xaml = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml" Title="iciici Forge"
        Width="960" Height="860" MinWidth="780" MinHeight="480" WindowStartupLocation="CenterScreen" FontFamily="Segoe UI, Microsoft JhengHei UI" FontSize="14" Background="#FFFFFF" Foreground="#14201D" UseLayoutRounding="True" TextOptions.TextFormattingMode="Display">
  <Window.Resources>
    <Style TargetType="Button">
      <Setter Property="Background" Value="#FFFFFF"/><Setter Property="Foreground" Value="#14201D"/><Setter Property="BorderBrush" Value="#8FA09B"/><Setter Property="Padding" Value="18,8"/><Setter Property="Margin" Value="10,0,0,0"/><Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template"><Setter.Value><ControlTemplate TargetType="Button">
        <Border x:Name="b" Background="{TemplateBinding Background}" BorderBrush="{TemplateBinding BorderBrush}" BorderThickness="1" CornerRadius="4" Padding="{TemplateBinding Padding}"><ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/></Border>
        <ControlTemplate.Triggers>
          <Trigger Property="IsMouseOver" Value="True"><Setter TargetName="b" Property="Opacity" Value="0.85"/></Trigger>
          <Trigger Property="IsKeyboardFocused" Value="True"><Setter TargetName="b" Property="BorderThickness" Value="2"/></Trigger>
          <Trigger Property="IsEnabled" Value="False"><Setter TargetName="b" Property="Background" Value="#E4E9E7"/><Setter TargetName="b" Property="BorderBrush" Value="#CBD4D1"/><Setter Property="Foreground" Value="#8B9793"/></Trigger>
        </ControlTemplate.Triggers></ControlTemplate></Setter.Value></Setter>
    </Style>
    <Style x:Key="Go" TargetType="Button" BasedOn="{StaticResource {x:Type Button}}"><Setter Property="Background" Value="#0A7A50"/><Setter Property="BorderBrush" Value="#0A7A50"/><Setter Property="Foreground" Value="#FFFFFF"/></Style>
    <Style x:Key="Line" TargetType="Button" BasedOn="{StaticResource {x:Type Button}}"><Setter Property="BorderBrush" Value="#0A7A50"/><Setter Property="Foreground" Value="#0A7A50"/><Setter Property="Margin" Value="0"/></Style>
    <Style x:Key="Link" TargetType="Button"><Setter Property="Cursor" Value="Hand"/><Setter Property="Foreground" Value="#0A7A50"/><Setter Property="Template"><Setter.Value><ControlTemplate TargetType="Button"><Border Background="Transparent" Padding="4,2"><ContentPresenter/></Border></ControlTemplate></Setter.Value></Setter></Style>
    <Style TargetType="TextBox"><Setter Property="Padding" Value="8,7"/><Setter Property="BorderBrush" Value="#8FA09B"/><Setter Property="FontFamily" Value="Consolas, Microsoft JhengHei UI"/><Setter Property="VerticalContentAlignment" Value="Center"/></Style>
    <Style TargetType="ComboBoxItem"><Setter Property="Template"><Setter.Value><ControlTemplate TargetType="ComboBoxItem">
      <Border x:Name="b" Padding="14,10" Background="Transparent" BorderBrush="#E1E7E5" BorderThickness="0,0,0,1"><ContentPresenter/></Border>
      <ControlTemplate.Triggers><Trigger Property="IsHighlighted" Value="True"><Setter TargetName="b" Property="Background" Value="#E1F2EA"/></Trigger></ControlTemplate.Triggers></ControlTemplate></Setter.Value></Setter></Style>
    <Style TargetType="ComboBox">
      <Setter Property="Background" Value="#FFFFFF"/><Setter Property="BorderBrush" Value="#8FA09B"/><Setter Property="Cursor" Value="Hand"/><Setter Property="ScrollViewer.HorizontalScrollBarVisibility" Value="Disabled"/>
      <Setter Property="ItemTemplate"><Setter.Value><DataTemplate><StackPanel>
        <TextBlock Text="{Binding label}" TextTrimming="CharacterEllipsis"/>
        <TextBlock Text="{Binding help}" TextWrapping="Wrap" Foreground="#54625E" FontSize="12.5" Margin="0,3,0,0"><TextBlock.Style><Style TargetType="TextBlock"><Style.Triggers>
          <DataTrigger Binding="{Binding RelativeSource={RelativeSource AncestorType=ComboBoxItem}}" Value="{x:Null}"><Setter Property="Visibility" Value="Collapsed"/></DataTrigger></Style.Triggers></Style></TextBlock.Style></TextBlock>
      </StackPanel></DataTemplate></Setter.Value></Setter>
      <Setter Property="Template"><Setter.Value><ControlTemplate TargetType="ComboBox"><Grid>
        <ToggleButton IsChecked="{Binding IsDropDownOpen, Mode=TwoWay, RelativeSource={RelativeSource TemplatedParent}}" Focusable="False" ClickMode="Press"><ToggleButton.Template><ControlTemplate TargetType="ToggleButton"><Border Background="Transparent"/></ControlTemplate></ToggleButton.Template></ToggleButton>
        <Border x:Name="b" IsHitTestVisible="False" Background="{TemplateBinding Background}" BorderBrush="{TemplateBinding BorderBrush}" BorderThickness="1" CornerRadius="4" Padding="12,8">
          <DockPanel><TextBlock DockPanel.Dock="Right" Text="&#x25BC;" FontSize="9" Foreground="#54625E" VerticalAlignment="Center" Margin="8,0,0,0"/>
            <Grid><TextBlock x:Name="hint" Text="{DynamicResource hint}" Visibility="Collapsed"/><ContentPresenter Content="{TemplateBinding SelectionBoxItem}" ContentTemplate="{TemplateBinding SelectionBoxItemTemplate}"/></Grid></DockPanel></Border>
        <Popup x:Name="PART_Popup" IsOpen="{TemplateBinding IsDropDownOpen}" Placement="Bottom" AllowsTransparency="True" Focusable="False" VerticalOffset="3">
          <Border Background="#FFFFFF" BorderBrush="#8FA09B" BorderThickness="1" CornerRadius="4" Width="{Binding ActualWidth, RelativeSource={RelativeSource TemplatedParent}}" MaxHeight="460" ClipToBounds="True"><ScrollViewer VerticalScrollBarVisibility="Auto"><ItemsPresenter/></ScrollViewer></Border></Popup></Grid>
        <ControlTemplate.Triggers>
          <Trigger Property="SelectedIndex" Value="-1"><Setter TargetName="b" Property="Background" Value="#FFF6E3"/><Setter TargetName="b" Property="BorderBrush" Value="#B7791F"/><Setter TargetName="hint" Property="Visibility" Value="Visible"/></Trigger>
          <Trigger Property="IsKeyboardFocused" Value="True"><Setter TargetName="b" Property="BorderThickness" Value="2"/></Trigger>
        </ControlTemplate.Triggers></ControlTemplate></Setter.Value></Setter>
    </Style>
  </Window.Resources>
  <DockPanel>
    <Border DockPanel.Dock="Bottom" Background="#F5F8F7" BorderBrush="#DCE3E1" BorderThickness="0,1,0,0" Padding="28,16"><DockPanel>
      <StackPanel x:Name="buttons" DockPanel.Dock="Right" Orientation="Horizontal" VerticalAlignment="Center"/><StackPanel x:Name="foot" VerticalAlignment="Center"/></DockPanel></Border>
    <ScrollViewer x:Name="scroll" VerticalScrollBarVisibility="Auto" HorizontalScrollBarVisibility="Disabled"><StackPanel x:Name="page" Margin="28,24,28,24"/></ScrollViewer>
  </DockPanel>
</Window>
'@
$icon = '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'      # gui/brand/icon.png

function Start-Window {
    Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase, System.Windows.Forms, System.Drawing
    $win = [Windows.Markup.XamlReader]::Parse($xaml)
    $img = New-Object Windows.Media.Imaging.BitmapImage
    $img.BeginInit(); $img.StreamSource = New-Object IO.MemoryStream (, [Convert]::FromBase64String($icon)); $img.EndInit()
    $win.Icon = $img
    $area = [Windows.SystemParameters]::WorkArea
    $win.Height = [Math]::Min(960, $area.Height - 20); $win.Width = [Math]::Min(960, $area.Width - 20)
    $pPage, $pFoot, $pButtons, $scroll = 'page', 'foot', 'buttons', 'scroll' | ForEach-Object { $win.FindName($_) }
    $ink, $dim, $good, $warn, $bad = '#14201D', '#54625E', '#0A6B47', '#8A5300', '#A32018'
    $s = @{ step = ''; survey = $null; latest = $null; picked = @{}; dir = $Dir; tools = ''; child = $null; plan = $null; log = New-Object System.Collections.ArrayList; lock = $false; read = $null; rows = @{}; done = $null; combos = @{}; own = $false; cards = @(); says = ''; acts = @{}; tick = 0; keep = Join-Path ([IO.Path]::GetTempPath()) ('iciici-forge-' + [Guid]::NewGuid().ToString('N').Substring(0, 8)) }

    function Set-Words { $win.Title = T 'iciici Forge 安裝程式'; $win.Resources['hint'] = T '請選一種' }
    Set-Words

    # 視窗的事件裡出錯，PowerShell 會整個當掉而且什麼都不說：每個事件都從這裡執行，出錯就說原因再關掉
    function Invoke-Safe([scriptblock]$Do, $From, $E) {
        try { [void](. $Do $From $E) } catch {
            $timer.Stop(); $s.force = $true
            Write-Host (T "安裝視窗出錯了：{0}`n{1}" $_.Exception.Message $_.ScriptStackTrace)
            if (-not $Drive) { [void][Windows.MessageBox]::Show((T "安裝視窗出錯了：{0}`n`n{1}" $_.Exception.Message $_.ScriptStackTrace), (T 'iciici Forge 安裝程式')) }
            $s.crash = $true; $win.Close()
        }
    }

    # ---- 畫面的零件 ----
    function Text([string]$Text, $Size = 14, $Color = $ink, $Margin = '0', [switch]$Mono) {
        $t = New-Object Windows.Controls.TextBlock -Property @{ Text = $Text; FontSize = $Size; Foreground = $Color; Margin = $Margin; TextWrapping = 'Wrap' }
        if ($Mono) { $t.FontFamily = 'Consolas, Microsoft JhengHei UI' }
        return $t
    }
    function Rule { return New-Object Windows.Controls.Border -Property @{ Height = 1; Background = '#DCE3E1'; Margin = '0,12,0,12' } }
    function Stack($Items, $Margin = '0') {
        $p = New-Object Windows.Controls.StackPanel -Property @{ Margin = $Margin }
        foreach ($x in $Items) { if ($x) { [void]$p.Children.Add($x) } }
        return $p
    }
    function Box($Items, $Color = '#F2F6F5', $Margin = '0,6,0,0', $Edge = $Color) {
        return New-Object Windows.Controls.Border -Property @{ Background = $Color; BorderBrush = $Edge; BorderThickness = 1; CornerRadius = 4; Padding = '14,11'; Margin = $Margin; Child = (Stack $Items) }
    }
    function Row($Widths, $Cells, $Margin = '0') {
        # 一列好幾欄；Widths 例如 2*、3*、120
        $g = New-Object Windows.Controls.Grid -Property @{ Margin = $Margin }
        $conv = New-Object Windows.GridLengthConverter
        for ($i = 0; $i -lt $Cells.Count; $i++) {
            $g.ColumnDefinitions.Add((New-Object Windows.Controls.ColumnDefinition -Property @{ Width = $conv.ConvertFromString($Widths[$i]) }))
            if ($Cells[$i]) {
                [Windows.Controls.Grid]::SetColumn($Cells[$i], $i)
                if ($i -lt $Cells.Count - 1 -and $Cells[$i].Margin.Right -eq 0) { $m = $Cells[$i].Margin; $m.Right = 18; $Cells[$i].Margin = $m }
                [void]$g.Children.Add($Cells[$i])
            }
        }
        return $g
    }
    function Add-Button([string]$Label, [scriptblock]$Do, [string]$Style = '', [switch]$Off) {
        $b = New-Object Windows.Controls.Button -Property @{ Content = $Label; IsEnabled = -not $Off }
        if ($Style) { $b.Style = $win.FindResource($Style) }
        $b.Uid = [Guid]::NewGuid().ToString(); $s.acts[$b.Uid] = $Do
        $b.Add_Click({ param($from, $e) Invoke-Safe $s.acts[$from.Uid] $from $e })
        return $b
    }
    function Show-Page([string]$Step, [string]$Title, [string]$Sub, $Items, $Buttons, $Foot = @()) {
        $s.step = $Step; $s.title = $Title
        $pPage.Children.Clear(); $pButtons.Children.Clear(); $pFoot.Children.Clear()
        $head = Text $Title 23 $ink '0,0,0,8'
        if ($Step -in 'wait', 'start') { $head = Row '*', 'Auto', '150' @($head, (Text 'Language' 13 $dim '0,8,0,0'), (Get-Tongue)) }
        [void]$pPage.Children.Add($head)
        if ($Sub) { [void]$pPage.Children.Add((Text $Sub 14 $dim '0,0,0,4')) }
        foreach ($x in $Items) { if ($x) { [void]$pPage.Children.Add($x) } }
        foreach ($x in $Buttons) { if ($x) { [void]$pButtons.Children.Add($x) } }
        foreach ($x in $Foot) { if ($x) { [void]$pFoot.Children.Add($x) } }
        $scroll.ScrollToTop()
    }

    function Get-Tongue {
        # 右上角選語言。每一頁都重新畫一次，畫面上的字才會全部換掉
        $box = New-Object Windows.Controls.ComboBox -Property @{ ItemsSource = [string[]]@($langs.Values); ItemTemplate = $null; VerticalAlignment = 'Top'; SelectedItem = [string]$langs[$Lang] }
        [Windows.Automation.AutomationProperties]::SetName($box, 'Language')
        $box.Add_SelectionChanged({ param($from, $e) Invoke-Safe { param($from) if ($from.SelectedIndex -ge 0) { Switch-Lang @($langs.Keys)[$from.SelectedIndex] } } $from $e })
        $s.tongue = $box
        return $box
    }
    function Switch-Lang([string]$Code) {
        if ($Code -eq $Lang) { return }
        $script:chose = $true
        Set-Lang $Code; Set-Words
        if ($s.step -eq 'wait') { Show-Waiting } else { Use-Survey }
    }

    # ---- 另外開一個程式做事，視窗才不會停住 ----
    function Start-Child([string]$Arguments) {
        $si = New-Object Diagnostics.ProcessStartInfo "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe", "-NoProfile -ExecutionPolicy Bypass -STA -File `"$script:self`" $Arguments"
        $si.UseShellExecute = $false; $si.RedirectStandardOutput = $true; $si.RedirectStandardInput = $true; $si.CreateNoWindow = $true; $si.StandardOutputEncoding = $utf8
        $si.EnvironmentVariables['FORGE_WINDOW'] = '1'
        $s.child = [Diagnostics.Process]::Start($si)
        $s.child.StandardInput.Close()
        $s.read = $s.child.StandardOutput.ReadLineAsync()
    }
    function Stop-Child {
        # 連它開的程式一起關掉。taskkill /T 是先列名單再關，列好之後才開起來的會漏掉，繼續把檔案寫回剛清掉的資料夾；所以自己找，找到沒有新的、也沒有活著的為止
        $ErrorActionPreference = 'Continue'     # 裡面的小程式剛好自己結束時會印出錯誤，不能讓視窗跟著當掉
        if ($s.child -and -not $s.child.HasExited) {
            $seen = [ordered]@{ "$($s.child.Id)" = @{ p = $s.child; at = $s.child.StartTime; gone = $false } }
            for ($n = 0; $n -lt 60; $n++) {
                try { $all = @(Get-CimInstance Win32_Process -Property ProcessId, ParentProcessId, CreationDate, Name -ErrorAction Stop) }
                catch { & "$env:SystemRoot\System32\taskkill.exe" /T /F /PID $s.child.Id 2>$null | Out-Null; [void]$s.child.WaitForExit(10000); break }
                do {
                    # 編號會重複使用：比上一層還早開的，是別人的程式，不能關。conhost（Windows 給文字程式用的背景視窗）不用關，會自己結束；先關它的話，正在啟動的程式會跳出 0xc0000142 的錯誤視窗
                    $new = @($all | Where-Object { $up = $seen["$($_.ParentProcessId)"]; $up -and -not $seen["$($_.ProcessId)"] -and $_.CreationDate -ge $up.at -and $_.Name -ne 'conhost.exe' })
                    foreach ($x in $new) {
                        $one = $null; try { $one = [Diagnostics.Process]::GetProcessById($x.ProcessId); [void]$one.Handle } catch { }      # 握著它，編號才不會給別的程式用
                        $seen["$($x.ProcessId)"] = @{ p = $one; at = $x.CreationDate; gone = -not $one }
                    }
                } while ($new)
                $live = @($seen.Values | Where-Object { -not $_.gone })
                if (-not $live) { break }
                foreach ($x in $live) { try { $x.p.Kill() } catch { } }      # 從最上層開始關，上層才不會又開新的
                foreach ($x in $live) { $x.gone = [bool]$x.p.WaitForExit(5000) }
            }
        }
        $s.child = $null
    }

    # ---- 第 0 頁：檢查中 ----
    function Show-Waiting {
        $bar = New-Object Windows.Controls.ProgressBar -Property @{ IsIndeterminate = $true; Height = 6; Margin = '0,16,0,0'; Foreground = '#0A7A50'; Background = '#E4E9E7'; BorderThickness = 0 }
        Show-Page 'wait' (T '正在看你的電腦有什麼') (T '大約要半分鐘。只是檢查，還沒有下載軟體，也沒有改動任何東西。') @($bar) @((Add-Button (T '取消') { $win.Close() }))
    }
    function Show-Wait {
        Show-Waiting
        New-Item -ItemType Directory -Force -Path $s.keep | Out-Null
        $s.out = Join-Path $s.keep 'survey.json'
        Remove-Item -LiteralPath $s.out -Force -ErrorAction SilentlyContinue
        Start-Child ("-Check -Out `"$($s.out)`"" + $(if ($Zip) { " -Zip `"$Zip`"" }))
    }
    function Read-Survey {
        $d = Read-Json $s.out
        if (-not $d -or $d.error) {
            $why = if ($d) { $d.error } else { (T '檢查到一半停掉了') }
            return Show-Page 'error' (T '現在沒辦法繼續') (T '你的電腦沒有任何改變。') @((Box @((Text $why 14 $bad)) '#FDECEA' '0,14,0,0'), (Text (T '如果是網路的問題，確認網路正常後再試一次。') 14 $dim '0,12,0,0')) @((Add-Button (T '關閉') { $win.Close() }), (Add-Button (T '再試一次') { Show-Wait } 'Go'))
        }
        $s.checked = $d; $s.latest = $d.latest
        if (-not $s.tools) { $s.tools = $d.tools }
        Use-Survey
    }
    function Use-Survey {
        $d = $s.checked.all.$Lang; $s.survey = $d
        $was = $s.picked; $s.picked = @{}
        foreach ($x in $d.soft) {
            if ($x.default -ge 0) { $s.picked[$x.id] = $x.options[$x.default] }
            $o = $was[$x.id]                       # 沒裝完再試一次：剛才自己選的還在
            if ($s.own -and $o) { $same = @($x.options | Where-Object { $_.how -eq $o.how -and $_.path -eq $o.path })[0]; if ($same) { $s.picked[$x.id] = $same } }
        }
        if ($s.own) { Show-Choose } else { Show-Start }
    }
    function Set-Plan {
        $s.dir = Format-Path $s.dir; $s.tools = Format-Path $s.tools
        $s.plan = New-Plan $s.dir $s.tools $s.latest (Get-ChoiceTable $s.picked)
        $s.plan.tmp = $s.keep; $s.plan.result = Join-Path $s.keep 'result.json'; $s.plan.picked = $s.picked
    }
    function Get-Place([string]$Key, [string]$Title, [string]$Now) {
        # 換位置：選了不能直接用的資料夾（有別的東西、磁碟機的最上層），就在裡面另外開一個
        $d = Get-Folder $Title $Now
        if (-not $d) { return }
        if ($Key -eq 'dir' -and (Test-Target $d)) { return Join-Path $d 'iciici-forge' }
        if ($Key -eq 'tools' -and $d.Length -le 3) { return Join-Path $d 'forge-tools' }
        return $d
    }

    # ---- 第 1 頁：只選一個，幫我裝好或我要自己選 ----
    function Show-Start {
        $s.own = $false; $s.places = @{}; $easy = Get-Easy $s.survey
        $keep = $s.picked; $s.picked = $easy; Set-Plan; $mb = Get-Download $s.plan $s.survey $s.latest; $lack = Get-Lack $s.plan $s.survey; $s.picked = $keep
        $new = @($s.survey.fixed | Where-Object { -not $_.have })
        $get = @($s.survey.soft | Where-Object { $easy[$_.id].how -in 'portable', 'full' })
        $have = @($s.survey.soft | Where-Object { $_.state -eq 'ok' })
        $disk = 160 + ($new | Measure-Object disk -Sum).Sum + (@($get | ForEach-Object { $easy[$_.id] }) | Measure-Object disk -Sum).Sum
        $names = @('iciici Forge') + @($get | ForEach-Object { if ($_.id -eq 'git') { $_.name } else { "$($_.name) $($_.version)" } })
        $list = "$($names -join (T '、'))$(if ($new) { (T '，還有它自己要用的 {0}' $(Join-Names $new)) })"
        $size = (T '{0}裝好後約佔 {1}' $(if ($mb) { (T '共約 {0} MB，' $mb) }) $(if ($disk -lt 1000) { "$disk MB" } else { "$([Math]::Round($disk / 1024, 1)) GB" }))
        $k = if ($Lang -eq 'zh-Hant') { '125' } else { '165' }; $w = $k, '*'                # 別的語言比較長
        $rows = @((Row $w @((Text (T '會下載') 13.5 $dim), (Stack @((Text $list 14.5), (Text $size 13 $dim '0,3,0,0')))) '0,12,0,0'))
        foreach ($x in $get) { if ($x.state -eq 'old') { $rows += Row $w @((Text ''), (Text (T '{0}：{1}。會另外下載一份，你原本的不會動。' $x.name $x.title) 13 $warn)) '0,4,0,0' } }
        if ($have) { $rows += Row $w @((Text (T '不用下載') 13.5 $dim), (Text (T '{0}，你已經有了' $(Join-Names $have)) 14.5)) '0,10,0,0' }
        $places = @(@{ key = 'dir'; name = (T 'iciici Forge 裝在'); tip = (T 'iciici Forge 要裝在哪個資料夾'); why = (Test-Target $s.dir) })
        if ($new -or $get) { $places += @{ key = 'tools'; name = (T '下載的軟體放在'); tip = (T '下載的軟體要放在哪個資料夾'); why = (Test-Tools $s.tools $s.dir) } }
        $bads = @($places | Where-Object { $_.why })
        foreach ($p in $places) {
            $b = Add-Button (T '換位置{0}' $([char]0x2026)) { param($from) $k = $from.Tag; $d = Get-Place $k[0] $k[1] $s[$k[0]]; if ($d) { $s[$k[0]] = $d; Show-Start } } 'Link'
            $b.Tag = @($p.key, $p.tip); $b.VerticalAlignment = 'Top'; $s.places[$p.key] = $b
            [Windows.Automation.AutomationProperties]::SetName($b, (T '{0}：換位置' $p.name))
            $rows += Row $k, '*', 'Auto' @((Text $p.name 13.5 $dim), (Stack @((Text $s[$p.key] 14 -Mono), $(if ($p.key -eq 'dir' -and -not $here) { Text (T '跟 install.bat 放在哪裡沒有關係') 12.5 $dim '0,2,0,0' }), $(if ($p.why) { Text $p.why 13 $bad '0,3,0,0' }))), $b) '0,10,0,0'
        }
        $was = Read-Json (Join-Path $s.dir 'release.json')
        if ($was -and $was.version) { $rows += Row $w @((Text ''), (Text (T '這裡已經有 iciici Forge v{0}，會換成 v{1}。你的遊戲和模型不會動。' $was.version $s.survey.version) 13 $dim)) '0,4,0,0' }
        if ($lack) { $rows += Text (T "{0}`n清出空間，或換到別的位置。" $lack) 13.5 $bad '0,10,0,0' }
        $go = Add-Button (T '幫我裝好，現在開始') { $s.picked = Get-Easy $s.survey; Set-Plan; Show-Work } 'Go' -Off:([bool]($lack -or $bads))
        $mine = Add-Button (T '我要自己選') { $s.own = $true; Show-Choose } 'Line'
        $go.HorizontalAlignment = 'Left'; $go.Margin = '0,16,0,0'; $mine.VerticalAlignment = 'Center'
        $s.places.go = $go; $s.cards = @($go, $mine)
        $items = @((Box (@((Text (T '幫我裝好（建議）') 18), (Text (T '已經有的軟體就用你原本的，缺的幫你下載。下載的只給 iciici Forge 用，不裝進 Windows。桌面會多一個捷徑。') 13.5 $dim '0,4,0,0')) + $rows + @($go)) '#FFFFFF' '0,14,0,0' '#0A7A50'),
            (Box @((Row '*', 'Auto' @((Stack @((Text (T '我要自己選') 16), (Text (T '自己決定每個軟體怎麼裝、放在哪裡，或先不裝。') 13.5 $dim '0,4,0,0'))), $mine))) '#FFFFFF' '0,12,0,0' '#C3CDCA'))
        foreach ($x in $s.survey.soft) { if ($x.site -and $x.state -ne 'ok') { $items += Text (T '另外還需要 {0}：幫你做事的 AI，要有付費的 Claude 帳號。它要你自己安裝，這裡裝完會告訴你怎麼做。' $x.name) 13.5 $dim '2,16,0,0' } }
        $s.says = "$list | $size | $(Join-Names $have)"
        Show-Page 'start' (T '安裝 iciici Forge') (T '已經看過你的電腦，還沒有下載或改動任何東西。下面選一個就好。') $items @((Add-Button (T '取消') { $win.Close() }))
    }

    # ---- 我要自己選：看結果、選裝法 ----
    function Update-Choose {
        $miss = @($s.survey.soft | Where-Object { -not $s.picked[$_.id] -and -not $_.site } | ForEach-Object { $_.name })
        $whyDir = Test-Target (Format-Path $s.dir); $whyTools = Test-Tools (Format-Path $s.tools) (Format-Path $s.dir)
        $s.dirWhy.Text = $whyDir; $s.dirWhy.Visibility = if ($whyDir) { 'Visible' } else { 'Collapsed' }
        $s.toolsWhy.Text = $whyTools; $s.toolsWhy.Visibility = if ($whyTools) { 'Visible' } else { 'Collapsed' }
        $s.next.IsEnabled = -not $miss -and -not $whyDir -and -not $whyTools
        $s.all.Visibility = if ($miss) { 'Visible' } else { 'Collapsed' }
        $s.left.Text = if ($miss) { (T '還有 {0} 沒選。不想煩惱就按上面這個，只是先幫你選好，下一頁確認後才會下載' $($miss -join (T '、'))) } elseif ($whyDir -or $whyTools) { (T '紅字那一欄要改一下') } else { (T '都選好了，按「下一步」再確認一次') }
    }
    function Select-Option($Id, $Option) {
        # 自己指定位置：先請使用者選檔案，檢查過能用才算選好
        $soft = @($s.survey.soft | Where-Object { $_.id -eq $Id })[0]
        if ($Option.how -ne 'pick') { $s.picked[$Id] = $Option; return Show-Note $Id }
        $box = $s.combos[$Id]
        $dlg = New-Object Microsoft.Win32.OpenFileDialog -Property @{ Title = (T '選出你的 {0}' $soft.name); Filter = (T '{0}|{1}*.exe;{2}*.cmd|所有程式|*.exe;*.cmd' $soft.name $Id $Id) }
        $path = if ($dlg.ShowDialog($win)) { $dlg.FileName }
        $was = $s.picked[$Id]
        if ($path) {
            [Windows.Input.Mouse]::OverrideCursor = 'Wait'
            $r = Get-Verdict (Get-Wanted $s.latest.info | Where-Object { $_.id -eq $Id }) (Get-VersionText $path)
            [Windows.Input.Mouse]::OverrideCursor = $null
            if ($r.ok) {
                $was = [pscustomobject]@{ how = 'own'; path = $path; mb = 0; disk = 0; label = (T '用你指定的 {0}' $r.version); help = (T '不用下載。在 {0}' $(Get-Home $path)) }
                $soft.options = @($was) + @($soft.options)
                $box.ItemsSource = $soft.options
            } else { [void][Windows.MessageBox]::Show($win, (T "這個不能用：{0}`n`n{1}" $r.why $path), (T '選出你的 {0}' $soft.name), 'OK', 'Warning') }
        }
        $s.picked.Remove($Id)
        $s.quiet = $true; $box.SelectedItem = $was; $s.quiet = $false
        if ($was) { $s.picked[$Id] = $was }
        Show-Note $Id
    }
    function Show-Note($Id) {
        # 選單下面的小字：選了什麼會怎樣
        $soft = @($s.survey.soft | Where-Object { $_.id -eq $Id })[0]; $o = $s.picked[$Id]
        $s.notes[$Id].Text = if (-not $o) { '' } elseif ($o.how -eq 'full') { (T '會打開 {0} 的安裝程式，由你自己按' $soft.name) } elseif ($o.how -eq 'skip') { $o.help } elseif ($o.how -in 'portable', 'full') { $soft.only } else { '' }
        $s.notes[$Id].Visibility = if ($s.notes[$Id].Text) { 'Visible' } else { 'Collapsed' }
        Update-Choose
    }
    function Get-Folder([string]$Title, [string]$Now) {
        $dlg = New-Object System.Windows.Forms.FolderBrowserDialog -Property @{ Description = $Title }
        if ($Now -and (Test-Path -LiteralPath $Now)) { $dlg.SelectedPath = $Now }
        if ($dlg.ShowDialog() -eq 'OK') { return $dlg.SelectedPath }
    }
    function Add-Site($Soft) {
        # 要使用者自己裝的軟體：用瀏覽器打開官方的安裝說明
        $b = Add-Button (T '看官方的安裝說明') { param($from) Start-Process $from.Tag } 'Line'
        $b.Tag = $Soft.site; $b.HorizontalAlignment = 'Left'; $b.Margin = '0,8,0,0'
        return $b
    }
    function Show-Choose {
        $s.combos = @{}; $s.notes = @{}; $s.more = @{}; $s.places = @{}
        $items = @()
        # 位置放在最上面，不用往下捲就看得到會裝在哪、可以換
        $was = Read-Json (Join-Path (Format-Path $s.dir) 'release.json')
        $rows = @(
            @{ name = (T 'iciici Forge 會裝在'); key = 'dir'; why = 'dirWhy'; tip = (T 'iciici Forge 要裝在哪個資料夾') },
            @{ name = (T '免安裝版的軟體會放在'); key = 'tools'; why = 'toolsWhy'; tip = (T '免安裝版的軟體要放在哪個資料夾') })
        foreach ($r in $rows) {
            $in = New-Object Windows.Controls.TextBox -Property @{ Text = $s[$r.key]; Tag = $r.key }
            [Windows.Automation.AutomationProperties]::SetName($in, $r.name)
            $in.Add_TextChanged({ param($from, $e) Invoke-Safe { param($from) $s[$from.Tag] = $from.Text; Update-Choose } $from $e })
            $b = Add-Button (T '換位置{0}' $([char]0x2026)) { param($from) $in = $from.Tag[0]; $d = Get-Place $in.Tag $from.Tag[1] $in.Text; if ($d) { $in.Text = $d } }
            $b.Tag = @($in, $r.tip)
            $s[$r.why] = Text '' 12.5 $bad '0,4,0,0'; $s.places[$r.key] = $b
            $name = Text $r.name 14; $name.VerticalAlignment = 'Top'; $name.Margin = '0,8,0,0'
            $items += Row '175', '*', 'Auto' @($name, (Stack @($in, $s[$r.why])), $b) '0,8,0,0'
        }
        $items += Text (T 'install.bat 放在哪裡都沒關係，不影響這兩個位置。不想換就不用動。') 12.5 $dim '175,6,0,0'
        if ($was -and $was.version) { $items += Text (T '這裡已經有 iciici Forge v{0}，會換成 v{1}。你的遊戲和模型不會動。' $was.version $s.survey.version) 13 $dim '175,8,0,0' }
        $items += Rule
        $need = @($s.survey.soft | Where-Object { $_.state -ne 'ok' -and -not $_.site })
        if ($need) {
            $items += Text (T '缺的軟體有兩種裝法，都是官方版本') 17 $ink '0,4,0,8'
            $full = Box @((Text (T '完整安裝') 15.5), (Text (T '跟一般軟體一樣裝進 Windows，開始功能表找得到。') 13.5 $ink '0,4,0,0'), (Text (T '適合：你自己平常也想打開來用') 13.5 $good '0,4,0,0'), (Text (T '要移除：Windows 的「設定 > 應用程式」') 12.5 $dim '0,4,0,0')) '#FFFFFF' '0' '#C3CDCA'
            $port = Box @((Text (T '免安裝版') 15.5), (Text (T '同一個官方軟體，解壓縮到一個資料夾就能用，不裝進 Windows，開始功能表也找不到。') 13.5 $ink '0,4,0,0'), (Text (T '適合：只要 iciici Forge 能用就好') 13.5 $good '0,4,0,0'), (Text (T '要移除：刪掉那個資料夾') 12.5 $dim '0,4,0,0')) '#FFFFFF' '0' '#C3CDCA'
            $items += Row '*', '*' @($full, $port) '0,0,0,4'
            $items += Rule
        }
        foreach ($x in $s.survey.soft) {
            $id = $x.id
            $color = @{ ok = $good; old = $warn; none = $ink }[$x.state]
            $left = Stack @((Text $x.name 16), (Text $x.about 12.5 $dim '0,3,0,0'))
            $mid = Stack (@((Text $x.title 14.5 $color)) + @($x.lines | ForEach-Object { Text $_ 12.5 $dim '0,3,0,0' }) + @(if ($x.site -and $x.state -ne 'ok') { Add-Site $x }))
            if ($x.site) { $items += Row '10*', '31*' @($left, $mid); $items += Rule; continue }          # Claude Code 只說有沒有，沒有東西要選
            $box = New-Object Windows.Controls.ComboBox -Property @{ ItemsSource = @($x.options); Tag = $id; SelectedItem = $s.picked[$id] }
            [Windows.Automation.AutomationProperties]::SetName($box, (T '{0} 要怎麼裝' $x.name))
            $s.combos[$id] = $box; $s.notes[$id] = Text '' 12.5 $dim '0,4,0,0'
            $box.Add_SelectionChanged({ param($from, $e) Invoke-Safe { param($from) if (-not $s.quiet -and $from.SelectedItem) { Select-Option $from.Tag $from.SelectedItem } } $from $e })
            $side = @($box, $s.notes[$id])
            if ($x.state -eq 'ok' -and $s.picked[$id] -eq $x.options[0]) {                                   # 已經有的不用選。想換的人按了才出現選單
                $box.Visibility = 'Collapsed'
                $b = Add-Button (T '想換別的{0}' $([char]0x2026)) { param($from) $from.Visibility = 'Collapsed'; $s.combos[$from.Tag].Visibility = 'Visible'; $s.combos[$from.Tag].IsDropDownOpen = $true } 'Link'
                $b.Tag = $id; $b.HorizontalAlignment = 'Right'; $s.more[$id] = $b
                [Windows.Automation.AutomationProperties]::SetName($b, (T '{0} 想換別的' $x.name))
                $side = @($b) + $side
            }
            $items += Row '10*', '16*', '15*' @($left, $mid, (Stack $side))
            $items += Rule
        }
        $new = @($s.survey.fixed | Where-Object { -not $_.have })
        if ($new) {
            $items += Box @((Text $(if ($new.Count -eq 1) { (T '另外會放一個小東西（約 {0} MB，只給 iciici Forge 用，不裝進 Windows）' $new[0].mb) } else { (T '另外會放兩個小東西（共約 {0} MB，只給 iciici Forge 用，不裝進 Windows）' $(($new | Measure-Object mb -Sum).Sum)) }) 13.5),
                $(if ($new.id -contains 'python') { Text (T 'Python：讓 iciici Forge 能執行。你原本有 Python 也不受影響。') 13 $dim '0,4,0,0' }), $(if ($new.id -contains 'gut') { Text (T 'GUT：自動檢查遊戲有沒有壞掉。') 13 $dim '0,4,0,0' }))
        }
        $s.next = Add-Button (T '下一步') { Show-Confirm } 'Go'
        $s.all = Add-Button (T '剩下的都用免安裝版') {
            foreach ($x in $s.survey.soft) { if (-not $s.picked[$x.id] -and -not $x.site) { $o = @(foreach ($how in 'portable', 'full') { $x.options | Where-Object { $_.how -eq $how } })[0]; $s.combos[$x.id].SelectedItem = $o } }
        } 'Line'
        $s.all.HorizontalAlignment = 'Left'
        $s.left = Text '' 12.5 $dim '0,6,0,0'
        $sub = if ($need) { (T '缺的請在右邊選一種裝法，全部選好就能按「下一步」。下一頁會再列一次，確認了才開始下載。') } else { (T '需要的軟體你都有了，直接按「下一步」就好。想換別的才要改。') }
        Show-Page 'choose' (T '自己選每個軟體怎麼裝') $sub $items @((Add-Button (T '上一步') { Show-Start }), (Add-Button (T '取消') { $win.Close() }), $s.next) @($s.all, $s.left)
        foreach ($x in $s.survey.soft) { if (-not $x.site) { Show-Note $x.id } }
    }

    # ---- 第 2 頁：確認 ----
    function Head($Widths, $Names) { return Row $Widths @($Names | ForEach-Object { Text $_ 13 $dim }) '0,14,0,0' }
    function Join-Names($List) { return ($List | ForEach-Object { $_.name }) -join (T '、') }
    function Show-Confirm {
        Set-Plan
        $w = '16*', '24*', '27*', '26*'
        $items = @((Head $w (T '軟體'), (T '要做什麼'), (T '放在哪裡'), (T '會改到 Windows 嗎')), (Rule))
        $line = { param($name, $sub, $do, $more, $where, $yes, $effect)
            Row $w @((Stack @((Text $name 14.5), $(if ($sub) { Text $sub 12.5 $dim '0,3,0,0' }))), (Stack @((Text $do 14.5), $(if ($more) { Text $more 12.5 $dim '0,3,0,0' }))), (Text $where 13),
                (Stack @((Text $(if ($yes) { (T '會') } else { (T '不會') }) 14.5 $(if ($yes) { $warn } else { $good })), $(if ($effect) { Text $effect 12.5 $dim '0,3,0,0' })))) }
        $was = Read-Json (Join-Path $s.dir 'release.json')
        $items += Row $w @((Text 'iciici Forge' 14.5), (Text "$(if ($was) { (T '換成') } else { (T '安裝') }) $($s.survey.version)" 14.5), (Text $s.dir 13 -Mono), (Text (T '桌面多一個捷徑') 14.5)); $items += Rule
        $same = @{ own = @(); mine = @(); skip = @() }
        foreach ($x in $s.survey.soft) {
            $o = $s.picked[$x.id]; $name = "$($x.name) $($x.version)".Trim()
            if ($x.site -and $x.state -eq 'ok') { $same.own += $x; continue }
            if ($x.site) { $items += & $line $name $x.what (T '你之後自己安裝') (T '這裡不會下載或安裝它') '' $false ''; $items += Rule; continue }
            if ($o.how -in 'own', 'skip') { $same[$(if ($o.mine) { 'mine' } else { $o.how })] += $x; continue }
            if ($o.how -eq 'full') { $items += & $line $name $x.what (T '完整安裝') (T '下載 {0} MB，接著打開 {1} 的安裝程式，由你自己按' $o.mb $x.name) (T '在它的安裝程式裡選') $true $x.change }
            else { $items += & $line $name $x.what (T '免安裝版') (T '下載 {0} MB，解壓縮就好' $o.mb) (T '免安裝版的資料夾') $false '' }
            $items += Rule
        }
        if ($same.own) { $items += & $line (Join-Names $same.own) '' (T '用你原本的') '' (T '不變') $false ''; $items += Rule }
        if ($same.mine) { $items += & $line (Join-Names $same.mine) '' (T '用之前下載好的') '' (T '不變') $false ''; $items += Rule }
        if ($same.skip) { $items += & $line (Join-Names $same.skip) '' (T '先不裝') '' '' $false (T '之後可以在 iciici Forge 裡補裝'); $items += Rule }
        $new = @($s.survey.fixed | Where-Object { -not $_.have })
        if ($new) { $items += & $line (Join-Names $new) (T 'iciici Forge 自己要用的') (T '下載 {0} MB，解壓縮就好' $(($new | Measure-Object mb -Sum).Sum)) '' (T '免安裝版的資料夾') $false ''; $items += Rule }
        $items += Text (T '免安裝版的資料夾：{0}' $s.tools) 12.5 $dim
        $items += Box @((Text (T '你不用另外設定任何東西。iciici Forge 會自己記住每個軟體在哪裡。') 13.5)) '#F2F6F5' '0,14,0,0'
        $lack = Get-Lack $s.plan $s.survey
        if ($lack) { $items += Box @((Text $lack 14 $bad), (Text (T '清出空間，或按「上一步」換到別的位置。') 13)) '#FDECEA' '0,10,0,0' }
        $go = Add-Button (T '開始') { Show-Work } 'Go' -Off:([bool]$lack)
        Show-Page 'confirm' (T '確認後才會開始下載') (T '共下載約 {0} MB。按「開始」之前，你的電腦還沒有任何改變。' $(Get-Download $s.plan $s.survey $s.latest)) $items @((Add-Button (T '上一步') { Show-Choose }), (Add-Button (T '取消') { $win.Close() }), $go)
    }

    # ---- 第 3 頁：安裝中 ----
    function Set-State($Id, $State) {
        $t = $s.rows[$Id]
        if ($t) { $t.Text = @{ wait = (T '還沒開始'); do = (T '進行中'); ok = (T '好了'); no = (T '沒有裝') }[$State]; $t.Foreground = @{ wait = $dim; do = $ink; ok = $good; no = $warn }[$State] }
    }
    function Show-Work {
        $s.rows = @{}; $s.log.Clear(); $s.lock = $false; $s.now = ''
        $items = @(Rule)
        $list = @(@{ id = 'forge'; name = "iciici Forge $($s.survey.version)" }) + @($s.survey.soft | Where-Object { $s.picked[$_.id].how -in 'full', 'portable' } | ForEach-Object { @{ id = $_.id; name = "$($_.name) $($_.version)".Trim() } })
        foreach ($x in $list) { $s.rows[$x.id] = Text '' 14.5; $items += Row '2*', '3*' @((Text $x.name 14.5), $s.rows[$x.id]); $items += Rule; Set-State $x.id 'wait' }
        Set-State 'forge' 'do'
        $s.bar = New-Object Windows.Controls.ProgressBar -Property @{ IsIndeterminate = $true; Height = 8; Margin = '0,10,0,8'; Foreground = '#0A7A50'; Background = '#E4E9E7'; BorderThickness = 0 }
        $s.msg = Text (T '準備中') 14 $ink
        $s.note = Text '' 13 $dim '0,6,0,0'
        $s.logBox = New-Object Windows.Controls.TextBox -Property @{ IsReadOnly = $true; Height = 150; FontSize = 12; VerticalScrollBarVisibility = 'Auto'; TextWrapping = 'Wrap'; VerticalContentAlignment = 'Top' }
        $more = New-Object Windows.Controls.Expander -Property @{ Header = (T '詳細過程'); Margin = '0,16,0,0'; Content = $s.logBox; Foreground = $dim }
        $s.cancel = Add-Button (T '取消') { $win.Close() }
        Show-Page 'work' (T '正在安裝') (T '下載的時間要看網路。可以把視窗縮小，去做別的事。') ($items + @($s.bar, $s.msg, $s.note, $more)) @($s.cancel)
        $planFile = Join-Path $s.keep 'work.json'
        $p = @{} + $s.plan; $p.Remove('picked')
        Remove-Item -LiteralPath $p.result -Force -ErrorAction SilentlyContinue
        $s.fresh = -not (Test-Path -LiteralPath $s.dir)
        Save-Json $planFile $p
        Start-Child "-Work `"$planFile`""
    }
    function Read-Line([string]$Line) {
        if ($s.step -ne 'work') { return }
        if ($Line -match '^@(\w+)\s*(\S*)$') {
            switch ($Matches[1]) {
                { $_ -in 'do', 'ok', 'no' } { Set-State $Matches[2] $Matches[1] }
                'lock' { $s.lock = $true; $s.cancel.IsEnabled = $false; $s.note.Text = (T '這一步做到一半不能取消，請等它做完。如果開著別的安裝程式，請在那邊按') }
                'unlock' { $s.lock = $false; $s.cancel.IsEnabled = $true; $s.note.Text = '' }
            }
            return
        }
        [void]$s.log.Add($Line); $s.logBox.AppendText("$Line`n"); $s.logBox.ScrollToEnd()
        if ($Line -match '^\s*(.+?)(?:：|: )(\d+)\D+(\d+) MB$') {
            $s.bar.IsIndeterminate = $false; $s.bar.Maximum = [int]$Matches[3]; $s.bar.Value = [Math]::Min([int]$Matches[2], [int]$Matches[3])
            $s.msg.Text = (T '下載 {0}：{1}／{2} MB' $Matches[1] $Matches[2] $Matches[3])
        } elseif ($Line.Trim()) {
            $s.bar.IsIndeterminate = $true
            $s.msg.Text = $Line.Trim()
        }
    }
    function Clear-Work {
        # 取消之後：做到一半的刪掉，已經裝好的留著。只刪這個安裝程式自己建的東西
        Get-ChildItem -LiteralPath $s.tools -Directory -Filter '.new-*' -Force -ErrorAction SilentlyContinue | ForEach-Object { Remove-Tree $_.FullName }
        if ($s.fresh -and (Test-Path -LiteralPath $s.dir) -and -not (Test-Path -LiteralPath (Join-Path $s.dir 'release.json')) -and -not @(Get-ChildItem -LiteralPath $s.dir -Force | Where-Object { $_.Name -ne '.update' })) { Remove-Tree $s.dir }
    }
    function Read-Result([int]$Code) {
        $r = Read-Json $s.plan.result
        if ($Code -ne 0 -or -not $r) {
            Clear-Work
            $tail = @($s.log | Where-Object { $_.Trim() } | Select-Object -Last 8) -join "`n"
            return Show-Page 'error' (T '沒有裝完') (T '已經下載好的軟體會留著，再試一次時不用重新下載。') @((Box @((Text $(if ($tail) { $tail } else { (T '安裝程式停掉了，沒有留下原因') }) 13.5 $bad)) '#FDECEA' '0,14,0,0')) @((Add-Button (T '關閉') { $win.Close() }), (Add-Button (T '再試一次') { Show-Wait } 'Go'))
        }
        $s.done = $r
        Show-Done
    }

    # ---- 第 4 頁：完成 ----
    function Show-Done {
        $r = $s.done; $w = '23*', '33*', '37*'
        $by = @{}; foreach ($x in $s.survey.soft) { $by[$x.id] = $x }
        $self = @($r.soft | Where-Object { $by[$_.id].site -and (-not $_.path -or $by[$_.id].state -eq 'old') })      # 要使用者自己裝的
        $miss = @($r.soft | Where-Object { (-not $_.ok -or $_.how -eq 'skip') -and $_ -notin $self })
        $lack = @($miss) + @($self)
        $items = @(Text (T '裝在 {0}，你做的遊戲也會放在裡面。{1}' $r.root $(if ($r.link) { (T '之後雙擊桌面的「iciici Forge」就能打開。') })) 13.5 $dim '0,4,0,0')
        if ($miss) {                             # 缺的合起來說一次。放在最上面，不用往下捲就看得到
            $items += Box (@((Text (T '現在不能：{0}' $r.able.no) 14 $ink), (Text (T '現在可以：{0}' $r.able.yes) 14 $ink '0,4,0,0')) +
                @($miss | Where-Object { -not $_.ok } | ForEach-Object { Text (T '{0} 沒有裝成：{1}' $($by[$_.id].name) $($_.why -replace ('^' + [regex]::Escape((T '沒有裝：'))), '')) 13 $bad '0,6,0,0' }) +
                @(Text (T '要補裝 {0}：按下面的「現在補裝」。之後想補，就打開 iciici Forge，按左下角「軟體」那一區的紅色名字。' $(Join-Names $miss)) 13 $dim '0,6,0,0')) '#FFF6E3' '0,14,0,0'
        }
        foreach ($x in $self) {
            $items += Box @((Text (T '{0}自己安裝 {1}' $(if ($miss) { (T '另外，') } else { (T '還差一步：') }) $x.name) 16), (Text (T '{0}。' $($by[$x.id].note)) 13.5 $ink '0,4,0,0'), (Text (T '照官方說明安裝、登入就好，iciici Forge 會自己找到。') 13.5 $ink '0,4,0,0'),
                $(if (-not $miss) { Text (T '裝好之前不能：{0}' $r.able.no) 13 $dim '0,8,0,0' }), $(if (-not $miss) { Text (T '現在就可以：{0}' $r.able.yes) 13 $dim '0,3,0,0' }), (Add-Site $by[$x.id])) '#FFF6E3' '0,12,0,0'
        }
        $top = $items; $items = @((Head $w (T '軟體'), (T '結果'), (T '以後想移除的話')), (Rule))
        $line = { param($name, $sub, $res, $color, $more, $gone) Row $w @((Stack @((Text $name 14.5), $(if ($sub) { Text $sub 12.5 $dim '0,3,0,0' }))), (Stack @((Text $res 14.5 $color), $(if ($more) { Text $more 12.5 $dim '0,3,0,0' }))), (Text $gone 13.5)) }
        $own = @(); $first = ''
        foreach ($x in $r.soft) {
            if ($x -in $miss -or $x -in $self) { continue }
            $o = $s.picked[$x.id]; $i = $by[$x.id]; $name = "$($i.name) $($i.version)".Trim()
            if ($o.how -eq 'portable' -or $o.mine) { $items += & $line $name $i.what $(if ($o.mine) { (T '免安裝版，之前就放好了') } else { (T '免安裝版，放好了') }) $good $r.tools (T '整個 iciici Forge 都不用了，再刪掉左邊的資料夾'); $items += Rule; if (-not $first) { $first = $i.name } }
            elseif ($o.how -eq 'full') { $items += & $line $name $i.what (T '完整安裝，裝好了') $good (Get-Home $x.path) (T 'Windows 的「設定 > 應用程式」'); $items += Rule }
            else { $own += $i }
        }
        $new = @($s.survey.fixed | Where-Object { -not $_.have })
        if ($new) { $items += & $line (Join-Names $new) (T 'iciici Forge 自己要用的') (T '放好了') $good $(if ($first) { (T '跟 {0} 同一個資料夾' $first) } else { $r.tools }) $(if ($first) { (T '一起刪掉就好') } else { (T '整個 iciici Forge 都不用了，再刪掉左邊的資料夾') }); $items += Rule }
        if ($own) { $items += & $line (Join-Names $own) '' (T '用你原本的') $good '' (T '這次沒有動它們，不用處理'); $items += Rule }
        foreach ($x in $miss) { $i = $by[$x.id]; $items += & $line $(if ($x.id -eq 'git') { $i.name } else { "$($i.name) $($i.need)".Trim() }) $i.what (T '沒有裝') $warn $(if ($x.ok) { (T '你選了先不裝') } else { $x.why -replace ('^' + [regex]::Escape((T '沒有裝：'))), '' }) (T '沒有東西要移除'); $items += Rule }
        $items += & $line 'iciici Forge' '' (T '{0}，裝好了' $r.version) $good $r.root (T '先把裡面 projects 資料夾的遊戲搬走，再刪掉整個資料夾和桌面的捷徑')
        $s.more = @{ done = New-Object Windows.Controls.Expander -Property @{ Header = (T '裝了什麼、放在哪裡、以後怎麼移除'); Margin = '0,18,0,0'; Content = (Stack $items); Foreground = $dim } }
        $items = @($top) + @($s.more.done)
        if ($r.window) { $items += Box @((Text (T '獨立視窗現在還不能用：{0}' $r.window) 13.5), (Text (T '在那之前會用瀏覽器打開。') 13.5)) '#FFF6E3' '0,10,0,0' }
        if (-not $r.link) { $items += Box @((Text (T '桌面捷徑沒有建成功。之後要打開，雙擊 {0} 裡的 gui.bat。' $r.root) 13.5)) '#FFF6E3' '0,10,0,0' }
        $names = Join-Names $miss
        $title = if ($lack) { (T 'iciici Forge 裝好了，{0} 還沒有' $(Join-Names $lack)) } else { (T 'iciici Forge 裝好了') }
        $sub = if ($lack) { (T '可以先打開來看，但有些事要補齊才能做。') } else { (T '按「打開 iciici Forge」就可以開始。') }
        Show-Page 'done' $title $sub $items @($(if ($miss) { Add-Button (T '現在補裝 {0}' $names) { $s.dir = $s.done.root; $s.latest = $null; $s.own = $false; Show-Wait } }), (Add-Button (T '關閉') { $win.Close() }), (Add-Button (T '打開 iciici Forge') {
                    $root = $s.done.root; $env:FORGE_LANG = $envLang                 # 選的語言已經記下來了，不要用環境變數綁住
                    if ($s.done.window) { Start-Process -FilePath (Join-Path $root 'gui.bat') -WorkingDirectory $root } else { Start-Process -FilePath (Join-Path $root '.venv\Scripts\pythonw.exe') -ArgumentList "`"$(Join-Path $root 'gui\app.py')`"" -WorkingDirectory $root }
                    $win.Close() } 'Go'))
    }

    # ---- 測試用：照檔案裡的步驟自己按、自己截圖 ----
    $steps = New-Object System.Collections.Queue
    if ($Drive) { foreach ($x in (Read-Json $Drive)) { $steps.Enqueue($x) } }
    function Save-Shot([string]$File) {
        # 截真的螢幕：展開的選單是另一個小視窗，只畫這個視窗的內容會拍不到
        $src = [Windows.PresentationSource]::FromVisual($win); $k = $src.CompositionTarget.TransformToDevice.M11
        $b = New-Object Drawing.Bitmap ([int]($win.ActualWidth * $k)), ([int]($win.ActualHeight * $k))
        $g = [Drawing.Graphics]::FromImage($b); $g.CopyFromScreen([int]($win.Left * $k), [int]($win.Top * $k), 0, 0, $b.Size); $g.Dispose()
        $b.Save($File); $b.Dispose()
    }
    function Invoke-Step {
        if (-not $steps.Count) { return }
        $x = $steps.Peek()
        if ($x.wait -and $s.step -notin @($x.wait -split '\|')) { return }
        [void]$steps.Dequeue()
        if ($x.lang) { $s.tongue.SelectedItem = [string]$langs[$x.lang]; [Console]::WriteLine("DRIVE 位置 選單=$($s.tongue.SelectionBoxItem)") }
        if ($x.pick) { $soft = @($s.survey.soft | Where-Object { $_.id -eq $x.pick })[0]; $s.combos[$x.pick].SelectedItem = @($soft.options | Where-Object { $_.how -eq $x.how })[0] }
        if ($x.detail) { $s.more.done.IsExpanded = $true }
        if ($x.more) { $s.more[$x.more].RaiseEvent((New-Object Windows.RoutedEventArgs ([Windows.Controls.Primitives.ButtonBase]::ClickEvent))) }
        if ($x.tall) { $win.Height = $x.tall; $win.UpdateLayout() }
        if ($x.places) { foreach ($k in 'dir', 'tools', 'go') { $b = $s.places[$k]; if (-not $b) { continue }; $y = $b.TranslatePoint((New-Object Windows.Point 0, $b.ActualHeight), $scroll).Y; Write-Host "DRIVE 位置 $k 看得到=$($y -gt 0 -and $y -le $scroll.ViewportHeight) $($s[$k])" } }
        if ($x.boxes) { Write-Host "DRIVE 選單 $(@(foreach ($k in 'blender', 'godot', 'git') { "$k=$($s.combos[$k].Visibility)" }) -join ' ')" }
        if ($x.open) { $s.combos[$x.open].IsDropDownOpen = $true }
        if ($x.close) { $s.combos[$x.close].IsDropDownOpen = $false }
        if ($x.set) {                            # 換位置；完成頁只換顯示的字，截圖用
            if ($s.step -eq 'done') { $s.done.($x.set) = $x.to } else { $s[$x.set] = $x.to }
            switch ($s.step) { 'start' { Show-Start } 'choose' { Show-Choose } 'confirm' { Show-Confirm } 'done' { Show-Done } }
        }
        if ($x.scroll) { $scroll.ScrollToEnd() }
        if ($x.click) {
            $b = @(@($pButtons.Children) + @($pFoot.Children) + @(if ($s.step -eq 'start') { $s.cards }) | Where-Object { $_ -is [Windows.Controls.Button] -and "$($_.Content)" -like "$($x.click)*" })[0]
            if ($b -and $b.IsEnabled) { $b.RaiseEvent((New-Object Windows.RoutedEventArgs ([Windows.Controls.Primitives.ButtonBase]::ClickEvent))) } else { Write-Host "DRIVE 按不到「$($x.click)」" }
        }
        if ($x.shot) { Save-Shot $x.shot }
        if ($x.say) { Write-Host "DRIVE $($s.step) | next=$($s.next.IsEnabled) | $($s.title) | $(if ($s.step -eq 'start') { $s.says } elseif ($s.step -eq 'error') { "$(@($s.log | Select-Object -Last 3) -join ' / ')" } else { $s.left.Text })" }
        if ($x.exit) { $s.force = $true; $win.Close() }
    }

    # ---- 每 0.1 秒看一次另外那個程式印了什麼、結束了沒 ----
    $timer = New-Object Windows.Threading.DispatcherTimer -Property @{ Interval = [TimeSpan]::FromMilliseconds(100) }
    $timer.Add_Tick({ param($from, $e) Invoke-Safe {
        for ($n = 0; $n -lt 200 -and $s.read -and $s.read.IsCompleted; $n++) {
            $line = $s.read.Result
            if ($null -eq $line) { $s.read = $null; break }
            Read-Line $line
            $s.read = $s.child.StandardOutput.ReadLineAsync()
        }
        if ($s.child -and -not $s.read -and $s.child.HasExited) {
            $code = $s.child.ExitCode; $s.child = $null; $s.lock = $false
            if ($s.step -eq 'wait') { Read-Survey } elseif ($s.step -eq 'work') { Read-Result $code }
        }
        $s.tick++
        if ($steps.Count -and $s.tick % 8 -eq 0) { Invoke-Step }
    } $from $e })
    $win.Add_Closing({ param($from, $e) Invoke-Safe { param($from, $e)
        if ($s.step -eq 'work' -and -not $s.force) {
            if ($s.lock) { [void][Windows.MessageBox]::Show($win, (T '這一步做到一半不能取消，請等它做完。如果開著別的安裝程式，請先在那邊做完或關掉。'), (T 'iciici Forge 安裝程式')); $e.Cancel = $true; return }
            if ([Windows.MessageBox]::Show($win, (T "要停止安裝嗎？`n`n做到一半的會刪掉，已經裝好的軟體會留著，下次不用重新下載。"), (T 'iciici Forge 安裝程式'), 'YesNo', 'Question', 'No') -ne 'Yes' -or $s.step -ne 'work') { $e.Cancel = $true; return }
        }
        $timer.Stop(); $busy = $s.step -eq 'work'
        Stop-Child
        if ($busy) { Clear-Work }
        Remove-Tree $s.keep
    } $from $e })
    $win.Add_Loaded({ param($from, $e) Invoke-Safe { Show-Wait; $timer.Start(); [void]$win.Activate() } $from $e })
    [void]$win.ShowDialog()
    return -not $s.crash
}

$self = $PSCommandPath
Write-Host (T '安裝視窗打開中。這個黑色視窗請先留著，裝完會自己關掉。')
try { if (Start-Window) { exit 0 } else { exit 1 } } catch {
    Write-Host (T "安裝視窗打不開（{0}），改用文字問一樣的問題。`n" $_.Exception.Message)
}
exit (Start-Text)
