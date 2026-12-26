# Permissions, protection and stopping

[繁體中文](../rules.md) · **English**

## Who can see and change what

| Role | Can see | Can change |
|---|---|---|
| You | Everything | Specs, checklists, human-feedback, TASK, prompt, and you alone press “Release” |
| Model developer | Spec, checklists, reference pictures, the current build_model.py, the last round's feedback | **Only `models/<name>/build_model.py`**. The only command it can run is the model checks |
| Animation developer (only with a skeleton or animation) | Spec, checklists, the list of objects in the shape, build_model.py (read-only), the current motion.py, the last round's feedback | **Only `models/<name>/motion.py`**. If the shape changes, the program finds it point by point and it doesn't pass |
| Model visual reviewer | Only the screenshots, what each should show, the spec, checklists and reference pictures | Nothing (it only has Read) |
| Game developer | The task, the design document, model specs and contracts, the last round's feedback | Only the game folder, and in there not `shots.json`, `acceptance/`, `assets/models/`, `addons/gut/`, `core/models.gd`, `core/model_slot.gd`, `core/test_driver.gd` or `export_presets.cfg`. With sounds, `core/sounds.gd` and `assets/audio/` can't be changed either |
| Game visual reviewer | Screenshots, checklists, specs of the released models | Nothing |
| Code reviewer | This round's changes and the task (read-only) | Nothing |
| Playtest notes organizer | Your notes, the version you just played, the acceptance checks (read-only) | Nothing. It only writes drafts. The coordinator adds them to the acceptance checks after you confirm each one |
| Task planner | Your idea or plan, the design document and the game folder (read-only) | Nothing. It only writes a draft, which is used after you confirm it |
| Model finder | What you're looking for, and the results the program got from the sites | Nothing, and it has no tools at all (it can't go online or read files). You decide which one to use, and it still has to pass the checks after importing |
| Coordinator | Everything | Messages, states, reports and release records in workspace/ |

How they communicate (from the blackboard pattern): every file has only one author. Old files are never changed, only new ones added (with the round number in the name). Each round only reads the latest feedback.

## The acceptance checks and the tool itself are protected

The AI developers can only change that model's `build_model.py` (or `motion.py` for the animation) when making a model, and the game folder when making the game (where the screenshot list, acceptance scenarios, GUT, the test driver and the models are still protected, see the table above). Otherwise a developer could pass by changing the acceptance checks or the program that checks.

There are two layers of protection:

1. **Blocked before the change**: when the coordinator calls a developer, it adds a PreToolUse hook (`gates/guard.py`) with `--settings`. Each time the developer wants to change a file with Edit or Write, Claude Code asks this guard first. Changes that aren't allowed are blocked on the spot and the developer learns why, so it can try something else in the same round instead of wasting it. If the guard itself fails, everything is blocked.
   Commands go through the guard too, but it only looks at git: `git diff` and `git log` with `--output` can write to any file. So only plain `git status`, `git diff` and `git log` for looking are let through, without saving to a file and without wildcards or variables. Whether other commands may run depends on the allow list.
2. **Compared and restored afterwards**: before each round of an AI developer, the coordinator remembers every file in the tool's folder (checklists, specs, settings, tasks, the checking programs, AI instructions, released models…). Afterwards it compares them. Files that were changed or deleted are restored, with a warning in the feedback. For new files there is a warning, but they aren't deleted. New files in protected folders of the game are moved to `removed/` in that run's record, so they don't end up in the game.
   The guard only stops Claude's own tools for changing files, not other ways of writing them (such as a game script that writes files while being checked). `claude -p` also silently ignores a settings file with the wrong format, and `--bare` skips hooks. So this layer always stays as the last line of defense.
   What was remembered is kept in memory and also written as a snapshot to `projects/.protect/snapshot/`. If the coordinator is ended by force (“Stop” in the app, closing the window, a crash) before it can restore anything, the app restores from the snapshot right after “Stop”. In other cases it happens the next time you make a model or the game. The versions before restoring are kept in `projects/.protect/recovered-<time>/`.
   While the AI works and during checks, the coordinator holds every file of the snapshot open (using Windows file sharing), so other programs can read them but not change, delete or replace them. Windows lets go automatically when the coordinator ends.
   Programs started by the coordinator (AI, Godot, Blender, checks) are tied to it (with a Windows Job Object). When one is finished or timed out, or when the coordinator is ended by force or crashes, they all end together, including any that moved to the background. So no program can use the moment the snapshot is let go to change it. The model viewer you open isn't tied and stays open when the tool closes.

