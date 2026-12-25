# This task

> You (the human) write this. **The more concrete the completion criteria are, and the easier they can be checked by a program or a reviewer, the less likely it is that the work never stops or stops too early.**
> Replace vague criteria (“nice”, “smooth”) with sentences that can be checked.

## Goal
【One sentence: what should be made or fixed this time.】

## Scope
- To do:
  - 【…】
- Not to do (so the developer doesn't change other things along the way):
  - 【…】

## Completion criteria (all of them must be met)
Automatic checks (run by the tool itself, no AI judgment involved):
- [ ] The game starts, all scripts compile, and there are no Godot error messages
- [ ] All unit tests (test/unit/) pass, and new features have tests
- [ ] All acceptance scenarios (acceptance/) pass: 【for example: press_key: pressing interact once raises the number on the label by exactly one】
- [ ] The structure check (checks/arch_check.py) passes: see “Code structure” in prompt.md for the rules
- [ ] The basics check (checks/basics_check.py) passes: all text is in the language table and translated, every action has a gamepad button, and saving goes through SaveFile

Reviewers:
- [ ] The visual reviewer answers “yes” to every line of checks/visual-checklist.md
- [ ] The code reviewer finds no high or medium problems

## Limits
- 【Same as in prompt.md, or add more here】

## Notes
- 【Any background the developer should know】
