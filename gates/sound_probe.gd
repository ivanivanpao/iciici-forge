extends SceneTree
## 音效檢查用：把匯入後的聲音完整解出來量一遍，印出 PROBE {json}。由 sound_gate.py 放進暫存的小專案執行。
## 量的是「匯入後」的聲音，也就是遊戲裡真正會播出來的。

const FULL := 0.999                # 到這個音量就當成頂到最大
const RUN := 4                     # 連續幾個取樣都頂到最大，才算破音（音樂偶爾碰到一下是正常的）

func _init() -> void:
	var stream := load("res://" + OS.get_cmdline_user_args()[0]) as AudioStream
	if stream == null:
		push_error("讀不出這個音檔")
		quit(1)
		return
	var length := stream.get_length()
	var rate := AudioServer.get_mix_rate()
	var pb := stream.instantiate_playback()
	pb.start(0.0)
	var left := int(length * rate)
	var total := left
	var peak := 0.0
	var clipped := 0
	var run := 0
	var levels := PackedFloat32Array()      # 每一小段（10 毫秒）的最大音量，用來找開頭空白
	var step := int(rate / 100.0)
	while left > 0:
		var top := 0.0
		for v in pb.mix_audio(1.0, mini(step, left)):
			var a := maxf(absf(v.x), absf(v.y))
			top = maxf(top, a)
			if a >= FULL:
				run += 1
				if run == RUN:
					clipped += RUN
				elif run > RUN:
					clipped += 1
			else:
				run = 0
		levels.append(top)
		peak = maxf(peak, top)
		left -= step
	var lead := 0
	while lead < levels.size() and levels[lead] < peak * 0.02:
		lead += 1
	print("PROBE ", JSON.stringify({"length": length, "peak": peak, "clipped": float(clipped) / maxi(1, total), "lead": lead / 100.0}))
	quit()