The same happens when the game is checked. Its scripts run in Godot, so files are compared and restored during the checks as well. Changing protected files or the game's own files means it doesn't pass. This also applies when you only run the checks (`gates`). The versions before restoring are kept in `projects/.protect/recovered-<time>/`.

**Sounds**: the game only uses sound files that passed the checks and that you listened to and released. When assembling, the files in the game are compared with the released ones, and changes in the released folder are caught too. No AI reviews sounds, because it can't hear them. During checks and screenshots, `core/sounds.gd` only counts what would be played and plays nothing. Godot prints `ERROR` if a sound is still playing when it closes, and this way the rule “any error message means it didn't pass” doesn't have to be loosened.

**Draft scenarios from your playtest notes** are code written by an AI and are tried out before you confirm them. Code that reads or writes files, goes online, runs other programs or ends the game is blocked first. Then it runs in a temporary copy, and protected files are compared and restored. This catches the usual ways of writing such code. Someone determined could still get around it.

**When Godot crashes while importing**: this happens now and then (exit code 3221226356, Godot damages its own memory) and has nothing to do with your project. Only a crash during importing with exactly this code is tried once more automatically, with a note in the output. The second result counts. Real import errors and crashes in other steps aren't tried again.

**Temporary folders are cleaned up**: folders the tool makes in the system's temporary files (named `flow-…`) are normally deleted after use. After a forced stop or a crash they stay, and the next job clears them. Only folders with the tool's own marker file that no program is using are deleted. Nothing else is touched. Copies kept on purpose after a failed test are cleared after a day. Folders without a marker, left by old versions, aren't cleared automatically. Delete them yourself.

**The job lock**: only one job runs at a time, and the app and terminals share `projects/.lock`. There is only one snapshot, so two jobs would undo each other's files.

**Running several jobs at once** (with `max_parallel_jobs` above 1; the default is 1): the rules are the same, but they work like this:

- Each job changes its own copy (`projects/.work/<number>/`): for a model, that model's folder, and for the game, a git worktree (a second working folder of the same git). The AI can only change the copy. At the end the coordinator moves `build_model.py` back into the project. If you changed the same file in the meantime, it stops and doesn't overwrite yours.
- Files outside the copy are still compared and restored. All jobs share one record of what everything should look like. The coordinator and the app update it when they write files, so what you save in the app isn't undone. **Changes made with other editors, or merging branches in the game folder, are still undone.** Wait until all jobs are finished.
- The shared record changes often, so it can't be held open the whole time. Each job therefore also remembers the files nobody changes while it runs (the tool itself, acceptance scenarios, GUT, the test driver, the checking programs) and holds them open. If the shared record differs from that, someone tampered with it: it is put back, and that round doesn't pass.
  The specs and checklists this job uses are included. The app doesn't let you change them while it runs, so a change in the record can't be yours. It is undone and the round doesn't pass. Specs, settings and notes of other models can be changed meanwhile. If their record changes, the tool can't tell who did it, so the output only asks you to check.
- If a file was changed and it isn't clear which job did it, that round doesn't pass for any of the jobs running at the time.
- Each model and each game can only have one job. You can release, withdraw or add rules while other jobs run, except for the model being made.
- If a model in use is released again or withdrawn during `run`, that result doesn't count.
- If one job finds that Claude isn't signed in or has no usage left, no job calls the AI any more.

Models have one more protection. `build_model.py` and `motion.py` run inside Blender, where they could do anything a program can. So:

- **The source code is scanned before it runs**: only `bpy`, `bmesh`, `mathutils` and calculation modules from the standard library are allowed. Reading or writing files, going online, loading outside assets and random numbers without a fixed seed all break the rules, and then the script isn't run. This looks for the usual ways of writing such code. Someone determined could still get around it.
- **Files are compared and restored during the checks too**, as in layer 2 above, and at that point not even `build_model.py` may change. If any file was changed, the checks don't pass. Restoring alone isn't enough.
- Neither applies to `source.blend` with `manual`. Scripts inside the .blend are turned off when it is opened, and the tool never changes your file. If you save it again during the check, that result doesn't count.

