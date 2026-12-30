# Realistic scene notes

What makes two Blender scenes look real, with the exact values, for use while building the room.
Values were read from the code and briefs. Nothing was run and no scene, texture or model was copied.

- **BY** = `E:\agent-demos\prompts\backyard-pov` (normal lived-in house; closest to our flat)
- **HT** = `E:\gary-hometown-3d` (old farmhouse; the wear is far too heavy for us, but its light was measured against 52 real photos)

| File | About |
|---|---|
| [light.md](light.md) | Sun, sky, windows, lamps, render settings |
| [materials.md](materials.md) | Colour, roughness, bump per material |
| [randomness.md](randomness.md) | How far off-square things are |
| [wear-and-dirt.md](wear-and-dirt.md) | Where dirt goes and how much |
| [camera.md](camera.md) | Lens, height, focus, exposure, phone look |

## The seven things that matter most

1. **Light first.** HT's biggest jump came from two numbers: sun 5.2 -> 3.7, sky fill x2.3. Shadows had been 4 stops too dark and yellow; on real sunlit walls they are 0.7-1.8 stops darker and slightly blue.
2. **No constant roughness.** Every material varies by about +-0.1. This shows most where light grazes a floor.
3. **No pure colour.** Albedo stays within 0.04-0.8. Strong colour only on a few small things.
4. **Dirt has a cause.** Hands, shoes, water, gravity. Large areas stay clean. Evenly spread stains look fake at once.
5. **Nothing is square.** Furniture 0.5-4 deg off, cabinet doors about 0.3 deg and 1 mm off.
6. **Things overlap.** In real rooms half the objects are partly hidden. Everything separate and fully visible = showroom.
7. **Rounded edges and tight contact.** 1-4 mm bevels; everything touches what it stands on.

## Our room now, compared with this

From `interior.py` and `flat_101_actual.py`. Suggestions only, nothing was changed.

| Now | Try |
|---|---|
| Wall paint: one flat colour, roughness .85 / .80, no bump | Roller texture, roughness .42-.62, faint marks ([materials](materials.md), [wear](wear-and-dirt.md)) |
| `tile_mat`: constant roughness .1-.12, the two tile colours only 5% apart | Per-tile tone, roughness .07-.20, dull walking path |
| `glass_mat`: fixed 7% reflection, perfectly clean | Reflection by angle plus thin dust |
| Light comes from `sky.hdr` alone, strength 1 | Separate sun lamp, sky brightness for light and for view set apart |
| `sample_clamp_indirect` 4 | 10 (both projects); 4 cuts bounced light |
| Lenses 15-20 mm (84-100 deg wide, on a 36 mm sensor) | 22-24 mm where the room allows |
| Furniture parallel to the walls | Turn each piece 0.5-4 deg |

Order: light -> floor and wall roughness -> small rotations -> wear -> small objects -> camera finish.

## Limits

- Ours is a newer flat with vitrified tiles. Use BY's wear at roughly a quarter to a half, and only HT's *logic* for dirt. That fraction is my judgement, not a value from the projects.
- Both target Blender 5.2; ours is 4.5 LTS. The values carry over, but some Python calls may differ.
- BY's `settings.json`, `light.json` and textures are not in its repo, so its exact sun lamp strength is unknown.
- HT is not perfect: AI judges picked out all 12 of its frames from real photos. Its own list of faults: weak contact shadow under the feet, too many matching old objects, clean boxes up close.
