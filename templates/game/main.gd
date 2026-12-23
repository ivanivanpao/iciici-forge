extends Node3D
## 主場景：只做組裝，把各個物件和系統接起來。遊戲規則請放 systems/，遊戲物件放 entities/，介面放 ui/。

func _ready() -> void:
	print("BOOT_OK")      # 啟動完成的標記，關卡靠它判斷遊戲有沒有開起來
