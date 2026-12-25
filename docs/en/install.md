# Installing, updating and releasing new versions

[繁體中文](../install.md) · **English**

> Download from [Releases](https://github.com/ivanivanpao/iciici-forge/releases). To install each program yourself, see [“Install by hand” in the README](../../README.en.md#install-by-hand).

## Use the installer

You need 64-bit Windows 10 (1809 or later) or Windows 11. The disk space depends on what has to be installed. If you have none of the four programs, keep 3 GB free. About 1.7 GB stays in use afterwards, because the downloaded files are deleted once they are installed.

1. Download `install.bat` from [Releases](https://github.com/ivanivanpao/iciici-forge/releases/latest) and double-click it. It doesn't matter where you save it (the Downloads folder is fine). It only opens the setup window, and you can delete it afterwards.
   Windows may say “Windows protected your PC”, because the file has no paid signature. Click “More info”, then “Run anyway”. If you're not sure, open the file in Notepad first and read it.
2. A black window and a setup window open. Leave the black one open. It closes by itself at the end.
3. The setup window first checks which programs this computer has and whether their versions can be used. This takes about half a minute. **Nothing has been downloaded or changed yet.** Then choose one:

   | Choose | What happens |
   |---|---|
   | **Install it for me (recommended)** | Uses what you already have and downloads portable versions of what's missing. The same page shows what will be downloaded, how big it is and where it goes. Press “Install it for me now” to start |
   | Let me choose | Choose how each program is installed and where it goes. You then see a list of what will be installed and what will change on your computer. Nothing happens until you press “Start” |

   The last page tells you what is still missing. To see what was installed, where it is and how to remove it, open “What was installed, where it is, and how to remove it later”.

4. Double-click “iciici Forge” on your desktop. Making models and writing games needs Claude Code, which you install and sign in to yourself. See [Install Claude Code yourself](#install-claude-code-yourself).

If something fails or you close the window halfway, just run `install.bat` again. Anything already installed isn't downloaded again. We recommend not putting iciici Forge inside OneDrive, because syncing slows it down and can lock files.

The setup window follows the language of Windows. You can change it at the top right.

### Where things go

| What | Default location | How to change it |
|---|---|---|
| iciici Forge and the games you make (in its `projects` folder) | `C:\Users\your name\iciici-forge` | “Change…” next to “iciici Forge goes in” on the first page |
| Portable software downloaded for you | `C:\Users\your name\AppData\Local\iciici-forge\tools` | “Change…” next to “Downloads go in” on the same page |
| Fully installed software | Decided by the official installer | Change it in that installer |

- **It doesn't matter where `install.bat` is.** Nothing is installed next to it.
- If the folder you choose with “Change…” already has other things in it, a new `iciici-forge` folder is made inside it, so nothing gets mixed up with your files.
- Running `install.bat` from inside an installed iciici Forge folder repairs or updates that copy, in the same place.
- The last page also shows where everything was installed.

### Options for each program

You only see these after pressing “Let me choose”. Programs you already have in a usable version need no choice. Only what's missing does:

| Option | What happens | Good if |
|---|---|---|
| Use the one you have | Only remembers where it is. Nothing is downloaded or changed | You already have a usable version |
| Portable version | Downloaded and unpacked into its own folder. Only iciici Forge uses it, and no administrator permission is needed | It only has to work for iciici Forge |
| Full install | Opens the official installer and you click through it, just as if you had downloaded it from the official site | You also want to open it yourself |
| Not now | You can add it later under “Software” in the app | You don't need it yet |
| I do have it, it just wasn't found | You choose the program's file. It is accepted only if the version can be used | It is in an unusual place. Rarely needed |

| Program | Version needed | Portable version | Full install | Without it |
|---|---|---|---|---|
| Blender | 5.3 | 406 MB download | 366 MB download, needs administrator permission | You can't make, import or view models |
| Godot (standard version, not .NET) | 4.8 | 67 MB download | There is no official one | Almost nothing works. You can only create projects, write specs and import models |
| Git | 2.28 or newer | 66 MB download | 72 MB download, may need administrator permission | You can't write or assemble games |

- Claude Code is only checked, never installed. See below.
- Places that are searched automatically: locations you chose before, the environment variables `GODOT` and `BLENDER`, `PATH`, the installed apps list in Windows, `Program Files`, Steam and winget.
- If your own version can't be used, **it is left alone**. Both versions can stay side by side.
- Python 3.10.11 (16 MB) and GUT 9.7.1 (1 MB) are always added, only for iciici Forge.
- No environment variables are set and `PATH` isn't changed. What you chose and where each program is gets saved in `%LOCALAPPDATA%\iciici-forge\software.json`.

### Install Claude Code yourself

iciici Forge calls Claude Code to make models and write games, but it doesn't download or install it and never touches your sign-in.

- **Which one you need**: the Claude Code used in a terminal, the one that answers when you type `claude`. The Claude desktop app alone isn't enough, but you can have both. If you're not sure, open a terminal and type `claude --version`. If a version number appears, you have it.
- **If you have it**: it is found automatically. There is nothing to choose or set up.
- **If you don't**: follow [the official install guide](https://code.claude.com/docs/en/setup), then run `claude` in a terminal to sign in. iciici Forge finds it by itself afterwards.
- You can install iciici Forge without it. Importing models, viewing them and playing all work. Anything done by the AI doesn't.

### Where the downloads come from

| Program | Version | Downloaded from | License |
|---|---|---|---|
| Python | 3.10.11 | nuget.org (the official Python package) | PSF |
| Git | 2.56.1.2 | git-for-windows on GitHub | GPL-2.0 |
| Godot | 4.8 | godotengine on GitHub | MIT |
| Blender | 5.3.1 | download.blender.org | GPL-3.0 |
| GUT | 9.7.1 | bitwes/Gut on GitHub | MIT |

- The addresses and the SHA-256 values used for checking are in `release.json` (for Blender's installer, the value published on its site is used). Every download is checked, and anything that doesn't match isn't installed.
- Portable versions go in `%LOCALAPPDATA%\iciici-forge\tools\`, the location in the table above, with one folder per version. You can choose another place during setup, but not inside the iciici Forge folder.
- To export an `.exe`, you still have to download the export templates in Godot yourself (about 1.4 GB). See [usage.md](usage.md#export-an-exe).

### Installing without the window

If the setup window can't open, the same questions are asked as text in the black window. You can also ask for this yourself. In the folder with `install.bat`, run:

```
.\install.bat -Text                    # ask with text
.\install.bat -Yes                     # don't ask: use what you have, portable versions for the rest
.\install.bat -Dir "D:\iciici-forge"   # install somewhere else, full path needed
.\install.bat -Lang en                 # choose the language: en or zh-Hant
```

### Removing it

1. First move your games out of `iciici-forge\projects\`. **That folder is inside the tool and would be deleted with it.**
2. Delete the `iciici-forge` folder, the desktop shortcut and `%LOCALAPPDATA%\iciici-forge` (portable software and window settings).
3. If you chose the full install for Blender or Git, remove them in Windows under “Settings > Apps”. Claude Code was installed by you and isn't affected.

## The “Software” page: status, adding and moving software

The bottom left of the app lists the four programs. Green means fine, red means missing or not usable. Click “View” or a program's name to open the page. You only need it in these cases:

| What you want | What to do |
|---|---|
| You chose “Not now” earlier, or a program was removed or moved | Press “Install…” or “Install again…” and choose how. If it is on your computer after all, press “I have it, it just wasn't found…” |
| Install it another way, or use another copy on your computer | Press “Change…”. Each option says when to choose it and what happens. The current one isn't removed |
| Free up disk space | Press “Delete” under “Old versions left after updates”. Only versions downloaded by iciici Forge are listed, and those still used by a game can't be deleted |

- Claude Code only shows whether it is there. If it's missing, there is a link to the official guide, and the status changes by itself once it's installed.
- If you start something that needs a missing program, the app tells you which one and takes you to this page.
- If only one project needs a different Godot or Blender, enter `godot_bin` or `blender_bin` in that project's `flow.config.json`. It is used first.
- With commands: `update.py software` shows the status, `update.py software --with blender=portable` changes how a program is installed (or `full`, `skip`, or the full path of the program), `update.py clean` lists old versions, and `update.py clean "<path>"` deletes one. Put `.venv/Scripts/python.exe` in front of each.
- Copies downloaded with `git clone` have this page too. Godot and Blender set through environment variables count as software you already had.

## Update

The version is shown at the bottom left of the app. When there is a newer one, “New version” appears next to it. Click it to see what changed, which programs need a new version (from which to which, and how you installed them last time) and how much will be downloaded. **Nothing has been downloaded yet.** Press “Not this time” if you don't want to update.

After you press “Download and update”:

1. The new version and the software it needs are downloaded, checked and prepared. Your current version isn't touched. You can still look around in the app, but you can't start any work.
2. The app closes. Another window replaces the files and does a trial run, then the app opens again.

The way each program is installed is set to what you chose last time, and you can change it. For a full install, the official installer opens again for you to click through.

| If you're worried about… | What the tool does |
|---|---|
| Losing your games, models or settings | They aren't touched. Only the tool's own files are replaced. If a new version contained anything for `projects/`, the update would be refused |
| Tool files you changed yourself | They are replaced, and your versions are saved in `.update/kept/<version>-<time>/`. You are told which ones. Put changes to the AI role instructions in the project's `agents.local/` instead, and they won't be replaced |
| A new version that doesn't start | There is a trial run after replacing the files. If it fails, the old version is put back automatically and you see why |
| A power cut in the middle | The next time you open the app, the old version is put back first. If even the shortcut doesn't work, run `install.bat` again to repair it. Your projects aren't touched |
| Not liking the new version | Press “Back to …” under “Tool version”. Only the previous version is kept, so you can go back one step. Your projects stay as they are now |
| A new version that needs a new Godot or Blender | It is installed along with it. The old one is kept, so going back still works. You can delete it on the “Software” page. If you go back after that, it is downloaded again |
| Old games breaking in a new Godot | They aren't moved automatically. See the next section |

- You can't update while something is running, and you can't start anything while updating.
- The app looks for a new version at most once a day. It only asks GitHub for the latest version number, sends none of your data and never updates by itself. You can turn this off under “Tool version”.
- With commands: `.venv/Scripts/python.exe update.py check`, `prepare`, `apply` and `rollback`. If software needs a new version, `prepare --with godot=portable` says how to install it. Otherwise it's done the same way as last time. Close the app before `apply` and `rollback`.
- **Copies downloaded with `git clone`** don't use any of this. Run `git pull`, then `.venv/Scripts/python.exe -m pip install -r requirements.txt`.

### Should an old project move to the new version

A file saved with a newer Godot or Blender may not open in the older one. So when you first open an old project after an update, you are asked:

| Choice | What happens |
|---|---|
| Back up and move | The whole project is saved as one zip file, then moved to the new version (GUT and the files the tool provides in the game are replaced too). The game is then checked once automatically |
| Stay on the old version for now | Nothing changes, and the old version keeps working as usual. To move later, press “Move to the new version” under “Next” on the Overview page |

- Until you decide, you can't make models, write code or play, so the project can't be opened with the new version by accident.
- If you aren't happy afterwards, press “Go back to this backup” in the same dialog. The current state is backed up first too, so you can switch back again.
- Backups are in `projects/_備份/` in the tool's folder. They are never deleted automatically. Delete the ones you don't need yourself.
- With commands: `orchestrator.py engine` (show the status), `engine upgrade`, `engine keep` and `engine restore "<backup file>"`.

### Why GitHub Releases

| Approach | Good | Bad |
|---|---|---|
| **GitHub Releases with updates in the app** (what we use) | No git knowledge needed. Only properly released versions reach users. It's free, and GitHub provides a SHA-256 for every file | Updating and going back had to be written by us (`update.py`). There is no signature, so Windows warns the first time |
| Asking users to run `git pull` | Almost nothing to write | Requires git. Conflicts if files were changed. Users get half-finished work. Godot and the rest don't update along with it. No easy way back |
| A `setup.exe` (Inno Setup, MSI) | Feels most like ordinary software | Without a paid signature it warns just the same. Updates still have to be written. One more packaging tool to maintain |
| winget | One command to install and update | Every version goes through review in Microsoft's public list. It doesn't handle going back or files the user changed |

If many people end up using it, we can think about a signature and winget. Neither requires changing how it works now.

## Releasing a new version (for maintainers)

1. Change `version` in `release.json` (three numbers, such as `0.2.0`). If the required software changes, also change its `version`, `need`, `accept`, addresses, SHA-256 and sizes (`mb`, `disk`), and `full` for programs with a full install.
2. Add a section `## 0.2.0` at the top of `CHANGELOG.md`, written so users understand it. The app shows it as it is.
3. Commit and test on the `godot` branch and merge it into `main`. Then add a tag on `main` and push it:

   ```
   git tag v0.2.0
   git push origin main v0.2.0
   ```

4. GitHub installs it on a fresh Windows in two situations (nothing installed, and Git already there with Blender installed by its official installer), then runs the tests for installing, updating and changing versions (`.github/workflows/release.yml`). Only if everything passes does it create a **draft**. Screenshots of the setup window are in that run's Artifacts.
5. Open the Releases page on GitHub, read the draft and press **Publish release**. Users only see the new version after that.

- To only try the installation without releasing: push a tag that starts with `try-`, such as `try-1`.
- If you find a problem after releasing: delete that version or mark it as a pre-release, so people who haven't updated no longer see it. Then release a fixed version with a higher number, so people who have updated get it.
- The account that releases needs two-step verification. The tool trusts what this repository releases, so whoever takes over the account can send programs to every user's computer.
