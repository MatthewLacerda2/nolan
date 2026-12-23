# Nolan

Procedural asset generators for games built on [rusty](https://github.com/MatthewLacerda2/rusty). Each generator (a "family") builds
assets in headless Blender 5.2 at development time; the game ships the baked result.
Output is a GLB file plus a JSON sidecar that the engine's texture program reads.
The same generator, parameters and seed always give the same files.

Three families so far, each documented in its own folder:

- `buildings`: NYC-style buildings (`families/buildings/README.md`)
- `cars`: traffic cars of about 1995-2015 (`families/cars/README.md`)
- `vessels`: things spun from a profile, cups first (`families/vessels/README.md`)

## Layout

- `core/` code shared by every family
  - `export.py` GLB export, the JSON sidecar, triangle counts
  - `preview.py` low-cost Cycles preview renders, with the CPU/GPU choice
  - `views.py` the named preview views, one list for every tool
  - `sheet.py` contact sheets: many assets on a grid in one scene
  - `materials.py` shared per-role materials and the `Col` colour attribute
  - `uv.py` box-projected UVs in metres
  - `shapes.py` axis-aligned boxes built into a BMesh
  - `revolve.py` a profile spun around Z into a closed, thick-walled solid (vessels)
- `families/` one subpackage per family
  - `buildings/` NYC-style buildings: generator, Blender add-on, its own tools and docs
  - `cars/` traffic cars: generator, contact-sheet tool and docs
  - `vessels/` cups (mug, teacup, espresso cup, tumbler, goblet, beaker) and their saucers
- `tools/generate.py` the command line: builds one asset, or a batch, of any family
- `tools/contract.py` the family contract the command line relies on, and its check
- `tests/` one test file per family or `core/` technique and one for the command line,
  run inside Blender

## Generating an asset

The family is the first argument after `--`; its options follow.

```sh
blender -b --factory-startup -P tools/generate.py -- buildings \
    --archetype brownstone --floors 4 --width 6.5 --depth 14 --seed 3 \
    --out out/buildings/brownstone.glb --preview out/buildings/brownstone.png
```

Options common to every family: `--seed` (default 0), `--out` (GLB; the sidecar
`<out>.json` is written next to it), `--preview` (PNG), `--view` (what the preview shows,
below), `--preview-device auto|CPU|GPU` (`auto` picks whichever is less busy), `--blend`
(.blend, saved uncompressed). It prints
the triangle count per object, and the total beside the kind's suggestion and ceiling.
`-- --help` lists the families and `-- buildings --help` the family's options.

A preview's `--view` is one of `core/views.py`: `front` (three-quarter, the default),
`side`, `rear` (three-quarter), `above`, `eye-level` (from 1.7 m up, where a person would
stand; a tall building runs out of the top) and `close-up` (a part by its front, filling
the picture). A preview judges shape: it has no textures, its sky puts a horizon in paint
and glass, and smooth materials wear a clear coat for the render alone.

## Generating a batch

```sh
blender -b --factory-startup -P tools/generate.py -- cars --kind sedan \
    --count 12 --seed 1 --out-dir out/cars/sedan_batch
```

`--count N` builds N assets from consecutive seeds starting at `--seed`, in one Blender
process, into `--out-dir`:

- `<kind>_<seed>.glb` and its sidecar `<kind>_<seed>.json` per asset, byte-identical to
  the same asset built alone with `--seed` and `--out`.
- `manifest.json`: the family, `argv` (the arguments as given, less `--out-dir`, so
  `generate.py -- <argv> --out-dir <dir>` rebuilds the batch) and per asset its seed, file
  names, total triangles and the `variants` its seed chose. Nothing from the machine.
- `sheet.png`, a contact sheet of the whole batch at 1280 x 720 at most: 6 columns by 4
  rows, so past 24 assets `sheet_01.png`, `sheet_02.png`, ... `--no-sheet` skips it.

A batch is one kind; the family's other options apply to every asset. `--out`,
`--preview`, `--view` and `--blend` are for one asset and are refused with `--count`.

## Tests and gates

```sh
make gates                        # syntax, pure, contract, every test file: what CI blocks on
make test T=tests/test_cars.py    # one test file
```

Each test file runs inside headless Blender and logs to `.gates/`; preview images go
to `tests/out/`. `BLENDER=<path>` names a Blender other than the one on `PATH`. How
work is done here (issues, branches, reviews, merging) is in `CLAUDE.md`.

## Conventions

- Dimensions are metres, Z is up, and the asset stands on z = 0.
- One object per material role, so a scene batches by material. Parts the engine
  moves, such as wheels, are their own objects with the origin at their pivot.
- Materials are shared per scene (`<Prefix>_<role>`); each asset's own colours live in
  the corner colour attribute `Col`, exported as COLOR_0 (`core/materials.py`).
- One box-projected UV map in metres (1 UV unit = 1 m), for tiling textures.
- Output is deterministic: no clock, no unseeded randomness.

## Adding a family

Make a subpackage `families/<name>/`. `tools/generate.py` finds it by listing
`families/` and uses these names from its `__init__.py`:

- `DESCRIPTION` one line for the CLI help.
- `add_arguments(parser)` adds the family's own options to its argparse subparser,
  never one the tool owns (`--seed`, `--out`, `--count`, ...: `add_common_arguments` in
  `tools/contract.py`).
- `generate(args) -> (objects, sidecar)` builds into the current (empty) scene from the
  parsed args (`args.seed` included) and returns the list of Blender objects to export
  and a plain dict that is written as the JSON sidecar. The sidecar carries top-level
  `family`, `kind` and `variants` (the choices the seed made): a batch names its files
  and fills its manifest from them, and the tool stops on a sidecar without one
  (`tools.contract.check_sidecar`).
- `triangle_targets(args) -> (suggestion, ceiling)` the chosen kind's two triangle
  counts. Keep them in the kind's data: the **suggestion** is what a typical seed takes
  (a signal, printed beside the actual count), the **ceiling** a hard limit set several
  times higher, which the family's tests hold for the heaviest spec. Reaching it means
  the asset needs optimising, never trimming the shape to fit.
- `PREVIEW_SEE_THROUGH` (optional) material names drawn partly transparent in previews.

Import `bpy` and the family's Blender modules inside `generate`, so the family's pure
modules can be imported and tested without Blender. `make contract` checks the names
above and the options. Shared helpers go in `core/` only
once a second family needs them. Add a `tests/test_<name>.py`, with a **seed sweep**: a
test named `test_every_seed_*` that plans every kind over thousands of seeds (each
structural option forced over a shorter run, a few huge seeds), without Blender, and
holds the family's rules on each plan: nothing below z = 0, dimensions inside the kind's
ranges, no part where it cannot be. `make contract` fails a family without one; the
vessels sweep is the model.

## Files

- `out/` is generated output: rebuildable from generator, parameters and seed, and not
  committed.
- A one-off part made by hand or downloaded may be committed as a small `.blend` file,
  saved uncompressed (git stores uncompressed files better).
- A part Claude models is kept as the script that makes it, not as a `.blend`.

## Not built yet

- `core/parts.py` for loading one-off parts.
- More families, and more vessel kinds (vase, bottle, bowl) beside the cup.
- An MCP wrapper around the CLI.
