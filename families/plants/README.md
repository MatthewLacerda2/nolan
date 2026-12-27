# Plants

Bushes and hedges by species, clipped and loose, in summer, autumn and winter. This is the `plants` family of Nolan (see the
top-level `README.md`); it follows the same rules as the others (`families/buildings/ARCHITECTURE.md`): simple, proven techniques,
look at the renders. Trees are a family of their own. Commands below run from the repository root.

## Kinds

A **kind** is a species: a row of data in `kinds.py` (`KINDS`), whose class says which recipe grows it. A game asks for "a hydrangea"
or "a yew hedge", its batches and files are named by kind, and each species has its own weight, so the species is the kind
and what it is clipped to is `--form`.

| kind | What it is | Recipe | `--form` | Height | Spread |
|---|---|---|---|---|---|
| `boxwood` | small oval leaves, clipped tight | `clipped` | `ball`, `hedge`, `cone`, `cube` | about 0.3-1.5 m | 0.3-0.95 m, a hedge to 4 m long |
| `yew` | dark flat needles, clipped, larger | `clipped` | `hedge`, `cone`, `cube`, `ball` | about 0.5-2.2 m | 0.45-1.1 m, a hedge to 4 m long |
| `hydrangea` | many stems, broad leaves in pairs, domed flower heads in blue, pink, white or green-cream | `loose` | `mounded`, `upright`, `open` | about 0.6-2.4 m, 1.2 at the median | about 0.8-1.9 m |
| `juniper` | long low branches in layers, with flat plumes of scaly cords | `spreading` | `arching`, `tiered`, `carpet` | about 0.15-1.7 m, 0.6 at the median | about 1-2.6 m |

What a seed picks first is structure (`variants` in the sidecar), then sizes from measured ranges (`REFERENCES.md`):

- **clipped**: the form and its shape (a ball `round`, `flattened`, `full` or `tall`; a hedge `flat`, `domed` or `battered`), `trim` (how much has grown
  since the last clipping: `crisp`, `grown` all over, `tufted` here and there), `foot` (`skirted` to the ground, or `bare` with its stems showing),
  `flaw` (a `hollow` or two, `leaning`, or `none`);
- **loose**: the form (`open` has a gap where stems are missing), `balance`, a `stray` leader or two a little over the rest, `bloom`;
- **spreading**: the form, `balance`, a `notched` side, a `stray` branch, tips `nodding` or `rising`.

### Clipped to a size, and hedges

With `--form`, a clipped plant takes `--width` and `--height`; a hedge, whose width is its thickness, `--length` too. A size no such plant
has is refused, and so is a size for a species that is not clipped. Shoots stand up to about 10 cm out of the size asked for.

A hedge runs along X, its middle at the origin. `--ends` says which ends are `clipped` (the default) and which go on into the next
piece: `joined` for both, `left` (-X) or `right` (+X) for the one. **Pieces of one `--width` and `--height` meet exactly, whatever their seeds and
lengths**: over the last 30 cm each takes the section that every piece of that size has. Set them one length apart, and give them one
`--color-seed`, or each has a green of its own. An end that goes on is open: never leave it without a neighbour.

### When: `--season`

An evergreen (boxwood, yew, juniper) is the same plant all year, duller in winter. A hydrangea's leaves turn and some are down in
autumn, its heads faded; in winter its stems are bare and keep a little under half of the heads, dry. The stems are the same in every season.

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- plants --kind hydrangea --flower blue --seed 3 \
    --out out/plants/hydrangea.glb --preview out/plants/hydrangea.png
blender -b --factory-startup -P tools/generate.py -- plants --form ball --width 0.6 --count 12 --out-dir out/plants/balls
blender -b --factory-startup -P tools/generate.py -- plants --form hedge --width 0.45 --height 0.75 --length 1.5 \
    --ends joined --color-seed 1 --count 4 --out-dir out/plants/hedge
