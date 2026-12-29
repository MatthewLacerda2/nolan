# Tables

Tables put together from parts, as real ones are: a base, what the top is screwed to, and a top with an edge of its own. This is
the `tables` family of Nolan (see the top-level `README.md`); it follows the same rules as the others
(`families/buildings/ARCHITECTURE.md`): simple, proven techniques, look at the renders. Commands below run from the
repository root.

## Kinds, bases and designs

A **kind** is what a game asks for: `cafe` (round or square, 60 to 92 cm, for two to four), `dining` (four to ten) and `bar` (104 to
108 cm high, for stools, two to six), `desk` (for one, who sits at its front) and `coffee` (38 to 46 cm high, for before a sofa; nobody sits at it). A **base** is
what holds the top up; the recipes (`recipes/`) make them:

| base | What it is | Shapes of top |
|------|------------|---------------|
| `turned`, `square`, `tapered`, `splayed` | four legs and an apron, some with stretchers at the two ends or in an H | square, rectangular, oval; round from 1.10 m |
| `disc`, `cast`, `cross`, `claws` | a column on a plate, a cast foot, four arms, or three or four claws | round, square |
| `tulip` | one line from the floor to the top | round, square, oval |
| `twin` | two columns, each on a cast foot, a cross or claws | rectangular, oval |
| `trestle` | two ends (a post, a pair, crossed bars, a sawhorse) and a beam or a rod between them | rectangular, oval |
| `sled` | two closed metal frames on the floor: of tube, of flat bar, with a rail along the front and rear, with a bar up the middle of each, or leaning out or in; some with a bar between them | rectangular; square on a café or bar table |
| `folding` | crossed legs, a bar low between them or on the floor, café tables only | round, square |

Of a desk, and of a coffee table where it says so:

| base | What it is | Shapes of top |
|------|------------|---------------|
| four legs as above | with drawers in the apron, a panel under the rear one, a shelf low down | rectangular; a coffee table's round, square and oval too |
| `horses` | two trestles (pairs of posts, crossed bars, sawhorses), tied by a board behind the knees | rectangular |
| `loop` | two closed metal frames, coffee tables too, some with a shelf | rectangular, square |
| `lift` | sit-stand: a telescopic column on a long foot at each side | rectangular |
| `panels`, `cases` | a board at each end; or a stack of drawers at both, or at one with a board or legs at the other; a panel between them | rectangular, an L |
| `posts` | six legs | an L |
| `pegs` | turned pegs or hairpins, each screwed on, under the top or a tray with drawers; coffee tables too | all but an L |

And of a coffee table alone, beside `disc`, `cast`, `claws` and `tulip`: `drum` (smooth, reeded, slatted, drawn in at the waist), `plinth` (a block, one over a
foot in its shade, a pair), `fins` (boards that cross, or three from a post), `box` (bays and drawers on a foot), `waterfall` (the top runs down to the floor at both ends, all of one material and one thickness).
A `free` top is a rounded one of no name, and `corner` an L.

**What it has besides** (`FITTINGS` in `bases.py`): `drawers` under the top, or an open niche; a `stack` of them beside the knees; a `panel` that closes the
rear; a `hole` for cables; a low row of `pigeonholes` on the top, a secretary's; a `shelf` below; and a `nest`, a lower table partly under a coffee
table, at its side or its rear; a nest has no drawers and no shelf. Nothing has drawers under slats, through which one would see that they are fronts alone. A base says which it takes, a kind how common each is, and a style how fronts and handles are made (`looks.py`). `--fitting` asks for one.

**What a base is of** (`Form.of` in `bases.py`): a sled, a loop, a lift, a disc, a cast foot, a tulip and a hairpin are of metal, a plinth
of stone or concrete too, a waterfall of what its top is of, the others of wood, paint or metal. The seed picks a
base that some material of its design can make, then the material, then a form made of it.

A **top** is a `slab` (wood, paint, stone, metal, steel, glass, concrete), `boards` or `slats`. A slab's edge is square, eased, a bullnose
or a band of brass or steel; round slatted tops end in a hoop. Loose boards lie on the apron, or on cleats where the base has no rail that reaches them.

A **design** is a row of `kinds.py`, `desk.py` or `coffee.py`: the bases, shapes, tops, edges and materials that go together in one style at one place, and their
odds. The seed picks a place, a style, a design, and then from its lists. A new look is a new row. A new kind is a new `Kind`, its
sizes, who sits at it and its designs; a base that none has yet is a row of `BASES`, and a recipe if none makes it.

**The top's width leads**: its depth, a leg's thickness and a foot's reach follow from it (`structure.py`), and it grows where a seat would not fit between
two legs.

