# Folders and conventions

[繁體中文](../conventions.md) · **English**

## Folders

There are two parts: **the tool itself** (under version control, updated through “Tool version” in the app or `git pull`) and **your projects** (`projects/`, not under version control and never touched by updates).

```
iciici-forge/                   ← the tool itself (called game-dev-flow if downloaded earlier)
├── README.md, README.en.md
├── CLAUDE.md                   ← instructions for an AI running the tool: read automatically when you open Claude Code here, but not by the AI the tool calls
├── docs/                       ← these guides, in Chinese; docs/en/ has the English ones
├── lang/                       ← one file per language besides Chinese (en.json); see usage.md for adding one
├── orchestrator.py             ← the coordinator (every command starts here)
├── install.bat, install.ps1    ← the setup window; also finds the software on your computer. Running it again repairs an installed copy
├── update.py                   ← installs software, updates, goes back (see install.md); also lets the tool find the chosen Godot, Blender, GUT, Git and Claude Code
├── release.json                ← the tool's version, where updates come from, which software versions are needed and where they are downloaded
├── CHANGELOG.md                ← what changed in each version, shown in the app
├── .github/workflows/release.yml ← releasing: installs and tests on a fresh Windows, then creates a draft
├── .update/                    ← used for updates: the previous version and files you changed (kept/). Not under version control
├── gui.bat                     ← double-click to open the app in your browser (the desktop shortcut opens the app window, see usage.md)
├── gui.ps1                     ← the same for PowerShell (right-click “Run with PowerShell”, or .\gui.ps1)
├── gui/                        ← the app (server.py local server, index.html page, app.py window, map3d.js 3D map, vendor/ code by others, brand/ logo, icon, startup animation and font; the look is described in ui-design.md)
├── requirements.txt            ← Python packages needed (only for the app window)
├── tests/                      ← automatic tests for the tool (run_tests.py runs them all, test_*.py one group each, words.py checks translations, fixtures/ a sample tower and small game, fake_claude.py a pretend claude)
├── docs/images/                ← pictures for the guides, sources and licenses in SOURCES.md
├── gates/
│   ├── model_gate.py           ← model checks (scans the script → Blender export → Godot measures and takes screenshots); also opens the viewer
│   ├── model_steps.py          ← rules for the optional steps (which ones there are and how they combine)
│   ├── glb.py                  ← reads .glb files directly (images, skeleton, animations)
│   ├── godot_common.py         ← runs Godot and decides whether it passed
│   ├── aside.py                ← opens the windows used by checks and screenshots on a hidden desktop, out of your way
│   ├── language.py             ← languages: every text shown to people goes through T() in here
│   ├── import_model.py         ← turns outside model files into the .blend the tool uses
│   ├── person.py               ← creates people with MPFB (see characters.md)
│   ├── blender/                ← the parts that run inside Blender: export_model.py checks and exports the .glb; import_model.py, person.py, high.py, fewer.py, check_high.py and bake_mark.py handle importing, people, detailed models, reducing faces, comparing and finding unbaked areas
│   ├── godot_lab/              ← the model viewer (a Godot project)
│   ├── game_gate.py            ← code checks and assembly checks (startup, compiling, unit tests, scenario tests, screenshots)
│   ├── try_gate.py             ← tries out scenarios made from your playtest notes (only reports, doesn't decide)
│   ├── sound_gate.py, sound_probe.gd  ← sound file checks (Godot measures length, volume, distortion and silence at the start)
│   ├── synth.py                ← makes short sounds
│   ├── find_model.py           ← searches asset sites for ready-made models and checks licenses (which sites and licenses are allowed is written here)
│   ├── godot_licenses.gd       ← gets Godot's license texts when exporting
│   ├── export_gate.py          ← exports the .exe and opens it once
│   └── guard.py                ← the file guard (a hook): blocks the AI developer before it changes files it may not change, or writes files through git commands
├── agents/                     ← instructions for each AI role, in Chinese (built in and updated with the tool; read-only in the app)
│   ├── model-dev.md, motion-dev.md, reviewer-model-visual.md      ← for making models
│   ├── model-steps.md          ← how to do each optional step; only the ticked ones are given to the model developer
│   ├── model-styles.md, model-character.md ← how to make and review each style and characters; only what was chosen is given
│   ├── dev.md, reviewer-visual.md, reviewer-code.md ← for the game
│   ├── feedback.md             ← turns playtest notes into checks
│   ├── planner.md              ← splits an idea or a plan you wrote into small tasks
│   └── finder.md               ← thinks of keywords and picks results when searching for models
├── templates/                  ← templates for new projects: flow.config.json, TASK.md, prompt.md, human-feedback.md, checks/, sounds/, game/ (a minimal Godot game)
│                                  en/ has the English versions. Settings missing from your file use the values here
│
└── projects/                   ← your projects, one folder per game (not under the tool's version control)
    ├── .current                ← name of the current project (changed by the menu in the app and the command use)
    ├── .registry.json          ← where projects in other locations are (only if created with --path)
    ├── .lock                   ← the job lock, only there while something is running
    ├── .protect/               ← protection snapshots, and versions saved before restoring (recovered-<time>/)
    ├── _備份/                  ← backups from before a project moved to a new Godot or Blender, one .zip each time. Delete the ones you don't need
    ├── .jobs/, .work/          ← only when several jobs run at once: a record of each job and the copies the AI works on, cleaned up automatically
    └── <project>/
        ├── engine.json         ← which versions of Godot, Blender and GUT this project uses. Written by the tool, don't change it
        ├── flow.config.json    ← settings for this game
        ├── prompt.md / TASK.md / human-feedback.md   ← design document / this round's task / your notes
        ├── plan.json           ← (optional) the plan: small tasks, only used once you confirm them
        ├── plans/<ID>.json     ← (optional) when the game is split into several plans, the second and later ones
        ├── plan-scenes.json        ← (optional) what to test once plans are combined; assembling starts only after you confirm it
        ├── checks/
        │   ├── model-checklist.md   ← checklist shared by all models of this game
        │   ├── visual-checklist.md  ← the game's checklist, which only grows
        │   ├── basics_check.py      ← the basics check (run through extra_checks): fixed text, missing translations, actions without a gamepad button, files saved without SaveFile; the rules are in RULES at the top. Projects created earlier don't have it
        │   └── arch_check.py        ← the structure check (run through extra_checks): which layer may use which, circular use, Autoloads, how models are used; the rules are in RULES at the top
        ├── agents.local/       ← (optional) your own AI instructions: a file with the same name replaces the one in agents/ (except model-styles.md, which only replaces sections with the same ID);
        │                          when an update improves the original, yours doesn't change with it
        ├── models/
        │   ├── <name>/         ← created with “New model” in the app, one folder per model:
        │   │     build_model.py ←  if source is script: the script that builds the model in Blender, the only file the AI changes (the AI creates it in round 1)
        │   │     source.blend  ←   if source is manual: the file you made in Blender
        │   │     spec.md       ←   the spec in words (what it looks like, which way it faces, what isn't allowed)
        │   │     spec.json     ←   what the program checks, and the camera angles (the template has 6: both sides, top, front, diagonal, back)
        │   │     checklist.md  ←   checklist for this model only, which only grows
        │   │     human-feedback.md  ← your notes on this model (created the first time you edit it in the app)
        │   │     ref*.png/jpg/webp ← (optional) reference pictures for the developer and the visual reviewer in every round; up to 4, at most 5 MB each
        │   │     motion.py or motion.blend  ← only with a skeleton or animation: stage two, a script by the AI or made by you in Blender
        │   │     inputs/       ← (optional) pictures from you or from assets, and SOURCES.md (source, author, license); _old/ holds replaced ones
        │   │     controls.json ←   (optional) controls in the viewer: whether the player controls it, and which animation goes with which control
        │   │     reopen.md     ←   (created automatically when the game stage sends the model back)
        │   └── _released/<name>/    ← released models: model.glb, spec.md and spec.json (as they were when released), release.json (version, sha256), history.jsonl
        ├── sounds/             ← only in projects with sounds: sounds.json (list, sources, licenses), <name>.wav/ogg/mp3, _released/ (released), _old/ (replaced files)
        ├── <game folder>/      ← your Godot project (named when you create the project, game by default; project_dir in the settings), with its own git
        │     main.gd, core/, entities/, systems/, ui/, test/   ← written by the AI
        │     texts/texts.csv                             ← language table: the text players see. Written by the AI, and you can edit it in Excel (save as “CSV UTF-8”)
        │     assets/fonts/                               ← which font each language uses
        │     shots.json, acceptance/                     ← your acceptance checks, the AI can't change them
        │     export_presets.cfg                          ← export settings, the AI can't change them
        │     build/<time>/                               ← exported programs (not in git)
        │     core/models.gd, core/model_slot.gd, core/test_driver.gd, core/sounds.gd, addons/gut/, assets/models/, assets/audio/   ← provided by the tool, the AI can't change them
        └── workspace/          ← created automatically while running
            ├── model-<name>-<time>/  ← making a model: messages/, snapshots/ (build_model.py from each round), shots/ (screenshots and that round's model.glb), REPORT.md
            ├── code-<time>/    ← writing code: messages/, shots/, removed/ (files the AI wasn't allowed to add), REPORT.md
            ├── <time>/         ← assembling: the same; shots/r01-placeholder/ has the screenshots with blocks
            ├── sound-checks.json ← the latest check result of each sound file
            ├── feedback-<time>/ ← playtest notes: status.json (the drafts and your decisions), try/ (trial records), before/ (the acceptance checks before the change), REPORT.md
            ├── find-<time>/    ← searching for models: status.json (results), previews/ (pictures), REPORT.md
            ├── plan-<time>/    ← making or importing a plan: plan.json (the draft), the plan it replaced, messages/, REPORT.md
            ├── plan-progress.json ← how far the plan is and what you said, written by the tool, don't change it
            ├── plan-progress-<ID>.json, plan-joined.json ← with several plans: progress of the others, and which ones are joined to the game, written by the tool, don't change them
            ├── export-<time>/  ← exporting: export.log, run.log, export-result.json
            ├── queue-<time>/   ← a model queue: status.json, REPORT.md (summary)
            ├── code-approved.json, game-approved.json  ← which code, contracts and models passed last
            └── lab/<name>/     ← models exported on the spot by the command lab (only used before they pass)
```

