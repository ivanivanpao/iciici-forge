# How it works and why

[繁體中文](../workflow.md) · **English**

## Why models and the game are made separately

If a model such as an axe or a shovel is changed inside the game, three things go wrong:

1. You can't see it properly. Trees, rocks and the UI cover the model, so neither the reviewer nor you can see the details.
2. It isn't clear what to fix. If the picture looks odd, is it the model, or how the game places it?
3. Every patch makes it messier. The game fills up with code that makes the axe a bit smaller or turns the blade a bit. Change the model later, and everything breaks.

So **models are checked in a clean viewer**, with neutral light, a grid floor (1, 10 or 100 meters per square, depending on the model's size), axes, a figure 1.8 meters tall, several angles and close-ups. Only then do they go on.

## Where the design comes from

| Source | What we took from it |
|---|---|
| Work shared between several agents (the blackboard pattern) | A coordinator program wakes each agent. Agents only communicate through files in a folder. Every file has one author. The conditions for stopping are in the program |
| How Abyss Garden was made | A design document (setting, limits, how it tests itself), **a reviewer who only sees the picture**, and going back to fix problems |

We also learned one thing the hard way: **an automatic check can't tell that an axe looks like a hoe. Only someone who looks at it can.** That's why there are checklists that keep growing. Each mistake you catch becomes a line, and every round after that is checked for it.

## The full flowchart

Stages one and two have no fixed order. Do either first, or both at once, whatever suits your game. Only stage three needs both to be ready.

**[You]** is something you do. **[Tool]** is done automatically without AI. **[AI]** is a call to Claude. All paths are inside the current project's folder, `projects/<project>/`.

```
[You] Write the model's spec: models/<name>/spec.md (what it looks like), spec.json (contract, camera angles)
  │
  │  Press “Make the model” in the app (command: python orchestrator.py model <name>)
  ▼
╔══ Stage one: make the model (repeats until it passes, runs out of rounds or gets stuck) ══
║
║  ① [AI] Model developer: writes or changes build_model.py (the script that builds the model in Blender)
║        │   (skipped if source in spec.json is manual: you make the model in Blender, and it's checked once)
║        │   (may only change build_model.py; other changes are blocked on the spot, or undone)
║        ▼
║     Did anything change this round?
║        ├─ No → no new check, the last round's result is used (saves usage), counted as “no changes”
║        ▼ Yes
║  ② [Tool] Automatic checks: Blender exports a .glb → Godot measures size, triangles, collision… → screenshots from fixed angles
║        ├─ Not passed → the errors become feedback, back to ①
║        ▼ Passed
║  ③ [AI] Visual reviewer: sees only the screenshots, the spec (and reference pictures) and looks for problems
║        │   (ends with a JSON block: verdict and list of defects)
║        ├─ Problems → the comments become feedback, back to ①
║        ▼ Passed
║  With a skeleton or animation: the shape is now fixed, and the animation goes through the same ① ② ③ (only motion.py can change)
║        │   (② becomes: the shape hasn't changed at all → measure every frame → a picture of 6 moments per animation;
║        │    if it doesn't pass, only the animation is redone)
╚══════════════════════════════════════════════════════════════════
  │
  ▼
[You] Look at the screenshots, press “Open the viewer” and turn it around (display view first, Tab for the inspection view),
      and play animations with the number keys
  ├─ Not happy → write your notes in models/<name>/human-feedback.md and press “Make the model” again
  ▼ Happy
[You] Press “Release” → the exact model.glb that was reviewed is copied to models/_released/<name>/. The game can only use that one
  │
  │
  │   (code doesn't have to wait for models: once the contracts are filled in, do the next stage first or at the same time)
  ▼
╔══ Stage two: write code (command: python orchestrator.py code) ══════
║  Before it starts: the game folder has no uncommitted changes. Your own branch is remembered,
║  and a new one, auto/code-<time>, is made for the AI
║
║  ① [AI] Game developer: changes your Godot game (models appear as pink blocks made from the contracts)
║        │   (can't change acceptance scenarios, screenshot list, GUT, test driver or models; changes are blocked or undone)
║        ▼
║     Nothing changed → the last round's result is used, counted as “no changes”
║        ▼ Something changed
║  ② [Tool] Code checks: structure → import → startup → all scripts compile → unit tests → scenario tests → screenshots
║        ├─ Not passed → back to ①
║        ▼ Passed
║  ③ [AI] The visual reviewer looks at the screenshots, the code reviewer at what changed this round
║        ├─ Problems → back to ①
║        ▼ Passed
╚══════════════════════════════════════════════════════════════════
  │
  ▼
[You] Play it (released models are real, blocks stand in for the rest). If you like it, keep it (it is merged into your branch).
      Release all models and sounds in use
  │   Notes → [AI] turns them into draft checks → [Tool] tries them on the version you just played
  │         → [You] confirm them one by one → [Tool] adds them to the acceptance checks → stage two again
  │
  ▼
╔══ Stage three: assemble (command: python orchestrator.py run) ═══════
║  Round 1 doesn't call the game AI and checks right away:
║  ① [Tool] Are the models the released ones → checks with blocks → the same checks with the real models
║        ├─ Passes with blocks but not with real models → marked “It doesn't fit together”; next round the game AI adapts the code
║        ├─ Not passed → the game AI makes changes, then it's checked again
║        ▼ Passed
║  ② [AI] The visual reviewer looks at screenshots with the real models; if the AI changed code, the code reviewer looks too
║        ├─ A problem in the game → the game AI fixes it
║        ├─ A problem in a model (high or medium severity) → everything stops, that model's release is withdrawn,
║        │                                  the defects go into models/<name>/reopen.md, back to stage one
║        ▼ Passed
╚══════════════════════════════════════════════════════════════════
  │
  ▼
[Tool] Switches the game folder back to your own branch (the AI's changes stay in auto/<time>)
  │
  ▼
[You] Play the version with real models and see what changed. Keep it only if you're happy (it is merged into your branch)
```

**What a branch is** (this is about your game folder, not this tool's branches on GitHub): a git branch is like a save slot in a game. Your code is saved in your own branch (usually `main`). When the game is being made, the tool opens another slot, `auto/<time>`, and the AI only works there. Your own branch isn't touched. If you're happy, you merge the AI's progress back into it. If not, you just ignore it.

## When you use a plan

For a big game, stage two can be done one small task at a time (optional, see [usage.md](usage.md#the-plan-split-a-big-game-into-small-tasks-one-at-a-time)):

```
[You] Write your idea, or import a plan → [AI] splits it into small tasks (a draft) → [You] check, fix and confirm it
  │
  ▼
┌→[You] Press “Do this task”
│    ▼
│  Stage two, ① ② ③, but the AI gets only this task, may only touch the files it lists, and all earlier tasks' tests run again
│    ├─ Not passed → stops and says why. [You] write a note or change the task, then press again
│    ▼ Passed
│  [You] Play it
│    ├─ Change or discard → write why, the same task is done again
│    ▼ Keep
└──Do the next task if there is one. When all are done, go on to stage three
```

Making a model can also be a task in the plan, early or late. Do it as in stage one; it's done once you release it. You choose whether later tasks wait for it.

Why the AI doesn't do everything in one go: only you can tell whether it's fun. If something early on is wrong, everything built on it has to be redone. With one new thing at a time, you notice right away.

## Terms

- **Coordinator** (orchestrator): the ordinary program (not an AI) that decides who works in each round. Agents don't wake up by themselves, so something has to call them.
- **Gate**: a check that doesn't rely on an AI's judgment and only has the results passed and not passed. The app calls them “checks”.
- **Reviewer**: a completely new Claude opened for a single task. It doesn't know what the developer was thinking, so it won't make excuses for the work.
- **Headless mode**: no conversation on screen. `claude -p` gets a task and returns the result. It uses your Claude Code sign-in (subscription), not an API key.
- **Hook**: a program Claude Code runs automatically at certain moments. The one used here is PreToolUse (each time the AI wants to use a tool, this program is asked first).
- **Release**: copying the reviewed model.glb to `_released/` (without exporting it again) and saving its sha256 (a fingerprint of the content: if one character differs, the fingerprint is different).
- **Contract**: the part of a model's spec the game relies on, such as size, position of the origin, collision and names of animations.
- **Isolation**: a reviewer works in a folder in the system's temporary files that only has the screenshots and checklists (and reference pictures for models). It can't see the code or what the developer says about its own work.
