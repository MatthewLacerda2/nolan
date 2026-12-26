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

**The trunk's diameter leads.** Height, crown width and crown length follow it as they do on measured trees
(`REFERENCES.md`), each a little off the mean; a tree further off than measured ones are is refused.

What a seed picks first is structure:

- **form** (`--form` forces one): `leader`, one stem to the top with limbs up its sides; `fork`, a trunk that
  divides into two or three; `open_head`, four or five stems rising from one place;
- **crown**: `rounded`, `spreading` or `oval`; **balance**: `even`, or `one_sided`, reaching to the light;
- **trunk**: `upright`, `leaning`, or `swept`, leaning and curving up again;
- how many limbs, where each leaves and where on the crown's edge it ends.

It is a street tree: its low branches are pruned to clear people and traffic. Over seeds 0 to 499 the lowest
branch hangs 2.95 to 5.4 m up, 4.15 at the median (`dimensions.crown_base` in the sidecar). It stands on the
ground with a flared foot; no root, tree pit or guard.

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- trees --seed 3 \
    --out out/trees/plane_3.glb --preview out/trees/plane_3.png
blender -b --factory-startup -P tools/generate.py -- trees --count 12 --out-dir out/trees/planes
blender -b --factory-startup -P families/trees/tools/street.py -- --out out/trees/street.png
```

Options after `trees`: `--kind`, `--form`, `--trunk-diameter` (metres at breast height), `--foliage leafy|bare`
(the same tree with or without its leaves), `--color-seed`, plus the options common to every family. In
Python: `TreeSpec(kind, seed, color_seed=None, form=None, dbh=None, foliage="leafy")`.

## Output

Metres, Z up, the trunk's foot at the origin on z = 0: rusty's wind sways a point by its height over it.

Objects: `Bark`, all the wood, and `Leaves`, when it has them, with the materials `Tree_bark` and
`Tree_leaves`. Both are open meshes. A branch is a tube that starts inside the wood that carries it; where it is
thicker than 4 cm the two are drawn onto one smooth surface and share its normals, so no joint shows. A leaf
is five triangles, a stalk and three folded lobes, seen from both sides (`Tree_leaves` is double-sided).

Colours are in the corner colour attribute `COLOR_0`: the patches of the bark, which are larger than a tiling
texture, and a green per leaf, darker inside the crown. UVs: on the bark U runs round the branch and V
along it, in metres; on a leaf U runs across the blade and V along it, 0 to 1. Every object
carries `tree_gen`, `tree_gen_kind` and `tree_gen_seed` custom properties (text for a seed of 2^31 or more).

The sidecar (`plan_to_dict` in `plan.py`) holds the spec, the `species`, the `variants` the seed chose,
`dimensions` (height, trunk diameter at breast height, crown width, `crown_base`: the clear height
under the crown, leaves included), `lean_degrees`, the `foliage`, the number of `leaves` and the colours.

## Weight

This is the full level of detail, for a tree a few steps away. Over seeds 0 to 47: 82,000 triangles for the smallest,
227,000 for the median and 421,000 for the largest, a little under half of it wood; the thickest trunk
reaches about 612,000. The GLB of the median tree is 15 MB (5 to 29 MB), a bare one's 5 MB. The kind's
suggestion is 250,000 and its ceiling 1,000,000.

**A street of thirty at this level is 7 million triangles**: too much to draw them all so. A street wants a handful of
different trees, placed many times and turned, and coarser levels for all but the nearest two or three. The
plan is ready for those levels: the skeleton and the leaves are data, and `Detail` cuts the wood coarser.

## How it grows

Recursive branching from a species' numbers, after Weber and Penn (1995). The stems and limbs head for
places on the crown's envelope, so that together they fill it; branches, branchlets and twigs then leave
to either side at the species' spacings and angles. The radii come last, by da Vinci's rule, from the
length of wood each point carries, so nothing is thicker than what holds it. A branch that would run into a
stem it does not grow on is then pruned, with all it carries. The leaves are as many as
give the crown its measured leaf area. The skeleton is data (`Branch`), and only `wood.py` and `leaf.py`
make geometry from it.

## Files

- `REFERENCES.md` the trees measured, what photographs show of their branching, and the sources
- `kinds.py` species as data
- `spec.py` `TreeSpec`, validated on construction
- `structure.py` the choices a seed makes, and the sizes that follow from the trunk
- `crown.py` the crown's envelope
- `growth.py` the skeleton: every branch's line and radii
- `foliage.py` where the leaves sit and how they turn
- `wood.py`, `leaf.py` the meshes; `paint.py` their colours
- `plan.py` all of it in order, the measures and the sidecar
- `measured.py` a tree's sizes against measured ones, and the spans they are held to
- `rules.py` what every plan is held to, in the sweep and on each one the command line makes
- `build.py` the Blender objects and materials; the only module that needs Blender
- `tools/street.py` trees before a row of the family's buildings
