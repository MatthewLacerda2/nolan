# Nolan

Procedural asset generators for games built on [rusty](https://github.com/MatthewLacerda2/rusty). Each generator (a "family") builds
assets in headless Blender 5.2 at development time; the game ships the baked result.
Output is a GLB file plus a JSON sidecar that the engine's texture program reads.
The same generator, parameters and seed always give the same files.

The families, each documented in its own folder. Its README says which kinds it makes; this file does not,
so that a new kind is written down in one place:

- [`beds`](families/beds/README.md): beds for one and for two, with their bedding
- [`buildings`](families/buildings/README.md): NYC-style buildings
- [`cabinets`](families/cabinets/README.md): furniture that holds things, with doors, drawers and shelves, and whole kitchens
- [`cars`](families/cars/README.md): traffic cars
- [`lamps`](families/lamps/README.md): table, floor, pendant, wall and desk lamps, and where their lights are
- [`plants`](families/plants/README.md): bushes and hedges by species, clipped and loose, and climbers over a wall, in summer, autumn and winter; potted plants, sized to a planter; cut flowers for a vase
- [`seats`](families/seats/README.md): furniture to sit on, indoor and outdoor
- [`tables`](families/tables/README.md): tables, desks and coffee tables, indoor and outdoor, and where the seats at them stand
- [`trees`](families/trees/README.md): trees by species, for a street or a park, in summer, autumn and winter, and palms
- [`vessels`](families/vessels/README.md): cups, pots and vases

## Layout

- `core/` code shared by every family
  - `export.py` GLB export, the JSON sidecar, triangle counts
  - `preview.py` low-cost preview renders, in EEVEE or Cycles
  - `views.py` the named preview views, one list for every tool
  - `sheet.py` contact sheets: many assets in one picture, each rendered on its own from
    the same angle at the same scale
  - `materials.py` shared per-role materials and the `COLOR_0` colour attribute
  - `uv.py` box-projected UVs in metres
  - `mesh.py` the mesh a family describes its geometry with (vertices, faces, a role per face)
    and the operations that make one, without Blender: box, extrude, loft, sweep, revolve, the
    copies (mirrored, moved, turned), and `Detail`, how finely round things are cut and how small a thing is still made
  - `levels.py` the levels of detail: what each leaves out, how their objects are named, and whether one still has the
    asset's outline
  - `light.py` how a surface is shaded, and whether a coarser level still catches the light as level 0 does
  - `objects.py` that mesh as a Blender object, and `stamp`, the custom properties every object of a
    family carries
  - `rules.py` what the rules that say an asset is good are written with: `Problem`, `Validation`,
    and the tests that several families' rules share (what floats, what runs into what)
  - `built.py` the rules every built asset keeps, held on its Blender objects; it stands on z = 0 unless its family says that
    it hangs from there or is on a wall (`Side` in `rules.py`), and a preview then draws the floor of a room under it
  - `rays.py` rays cast at a mesh, and the faces of a part that lie buried in another
  - `shapes.py` axis-aligned boxes built into a BMesh, only the sides asked for
  - `streams.py` the seeded random streams: one per part and per choice, the only source of
    random numbers
  - `furniture/` what every piece of furniture is made from, without Blender: parts and the joints that
    hold them, their meshes, legs, rails, boards and slats, the styles and colours that make a set, the
    rules on joints, crossings and standing, weight and stacking
  - `vegetation/` what every plant is made from, without Blender but for its `objects.py`: branches as data, the
    wood's mesh and its flared feet, leaf shapes and where leaves sit on a shoot, large leaves along a rib, what leaves become at a coarser level and
    whether a crown is still as full, the colours of bark and leaves,
    the seasons, the rules on wood and leaves
- `families/` one subpackage per family: its generator, its own tools and its docs
- `tools/generate.py` the command line: builds one asset, or a batch, of any family
- `tools/samples.py` the few pictures of each family that the operator judges it by (`make samples`)
- `tools/contract.py` the family contract the command line relies on, and its check (also that
  no test leaves a temp folder and only `core/streams.py` draws random numbers)
- `tools/cloud/` the cloud sessions: `setup.sh` puts Blender and its libraries on a bare machine (CI
  runs it too), `launch.py` starts the coder of an issue (`make coder`)
- `tools/run_test.sh` runs one test file, in Blender or not by its name, into its log;
  `tools/run_tests.py`, which it starts, picks the file's tests, all or one part of them;
  `tools/test_seconds.py` renews what it shares them out by, `tests/seconds.txt` (`make seconds`)
- `tests/` the tests of each family, `core/` technique, the family contract and the
  command line: `pure_<name>.py` holds those that need no Blender (plans, the seed sweep),
  `test_<name>.py` those that run inside it; `glb.py` reads an exported GLB back for them,
  `temp.py` gives a test its temp folder, `levels.py` holds the levels of detail of any family, `sweep.py` runs a long seed sweep over processes.
  `test_repeat.py` generates every family in one Blender process and again shared out over
  others, and compares the bytes

## Generating an asset

The family is the first argument after `--`; its options follow.

```sh
blender -b --factory-startup -P tools/generate.py -- buildings \
    --archetype brownstone --floors 4 --width 6.5 --depth 14 --seed 3 \
    --out out/buildings/brownstone.glb --preview out/buildings/brownstone.png
```

Options common to every family: `--seed` (default 0), `--out` (GLB; the sidecar
`<out>.json` is written next to it), `--preview` (PNG), `--view` (what the preview shows,
one or more, below), `--plain` (the preview in one grey), `--engine eevee|cycles` and
`--preview-device auto|CPU|GPU` (what draws it, below), `--lod` (its levels of detail, below), `--blend` (.blend, saved uncompressed). It prints
the triangle count per object, and the total beside the kind's suggestion and ceiling.
`-- --help` lists the families and `-- buildings --help` the family's options.

**A bad asset is refused.** Every asset is held to its family's own rules (`rules` in its
package) and to those of `core/built.py`. One that breaks a rule, or whose generator raises, is not
written, and what an earlier run left where this one would have written it is removed: the run prints
the family, the kind, the seed, the part, the rule and where, and ends with exit code 1.