Paths in the settings (`project_dir`, `shots_spec`, `models_dir`) are relative to the project folder.

## Conventions for models

Each model has one source file, set by `source` in `spec.json`:

| `source` | Source file | Made by | When to choose it |
|---|---|---|---|
| `script` (also if `source` is missing) | `build_model.py` | The AI, which keeps fixing it until it passes | The AI makes it from scratch, or rebuilds a detailed model with fewer faces |
| `manual` | `source.blend` | Ready-made, or made by you in Blender. The tool checks it once and never changes your file | You found a suitable model, adapted one, or want to make it yourself |

Choose by what the model needs. Neither is preferred, and one game can use both. Buildings, props and characters can use either one. What has been tried for characters in each style is in [characters.md](characters.md).

Both go through the same checks:

1. The unit is meters. Scale has to be applied (Ctrl+A > Scale in Blender). Every visible mesh needs a material.
2. Coordinates are Godot's, with Y up. **-Y in Blender becomes +Z in Godot.**
3. For collision, name the collision mesh `Hit-convcolonly`. It becomes an invisible collision shape after importing.
4. `build_model.py` needs a `build()`. It may not read or write files, go online or use outside assets, and random numbers need a fixed seed.

### spec.json

```json
{
  "name": "tower",
  "source": "script",
  "steps": {},
  "ground_y": 0,
  "contract": { "bbox_min": [-1, 0, -1], "bbox_max": [1, 4, 1], "collision": true, "tolerance": 0.05 },
  "checks": { "max_triangles": 500, "max_materials": 3 },
  "views": [ { "name": "1-iso", "dir": [1, 0.6, 1], "describe": "what this picture should show" } ]
}
```

