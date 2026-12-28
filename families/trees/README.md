# Trees

Street and park trees by species, in summer, autumn and winter, grown branch by branch from a few numbers and a seed, and palms, grown frond by frond. This is the `trees` family of
Nolan (see the top-level `README.md`); it follows the same rules as the others
(`families/buildings/ARCHITECTURE.md`): simple, proven techniques, look at the renders. Commands
below run from the repository root.

## Kinds

A **kind** is a species: a row of data in `kinds.py` (`KINDS`) with its measured sizes, how it branches,
its leaf, its colours and its two triangle counts. Species share a recipe while their structure is the same: `RECIPES` in `kinds.py`
says which each has, `branching` for those of this section, `palm` for the three further down (*Palms*).

Sizes are a street tree's; a park tree's are further down.

| kind | What it is | Trunk | Height | Crown |
|------|------------|-------|--------|-------|
| `london_plane` | New York's large street tree: a stout trunk in patches of cream, olive and brown, a high wide crown, broad lobed leaves | 0.35-0.9 m | about 14-29 m | about 9-26 m wide |
| `honey_locust` | open and feathery: several stems or a crooked one, spreading tiers with sky between, leaves of many leaflets | 0.2-0.6 m | about 9-19 m | about 7-20 m wide |
| `pin_oak` | a round-topped pyramid on a straight leader, its low limbs drooping, the middle ones level, the high ones rising; leaves cut into pointed lobes | 0.3-0.8 m | about 8-21 m | about 5-16 m wide |
| `ginkgo` | narrow, sparse and spiky: a few stiff limbs at a steep angle, studded with spurs, fan leaves in clusters on them | 0.25-0.65 m | about 11-19 m | about 5-14 m wide |
| `american_elm` | a vase: the trunk divides low into stems that rise, arch over and hang at their ends | 0.4-1.1 m | about 15-28 m | about 13-28 m wide |

**The trunk's diameter leads.** Height, crown width and crown length follow it as they do on measured trees
(`REFERENCES.md`), each a little off the mean; a tree further off than measured ones are is refused. The plane's
regressions are published ones; the other four species' are drawn through a few trees each, which that file lists.

A species is data. Where one grows unlike the plane it is by a property that any may have: how far over its start a
limb ends (`limb_goal`; a negative one hangs), how late a stem bends to its end and how far it arches over it (`pull`,
`arch`), how evenly the limbs fill the crown (`limb_reach`), twigs that turn down (`Order.rise`) or are spurs
(`cluster`), the leaf's shape (`SHAPES` in `core/vegetation/leaf.py`), whether the bark flakes, how much heavier its low limbs are (`low_limbs`), how flat a crown may be (`squattest`) and what its leaves turn to (`autumn`).

What a seed picks first is structure, from what its species has:

- **form** (`--form` forces one): `leader`, one stem to the top with limbs up its sides; `fork`, a trunk that
  divides into two or three; `open_head`, four or five stems rising from one place; `vase`, three to six that arch out.
  A plane and a honey locust have the first three, a ginkgo the first two, a pin oak `leader`, an elm `vase`;
- **crown**: one of the species' three (a plane's `rounded`, `spreading` or `oval`); **balance**: `even`, or `one_sided`, reaching to the light;
- **trunk**: `upright`, `leaning`, or `swept`, leaning and curving up again;
- how many limbs, where each leaves and where on the crown's edge it ends.

A heavy limb sweeps and never turns back at an elbow (`growth._toward`, `growth._limb`): one that starts away from the axis
stays on its side of it, and one that outgrows the end of its stem goes on along the stem's way.

It stands on the ground with a flared foot; no root, tree pit, guard or fallen leaves.

### Where it grows: `--site`

`street`, the default: its low branches are pruned to clear people and traffic. The lowest
branch hangs 2.4 to 6 m up, 2.9 to 4.3 at the median, by the species (`dimensions.crown_base` in the sidecar).

`park`: open-grown, with numbers of its own (`PARK` in `kinds.py`) and spans of its own (`measured.spans`). The same seed has the
same trunk; its crown starts lower, spreads wider for its height, and its low limbs are heavier.

| kind | Lowest branch, median | Width of the crown for its height, median: street, park |
|---|---|---|
| `london_plane` | 2.7 m | 0.72, 0.88 |
| `honey_locust` | 2.4 m | 0.97, 1.14 |
| `pin_oak` | 0.8 m, its low limbs sweeping nearly to the ground | 0.68, 0.79 |
| `ginkgo` | 2.1 m | 0.56, 0.79 |
| `american_elm` | 2.8 m | 0.98, 1.16 |

### When: `--season`