Note: while an AI developer works and while a model is checked, files you change yourself in the app are undone as well. Wait until the round is over (this doesn't apply to saving in the app when several jobs run at once).

### When a plan is followed

- The game developer may only change the files this task lists and the tests it has to include. The file guard blocks other files on the spot. If they are changed some other way, the comparison afterwards finds it and the round doesn't pass.
- The plan (`plan.json`) and the progress (`workspace/plan-progress.json`) are protected. If the AI changes them, they are restored and the round doesn't pass.
- Tests of finished tasks are locked. If one is missing, the next task can't start. A later task may only change such a test if it lists it in the plan you confirmed.
- With several plans, the files and tests of other plans and the main scene can't be changed. The program compares the shared input settings and text table, where a plan can only add entries that start with its own ID.
- When combining several plans, each part has to be finished, played and kept by you first. The AI can only change the main scene. Agreements between plans, and the list of what to test once combined, are acceptance standards the AI can't change, and it can't skip a test. Joining doesn't start until you confirm the list. You can join some parts first, with boxes for models that aren't released, but exporting still needs every model released and a combination that passes.
- A combined version can be sent back to a certain plan: the tool adds a fix task there, which is only done after you confirm it. Finished tasks are never changed.
- Only you can keep a version, and you have to play it first.

## When it stops

This is all written in `orchestrator.py` and never left to an agent.

| Condition | Result |
|---|---|
| All checks passed, and the `verdict` in every reviewer's JSON is `APPROVED` | Passed, stops |
| The number of rounds is used up (`model_max_rounds` or `max_rounds`) | Stops, the report says “Out of rounds, still not passed” |
| The spec isn't filled in, Godot or Blender can't be found, or `manual` has no `source.blend` yet | Stops before work starts and says why, without calling the AI |
| A `manual` model or `motion.blend` doesn't pass | Checked once only, state `needs_fix`, the report lists what to fix |
| The spec has `pause_after_shape` and the shape passed | Stops with the state `shape_ok`. Run it again to go on with the animation |
| You make the animation, the shape passed and there is no `motion.blend` yet | Stops with the state `need_motion`, the report says which file to open |
| A developer changed nothing in a round (code, spec and checklists are the same as before) | Nothing is checked or reviewed again, the last round's result is used (saves usage) |
| For `stall_rounds` rounds in a row nothing changed, or exactly the same automatic checks failed | Stops, the report says “Stuck” and why (reviews aren't compared, because the AI words them differently every time) |
| A review doesn't end with a JSON block, or its format is wrong (missing fields, a severity that isn't 高, 中 or 低…) | That reviewer is called once more and told what's wrong. If it is still wrong, it counts as not passed (`NO_VERDICT` or `BAD_FORMAT` in the report). When in doubt, it doesn't pass |
| A reviewer says `APPROVED` but lists a defect of high (高) or medium (中) severity | The stricter one counts: the coordinator changes it to `CHANGES_REQUESTED` |
| Any agent times out or fails | The round counts as not passed, and the feedback says why |
| A review of the game has a defect whose `target` is `模型` (model), with high or medium severity | Stops with the state `blocked_on_model` and withdraws that model's release. Mentioning a model in the text, or a low severity, doesn't count. A model name that doesn't exist isn't sent back, the report only points it out |
| A git command fails while working on the game | Stops with the state `error` and switches back to your own branch |
| The latest run of a model was a dry run | It can't be released (unless you add `--allow-dry-run`, which is only for testing the workflow) |
| A task of the plan passed | Stops and waits for you to play it and keep it or send it back. Until then you can't do the next task or assemble |
| While following a plan, the AI answers “需要人類決定：…” or “Needs human decision: …” | Stops with the state `stalled`, the report says what you need to decide |
| A task of the plan stopped without passing | You have to write a note or change the plan before trying again (`--again` tries again with nothing changed). A version that didn't pass can't be kept |
