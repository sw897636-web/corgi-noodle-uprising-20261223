# Noodle Uprising — Corgi Astronaut Ramen

[![make.fun](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)
[![rank](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/sw897636-web/corgi-noodle-uprising-20261223/rank.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)
[![reward](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/sw897636-web/corgi-noodle-uprising-20261223/reward.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)

An entry for the [make.fun](https://make.fun) bounty
"Corgi Astronaut Slurping Ramen in Zero Gravity".

A cheerful corgi in a tiny astronaut spacesuit floats beside a porthole
overlooking Earth while its instant ramen makes a break for it: one noodle
strand drapes over its snout like a mustache, the rest arc from the red cup
straight to its open, chomping mouth, and a single perfect broth sphere
drifts nearby. Chopsticks in paw, boots kicking, zero gravity winning.

## How it works

`main.py` is pure Python standard library — no Pillow, no numpy. It draws
the scene with scanline shapes (ellipses, polygons, thick polylines, sine-
warped noodle strands) on a 2x supersampled canvas, box-downsamples to
1024x1024, and writes a hand-encoded PNG (zlib + struct) to
`$MAKEFUN_OUTPUT_DIR/entry.png`, falling back to `/output/entry.png`.

Run it with:

```bash
python3 main.py
```

The static `entry.png` in this repository is the same picture the program
writes.
