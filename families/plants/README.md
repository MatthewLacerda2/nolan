# Plants

Bushes and hedges by species, clipped and loose, and climbers over a wall, in summer, autumn and winter; potted plants for rooms and pavements; and cut flowers for a vase. This is the `plants` family of Nolan (see the
top-level `README.md`); it follows the same rules as the others (`families/buildings/ARCHITECTURE.md`): simple, proven techniques,
look at the renders. Trees are a family of their own. Commands below run from the repository root.

## Kinds

A **kind** is a species: a row of data in `kinds.py` (`KINDS`), whose class says which recipe grows it; the climbers' rows are in `climbing/kinds.py`. A game asks for "a hydrangea"
or "a yew hedge", its batches and files are named by kind, and each species has its own weight, so the species is the kind
and what it is clipped to is `--form`.

| kind | What it is | Recipe | `--form` | Height | Spread |
|---|---|---|---|---|---|
| `boxwood` | small oval leaves, clipped tight | `clipped` | `ball`, `hedge`, `cone`, `cube` | about 0.3-1.5 m | 0.3-0.95 m, a hedge to 4 m long |
| `yew` | dark flat needles, clipped, larger | `clipped` | `hedge`, `cone`, `cube`, `ball` | about 0.5-2.2 m | 0.45-1.1 m, a hedge to 4 m long |
| `hydrangea` | many stems, broad leaves in pairs, domed flower heads in blue, pink, white or green-cream | `loose` | `mounded`, `upright`, `open` | about 0.6-2.0 m, 1.1 at the median | about 0.8-1.9 m |
| `juniper` | long low branches in layers, with flat plumes of scaly cords | `spreading` | `arching`, `tiered`, `carpet` | about 0.15-1.7 m, 0.6 at the median | about 1-2.6 m |
| `ivy` | common ivy: evergreen, dense, small lobed leaves | `climber` | `column`, `fan`, `leaning`, `curtain` | the wall's, to 15 m | the wall's, to 8 m |
| `boston_ivy` | broad three-lobed leaves, red in autumn, bare stems in winter | `climber` | the same | the wall's, to 15 m | the wall's, to 8 m |
| `bougainvillea` | woody, shoots that arch off the wall, bracts in magenta, purple, red, orange or white | `climber` | the same | to 8 m | the wall's, to 8 m |

What a seed picks first is structure (`variants` in the sidecar), then sizes from measured ranges (`REFERENCES.md`):

- **clipped**: the form and its shape (a ball `round`, `flattened`, `full` or `tall`; a hedge `flat`, `domed` or `battered`), `trim` (how much has grown
  since the last clipping: `crisp`, `grown` all over, `tufted` here and there), `foot` (`skirted` to the ground, or `bare` with its stems showing),
  `flaw` (a `hollow` or two, `leaning`, or `none`);
- **loose**: the form (`open` has a gap where stems are missing), `balance`, a `stray` leader or two a little over the rest, `bloom`;
- **spreading**: the form, `balance`, a `notched` side, a `stray` branch, tips `nodding` or `rising`;
- **climber**: the form (`column`, narrow and high; `fan`, wide from one root or two; `leaning`, away `toward` one side; `curtain`, from roots
  along the whole foot), `runners` (`none`, `few` or `many` stems ahead of the rest), `foot` (`leafy`, or `bare` old stems), `growth` (`whole`, or with `gaps`).

### Potted plants, and cut flowers

Each is sized to an opening, a planter's or a vase's, and is its own asset: either can be swapped.

| kind | What it is | Recipe | `--form` | Openings it takes | Height over the soil |
|---|---|---|---|---|---|
| `snake_plant` | stiff upright leaves, banded or yellow-edged | `swords` | `sword`, `nest`, `spear` | 10-60 cm | 0.08-1.1 m |
| `monstera` | large heart-shaped leaves, cut and holed, on long stalks | `stalked` | `bushy`, `spreading`, `pole` | 16-60 cm | 0.35-1.6 m |
| `rubber_plant` | thick oval leaves all round upright stems | `caned` | `single`, `cluster`, `branched` | 14-60 cm | 0.5-2.3 m |
| `fiddle_leaf_fig` | broad wavy leaves with a waist, often a little tree | `caned` | `single`, `cluster`, `tree` | 18-60 cm | 0.6-2.5 m |
| `boston_fern` | a crown of arching feather leaves that hang over the pot | `fronded` | `mounded`, `weeping`, `upright` | 12-60 cm | 0.2-0.9 m |
| `echeveria` | rosettes of thick pale leaves | `rosettes` | `single`, `offsets`, `cluster` | 6-60 cm | 1-12 cm |
| `olive` | a standard: a bare trunk under a round head | `standard` | `ball`, `loose`, `twin` | 18-60 cm | 0.7-2 m |
| `cut_flowers` | tulips, roses, daisies (gerberas), eucalyptus | `bunch` | `tulips`, `roses`, `daisies`, `eucalyptus`, `mixed` | 0.8-26 cm | 8-60 cm over the mouth |