blender -b --factory-startup -P families/plants/tools/garden.py -- --scene restaurant --out out/plants/restaurant.png
```

Options after `plants`: `--kind`, `--form`, `--season summer|autumn|winter`, `--width`, `--height`, `--length`, `--ends`, `--flower`, `--color-seed`, plus the
options common to every family. In Python: `PlantSpec(kind, seed, color_seed=None, form=None, season="summer", width=None, height=None,
length=None, ends=None, flower=None)`.

## Output

Metres, Z up, the foot at the origin on z = 0: rusty's wind sways a point by its height over it.

Objects, one per role: `Stems` (`Plant_stem`), all the wood and, in a clipped plant, the dark inside that no gap shows through; `Leaves`
(`Plant_leaves`) and `Flowers` (`Plant_flowers`), where the plant has them. Leaves and petals are single sheets, so both materials are double-sided.
Every object carries `plant_gen`, `plant_gen_kind` and `plant_gen_seed` (text for a seed of 2^31 or more).

**Foliage is geometry, in pieces** (`shapes.py`). A boxwood's piece is a spray of nine leaves on a twig, 19 triangles; a yew's has 15 needles, 31; a
juniper's is a plume of 17 cords, 34; a hydrangea's leaf has 11, and each flower of a head 8. A boxwood of 60 cm needs 1,500 to 2,000 sprays to read right at 2 m.

Colours are in `COLOR_0`, one to a piece: darker inside and low down, paler for what has grown since the last clipping. UVs: on a leaf, a needle or a petal U runs
across it and V along it, 0 to 1, each leaf of a spray by itself; on wood in metres.

The sidecar (`plan_to_dict` in `plan.py`): the spec, `species`, `season`, `variants`, `dimensions` (height, spread, and `clear_radius`, for the engine's collider:
nine tenths of the foliage stand within it of the foot, or of a hedge's middle line), `outline` of a clipped one (length, width, height, and `joins`: which
of its ends, `left` or `right`, go on), `stems`, `leaf_pieces`, `flower_heads`, `autumn` and the colours.

## Weight

Over seeds 0 to 15, in summer, built and exported on a cloud session's processor:

| kind | Triangles, least | median | most | GLB of the median (most) | Seconds, median (most) | Suggestion | Ceiling |
|---|---|---|---|---|---|---|---|
| `boxwood` | 15,000 | 58,000 | 129,000 | 5.8 MB (12.9) | 1.4 (3.4) | 60,000 | 1,500,000 |
| `yew` | 71,000 | 143,000 | 286,000 | 14.2 MB (28.7) | 3.2 (5.8) | 150,000 | 3,500,000 |
| `hydrangea` | 17,000 | 49,000 | 79,000 | 4.1 MB (6.5) | 0.8 (1.2) | 50,000 | 600,000 |
| `juniper` | 51,000 | 93,000 | 144,000 | 8.8 MB (13.8) | 1.9 (3.2) | 95,000 | 1,200,000 |

A clipped plant's weight follows its skin: about 57,000 triangles for a metre of boxwood hedge 45 cm by 75, 108,000 for a metre of yew 60 cm by 1.2 m. The
heaviest, a hedge 4 m long of the greatest section, takes 305,000 (boxwood) and 779,000 (yew). This is the full level of detail, for a plant a few steps away.

## How it grows

- **Clipped** (`outline.py`, `recipes/clipped.py`). From above every height is one rounded rectangle drawn in by an inset; a profile says how far at
  which height. That one surface is walked over, a spray to each cell of it in two layers, tips near the outline and twigs starting in the dark
  inside; shears stray a little, and hollows and new shoots break it.
- **Loose** (`recipes/loose.py`). Stems spread evenly over the ground, each arching to its place on a mound; leaves in pairs, each pair turned a quarter from
  the last; a dome of florets on most ends.
- **Spreading** (`recipes/spreading.py`). Long branches to every side, the lowest the longest, shorter ones to either side of them, sprays along all.

A stem that would run through another is left out; a juniper's long branch turns aside first.

## Files

Wood, leaf meshes, bark, autumn and the rules on them are `core/vegetation/`'s, which the trees use too. Here:

- `REFERENCES.md` the plants measured, and the sources
- `kinds.py` species as data, a class to each recipe
- `spec.py` `PlantSpec`, validated on construction
- `shapes.py` the sprays, leaves and florets
- `outline.py` the surface a clipped plant is cut to, and its dark inside
- `growth.py` what a recipe hands on: parts as data
- `recipes/` one module per way of growing
- `plan.py` the recipe, the season's colours, the measures and the sidecar
- `measured.py` a plant's sizes, and the spans they are held to
- `rules.py` what every plan is held to, in the sweep and on each one the command line makes
- `build.py` the Blender objects and materials; the only module that needs Blender
- `tools/garden.py` bushes before a shop front (`restaurant`) or a brownstone (`garden`)