A preview's `--view` is one of `core/views.py`: `front` (three-quarter, the default),
`side`, `rear` (three-quarter), `above`, `below` (its underside), `eye-level` (from 1.7 m up, where a person would
stand; a tall building runs out of the top) and `close-up` (a part by its front, filling
the picture). A preview judges shape: it has no textures, its sky puts a horizon in paint
and glass, and smooth materials wear a clear coat for the render alone. With `--plain`
everything is one matt grey, glass a darker one, so only shape speaks; the GLB keeps its
colours. Glass is a material whose role is in `GLASS_ROLES` (`core/materials.py`).

**Several views come from one build**: `--view front rear` writes `<preview>_front.png` and
`<preview>_rear.png`; with one view the picture keeps the name given.

**EEVEE draws the pictures, `--engine cycles` one that must be right.** EEVEE takes a fraction of the
time and shows the same shapes, seams, shadows and reflections of the sky. What an asset reflects of itself
(a handle in a mug's wall, the inside of a cup) it only guesses, and a shiny part in deep shade (an exhaust
under a car) comes out too bright. Deep shade is paler (the inside of a cup, a tree's crown) and shallow
relief fainter (a panel in a blank wall). Look at such a thing in Cycles before judging it. EEVEE needs a
graphics card; without one, or with the card's memory full, Cycles draws and the run says so.
`--preview-device` says where Cycles runs (`auto` picks whichever is less busy); as EEVEE never runs on
the CPU, `--preview-device CPU` draws with Cycles. The first picture ever made on a machine takes about
half a minute more, as EEVEE compiles its shaders; on NVIDIA's driver they are kept in `~/.cache/nolan`.

## Levels of detail

```sh
blender -b --factory-startup -P tools/generate.py -- vessels --kind cup --seed 3 --lod 0 1 2 --out out/vessels/cup_3.glb
```

`--lod` says which levels go in the file, 0 the asset itself and 2 the coarsest so far. **Without it a file holds level 0 alone,
under the objects' own names.** With it each object is there once a level, as `Cup_LOD0`, `Cup_LOD1`, ..., all from one
origin, and rusty's importer makes a group of them that goes coarse by its own size on the screen. An object with nothing left
to leave out at a level has none there, and stays at its last. The sidecar gains `lod`: the asset's `size` (its largest extent,
m) and, under `levels`, each one's `level` and `triangles`, with the objects that stay counted in. A preview writes a picture for
each level (`<preview>_LOD1.png`), a sheet shows an asset's levels side by side, and a manifest's `triangles` are the finest one's.

