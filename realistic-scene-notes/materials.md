# Materials

Colours are linear RGB, as typed into Principled BSDF. "Bump" is the Distance in mm.

## Rules

- Every colour gets slow noise (+-8-20%), every roughness +-0.08-0.1 at another noise scale.
- Each object gets its own brightness: Object Info > Random, +-8-20%.
- Never let a texture repeat visibly: mix two copies at different size and rotation (BY paint: 1.2 m and 0.97 m, turned 1.9 rad).
- Keep one material's roughness range entirely below or above .27. Where it crosses, the Cycles denoiser draws a map-like outline (found on our fridge).
- Specular IOR Level stays .4-.5; cloth .2-.28.

## Walls and trim (BY)

| | Colour | Roughness | Bump |
|---|---|---|---|
| Wall paint | (.73, .715, .668) | .62, down to .42 on touched-up or greasy spots | roller texture 0.78, nail and filler marks 1.6 |
| Ceiling | (.79, .785, .76) | .85 | 0.95 |
| White trim | (.775, .76, .70), patches to (.735, .695, .585) | .33 +-.11 | brush 0.16, dents 1.1 |
| White plastic switch | (.725, .715, .675) | .38 | 0.02 |

White is never above about .8. Roller marks: 22.5 cm strips, overlapping, slightly different gloss. Brushed band about 6 cm wide along edges.

## Floor

BY wood, the hero surface. Roughness is a sum:

| Part | Adds |
|---|---|
| Base | .205 |
| Random per board | +-.055 |
| Walking path | up to +.19 |
| Mop and foot haze | up to +.15 |
| Scratches | up to +.24 |
| Dirt | up to +.38 |

Bump: finish ripple 0.075, grain and scratches 0.10. Anisotropic .22.

**For our vitrified tiles** use the same sum with a base of .07-.10 and small additions. Glazed tile in BY:

| | Colour | Roughness | Bump |
|---|---|---|---|
| Tile | per tile between (.70, .66, .57) and (.80, .775, .70) | .07-.20 | 1.6, strength .10 (slightly wavy) |
| Grout | patchy (.36, .32, .26) to (.56, .52, .45) | .92 | 0.8, strength .3 |

## Wood furniture

| | Roughness | Note |
|---|---|---|
| Oak cabinets (BY) | .34-.52 | each board .82-1.12 brightness; .10 shinier round the knob |
| Veneer unit (BY) | .40-.58 | worn edge (.42, .33, .22) |
| Dark old furniture (HT) | .28-.75 | bump 1.5; edges use a lighter worn material |

## Fabric (BY)

| | Colour | Roughness | Sheen |
|---|---|---|---|
| Armchair linen | (.205, .185, .105) | .88 | .32 |
| Sofa wool | (.37, .32, .245) | .92 | .28 |
| Cream pillow | (.50, .45, .36) | .95 | .50 |
| Bouclé throw | from scan, x0.8 | .97 | .50 |

- Sheen roughness .45. Real weave normal map, strength 1.2-1.6, tile about 27 cm x 0.75-1.
- Rubbed spots (arm tops, seat front): roughness .47, weave at 35%, sheen at 15%.
- **Curtain linen**: colour (.66, .61, .52), roughness .92, 58% translucent (hems 34%), 2-34% see-through between threads.
- **Rug**: real tufts, 3.6 mm apart, 8.8 mm high, 4.8 mm where worn, crushed under table legs.

## Glass (BY)

- Thin sheet: Transparent + sharp Glossy. No refraction, no thickness.
- Transparent tint (.955, .972, .962).
- Reflection by angle: r = .042 + .958 x facing^5, then 2r/(1+r) for two faces. About 8% head-on, near 100% at the edge.
- Dirt cover: haze .0025 + dust x .055 + finger marks x .05 + dried drops x .09; divide by the view cosine (min .18), cap .6. Dirt is 40% diffuse, 60% translucent, so it lights up against the sun.
- Shadow rays: plain transparent (.88, .89, .88), so sun still enters.
- Each pane bulges about 0.7 mm and tilts about .05 deg, so reflections bend.

## Metal, plastic, stone

| | Colour | Roughness |
|---|---|---|
| Brushed steel (BY) | (.60, .59, .57) | .20-.42, water rings +.35 |
| Satin nickel handle (BY) | (.57, .52, .455) to (.68, .63, .565) | .20, smears +.20 |
| Aged brass (BY) | (.50, .34, .15) to (.30, .19, .085) | .24-.49 |
| Black plastic (BY) | (.012, .012, .013) | .42 |
| White plastic (HT) | (.68, .66, .60) | .40 |
| Porcelain (HT) | (.72, .71, .67) | .12 |
| Speckled counter (BY) | base (.30, .262, .215) to (.375, .335, .28), two speckle sizes | .24-.46, wiped patches +.10 |