- `summer`, the default: green.
- `autumn`: the leaves turned from green to the species' colour and on to its browner one: ginkgo and honey locust yellow, pin oak
  russet to red, elm yellow, plane yellow-brown. How far the season has come differs from tree to tree and from patch to patch of a
  crown (`turned_colors` in `core/vegetation/paint.py`), and on about half of the trees some of the leaves are down, half of them at most, by patches
  (`thinned` in `core/vegetation/foliage.py`; the patches' sizes are `TURNS` and `FALLS` in `plan.py`).
- `winter`: no leaves.

The wood is the same in every season, and an autumn tree's leaves are its summer ones, less the fallen.

## Palms

One trunk without branches and a crown of fronds. They are data in `palms/kinds.py` (`PALMS`), made by the modules of `palms/`.

| kind | What it is | Trunk's height | Over all | Crown |
|---|---|---|---|---|
| `coconut_palm` | a slender ringed trunk that leans from a swollen foot and comes up to the light; 22 to 35 long fronds, their leaflets hanging like a curtain; nuts under them | 5.5-15 m | about 9-20 m | about 7-11 m wide |
| `date_palm` | the Canary Island date palm: a stout trunk in diamonds of cut leaf bases, a dense round crown of 50 to 125 stiff fronds with leaflets in several planes | 4-13 m | about 8-18 m | about 8-11 m wide |
| `fan_palm` | the Mexican fan palm: a thin, very tall trunk and a small crown of 26 to 42 pleated fans, often over a skirt of dead ones | 8-24 m | about 9-26 m | about 3-4 m wide |

**The trunk's height leads** (`--trunk-height`), as a palm's trunk does not thicken with age. What a seed picks first (`variants`):

- **trunk**, how it stands: `upright`, `leaning`, `bowed` (leaning hard at the foot, then up) or `crooked` for a coconut; `upright` or
  `leaning` for a date; those and `curved` for a fan;
- **crown**: `full`, `open` or `blown` to one side by the wind; `globe`, `lifted` or `cut` to a feather duster; `globe`, `open` or `tuft`;
- **dead** fronds hanging under it (`--dead-fronds none|few|skirt`; only a fan palm has a skirt), and the **boots**, old leaf bases that stay on the trunk, down to about 0.9 m from the ground at most;
- **fruit** (`--fruit yes|no`): coconuts, green to brown by the bunch, or strands of dates; a fan palm has none.

Fronds leave the top by the golden angle, the newest upright, and come down as they age; each bends by its own weight and has its
own twist. One that would run into the trunk, or hang nearer the ground than the species' `clear`, is held higher. The wind has taken
leaflets from some of a coconut's old ones.

**A palm is evergreen and the same in a street and a park.** `--season summer` and `--site street`, the defaults, are taken and change
nothing; any other season or site, `--form` and `--trunk-diameter` are refused, as a palm's own options are for the other trees.

The fronds, their stalks and the fruit are the object `Leaves`, the trunk and the boots `Bark`: what hangs from the crown sways with it. A leaflet
is a folded blade of 8 triangles on a coconut, which bends, and of 4 on a date palm, which is stiff; a fan has 10 to a finger.
Its sidecar has, beside a tree's fields, the `trunk_height` and `crown_center` (where the newest frond leaves), and tells `leaves` (living
fronds), `dead_leaves` and the `fruit`'s `bunches` and `nuts`; `autumn` is null.

**Weight**, seeds 40 to 55, at full detail:

| kind | Triangles, least | median | most | GLB of the median (most) | Suggestion | Ceiling |
|---|---|---|---|---|---|---|
| `coconut_palm` | 51,000 | 68,000 | 79,000 | 3.0 MB (3.5) | 70,000 | 350,000 |
| `date_palm` | 58,000 | 90,000 | 109,000 | 5.6 MB (7.1) | 90,000 | 450,000 |
| `fan_palm` | 26,000 | 36,000 | 44,000 | 1.6 MB (2.1) | 35,000 | 250,000 |

The tallest with fruit or a skirt takes up to about 93,000, 131,000 and 59,000. A beach of forty coconut palms is under 3 million triangles, a fifth
of as many street trees. The coarser levels are under *Levels of detail*.

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- trees --seed 3 \
    --out out/trees/plane_3.glb --preview out/trees/plane_3.png