It works with `--count` too. A family that makes no coarser level yet refuses it: the vessels, the buildings, the trees and the cars make them so far. Every level is built from
the same plan and held to the rules of `core/built.py`, and the asset is refused where one changes the sidecar, has an
object that level 0 has not, or one with more triangles than at the level before it or another origin than at level 0, has as many triangles
in all as level 0, strays from level 0's outline by more than 1% (level 1) or 2% (level 2) of the asset's size, or catches the light another
way (*Levels of detail in a family*, below). A family with `LEVEL_EASES` (the cars) has an object that fails so made again with less left out,
and at last kept as it was at the level before; the tool prints which object, and why. Its size may pass the ends of its kind's range by what its outline may stray.

## Generating a batch

```sh
blender -b --factory-startup -P tools/generate.py -- cars --kind sedan \
    --count 12 --seed 1 --out-dir out/cars/sedan_batch
```

`--count N` builds N assets from consecutive seeds starting at `--seed`, into `--out-dir`:

- `<kind>_<seed>.glb` and its sidecar `<kind>_<seed>.json` per asset, byte-identical to
  the same asset built alone with `--seed` and `--out`.
- `manifest.json`: the family, `argv` (the arguments as given, less `--out-dir` and
  `--jobs`, so `generate.py -- <argv> --out-dir <dir>` rebuilds the batch) and per asset
  its seed, file names, total triangles and the `variants` its seed chose; under `rejected`, per
  refused seed, the part, the rule it broke and the detail. Nothing from the machine.
- `sheet.png`, a contact sheet of the whole batch: rows of 8 assets, each with its seed, all
  from the same angle (`--view`, any of the above) at the same scale, so sizes compare.
  Several views write a sheet each, `sheet_front.png`, `sheet_rear.png`, from one build. A
  full sheet is 48 assets, 2400 pixels wide unless they are slender; past that,
  `sheet_01.png`, `sheet_02.png`, ... `--plain` adds the same sheet in one grey,
  `sheet_plain.png` (`sheet_rear_plain.png`), where sameness that colour hides shows.
  `--no-sheet` skips them, `--sheet-only` writes them and nothing else.

Each asset is built once, for its files and the sheet alike. `--jobs N` shares the builds out
over N headless Blenders, 3 by default and fewer for a small batch; the files are the same
whatever N is. A refused seed has no files, one of an earlier run included, and no place in the sheet
(which goes too when none of its seeds is left); no other seed takes its place, and the batch goes on; its last line says how many were refused, and it ends with exit code 1. A
process that dies or a file that cannot be written ends the batch at once, and names the seed.

The sheets to review a kind by:

```sh
blender -b --factory-startup -P tools/generate.py -- cars --kind sedan \
    --count 48 --sheet-only --plain --view front rear --out-dir out/cars/sedan_review
```

A batch is one kind; the family's other options apply to every asset. `--out`,
`--preview` and `--blend` are for one asset and are refused with `--count`.

## Sample pictures

```sh
make samples                                # every family, into out/samples
make samples FAMILY=cars TO=/some/folder    # one family, into another folder
```

At most 4 pictures of a family, `cars_1.png` to `cars_4.png`, each of at most 6 assets, 3 by 2, in colour, all in one
folder. An asset is named by its kind and seed, and is the one its family's default options make. The kinds share the 24
places evenly, at most 6 to a kind (so a family of one kind has one picture), and a family of more than 24
kinds is an error. Seeds go up from 0, a refused one passed over for the next. Assets of
close size share a picture and its scale; what hangs or is on a wall is drawn level with what stands. A family's old pictures go once
its new ones are drawn, and nothing else in the folder is touched. All of them take a few minutes, with three Blenders at once. The same
generators give the same pictures of the same assets, but for about one pixel in a hundred that EEVEE rounds otherwise from run
to run, by one or two levels in 255. The limits are constants of `tools/samples.py`: no option changes them.

## Tests and gates

```sh
make gates                            # syntax, pure, contract, every test file: what CI blocks on
make test-pure                        # the plan tests and seed sweeps, without Blender
make test-pure T=tests/pure_cars.py   # one of them
make test T=tests/test_cars.py        # one test file inside headless Blender
make gates PART=2/8                   # the second of eight parts of the tests, as CI shares them out
make seconds                          # renews the seconds they are shared out by, from CI's logs
```

