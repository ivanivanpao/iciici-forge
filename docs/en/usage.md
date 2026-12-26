# User guide

[繁體中文](../usage.md) · **English**

To install, see [“Install” in the README](../../README.en.md#install). To update or go back to the previous version, see [install.md](install.md#update). **In the commands below, `python` always means `.venv/Scripts/python.exe`.**

A few more notes on installing:
- Making models needs Godot and Blender. Making the game needs Godot. With the installer they are found automatically, and missing ones can be added under “Software” at the bottom left of the app (see [install.md](install.md#the-software-page-status-adding-and-moving-software)). If you installed them yourself, you can choose them there too, set the environment variables `GODOT` and `BLENDER`, or enter `godot_bin` and `blender_bin` in `flow.config.json` (used first). The checks open real Godot windows to take screenshots, but on a hidden desktop. They don't get in your way, so you can keep using the computer. To see what they do, set the environment variable `FORGE_SHOW_WINDOWS=1` first. The windows then open on your own desktop, and you shouldn't minimize them.
- A new project gets a copy of GUT (the unit test add-on) in its game, taken from the installer's copy or from the folder `GUT_DIR` points to. The version must be 9.7.1.

## The app (no commands needed)

There are two ways to open it. Both do the same things:

| How to open it | What it looks like | How to close it |
|---|---|---|
| Double-click the “iciici Forge” shortcut on your desktop | Its own window, with no address bar, tabs or black window | Close the window |
| Double-click `gui.bat` in the tool's folder | A browser tab, plus a black window | Press Ctrl+C in the black window |

**The app window** (the shortcut runs `gui/app.py`):
- No shortcut yet? Install the packages as described in [the README](../../README.en.md#install), then run `.venv/Scripts/python.exe gui/app.py --shortcut`.
- Closing the window ends the app. **If something is running, a game is open or there are unsaved changes, it asks first.** If you close it anyway, work started from this app is stopped, just like pressing “Stop”. To let the work finish, minimize the window instead. Work started in a terminal isn't affected.
- **It opens in full screen.** At the top right are “Exit full screen (F11)”, “Minimize” and “Close”. You can also press `F11` to enter or leave full screen. To change what it opens in, use “Window size when opened” in “Settings”. It changes right away and is remembered:

  | Option | What happens |
  |---|---|
  | Full screen (default) | Covers the whole screen, no taskbar |
  | Maximized | As large as possible but keeps the taskbar, so it's easy to switch to other programs. If your taskbar hides itself, move the mouse to the bottom edge |
  | Normal window | Drag and resize it freely. It opens in the same place next time |
- There is no Windows title bar outside full screen either. Drag the top row of the app to move the window, double-click it to maximize or restore, or drag it to a screen edge to snap it. The buttons for full screen, minimize, maximize and close are at the top right. While a dialog is open (such as “New project”) you can't reach them. Press Esc to close the dialog first.
- Clicking the icon again doesn't open a second window. It brings the first one to the front. A normal window remembers its position and size.
- If the packages aren't installed, or this computer has no WebView2, you see why and are asked whether to use your browser instead.
- The window position, dark or light look, the startup animation setting and the log file `app.log` are in `%LOCALAPPDATA%\iciici-forge`. If the app won't open, look at `app.log` first. The browser version remembers its look and animation setting separately.

**In the browser**: double-click `gui.bat` (PowerShell: `.\gui.ps1`, or `powershell -ExecutionPolicy Bypass -File .\gui.ps1` if the execution policy blocks it, or run `.venv/Scripts/python.exe gui/server.py`). Your browser opens `http://127.0.0.1:8765/`. Every command below, and every file you need to write, can be handled in the app:

| Page | What you can do |
|---|---|
| Overview | See the status of models, code and assembly. The map at the top lights up the path behind each stage that passed. Switch it to 3D at the top right, and released models stand on the map: drag to turn, pinch to zoom, click one to open it. Pictures on the model cards are screenshots from the latest run, or the reference picture if there are none. “Next” says what to do now, which files still have 【】 to fill in and which version you haven't played, and one click takes you there. The combined game is played and kept here |
| ① Models | Add, import and find models, fill in specs, make or check them, view and release them |
| ② Code | Everything about having the AI write the game. At the top you choose how: [follow a plan](#the-plan-split-a-big-game-into-small-tasks-one-at-a-time) (one small task at a time, with several plans if you like) or all at once. Below is the **current task**: read it, start it (or a dry run), play it, keep it or send it back. Further down are the files the AI reads every time (design, your notes, checklist, screenshot list, each with what it is and when to change it), running only the checks, and adding a check |
| ③ Assemble | See whether you can assemble and what's missing, assemble (or a dry run), run only the checks with real models, export the game |
| Sounds | List the sounds the game needs: make them with the tool or choose files, fill in source and license, check, listen, release |
| History | The report of every run, the messages of each round, and screenshots next to what they should show |
| Settings | The language, the AI model for each role, rounds, which reviewers to use, where programs are, the game folder, the window size when opened, and the startup animation |
| Advanced | AI role instructions (agents/*.md, read-only; your own versions in agents.local/ can be edited), the checklist shared by all models, and the raw settings file |

“Software” at the bottom left shows whether Blender, Godot, Claude Code and Git are fine. The version number below it is for updating the tool. Both are explained in [install.md](install.md). After the tool is updated to a different Godot or Blender version, you are asked before an old project moves to it. See [Should an old project move to the new version](install.md#should-an-old-project-move-to-the-new-version).

The app only accepts connections from your own computer. It only lets you change files you're supposed to write (files managed by the AI, such as build_model.py, and the built-in agents/ are read-only), and it can only run the tool's existing commands.

**When the game has several plans**: on the Overview map each plan has its own base and its own path to the assembly, which lights up once the plan is joined to the game. The small blocks on a base are its tasks: green is done, yellow is waiting for you to play, grey is not done. Click a base to open that plan.

**Zooming**: pinching on a touchpad (or holding Ctrl and turning the wheel) only works on the 3D map, around the point you're at. It does nothing elsewhere, so the app itself is never zoomed by accident. For larger text, press `Ctrl` and `+`. For smaller text, press `Ctrl` and `-`. `Ctrl` and `0` goes back to 100%.

**Startup animation**: it plays once each time the app starts (about 10 seconds). Click or press any key to skip it. Refreshing doesn't play it again. To turn it off, untick “Play the animation on startup” at the bottom of “Settings”. The app window plays it with sound. A browser may block sound that starts by itself, in which case it plays silently.

### Language

The app, the messages of every command, the reports and the setup window come in Traditional Chinese and English.

- **Choosing it**: “Language” at the top of “Settings”, or the menu at the top right of the setup window. Before you choose, it follows Windows: Chinese if Windows is in Chinese, English otherwise. Commands in a terminal use the same choice. For a single run, set the environment variable `FORGE_LANG` (`en` or `zh-Hant`).
- **What changes**: everything the program says from then on, the templates of new projects and new models, and the language the AI is asked to use in its reviews and reports.
- **What stays the same**: anything you wrote, templates in projects that already exist, and old reports and records. The rules and limits of the checks are the same in every language.
- In template files, 【】 marks a part you still have to fill in, in both languages. Replace the brackets as well.
- The instructions given to the AI (`agents/`) are always in Chinese. If you write your own in `agents.local/`, any language works, but keep words the program looks for, such as the severities `高`, `中`, `低` and the targets `模型` and `遊戲`.

**Adding a language**: there is one file per language in `lang/`. No code has to change.

1. Run `.venv/Scripts/python.exe tests/words.py ja` (use your own language code). It creates `lang/ja.json` with every Chinese sentence and an empty space for each translation.
2. Put the language's own name in `_name`, then fill in the translations. Keep everything in `{…}` exactly as it is. A sentence without a translation is shown in Chinese.
3. Run `.venv/Scripts/python.exe tests/words.py` again. It lists missing translations, ones no longer used and any `{…}` that doesn't match, and copies the sentences the setup window needs into `install.ps1`.
4. Templates are optional: put translated files in `templates/ja/`, with the same names as in `templates/en/`. Files you leave out are used in Chinese.
5. Run `.venv/Scripts/python.exe tests/run_tests.py language install`. The new language then appears in the menus.

## Just say it: let Claude Code run the tool

Open Claude Code in the tool's folder (run `claude` in a terminal, or open the folder in the desktop app) and say what you want, for example:

- “Where are we now?”
- “Add a model of an axe, low-poly style”
- “Why didn't the axe pass?”
- “Open the game so I can play”

It reads [CLAUDE.md](../../CLAUDE.md) (in Chinese) by itself and follows the commands and order described there. It has to ask you before releasing models, keeping a version of the game, changing the acceptance checks or doing anything that uses your Claude usage. These are written instructions for the AI, not limits enforced by a program, so read carefully what it asks. Talking to it also uses your Claude usage.

## 0. Projects: one folder per game

Everything of yours is in `projects/<project>/`: settings, `TASK.md`, `prompt.md`, `human-feedback.md`, the checklists in `checks/`, `agents.local/`, `models/`, the game folder and the records in `workspace/`. **Paths in these guides such as `models/…`, `workspace/…` and `flow.config.json` are all inside the current project's folder.**

```
python orchestrator.py new-project game-example                  # create a project, the game folder is called game
python orchestrator.py new-project forest --game forest-rpg      # choose the game folder's name
python orchestrator.py new-project forest --path "D:/games/forest"  # put it somewhere else
python orchestrator.py use game-example                          # switch the current project
python orchestrator.py status --project forest                   # add --project to any command to use another project once
```

- “Output” at the bottom of the app also shows work started elsewhere, such as in a terminal: which project, what kind of work, which round and how long it has been running. Only the progress is shown there, not the full output. You can't stop it from the app. Press `Ctrl+C` where it was started.
- The menu at the top of the app is the current project, with “+ New project” next to it. You can't switch while something is running. If two windows are open and one switches projects, the other still shows the old one. It then won't save or start anything and asks you to refresh.
- **Only one job runs at a time by default** (to run more, see [below](#running-several-jobs-at-once)). This counts across the app, terminals and projects. A second job is blocked and you're told which one is running (exit code 4 in a terminal). If a job was killed, the next one clears the lock it left and restores files first. The lock is `projects/.lock`. If your projects folder is synced between computers and you see “The lock was left by another computer”, make sure nothing is running there before you delete it yourself.
- A new project gets its settings, task, checklists and `models/_released/` from `templates/`. The game folder is a minimal Godot project (with GUT, `shots.json`, one sample scenario and one unit test, and a `.gitignore` that leaves out `.godot/` and `build/`). `git init -b main` is run, but nothing is committed. The game folder needs its first commit before the game is made.
- **Putting it somewhere else** (`--path`, or “Location” when you create a project in the app): use a full path to a folder that is empty or doesn't exist yet. It can't be inside the tool's folder, contain the tool's folder, or overlap another project. The location is saved in `projects/.registry.json`. If the folder disappears later (say, a USB stick isn't connected), the tool tells you where it was and doesn't create it again. If you moved it, change the path in `projects/.registry.json`.
- `projects/` isn't under the tool's version control, so updating the tool doesn't touch it. If an update adds a setting your file doesn't have, the default from `templates/flow.config.json` is used. Saving “Settings” in the app only writes the items you changed. New template files are added to your project the next time you run something.

### Running several jobs at once

Raise “Jobs at the same time, at most” (`max_parallel_jobs`) in “Settings” to 2 or more, and you can make model A while making model B or writing code.

- Each job works on its own copy, which is moved back into your project at the end. The game folder always stays on your branch and never switches to `auto/`.
- “Output” at the bottom gets a row of buttons, one per job. Click one to see its output. “Stop” only stops the one you're looking at.
- If you force a model job to stop, the unfinished round isn't moved back. The versions from earlier rounds are in `workspace/model-<name>-<time>/snapshots/`.
- A queue makes that many models at the same time.
- **The spec and checklists a job is using can't be changed while it runs.** Saving is blocked and you're told which job uses them. For a model, these are its spec.md, spec.json, checklist.md, its reference pictures and the shared `checks/model-checklist.md`. For writing code and assembling, they are TASK.md, prompt.md, `checks/visual-checklist.md` and the specs of the models in use. Specs and notes of other models can still be changed. To change something right away, stop that job first.
- Use the app to change files while jobs run. Changes from other editors, or merging branches, are treated as changes the AI wasn't allowed to make and are undone (the version before that is kept in `projects/.protect/recovered-<time>/`).
- “How many of them may use Godot or Blender at once” (`max_parallel_gates`, 1 by default) makes checks and screenshots take turns, so your computer can cope.
- The more jobs run at once, the faster your AI usage is spent. You can't switch projects while jobs run. To start work on another project, use a terminal with `--project`.

### You are notified when it's done

When a model, code, assembly or a queue is finished or stuck, a Windows notification says what it was and how it went. A queue sends one when all of it is done. Dry runs send none.

- To turn it off, untick “Show a Windows notification when something is done or stuck” in “Settings” (`notify_windows` in the settings file).
- If you don't see any, check whether “Do not disturb” is on in Windows. They appear as sent by Windows PowerShell, because they use a feature built into Windows and nothing extra is installed.
- To be told another way (such as on your phone), put your own command in `notify_cmd`.

### How much usage it took

After every AI call the output has a line “Usage”. The report (`REPORT.md`) ends with a table of how much each role used, and “History” in the app shows the total of each run.

- The amounts are **estimates** that Claude Code makes on your computer from the price list, not a bill. On a subscription you can use them to compare runs and roles.
- The tool can't see how much of your plan is left. Check Claude's usage page.
- A call that timed out has no usage data and is marked that way. A dry run calls no AI, so it uses nothing.

## 1. See where things stand

```
python orchestrator.py status
```

For each model it lists the result of the latest run, whether it is released, the released version and whether the working copy is newer. It then says whether the code checks and the assembly checks have passed, and if not, why.

## 2. Stage one: make a model

First create the model: press “New model” in “① Models”. This makes `models/<name>/` with templates of spec.md, spec.json and checklist.md. Fill in the parts marked 【】 in spec.md and spec.json (the Overview page reminds you which are left). The examples below use `axe`. The fields of `spec.json` are explained in [conventions.md](conventions.md#specjson).

**There are two ways to make it**, set by `source` in `spec.json`:
- `script` (default): the AI writes `build_model.py` and keeps fixing it until it passes.
- `manual`: you make it in Blender and save it as `models/<name>/source.blend`. Running `model` doesn't call the model AI. It checks the file once and shows the screenshots to the visual reviewer. If it doesn't pass, the report lists the problems for you to fix, and you run it again.

**Find a ready-made model**: press “Find a ready-made model”, write what you want (such as “low-poly wooden barrel”), enter the most faces it may have if you like, then choose one:

- **Let the AI search**: the AI turns your words into English keywords, the program searches the sites, and the AI picks up to 8 results and says why. This takes 2 to 4 AI calls.
- **Search directly**: no AI. Your words are used as they are, and results are listed in the sites' own order. English finds more.

Each result has a preview picture, license, author, face count, whether it has a skeleton and animations, and a link. Anything the site doesn't say is marked “not sure”. When you've decided, press “Import this”. Source, author and license are filled in for you. Compare them with the page once. After that it works like any imported model: checks, you look at it, you release it.

| Site | How it is searched | Files |
|---|---|---|
| [Poly Haven](https://polyhaven.com) | Public API, everything is CC0 | Downloaded automatically when you import (1k textures) |
| [Sketchfab](https://sketchfab.com) | Public API, only CC0 and CC BY are listed | Sign in and download it yourself |
| [Quaternius](https://quaternius.com) | Reads the list of asset packs and each pack's license, only CC0 and QAL. One result is a whole pack | Download it yourself, unpack it and choose one model file |
| [Kenney](https://kenney.nl), [Fab](https://www.fab.com) | These sites don't allow programs, so you only get search links | Look and download yourself |

- The program checks licenses against the sites' data. They don't come from the AI. NC (non-commercial), ND (no changes), Sketchfab's store license and works whose authors don't allow use with AI are left out, and you're told how many were skipped.
- **QAL** is Quaternius's own license ([terms](https://quaternius.com/license.html)). You may use the models commercially, change them and leave out the credit, but **you can't resell or share the model files on their own**, not even for free or after changing them. The results, the import dialog and the import output all remind you, and the credits include a link to the terms. If your game project is public (for example on a public GitHub), others can download the model files, which may count as sharing them. Use CC0 models for such projects. Only v1.0 was checked. If the site changes the terms, QAL models aren't listed until that is sorted out, and you're told why.
- Names or tags that look like a well-known work are marked “Doubtful license”. Someone uploading it as CC0 doesn't mean they had the right to. The list can't be complete, so no warning doesn't mean it's safe.
- The tool never signs in for you or works around download limits. The AI has no tools here: it can't go online and can't touch your files.
- The first three sites above are contacted. Only the keywords and the tool's name (iciici-forge) are sent.

```
python orchestrator.py find "low-poly wooden barrel"               # let the AI search (uses your Claude usage)
python orchestrator.py find "wooden barrel" --no-ai --faces 3000   # search directly, 3000 faces at most
python orchestrator.py import barrel --found 2                     # import no. 2 (from Poly Haven)
python orchestrator.py import barrel "D:/downloads/barrel.glb" --found 2   # one you downloaded, source and license are filled in too
```

**Import a finished model**: for models downloaded from the web, made with Tripo or Meshy, or made by you in other software. Press “Import a model” and choose the file (`.glb`, `.gltf`, `.fbx`, `.obj` or `.blend`). You don't have to open Blender. If there are separate textures, `.mtl` or `.bin` files, select them too.

1. Fill in an ID, the source, author and license (or tick “I made it myself”). They are written to `inputs/SOURCES.md` and listed in `CREDITS.txt` when you export the game. For CC BY, a link to the license and a note that it was changed are added. For QAL, a link to the terms and the limit are added.
2. Enter the real size. Models from the web often use the wrong unit, and being off by 100 times is common. If you leave it empty, the file's own size is used.
3. The tool converts the file with Blender in the background, without AI. It puts the bottom on the floor and centers it, applies the scale, gives parts without a material a gray one, reduces textures that are too large, adds a simple collision shape (or uses the one in the file) and saves it as `source.blend`. Size, collision, steps and animations in `spec.json` are filled in from what was measured.
4. Read the notes in the output (more faces than the limit, missing textures, renamed animations…). Fill in the remaining 【】 in `spec.md` and `spec.json`, then press “Check model”. After that it works like a model you made: look at it and release it before the game can use it.

- Your original file is never changed. Replacing an existing file asks first, and the old one is moved to `_old/`. A spec you filled in isn't changed. You're told if the size differs.
- Scripts inside a `.blend` from someone else are never run, and they are removed when saving. A `.blend` that links to other files or contains instances has to be sorted out in Blender first.
- Models that don't move get their modifiers applied, and only shape, materials and textures are kept. Models that move keep their skeleton, animations and frame rate, and get no collision shape. Whether an animation loops is guessed from its name, so please check `contract.animations`.
- **Keep only the animations you need**: downloaded characters often have more than twenty, and every one has to pass the checks. In the import dialog, press “See what's in the file” and untick those you don't need. For a model already imported, press “Choose which animations to keep” on its page. You don't have to choose the file again, and the seconds, loops and limits you entered are kept. To get a removed animation back, import the original file again.
- Imported models don't get easier checks. Common problems are too many faces and overlapping UVs. If there are too many faces, make a version with fewer (see below) or raise that model's limit (`checks.max_triangles` in `spec.json`). The default of 2000 is meant for props like crates. A main character can have more.

```
python orchestrator.py import chair "D:/downloads/chair.glb" --source "https://…" --author "author" --license CC0 --size 0.9
python orchestrator.py import hero "D:/downloads/hero.glb" --list-clips      # only show its animations, don't import
python orchestrator.py import hero --clips Idle,Walk,Run                     # already imported: keep only these
```

The model has to exist first, with `source` set to `manual`. `--faces 3000` makes a version with at most 3000 triangles, and adding `--ai` lets the AI rebuild it instead. With `--faces` you can leave out the file and use the one already imported. `--clips Idle,Walk` keeps only these animations (also when importing). `--by longest` measures the size along the longest side, `--mine` says you made it, `--keep-place` doesn't move it, `--no-collision` adds no collision shape, and `--replace` replaces an existing file.

**Too detailed? Make a version with fewer faces**: models from Tripo and Meshy often have tens or hundreds of thousands of triangles, and too many of them slow the game down. Choose “Too detailed, make a version with fewer faces” in the import dialog. For a model already imported, press the button with the same name on its page. You don't have to choose the file again.

1. Enter the largest number of triangles. It is written to `checks.max_triangles` in `spec.json` and used as the limit. Props usually need 1000 to 3000, main characters 5000 to 15000.
2. Choose how:
   - **Reduce automatically** (no AI): Blender reduces a copy of the original, unwraps its UVs, bakes the original's bumps and colors into images and puts them on. Then press “Check model”.
   - **Let the AI rebuild the surface**: for models that come out distorted, or that will be animated. The original is saved as `inputs/high.blend`. The AI is only called when you press “Make the model”, and uses about as much as any other model.
3. The check compares the shape with the original. If 95% of the visible surface isn't within 3% of the longest side, it doesn't pass. The rule is the same as for any detailed model. Parts that can't be seen from outside (such as the inside of a barrel) don't count and don't have to be made. The screenshot `high` shows both side by side.

- The original needs at least 4 times as many faces as your target. If it has fewer, you're told the largest number you can enter.
- The original stays in `source.blend` (its name starts with `High-`) and isn't put into the game. To try another number, just press it again. It starts from the original each time, so it doesn't get worse.
- The whole model becomes one mesh with one material. Transparent parts and roughness and metal textures can't be carried over.
- The original's skeleton and animations aren't carried over. With “Let the AI rebuild the surface”, the names and lengths of the original animations are written into the spec and the AI makes them again.

**Style**: choose it from the sample pictures when you create a model (low-poly, hand-painted cartoon, realistic, or none). Each model has its own. The AI follows the style you chose, and the reviewer judges by that style. Without one, the text in spec.md counts. You can also add styles of your own, see [conventions.md](conventions.md#style).

**Characters** (people and animals): tick “This is a character” when you create the model, and the AI also gets instructions and review rules for characters. Realistic people have to be created from ready-made human assets first. See [characters.md](characters.md).

**Steps beyond the basic model**: tick them when you create a model (detailed model, retopology, UV unwrap, baking, textures, skeleton, animation). For each step, choose whether the AI does it, you do it or a ready-made asset is used. The quick choices are “Prop”, “With patterns”, “Animated” and “Everything”. Leave out what you don't need: a tower or a simple prop needs none, a crate with wood grain needs “With patterns”, a door that opens only needs “Animation”. If you have a detailed model, save it as `inputs/high.blend` and tick Detailed model, Retopology, UV unwrap and Baking. The rules and what gets checked are in [conventions.md](conventions.md#optional-steps).

With a skeleton or animation ticked, the shape is made first and the animation follows once it passes. Each stage has its own limit of rounds. This takes at least 4 AI calls (one to make and one to review, for each stage).

**Reference pictures (optional)**: if you want the AI to follow a picture, press “Choose pictures” under “Reference pictures” on the model's page. They are saved in `models/<name>/` with names starting with `ref`. You can also put them there yourself, with names starting with `ref` (such as `ref.png` or `ref-side.jpg`).
- png, jpg or webp, up to 4 pictures of at most 5 MB each. Anything beyond that is skipped with a warning and doesn't make the run fail.
- The model developer looks at them before each round. The visual reviewer compares the overall outline, proportions and colors with the screenshot from the closest angle, and **won't** complain that there is less detail than in a photo.
- In the “Reference pictures” section of spec.md, write what to follow and what to ignore. If a picture and spec.md disagree, spec.md wins.
- The model's page shows the current pictures. If you change one, the next round is always checked and reviewed again.
- More pictures per round use more AI usage. The released model doesn't contain them.

**Asset pictures (optional)**: to put a real photo on the model (such as wood grain), tick “UV unwrap” and “Textures” when you create it, and choose “ready-made asset” for the textures (or “you” if you took the photo). The model's page then has a section “Assets”:
- Press “Choose pictures”. They go into `models/<name>/inputs/` under their own names (png or jpg, at most 40 MB each; spaces and special characters become `-`).
- Fill in source, author and license below each picture and press “Save sources and licenses”. They are written to `inputs/SOURCES.md`. You can also edit that file directly. For ready-made assets all three are needed before work can start. The tool only checks that they are filled in. Whether the license is right is for you to check on the download page.
- Replacing a picture with the same name asks first. Replaced and removed pictures are moved to `_old/`, never deleted.

```
python orchestrator.py model axe --dry-run --rounds 1    # one dry run to test the workflow
python orchestrator.py model axe                         # for real
```

- `model axe`: makes the model in `models/axe/`
- `--dry-run`: the AI's part uses fake answers and the checks run for real (your Claude usage isn't touched, but **a pass like this can't be released**)
- `--rounds N`: the most rounds, at least 1 (`model_max_rounds` if left out). With a shape stage and an animation stage, each has its own count

When it's done, read `workspace/model-axe-<time>/REPORT.md`.

### Making several models in a row

```
python orchestrator.py model axe pickaxe shovel --rounds 3    # one after another, in this order
```

- In the app: tick the models on the left of “① Models”. The order you tick them in is the order they are made. You can see which one is being made, and remove those not started yet.
- Before it starts, you see how many models and rounds there are at most, so you can judge the usage. The whole queue counts as one job, and nothing else can start in between.
- If a model doesn't pass, gets stuck or has an unfinished spec, the reason is saved and the next one starts.
- If Godot or Blender can't be found, Claude isn't signed in or has no usage left, or the AI fails in every round of a model, the whole queue stops, because the rest would fail too.
- “Stop” ends the current model, and the rest aren't started.
- **Nothing is released automatically.** Look at each model that passed and release it yourself. The summary is in `workspace/queue-<time>/REPORT.md`.

## 3. Your turn: look at it, then release it

```
python orchestrator.py lab axe          # opens the viewer (see below); close the window when you're done
python orchestrator.py release axe      # release it only if you like it
```

The viewer has two views. Press **Tab** to switch:

| View | What you see | What it's for |
|---|---|---|
| Display view (shown first) | Sky, sunlight, shadows and clean ground, lit like the default screen of a new game | Seeing how it looks |
| Inspection view | Dark gray background, grid floor, width, height and depth, the front marked on the floor, and a direction marker (X, Y, Z) in the bottom right corner. Press H to add a person 1.8 meters tall for scale | Finding problems, checking size and direction |

The screenshots the AI reviews have a different look: light gray background, red, green and blue axes, and a gray block figure. That look is fixed and does not follow the viewer.

Switch views with the buttons in the top left corner or Tab. Drag with the left button to turn, and use the wheel to zoom. In the display view you can also move the sun by dragging with the right button (left and right for direction, up and down for height) or with ← →. ↑ ↓ changes the brightness (30% to 200%) and R resets both. The brightness is remembered. It only affects the display view, not the inspection view, the review screenshots or the game.

If the model has animations, both views also have a panel on the left:

- **Animations**: click one to play it, or press 1 to 9. 0 is the rest pose. Space pauses, L turns looping on or off, - and + change the speed (0.1 to 3 times), and dragging the progress bar stops at any frame.
- **Play**: only for characters the player controls, and shown first when the viewer opens. The keys for walking and moves follow the settings in the game folder and are listed on the panel. A connected gamepad works too. If the left button is one of the moves, drag with the right button to turn the view. R goes back to the start.

You decide whether the player controls a character. Once the animations are made, the “Look at it yourself” box on the model's page asks “Does the player control this character?”. The answer is “No” until you change it, and then you can only pick animations to play. If you choose “Yes”, the tool sets up the keys from the names of the animations and lists them. Press “Change the keys” to change them. It only asks you which animation is standing and which is walking if the names don't say. Models that don't walk, such as a door, don't get the question. The settings are saved in `models/<name>/controls.json`. Only the viewer reads them, so changing them needs no new check and doesn't affect the release. The format is under “Characters the player controls” in [conventions.md](conventions.md).

`release` checks that the latest run passed, that it wasn't a dry run, and that nothing has changed since: the source file (build_model.py or source.blend, plus motion.py or motion.blend if it moves), spec.json, spec.md, the checklists (the model's own and `checks/model-checklist.md`), the files used from `inputs/`, and the reference pictures (adding or removing one counts too). If anything differs, it refuses and lists the files. If you change the spec after it passed, the model has to go through again.

What gets released is **the exact `model.glb` that was reviewed**. It isn't exported again. The `spec.md` and `spec.json` from that moment are saved in `models/_released/<name>/` as well, and these are what the AI sees when it makes the game. Changing the working copy's `spec.md` later doesn't affect the released version.

If you aren't happy, write your notes in `models/axe/human-feedback.md`, save rules that should always hold, and run it again:

```
python orchestrator.py add-check "the blade must be parallel to the handle, not at a right angle" --model axe
python orchestrator.py add-check --model axe -- "-Z side must be empty"      # put -- first if the rule starts with “-”
```

(`--model axe` saves it in this model's own checklist. Without it, it goes into the game's checklist. Write something that can be judged from a picture, not “should look good”.)

## 4. Stage two: write code (blocks stand in for the models)

```
python orchestrator.py gates                       # only the automatic checks, no AI
python orchestrator.py code --dry-run --rounds 1   # dry run: fake AI answers, real checks
python orchestrator.py code                        # the AI keeps improving your Godot game
```

- The models **don't** have to be made or released first. Every model listed in `uses_models` just needs a filled-in `spec.json`. The game shows pink blocks made from the contract.
- The code checks run in this order: import → startup (`BOOT_OK` must be printed) → all scripts compile → unit tests in `test/unit/` → scenario tests in `acceptance/` and `test/scenarios/` → screenshots listed in `shots.json`, plus your own checks in `extra_checks` (by default the structure check). A single Godot error message means it didn't pass.
- `gates` uses the same rules. It runs in a temporary copy, so nothing is left in your game folder. If the game changes protected files during the checks, they are restored and it doesn't pass. The exit code is 0 only if everything passed. `gates --models real` uses the released models.
- After it passes, play it. Keep it if you like it, then go on.
- **Whether models or code come first depends on your game.** The tool has no rule about it. If the gameplay and sizes may still change a lot, trying things with blocks saves work. If you can only judge the fun once you see the look and the animations, or the models are simple, making models first is just as good. You can also do both at once.

### Play: only you can tell whether it's fun

The checks can only confirm that nothing is broken. Whether it's fun is up to you. Released models show up as they are when you play; blocks stand in for the rest.

Press “Play” on the “Overview” page, or use:

```
python orchestrator.py play                                 # opens the latest version that passed, no AI
python orchestrator.py playtest good                        # it's fun, keep this version
python orchestrator.py playtest change --note "jumps are too low"   # keep it, but change things (then use feedback below)
python orchestrator.py playtest reject                      # discard this version
```

- What opens is a temporary copy. Your branch isn't switched and your game folder isn't touched. You can also play versions you haven't kept yet, and other work can go on meanwhile. `--models placeholder` uses blocks for everything, and `--models real` plays the assembled version with real models.
- The code checks always use blocks. So when you see a real model while playing, nothing has checked yet whether it fits the game. “Assemble” does that. A model whose contract changed after its release is shown as a block.
- **Keep** puts the AI's version into your game (the `auto/…` branch is added on top of your own), and everything after that builds on it. If your branch got other changes after the AI started, or there are uncommitted files, it stops and explains instead of forcing it. All other work has to be finished first.
- **Keep, but change things** keeps it and then sorts your notes (see the next section). If you don't want them sorted, press “Don't sort, pass my words on as they are” (`--raw` in a command). Your words are added to `human-feedback.md` and go to the AI with the next “Write code”, but no program checks whether they were followed. Changes can only build on a version you kept. Otherwise the next run starts from your own branch and doesn't see this version.
- **Discard** leaves your game as it was. The `auto/…` branch stays and isn't deleted.
- “Overview” reminds you when there is a version you haven't played. Exporting without having played also gives a reminder, and you can go on anyway. Making models gives no reminder, and you don't have to play first. To turn it off for one version, press “Don't remind me about this version”. For the whole project, untick “Remind me to play first” in “Settings” (`playtest_reminder` in the settings file).
- Errors printed by the game are saved in `workspace/playtest-<time>/REPORT.md`. The game is code written by an AI and runs with the same rights as you. The tool itself, the checks and the acceptance scenarios are compared before and after. You're warned about changes, but they aren't undone, because it could have been you.

### Turning your playtest notes into checks

With a note like “jumps are too low”, you'd have to play again to know whether the AI fixed it. This step turns it into something a program can check. Every check after that judges by it, so the problem can't come back.

1. **Sorting** (AI, usually 1 call, 4 at most): the AI looks at the version you just played and turns each sentence into one of these. It only has read-only tools and can't change anything.

   | Type | Example | Where it goes |
   |---|---|---|
   | Acceptance scenario | “Jumps are too low” → the highest point of a jump is at least 2 meters | `acceptance/<name>.gd` |
   | Visual checklist | “The score is covered” → the score at the top left is fully visible | `checks/visual-checklist.md`, and one more screenshot in `shots.json` if needed |
   | This round's task | “The controls feel odd”: can't be measured, you check it next time you play | Only in `TASK.md` |
   | Model notes | “The tower is too fat” | `models/<name>/human-feedback.md` |
   | Question for you | It isn't clear, or conflicts with an existing check | Nowhere. Press “Answer”, add a sentence and sort again |

2. **Trying them out** (the tool, no AI): each scenario runs twice on the version you just played, and you see what was measured.
   - **Not passed now**: it catches the problem you described. That's what you want.
   - **Already passes**: it doesn't catch the problem. Usually the number is too loose. Change it and try again.
   - **Doesn't run, or two runs gave different results**: the AI writes it once more. If that doesn't help, it can't be used.
3. **You confirm**: tick them one by one under “Confirm the checks” on the “Overview” page. You can change the numbers (then press “Try again with the new numbers” first) and look at the code. If one replaces an old check, you see both. Nothing in the acceptance checks changes until you press “Confirm”.
4. **Adding them**: the tool writes them all at once and makes one commit in the game folder. If anything fails, everything is put back. The first three types are also listed in the playtest notes section of `TASK.md` (replaced the next time you confirm). What was there before is saved in `workspace/feedback-<time>/before/`.
5. Then “Write code” builds on the version you kept. When a new version passes, “Play” lists each thing you said last time, so you can see whether it was fixed.

```
python orchestrator.py feedback                              # sort and try out (without --note, uses the notes saved in the app)
python orchestrator.py feedback try --numbers "1.min_height=2.5"   # change a number in no. 1 and try again
python orchestrator.py feedback apply --pick 1,3             # add no. 1 and no. 3 to the acceptance checks
```

Trying them out only proves that the current version doesn't pass. It doesn't guarantee that the check measures what you meant. Look at whether the measured numbers make sense before you confirm.

### The plan: split a big game into small tasks, one at a time

When a game gets big and the AI does everything in one go, you often find out late that something early on was wrong. The plan splits the game into small tasks: the AI does one, it is checked automatically, and the next one starts only after you've played it and said it's fine.

**You don't have to use it.** “② Code” has two ways at the top. Once you choose, only what that way needs is shown. You can switch any time without losing anything:

| Way | Good for | Where the current task is |
|---|---|---|
| Follow a plan | Bigger games | The task in the plan whose turn it is. `TASK.md` isn't used, so the page doesn't show it |
| All at once | Small games | The project's `TASK.md`, written on the same page. Older projects without a plan are already this kind, nothing to change |

1. **Make the plan.** In “② Code” choose “Follow a plan”, then one of three ways:
   - Write down your idea and let the AI split it into tasks (uses AI, 1–2 calls).
   - Import a `.md` or `.txt` you wrote and let the AI sort it (uses AI, 1–2 calls). The tool's own `plan.json` can be imported as it is, without AI.
   - Start from an empty one and fill it in yourself (no AI).
2. **Check it, fix it, confirm it.** Every code task needs all five of these (for model tasks, see [below](#putting-models-in-the-plan)):

   | Box | Meaning |
   |---|---|
   | What to do | One thing per line |
   | What not to do | Things the AI might add on its own |
   | How we know it's done | One per line, ideally with numbers |
   | Files it may touch | If the AI changes any other file, the program blocks it. Write `systems/crab/` for a whole folder, `main.gd` for one file |
   | Tests to include | Test files the AI has to write, you only pick the names. Once the task is done they run every time, to catch later tasks breaking it |

   Nothing follows the plan before you press “Confirm plan”. You can still change it afterwards, then confirm again. The AI can't change the plan: changes are undone and that round doesn't pass.
3. **Press “Do this task”.** The AI gets only this one task. It has to pass the same checks as “Write code”, plus two more: no files changed that the plan doesn't list, and the tests it had to include are there and really contain tests.
4. **Play it, then decide.** Once it passes, everything stops and waits for you. You have to open the game before you can keep it:
   - **Good, keep it, this task is done**: only now can the next one start. Its tests are locked from here on and the AI can't change them.
   - **Mostly fine, change what I wrote**: this version goes into your game, and the same task continues with your notes.
   - **Discard this version, start over**: your game stays as it was, and the task is redone with your notes.
   - For the last two, first write what's wrong. Neither starts until you press the button.
5. **When everything is done**, release any models that aren't released yet, then assemble and export. You can't assemble while a task is waiting for you to play it.

```
python orchestrator.py plan draft --idea "a crab fights sand fleas on a beach"   # the AI splits it into tasks (a draft)
python orchestrator.py plan import my-plan.md --ai          # import your own, sorted by the AI
python orchestrator.py plan import plan.json                # import the tool's own format, no AI
python orchestrator.py plan                                 # see the plan, how far it is and what's next
python orchestrator.py plan confirm                         # confirm the plan, no AI
python orchestrator.py plan next                            # do the next task (--dry-run for a dry run)
python orchestrator.py plan next --note "3 metres per second is fast enough"   # when stuck: say what to change and try again
python orchestrator.py plan stop                            # put the plan on hold; plan resume follows it again
```

#### Putting models in the plan

You don't have to: models can be made under “① Models” at any time, whatever the plan says. To line them up with the gameplay, press “+ Add a model task” and use “Move up” and “Move down” to decide what comes first.

- Fill in the model's name (such as `crab`) and what it should look like. The model doesn't have to exist yet.
- **Later tasks wait until it's released**: when ticked, the plan stops here until the model is released. When not ticked, later tasks can go on at the same time.
- Make the model the usual way. Once it has passed its checks, you've looked at it and released it, and the game is set to use it, the task is done automatically. Neither the AI nor the plan can declare it done.
- If you withdraw the release or change the contract later, it's no longer done. A code task that has already started isn't affected: you can finish and keep it first.
- List each model only once.

**When it gets stuck, it stops instead of forcing its way.** It stops and says why when the rounds run out, when several rounds make no progress, or when the AI says you need to decide something. Doing it again as it is will most likely end the same way, so first write what to change, or make the task clearer or smaller. To try again with nothing changed, add `--again`. It carries on from where it stopped; add `--fresh` to start over. After a task has been sent back 3 times, it suggests that you stop and think again.

Also good to know:
- A finished task can't be changed or deleted. To change that feature, add a new task.
- If a later task really has to change an earlier test, list that file under its “Tests to include” as well. You are told about it before you confirm.
- Each stage can have a question to answer after playing, such as “Is walking sideways fun?”. You are reminded of it at the last task of the stage, but it never blocks you.
- While the plan is on hold (with a single plan, that means choosing “All at once”), “Write code” goes by `TASK.md`. The plan and your progress are kept.
- When you swap the plan (`--replace`), finished tasks always stay, and a copy of the old plan is kept in `workspace/plan-<time>/`.
- For the format, see [conventions.md](conventions.md#the-plan-planjson).

#### Splitting the game into several plans

When the game gets bigger, you can split it into parts with one plan each, such as "Main game", "Stacking" and "Enemies". Each is built and played on its own, and they are combined only after you say they are good. **You don't have to split**: it is only worth it for parts that can be played on their own. Very small parts just cost more time.

1. **The first plan is the main game**: the place, the player, the camera. Your existing plan stays as it is, and you don't need to confirm it again.
2. In "② Code", click "+ Add a plan" at the end of the row of plans and enter a name and an ID (lowercase letters and digits, such as `stack`; it can't be changed later). A plan added by mistake can be removed as long as none of its tasks is finished.
3. Click a plan's card to switch to it. The tasks, confirming and starting below only concern that plan. Each plan is confirmed separately.
4. For plans other than the main game, the first task builds its **playground**: a small scene with only this part in it. That is what opens when you click "Play".
5. Still only one version waits for you at a time. Until you keep it or send it back, no other plan's task can start.

The program blocks these, instead of only telling the AI:
- A file belongs to one plan only. If the AI changes another plan's file, it is restored and the round doesn't pass.
- Only tasks of the main game, and combining, can change the main scene.
- The input settings (`project.godot`) and the text table (`texts/texts.csv`) are shared. A plan can only add entries that start with its own ID, and can't touch the others.
- Work on any plan reruns the finished tests of every plan.

```
python orchestrator.py plan                                            # with several plans, shows how far each one is
python orchestrator.py plan draft --plan stack --idea "stack trash into a tower"   # a new ID adds a plan
python orchestrator.py plan confirm --plan stack
python orchestrator.py plan next --plan stack                          # code needs --plan too
python orchestrator.py plan next --plan main                           # main is the main game
python orchestrator.py plan drop --plan stack                          # remove one added by mistake
```

With only one plan, you never need `--plan`.

**Where two plans connect is called an agreement.** For example, the enemies need to know how tall the tower is: "Stacking" agrees to offer a tower that can say how many layers it has, and "Enemies" says it needs it. The AI drafts agreements when it splits the plan. Confirming the plan confirms them, and the AI can't change them afterwards. You can see them in "② Code" under "Agreements with other plans".

- Until the tower is built, the enemies' playground uses a simple **stand-in**, so either part can go first. Once you keep the real tower, the enemies' playground opens with the real one.
- The program checks that both the real one and the stand-ins have the agreed methods and signals, then runs the same small test on each to make sure they behave the same.
- Parts can't use each other's code directly, and playgrounds and stand-ins can't appear in the real game.
- Keep agreements few. When the same one is changed for the third time, the tool points out that the two parts may be hard to separate and are better as one plan.

**Combining: joining finished parts to the game.** On "③ Assemble", tick the parts to join this time, check and confirm **what to test once they are combined**, and start.

- You can only tick parts whose tasks are all finished, played and kept. You don't have to wait for everything: **you can join some parts first**. A part that needs another one has to be joined with it.
- What to test is listed in plain words, such as "with 3 things on its back, the crab can still hit the shrimp". You can edit, delete and add items. **You can only start after pressing "Confirm this list"**, and any change needs confirming again. Each part and each agreement keeps at least one item. The AI then writes one test per item. It can't change the list, and the check fails if a test is missing or doesn't quote its item. Whether a test really measures the item is judged by the reviewing AI, and in the end by you playing it. The list is stored in `plan-scenes.json` in the project.
- Models that aren't released yet are shown as boxes, and the combined version says how many there are. Exporting still needs every model released and one more combination that passes.
- The AI only connects the parts: it can only change the main scene and add the tests you confirmed. Changes to a part's own code are restored. Only when everything passes with boxes but fails with the real models can it change the code, as in a normal assembly.
- If two parts use the same key, you are told before anything starts. If that is intended, tick "They are meant to use the same key".
- When it fails, the report says where the problem is more likely to be: if a part's own tests fail, go back to that plan; if each part passes and only the combination breaks, it is how they are connected.
- When it passes, play it and choose to keep it, change more or reject it. For changes you can say where the problem is: choosing a plan adds a "Fix" task there, which is only done after you check and confirm it; choosing "How the parts connect" uses your notes the next time you combine.

```
python orchestrator.py plan scenes --plan foe                                    # see what will be tested; add a .json file to replace it with yours
python orchestrator.py plan scenes --plan foe --confirm                          # confirm the list
python orchestrator.py run --plans stack,foe                                     # join these two; --plans main only checks the current game
python orchestrator.py playtest change --note "Layer 4 shakes" --back stack      # keep it, and add a fix task to "stack"
```

## 5. Stage three: assemble (with released models)

```
python orchestrator.py run
```

- Before it starts, it checks that all models in use are released and their contracts haven't changed since, and that the code on your current branch is the version that passed the code checks (if it isn't merged yet, you're told which branch to merge), with no changes to code or contracts since. If anything is off, it doesn't start and says why. A pass from a dry run doesn't count, unless this is a dry run too.
- Round 1 checks without calling the game AI: are the models the released ones → with blocks → with real models. If that passes, it's done. Only if it doesn't does the AI change the code.
- If it passes with blocks but not with real models, the report says “It doesn't fit together”. Usually the code was written around the shape of the blocks.

For both `code` and `run`:
- If the game folder doesn't use git yet, `git init` is run and the current files are saved as the first version (branch `main`).
- If the game folder has uncommitted changes, it doesn't start and lists the files. Commit them yourself first. The tool doesn't do it for you.
- It remembers your own branch (such as `main`) and makes a new one for the AI, `auto/code-<time>` for writing code or `auto/<time>` for assembling, with one commit per round. **Your own branch isn't touched.**
- At the end you're switched back to your own branch, whether it passed, failed, stopped with an error or you pressed Ctrl+C in a terminal. The AI's changes stay in `auto/<time>`.
- “Stop” in the app ends it by force, so there's no time to switch back, and the game folder stays on `auto/<time>` for now. The next time you start, the tool notices this, saves the leftover changes in that `auto/` branch, switches back to your own branch and only then begins.
- A forced stop also leaves no time to restore protected files the AI changed in that round (see protection in [rules.md](rules.md)). After “Stop” in the app they are restored right away from the snapshot on disk, and “History” lists which ones. If the window was closed or the computer crashed, they are restored the next time anything is started. The versions before restoring are kept in `projects/.protect/recovered-<time>/`, in case you had made those changes yourself after stopping.
- When it's done, read `workspace/<time>/REPORT.md` (`workspace/code-<time>/` for writing code), then use “Play” as above. Keep it only if you're happy.

### Sounds

Use the “Sounds” page of the app. The steps for each sound: **add it to the list → add a sound file → automatic check → you listen → release**. Code doesn't have to wait, because sounds that aren't released yet are replaced by a short beep. They only have to be released before you assemble.

- **Where the file comes from**:
  - **Made by the tool** (short sounds only): choose a kind (jump, score, button, hurt, explosion, shoot, level up) and listen to 5 at once. If you don't like them, press “Make 5 more”. They sound like retro games and need no AI and no outside assets. The list remembers the kind and number, and the same number always gives the same file.
  - **Your own file**: WAV, OGG or MP3, at most 30 MB. WAV is best for short sounds, OGG for music.
- **Source and license**: for downloaded sounds, fill in the title, web address, license and date, plus the author if the license requires credit. Only CC0, CC BY and OGA-BY are accepted. Non-commercial (NC), share-alike (SA), GPL and unknown sources aren't. The tool can only check that they are filled in, not whether the site is telling the truth.
  [Kenney](https://kenney.nl/assets) (CC0) is a good place to start. On [Freesound](https://freesound.org/) and [OpenGameArt](https://opengameart.org/) every file has its own license, so check each one.
- **The check** (uses Godot, no AI): the file can be read, isn't silent, isn't distorted, has no long gap at the start and has a sensible length (up to 15 seconds for short sounds, 2 seconds to 15 minutes for music). **Whether it sounds good and has the right volume is for you to hear**, also while you play.
- **Release**: the game only uses released sounds. If you replace a file later, it has to be checked, heard and released again. The old file is moved to `sounds/_old/`, never deleted.
- The AI that writes code may only play sounds from the list. A wrong name, a sound on the list that isn't used, or playing sounds without `Sounds` all mean it doesn't pass.
- What has to run again after a change:

  | You changed | Run again |
  |---|---|
  | Name, kind, loop | Write code, assemble |
  | Volume, or a new file you released | Assemble |
  | Description, source | Nothing |

**Old projects** (created before this feature) aren't affected. To use it, press “Add sounds” on the “Sounds” page (or run `python orchestrator.py sound setup`). The game gets `core/sounds.gd`, `assets/audio/sounds.json` and one line in `project.godot`, `checks/arch_check.py` allows `Sounds`, and it's saved as one commit. If you changed `arch_check.py` and the tool doesn't know where to add it, it stops, tells you which line to add and changes nothing. `prompt.md` isn't changed automatically, so add Sounds to its “Code structure” section yourself.

```
python orchestrator.py sound list                            # status of every sound
python orchestrator.py sound synth jump --recipe jump --seed 3   # make one
python orchestrator.py sound check jump                      # check it
python orchestrator.py sound release jump                    # release it once you've listened to it
```

### Export an .exe

```
python orchestrator.py export
```

- The first time, download Godot's export templates: in Godot, “Editor > Manage Export Templates”. They must be the same version as your Godot.
- Only a version that passed the assembly checks (`run`), with no changes to code, contracts or models since, can be exported. Uncommitted changes in the game folder stop it as well.
- It exports in a temporary copy and opens the program once (also on the hidden desktop, and it closes by itself after a few seconds). It only counts if `BOOT_OK` is printed and there are no errors.
- `CREDITS.txt` is placed next to it, with the sources and licenses of sounds and model assets (`inputs/SOURCES.md`) and the license texts of Godot and its components. Include it when you give the game to others. The tool doesn't know about pictures and fonts you put into the game yourself, so add those.
- You'll find the result at `build/<time>/<project>.exe` in the game folder, as a single file. Each export gets a new folder and never overwrites an old one. Tests, acceptance scenarios and GUT aren't included, and neither are models that are no longer in `uses_models`.
- To change the icon, version and so on, edit `export_presets.cfg` with Godot. The preset must keep the name `Windows Desktop`, and `test/*, acceptance/*, addons/gut/*` must stay in `exclude_filter`.

## 6. When assembly finds a problem in a model

In the JSON at the end of a review, every defect has a `target`, which is `"遊戲"` (game) or `"模型"` (model). If there is one with `"target": "模型", "model": "axe"` and high or medium severity, the tool:

1. writes the defect to `models/axe/reopen.md`
2. withdraws the release of axe (`release.revoked.*.json`)
3. stops work on the game, with the state `blocked_on_model` in the report

Then run `model axe` again (the developer sees the defects in round 1, and the file is renamed to `reopen.done.*` once it passes), release it with `release axe`, and work on the game again.

To withdraw a release yourself: `python orchestrator.py unrelease axe`. The version number carries on when you release it again.

## 7. Your own models and games

- A new model: press “New model” in the app and write `spec.md` and `spec.json` (what the program checks, and the camera angles). The names of models used by the game must be in `uses_models` in `flow.config.json` (you can tick this when you create the model). All of them have to be released before assembling.
- A new game: create a project (see section 0). Every game has its own settings, models and records.
- What games and models have to follow, and the format of the screenshot list `shots.json`, are in [conventions.md](conventions.md).

## 8. After changing the tool: run the automatic tests

After changing `orchestrator.py`, `update.py`, `gates/`, `gui/`, `lang/` or `install.ps1`, run the tests to make sure nothing that worked before is broken:

```
.venv/Scripts/python.exe tests/run_tests.py              # all of them
.venv/Scripts/python.exe tests/run_tests.py lock gates   # only tests/test_lock.py and tests/test_gates.py
```

The Godot windows used by the checks don't appear on your screen. The groups `play` and `window` open a visible game window a few times, which closes by itself after a few seconds. The app's page is tested in the background with Edge, which is part of Windows. The app window (the group `app`) really opens, so you'll see it flash a few times and hear a bit of the startup animation.

- Each group (`tests/test_*.py`) makes its own copy of the tool in the system's temporary files and runs the real workflow with a fake claude (`tests/fake_claude.py`). **The real Claude isn't called, your subscription isn't used, and your real projects and games aren't touched.** The environment variable `JOBS` sets how many groups run at once (3 by default).
- Each group prints `PASS` or `FAIL` and lists what didn't pass. The last line is the summary.
- If everything passes, the copies are deleted. If something fails, they are kept and you're told where they are.
- The groups `install` and `update` use a pretend computer and pretend downloads and never touch your real software. `install` opens the setup window and clicks through it by itself, so just ignore it. Set the environment variable `FORGE_SHOTS=<folder>` to save a screenshot of every page.
- The group `language` checks that every sentence is translated, that `{…}` parts match and that the checks give the same result in every language.
- The tests run in Chinese and compare Chinese messages. If you change behavior **on purpose**, change the test as well, or it will fail.
