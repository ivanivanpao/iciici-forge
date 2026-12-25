（這份是遊戲的設計文件：把「做什麼、限制、怎麼自己驗證、程式怎麼分」寫進同一份。
把【】內的東西換成你的內容。每一輪要做什麼寫在 TASK.md；這份會一直當成設計文件，每一輪都交給開發者與程式審查者。）

## 一、場景（你要做出什麼）
【一兩段話：玩家看到什麼、能做什麼。例如：一個第三人稱的草地場景，玩家能用斧頭砍樹、用鎬挖石頭。】
視覺風格：【例如：低多邊形、柔和打光、霧氣遠景。】

## 二、限制（不能違反）
- 技術：Godot 4.8 標準版、GDScript。不用 C#，不加其他外掛。
- 模型只能用模型工坊發布的，聲音只能用音效清單上的；其他素材（圖片）【不使用外部檔案／可以用，要記下來源和授權】。
- 所有亂數都用固定種子；同一個種子必須產生同一個世界。
- 全螢幕已經做好（systems/screen.gd）：匯出的遊戲一打開就是全螢幕，F11（輸入動作 fullscreen）切換，Esc 離開全螢幕。Esc 還要做別的事（例如暫停選單）時，不能讓玩家沒辦法離開全螢幕。
- 輸入動作：範本已經有移動（move_left、move_right、move_up、move_down）、確認（ui_accept）、取消（ui_cancel）、暫停（pause）；其他的【例如：jump＝空白鍵、手把 A】。每個動作鍵盤（或滑鼠）和手把都要綁。驗收情境會用這些名稱模擬按鍵。
- 遊戲的語言：繁體中文和英文一定要翻好；【要不要再加簡體中文、日文、韓文】。

## 三、怎麼自己驗證
- 遊戲開得起來、所有腳本都能編譯、沒有任何 Godot 錯誤訊息。
- 單元測試（test/unit/）和情境測試（acceptance/、test/scenarios/）全部通過。每個新功能至少加一個測試。
- 照 shots.json 截圖，再由「只看圖的審查者」回報視覺缺陷。

## 四、程式架構（每一輪都要遵守）
目標是遊戲做大之後還好改：每個檔案只負責一件事，資料夾之間的依賴方向固定。
檔案長度不設上限；但一個檔案開始負責不相干的事，就該拆。

```
遊戲資料夾/
├── main.tscn、main.gd    主場景，只做組裝：建立各個物件和系統並接起來，不寫遊戲規則
├── core/                 底層：亂數、存檔、共用工具
│   ├── models.gd         唯一拿模型的地方（Autoload：Models），不能改
│   ├── model_slot.gd     場景裡放模型的插槽 ModelSlot，不能改
│   ├── sounds.gd         唯一播聲音的地方（Autoload：Sounds），不能改
│   ├── texts.gd          讀語言表，交給 Godot 的翻譯系統
│   ├── save_file.gd      存檔 SaveFile：版本號、舊存檔升級、備份
│   └── test_driver.gd    情境測試驅動（Autoload：TestDriver），不能改
├── entities/             遊戲物件（玩家、樹、石頭…）：場景和它的腳本
├── systems/              遊戲規則（砍樹、背包、鏡頭…）：一個系統一個檔案；系統之間用 signal 或公開方法溝通，不直接改別的系統的內部狀態
│   ├── screen.gd         全螢幕和視窗的切換，範本已經做好
│   ├── language.gd       選語言、換字型，範本已經做好
│   ├── pause.gd          暫停，範本已經做好
│   └── settings.gd       玩家的設定（語言…），範本已經做好；遊戲進度照它的寫法另外做
├── ui/                   畫面上的介面（分數、選單、提示文字…）：只負責顯示和接收按鈕，不寫遊戲規則；要顯示的內容聽 systems/ 的 signal 更新
│   └── pause_menu.tscn   暫停選單，鍵盤和手把都能操作，範本已經做好；新的選單照它的寫法
├── texts/texts.csv       語言表：玩家看得到的每一句字，一欄一種語言
├── assets/fonts/         每種語言用的字型
├── assets/models/        工具放進來的接合規格和已發布模型，不能改
├── assets/audio/         工具放進來的音效清單和已發布音檔，不能改
├── acceptance/           你認可的驗收情境，AI 不能改
└── test/                 AI 寫的測試：unit/（單元測試）、scenarios/（情境）
```

下面這些由 `checks/arch_check.py` 自動檢查，違反就不通過：
- 只有 core/models.gd 能寫出 assets/models/；場景用 ModelSlot，程式用 Models.create("名稱")；播動作用 Models.play(節點, "動作")
- core/ 不能引用 entities/、systems/、ui/；entities/ 不能引用 systems/、ui/；systems/ 不能引用 ui/（反過來通知請用 signal）
- 腳本之間不能有循環引用（A preload B，B 又 preload A）
- Autoload 只能有 Models、Sounds 和 TestDriver

下面這些由 `checks/basics_check.py` 自動檢查，違反就不通過：
- 文字：玩家看得到的字都放 texts/texts.csv，程式和場景只寫代號（例如 MENU_RESUME）；繁中和英文每一句都要翻，其他語言開始翻了就要翻完
- 按鍵：project.godot 的每個動作都要綁手把；程式用動作名稱，不直接讀某個鍵
- 存檔：只有 core/save_file.gd 能寫檔案，其他地方用 SaveFile

下面這些由關卡檢查：
- 聲音只能用 Sounds.play("名稱")、Sounds.play_at、Sounds.play_music 播；名稱要在音效清單上，清單上的每一個都要用到

（想換成別的架構：同時改這一節和 `checks/arch_check.py` 開頭的 RULES，兩邊要一致。不需要手把、多語言或存檔檢查時，改 `checks/basics_check.py` 開頭的 RULES。）
