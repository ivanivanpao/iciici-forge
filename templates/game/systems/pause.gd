extends Node
## 暫停：按 pause（鍵盤 Esc 或 P、手把 Start）切換。遊戲物件會自己停下來，要在暫停時繼續動的節點把 process_mode 設成 Always。

signal changed(paused: bool)

func _init() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS

func is_paused() -> bool:
	return get_tree().paused

func set_paused(on: bool) -> void:
	if on != is_paused():
		get_tree().paused = on
		changed.emit(on)

func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		set_paused(not is_paused())
