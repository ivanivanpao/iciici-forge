(This is the design document of the game: what to make, the limits, how to check it, and how the code is divided, all in one file.
Replace everything in 【】 with your own content. What to do in each round goes into TASK.md. This file stays the design document and is given to the developer and the code reviewer every round.)

## 1. The game (what you want to make)
【One or two paragraphs: what the player sees and can do. For example: a third-person meadow where the player can chop trees with an axe and mine rocks with a pickaxe.】
Visual style: 【for example: low-poly, soft light, distant fog.】

## 2. Limits (must not be broken)
- Technology: Godot 4.8 standard version, GDScript. No C#, no other add-ons.
- Only models released from the model workshop and only sounds from the sound list may be used. Other assets (images): 【no outside files / allowed, with source and license noted】.
- All random numbers use a fixed seed. The same seed must create the same world.
- Fullscreen is already done (systems/screen.gd): the exported game opens in fullscreen, F11 (input action fullscreen) switches, Esc leaves fullscreen. If Esc also has to do something else (such as a pause menu), the player must still be able to leave fullscreen.
- Input actions: the template already has moving (move_left, move_right, move_up, move_down), confirm (ui_accept), cancel (ui_cancel) and pause (pause). Others: 【for example: jump = Space, gamepad A】. Every action needs both a key (or mouse button) and a gamepad button. The acceptance scenarios use these names to simulate key presses.
- Languages of the game: Traditional Chinese and English must be complete. 【Add Simplified Chinese, Japanese or Korean?】

## 3. How to check it
- The game starts, all scripts compile, and there are no Godot error messages.
- All unit tests (test/unit/) and scenario tests (acceptance/, test/scenarios/) pass. Every new feature gets at least one test.
- Screenshots are taken as described in shots.json, and a reviewer who only sees the pictures reports visual defects.

## 4. Code structure (applies in every round)
The goal is that the game stays easy to change as it grows: each file is responsible for one thing, and folders depend on each other in one fixed direction.
There is no limit on file length, but once a file is responsible for unrelated things, it should be split.

```
game folder/
├── main.tscn, main.gd    main scene, only puts things together: creates the objects and systems and connects them, no game rules
├── core/                 bottom layer: random numbers, saving, shared tools
│   ├── models.gd         the only place that loads models (Autoload: Models), can't be changed
│   ├── model_slot.gd     ModelSlot, the slot for models in scenes, can't be changed
│   ├── sounds.gd         the only place that plays sounds (Autoload: Sounds), can't be changed
│   ├── texts.gd          reads the language table and hands it to Godot's translation system
│   ├── save_file.gd      SaveFile: version number, upgrading old saves, backup
│   └── test_driver.gd    runs the scenario tests (Autoload: TestDriver), can't be changed
├── entities/             game objects (player, trees, rocks…): scenes and their scripts
├── systems/              game rules (chopping, inventory, camera…): one file per system; systems talk through signals or public methods and never change each other's internal state
│   ├── screen.gd         switches between fullscreen and window, already done in the template
│   ├── language.gd       chooses the language and its font, already done in the template
│   ├── pause.gd          pausing, already done in the template
│   └── settings.gd       the player's settings (language…), already done in the template; build the game progress separately in the same way
├── ui/                   what is shown on screen (score, menus, hints…): only displays and receives button presses, no game rules; listens to signals from systems/ to update
│   └── pause_menu.tscn   pause menu for keyboard and gamepad, already done in the template; build new menus the same way
├── texts/texts.csv       language table: every sentence the player can see, one column per language
├── assets/fonts/         the font for each language
├── assets/models/        contracts and released models put in by the tool, can't be changed
├── assets/audio/         sound list and released sounds put in by the tool, can't be changed
├── acceptance/           acceptance scenarios you approved, the AI can't change them
└── test/                 tests written by the AI: unit/ (unit tests), scenarios/ (scenarios)
```

`checks/arch_check.py` checks the following automatically, and breaking a rule fails the check:
- Only core/models.gd may write assets/models/. Scenes use ModelSlot, code uses Models.create("name"). Play animations with Models.play(node, "animation")
- core/ can't use entities/, systems/ or ui/; entities/ can't use systems/ or ui/; systems/ can't use ui/ (use signals for the other direction)
- Scripts can't use each other in a circle (A preloads B, and B preloads A)
- The only Autoloads are Models, Sounds and TestDriver

`checks/basics_check.py` checks the following automatically, and breaking a rule fails the check:
- Text: everything the player can read is in texts/texts.csv, and code and scenes only use its key (such as MENU_RESUME). Traditional Chinese and English need every sentence; any other language has to be finished once it is started
- Controls: every action in project.godot has a gamepad button; code uses action names and never reads a certain key directly
- Saving: only core/save_file.gd may write files, everything else uses SaveFile

The gates check the following:
- Sounds may only be played with Sounds.play("name"), Sounds.play_at or Sounds.play_music. The names must be in the sound list, and every sound in the list must be used

(To use another structure, change this section and RULES at the top of `checks/arch_check.py` together, so both say the same. If you don't need the gamepad, language or saving checks, change RULES at the top of `checks/basics_check.py`.)