**Give it the pot's opening.** The options are the fields of `opening` in the sidecar of a `vessels` planter or vase: `--opening` its `width`,
`--opening-shape` its `shape`, `--opening-depth` its `depth`, `--opening-height` its `height`, with which leaves that hang end 3 cm over the ground, and `--opening-mouth` its
`mouth`, with which the plant keeps clear of a jar or a globe that closes in over its soil; without that, of a rim's bead.
Without them the seed draws a round one of a usual size. A long opening gets a row of plants. A size the species does not grow in is refused, and so is a mouth
under three quarters of the opening's depth or under the species' own least (`mouth` in `potted/kinds.py`, 5 to 14 cm): so a fern, at 11 cm, takes a pot of
12 cm with straight sides and not a jar of 13 cm that closes in to 10.
In Python, `spec_for(kind, seed, opening)` (`spec.py`) takes the sidecar's `opening` as it is.

Cut flowers also take the vase's inside, **measured from its floor**: `--depth` is `height` less `floor`, `--neck` is `neck`, and `--neck-height` is
`neck_height` less `floor`. As many flowers are put in as go through the narrowest place, one in a bud vase.

**The origin is in the middle of the opening**, at the soil's surface or the vase's mouth: put it at the pot's `opening.height`, over the pot's own origin on the ground.
Nothing goes through the wall: a brim is taken to stand up to 6 cm over the soil, posts at a square or long one's corners up to 20, and rim and
belly to reach up to 18.5 cm past the opening, less in a small pot. Leaves may hang below z = 0 outside that (`dimensions.below`).

**The soil of a pot with six or eight flat faces is a round one**, the one that fits in it: its sidecar says `round`, and so its corners stay open.

What a seed picks besides the form: how full it is, how its leaves' heights go, its balance, a bare or a leafy foot, a straight or a crooked trunk, how old
its leaves are, which flowers are mixed. They look the same in every `--season`.

### Clipped to a size, and hedges

With `--form`, a clipped plant takes `--width` and `--height`; a hedge, whose width is its thickness, `--length` too. A size no such plant
has is refused, and so is a size for a species that is not clipped. Shoots stand up to about 10 cm out of the size asked for.

A hedge runs along X, its middle at the origin. `--ends` says which ends are `clipped` (the default) and which go on into the next
piece: `joined` for both, `left` (-X) or `right` (+X) for the one. **Pieces of one `--width` and `--height` meet exactly, whatever their seeds and
lengths**: over the last 30 cm each takes the section that every piece of that size has. Set them one length apart, and give them one
`--color-seed`, or each has a green of its own. An end that goes on is open: never leave it without a neighbour.

### Climbers: `--wall`, `--openings`, `--ledges`, `--cover`

A climber is made for a flat wall, which is no part of the asset: `--wall W H` in metres (1 to 8 by 2 to 15), and `--openings x0,z0,x1,z1 ...`, the
windows and doors it leaves free, at most 60, with x from the wall's middle and z from its foot. `--ledges x0,z0,x1,z1,out ...` is what stands out of the wall, by
0.3 m at the most, and is grown over: a string course, a pier. Without `--wall` the seed draws a likely one, with none to four windows and
perhaps a door; `--wall` alone is a wall without openings. `--cover` is the share of the wall that is grown over, 0.05 to 0.95, of what the species can reach: a
place shut in by openings is none, nor is one over 8 m for a bougainvillea.

A root needs 16 cm of wall at the ground between the openings that start under 0.6 m, and a way up from there. A wall without such a place is refused, and so is an
opening that is not on the wall; one over its edge is cut there.

The wall's plane is y = 0 and the plant is before it, towards -Y; its origin is at the wall's foot, in the middle of its width. No part goes through the wall or a ledge. No stem on
the wall is over an opening, and leaves and arching shoots hang at most 4 cm over the edge of one (`OVERHANG`), by the box round them. The furthest from the wall
that anything stands is 24 cm (ivy), 26 cm (Boston ivy) or 95 cm (bougainvillea), and as much more as a ledge does.

