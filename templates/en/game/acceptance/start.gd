extends RefCounted
## Acceptance scenario (yours, the AI can't change it): the game starts, and there is a camera.
## Add your own scenarios the same way: one file per scenario, with t.check(condition, message if it fails).
## Useful: t.scene() is the main scene; await t.frames(10) waits 10 physics frames; Input.action_press("action") simulates a key press.

func run(t) -> void:
	await t.frames(5)
	t.check(t.scene() != null, "The main scene wasn't loaded")
	t.check(t.get_viewport().get_camera_3d() != null, "There is no active camera, so the screen would be empty")