A test that needs no Blender goes in `tests/pure_<name>.py`, which plain
Python runs, one that needs a built mesh or a render in `tests/test_<name>.py`. Each file logs to
`.gates/<file>.log`; preview images go to `tests/out/`. `BLENDER=<path>` names a Blender
other than the one on `PATH`, `JOBS=<n>` how many Blender test files run at once (2).
The gates outside Blender run on the Python version in `.python-version`, which CI reads too;
without a `python<version>` on `PATH` they run `python3` and say so (`PYTHON=<path>` names
another). A test's temp folder is `temp_dir(self)` (`tests/temp.py`), removed when it ends. How
work is done here (issues, branches, reviews, merging) is in `CLAUDE.md`.

## Cloud sessions

Most branches are written in Claude Code cloud sessions: Ubuntu 24.04, about 4 cores and 16 GB, no graphics
card. `make coder ISSUE=<n>` starts the coder of an issue on its newest `Brief` comment, as a routine that
runs once; `ARGS=--dry-run` prints the routine and creates nothing. It refuses an issue with an open blocker,
unless the operator has lifted the block (`ARGS=--unblocked`). It needs `claude`, logged in, and `gh`.
How a batch uses it is in the `issue-batch` skill.

They run in an environment of Nolan's own, made once at [claude.ai/code](https://claude.ai/code) (the
environment selector under the message box, *New environment*):

- **Network access**: *Limited*, *Allow package managers* checked, and one allowed domain,
  `download.blender.org`.
- **Setup script**, one line, so that what it does is always `main`'s:

  ```sh
  curl -sSfL https://raw.githubusercontent.com/MatthewLacerda2/nolan/main/tools/cloud/setup.sh | bash || true
  ```

  `|| true` because a setup script that fails keeps the session from starting; the session's hook runs the
  same script again and says what is missing.

Its id (`env_...`) is `ENVIRONMENT` in `tools/cloud/launch.py`; an environment made anew has a new one. A
coder gets none of the operator's claude.ai connectors (mail, calendar, documents), only the GitHub tools.
The environment keeps what the setup script installed for about two days. Then, at the start of every cloud
session, `.claude/hooks/session-start.sh` fetches `origin/main`, runs what is missing of the setup and tells
the session what differs there. On any other machine the hook does nothing.

`tools/cloud/setup.sh` is the one place that says which Blender Nolan runs on: to change it, change its
version and sha256. With `--user` it needs no root: Blender goes to `~/blender` with a link in
`~/.local/bin`, and it only names the packages.

## Conventions

- Dimensions are metres, Z is up, and the asset stands on z = 0; what hangs has its origin at the ceiling, what is on a wall at the wall.
- One object per material role, so a scene batches by material. Parts the engine
  moves, such as wheels, are their own objects with the origin at their pivot.
- Materials are shared per scene (`<Prefix>_<role>`); each asset's own colours live in
  the corner colour attribute `COLOR_0`, which the GLB exports (`core/materials.py`).
- One UV map in metres (1 UV unit = 1 m), for tiling textures: box-projected, along the
  profile on a revolved asset (vessels), or along the branch on a tree's or a bush's bark, or along the grain of a seat's, a table's, a cabinet's, a bed's or a lamp's parts, or along its cloth. A leaf's and a petal's run 0 to 1 along it.
- Output is deterministic: no clock, no unseeded randomness, and no result that depends on
  memory order, which some Blender operators bring in (a bevel averages the UVs of the
  corners that meet in that order).

## Texturing a Nolan asset

A GLB carries no textures: only materials (`CityGen_facade`, `CarGen_body`, ...) with a
roughness and a metallic value, a UV map and the asset's colours. The game brings the
textures, under these rules.

**Colour comes from `COLOR_0`, so a texture is neutral.** rusty multiplies the vertex
colour into the base colour (*Vertex colours multiply the base colour* in its
`docs/api/Material.md`), as glTF asks. So leave the material's colour white and make the
base-colour map near-white and grey, holding variation only: a slightly darker brick, a
stain, the joints. A red brick texture on a red wall is tinted twice. The multiply only
darkens, so the map's average sets how much of the palette colour survives, and mortar
can be darker than its brick, never paler.

