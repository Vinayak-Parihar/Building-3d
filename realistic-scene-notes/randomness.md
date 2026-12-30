# Randomness

Fixed seed everywhere, so every render matches. +- without "max" is one standard deviation (normal distribution).

## Furniture and fittings

| | Amount | From |
|---|---|---|
| Coffee table turned | 3 deg | BY |
| Rug / sofa / TV unit / shelf turned | 2.2 / 1.0 / 0.6 / 0.5 deg | BY |
| Dining table turned | 4.2 deg | HT |
| General placing rule | 1-5 deg, uneven gaps, no rows | HT |
| Cabinet door: swing | max 0.35 deg | BY |
| Cabinet door: tilt in its frame | max 0.16 deg | BY |
| Cabinet door: position | max 0.8 mm sideways, 1.6 mm in height | BY |
| Drawer front | max 1.2 mm, 0.2 deg | BY |
| Switch plates | +-0.8 deg | BY |
| Screw slots | any angle | BY |
| Stacked papers | max 12 mm, 5 deg | HT |
| Stacked stools | max 5 mm, 0.9 deg | HT |

## Floor boards (BY)

| | Amount |
|---|---|
| Length | 28-162 cm; joints at least 10 cm from the neighbours' |
| Gap | 0.42 +-0.22 mm (0.12-1.3) |
| Bevel | 0.85 +-0.2 mm |
| Height step | +-0.12 mm (max 0.3) |
| Tilt | +-.0011 (about .06 deg) |
| Brightness | +-13.5%; 7% of boards another 20% darker |
| Grain | random part of the texture, half of them flipped |

For tiles, the tilt matters most: each tile then catches the light a little differently. Start with tilt +-.0005, height +-0.1 mm, brightness +-3% (my starting guess for vitrified tiles).

## Edges and flatness

| | Amount |
|---|---|
| House trim | 2 mm bevel, 2 segments (BY) |
| Cabinet doors | 2.2 mm (BY) |
| General default | 4 mm, 2 segments (HT) |
| Walls and long trim | wavy by 0.35 mm on trim (BY) |
| Old wood | bent 4 mm (HT) |

Several of our boxes use `bevel=0`: ceiling border, cabinets, tile ledge. Those razor edges are easy fixes.

## Small things

- Mix sizes, ages and styles. BY: second-hand next to flat-pack.
- Repeated items (leaves, crumbs, books): several prototypes, random turn, scale about .85-1.15.
- Crumbs gather near their source and along walls. BY floor crumbs: 0.4-2.6 mm, clustered at the door, the wall edges and under the dining table.
- Cloth is simulated once, then saved as a still mesh. Cables sag and lie on the floor.
- Restraint: "a normal tidy-ish person, not a hoarder" (BY).
