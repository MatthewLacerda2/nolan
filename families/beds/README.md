# Beds

Single and double beds, made with their bedding or bare: a frame put together from parts, a mattress of a standard size, and
bedclothes that lie on it and hang. This is the `beds` family of Nolan (see the top-level `README.md`); it follows the same rules
as the others (`families/buildings/ARCHITECTURE.md`): simple, proven techniques, look at the renders. Commands below run from the
repository root.

## Kinds, frames and looks

A **kind** is `single` (one sleeps in it: a mattress of `twin` or `twin_xl`) or `double` (two: `full`, `queen` or `king`). There are no bunk beds.
A **frame** is how it holds together:

| frame | What it is | Headboards | Footboards |
|-------|------------|------------|------------|
| `slatted` | four posts and the rails between them, and slats on ledges of the side rails | panel, planks, slats, spindles, arched, cane | none, low, high |
| `metal` | the same of tube, with ball finials | bars, scrolls, planks | none, low, high |
| `poster` | the same with four high posts, turned, tapered or square, without a canopy | arched, panel, spindles, planks | none, low |
| `sleigh` | two ends that curl outward to a roll | sleigh | low, high |
| `upholstered` | padded rails, on feet | tight, tufted, channelled, winged | none, low |
| `platform` | a low deck, flush with the mattress or a ledge round it, on a plinth or legs | panel, planks, slats, cane, shelved, tight, channelled, none | none |
| `box` | a padded box, on feet or behind a pleated skirt | tight, tufted, channelled, arched, planks, spindles, none | none |
| `storage` | a case with two or three drawers down each side | panel, planks, shelved, tight, none | none |

A **look** is a row of `LOOKS` in `kinds.py`: a frame in one style, and the headboards, footboards, feet and surfaces that go together
there, with their odds. The seed picks a style, a look, and then from its lists. A new look is a new row; which of the headboards above a
style has with a frame is there too. A footboard is filled as the headboard is, or with planks or bars where it is too low for that.
Some beds have a box spring under the mattress (`variants.sprung`).

**Sets match by `--color-seed`**, as in `families/seats`: a bed's frame and padding have the colours of every piece of furniture of its style, in every
surface that both have. The **bedding draws from sets of its own** (`BEDDING` in `plan.py`), a few to a style, whites the likeliest. It has no
stripes: a pattern is a texture.

## Bedding

`--bedding made` (the default) or `bare`. **A made bed** has a sheet on its mattress, one or two sleeping pillows a person (`variants.pillows`: `lying`,
`stacked`, `leaning` on the headboard, or `double`, two rows of those) and one of these (`--cover`):

- `duvet`, up to the pillows, plain or stitched in boxes or channels, hanging in folds;
- `folded`, a duvet turned back over itself, so that its other side shows;
- `blanket`, tucked in all round with a fold at each corner of the foot, and the sheet turned down over it;
- `coverlet`, thin, over the pillows too, often quilted. Not with a `winged` headboard.

Over its foot may lie (`variants.extra`) a `throw`, a `folded` blanket or, on a tucked one, a `quilt`. **A bare bed** shows its mattress, piped, and
plain, buttoned or with a pillow top, on its slats or its base. There is no unmade bed.

**Throw pillows are the `pillow` of `families/seats`**, never part of a bed: `pillow_at` in the sidecar says where they go, as a sofa's does.

**The bedclothes are made in `cloth.py`, without a simulation.** A `Cloth` is a grid of lines laid flat, each point of which goes over the mattress, round
its edge and down: past a corner of the foot the two ways of the grid make the cone that hangs there. Folds, creases, stitching and the
lift of a pillow under it are numbers at a place, drawn from streams. Its filling has a thickness of its own and its hem is round.
Where a footboard or a post stands at the foot, that end goes down behind the mattress, and the two sides end by it. A frame that goes on past the
mattress by a hand or more, and one with drawers, has its cover end above it. What lies on a cloth is another one `on` it, with the same lines.

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- beds --kind double --seed 3 \
    --out out/beds/double_3.glb --preview out/beds/double_3.png
blender -b --factory-startup -P tools/generate.py -- beds --kind single --style farmhouse --bedding bare \
    --count 12 --out-dir out/beds/farmhouse