**One texture per surface, not per colour.** Every GLB holds its own copy of its
materials; point them all at one shared material per surface (brick, stone, painted
metal), and every red, brown or pale wall of that surface batches together. The material
name gives the role and the sidecar's `kind` the surface: `CityGen_facade` is brick on a
`tenement` and brown sandstone on a `brownstone`.

**1 UV unit is 1 m**, so a texture that covers N metres is tiled 1/N times per unit (rusty:
`Material.SetTiling(id, {1/N, 1/N})`). Make each tile a whole number of units wide and high:

| Surface | Real unit | Tile |
|---|---|---|
| Brick | 0.20 m long, a course every 0.067 m, joint included | 2 m: 10 bricks by 30 courses |
| Cut stone | blocks about 0.8 x 0.4 m | 2.4 m: 3 blocks by 6 courses |
| Stucco, terracotta, smooth stone, roofing | none: fine grain only | 3 m or more |

**A mark bigger than a brick stays out of the tiling texture.** A peeled patch or a rust
blotch in a 2 m tile comes back every 2 m, a grid over the whole wall. Large wear goes in
a second layer with a much larger tile (rusty's *Detail layer*; under UV0 its tiling is
relative to the main one, so 0.1 makes it ten times larger) or in a decal (rusty's
`docs/api/Decals.md`), both on the engine's side.

**Thin parts want a plain surface**: smooth paint or metal, lightly worn, no chips or
blotches. A window frame's members are 3 to 10 cm wide, so a chipped-metal texture made for a
large panel reads there as noise.

**Glass is an opaque, smooth surface with nothing behind it**, but for a lamp's clear shade. It needs something to
reflect: a sky and reflection probes. Window and car glass is nearly black in `COLOR_0`,
so without reflections it is a black panel. The glass materials are `CityGen_glass`,
`CityGen_curtain` (a glass tower's curtain wall), `CarGen_glass` and `Vessel_glass`. Keep
them opaque and keep their low roughness.

A building, material by material (a building has only those its style uses):

| Material | What it is | Texture |
|---|---|---|
| `CityGen_facade` | the walls | `tenement` brick, `brownstone` smooth sandstone, `storefront` pale stone or stucco, `deco_setback` limestone or brick, by its colour, `glass_tower` plain metal panel or precast concrete (its bands, parapets and plant rooms) |
| `CityGen_base` | the raised base, the clad lowest storeys, a glass tower's lobby walls and columns, a deco tower's portal and copings | cut stone; on `storefront`, smooth paint |
| `CityGen_trim` | sills, lintels, cornices, courses, the stoop, door surrounds, shop piers and sign frames; a glass tower's mullions, floor lines, louvres and canopy; a deco tower's spandrels and metal roof | smooth stone; on `storefront` and both towers, painted metal |
| `CityGen_frame`, `CityGen_door` | window and door frames, shop fronts, signs, door leaves | plain paint |
| `CityGen_metal` | fire escapes, railings, handles, lamps and awning frames; on roofs a tank's frame and hoops, vent pipes and hatch lids; some of it single strips: keep it double-sided | plain dark metal |
| `CityGen_awning` | the cloth of a shop's awning, one sheet: keep it double-sided | canvas |
| `CityGen_shutter` | a shop's closed roll-down shutter, its slats modelled | plain painted metal |
| `CityGen_blind` | a drawn blind, in the plane of the pane | none needed; keep the glass's low roughness |
| `CityGen_ac` | window air conditioners, rooftop units and their ducts, a glass tower's cooling plant | plain painted metal |
| `CityGen_brick` | what is brick whatever the front is made of: chimneys, bulkheads | brick |
| `CityGen_old_wall` | the outline of a gone neighbour on a blank side wall, a shade off the wall | the wall's own (`CityGen_facade`) |
| `CityGen_wood` | the staves, and some roofs, of a water tank | weathered planks |
| `CityGen_roof` | flat roofs | roofing felt or gravel |
| `CityGen_glass` | window panes, shop windows, a glass tower's lobby and the dark strips over its ceilings | none needed; reflections |
| `CityGen_curtain` | a glass tower's curtain wall, a flat sheet behind modelled mullions | reflections; for a pattern in the glass, one panel per `module_width` by `storey_height` (the sidecar's `curtain`) |

