# Making characters (people and animals)

[繁體中文](../characters.md) · **English**

When you create the model, tick “This is a character”, choose a style, then press “Tick the usual steps for a character”. Each of the three styles works differently. What follows is about letting the AI make it. You can also use a ready-made character or your own.

| Style | Where the body comes from | Anything else to install |
|---|---|---|
| Low-poly, plain colors; Hand-painted cartoon | The AI can write a script that makes it from scratch | No |
| Realistic | The MPFB add-on creates it from your settings. The AI then brings it to game size, adds a skeleton and animates it | Yes, see below |

## Realistic people: set up once

You need two things made by others. Both are free. They aren't included in the tool, so install them yourself:

| What | What it's for | License |
|---|---|---|
| [MPFB](https://static.makehumancommunity.org/mpfb.html) (MakeHuman's add-on for Blender) | Creates the body | The program is GPL-3. The people it creates are CC0 and can go into your own game |
| [MakeHuman system assets](https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html) (asset pack, about 270 MB) | Hair, clothes, skin, eyes | CC0 |

1. Open Blender (the same one the tool uses). Go to Edit > Preferences > Get Extensions, search for MPFB and press Install.
2. Download the asset pack's zip file from the link above. Don't unpack it.
3. In the 3D view, press N to open the panel on the right and choose the MPFB tab. Under Apply assets > Library Settings, press Load pack from zip file and choose the file. Blender freezes for a moment while installing. Restart Blender afterwards.
4. Run `python orchestrator.py person --list` (or press “List the hair, clothes and skins I can choose” on the model's page). If it lists names, everything is installed.

Please use the current official asset pack. Very old versions are marked AGPL instead of CC0, and the tool warns you about them. Some other asset packs are CC-BY (mostly those with 02 or 03 in the name, see the [list of asset packs](https://static.makehumancommunity.org/assets/assetpacks/index.html)) and need credit. The tool writes the licenses it can find into `SOURCES.md`, and you fill in the rest. Keep MPFB's folder in its default place, or the tool can't find the assets.

## Realistic people: each time

1. Create the model: tick “This is a character”, choose the realistic style and press “Tick the usual steps for a character” (Detailed model is set to “ready-made asset”).
2. On the model's page, edit “person.json Person settings” and save:

   | Field | What to write |
   |---|---|
   | `gender` | `male` or `female` |
   | `age` | 18 to 90 (the clothes are made for adults) |
   | `height` | Height in meters, 1.4 to 2.1 (from the soles of the shoes to the top of the head, without hair) |
   | `muscle`, `weight` | 0 to 1, where 0.5 is average |
   | `race` | The mix of face types, such as `{"asian": 1}`. You can mix `asian`, `caucasian` and `african` |
   | `skin`, `hair`, `eyebrows`, `eyelashes`, `eye_color` | Names of assets. Except for `skin`, write `null` for none |
   | `clothes` | Names of clothes and shoes, at least one |

3. Press “Create the person”, or run `python orchestrator.py person <model name>`. No AI is used, and it takes about ten seconds to a minute. This creates `inputs/high.blend` and fills in sources and licenses. If the size in spec.json isn't filled in yet, the measured size is used. The previous detailed model is moved to `inputs/_old/`.
4. Open `inputs/high.blend` in Blender and take a look. If you don't like it, change the settings and press it again. You can also change it in Blender yourself and just save.
5. Fill in spec.md (which animations, what they look like), then let the AI make the model.

Images are reduced to 2048, and a whole person has a little over 20,000 triangles, which suits a main character. For games with many people on screen, lower `max_triangles` and `max_texture` in spec.json.

## What we have tried

| Method | Result |
|---|---|
| Low-poly: a person built from tubes with 6 to 8 sides | Works. About 1200 triangles, shape and animation both passed the checks |
| Cartoon: tubes and egg shapes, face in layers, hair in strands | Works. About 13,000 triangles, shape and animation both passed the checks |
| Realistic: the AI sculpts body and face from scratch | **Doesn't work.** Even with 60,000 triangles it looks like a mannequin. Face, lips and neck aren't natural, and there is no skin texture |
| Realistic: created with MPFB, reduced, materials reconnected, original weights kept | Works. About 20,000 triangles. With another gender, height, hair and clothes, the same modeling and animation scripts passed the checks without changes |
| Changing the color of clothes by coordinates | Doesn't work, the edges are jagged. The color now depends on the ring number instead |
| Automatic weights for a body made of parts | Not used. Bones are assigned by name with a gradual change near the joints, so the result is always the same and never spreads to other parts |
| Turning the wrist using the direction of the whole model | Doesn't work. With a bent elbow the hand swings in front of the belly. It now turns around the bone's own length |

What still isn't good enough: the hairline of realistic people is too even and slightly jagged, and their eyes look a little lifeless. Cartoon characters only have plain colors, without painted patterns. Low-poly faces are very simple. Animals haven't been tried yet.