**Sets match by `--color-seed`**, as in `families/seats`: a table and a chair of one `--style`, `--place` and `--color-seed` have one colour in every
surface that both have (`core/furniture/styles.py`). Which surface a base or a top is of comes from the seed.

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- tables --kind dining --seed 3 \
    --out out/tables/dining_3.glb --preview out/tables/dining_3.png
blender -b --factory-startup -P tools/generate.py -- tables --style bistro --place outdoor \
    --count 12 --out-dir out/tables/sidewalk
```

Options after `tables`: `--kind`, `--style`, `--place`, `--base`, `--shape`, `--top slab|boards|slats`, `--surface` (what the top is of),
`--fitting`, `--color-seed`, plus the options common to every family. Each but the first and the last limits the designs the seed picks from; a combination that no
design has is refused. In Python: `TableSpec(kind, seed, color_seed=None, style=None, place=None, base=None, shape=None, top=None, surface=None, fitting=None)`.

## Output

Metres, Z up, the top's middle over the origin, standing on z = 0, its long side to the front, -Y. A folding table is open.

An L's return comes forward at one side. Of a nest the higher table's
top is over the origin.

Objects, those that the table has: `Frame`, `Top`, `Band` and `Feet`, and of a desk or a coffee table `Body` (its boards), `Front`, `Handle` and `Inside` (the dark behind
a drawer, and a cable hole), with the materials `Table_<role>_<surface>` (`Table_top_stone`). Each is a
set of closed meshes, one per part. Colours are in `COLOR_0`. UVs are in metres, V along the grain. A glass top is opaque (`Table_top_glass`), as
all glass here. Every object carries `table_gen`, `table_gen_kind`, `table_gen_style` and `table_gen_seed` custom properties.

The sidecar (`plan_to_dict` in `plan.py`):

- the spec, `style`, `place`, the `variants` the seed chose, `folds`, `weight_kg`, `materials`; `dimensions` over all.
- `top`: its shape, width, depth, height and thickness.
- `room_under`: `height`, up to the lowest rail or cleat over the knees; `width` and `end_width`, the widest room at the front and at an
  end between two things that stand there, its legs as a rule, or a post in the middle and the upright beside it: what is within 12 cm of the edge,
  from 13 cm up to the seat. A plate or a runner on the floor takes none, as feet go over it. Null where nothing stands there. A stretcher across a
  side is not counted, and nobody sits there: `places` says where they do.
- `seat` (`chair` or `stool`) and `seat_height`, the lowest and the highest it is made for; `seats`, how many; `arms_under`, the height of the
  highest arms that go under.
- `places`, one per seat, in metres and degrees:
  - `seat_front`: where the middle of the seat's front edge goes. A chair's origin is half its `seat_depth` (its sidecar's `dimensions`) behind that.
  - `seat_front_with_arms`: the same for a chair whose `arm_height` is over `arms_under`: its arms stop at the top's edge.
  - `yaw_degrees`: the turn about Z that makes a chair, which faces -Y, look at the table.

**To put a chair or a stool at a place**: with `f` the front, `a` the yaw and `d` the `seat_depth`, its origin is `(f.x - d/2 sin a, f.y + d/2 cos a)`, turned by `a`.

**A desk and a coffee table** also have, in the form that a cabinet's sidecar has them:

- `free`: the rectangles of the top that something can stand on, with their `z`: before the pigeonholes, and on them; the two of an L; within a round one.
- `fronts`: each drawer, its `x` and `z` from and to, `y`, its face, and `pulls`, where a hand takes it.
- `shelves`: each open bay, pigeonhole and low shelf, its rectangle, `z`, and `clear_height` up to what is over it.
- of a desk, `cable_holes`, the middles of its holes: a rim and a dark plate that lie on the top, which is not cut. Its `room_under` has a `depth` for knees and shins
  at its one place, and no `end_width`.
- `variants.drawers`: how many are built under the top, which is fewer than the seed asked for where they would be too narrow.
- of a coffee table, no places and no `room_under`, and:
  - `low_table`, the other of a nest: its middle, shape and sizes, `free_share`, how much of its top the higher one does not cover, and `free`, a rectangle there that nothing covers, not always the largest.
  - `distance_to_sofa`: the least from the frontmost edge of the whole piece, its lower table and its handles included, to the sofa, for the legs between.
    That edge is at y = `front_edge`, so the sofa's front goes no nearer than y = `front_edge` - `distance_to_sofa`.

## Weight

Seeds 0 to 47, on a cloud machine:

| kind | triangles, median (largest) | GLB, median (largest) | seconds to plan and build | suggestion | ceiling |
|------|------|------|------|------|------|
| `cafe` | 3,110 (7,220) | 115 KB (260) | 0.02 (0.05) | 5,000 | 60,000 |
| `dining` | 2,260 (7,680) | 92 KB (281) | 0.03 (0.06) | 6,000 | 80,000 |
| `bar` | 2,310 (7,350) | 95 KB (255) | 0.02 (0.06) | 6,000 | 60,000 |
| `desk` | 2,420 (5,750) | 105 KB (275) | 0.03 (0.07) | 6,000 | 80,000 |
| `coffee` | 2,010 (5,900) | 80 KB (217) | 0.02 (0.10) | 5,000 | 60,000 |

The heaviest of the tables that people sit round is a pair of pedestals on claws, 10,196 triangles, the most of 5,000 seeds of each kind. Of 2,500 seeds each, the
heaviest desk has 9,440 (two stacks of drawers) and the heaviest coffee table 10,072 (a reeded drum).

## Levels of detail

`--lod 0 1 2` makes three, by the shared parts of `core/furniture` alone (`families/seats/README.md`, *Levels of detail*): boards become boxes, round tops, columns and hoops have fewer
sides, a fluted drum keeps its flutes longer than its outline asks for, and claws and stretchers lose the points that make no difference. `tests/pure_tables_levels.py` sweeps them.
A plain table of boards has little to give after level 1.
A small round one with nothing under the slack at level 1 leaves out things up to twice as large, to be lighter than level 0 (`role_meshes`).

| median triangles, seeds 0 to 40 | level 0 | level 1 | level 2 | heaviest, by level |
|---|---|---|---|---|
| cafe | 2 980 | 1 700 | 552 | 7 220, 3 604, 1 604 |
| dining | 2 076 | 524 | 312 | 7 680, 2 528, 2 008 |
| bar | 2 308 | 1 128 | 424 | 7 348, 3 064, 1 972 |
| desk | 2 316 | 964 | 620 | 5 700, 2 540, 1 888 |
| coffee | 2 264 | 1 136 | 420 | 5 896, 3 640, 1 836 |

## The rules

`rules.py`, held on every plan by the sweep and by the command line. Joints, crossings, folds, twists and the ground are those of
`core/furniture/rules.py`. A table's own:

- **Standing.** Its weight falls 3 cm inside its feet, and still 5 mm inside with someone leaning on the top, 5 cm in from the edge, all the way
  round: 15 kg on a café or bar table, 25 on a dining table or a desk, 10 on a coffee table; of a nest each by itself.
- **Seats.** Two at least find room at a café or bar table, four at a dining table, with 13 cm for a thigh over the highest seat. One at a desk, with at least 43 cm of depth
  for the knees and 51 of width.
- **Drawers and shelves** big enough to be one.
- **Under its top.** From above, what carries a top stays 3 mm inside its edge. A base that is meant to stand flush with it, or to reach past it, says so and how far
  (`Base.past` in `bases.py`): a round folding table's legs by 7.5 cm, the feet of a pair of pedestals under an oval by 6. Handles are not held to it. The edge is the
  one before its corners are rounded.
- **Nests.** 25 to 75% of the lower top is under the higher one, and it stands at most 5 cm before it.
- **Racking.** Two ends that only the top ties together each stand on a foot at least 15 cm broad both ways, as a pair of pedestals does. Pegs, and the sides of a
  waterfall, are screwed or glued to the top and need none.
- **Measured spans** (`measured.py`).

**Places are found, not declared** (`places.py`). A `Sitter` (`bases.py`) is what a seat takes: how far its feet, its arms and its back reach from the
middle of its front edge. As many as fit are set round the table, each up to 10 cm under the top and less where its feet would meet the base, clear of each
other. The numbers are the most found over thousands of chairs and bar stools of `families/seats`; `tests/pure_tables.py` holds them to it, and
draws real ones up to tables of their style: it alone knows both families. The one at a desk is in the middle of the widest stretch of its front that nothing
stands in, and keeps the room of an office chair, wider than the others. Arms over `arms_under` stop at the edge.

## Files

- `REFERENCES.md` the tables measured, and the sources
- `bases.py` bases, their forms and fittings, and the classes a kind is written with; `kinds.py`, `desk.py`, `coffee.py` the kinds: designs, sizes and odds, as data;
  `looks.py` how each style makes a drawer; `spec.py` `TableSpec`, validated on construction
- `structure.py` the choices a seed makes, and the leading sizes
- `cases.py` a case of boards with drawers and open cells; `made.py` what a recipe gives; `extras.py` the pigeonholes, the cable holes and the lower table
- `recipes/` a module per way of making a base, from the parts and supports of `core/furniture/` (`members.py`, `supports.py`); `tops.py` the tops, their edges and cleats
- `places.py` where the seats go, and the room under the top
- `plan.py` all of it in order, the colours and the sidecar
- `measured.py`, `rules.py` what a plan is held to
- `build.py` the Blender objects and materials; the only module that needs Blender
