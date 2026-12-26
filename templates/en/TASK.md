# This task

> You (the human) write this. The clearer it is, the closer the result is to what you want. The AI decides anything you leave out.
> **Write “Done when” as sentences that can be checked**, with numbers if you can. Words like “nice” or “smooth” mean something different to everyone.

## What to do
- 【One thing per line: what should be made or fixed this time】

## What not to do
- 【Things the AI tends to add on its own】

## Done when (all of them must be met)
The result you want:
- [ ] 【One per line, for example: hitting the post pauses for a moment and throws up sand】

Automatic checks (run by the tool itself, no AI judgment involved):
- [ ] The game starts, all scripts compile, and there are no Godot error messages
- [ ] All unit tests (test/unit/) pass, and new features have tests
- [ ] All acceptance scenarios (acceptance/) pass: 【for example: press_key: pressing interact once raises the number on the label by exactly one】
- [ ] The structure check (checks/arch_check.py) passes: see “Code structure” in prompt.md for the rules
- [ ] The basics check (checks/basics_check.py) passes: all text is in the language table and translated, every action has a gamepad button, and saving goes through SaveFile

Reviewers:
- [ ] The visual reviewer answers “yes” to every line of checks/visual-checklist.md
- [ ] The code reviewer finds no high or medium problems

## Notes
- 【The limits in prompt.md apply. Add anything else here, or delete this line】
