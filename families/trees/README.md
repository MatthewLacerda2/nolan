# Trees

Street trees by species, grown branch by branch from a few numbers and a seed. This is the `trees` family of
Nolan (see the top-level `README.md`); it follows the same rules as the others
(`families/buildings/ARCHITECTURE.md`): simple, proven techniques, look at the renders. Commands
below run from the repository root.

## Kinds

A **kind** is a species: a row of data in `kinds.py` (`KINDS`) with its measured sizes, how it branches,
its leaf, its colours and its two triangle counts. Species share the recipe while their structure is the same.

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
(`cluster`), the leaf's shape (`leaf.SHAPES`) and whether the bark flakes.

What a seed picks first is structure, from what its species has:

- **form** (`--form` forces one): `leader`, one stem to the top with limbs up its sides; `fork`, a trunk that
  divides into two or three; `open_head`, four or five stems rising from one place; `vase`, three to six that arch out.
  A plane and a honey locust have the first three, a ginkgo the first two, a pin oak `leader`, an elm `vase`;
- **crown**: one of the species' three (a plane's `rounded`, `spreading` or `oval`); **balance**: `even`, or `one_sided`, reaching to the light;
- **trunk**: `upright`, `leaning`, or `swept`, leaning and curving up again;
- how many limbs, where each leaves and where on the crown's edge it ends.

It is a street tree: its low branches are pruned to clear people and traffic. The lowest
branch hangs 2.4 to 6 m up, 2.9 to 4.3 at the median, by the species (`dimensions.crown_base` in the sidecar). It stands on the
ground with a flared foot; no root, tree pit or guard.

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- trees --seed 3 \
    --out out/trees/plane_3.glb --preview out/trees/plane_3.png
blender -b --factory-startup -P tools/generate.py -- trees --count 12 --out-dir out/trees/planes
blender -b --factory-startup -P tools/generate.py -- trees --kind american_elm --seed 3 --out out/trees/elm_3.glb
blender -b --factory-startup -P families/trees/tools/street.py -- --species pin_oak ginkgo --out out/trees/street.png
blender -b --factory-startup -P families/trees/tools/species.py -- --out out/trees/species.png
```

Options after `trees`: `--kind`, `--form`, `--trunk-diameter` (metres at breast height), `--foliage leafy|bare`
(the same tree with or without its leaves), `--color-seed`, plus the options common to every family. In
Python: `TreeSpec(kind, seed, color_seed=None, form=None, dbh=None, foliage="leafy")`.

## Output

Metres, Z up, the trunk's foot at the origin on z = 0: rusty's wind sways a point by its height over it.

Objects: `Bark`, all the wood, and `Leaves`, when it has them, with the materials `Tree_bark` and
`Tree_leaves`. Both are open meshes. A branch is a tube that starts inside the wood that carries it; where it is
thicker than 4 cm the two are drawn onto one smooth surface and share its normals, so no joint shows. A leaf
is a stalk and a few folded triangles, seen from both sides (`Tree_leaves` is double-sided): 5 on a plane or a ginkgo,
6 on a pin oak, 2 on an elm, whose stalk is too short to draw, and 12 on a honey locust: 11 leaflets, each for about two
of a real leaf's 20 to 30 (`REFERENCES.md` has the count).

Colours are in the corner colour attribute `COLOR_0`: the patches of a plane's bark and the furrows along
the others', which are larger than a tiling texture, and a green per leaf, darker inside the crown. UVs: on the bark U runs round the branch and V
along it, in metres; on a leaf U runs across the blade and V along it, 0 to 1. Every object
carries `tree_gen`, `tree_gen_kind` and `tree_gen_seed` custom properties (text for a seed of 2^31 or more).

The sidecar (`plan_to_dict` in `plan.py`) holds the spec, the `species`, the `variants` the seed chose,
`dimensions` (height, trunk diameter at breast height, crown width, `crown_base`: the clear height
under the crown, leaves included), `lean_degrees`, the `foliage`, the number of `leaves` and the colours.

## Weight

This is the full level of detail, for a tree a few steps away.

| kind | Triangles, least | median | most | GLB of the median (most) | Suggestion | Ceiling |
|---|---|---|---|---|---|---|
| `london_plane` | 81,000 | 228,000 | 422,000 | 15 MB (29) | 250,000 | 1,000,000 |
| `honey_locust` | 108,000 | 473,000 | 828,000 | 48 MB (83) | 475,000 | 2,000,000 |
| `pin_oak` | 87,000 | 264,000 | 516,000 | 23 MB (46) | 275,000 | 2,000,000 |
| `ginkgo` | 108,000 | 256,000 | 428,000 | 18 MB (31) | 250,000 | 1,500,000 |
| `american_elm` | 278,000 | 534,000 | 918,000 | 38 MB (67) | 550,000 | 2,500,000 |

Over seeds 0 to 47 for the plane, 0 to 15 for the others. The smaller a species' leaf, the more of them cover the same
crown: an elm has about 145,000. A tree of the thickest trunk takes more than the most here (a honey locust up to about 1,280,000).

**A street of thirty at this level is 7 to 17 million triangles**: too much to draw them all so. A street wants a handful of
different trees, placed many times and turned, and coarser levels for all but the nearest two or three. The
plan is ready for those levels: the skeleton and the leaves are data, and `Detail` cuts the wood coarser.

## How it grows

Recursive branching from a species' numbers, after Weber and Penn (1995). The stems and limbs head for
places on the crown's envelope, so that together they fill it; branches, branchlets and twigs then leave
to either side at the species' spacings and angles. The radii come last, by da Vinci's rule, from the
length of wood each point carries, so nothing is thicker than what holds it. A branch that would run into a
stem it does not grow on is then pruned, with all it carries. The leaves are as many as
give the crown its measured leaf area, or as its shoots have room for; where those are too few, the
leaves stand closer, so that no crown looks bare. The skeleton is data (`Branch`), and only `wood.py` and `leaf.py`
make geometry from it.

## Files

- `REFERENCES.md` the trees measured, what photographs show of their branching, and the sources
- `kinds.py` species as data
- `spec.py` `TreeSpec`, validated on construction
- `structure.py` the choices a seed makes, and the sizes that follow from the trunk
- `crown.py` the crown's envelope
- `growth.py` the skeleton: every branch's line and radii
- `foliage.py` where the leaves sit and how they turn
- `wood.py`, `leaf.py` the meshes, the latter with each species' leaf shape; `paint.py` their colours
- `plan.py` all of it in order, the measures and the sidecar
- `measured.py` a tree's sizes against measured ones, and the spans they are held to
- `rules.py` what every plan is held to, in the sweep and on each one the command line makes
- `build.py` the Blender objects and materials; the only module that needs Blender
- `tools/street.py` trees of one or several species before a row of the family's buildings
- `tools/species.py` one sheet of several species, to tell them by their outlines
