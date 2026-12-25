# How the tool calls Claude Code

[繁體中文](../claude-code.md) · **English**

The “coordinator” below is `orchestrator.py`, the ordinary program (not an AI) that decides who works when.

## Sign-in and billing

The coordinator calls Claude Code with `claude -p`. It uses your Claude Code sign-in (your subscription's usage), not an API key.

Note: if the environment variable `ANTHROPIC_API_KEY` is set on your computer, `-p` always uses it, and you are billed separately by API usage. If you don't want that, don't set it.

## Command options

| Option | Meaning |
|---|---|
| `-p` | Headless mode: no conversation on screen. It reads the prompt, does the work, prints the result and ends. The prompt is sent through standard input, so the command line doesn't get too long |
| `--output-format json` | Prints one JSON object: `result` is the AI's answer (the coordinator saves it, then reads the verdict and defects from the JSON block at the end of a review), and it also has the usage of this call (`total_cost_usd`, `modelUsage`). If it can't be read, it is treated as plain text. The work goes on, only the usage is unknown |
| `--settings <file>` | Loads extra settings. The file is created in the system's temporary files before each call and deleted afterwards. Every role gets `claudeMdExcludes`, which skips the `CLAUDE.md` in the tool's folder (see below). Developers also get the file guard hook (`gates/guard.py`), which learns from the environment variable `FLOW_GUARD_RULES` which files may be changed |
| `--tools <list>` | Limits which tools this agent has. The visual reviewer only gets `Read`, and its allow list says `Read(./**)`, so it can only read its own isolated folder, can't see the project's code and can't change anything |
| `--allowedTools <list>` | Tools that need no permission. In headless mode nobody can press “Allow”, so anything not listed is refused |
| `--permission-mode` | `acceptEdits` for developers (they can change files directly), `dontAsk` for reviewers (anything not on the allow list is refused) |
| `--model` | Optional: which model to use. Each role can have its own (see below). If not set, Claude Code's default is used |
| `--max-budget-usd` | Optional: the most one call may cost (`max_budget_usd_per_call` in `flow.config.json`). This is an estimate from API prices, not a real bill on a subscription, so you can leave it at `null` |

## Which CLAUDE.md files are read

Claude Code automatically reads `CLAUDE.md` in the working folder and in every folder above it.

| File | Claude Code you open yourself | AI called by the coordinator |
|---|---|---|
| [CLAUDE.md](../../CLAUDE.md) in the tool's folder (tells an AI how to run this tool, in Chinese) | Reads it | **Skips it**, or the AI making models and writing the game would mix up its job |
| The game folder's own `CLAUDE.md` (if you put one there) | Only if opened there | Read by the AI that writes the game and the one that reviews its code |
| Your personal `~/.claude/CLAUDE.md` | Reads it | Reads it. Its rules also affect the AI that makes models, writes the game and reviews |

This was confirmed on 2026-12-24 with Claude Code 2.1.325 and a pretend server on the same computer. `claude -p` silently ignores a settings file with the wrong format, so `CLAUDE.md` also says at the top that an AI called by the coordinator can ignore it.

## Language

The instructions given to the AI are always in Chinese. If you use the tool in another language, a paragraph is added that asks the AI to write everything meant for people (reviews, notes, reports) in that language. The words the program looks for stay the same, so results are judged in exactly the same way.

## Format of a review

A reviewer first explains in words, then adds a ```json block at the end. The coordinator only reads that block:

```json
{
  "verdict": "CHANGES_REQUESTED",
  "defects": [
    {"severity": "中", "target": "模型", "model": "axe", "where": "01-overview, middle", "problem": "the axe looks like a hoe"}
  ]
}
```

- `verdict`: `APPROVED` or `CHANGES_REQUESTED`
- `defects[].severity`: `高` (high), `中` (medium) or `低` (low)
- `defects[].target`: `遊戲` (game) or `模型` (model). Only the visual reviewer of the game writes this. If it is `模型`, `model` is needed too
- `defects[].where`, `defects[].problem`: where it is and what's wrong

What happens if the format is wrong is in [rules.md](rules.md#when-it-stops). The full instructions for each role are in `agents/`.

## Choosing a model for each role

In `flow.config.json`:

```json
"model": null,
"models": {
  "model_dev":    "claude-opus-5-6",
  "model_visual": "claude-sonnet-5-6",
  "model_code":   null,
  "game_dev":     "claude-opus-5-6",
  "game_visual":  "claude-sonnet-5-6",
  "game_code":    "claude-sonnet-5-6"
}
```

| ID | Role |
|---|---|
| `model_dev` | Model developer |
| `model_visual` | Model visual reviewer |
| `model_code` | Model code reviewer (off by default, see `model_reviewers`) |
| `game_dev` | Game developer |
| `game_visual` | Game visual reviewer |
| `game_code` | Game code reviewer |
| `feedback` | Playtest notes organizer |
| `plan` | Task planner |
| `find` | Model finder (only thinks of keywords and picks results, so a cheaper model is fine) |

The order is `models.<ID>`, then `model` if that is empty (`null`), then Claude Code's default. For every call, the terminal shows which model the role uses.
