<p align="center">
  <img src="gui/brand/banner.png" alt="iciici Forge: make models and write games with AI. A program decides whether they pass" width="800">
</p>

<p align="center"><a href="README.md">繁體中文</a> · <b>English</b></p>

**iciici Forge** is a workflow tool for making 3D games with AI on Windows. You describe what you want. Claude Code makes the models in Blender and writes the game in Godot 4. A program then checks the result, and anything that doesn't pass goes back to be fixed. It only counts once you have looked at it and played it yourself.

It is a tool for making games, not a game.

> [!NOTE]
> This is version 0.1. Download the installer from [Releases](https://github.com/ivanivanpao/iciici-forge/releases). If you would rather install each program yourself, see [Install by hand](#install-by-hand).

![The Overview page: progress of models, code and assembly, with released models standing on the map](docs/images/readme/overview-3d.jpg)

<p align="center"><sub>The “Overview” page with the 3D map, shown in Chinese and with sample data.</sub></p>

[What it does](#what-it-does) · [How it works](#how-it-works) · [Where models come from](#where-models-come-from) · [Install](#install) · [Getting started](#getting-started) · [Current limits](#current-limits) · [Documentation](#documentation) · [License](#license)

## What it does

- **Makes models**: the AI writes a Blender script that builds the model. You can also use ready-made models or your own. UV unwrapping, textures, a skeleton and animations are optional steps you tick for each model.
- **Writes the game**: the AI writes the Godot 4 code. It doesn't have to wait for the models, because plain blocks stand in for them.
- **Builds big games one small piece at a time**: the game is split into small tasks. The AI does one, and the next starts only after you've played it and said it's fine. Small games don't need this.
- **Checks automatically**: a program checks sizes, face counts, error messages, tests and screenshots. Then a separate AI looks for problems using only the screenshots. Anything that doesn't pass goes back to be fixed, until it passes or reaches the number of rounds you set.
- **Turns your playtest notes into checks**: you say “jumps are too low”, and the tool turns it into something it can measure. Once you confirm it, it is checked every time from then on.
- **Adds sounds**: let the tool make short sound effects, or add your own files with their source and license.
- **Exports**: makes a Windows `.exe`, together with a list of asset sources and licenses.

Make the models first, write the code first, or do both at once. Blocks stand in for models that aren't ready yet:

| While writing code: blocks | After assembly: real models |
|---|---|
| ![The crate game with blocks](docs/images/readme/game-blocks.jpg) | ![The crate game with real models](docs/images/readme/game-real.jpg) |

<p align="center"><sub>A small crate-moving game made with this tool, from models, code and sounds to the exported <code>.exe</code>.</sub></p>

## How it works

```mermaid
flowchart TD
    A(["You: describe what you want"]) --> M["① Models<br/>made by the AI, or chosen by you"]
    A --> C["② Code<br/>written by the AI, with blocks for models"]
    M --> MC{"Automatic checks<br/>AI looks at screenshots"}
    C --> CC{"Automatic checks<br/>AI review"}
    MC -- not passed --> M
    CC -- not passed --> C
    MC -- passed --> MR(["You: look at it, release it"])
    CC -- passed --> CR(["You: play it, keep it"])
    MR --> G["③ Assemble<br/>swap in the real models, check again"]
    CR --> G
    G -- problem in a model --> M
    G -- passed --> P(["You: play it, keep it, export the .exe"])
    classDef you fill:#36d399,stroke:#1f9d6c,color:#0b1a14
    class A,MR,CR,P you
```

The green steps are yours. The tool and the AI do the rest. ① and ② are only labels: models and code can be made in either order.

Three rules never change:

1. **The AI can't declare its own work finished.** A program decides whether it passes. The AI can't change the acceptance checks either: attempts are blocked or undone.
2. **The game can only use models that passed the checks and that you looked at and released.** A problem in a model is fixed in the model, not patched over in the game.
3. **Your game is never changed directly.** The AI works on a separate copy of the progress (a git branch named `auto/…`). It only becomes part of your game when you keep it.

The full flowchart and the reasons behind the design are in [docs/en/workflow.md](docs/en/workflow.md).

## Where models come from

Choose whatever suits each model. One game can mix all of these, and every model has to pass the same checks.

- **Find a ready-made one**: write one sentence, and the tool searches Poly Haven, Sketchfab and Quaternius. You get preview pictures, authors and licenses, and you choose. The AI can help with the search, or you can search without it.
- **Adapt an existing one**: import a `.glb`, `.gltf`, `.fbx`, `.obj` or `.blend` file. If it is too detailed, reduce it automatically or let the AI rebuild it with fewer faces. If it has too many animations, keep only the ones you need.
- **Let the AI make it**: write a spec and pick a style. The AI writes a Blender script and keeps fixing it until it passes.
- **Make it yourself**: build it in Blender and save it. The tool checks it and never changes your file.

In every case an AI looks at the screenshots during the check, which uses a little of your Claude usage. The search only lists models under CC0, CC BY and Quaternius's QAL license. QAL has [some limits](docs/en/usage.md#2-stage-one-make-a-model).

The style is also chosen per model. You can leave it out, or [add your own](docs/en/conventions.md#style). This is the same crate in the three built-in styles, all made with this tool:

| Low-poly, plain colors | Hand-painted cartoon | Realistic |
|---|---|---|
| ![Low-poly crate](docs/images/style-lowpoly.jpg) | ![Cartoon crate](docs/images/style-cartoon.jpg) | ![Realistic crate](docs/images/style-realistic.jpg) |

## Install

### What you need

- 64-bit Windows 10 (1809 or later) or Windows 11
- [Claude Code](https://code.claude.com/docs/en/setup) and a paid Claude plan. Install Claude Code and sign in yourself. You need the version used in a terminal (the one you start by typing `claude`). The Claude desktop app alone isn't enough, but you can have both. Making models and writing code use up your plan's usage
- Up to about 3 GB of disk space, depending on what you already have, plus about 1.4 GB if you want to export an `.exe`

### Use the installer

1. Download `install.bat` from [Releases](https://github.com/ivanivanpao/iciici-forge/releases/latest) and double-click it. It doesn't matter where you save it. It only opens the setup window, and you can delete it afterwards.
2. The setup window first looks at which programs you already have. Then you choose one of these:
   - **Install it for me (recommended)**: uses what you already have and downloads what's missing. The same page shows what will be downloaded, how big it is and where it goes before you press the button.
   - **Let me choose**: decide for each program whether to use your own copy, a portable version or the official installer, or to leave it out for now. You see a final list, and nothing happens until you press “Start”.
3. These are the default locations. Press “Change…” next to one to change it:
   - iciici Forge goes in your user folder: `C:\Users\your name\iciici-forge`. The games you make are in its `projects` folder.
   - Portable software goes in `C:\Users\your name\AppData\Local\iciici-forge\tools`.
4. When it's done, double-click “iciici Forge” on your desktop.

iciici Forge uses Blender, Godot, Git and Claude Code. The installer can add the first three if they are missing. **It only checks for Claude Code, which you install yourself.** You can install everything else without it. Software you already have is never changed or removed, and no environment variables are set. For every option, where things go and how to remove them, see [docs/en/install.md](docs/en/install.md).

### Install by hand

**1. Install these first**

| Program | Version | Notes |
|---|---|---|
| Python | 3.10 | The version used for testing |
| Git | | |
| [Claude Code](https://claude.com/claude-code) | | Sign in with your Claude account. It works if `claude --version` prints something in a terminal |
| [Godot](https://godotengine.org/download/windows/) | 4.8 standard | Not the .NET version |
| [Blender](https://www.blender.org/download/) | 5.3 | |
| [GUT](https://github.com/bitwes/Gut/releases/tag/v9.7.1) | 9.7.1 | Test add-on for Godot. Download the source code archive and unpack it |

**2. Download this tool and install its packages** (in a terminal, only once)

```
git clone https://github.com/ivanivanpao/iciici-forge.git
cd iciici-forge
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe gui/app.py --shortcut
```

The last line puts an “iciici Forge” shortcut on your desktop. Run it again if you move the tool's folder. The app window needs Microsoft Edge WebView2, which is part of Windows 11.

**3. Tell the tool where Godot, Blender and GUT are** (use your own paths, then reopen the terminal)

```
setx GODOT "C:\your path\Godot_v4.8-stable_win64_console.exe"
setx BLENDER "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
setx GUT_DIR "C:\your path\Gut-9.7.1\addons\gut"
```

For Godot, choose the file with `_console` in its name. Otherwise the tool can't read its output.

> [!IMPORTANT]
> If the environment variable `ANTHROPIC_API_KEY` is set on your computer, Claude Code bills by API usage instead. Don't set it if you want to use your subscription. See [docs/en/claude-code.md](docs/en/claude-code.md).

To export an `.exe`, also open Godot, go to “Editor > Manage Export Templates” and download the templates for the same version.

### Language

iciici Forge comes in Traditional Chinese and English. At first it follows the language of Windows. You can change it at the top right of the setup window, or later at the top of the “Settings” page. For what does and doesn't change with it, and how to add a language, see [docs/en/usage.md](docs/en/usage.md#language).

### Update

- **Downloaded with git**: run `git pull`, then run `.venv/Scripts/python.exe -m pip install -r requirements.txt` again.
- **Installed with the installer**: when “New version” appears at the bottom left of the app, click it. It lists what will change and how much will be downloaded, and then you decide.

Neither touches your games and models. If an update brings a different Godot or Blender version, you are asked before an old project moves to it, and the project is backed up first. For going back to the previous version and more, see [docs/en/install.md](docs/en/install.md#update).

## Getting started

Double-click “iciici Forge” on your desktop. To use your browser instead, double-click `gui.bat`.

1. Look at “Software” at the bottom left. If everything is green, you're ready. Click anything red to install it or to show the tool where it is.
2. Press “+ New project” at the top. Use one project per game.
3. In “① Models”, choose “New model”, “Import a model” or “Find a ready-made model”, and fill in the parts of the spec marked 【】.
4. Press “Make the model” (“Check model” for ready-made models and your own). When it passes, turn it around in the viewer and press “Release” if you like it.
5. In “② Code”, choose how: “Follow a plan” for a bigger game, split into small tasks done one by one, or “All at once” for a small one, where you write what you want and press “Start writing code”. You don't have to wait for the models.
6. When it passes, play it. Keep it if you like it, or write down what to change.
7. When both sides are ready, run the final check in “③ Assemble”, then export the `.exe`.

The first time, tick “Dry run” and go through the whole thing once. It doesn't use the AI at all. When you start for real, set the rounds to 1 first. The checks open real Godot windows to take screenshots, but on a hidden desktop. They don't get in your way, so you can keep using the computer.

**You can also just talk to it.** Open Claude Code in the tool's folder and say:

- “Make me a model of an axe”
- “Find me a ready-made wooden barrel”
- “Why didn't the axe pass?”

It follows [CLAUDE.md](CLAUDE.md) (written in Chinese) to run this tool, and asks you before it releases or keeps anything or uses your Claude usage. It answers in your language.

**You can also use commands.** Each one is explained in [docs/en/usage.md](docs/en/usage.md).

```
.venv/Scripts/python.exe orchestrator.py new-project my-game   # create a project
.venv/Scripts/python.exe orchestrator.py status                # see where things stand
.venv/Scripts/python.exe orchestrator.py model axe             # make a model
.venv/Scripts/python.exe orchestrator.py code                  # write code
.venv/Scripts/python.exe orchestrator.py run                   # assemble
.venv/Scripts/python.exe orchestrator.py export                # export the .exe
```

Your games are in `projects/<project>/`. You can also choose another location when you create a project.

## Current limits

- **It is still in development, and little has been made with the real Claude so far**: two small games and some twenty models, some of them ready-made or built separately in Blender. Most of the rest has only been confirmed by automatic tests.
- **Windows only.** The app and its guides come in Traditional Chinese and English.
- **English is new.** The checks give the same results in both languages, but reports written by the real Claude in English haven't been tried yet.
- **The AI reviewer misses things.** A program can't judge whether movement looks natural, whether the game is fun or whether a sound is pleasant either. You have to look and play yourself.
- **There is no sample game.** You start with your own project.
- **Code written by the AI runs on your computer.** The tool scans it first and restores files that were changed without permission, but it can't stop everything. Back up important files.

The full list, including what has and hasn't been tried, is in [docs/en/limitations.md](docs/en/limitations.md).

## Documentation

| What you want to know | Where to look |
|---|---|
| How to use the app and every command | [docs/en/usage.md](docs/en/usage.md) |
| Why it works this way, full flowchart, terms | [docs/en/workflow.md](docs/en/workflow.md) |
| Installing, updating, adding software, going back, removing | [docs/en/install.md](docs/en/install.md) |
| Folders, spec files and styles | [docs/en/conventions.md](docs/en/conventions.md) |
| Making characters | [docs/en/characters.md](docs/en/characters.md) |
| What the AI can see and change, and when it stops | [docs/en/rules.md](docs/en/rules.md) |
| How Claude Code is called, choosing a model per role | [docs/en/claude-code.md](docs/en/claude-code.md) |
| What it can't do yet and what hasn't been tried | [docs/en/limitations.md](docs/en/limitations.md) |

These are only in Chinese: [what changed in each version](CHANGELOG.md), [the look of the app](docs/ui-design.md), and the instructions given to the AI (`agents/`).

## Branches

| Branch | What's in it |
|---|---|
| `main` | The stable Godot 4 + Blender version. This is the one to use |
| `godot` | The version in development. It is merged into `main` after testing |
| `web-claude` | The old version for web games, using Claude Code. No longer updated |
| `web-gemini` | The old version for web games, using Gemini CLI. No longer updated |

This tool used to be called game-dev-flow. The old branches and folders downloaded earlier still use that name.

## License

The tool is under the [MIT License](LICENSE).

**The iciici name, logo and startup animation are not covered by MIT.** You may use and share them as they are. If you publish your own modified version, please replace them. See [gui/brand/LICENSE.md](gui/brand/LICENSE.md).

Made by others and included in this repository:

| What | Where it's used | License |
|---|---|---|
| [Oxanium](https://github.com/sevmeyer/oxanium) font | Latin letters and digits in the app | [SIL OFL 1.1](gui/brand/OFL-Oxanium.txt) |
| [three.js](https://github.com/mrdoob/three.js) | The 3D map on the Overview page | [MIT](gui/vendor/LICENSE-three.txt) |
| Wood photos and models from [Poly Haven](https://polyhaven.com) | Only in the pictures of these guides | CC0, see [picture sources](docs/images/SOURCES.md) |

Not included, downloaded during installation:

| What | What it's for | License |
|---|---|---|
| [Godot](https://godotengine.org) | Runs, checks and exports the game | MIT |
| [Blender](https://www.blender.org) | Makes the models | GPL-3.0 |
| [GUT](https://github.com/bitwes/Gut) | Unit tests for the game. A copy is placed in your game project | MIT |
| [Claude Code](https://claude.com/claude-code) | Runs the AI | Anthropic's commercial terms |
| [pywebview](https://github.com/r0x0r/pywebview) 6.2.1 | Opens the app window | BSD 3-Clause |
| [pythonnet](https://github.com/pythonnet/pythonnet) 3.1.0 | Lets Python use Windows' window features | MIT |

The installer also downloads Python and, if you want, Git. Their sources and licenses are in [docs/en/install.md](docs/en/install.md#where-the-downloads-come-from). The last two packages bring along clr_loader (MIT), cffi (MIT-0), pycparser (BSD 3-Clause), bottle (MIT), proxy_tools (MIT) and typing_extensions (PSF 2.0).
