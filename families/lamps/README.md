# Lamps

Lamps put together from parts, as real ones are: what it stands, hangs or is fixed by, a socket with a bulb, a shade and what holds that. This is
the `lamps` family of Nolan (see the top-level `README.md`); it follows the same rules as the others
(`families/buildings/ARCHITECTURE.md`): simple, proven techniques, look at the renders. Commands below run from the
repository root.

## Kinds, bases and shades

A **kind** is where a lamp goes: `table`, `floor`, `pendant` (it hangs from the ceiling), `wall` (a sconce) and `desk` (with an arm). A **base** is what
it stands, hangs or is fixed by; five recipes (`recipes/`) make them:

| base | What it is | Kinds |
|------|------------|-------|
| `turned`, `vase`, `stick`, `candlestick`, `block`, `stack`, `tripod`, `loop` | one spot, the head on top: a wooden column, a vase of seven forms, a metal rod on a plate or a star, a brass column, a block, stacked balls, three legs, a loop of tube | table, floor |
| `arc`, `pharmacy`, `tree` | a heavy foot and an arm, or two or three | floor |
| `gooseneck`, `student`, `jointed`, `boom`, `ball`, `beam`, `banker` | a bent neck, an arm or two that slide on a post, two arms with joints and on some springs, one arm that tips with a weight behind, an arm on a ball, a flat light on a post, a shade across a stem | desk |
| `single`, `cluster`, `bar`, `chandelier`, `hoop`, `spokes` | one, several on cords, a row under a beam, arms with candles or glasses, a ring of lights, arms every way from a ball | pendant |
| `arm`, `swing`, `sconce`, `spot`, `plate` | an arm with one light or two, one of two parts, candles, a tube that lights up and down, a globe, a bowl or a cage at the wall | wall |

**A desk lamp is a foot, a post and an arm**, each picked apart (`form`, `post` and `arms` of the variants; `recipes/desk.py`): its foot is a disc, a domed one, a block, a board under
its arm, two steps or a clamp, of metal, stone, concrete or wood; a wooden one has a metal sole, as wood is too light to hold an arm. So few of a sheet are of one build: at most 4 of the
first 48.

A **shade** is a form: `drum`, `empire`, `pleated`, `cone`, `dome`, `bell`, `globe`, `bowl` (it lights the ceiling), `cage`, `bare`, and `tube`, `trough` and `strip` for the bases
made for them. A drum or an empire is round, square, rectangular, oval or hexagonal; a glass has lines of its own (`cuts`). It is of `linen`, `metal`, `milk`, `tinted` or `clear`
glass.

**How a shade is held** (`light.py`) follows from what it is and which way it opens: by a `harp` and a finial, a ring on three spokes (`carrier`, or `carrier back` over
its own stem), a `gallery` round a glass's neck, a metal `cap`, or a `candle`'s sleeve. A head is made along any direction, so the same one stands, hangs or leans.

A **design** is a row of `kinds.py`: the bases, shades, metals and materials that go together in one style, and their odds. What differs between kinds and bases is
data in their rows (`Kind`, `Base`, `Form`), never a test on a name in `structure.py`, but for how deep a few forms of shade have to be (`plan_shade`). The seed picks a style, a design, and then from
its lists. A new look is a new row; a new base is a row of `BASES` and a function in a recipe.

**What leads the sizes**: the height of what stands, the shade's width of what hangs or is on a wall (`structure.py`).

**Sets match by `--color-seed`**, as in `families/seats`: a lamp's wood and metal are those of a chair or a table of one `--style` and `--color-seed`
(`core/furniture/styles.py`). A metal shade has a colour of its own half the time. All are for indoors.

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- lamps --kind pendant --drop 0.8 --seed 3 \
    --out out/lamps/pendant_3.glb --preview out/lamps/pendant_3.png
blender -b --factory-startup -P tools/generate.py -- lamps --kind table --style mid_century \
    --count 12 --out-dir out/lamps/bedside