An opening is a building's `u0,z0,u1,z1`, as its sidecar has them. `climbing/wall.py`'s `wall_of(sidecar, face)` makes the wall of any face of a row building, up to
where its cornice begins; at more than 8 m wide it takes the middle 8. From the sidecar's `fittings` it keeps free the stone round doors and windows, the stoop, fire escapes,
signs and awnings, 5 cm round each, and has string courses, water tables, the cornice over shops and piers as ledges. A tower is refused, and so is the odd face without a foot,
as where a stoop takes the whole width of a narrow front. Where a blank side wall is recessed between its chimney breasts, the plant stands 6 cm before it:

```python
wall = wall_of(house, "front")
PlantSpec("ivy", seed, wall=(wall.width, wall.height), openings=wall.openings, ledges=wall.ledges, cover=0.6)
```

### When: `--season`

An evergreen (boxwood, yew, juniper) is the same plant all year, duller in winter. A hydrangea's leaves turn and some are down in
autumn, its heads faded; in winter its stems are bare and keep a little under half of the heads, dry. A Boston ivy turns red
by patches, some of it down, and stands bare in winter; a bougainvillea keeps under half of its bracts in autumn and none in winter. The stems are the same in every season.

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- plants --kind hydrangea --flower blue --seed 3 \
    --out out/plants/hydrangea.glb --preview out/plants/hydrangea.png
blender -b --factory-startup -P tools/generate.py -- plants --form ball --width 0.6 --count 12 --out-dir out/plants/balls
blender -b --factory-startup -P tools/generate.py -- plants --form hedge --width 0.45 --height 0.75 --length 1.5 \
    --ends joined --color-seed 1 --count 4 --out-dir out/plants/hedge
blender -b --factory-startup -P tools/generate.py -- plants --kind boston_ivy --season autumn --wall 5 6 \
    --openings -1.8,0.9,-0.7,2.4 0.6,0,1.7,2.1 --cover 0.6 --out out/plants/creeper.glb
