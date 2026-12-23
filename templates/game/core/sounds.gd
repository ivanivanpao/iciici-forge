extends Node
## 遊戲唯一播聲音的地方（Autoload 名稱：Sounds）。聲音清單和檔案由工具放進 assets/audio/，名稱照清單寫。
## 還沒發布的聲音，加上 --models=placeholder 時用短嗶聲代替，所以音效還沒做好也能寫程式。
## 檢查和截圖時只記次數、不真的播：Godot 關閉的時候聲音還在播，會印出錯誤訊息，檢查就會誤判。

const DIR := "res://assets/audio/"
var list: Dictionary = {}
var silent := false
var _placeholder := false
var _counts: Dictionary = {}       # 名稱 → 播了幾次
var _streams: Dictionary = {}      # 名稱 → AudioStream
var _players: Dictionary = {}      # 名稱 → AudioStreamPlayer
var _looping: Dictionary = {}      # 正在循環播放的名稱
var _music := ""

func _init() -> void:
	var args := OS.get_cmdline_user_args()
	_placeholder = "--models=placeholder" in args
	silent = DisplayServer.get_name() == "headless" or "--silent" in args or "--shot=" in " ".join(args)
	list = JSON.parse_string(FileAccess.get_file_as_string(DIR + "sounds.json"))
	process_mode = Node.PROCESS_MODE_ALWAYS          # 遊戲暫停時，音樂和按鈕聲照常

## 播一次音效。清單上標了循環的會一直播，直到 stop()；已經在播就不重來。
func play(sound: String) -> void:
	if _ready_to_play(sound, "sfx") and not _looping.has(sound):
		_start(sound)

## 在場景裡的某個位置播一次，離得遠就小聲。at 是 Vector3（3D）或 Vector2（2D）。
func play_at(sound: String, at: Variant) -> void:
	if not _ready_to_play(sound, "sfx"):
		return
	_count(sound)
	if silent:
		return
	var p: Node = AudioStreamPlayer2D.new() if at is Vector2 else AudioStreamPlayer3D.new()
	p.set("stream", _streams[sound])
	p.set("volume_db", float(list[sound]["volume_db"]))
	add_child(p)
	p.set("global_position", at)
	p.connect("finished", p.queue_free)
	p.call("play")

## 播背景音樂，會先停掉原本的那一首。已經在播同一首就不重來。
func play_music(sound: String) -> void:
	if _ready_to_play(sound, "music") and _music != sound:
		stop_music()
		_music = sound
		_start(sound)

func stop_music() -> void:
	if _music != "":
		stop(_music)

func stop(sound: String) -> void:
	_looping.erase(sound)
	if _music == sound:
		_music = ""
	if _players.has(sound):
		(_players[sound] as AudioStreamPlayer).stop()

## 播了幾次，給測試和驗收情境用。
func count(sound: String) -> int:
	return _counts.get(sound, 0)

func _count(sound: String) -> void:
	_counts[sound] = count(sound) + 1

func _start(sound: String) -> void:
	_count(sound)
	if list[sound]["loop"]:
		_looping[sound] = true
	if silent:
		return
	if not _players.has(sound):
		var p := AudioStreamPlayer.new()
		p.stream = _streams[sound]
		p.volume_db = float(list[sound]["volume_db"])
		p.max_polyphony = 8                          # 同一個音效很快地連播，前一聲不會被切斷
		add_child(p)
		_players[sound] = p
	(_players[sound] as AudioStreamPlayer).play()

func _ready_to_play(sound: String, kind: String) -> bool:
	if not list.has(sound):
		push_error("音效清單裡沒有這個名稱：" + sound)
		return false
	if list[sound]["kind"] != kind:
		push_error("%s 要用 %s 播" % [sound, "play_music" if kind == "sfx" else "play 或 play_at"])
		return false
	if not _streams.has(sound):
		_streams[sound] = _load(sound)
	return _streams[sound] != null

func _load(sound: String) -> AudioStream:
	var file: String = list[sound]["file"]
	if file == "" and _placeholder:
		return _beep(440.0 if list[sound]["kind"] == "music" else 880.0)
	var stream: AudioStream = null if file == "" else load(DIR + file) as AudioStream
	if stream == null:
		push_error("音效還沒發布或載入失敗：" + sound)
	elif list[sound]["loop"] and stream is AudioStreamWAV:
		stream.loop_mode = AudioStreamWAV.LOOP_FORWARD
		stream.loop_end = int(stream.get_length() * stream.mix_rate)
	elif list[sound]["loop"]:
		stream.set("loop", true)
	return stream

func _beep(hz: float) -> AudioStream:
	var data := PackedByteArray()
	data.resize(2 * 2205)
	for i in 2205:
		data.encode_s16(i * 2, int(sin(TAU * hz * i / 22050.0) * 6000.0 * (1.0 - i / 2205.0)))
	var s := AudioStreamWAV.new()
	s.format = AudioStreamWAV.FORMAT_16_BITS
	s.mix_rate = 22050
	s.data = data
	return s
