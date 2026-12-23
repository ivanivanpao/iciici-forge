extends RefCounted
## 驗收情境（你擁有，AI 不能改）：遊戲開得起來，而且有攝影機在拍。
## 照這個寫法加自己的情境：一個檔案一個情境，用 t.check(條件, 沒過時的說明) 檢查。
## 常用：t.scene() 是主場景；await t.frames(10) 等 10 個物理幀；Input.action_press("動作名稱") 模擬按鍵。

func run(t) -> void:
	await t.frames(5)
	t.check(t.scene() != null, "主場景沒有載入")
	t.check(t.get_viewport().get_camera_3d() != null, "沒有使用中的攝影機，畫面會是空的")
