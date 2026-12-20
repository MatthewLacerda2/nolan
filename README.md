# Nolan

Procedural asset generators for games built on [rusty](https://github.com/MatthewLacerda2/rusty). Each generator (a "family") builds
assets in headless Blender 5.2 at development time; the game ships the baked result.
Output is a GLB file plus a JSON sidecar that the engine's texture program reads.
The same generator, parameters and seed always give the same files.

Two families so far, each documented in its own folder:

- `buildings`: NYC-style buildings (`families/buildings/README.md`)
- `cars`: traffic cars of about 1995-2015 (`families/cars/README.md`)

## Layout

- `core/` code shared by every family
  - `export.py` GLB export, the JSON sidecar, triangle counts
  - `preview.py` low-cost Cycles preview renders, with the CPU/GPU choice
  - `sheet.py` contact sheets: many assets on a grid in one scene
  - `materials.py` shared per-role materials and the `Col` colour attribute
  - `uv.py` box-projected UVs in metres
  - `shapes.py` axis-aligned boxes built into a BMesh
  - `revolve.py` a profile spun around Z into a closed, thick-walled solid (vessels)
- `families/` one subpackage per family
  - `buildings/` NYC-style buildings: generator, Blender add-on, its own tools and docs
  - `cars/` traffic cars: generator, contact-sheet tool and docs
- `tools/generate.py` the command line: builds one asset of any family
- `tests/` one test file per family or `core/` technique, run inside Blender

## Generating an asset

The family is the first argument after `--`; its options follow.

```sh
blender -b --factory-startup -P tools/generate.py -- buildings \
    --archetype brownstone --floors 4 --width 6.5 --depth 14 --seed 3 \
    --out out/buildings/brownstone.glb --preview out/buildings/brownstone.png
```

Options common to every family: `--out` (GLB; the sidecar `<out>.json` is written next
to it), `--preview` (PNG), `--preview-device auto|CPU|GPU` (`auto` picks whichever is
less busy), `--blend` (.blend, saved uncompressed). It prints the triangle count per
object, and the total beside the kind's suggestion and ceiling. `-- --help` lists the families and `-- buildings --help` the family's options.

## Tests and gates

```sh
make gates                        # syntax, pure, every test file: what CI blocks on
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
- `add_arguments(parser)` adds the family's own options to its argparse subparser.
- `generate(args) -> (objects, sidecar)` builds into the current (empty) scene from the
  parsed args and returns the list of Blender objects to export and a plain dict that is
  written as the JSON sidecar.
- `triangle_targets(args) -> (suggestion, ceiling)` the chosen kind's two triangle
  counts. Keep them in the kind's data: the **suggestion** is what a typical seed takes
  (a signal, printed beside the actual count), the **ceiling** a hard limit set several
  times higher, which the family's tests hold for the heaviest spec. Reaching it means
  the asset needs optimising, never trimming the shape to fit.
- `PREVIEW_SEE_THROUGH` (optional) material names drawn partly transparent in previews.

Import `bpy` and the family's Blender modules inside `generate`, so the family's pure
modules can be imported and tested without Blender. Shared helpers go in `core/` only
once a second family needs them. Add a `tests/test_<name>.py`.

## Files

- `out/` is generated output: rebuildable from generator, parameters and seed, and not
  committed.
- A one-off part made by hand or downloaded may be committed as a small `.blend` file,
  saved uncompressed (git stores uncompressed files better).
- A part Claude models is kept as the script that makes it, not as a `.blend`.

## Not built yet

- Batch generation (`--count`) with a manifest (cars have a contact-sheet tool).
- `core/parts.py` for loading one-off parts.
- More families.
- An MCP wrapper around the CLI.