A seat's are `Seat_<role>_<surface>`: the role (`frame`, `seat`, `back`, `pad`, `feet`, `swivel`, `body`, `cushion`, `pillow`, `column`, `ring`, `rod`, `works`, `shell`) says what the part is and the
surface (`wood`, `paint`, `metal`, `steel`, `cane`, `cord`, `wicker`, `fabric`, `leather`, `canvas`, `plastic`, `mesh`, `rubber`) which texture it takes;
a cushion's creases and cord, its strands and its slats are modelled, so `cane`, `cord` and `wicker` want fine grain only. `Seat_back_mesh` is one plain sheet: its net is the texture's to draw, with cut-out holes if the engine likes.

A table's are `Table_<role>_<surface>`: the roles `frame`, `body`, `front`, `handle`, `inside`, `top`, `band` and `feet`, and beside those surfaces `stone`, `concrete`, `brass`
and `glass` (`Table_top_glass`: none needed; reflections). Boards and slats are modelled, so their wood wants grain only.

A bed's are `Bed_<role>_<surface>`: `frame`, `panel` (`cane`: its strands are modelled), `slats`, `handle` and `body` as a seat's, and of `fabric` the `spring`, `mattress`,
`sheet`, `pillow`, `cover` and `throw`. Folds, creases and stitching are modelled, so cloth wants a fine weave, or the pattern printed on it: the UVs of a cover are those of the cloth laid flat.

A cabinet's are `Cabinet_<role>_<surface>`: the roles `frame`, `body`, `front`, `upper`, `sink`, `tap`, `label`, `feet`, `panel` (`glass`: none needed; `cane`: a woven texture, as its weave is not
modelled), `top`, `handle` and `inside`, the dark behind the gaps round its doors: none needed. Beside the surfaces above it has `enamel` (painted steel), `laminate` (its pattern is a texture),
`ceramic` and `card` (none needed). Reeds, slats, grooves and panels are modelled.

A lamp's are `Lamp_<role>_<surface>`: the roles `frame`, `body`, `shade`, `sleeve`, `cord`, `bulb` and `feet`, and beside a seat's and a table's surfaces `ceramic` and `blown` (none needed;
reflections), `linen` (a fine weave), `milk`, `tinted`, `clear`, `sleeve` and `bulb` (none). `Lamp_shade_clear` is the one glass to keep blended, not opaque; what glows is in the sidecar.