| Field | Meaning |
|---|---|
| `steps` | Steps beyond the basic model, see “Optional steps” below. `{}` means the basic model only |
| `style` | Optional: this model's style, see “Style” below. If missing, none is set |
| `character` | Optional: `true` for a character (person or animal), see “Characters” below. If missing, it isn't one |
| `contract` | What **the game relies on**. If you change it, the model has to pass and be released again |
| `contract.bbox_min`, `bbox_max` | Two corners of the smallest box around the visible model, in meters. They set both the size and the position of the origin |
| `contract.collision` | Whether it has collision |
| `contract.tolerance` | Allowed difference in meters, 0.05 if missing |
| `ground_y` | Height of the floor in the viewer, 0 if missing |
| `checks` | Optional: `max_triangles`, `max_materials`, `max_meshes` |
| Limits for steps in `checks` | Optional, with the values in brackets if missing: `max_texture` image side length (1024), `max_uv_overlap` share of overlapping UVs (0.05), `max_uv_stretch` share of distorted faces (0.1), `max_bake_missing` share that wasn't baked (0.01), `uv_tiling` the pattern repeats on purpose (false; if true, overlap and leaving the image aren't checked) |
| `views` | The camera angles. **At least one is needed.** An empty list is stopped before work starts, because without screenshots there is nothing to review. If `dir`, `target` or `up` still has the template's 【】 or isn't 3 numbers, you're told which angle and which number |
| `views[].dir` | The direction it's seen from. Optional: `up` (which way is up in the picture), `target` (the point to look at), `dist` (distance in meters), `axes` and `human` (false hides the axes or the figure. The figure stands on the -x side and would block the view from there, so the default angles turn it off) |
| `views[].describe` | What this picture should show (the visual reviewer compares it) |

Write anything a box can't express, such as where the door or the handle is, in spec.md.

### Files you provide (inputs/)

If a step says `manual` or `asset`, put the files in `models/<name>/inputs/`. The tool loads them into Blender first. The AI's script uses them by name and can't read files itself.

- On the model's page in the app you can choose pictures and fill in source and license. They go into this folder and into `SOURCES.md`.
- Textures: png or jpg. Unless baking is ticked, every one of them has to be used.
- If you use someone else's assets (`asset`), write one row per file in `inputs/SOURCES.md`. **All four columns are needed**, or work can't start. They go into `CREDITS.txt` when the game is exported.

```
| File | Source (web address or where it came from) | Author | License |
|---|---|---|---|
| wood.png | https://… | author's name | CC0 |
```

- If you replace these files after the model passed, it has to pass again.

