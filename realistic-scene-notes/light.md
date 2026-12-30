# Light

## Sun and sky

| | HT | BY |
|---|---|---|
| Sun strength | **3.7** (was 5.2) | not in repo |
| Sun colour (linear) | (1, .905, .78) | "warm but not orange" |
| Sun angular size | 0.7 deg | 0.533 deg (true size) |
| Sun height | 28 deg (8-9 am) | 35 deg (late afternoon) |
| Sky seen by camera and reflections | 0.7 | same as lighting |
| Sky used for lighting | 0.7 x 2.3 = **1.61** | same as seen |
| Sun inside the HDRI | clipped to 5 for lighting | painted out, replaced by a lamp |

- Use a **sun lamp for sunlight and the HDRI only for sky**. Shadows are sharp and there is less noise.
- To split "seen" and "lighting" sky: Light Path node, max(Is Camera Ray, Is Glossy Ray) picks the strength. With window glass, include Is Transmission Ray too.
- World sampling: manual, map resolution 1024.

## Inside

- **Daylight only for day shots**: lamps off, far side of the room allowed to go dark (BY).
- **Area-light portal** in every window and door opening, facing in, the size of the opening. HT: less than half the noise. We already do this.
- Sunlit floor patch is the main bounce light. Plan where it lands.
- Sheer curtains glow: 58% translucent, see [materials](materials.md).
- BY brightness, scene units: sunlit white card 16, sunlit lawn 2.5, room walls .05-.3. So walls are about 6-8 stops below a sunlit white card.
- Never fill the shadows until the room is evenly lit. That is the "studio" look.

## Measured from real photos (HT)

| | Real |
|---|---|
| Shadow vs sunlit part, white wall outdoors | 0.7-1.8 stops darker, bluish (b* -7 to +1) |
| Near-black area (<40/255), old living room | 12-46%, median 32% |
| Blown-out area (>=250), same rooms | 0-11%, median 1% |
| Median saturation, all scenes except trees | 15-23% |
| Old white wall, inside | L* 52-77, b* only 8-12 (less yellow than you expect) |

These rooms have one door and few windows; a bright flat will have less black. Still check that some corners are truly dark.

## Evening lamps

| | Colour (linear) | Size |
|---|---|---|
| HT warm lamp default (its internet café scene) | (1, .72, .42) | 3 cm radius |
| Ours, `WARM` | (1, .87, .71) | 4-5 cm |

In the same café scene the night sky is nearly nothing: (.01, .012, .02) top, (.02, .02, .025) low, strength 0.4.

## Cycles

| | BY | HT | Ours |
|---|---|---|---|
| Samples | 48 in the finished film | 160 | 20-24 |
| Adaptive threshold | .02-.05 | .01 (off for the final) | .03 |
| Max / diffuse / glossy bounces | 10 / 5 / 4 | 10 / 6 / 4 | 9 / 5 / 4 |
| Transmission / transparent | 8 / 32 | 8 / 24 | - / 16 |
| Clamp direct / indirect | 0 / 10 | - / 10 | - / 4 |
| Filter glossy | 1.0 | 0.5 | 0.5 |
| Caustics | off | off | off |
| Light tree | on | on | default |

Denoiser in both: OpenImageDenoise, albedo + normal, prefilter Accurate. BY's blind still tests could not tell 48, 64 and 96 samples apart.