```

Options after `beds`: `--kind`, `--style`, `--size`, `--frame`, `--headboard`, `--footboard`, `--bedding`, `--cover`, `--color-seed`, plus the options common
to every family. Each limits the looks the seed picks from; a combination that no look has is refused: what is asked for is never
replaced. In Python: `BedSpec(kind, seed, color_seed=None, style=None, size=None, frame=None, headboard=None, footboard=None, bedding="made", cover=None)`.

## Output

Metres, Z up, the middle of the mattress over the origin, standing on z = 0, its foot facing -Y and its head at +Y.

Objects, those that the bed has: `Frame`, `Panel` (what fills a headboard of another surface than the frame: cane, or wood between metal posts), `Slats`,
`Handle`, `Body` (what is padded), `Spring`, `Mattress` (a bare one), `Sheet` (a made one), `Pillow`, `Cover` and `Throw`, with the materials
`Bed_<role>_<surface>`. Each is a set of closed meshes, one per part. Colours are in `COLOR_0`; a cover turned back has two. UVs are in metres, V along the grain or
from the foot to the head of the cloth, as it lies flat. Every object carries `bed_gen`, `bed_gen_kind`, `bed_gen_style` and `bed_gen_seed` custom properties.

The sidecar (`plan_to_dict` in `plan.py`): the spec, `style`, `place` (always `indoor`), the `variants` the seed chose (named in `structure.py`; `none`, 0 or false
for what the bed has not), and

- `dimensions`: over all; `clear_height`, from the floor to the lowest of the slats, their beam, the rails or the deck, 0 on a closed base (what stands behind the head or beside the rails does not count); the headboard's and the footboard's height, null without;
- `mattress`: its `size`, `width`, `length`, `thickness`, and `top_height`, the sleeping height over the floor without the covers;
- `persons`, and `lie_at` for each, from -X to +X: `position`, the middle of their share on top of the covers, `head`, the place under their head, `pillow`, and
  `facing_degrees`, how far they are turned about Z from lying with the head to +Y. By `pillow` the head is on theirs that `lies` (the upper of two), on the mattress (`none`, a bare bed), or, where all of
  theirs are propped up to sit against (`leans`), on the rear one **as it would lie**: a game that puts someone to sleep there lays that pillow down, or hides it;
- `get_in_from`: `side` (`left` is -X, `right` is +X; `foot` too where nothing stands there), where someone stands there and the turn about Z from facing -Y that has them face the bed;
- `pillow_at`: as a sofa's (`families/seats/README.md`), without a place for a bolster; empty where there is nothing to lean on. The place is halfway between those of the smallest and the largest pillow that
  go there, so each is within about 3.5 cm of what it leans on and stands on, or into it;
- `weight_kg`, the mattress and the bedding with it, and `materials` (surface and colour per role).

## Weight

Over seeds 0 to 47, made. A batch of 48 takes 42 s of doubles and 30 of singles, one Blender each, both at once.

| | triangles, smallest | median | largest | GLB, median (largest) | suggestion | ceiling |
|---|---|---|---|---|---|---|
| `single` | 12,100 | 20,300 | 36,200 | 650 KB (1.3 MB) | 26,000 | 150,000 |
| `double` | 18,400 | 27,900 | 56,500, caned at both ends | 850 KB (2 MB) | 36,000 | 180,000 |

A cover takes 9,000 to 12,000 of them, a caned panel up to 30,000, as its strands are modelled. A bare double takes 10,400 (median).

## Levels of detail

`--lod 0 1 2` makes three: the frame and the pillows by the shared parts of `core/furniture` (`families/seats/README.md`, *Levels of detail*), and a cloth (`Cloth.meshes` in `cloth.py`) with those of its lines alone
where its folds and creases make a difference. **What lies under a cloth does not come through it** at any mix of levels: the cloth may be off its place by a third of its thickness at most, or of the thinnest
cloth on it, and by less where its upper face would come too near what it covers (`_clears`). Quilting goes at level 2 where it is hardly deeper than the slack. The underside has fewer lines than the upper face. `tests/pure_beds_levels.py` sweeps them.

| median triangles, seeds 0 to 40 | level 0 | level 1 | level 2 | heaviest, by level |
|---|---|---|---|---|
| single | 20 196 | 8 744 | 5 934 | 33 946, 19 506, 12 238 |
| double | 27 744 | 12 034 | 6 422 | 56 354, 25 416, 16 684 |

## The rules

`rules.py`, held on every plan by the sweep and by the command line. Joints, crossings, folds, twists and the ground are those of every piece of
furniture (`core/furniture/rules.py`); a bed's own are:

- **Standing.** The weight falls inside the feet, also with a person of 80 kg who sits on either edge or at the foot.
- **Carried.** Under the mattress no gap is wider than 11.5 cm, over its whole length, at the middle and near both sides.
- **Cloth.** Nothing under a cloth comes through it, and nothing beside or on it goes into it, by more than 2 mm (2 cm for a pillow that lies on it): measured from each point of the
  parts to the faces of the cloth. It lies on the mattress, and no hem is nearer than 3 cm to the floor.
- **As it is finished.** What is asked of the cloths' own meshes: an underside, which has fewer lines than the upper face, stays under it (a bunched corner of a hem may be off by 2 mm); most of a cover is within 1 cm of the mattress; none runs on past what it
  lies on, and a quilt or a throw on a tucked blanket stays out of the frame.
- **Places.** Each head is on the mattress near its end, and a throw pillow of 36 cm fits at every place that asks for one.
- **Measured spans** (`Kind.spans`).

`tests/pure_beds.py` sweeps the seeds, `tests/pure_beds_options.py` every option with every other and every combination of every look, `tests/pure_beds_cloth.py` tries a
cloth by itself, and `tests/pure_beds_measured.py` measures on the finished meshes what the sidecar says, with throw pillows of `families/seats` at `pillow_at`.

## Files

- `REFERENCES.md` the beds measured, and the sources
- `kinds.py` sizes, frames, looks and odds, as data; `spec.py` `BedSpec`, validated on construction
- `structure.py` the choices a seed makes, and the leading sizes
- `frames.py` what carries the mattress, a recipe per frame; `ends.py` headboards and footboards
- `bedding.py` mattress, pillows and covers, fitted to whatever frame they lie in; `cloth.py` the cloth itself
- `plan.py` all of it in order, who lies where, the colours and the sidecar
- `seen.py` what meshes are from straight above, below or the front, for the sidecar and the rules
- `measured.py`, `rules.py` what a plan is held to
- `build.py` the Blender objects and materials; the only module that needs Blender