```

Options after `lamps`: `--kind`, `--style`, `--base`, `--shade`, `--lights` (how many), `--drop` (how long a pendant's cord, rod or chain is, 0.10 to 4 m; `spokes` takes 0.36 or more),
`--color-seed`, plus the options common to every family. A combination that no design has is refused. In Python:
`LampSpec(kind, seed, color_seed=None, style=None, base=None, shade=None, lights=None, drop=None)`.

## Output

Metres, Z up. **Where the origin is**: under the foot, on z = 0, for what stands on a floor or a table, its arm out to +X; at the ceiling for a pendant, all of which is
below z = 0; in the middle of its plate for a wall lamp, whose back is at y = 0 and which stands out to the front, -Y. A clamp goes up to 9 cm under the table top it is on.

Objects, those that the lamp has: `Frame` (all its metal), `Body` (the wood, ceramic, stone or glass), `Shade`, `Sleeve` (a candle's), `Cord`, `Bulb` and `Feet`, with the
materials `Lamp_<role>_<surface>` (`Lamp_shade_linen`). Each is a set of closed meshes, one per part. Colours are in `COLOR_0`; a metal shade is paler
inside. UVs are in metres, V along a rod or up a shade. Every object carries `lamp_gen`, `lamp_gen_kind`, `lamp_gen_style` and `lamp_gen_seed` custom properties.

**To light it**: `Bulb` and the shades that light comes through (`linen`, `milk`, `tinted`) are what the sidecar's `glows` names; make those objects' materials emit. A shade of metal does not
glow. **Clear glass is the one glass here that is seen through**: `Lamp_shade_clear` is exported with an alpha of 0.25 (`BLEND`), as its bulb shows.

The sidecar (`plan_to_dict` in `plan.py`):

- the spec, `style`, the `variants` the seed chose (`bulb` is the one built, a smaller one where the shade has no room for the one picked), `weight_kg`, `materials`; `dimensions` over all, and `box`, its lowest and highest corner from its origin.
- `placed`: `how` it is (`stands`, `clamped`, `hangs` or `wall`); for what hangs, `by` what, its `drop` and its `lowest` point; for a wall lamp, how far `out` it reaches; for a clamp,
  `table_edge_x`, where the table's edge goes, and `table_top_at_most`, how thick a top it takes.
- `lights`, one for each bulb, so two for an up-and-down tube: `position`, the middle of its bulb; `shines`, `around`, `up`, `down` or `both` (up and down, out of both ends of a shade, whose cloth lights the room too);
  `axis`, the way it points; `beam_degrees`, the whole angle of the cone that its shade leaves, null where none cuts it; `bulb`, its `lumens` and its colour temperature, `kelvin`.
- `glows`: the objects to light.

A milk or tinted glass that closes round its bulb has none modelled, as nobody sees it; the light is told all the same. A standing lamp has **no cord**: a stub that ends on the
floor reads as cut off.

## Weight

Seeds 0 to 47, on a cloud machine:

| kind | triangles, median (largest) | GLB, median (largest) | seconds to plan, check and build | suggestion | ceiling |
|------|------|------|------|------|------|
| `table` | 4,310 (8,640) | 203 KB (381) | 0.08 (0.13) | 5,000 | 60,000 |
| `floor` | 4,500 (13,850) | 209 KB (638) | 0.09 (0.40) | 6,000 | 80,000 |
| `pendant` | 9,260 (38,020) | 392 KB (1,727) | 0.10 (0.87) | 9,000 | 120,000 |
| `wall` | 4,240 (9,440) | 187 KB (421) | 0.07 (0.29) | 6,000 | 60,000 |
| `desk` | 4,470 (9,350) | 195 KB (467) | 0.09 (0.31) | 6,000 | 60,000 |

The heaviest found is a bar of five cages on two chains of 4 m, 56,000 triangles; each link of a chain is 168.

## Levels of detail

`--lod 0 1 2` makes three: the shared parts by `core/furniture` (`families/seats/README.md`, *Levels of detail*), and a shade (`shell.py`) with fewer sides and fewer rings, the same ones on both faces of its wall, and
without pleats once they are too shallow to be made. What hangs or is on a wall keeps its origin, and the sidecar's lights are the plan's at every level. Lamps come to about a third at level 2 and not to a tenth, as nearly all of one is
round and thin, and a profile needs its rings to keep its light. **The flat sides of a shade come in by less than its wall leaves behind them**
(`DRAWN`), as a ring of wire rests there at a level of its own; `ring_problem` in `tests/pure_lamps_levels.py`, which sweeps the lamps, holds every ring behind its shade's outer face at every mix of levels.

| median triangles, seeds 0 to 40 | level 0 | level 1 | level 2 | heaviest, by level |
|---|---|---|---|---|
| table | 4 348 | 2 738 | 1 778 | 8 644, 4 134, 3 078 |
| floor | 4 560 | 2 612 | 1 722 | 13 852, 7 012, 4 220 |
| pendant | 9 296 | 4 704 | 2 936 | 31 096, 13 894, 8 700 |
| wall | 4 236 | 2 762 | 1 632 | 9 444, 6 240, 3 780 |
| desk | 4 124 | 2 654 | 1 436 | 8 812, 5 256, 2 828 |

## The rules

`rules.py`, held on every plan by the sweep and by the command line. Joints, crossings, folds, twists and the ground are those of
`core/furniture/rules.py`. A lamp's own:

- **Its side.** What stands keeps above z = 0, what hangs below the ceiling, what is on a wall before it (`Side`, `core/rules.py`), and its parts are held from there.
- **Nothing goes through a shade**: its wall is thinner than the crossing rule can tell, so no rod and no other thin wall (the next shade, the cup it is held in) passes through it.
- **A bulb stays within its shade**, between its rims and clear of its wall. A cage, a bare bulb and a strip are made to show theirs, and say so (`Form.shows_bulb`).
- **Standing.** It stands on a slope of 6 degrees, and one whose arm moves (`Base.moves`) on the level with its arm stretched out. A lamp that reaches out gets a foot as thick, or as
  broad, as that takes (`balance.py`).
- **Each light is in its lamp**, and **measured spans** (`measured.py`).

## Files

- `REFERENCES.md` the lamps measured, and the sources
- `kinds.py` shades, bases, designs, sizes and odds, as data; `spec.py` `LampSpec`, validated on construction
- `structure.py` the choices a seed makes, and the leading sizes
- `shell.py` the thin wall of a shade, a glass or a cup, the one part that `core/furniture` does not have; `way.py` what is turned round a line that points anywhere
- `light.py` the head: sockets, bulbs, the lines of the shades, what holds them
- `recipes/` a module per way of placing a lamp; `balance.py` the foot that keeps it standing
- `finishes.py` surfaces and colours; `plan.py` all of it in order, and the sidecar
- `measured.py`, `rules.py` what a plan is held to
- `build.py` the Blender objects and materials; the only module that needs Blender