A tree has two: `Tree_bark` wants fine bark grain only, as its patches are in `COLOR_0` (so are the leaves' autumn colours), and `Tree_leaves`, single
sheets to keep double-sided, a leaf's veins or nothing. A palm has the same two; its fruit is of `Tree_leaves` too, so nothing is best there.
A bush or a potted plant has `Plant_stem`, `Plant_leaves` and `Plant_flowers`, by the same rules: a petal, like a leaf, is a sheet. `Plant_soil` wants fine crumbs.

What a family leaves for textures to draw (the glazing bars of a plain face) is in its
README, with the sidecar fields that place it.

## Adding a family

Make a subpackage `families/<name>/`. `tools/generate.py` finds it by listing
`families/` and uses these names from its `__init__.py`:

- `DESCRIPTION` one line for the CLI help.
- `add_arguments(parser)` adds the family's own options to its argparse subparser,
  never one the tool owns (`--seed`, `--out`, `--count`, ...: `add_common_arguments` in
  `tools/contract.py`). The one that picks the kind stores it as `args.kind` and lists
  every kind in its `choices`, from which `make samples` draws them.
- `generate(args) -> (objects, sidecar)` builds into the current (empty) scene from the
  parsed args (`args.seed` included) and returns the list of Blender objects to export,
  each marked with `core.objects.stamp` (its family, kind and seed), and a plain dict that is written as the JSON sidecar. The sidecar carries top-level
  `family`, `kind` and `variants` (the choices the seed made): a batch names its files
  and fills its manifest from them, and the tool stops on a sidecar without one
  (`tools.contract.check_sidecar`).
- `validate(args) -> Validation` (`core/rules.py`) what the plan of that same asset says of it: its
  kind, the first of the family's rules it breaks, the least and the most it may measure, which
  objects are open meshes on purpose, each with the reason, whose coarser levels may catch the `light` another way, with the reason too, and what it is placed against (its `side`: the ground unless it says so, with
  how far `past` it the asset may go; and the planes `besides`, as the wall behind a climber). The rules are plain functions in the
  family's `rules` module that give a `Problem(part, rule, detail)` or None. `make contract` calls it
  without Blender; make the plan once for it and `generate` (`_plan` in each family).
- `triangle_targets(args) -> (suggestion, ceiling)` the chosen kind's two triangle
  counts. Keep them in the kind's data: the **suggestion** is what a typical seed takes
  (a signal, printed beside the actual count), the **ceiling** a hard limit set several
  times higher, over which an asset is refused; the family's tests build the heaviest spec. Reaching it means
  the asset needs optimising, never trimming the shape to fit.
- `level_triangles(args) -> (suggestion, suggestion, ...)` (optional) for a family that makes levels of detail: the chosen
  kind's triangle suggestion at each, the first that of `triangle_targets` (*Levels of detail in a family*, below).
- `LEVEL_EASES` (optional) falling shares of a level's slack, as `(0.5, 0.25)`: an object that fails at a coarser level is made again with
  each in turn, and at last stays at the level before, where the asset would be refused. `generate` then reads `args.eased`, an object's name ->
  its share. For a family whose assets are too many to look at each; a cause that comes up often is still to be mended.
- `PREVIEW_SEE_THROUGH` (optional) material names drawn partly transparent in previews.
- `PREVIEW_CYCLES` (optional) the views that Cycles draws unless `--engine` says otherwise, where
  EEVEE shows what is not there; with the reason in a comment.

Import `bpy` and the family's Blender modules inside `generate`, so the family's pure
modules can be imported and tested without Blender. `make contract` checks the names
above and the options. Shared helpers go in `core/` only
once a second family needs them. A shape the plan can describe is made with the operations of
`core/mesh.py`: each gives a closed mesh with outward normals however its outline is drawn, or
raises. Only code that makes geometry takes a `Detail`; what a plan, a spec or a sidecar holds never
depends on one.
Its ranges come from real examples: a `REFERENCES.md` in the family lists them with their sources, the
only file that names a product, and what was not found and is judged by eye; its spans are data in the
code, and `span_problem` (`tests/measured.py`) holds each plan's own numbers inside them in the sweep.
Add a `tests/test_<name>.py` for what needs a built mesh
and a `tests/pure_<name>.py` for the plan's tests (`make test-pure`), with a **seed sweep**: a
test named `test_every_seed_*` that plans every kind over thousands of seeds (each
structural option forced over a shorter run, a few huge seeds, and sizes drawn from the
whole range a spec accepts, as faults hide between the ones picked by hand) and
holds the family's rules (the ones `validate` runs) on each plan: nothing below z = 0, dimensions inside the kind's
ranges, no part where it cannot be. `make contract` fails a family without one; the
sweep in `tests/pure_vessels.py` is the model, and `sweep_problems` (`tests/sweep.py`) shares a
long one over processes. `tests/test_repeat.py` picks the new
family up by itself, with its options at their defaults.

**Levels of detail in a family.** `families/vessels` is the model; `families/buildings/detail.py` is one for a family whose plan already holds its
geometry, drawn on walls, and where many objects make one thing together; `families/cars`, for one whose build cuts and joins in Blender.

1. The tool calls `generate(args)` once for each level, `args.level` saying which. The plan never reads it: only what makes a mesh
   does, from `detail_at(level, size)` (`core/levels.py`), `size` being the largest extent of the object the mesh goes in.
2. **Each part says what it becomes**, with its `Detail`: `turn` and `steps` give fewer segments, `kept` the rings of a
   surface that still make a difference, and what is no larger than `slack` (metres) is left out, as a broken edge
   is in `families/vessels/trim.py` (`block`). A share that breaks a part is mended there, never by another share for its level. Levels
   1 and 2 aim at about a third and a tenth of level 0's triangles. A round that is gone leaves an edge: shade it hard.
   A round thing with fewer sides stays smooth, and a flat side keeps the row beside a step at its end, or an edge there.
3. **What must not move is kept by name**: what stands on the ground, where another part meets it, where a colour ends
   (`fixed` in `families/vessels/coarser.py`). A gap between two surfaces, as a wall's or a pot's to its saucer, bounds
   the slack of both.
4. An object with nothing left at a level is not returned at it, never empty; the tool keeps its last one. An object has a name of
   its own, the same at every level, and one origin: what a coarser level moves in the mesh, it never makes up for with the object.
5. `level_triangles` in its `__init__.py`, the counts in its kinds' data, and a test named `test_every_level_*` that
   sweeps seeds, options and sizes at their ends: `levels_problem` (`tests/levels.py`) on the meshes, or `built_problem_of`
   inside Blender for what `build.py` makes, and the family's own rules on how its parts meet, at every level. **Objects that touch are held at every mix of levels** (a
   cup at level 2 on a saucer at level 0), as rusty switches each by its own size: `_problem` in `tests/pure_vessels_levels.py`. `make contract`
   asks for both, with two levels or more of every kind of the family at once, and `tests/test_repeat.py` repeats the levels by itself, but for a kind of over 80,000 triangles, whose family does it with a small one.

