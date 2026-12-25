# Visual checklist (grows over time; lines are only added, never removed)

> This list is given word for word to the visual reviewer, who only sees the pictures and checks every line in every round.
> **Whenever something looks wrong to you while playing, add a line** (command: `python orchestrator.py add-check "…"`).
> That way a fixed mistake can't come back, and your eye gradually becomes part of the process.
>
> How to write it: a sentence that can be answered with yes or no by looking at a picture. Don't write “should look nice”.

## General
- No objects float in the air, and none are stuck in the ground in an unnatural way.
- No black patches, stretched textures, broken images, or jagged or torn triangles.
- All text on screen is complete, not covered and not cut off at the edges.
- No text shows empty boxes for missing characters, and no keys (such as MENU_RESUME) are shown as they are.
- Tools, characters and props have believable proportions (not as thick as a club, not as thin as paper).

## Examples (from real changes; use them to see how lines are written, delete the ones you don't need)
- The axe has to look like an axe: the cutting edge runs parallel to the handle, and it is swung sideways. If the edge is at a right angle to the handle, it looks like a hoe, which is not acceptable. (The player noticed “that's a hoe”)
- Chopping leaves a V-shaped notch: from the side you see a slanted V, not just a round hole in the trunk.
- The tree only falls when the notch is deep enough. Falling with a shallow notch is not acceptable.
- The axe's handle and head must not be too thick or bulky.