### Style

Each model has its own style. Choose it when you create the model in the app, or change it later in spec.json (`"style": "realistic"`). **If it's missing, no style is set**, and the text in spec.md counts. All older models work this way.

| ID | Name | What it looks like |
|---|---|---|
| `lowpoly` | Low-poly, plain colors | Clear edges and plain colors only, no images |
| `cartoon` | Hand-painted cartoon | Round, chubby shapes, bright colors, patterns like brush strokes |
| `realistic` | Realistic | Photos of real materials, with bumps, varying shine and small bevels |

The same crate in the three styles ([picture sources](../images/SOURCES.md)):

| Low-poly, plain colors | Hand-painted cartoon | Realistic |
|---|---|---|
| ![Low-poly crate](../images/style-lowpoly.jpg) | ![Cartoon crate](../images/style-cartoon.jpg) | ![Realistic crate](../images/style-realistic.jpg) |

These pictures are only for people. The AI doesn't get them, so your model won't be made to look like them.

- The model AI only gets instructions for the style you chose, and the reviewer only judges by that style. A low-poly model isn't criticized for not being realistic.
- A style **only affects how the model is made and reviewed**. It doesn't tick steps or change limits. When you choose one, the app suggests which steps go with it.
- **Adding your own**: write a section in `agents.local/model-styles.md` in your project, in the same format as [agents/model-styles.md](../../agents/model-styles.md): `## ID name`, then `### 建議` (suggestions), `### 做法` (how to make it) and `### 審查` (how to review it). `### 角色做法`, `### 角色審查`, `### 動作做法` and `### 動作審查` (the same for characters and animations) are optional. Keep these headings in Chinese, because the program looks for them. The text below can be in any language. If you use the ID of a built-in style, yours replaces it. Your own styles have no sample picture.
- Photos for realistic models (color, bumps, roughness) can be downloaded from [Poly Haven](https://polyhaven.com/textures) and [ambientCG](https://ambientcg.com). Everything on both sites is CC0. For bumps, choose the OpenGL format (often `nor_gl` in the file name).
- For models with animations, the AI that animates and the one that reviews the animation also learn how this style should move (a cartoon exaggerates and bounces, a realistic one moves less and has weight).

### Characters

Tick “This is a character” when you create the model, or write `"character": true` in spec.json. **If it's missing, nothing changes, and props never get instructions for characters.** For a character:

- The AI that makes the shape also gets [agents/model-character.md](../../agents/model-character.md) (how to divide the body, how to make hands and hair) and this style's notes for characters. The AI that animates learns how to add a skeleton and make it walk.
- The visual reviewer also gets rules for characters (proportions, face, gaps at the joints, whether the knees bend when walking).
- When you create it in the app, limits such as the triangle limit start higher, collision is off (the game usually adds a capsule) and there is one more camera angle close to the face.

The AI can make low-poly and cartoon characters from scratch. **For realistic people we don't recommend that.** Create them from ready-made human assets first, then let the AI clean them up and animate them. How to do it, and what has and hasn't worked, is in [characters.md](characters.md).

### Optional steps

Tick them when you create a model, or change them later under `steps` in spec.json, written as “step: who does it”:

```json
"steps": { "uv": "script", "texture": "asset" }
```

| Step | Name | Rules |
|---|---|---|
| `high` | Detailed model | Needs Retopology or Baking too, or the details can't get into the game. Made by you by default |
| `retopo` | Retopology | Needs Detailed model too, and a limit in `checks.max_triangles` |
| `uv` | UV unwrap | |
| `bake` | Baking | Needs UV unwrap too |
| `texture` | Textures | Needs UV unwrap too |
| `rig` | Skeleton | |
| `anim` | Animation | Works without a skeleton, for example for a door that opens |

| Who | Meaning |
|---|---|
| `script` | The AI writes a script |
| `manual` | You do it |
| `asset` | A ready-made asset |

- If `source` is `manual`, you make everything in `source.blend`, so only `manual` or `asset` can be used.
- Combinations that don't work are stopped before work starts, without calling the AI.
- **Doing a step that isn't ticked doesn't pass either**: images without Textures or Baking, bones without Skeleton, animations without Animation.
- What is checked for UV unwrap, baking and textures: every face has UVs, none leave the image, overlap or are stretched too much; images are within the size limit and not blank, and nothing was left unbaked (before baking, the tool fills the image with a fixed mark, and wherever the mark is still there afterwards wasn't baked, so painting a base color first doesn't hide it). With UV unwrap there is one more screenshot with a checkerboard (`uv-checker`) for you and the reviewer.
- For the skeleton and animation checks, see “Models that move” below.
- Patterns made with Blender nodes (noise, waves, gradients…) are lost when exporting. Bake them to an image first, or it won't pass.
- **Old specs without `steps` are checked the original way**, and their passes and releases stay valid. Adding `steps` to an old model changes its spec, so it has to pass and be released again.

### Detailed model and retopology

A detailed model has a lot of detail and is only used for baking and comparing. **It isn't put into the game.** The game uses the low-poly model, with the bumps coming from an image.

- **From you or from assets**: save it as `models/<name>/inputs/high.blend`. Every mesh in that file counts as part of the detailed model. For assets, write source and license in `SOURCES.md` as usual. For other formats (`.obj`, `.fbx`, `.glb`), use “Import a model” with “Too detailed, make a version with fewer faces” and “Let the AI rebuild the surface”, and the file is converted and put there for you. See [usage.md](usage.md#2-stage-one-make-a-model).
- The detailed model has to have the size and position in the contract (with its bottom on the floor). The tool opens it before work starts, and if it doesn't match, it stops without calling the AI.
- **Made by the AI** (`script`): only suitable for regular bumps such as wood grain or stone.
- With `source` set to `manual`, both are in `source.blend`, and names of the detailed objects start with `High-`, for example `High-rock`.

What is checked (measured in a separate, clean Blender that the modeling script can't influence):

| What is checked | Limit (in `checks`, only you can change it) |
|---|---|
| The detailed model has at least 4 times as many faces as the low-poly one (this also catches a detailed model that ended up in the exported file) | |
| Between the two surfaces, 95% of the faces visible from outside differ by no more than this share of the longest side | `max_high_distance`, 0.03 if missing |
| At most this share of the places that should have bumps came out flat, or was baked from the back side (40000 points are measured) | `max_high_missing`, 0.05 if missing |

The program decides what is visible from outside: it looks in all directions from that point of the surface, and it counts as visible if at least 1% of them aren't blocked. The inside of a closed barrel, faces buried in other parts and the depths of gaps don't count. The inside of open things like bowls and cups does. The bottom of a very deep bottle (deeper than about 5 times the radius of its opening) may not count, so look at the screenshots.

There is also a screenshot `high.png`: the detailed model on the left and the low-poly one on the right, both in gray (only their bump images are kept), for you and the reviewer to compare.

**Very large files**: a `.blend` over 32 MB isn't copied in full while the AI works. It is locked and only its fingerprint is saved, so you can't save it in Blender until that round is over. If the folder is in OneDrive, large files are uploaded too.

### Models that move

With a skeleton or animation ticked, the work has two stages:

1. **Shape**: made as usual until it passes, then fixed.
2. **Animation**: the AI writes `motion.py`, or the tool waits for your `motion.blend`. If the animation doesn't pass, only the animation is redone. The shape isn't made or reviewed again.

The animations are listed in the contract, and **the game's code follows it**. If you change it, both sides have to pass again:

```json
"contract": {
  "animations": {
    "walk": { "loop": true, "seconds": [0.8, 1.2] },
    "wave": { "loop": false, "seconds": [1.0, 2.0] }
  }
}
```

- Names use English letters, digits and underscores, and can't start or end with `loop` or `cycle`. `loop` says whether it repeats, `seconds` is the shortest and longest length.
- Describe each animation in `spec.md` under `## Motion` (`## 動作` works as well). **If you only change this section, or only write notes under `## Motion` in `human-feedback.md`, the shape isn't redone.**
- To look at the shape before deciding on the animation, add `"pause_after_shape": true` at the top level of spec.json.
- `manual` (you animate it): once the shape passes, the report says which `shape.blend` to open. Save your work as `models/<name>/motion.blend` and run it again. Don't change the shape, the materials or the position at rest.
- To fix the weights yourself after the AI added a skeleton: open `workspace/model-<name>-<time>/shots/r<last round>/motion.blend` from that run in Blender, fix it, save it as `models/<name>/motion.blend`, change `rig` and `anim` to `manual` and run it again. The shape isn't redone.
- If the source is `source.blend`, skeleton and animations are in the same file and checked together.
- For characters that walk, we suggest `"collision": false`. A collision shape in the model doesn't move with it, so the game should add collision using the size in the contract.

### Characters the player controls (controls.json)

`models/<name>/controls.json` tells the viewer whether the player controls this model, and which animation goes with which control. Normally you just answer “Does the player control this character?” on the model's page. Without this file, or if `player` isn't `true`, the viewer only lets you pick animations. Only the viewer reads it. It has nothing to do with the checks, releasing or the game.

```json
{
  "player": true,
  "idle": "idle", "forward": "walk_forward", "side": "walk_side",
  "speed": 5, "forward_pace": 1.2, "side_pace": 1.7,
  "face": "mouse",
  "buttons": [
    { "name": "Dash", "clips": ["slide_left", "slide_right"], "input": "dash", "travel": "side", "distance": 3, "cooldown": 2.5 },
    { "name": "Attack", "clips": ["swing_left", "swing_right"], "input": "attack" }
  ]
}
```

| Field | Meaning |
|---|---|
| `idle`, `forward` | The animations for standing and walking forward. Both are required. Walking backward plays `forward` in reverse |
| `side` | The animation for walking to its own left. Walking right plays it in reverse. Leave it out to use `forward` |
| `speed` | Full speed in meters per second. Leave it out to estimate it from the size of the model |
| `forward_pace`, `side_pace` | How many meters per second the walk matches at normal speed. When it walks faster, the animation plays faster too, up to 3 times, so the feet don't slide. Leave it out if full speed matches normal speed |
| `face` | `move`: faces where it walks (the default). `mouse`: faces where the mouse points (the right stick on a gamepad) |
| `buttons` | One entry per control. With two `clips`, each press switches to the other one. `input` is the name of the input action in the game's `project.godot`. If the game doesn't have it yet, a key is picked automatically |
| `key` | Instead of a control from the game, choose one yourself: `left` (left mouse button), `space`, `e`, `q`, `f` or `c` |
| `travel`, `distance` | How many meters the body moves during it: `forward`, `steer` (where it walks) or `side` (left or right: the first of the `clips` goes left, the second right). Without `distance`, it's 1.5 times the model's longest side |
| `cooldown` | Seconds before it can be used again. Leave it out for no limit |

Walking uses the game's `move_left`, `move_right`, `move_up` and `move_down`, and aiming uses `aim_left` and the other three. If the game doesn't have them, it's WASD, the arrow keys and the gamepad sticks. Animations the model doesn't have are skipped. Without `idle` or `forward`, the viewer says why and lets you pick animations instead.

### Checks on the animations

The program measures every frame (30 per second). If you set nothing, each limit is the model's longest side times the factor. To change one, write it in `checks.motion`, in meters. Only you can change these:

| Name | What is checked | Factor |
|---|---|---|
| `below_ground` | How far it may go below the floor | 0.035 |
| `loop_gap` | How much the start and end of a loop may differ (or one normal frame of movement) | 0.01 |
| `jump` | The largest movement between two frames | 0.2 |
| `outside` | How far it may leave the space it takes at rest | 0.75 |
| `stretch` | How much an edge on the surface may be stretched (large if weights are wrong or a hand sticks to the body) | 0.07 |

```json
"checks": { "max_bones": 80, "motion": { "below_ground": 0.05, "clips": { "dive": { "below_ground": 2 } } } }
```

It also checks that there are exactly the animations in the spec, that lengths and loops match, that something really moves, that every point follows a bone, that there aren't too many bones, and that **at rest the shape is exactly the one that passed**. Each animation gets a picture of 6 moments side by side, `anim-<animation>.png`. With a skeleton there is also `joints.png`, where the 6 bones with the most influence are each bent by 60 degrees to show whether the joints collapse.

In some downloaded characters the foot bone isn't attached under the lower leg (this happens when a foot controlled by IK is exported), so bending only the lower leg leaves the foot behind. The tool looks at the animations: if the foot follows the lower leg in every frame of every animation and their surfaces are connected, it moves the foot along when bending and says so in the result. The stretch limit stays the same. Without animations, or if the foot doesn't follow in one of them, it still doesn't pass.

The program can't see a hand going through the body or movement that looks unnatural. The reviewer looks for that in the picture series, and **at the end you should play the animations in the viewer with the number keys.**

## Conventions for games

1. When the main scene has started, it prints `BOOT_OK`. There must be no Godot error messages.
2. Everything random uses a fixed seed. Otherwise the screenshots differ each round.
3. Models only come from `core/models.gd`: put a `ModelSlot` node in a scene and fill in `model_name`, or use `Models.create("name")` in code. Play animations with `Models.play(node, "walk")`. To wait until one ends, write `await Models.play(node, "wave").animation_finished`. Blocks have empty animations with the same names and lengths. Read sizes from `Models.contracts["name"]` instead of copying them from the blocks.
4. Every new feature needs at least one test: a unit test `test/unit/test_*.gd` (GUT) or a scenario `test/scenarios/*.gd`.
5. The template for new projects already has full screen (`systems/screen.gd`): an exported game opens in full screen, F11 or the pause menu switches (Esc pauses, it does not leave full screen), and the window's maximize button enters it. It starts in a window when run from the editor, when you play it from the tool and for screenshots. Projects created earlier don't get this automatically.
6. To save things while the game runs, use `user://`, not the game folder. The template for new projects already has the groundwork for languages, gamepads and saving, see “Text, controls and saving” below.
7. Code is divided into layers as described under “Code structure” in `prompt.md` (`core/`, `entities/`, `systems/`, `ui/`, with `main.gd` only putting things together). `checks/arch_check.py` checks this. What a program can't judge, such as mixed responsibilities or copied code, is left to the code reviewer. There is no limit on file length. If you change the structure, change that section of `prompt.md` and `RULES` at the top of `arch_check.py` together.

### Text, controls and saving

The template for new projects already has these, and `checks/basics_check.py` checks them: breaking a rule fails the check. Projects created earlier aren't affected and don't get them automatically.

**Text**

- Everything the player can read is in `texts/texts.csv`, one sentence per row and one language per column (Traditional Chinese `zh_TW`, Simplified Chinese `zh_CN`, English `en`, Japanese `ja`, Korean `ko`). Code and scenes only use the key, such as `MENU_RESUME`. For numbers and names, write `tr("HUD_SCORE").format({"n": 3})`.
- Traditional Chinese and English need every sentence. The other three start out empty, and a language with an empty column can't be chosen in the game. Once you start a column, finish it.
- To support one more of these, just fill in its column. No code has to change. For any other language, add a column, and add its font to `FONTS` in `systems/language.gd`.
- The first time, the game uses the computer's language, or English if it doesn't have that one. After that it remembers what the player chose.
- The fonts are the ones that come with Windows on the player's computer (Microsoft JhengHei UI, Microsoft YaHei UI, Yu Gothic UI, Malgun Gothic, Segoe UI). `assets/fonts/` only contains their names and **no font files**, so there is no license to include. If the game should look the same on every computer, add a font that may be included in games, such as [Noto Sans CJK](https://github.com/notofonts/noto-cjk) (SIL OFL 1.1), change the `.tres` files in `assets/fonts/`, and write down its source and license. Don't copy the Windows font files into your game, their license doesn't allow it.

**Controls**

| Action | Keyboard | Gamepad (Xbox names) |
|---|---|---|
| Move `move_left`, `move_right`, `move_up`, `move_down` | WASD, arrow keys | left stick, D-pad |
| Confirm `ui_accept` | Enter, Space | A |
| Cancel `ui_cancel` | Esc | B |
| Pause `pause` | Esc, P | Start |
| Full screen `fullscreen` | F11 | none, use the pause menu |

- Every action needs a gamepad button. List the ones that don't under `no_gamepad` in `RULES`.
- Esc opens and closes the pause menu, B only closes it. Esc does not leave full screen. Use F11 or “Switch to window” in the pause menu.
- Esc is both cancel and pause. A menu you add must mark the cancel event as handled (see `ui/pause_menu.gd`), or the press that closes it also opens the pause menu.

**Saving**

- Always use `SaveFile` from `core/save_file.gd`. How to use it is written at the top of the file. The template only saves the player's settings with it (`systems/settings.gd`). What to save as progress is up to your game.
- Each save file has a version number. When the format changes, raise it by 1 and add an upgrade function and a test. Old saves are then upgraded one version at a time when they are opened, and the original is kept.
- The previous save is always kept as a backup. If a save is damaged, the backup is used and the damaged file is set aside. A save from a newer version of the game is never overwritten.

**Exceptions**: if text really isn't for players, or something really has to write its own file, end that line with `# no-tr: reason`. If you don't need one of these checks at all, change `RULES` at the top of `basics_check.py`, and that section of `prompt.md` with it.

During checks and screenshots, the game behaves as if it were opened for the first time (your own saves are neither read nor changed), in the language of the tool. When you press “Play”, it uses your own saves.

### Sound

Sounds are only played through `Sounds` (`core/sounds.gd`), with the names in `sounds/sounds.json` written directly as text:

| Code | What it does |
|---|---|
| `Sounds.play("jump")` | Plays a sound once. Sounds marked as looping go on until `Sounds.stop("jump")` |
| `Sounds.play_at("boom", global_position)` | A sound with a position, in 2D or 3D |
| `Sounds.play_music("bgm")`, `Sounds.stop_music()` | Background music, one piece at a time |
| `Sounds.count("jump")` | How often it has played, for tests and scenarios such as “one jump plays it exactly once” |

### Scenarios (acceptance/ is yours, test/scenarios/ is the AI's)

A scenario is a small script that plays the game automatically and checks the result. Both folders use the same format:

```gdscript
extends RefCounted

func run(t) -> void:
	Input.action_press("interact")
	await t.frames(10)
	Input.action_release("interact")
	t.check(t.scene().get_node("UI/Label").text == "count: 1", "after one key press, the count should be 1")
```

`t.scene()` is the main scene, `t.frames(n)` waits n physics frames, and `t.check(condition, what to say if it fails)` checks something. A scenario has to check at least one thing. If it checks nothing, it doesn't pass.

## The plan (plan.json)

How to use it is in [usage.md](usage.md#the-plan-split-a-big-game-into-small-tasks-one-at-a-time). It lives in the project folder and is easiest to change in the app. You can also write it yourself and import it (`plan import plan.json`, no AI). You don't need one.

```json
{
  "title": "The first playable version",
  "goal": "A crab walks along a beach and fights sand fleas",
  "questions": [],
  "stages": [
    {
      "title": "Walking and fighting",
      "question": "Is walking sideways fun?",
      "tasks": [
        {
          "id": "t1",
          "title": "The crab walks sideways",
          "do": ["4 metres per second sideways, 2 forwards and back", "Keep the numbers in data/balance.json"],
          "dont": ["No attacks or enemies yet"],
          "files": ["entities/crab/", "data/balance.json", "main.gd", "main.tscn"],
          "done": ["Holding right for 1 second moves it 3.5 to 4.5 metres to the right"],
          "tests": ["test/scenarios/crab_walk.gd"]
        }
      ]
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `title`, `goal` | The plan's name and what you'll have at the end (`goal` may be empty) |
| `questions` | What the AI wasn't sure about. Clear it once you've read it |
| `stages` | Done in order. `question` is what to answer after playing, and may be empty |
| `id` | Links the task to its progress, so don't change it. Filled in for you if it's missing |
| `do`, `dont`, `done` | What to do, what not to do, how we know it's done. One item each, none may be empty |
| `files` | Files it may touch, relative to the game folder. `systems/crab/` is a whole folder, and `*` works (such as `data/*.json`), but not for allowing everything. Files the AI can never change (`acceptance/`, `shots.json`…) can't be listed |
| `tests` | Tests to include: `test/unit/test_name.gd` or `test/scenarios/name.gd`, written by the AI. You can also list an `acceptance/name.gd` you already wrote |

A model task has `model` instead of `files` and `tests`:

```json
{ "title": "The crab model", "model": "crab", "wait": true, "do": ["A low-poly red crab, about 1 metre wide", "Animations: idle, walk sideways, swing a claw"] }
```

| Field | Meaning |
|---|---|
| `model` | The model's name, which is its folder in `models/`. It doesn't have to exist yet. Each model can be listed only once |
| `wait` | `true` (also when left out): later tasks wait until it's released. `false`: they can go on at the same time |
| `do` | What it should look like, can't be empty. Use it to write the model's spec |
| `dont`, `done` | Optional. `done` is what you want to look at yourself; no program checks it |

A program decides whether it's done: the model is released, the released file and the contract haven't changed since, and it's listed in `uses_models`.

Changing `do`, `dont`, `files`, `done` or `tests` makes it a different task, so half-finished work on it no longer counts. Changing only `title` is fine. Progress is kept in `workspace/plan-progress.json`; don't edit it by hand.

### Several plans (plans/<ID>.json)

`plan.json` is the first plan (the main game, called `main` in commands). The others are in `plans/<ID>.json` with the same format, and their progress is in `workspace/plan-progress-<ID>.json`. An ID uses lowercase letters and digits, 2–20 characters, starting with a letter.

| Item | Rule |
|---|---|
| Playground | `playgrounds/<ID>/try.tscn`, built by the first task of the plan. `playgrounds/<ID>/` doesn't go in `files`; every task of the plan can change it |
| Scenario tests | File names start with `<ID>_`, such as `test/scenarios/stack_fall.gd`, and the tool runs them in that playground. The main game can't use another plan's ID as a prefix |
| `files` | Can't overlap with another plan. Plans other than the main game can't list `main.gd` or `main.tscn` |
| Inputs and text | In `project.godot`, only actions starting with `<ID>_` under `[input]`; in `texts/texts.csv`, only codes starting with the ID in capitals and `_` |

Agreements between plans go at the top level, next to `stages`. Leave them out if there are none:

```json
"gives": [{ "id": "tower", "text": "The stacked tower. count says how many layers, and adding one emits changed(layers)", "scene": "systems/stack/tower.tscn",
            "methods": [{ "name": "count", "args": [], "returns": "int" }], "signals": [{ "name": "changed", "args": ["int"] }] }],
"needs": ["main.hero"]
```

| Item | Rule |
|---|---|
| `gives` | What other parts can use. `scene` is a `.tscn` of this plan; types are written as in GDScript. The task that builds it includes `test/scenarios/part_<ID>_<id>.gd` |
| `needs` | What this part needs, written `ID.id`; for the main game, `main.id`. The main game can't have `needs`. If there is no small test yet, the first task includes it |
| Stand-ins | `playgrounds/<own ID>/stand_ins/<ID>_<id>.tscn` |
| Getting a part | In a playground, `preload("res://core/parts.gd").create("stack.tower")`. The tool puts in `core/parts.gd` and `core/parts.json`, and the AI can't change them |

## Screenshot list (shots.json)

```json
{
  "shots": [
    { "name": "01-after-press", "scenario": "press_key",
      "describe": "A tower stands in the middle, and the text at the top left says count: 1" }
  ]
}
```

| Field | Meaning |
|---|---|
| `name` | File name of the screenshot: letters, digits, underscores and hyphens, no duplicates |
| `scenario` | The scenario it is taken after (a file name in `acceptance/` or `test/scenarios/`, without `.gd`) |
| `describe` | What this picture should show (the visual reviewer compares it) |
| `language` | (optional) Which language to use, such as `"en"`. Without it, the language of the tool is used. English is often longer, so take an extra picture of important screens |

The size of the screenshots is set by `viewport` in the settings. At least one is needed.
