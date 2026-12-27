# Tables

Tables put together from parts, as real ones are: a base, what the top is screwed to, and a top with an edge of its own. This is
the `tables` family of Nolan (see the top-level `README.md`); it follows the same rules as the others
(`families/buildings/ARCHITECTURE.md`): simple, proven techniques, look at the renders. Commands below run from the
repository root.

## Kinds, bases and designs

A **kind** is what a game asks for: `cafe` (round or square, 60 to 92 cm, for two to four), `dining` (four to ten) and `bar` (104 to
108 cm high, for stools, two to six). A **base** is what holds the top up; five recipes (`recipes/`) make them:

| base | What it is | Shapes of top |
|------|------------|---------------|
| `turned`, `square`, `tapered`, `splayed` | four legs and an apron, some with stretchers at the two ends or in an H | square, rectangular, oval; round from 1.10 m |
| `disc`, `cast`, `cross`, `claws` | a column on a plate, a cast foot, four arms, or three or four claws | round, square |
| `tulip` | one line from the floor to the top | round, square, oval |
| `twin` | two columns, each on a cast foot, a cross or claws | rectangular, oval |
| `trestle` | two ends (a post, a pair, crossed bars, a sawhorse) and a beam or a rod between them | rectangular, oval |
| `sled` | two closed metal frames on the floor: of tube, of flat bar, with a rail along the front and rear, with a bar up the middle of each, or leaning out or in; some with a bar between them | rectangular; square on a café or bar table |
| `folding` | crossed legs, a bar low between them or on the floor, café tables only | round, square |

**What a base is of** (`Form.of` in `kinds.py`): a sled, a disc, a cast foot and a tulip are of metal, the others of wood, paint or metal. The seed picks a
base that some material of its design can make, then the material, then a form made of it.

A **top** is a `slab` (wood, paint, stone, metal, steel, glass, concrete), `boards` or `slats`. A slab's edge is square, eased, a bullnose
or a band of brass or steel; round slatted tops end in a hoop. Loose boards lie on the apron, or on cleats where the base has no rail that reaches them.

A **design** is a row of `kinds.py`: the bases, shapes, tops, edges and materials that go together in one style at one place, and their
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
`--color-seed`, plus the options common to every family. Each but the first and the last limits the designs the seed picks from; a combination that no
design has is refused. In Python: `TableSpec(kind, seed, color_seed=None, style=None, place=None, base=None, shape=None, top=None, surface=None)`.

## Output

Metres, Z up, the top's middle over the origin, standing on z = 0, its long side to the front, -Y. A folding table is open.

Objects, those that the table has: `Frame`, `Top`, `Band` and `Feet`, with the materials `Table_<role>_<surface>` (`Table_top_stone`). Each is a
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

## Weight

Seeds 0 to 47, on a cloud machine:

| kind | triangles, median (largest) | GLB, median (largest) | seconds to plan and build | suggestion | ceiling |
|------|------|------|------|------|------|
| `cafe` | 3,110 (7,220) | 115 KB (260) | 0.02 (0.05) | 5,000 | 60,000 |
| `dining` | 2,260 (7,680) | 92 KB (281) | 0.03 (0.06) | 6,000 | 80,000 |
| `bar` | 2,310 (7,350) | 95 KB (255) | 0.02 (0.06) | 6,000 | 60,000 |

The heaviest is a pair of pedestals on claws, 10,196 triangles, the most of 5,000 seeds of each kind.

## The rules

`rules.py`, held on every plan by the sweep and by the command line. Joints, crossings, folds, twists and the ground are those of
`core/furniture/rules.py`. A table's own:

- **Standing.** Its weight falls 3 cm inside its feet, and still 5 mm inside with someone leaning on the top, 5 cm in from the edge, all the way
  round: 15 kg on a café or bar table, 25 on a dining table.
- **Seats.** Two at least find room at a café or bar table, four at a dining table, with 13 cm for a thigh over the highest seat.
- **Racking.** Two ends that only the top ties together each stand on a foot at least 15 cm broad both ways, as a pair of pedestals does.
- **Measured spans** (`measured.py`).

**Places are found, not declared** (`places.py`). A `Sitter` (`kinds.py`) is what a seat takes: how far its feet, its arms and its back reach from the
middle of its front edge. As many as fit are set round the table, each up to 10 cm under the top and less where its feet would meet the base, clear of each
other. The numbers are the most found over thousands of chairs and bar stools of `families/seats`; `tests/pure_tables.py` holds them to it, and
draws real ones up to tables of their style: it alone knows both families.

## Files

- `REFERENCES.md` the tables measured, and the sources
- `kinds.py` bases, designs, sizes and odds, as data; `spec.py` `TableSpec`, validated on construction
- `structure.py` the choices a seed makes, and the leading sizes
- `recipes/` a module per way of making a base, from the parts and supports of `core/furniture/` (`members.py`, `supports.py`); `tops.py` the tops, their edges and cleats
- `places.py` where the seats go, and the room under the top
- `plan.py` all of it in order, the colours and the sidecar
- `measured.py`, `rules.py` what a plan is held to
- `build.py` the Blender objects and materials; the only module that needs Blender