What the shared checks hold, and what they let pass, which is for the family's own tests:

- **The outline** (`outline_problem`) is the asset seen from five sides. It does not see a piece missing inside it, or a wheel some
  millimetres off the ground. Of an asset with a crown of leaves (one with an object in `Validation.light`) 0.3% of the picture may
  stray (`LOOSE`), a leaf's tip here and there; whether the crown is as full is for the family's tests, by
  `cover_problem` in `core/vegetation/cover.py`.
- **The light** (`light_problem`, `core/light.py`) is looked at on some 300 to 1300 points an object, spread by area. Each of its 40 largest
  connected pieces is judged by itself, on 24 points or more, and **all the others together, as one**, with every piece under 5% of the
  object's size. What so few points find wrong is looked at on 8 times as many before it is refused. A point is to be shaded within 10 degrees of the way level 0 is shaded, or truly faces, somewhere beside it (within 0.3% of the
  object's size at level 1, 0.8% at level 2), but for 12% of the points of what is judged. It flags a flat side
  that shades as if hollow, a round leg whose sides shade hard, and an open sheet that lies on level 0's surface and faces the other way.
  It passes fewer sides that shade smooth, a groove, a bead or a broken edge
  that is gone, sides that shade hard but turn less than 20 degrees from one to the next, a fault on a small share of a piece
  (a handle is one piece with its cup) or on a few of many small pieces, and hard sides on a round so thin that its next side is within
  that reach. It says nothing of colours, or of a surface that level 0 has and a level lost.
- **What is seen through a hole** is not a shared check: a family whose parts are open sheets, or closed only by each other, calls
  `hole_problem` (`tests/seen.py`) with its parts at each level, as `closed_problem` in `tests/pure_buildings_levels.py` does. It flags a step without
  its tread and an end that shows another colour; it says nothing of a face under the slack or of a triangle under 30 cm long.
- **An object whose coarser levels cannot lie along level 0**, as fewer and larger leaves, is excepted from the check of light by the
  family, with the reason: `Validation(..., light={"Leaves": "why"})` (`core/rules.py`), as `open` does for a mesh that is not closed, and
  the same names as `relit` of `levels_problem`. Its light and which way its sheets face are then for the family's own tests.
- **A level has to be coarser than level 0**, so a plain asset with nothing to leave out at level 1 is refused (`no coarser than level 0`).
  A kind may give two levels where others give three, but not one: `make contract` asks for two of every kind. So some part of every asset
  has to leave something out at level 1: a broken edge, a segment of something round.

**Random numbers** come from `core/streams.py` and nowhere else (`make contract`). Every part
and every design choice opens a stream of its own, by a literal name that says what it decides
(`seeded("grille shape").pick(kind.grilles)`), so that a part that later draws one number more
changes itself alone. A part that repeats and varies has its place in the name
(`seeded("blind", face, storey, bay)`), where it stands and never a running count, and colours
open theirs from the colour seed. Add the family to `FAMILIES` in `tests/pure_streams.py`, which
holds what it can of this (its docstring says what it cannot see), with a test of its own in
`FamilyTests`, and give each part that repeats a case in its `PlaceTests`.

## Files

- `out/` is generated output: rebuildable from generator, parameters and seed, and not
  committed.
- A one-off part made by hand or downloaded may be committed as a small `.blend` file,
  saved uncompressed (git stores uncompressed files better).
- A part Claude models is kept as the script that makes it, not as a `.blend`.

## Not built yet

- `core/parts.py` for loading one-off parts.
- More families and kinds: the open issues say which.
- An MCP wrapper around the CLI.

## Licence

Nolan is under the [MIT licence](LICENSE). What you generate with it (the meshes and
their sidecars) is yours to use in anything, commercial games included, with no credit
owed.
