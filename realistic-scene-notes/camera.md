# Camera

## Lens and position

| | BY (eye) | HT (phone) |
|---|---|---|
| Horizontal view | 78 deg = 22 mm | 74 deg = 24 mm |
| Height standing | 1.68 m | 1.52 m above the floor |
| Height seated | 1.17 m | about 1.07 m |
| Aperture | f/4.4-7.9 (pupil 2.8-5 mm) | f/6.5 |
| Motion blur | 180 deg shutter | 1/50-1/150 s inside |

(mm on a 36 mm wide sensor.) Our cameras are already at a natural height, 1.46-1.58 m, but 15-20 mm is wider than either project.

For stills:
- Stand where a person would stand. Let something close to the lens be cut off or soft.
- Roll the camera slightly. HT has a constant 0.7 deg plus slow drift.
- Focus on one object; depth of field stays small.

For 360 photos, lens, focus and roll do not apply. Only light, materials, wear and the finish below do.

## Exposure

- **Expose for the room and let the window go bright**, but keep something visible outside. In real photos taken from a dark room toward a door, blown-out area is at most 10%.
- BY settled exposure: room about +0.6 EV, garden about -2.8 EV.
- HT phone: indoors white balance is only partly corrected (about 30%), so a little colour cast stays.

## Finish (after the render)

Clean renders look like animation. HT's order and values, `post/params.json`:

| Step | Value |
|---|---|
| Barrel distortion | 0.6% |
| Colour fringing in corners | 0.5 px |
| Vignette | 0.3 stop (BY: .05) |
| Bloom radius | 10, 40, 160, 520 px |
| Bloom weight | 1%, 0.5%, 0.3%, 0.25% |
| Noise | rises with ISO, strongest in the dark, then smoothed as phones do |
| Shadow lift | .17 normal, up to .44 facing a bright door |
| Black level | indoors 8-10 of 255, never 0 |
| Saturation | 1.2 (on HT's own tone curve, not AgX) |
| Sharpening | radius 0.8 px, amount 1.25, thin edge only |

Pixel sizes are for 1920 px width; scale them up for 4096. BY uses much gentler sharpening (.18) and grain (.0032).

**For ours:** keep AgX, add light bloom, 0.1-0.3 stop vignette (not on 360 photos) and very fine grain. Test "Medium High Contrast" against the plain AgX look, since it darkens shadows.

## If we make a moving tour

- BY head turn: median 13 deg/s, under 77 deg/s for 95% of the time. Eyes start first, then the head follows and settles.
- HT walk bob: 13.5 mm up-down, 12.5 mm side to side. Turns overshoot by about 3.5% and come back.
- HT auto exposure waits about 4 frames, ignores changes under 0.22 stop, darkens faster (8 stops/s) than it brightens (4.5).

## Check

Put the render next to a real photo of a similar room, write down the three most fake things, fix them, repeat. BY asked for at least three rounds, HT for five.