blender -b --factory-startup -P families/plants/tools/climbers.py -- --kind ivy --building brownstone --out out/plants/brownstone.png
blender -b --factory-startup -P tools/generate.py -- plants --kind monstera --opening 0.3 --opening-height 0.32 --seed 5 --out out/plants/monstera.glb
blender -b --factory-startup -P families/plants/tools/garden.py -- --scene restaurant --out out/plants/restaurant.png
blender -b --factory-startup -P families/plants/tools/potted.py -- --kind monstera cut_flowers --eye sitting --out out/plants/potted.png
```

Options after `plants`: `--kind`, `--form`, `--season summer|autumn|winter`, `--width`, `--height`, `--length`, `--ends`, `--flower`, `--wall`, `--openings`, `--ledges`, `--cover`, `--opening`,
`--opening-shape`, `--opening-depth`, `--opening-height`, `--opening-mouth`, `--depth`, `--neck`, `--neck-height`, `--color-seed`, plus the
options common to every family. In Python: `PlantSpec(kind, seed, color_seed=None, form=None, season="summer", width=None, height=None,
length=None, ends=None, flower=None, wall=None, openings=None, ledges=None, cover=None, opening=None, opening_shape=None, opening_depth=None,
opening_height=None, opening_mouth=None, neck=None, neck_height=None, depth=None)`.

## Output

Metres, Z up, the foot at the origin on z = 0 (a potted plant's, in the middle of its soil): rusty's wind sways a point by its height over it.

Objects, one per role: `Stems` (`Plant_stem`), all the wood and, in a clipped plant, the dark inside that no gap shows through; `Leaves`
(`Plant_leaves`), `Flowers` (`Plant_flowers`) and `Soil` (`Plant_soil`), those the plant has. Green stalks, and the stems of cut flowers, are part of `Leaves`. Leaves and petals are single sheets, so both materials are double-sided.
Every object carries `plant_gen`, `plant_gen_kind` and `plant_gen_seed` (text for a seed of 2^31 or more).

**Foliage is geometry, in pieces** (`shapes.py`). A boxwood's piece is a spray of nine leaves on a twig, 19 triangles; a yew's has 15 needles, 31; a
juniper's is a plume of 17 cords, 34; a hydrangea's leaf has 11, and each flower of a head 8. An ivy's piece is a hanging
spray of five leaves, 31 triangles (three leaves, 19, on young stems); a Boston ivy's leaf has 11 with its stalk, a bougainvillea's spray of five leaves 21, and its three flowers in
their bracts 18. A boxwood of 60 cm needs 1,500 to 2,000 sprays to read right at 2 m.

**Large leaves are made one by one** (`potted/broad.py`): the outline is data, with veins from the rib to the margin; where the strips between two veins part, the leaf is cut or
has a hole. It is folded along its rib, droops by its own weight, curls and twists, and no two of a plant share their size, turn and age. A succulent's leaf is a closed solid.

Colours are in `COLOR_0`, one to a piece: darker inside and low down, paler for what has grown since the last clipping. UVs: on a leaf, a needle or a petal U runs
across it and V along it, 0 to 1, each leaf of a spray by itself; on wood in metres.

The sidecar (`plan_to_dict` in `plan.py`): the spec, `species`, `season`, `variants`, `dimensions` (height, spread, and `clear_radius`, for the engine's collider:
nine tenths of the foliage stand within it of the foot, or of a hedge's middle line; of a climber, of its wall; and of a potted one `below`, how far under z = 0 it reaches), `outline` of a clipped one (length, width, height, and `joins`: which
of its ends, `left` or `right`, go on), `wall` of a climber (its width, height,
`openings` and `ledges`, and the `cover` that was reached), `opening` of a potted one, `stems` (a monstera's pole is none), `leaf_pieces`, `flower_heads` (of a climber, its pieces of three flowers), `autumn` and the
colours: `leaves` is the one that most leaves have, and `skins`, of a potted one, every colour of its large leaves, petals and green stalks. They are the ones it is painted from.

## Weight

Over seeds 0 to 15, in summer, built and exported on a cloud session's processor:

| kind | Triangles, least | median | most | GLB of the median (most) | Seconds, median (most) | Suggestion | Ceiling |
|---|---|---|---|---|---|---|---|
| `boxwood` | 15,000 | 58,000 | 129,000 | 5.8 MB (12.9) | 1.4 (3.4) | 60,000 | 1,500,000 |
| `yew` | 71,000 | 143,000 | 286,000 | 14.2 MB (28.7) | 3.2 (5.8) | 150,000 | 3,500,000 |
| `hydrangea` | 17,000 | 49,000 | 79,000 | 4.1 MB (6.5) | 0.8 (1.2) | 50,000 | 600,000 |
| `juniper` | 51,000 | 93,000 | 144,000 | 8.8 MB (13.8) | 1.9 (3.2) | 95,000 | 1,200,000 |
| `ivy` | 25,000 | 52,000 | 81,000 | 3.7 MB (5.8) | 0.6 (1.0) | 55,000 | 3,000,000 |
| `boston_ivy` | 6,700 | 17,000 | 70,000 | 1.0 MB (4.3) | 0.3 (1.1) | 20,000 | 1,000,000 |
| `bougainvillea` | 15,000 | 69,000 | 167,000 | 5.7 MB (14.3) | 0.8 (1.9) | 70,000 | 2,500,000 |
| `snake_plant` | 1,700 | 8,700 | 23,000 | 0.3 MB (0.7) | 0.5 (1.2) | 9,000 | 450,000 |
| `monstera` | 4,600 | 6,000 | 8,200 | 0.2 MB (0.3) | 0.1 (0.5) | 6,000 | 150,000 |
| `rubber_plant` | 3,300 | 6,800 | 15,000 | 0.2 MB (0.5) | 0.1 (0.2) | 8,000 | 200,000 |
| `fiddle_leaf_fig` | 3,900 | 10,200 | 20,000 | 0.4 MB (0.7) | 0.3 (0.7) | 10,000 | 250,000 |
| `boston_fern` | 8,700 | 20,000 | 28,000 | 1.0 MB (1.5) | 0.6 (1.2) | 18,000 | 400,000 |
| `echeveria` | 5,000 | 21,500 | 27,000 | 0.6 MB (0.8) | 0.5 (1.2) | 19,000 | 1,000,000 |
| `olive` | 15,000 | 48,000 | 97,000 | 4.4 MB (9.1) | 1.2 (3.9) | 45,000 | 1,200,000 |
| `cut_flowers` | 1,700 | 5,400 | 23,000 | 0.2 MB (0.9) | 0.2 (1.2) | 5,000 | 200,000 |

A long planter full of them is the heaviest: the most found, in one 1.3 m long, is 362,000 for olives, 325,000 for echeverias and 142,000 for snake plants.

A clipped plant's weight follows its skin: about 57,000 triangles for a metre of boxwood hedge 45 cm by 75, 108,000 for a metre of yew 60 cm by 1.2 m. The
heaviest, a hedge 4 m long of the greatest section, takes 305,000 (boxwood) and 779,000 (yew). This is the full level of detail, for a plant a few steps away; the coarser ones are below.

A climber's weight follows the wall it takes (its seconds are the plan's too):

| kind | Triangles for a square metre grown over | A brownstone's front, `--cover 0.6` | The heaviest: 8 by 15 m, `--cover 0.95` |
|---|---|---|---|
| `ivy` | 5,700 | 141,000, 10.1 MB, 1.6 s | 689,000, 49.3 MB, 8 s |
| `boston_ivy` | 1,900 | 43,000, 2.4 MB, 0.8 s | 217,000, 13.3 MB, 3.4 s |
| `bougainvillea` | 8,600 | 124,000, 10.7 MB, 1.3 s | 456,000, 38.8 MB, 5.5 s (it takes 8 m of the height) |

## Levels of detail

`--lod 0 1 2` makes three (the repository's README, *Levels of detail*), each from the same plan. Medians over seeds 0 to 15 in summer, what levels 1 and 2 have
of level 0's, and the most seen there:

| kind | Level 0 | 1 | 2 | Share | Most, by level |
|---|---|---|---|---|---|
| `boxwood` | 54,000 | 17,000 | 5,900 | 32%, 11% | 129,000, 41,000, 14,000 |
| `yew` | 141,000 | 48,000 | 18,000 | 34%, 13% | 286,000, 97,000, 37,000 |
| `hydrangea` | 49,000 | 24,000 | 13,000 | 48%, 27% | 79,000, 39,000, 21,000 |
| `juniper` | 88,000 | 31,000 | 9,900 | 35%, 11% | 144,000, 49,000, 15,000 |
| `ivy` | 51,000 | 18,000 | 6,300 | 34%, 12% | 81,000, 27,000, 9,800 |
| `boston_ivy` | 17,000 | 6,900 | 2,500 | 41%, 15% | 70,000, 27,000, 9,800 |
| `bougainvillea` | 62,000 | 28,000 | 15,000 | 45%, 25% | 167,000, 74,000, 40,000 |
| `snake_plant` | 8,700 | 2,800 | 1,300 | 32%, 15% | 23,000, 7,200, 3,000 |
| `monstera` | 6,000 | 2,600 | 1,300 | 43%, 21% | 8,200, 3,700, 1,700 |
| `rubber_plant` | 6,800 | 2,100 | 940 | 31%, 14% | 15,000, 4,600, 1,900 |
| `fiddle_leaf_fig` | 10,000 | 2,700 | 1,300 | 27%, 12% | 20,000, 5,000, 2,200 |
| `boston_fern` | 20,000 | 8,400 | 4,600 | 43%, 23% | 28,000, 12,000, 6,600 |
| `echeveria` | 21,000 | 11,000 | 4,500 | 53%, 21% | 27,000, 14,000, 5,600 |
| `olive` | 48,000 | 25,000 | 9,100 | 53%, 19% | 97,000, 51,000, 17,000 |
| `cut_flowers` | 5,400 | 1,600 | 1,000 | 30%, 18% | 23,000, 6,500, 3,600 |

Those far over a third and a tenth are the ones whose edge is made of single leaves: a floret, a pinna or a spray that is gone leaves a notch there. A bare Boston ivy, which
is all outline, keeps about two thirds at level 1 and half at level 2, and small ones up to nine tenths and three quarters. Each object is cut by its own size, as rusty switches them:

- **Pieces** (`COARSER` in `shapes.py`): nearly all stay where they are, with fewer and plainer leaves, over the same area. They grow about their middles, or in the skin of a
  clipped plant about their tips, so that its outline stays. Which of them stay hangs on their place in the plan, and level 2's are among level 1's.
- **Large leaves and petals** (`COARSER` in `potted/broad.py`) all stay, with fewer veins and flatter between them, as large and in the mean of their colours; a monstera's keep
  their cuts and lose their holes, a snake plant's keep their margins and lose their bands. A frond keeps its pinnae, each of two triangles, then of one.
- **Stems** have fewer sides and run straighter, but not where they go over a ledge or come up out of a pot; the dark inside of a clipped plant has fewer faces.
- **Soil** has fewer crumbs and the same edge at every level: with fewer sides it would come out of a thin pot at its corners, or leave the wall between them. In a round pot
  its side, which is under that, leans in, as the wall of a bowl does.
- **What is larger reaches no further than it may**: a piece that would hang over an opening, into the wall, the ground or the top of a pot is moved off it, and made smaller where
  it has no room (`kept_clear` in `climbing/leaves.py`, `Plan._pieces`); a large leaf that would lie in a rim stays as fine as it has to (`Sheets.clear`).

`tests/pure_plants_levels.py` holds that a level covers as much of the picture as level 0, to 6% (`core/vegetation/cover.py`; a bunch to 8%, bare stems on a wall to 12%), in the same colours, and keeps
clear of what level 0 does. `tests/pure_plants_meeting.py` holds that leaves, heads, stems and soil meet at every mix of levels, and two pieces of a hedge too.
`tests/pure_plants_pots.py` holds that plants, bunches and soil stay inside the pots and vases of `families/vessels`, with both at every mix of levels.

## How it grows

- **Clipped** (`outline.py`, `recipes/clipped.py`). From above every height is one rounded rectangle drawn in by an inset; a profile says how far at
  which height. That one surface is walked over, a spray to each cell of it in two layers, tips near the outline and twigs starting in the dark
  inside; shears stray a little, and hollows and new shoots break it.
- **Loose** (`recipes/loose.py`). Stems spread evenly over the ground, each arching to its place on a mound; leaves in pairs, each pair turned a quarter from
  the last; a dome of florets on most ends.
- **Spreading** (`recipes/spreading.py`). Long branches to every side, the lowest the longest, shorter ones to either side of them, sprays along all.
- **Climber** (`climbing/stems.py`, `climbing/leaves.py`, `recipes/climber.py`). Places are scattered over the free wall, none too near another; from the roots
  the growth reaches each by the way that costs least, up being cheap, sideways dear and down dearest. So stems part and never meet, none crosses an
  opening, and stopping at the `cover` asked leaves an uneven edge. The stems are then laid over the wall's ledges. Leaves hang from the stems as shingles, in deeper layers where the growth is old.

- **Potted** (`recipes/`: `swords`, `stalked`, `caned`, `fronded`, `rosettes`, `standard`). A leaf that would touch the pot is held higher, step by step, and left out where that is not enough; a stem
  is set more upright and nearer the middle. Where nothing has room the plant is refused.
  A monstera's stalk that starts behind its pole comes round it. In a row, limbs and stalks keep off the trunks and poles of the plants beside.
- **Bunch** (`recipes/bunch.py`). Each stem keeps its own line from the vase's middle out, so none crosses another; the flowers spread to a dome as wide as they need.

A stem that would run through another is left out; a juniper's long branch turns aside first, and a climber's
growth finds another way.

## Files

Wood, leaf meshes, bark, autumn and the rules on them are `core/vegetation/`'s, which the trees use too. Here:

- `REFERENCES.md` the plants measured, and the sources
- `kinds.py` species as data, a class to each recipe
- `species.py` what every species says of itself
- `spec.py` `PlantSpec`, validated on construction, and `spec_for`, a plant for a given pot
- `shapes.py` the sprays, leaves and florets, and what each is at a coarser level
- `outline.py` the surface a clipped plant is cut to, and its dark inside
- `growth.py` what a recipe hands on: parts as data
- `climbing/` the climbers: `kinds.py` their data, `wall.py` the wall, its openings and ledges, `stems.py`, `leaves.py`, and `rules.py`
- `recipes/` one module per way of growing
- `plan.py` the recipe, the season's colours, the measures and the sidecar
- `measured.py` a plant's sizes, and the spans they are held to
- `rules.py` what every plan is held to, in the sweep and on each one the command line makes
- `build.py` the Blender objects and materials; the only module that needs Blender
- `potted/` what grows in a pot: `kinds.py` its species, `opening.py` the opening, the wall round it and the soil, `broad.py` large leaves and petals, `held.py` what
  the recipes share, `paint.py` the colours, `rules.py` its rules
- `tools/garden.py` bushes before a shop front (`restaurant`) or a brownstone (`garden`), potted plants before the shop (`terrace`)
- `tools/potted.py` plants in the planters and vases of `families/vessels` that they fit
- `tools/climbers.py` climbers on their walls, drawn for the picture only: a sheet, a square metre, or a face of a row building