blender -b --factory-startup -P tools/generate.py -- trees --count 12 --out-dir out/trees/planes
blender -b --factory-startup -P tools/generate.py -- trees --kind american_elm --seed 3 --out out/trees/elm_3.glb
blender -b --factory-startup -P tools/generate.py -- trees --site park --season autumn --count 12 --out-dir out/trees/park
blender -b --factory-startup -P tools/generate.py -- trees --kind coconut_palm --count 12 --out-dir out/trees/palms
blender -b --factory-startup -P tools/generate.py -- trees --kind fan_palm --dead-fronds skirt --trunk-height 12 --out out/trees/fan.glb
blender -b --factory-startup -P families/trees/tools/street.py -- --species coconut_palm --trees 8 --out out/trees/palms.png
blender -b --factory-startup -P families/trees/tools/street.py -- --species pin_oak ginkgo --season autumn --out out/trees/street.png
blender -b --factory-startup -P families/trees/tools/species.py -- --site park --season winter --out out/trees/species.png
```

Options after `trees`: `--kind`, `--form`, `--trunk-diameter` (metres at breast height), `--site street|park`,
`--season summer|autumn|winter`, `--color-seed`, and for palms `--trunk-height`, `--dead-fronds` and `--fruit`, plus the options common to
every family. In Python: `TreeSpec(kind, seed, color_seed=None, form=None, dbh=None, site="street", season="summer")`,
`PalmSpec(kind, seed, color_seed=None, height=None, dead=None, fruit=None)`, or `recipes.spec_of(kind, seed, **options)` for either.

## Output

Metres, Z up, the trunk's foot at the origin on z = 0: rusty's wind sways a point by its height over it.

Objects: `Bark`, all the wood, and `Leaves`, when it has them, with the materials `Tree_bark` and
`Tree_leaves`. Both are open meshes. A branch is a tube that starts inside the wood that carries it; where it is
thicker than 4 cm the two are drawn onto one smooth surface and share its normals, so no joint shows. A leaf
is a stalk and a few folded triangles, seen from both sides (`Tree_leaves` is double-sided): 5 on a plane or a ginkgo,
6 on a pin oak, 2 on an elm, whose stalk is too short to draw, and 12 on a honey locust: 11 leaflets, each for about two
of a real leaf's 20 to 30 (`REFERENCES.md` has the count).

Colours are in the corner colour attribute `COLOR_0`: the patches of a plane's bark and the furrows along
the others', which are larger than a tiling texture, and a colour per leaf, darker inside the crown. UVs: on the bark U runs round the branch and V
along it, in metres; on a leaf U runs across the blade and V along it, 0 to 1. Every object
carries `tree_gen`, `tree_gen_kind` and `tree_gen_seed` custom properties (text for a seed of 2^31 or more).

The sidecar (`plan_to_dict` in `plan.py`) holds the spec, the `species`, the `variants` the seed chose,
`dimensions` (height, trunk diameter at breast height, crown width, `crown_base`: the clear height
under the crown, leaves included), `lean_degrees`, the number of `leaves`, `autumn` (how far the leaves have `turned` and what share has `fallen`; null in
another season) and the colours. A branching tree's site and season are in its `spec`; a palm has neither.

## Weight

This is the full level of detail, for a tree a few steps away.

| kind, in summer | Triangles, least | median | most | GLB of the median (most) | Suggestion | Ceiling |
|---|---|---|---|---|---|---|
| `london_plane` | 112,000 | 229,000 | 417,000 | 15 MB (28) | 250,000 | 1,000,000 |
| in a park | 134,000 | 269,000 | 449,000 | 18 MB (31) | 275,000 | |
| `honey_locust` | 108,000 | 432,000 | 762,000 | 43 MB (76) | 475,000 | 2,000,000 |
| in a park | 129,000 | 439,000 | 736,000 | 44 MB (74) | 475,000 | |
| `pin_oak` | 87,000 | 280,000 | 493,000 | 24 MB (44) | 275,000 | 2,000,000 |
| in a park | 130,000 | 352,000 | 652,000 | 31 MB (58) | 350,000 | |
| `ginkgo` | 126,000 | 290,000 | 566,000 | 21 MB (41) | 300,000 | 1,500,000 |
| in a park | 241,000 | 431,000 | 829,000 | 32 MB (61) | 425,000 | |
| `american_elm` | 257,000 | 476,000 | 841,000 | 36 MB (61) | 550,000 | 2,500,000 |
| in a park | 338,000 | 565,000 | 946,000 | 43 MB (71) | 550,000 | |

Over seeds 0 to 15. The smaller a species' leaf, the more of them cover the same
crown: an elm has about 145,000. A tree of the thickest trunk takes more than the most here (a honey locust up to about 1,280,000). An autumn tree
has no more than its summer one, and a winter tree only the wood.

**A street of thirty at this level is 7 to 17 million triangles**: too much to draw them all so. A street wants a handful of
different trees, placed many times and turned, and coarser levels for all but the nearest two or three.

## Levels of detail

`--lod 0 1 2` makes three (the repository's README, *Levels of detail*), each from the same plan. Medians at levels 0, 1 and 2, over seeds 0 to 7
(winter 0 to 5, palms 40 to 55), and what levels 1 and 2 have of level 0's in summer:

| kind | Summer | In a park | Winter | Share |
|---|---|---|---|---|
| `london_plane` | 241,000, 76,000, 28,000 | 268,000, 87,000, 33,000 | 108,000, 40,000, 18,000 | 33%, 12% |
| `honey_locust` | 445,000, 170,000, 29,000 | 467,000, 178,000, 30,000 | 46,000, 20,000, 8,700 | 38%, 6% |
| `pin_oak` | 210,000, 61,000, 23,000 | 301,000, 89,000, 34,000 | 48,000, 18,000, 9,800 | 28%, 11% |
| `ginkgo` | 218,000, 48,000, 15,000 | 366,000, 87,000, 27,000 | 86,000, 25,000, 4,400 | 23%, 7% |
| `american_elm` | 488,000, 157,000, 59,000 | 567,000, 185,000, 71,000 | 256,000, 82,000, 34,000 | 32%, 12% |
| `coconut_palm` | 69,000, 25,000, 5,700 |  |  | 37%, 8% |
| `date_palm` | 90,000, 35,000, 9,900 |  |  | 39%, 11% |
| `fan_palm` | 36,000, 15,000, 3,600 |  |  | 42%, 10% |

A level leaves out what is about a pixel wide where rusty switches to it, half and a quarter of a picture 1080 lines high. A palm's trunk and
its crown are each cut by their own size, as rusty switches them; a branching tree's two objects are so near in size that the tree's stands for both:

- **Leaves**: fewer, larger and plainer ones over the same area (`core/vegetation/coarser.py`; `COARSER` in `leaf.py` has each shape's).
  Which stay hangs on their place in the plan, level 2's are among level 1's, and each grows about its own middle, so nothing moves;
  their colours keep their mix.
- **Wood**: fewer sides, and only the points of a line that show. A tube is made thicker by what fewer sides take from its width, so a
  bare crown stays as dense. A spur among leaves is left out, and so is a fillet too small to see.
- **Fronds** all stay: their leaflets are fewer and wider, a fan loses its pleats and in the end some fingers. Dates become a wider strand.
- **A palm's trunk** has its scars or diamonds at level 1; at level 2 it is plain, in the mean of its bark's colours.

`tests/pure_trees_levels.py` holds that a crown covers as much of the picture as at level 0, to 6%, and spreads it the same way
(`core/vegetation/cover.py`). `tests/pure_trees_meeting.py` holds that a crown at any level meets the wood at any other: a frond's foot is inside the
trunk, and a leaf starts by its twig, within what the two levels may leave out. A tree so far off that it is a flat picture is rusty's.

## How it grows

Recursive branching from a species' numbers, after Weber and Penn (1995). The stems and limbs head for
places on the crown's envelope, so that together they fill it; branches, branchlets and twigs then leave
to either side at the species' spacings and angles. The radii come last, by da Vinci's rule, from the
length of wood each point carries, so nothing is thicker than what holds it. A branch that would run into a
stem it does not grow on is then pruned, with all it carries. The leaves are as many as
give the crown its measured leaf area, or as its shoots have room for; where those are too few, the
leaves stand closer, or more to a spur, so that no summer crown looks bare. The skeleton is data (`Branch`), and only `wood.py` and `leaf.py`
of `core/vegetation` make geometry from it.

## Files

The wood's and the leaves' meshes, where on a shoot a leaf sits, their colours, autumn, and the rules on them are not a tree's alone:
they are in `core/vegetation/`, whose `__init__.py` says how a plant is grown from them. Here is what knows of a tree:

- `REFERENCES.md` the trees measured, what photographs show of their branching, and the sources
- `kinds.py` species as data
- `spec.py` `TreeSpec`, validated on construction
- `structure.py` the choices a seed makes, and the sizes that follow from the trunk
- `crown.py` the crown's envelope
- `growth.py` the skeleton: every branch's line and radii
- `foliage.py` which branches bear leaves, and how many a tree has
- `paint.py` the bark: a plane's flakes, or the shared furrows
- `plan.py` all of it in order, the measures and the sidecar
- `measured.py` a tree's sizes against measured ones, and the spans they are held to
- `rules.py` what every plan is held to, in the sweep and on each one the command line makes
- `recipes.py` what specifies, plans, checks and describes a kind, by its recipe
- `palms/` the palms: `REFERENCES.md`, `kinds.py`, `spec.py`, `structure.py` (choices and the trunk's line), `crown.py` (fronds), `trunk.py`
  (rings, diamonds and boots), `fruit.py`, `plan.py`, `measured.py`, `rules.py`
- `build.py` the Blender objects and materials; the only module that needs Blender
- `tools/street.py` trees of one or several species before a row of the family's buildings
- `tools/species.py` one sheet of several species, to tell them by their outlines
