# Seats

Chairs, stools, benches, sofas, armchairs, office chairs and throw pillows. The first three, and the frames of some of the others, are put together from parts, as real ones are: legs, rails, slats, spindles, bent tubes, woven sheets. This is the `seats`
family of Nolan (see the top-level `README.md`); it follows the same rules as the others
(`families/buildings/ARCHITECTURE.md`): simple, proven techniques, look at the renders. Commands below run from the
repository root.

## Kinds, builds and designs

A **kind** is what a game asks for: `chair`, `stool`, `bench`, `sofa`, `armchair`, `pillow` or `office`. Those four are under
*Sofas, armchairs and pillows* and *Office chairs*; from here to there it is about the others. A **build** is how it holds together, with a recipe each in
`recipes/`:

| build | What holds it | Legs | Backs |
|-------|---------------|------|-------|
| `stick` | a solid seat: legs sunk in it from below, the back from above | turned, round, a pedestal, a star | bow, spindles, slats, panel, open |
| `joined` | four legs and the rails between them, the rear legs running up as the back's posts | square, tapered, round, turned | ladder, slats, spindles, cross, splat, panel, open |
| `bentwood` | a rod of steamed wood, or of cane, bent into rear legs and hoop, and a ring for the seat | bentwood | hoop, woven, slats, open |
| `tube` | bent metal tube | four_tube, sled, cantilever | woven, panel, ladder, slats, open |
| `folding` | crossed side frames; metal ones may be one tube bent over the top | folding | ladder, slats, panel, woven |
| `perch` | a small seat, round, square or a saddle, of one board or of slats on a plate, on legs that spread to where they have to stand; or on a column, or a plate it turns on | turned, round, square, tapered, rod (metal), tripod, a pedestal, a star | none, or a low open, panel, spindles, slats, bow |
| `sheet` | a pressed seat on legs folded out of sheet, two faces to each | sheet | none |
| `ends` | a plank on two ends, and a beam between them | trestle (as a sawhorse's), crossed, plank | none |
| `park` | long slats on two or three supports | cast (iron), strap (bent steel), concrete | ladder, none |

A stool is a `perch`, `joined`, `tube`, `sheet` or `ends`; a bench a `joined`, `ends`, `tube`, `folding` or `park`.

A **design** is a row of `kinds.py`: a build in one style at one place, with the legs, backs, seats, stretchers and materials
that go together there, and their odds. The seed picks a place, a style, a design, and then from its lists. A new look is a new
row.

**Styles** (`core/furniture/styles.py`) are `bistro`, `farmhouse`, `mid_century`, `industrial`, `modern` and `traditional`: what each is made of
and the colours it comes in. **Places** are `indoor` and `outdoor`: outdoors nothing is upholstered, and all is wood, paint,
metal, varnished cane (`rattan`) or woven plastic (`wicker`). Nothing in that module is about chairs, so that every piece of furniture shares it.

**Sets match by `--color-seed`**: a surface's colours depend on the style, the place, the surface and the colour seed alone, so
pieces that share those four match in every surface they both have. Which surface a frame or a top is of comes from the seed.

**The two sidewalk classics** are both `bistro`, `outdoor`: `--legs bentwood` is the cane chair with a round back and a checked
weave, `--legs folding` the slatted metal one. Outdoors no build of chair is more than about a third of
the seeds. One of a stool or a bench may be: half the outdoor stools are a `perch`, and two in five of the benches a `park`. No frame of a sofa or an
armchair is more than a quarter.

**A stool's height is chosen first**, as a bar wants a set of one: `low` (43 to 50 cm), `counter` (60 to 68) or `bar` (72 to 80),
`--height`. The last two have something for the feet, 25 to 32 cm under the seat: a ring, or a stretcher in front. A low one has no
back, as with one it is a small chair.

**A bench seats two to four**, and is 92 to 175 cm long by that. With arms it is longer, 110 to 240, as each person has 46 cm between
them at least; one for four may have a middle arm, with two on either side. The rest of it follows from one person's share of its
width.
Wide seats have bearers under them, and a crossed back has a bay for each person.

**The seat's width leads**: depth, leg thickness and the back's curve are ratios of it, drawn from the ranges of measured
chairs (`REFERENCES.md`). A high back leans less than a low one. A design whose real chairs differ from its build gives ranges
of its own (`Design.sizes`): a rattan chair is deeper than a bentwood, and its armchair 5 cm or more wider than its side chair.

## Sofas, armchairs and pillows

All that is padded is in `upholstered/`, and what is soft about it in `core/furniture/soft.py`. A **look** is a row of
`upholstered/kinds.py`, as a design is of `kinds.py`. A sofa and an armchair have these builds; the last six are the ones outdoors:

| build | What it is | Arms (`--arms`) | Backs (`--back`) |
|-------|------------|------|-------|
| `padded` | a body of base, arms and back covered in cloth or leather, with cushions | track, rolled, sloped, flared, none | loose cushions, tight, tufted, channelled, camel; wing (armchairs) |
| `tub` (armchairs) | one shell that runs round from arm to arm | shell | tight, channelled |
| `wicker` | a box woven of all-weather strands, with loose cushions; the only one outdoors that turns a corner | track, sloped, flared, none | loose |
| `joined`, `tube` | the open frame of a chair or a bench, wide, low and leaning, with loose cushions | open | loose |
| `lounge` | a timber frame on square posts under wide flat arms, its sides open or closed with slats | flat | loose |
| `bars` | flat metal bar bent into a loop, or a bridge with two feet, at either end | open, flat (a board on the loop), none | loose |
| `platform` | boards on beams and short legs, or on planks; one without arms may go on past the cushions as a shelf | flat, none | loose |

- **Seat cushions** (`--seat`): `one`, one for `each`, or `two_over_three`. **It stands on** (`--base`) round, tapered, square or
  rod legs, bun feet, a plinth, or legs behind a skirt; an open frame on its `frame`. `two_over_three` is of a straight sofa for three.
- **Behind the cushions of an open frame** are slats upright or across, a cross, spindles, a weave, or cords strung upright or across
  (`variants.fill`).
- **A sofa seats two to four** (`--persons`), or four or five round a corner. **A corner sofa** (`--corner left|right`, the side as
  seen from the front) is two seats, the corner, and one or two more to the front of it; only `loose` and `tight` backs turn it.
- **A tufted back with rolled arms**, a Chesterfield, is of one height all round, and its arms are tufted too, in two or three staggered
  rows by its height. Any other tufted back has one row, or two where it is higher.
- **Outdoors none is padded**: a frame or a woven box, with cushions of `canvas`. No frame is more than a quarter of the seeds.
- **The seat and back cushions are part of it** and never come off; no two on one sofa are creased alike. Nobody sits on it, so no
  weight shows. Its file has no throw pillow.

**A `pillow` is an asset of its own**: `--shape square|oblong|round|bolster`, `--edge plain|piped|flanged|fringed`, with or without buttons,
`--pose lying|leaning`; one that leans may be chopped in at the top. By its `--style`, `--cover`, `--place` and `--color-seed` it goes with the
sofa that has the same (`style`, `cover` and `place` in its sidecar): of the same cloth, a tone of it, or another colour that suits it, which its own `--seed` picks
(`variants.match`), so that several on one sofa differ. On a leather sofa (`--cover leather`) one of the same cloth is of that leather,
the others are fabrics. For any other seed it is simply a pillow, for a chair or a bed.

**To put a pillow on a sofa**, take a place of its `pillow_at`: make a pillow no larger than `largest` (its cloth, without a hem or
a fringe) with `--pose leaning --lean <lean_degrees>`, turn it about Z by `facing_degrees` and move its origin to `position`, or that of a
`bolster` to `bolster_position`: a roll is low, and a loose cushion is drawn in down there. It is null in a tub too narrow for any. **A pillow's size cannot be asked for**: its seed
picks it among those that are sold; into a tub, whose shell comes round, only a small square one may fit. Make several and take one whose `dimensions.side` in its sidecar is within `largest`.

```sh
blender -b --factory-startup -P tools/generate.py -- seats --kind sofa --seed 8 --out out/seats/sofa_8.glb
blender -b --factory-startup -P tools/generate.py -- seats --kind pillow --seed 1 --color-seed 8 --style mid_century --cover fabric \
    --pose leaning --lean 9.1 --out out/seats/pillow_1.glb
```

## Office chairs

All in `office/`, in steps of its own; what is soft is `core/furniture/soft.py`'s, bent to a line (`office/bent.py`). They are all for indoors. The seed picks a **type** first
(`--type`), then a **look**, a row of `office/kinds.py`:

| type | What it is | Backs (`--back`) | Arms (`--arms`) | Base (`--base`) |
|------|------------|------|------|------|
| `task` | a desk's, some with a headrest (`--headrest yes`) | mesh, padded | post, fixed, loop, none | moulded, cast, tubular |
| `executive` | high, thickly padded, coming forward again for the head | tufted, rolls, ribbed, padded | loop, fixed, post | moulded, cast, wood |
| `conference` | low | ribbed, mesh, rolls, padded, tufted | loop, fixed, none | cast, tubular |
| `drafting` | high, with a ring for the feet | padded, mesh | none, loop, post | moulded, tubular, cast |
| `wooden` | the old swivel chair: a solid seat with the back and arms of a `stick` chair standing in it, on an iron mechanism | slats, spindles, bow, panel | fixed, none | wood, cast |

- **The star has five arms**, on twin-wheel castors or on glides, wide enough that nobody tips it, however the castors point. Each castor points its own way.
- **The column** is a gas spring: a tube, bare or in a plastic sleeve of two or three steps, and a rod in it that goes up and down with the seat. The rod, the tube and the foot ring are of the
  base's paint, or steel. Over an oak star they are painted metal on a `wooden` chair, as its mechanism is, and steel on an `executive` one. Over it is the mechanism, with a knob and one or two levers.
- **A back** has one of five outlines (`variants.shape`), stands out at the small of one's back, and is held by one `bar`, a `yoke` or two `struts` (`variants.support`). A mesh back
  is a frame with one thin closed sheet in it, of a surface of its own (`mesh`): its holes are left to the texture.

```sh
blender -b --factory-startup -P tools/generate.py -- seats --kind office --type task --back mesh --seed 4 --out out/seats/office_4.glb
```

**What turns, and what does not.** `Frame` (the star), `Column`, `Ring` (a drafting chair's foot ring) and `Feet` stand; everything else turns about Z through the origin, which is on the column's axis:
`Swivel` (the arms and what holds the back), `Works` (the mechanism, knob and levers), `Rod` (what carries them, in the column), and those the chair has of `Shell`, `Cushion`, `Back`, `Seat` and `Pad`. The sidecar lists them in
`turns`. **The same ones go up and down**, listed again in `rises`: move them all by as much, within `seat_height_range`; the chair is made in the middle of it. Nothing that moves meets
anything that stands, at any height in it and whichever way the seat is turned.

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- seats --seed 3 \
    --out out/seats/chair_3.glb --preview out/seats/chair_3.png
blender -b --factory-startup -P tools/generate.py -- seats --style bistro --place outdoor \
    --count 12 --out-dir out/seats/sidewalk
```

Options after `seats`, for a chair, a stool or a bench (the others' are above): `--kind`, `--style`, `--place`, `--legs`, `--back`, `--seat`, `--arms yes|no`, `--height low|counter|bar`
(stools), `--color-seed`, plus the
options common to every family. Each of the first ones limits the designs the seed picks from; a combination that no design has
is refused, as is an option or a value that the kind does not take: what is asked for is never replaced. In Python (`makers.spec_of(kind, **options)` finds the class): `SofaSpec`,
`PillowSpec`, `OfficeSpec`, and `SeatSpec(kind, seed, color_seed=None, style=None, place=None, legs=None, back=None, seat=None, arms=None,
height=None)`.

## Output

Metres, Z up, the seat's middle over the origin, standing on z = 0, facing -Y. A folding chair is open, a stacking one alone.

Objects, those that the seat has: `Frame`, `Seat`, `Back`, `Pad`, `Feet` and `Swivel`, of what is padded `Body`, `Cushion` and `Pillow`, and of an office chair `Column`, `Ring`, `Rod`, `Works` and `Shell`, with the materials `Seat_<role>_<surface>`
(`Seat_frame_wood`, `Seat_seat_wicker`). Each is a set of closed meshes, one per part, sunk in each other at the joints. Colours
are in `COLOR_0`; a checked weave has two, and a cushion with a cord or buttons of another colour. UVs are in metres, V along the grain, the tube or the strand. Every object
carries `seat_gen`, `seat_gen_kind`, `seat_gen_style` and `seat_gen_seed` custom properties.

The sidecar (`plan_to_dict` in `plan.py`): the spec, `style`, `place`, the `variants` the seed chose (`weave`, `stretchers`, `top`
and `pad` are `none` on a seat without one; `height` is a stool's; `stretchers` are named in `kinds.py`), `dimensions` (over all; the
seat's height, width and depth; `arm_height` over the floor, null without arms; `leg_thickness`;
`footrest_height`, of its top over the floor, null on a seat low enough for the feet to reach that), `back_angle_degrees` (null without a back),
`persons` and `sit_at` (for each, from -X to +X, the x, y, z of the middle of their share of the seat between its arms; a hollow of up to 9 mm
in a seat is not taken off the z, a saddle's is), `swivels`, `folds`,
`stacks` with its `stack_step` (how far one is moved from the one below it: x, y, z, to within a millimetre of where they
touch), `weight_kg` (wood solid, metal as 1.2 mm tube and 1 mm sheet, but for a park bench's cast and
strap supports, which are solid) and `materials` (surface and colour per role).

**A sofa's and an armchair's** says `sit_at` as well, and `sit_facing_degrees`, the turn about Z of each person from facing -Y: 90
or -90 on the return of a corner sofa, 45 or -45 in its corner, where one looks out along the diagonal. Its origin is under the middle of its long run, and
its `seat_width` is that run's, from the arm to the back of the return. `cover` is what it is covered in. Their `variants` are named in
`upholstered/structure.py`; `pillow_at` is above. **A pillow's** has its `pose`, its `lean_degrees`, and its `dimensions` over all with
the `side`s and the `thickness` of its cloth. The origin of one that leans is where the plane it leans on meets what it stands on; one that lies
has it under its middle.

**An office chair's** has `seat_height_range` (the seat's top at its lowest and its highest; `seat_height` is in the middle), `turns` and `rises` (above), `rolls` (whether it is on castors), and in its
`dimensions` `base_width`, across the circle its feet stand on, `seat_depth` from the front of the seat to the small of the back, in the middle of both, and `footrest_height` of a drafting one. `sit_at` is the middle of the seat on the drawn surface. Its `variants` are named in `office/structure.py`.

**A stool that `swivels`** turns about Z through its origin: `Seat`, `Pad`, `Back` and `Swivel` (the metal posts of its
back, and the plate under a slatted seat; a stool with neither has no such object) turn, `Frame` and `Feet` stand.

## Weight

Of the chairs, over seeds 0 to 47: 2,700 triangles for the smallest, 5,450 for the median, 41,500 for the largest. The GLB of the median is
185 KB (96 KB to 1.5 MB). A chair without a weave takes 2,700 to 7,500, one with a weave 12,000 to 42,000, as each strand
is modelled. The heaviest of 400 chairs woven in both takes 47,000. The kind's suggestion is 9,000 and its ceiling 150,000.

| over seeds 0 to 47 | smallest | median | largest | GLB, median | suggestion | ceiling |
|---|---|---|---|---|---|---|
| `stool` | 1,100 | 3,100 | 23,400, woven | 108 KB | 6,000 | 100,000 |
| `bench` | 1,600 | 3,300 | 6,650 | 117 KB | 8,000 | 100,000 |
| `sofa` | 11,200 | 18,800 | 45,800, woven, round a corner | 590 KB | 22,000 | 150,000 |
| `armchair` | 3,800 | 10,900 | 25,800, woven | 350 KB | 12,000 | 100,000 |
| `pillow` | 1,500 | 3,100 | 8,100, fringed | 97 KB | 5,000 | 40,000 |
| `office` | 9,300 | 17,000 | 25,800 | 590 KB | 18,000 | 90,000 |

The heaviest of 5,000 sofas, a woven one round a corner, takes 66,600.

**Forty chairs outside a restaurant** are one file placed forty times: about 200,000 triangles for a folding or slatted one, 1.6
million for a woven one: ask for `--lod 0 1 2`.

## Levels of detail

`--lod 0 1 2` makes three (the repository's README, *Levels of detail*), by the rules of `core/furniture/coarser.py`: what stays stands where it did, but for the edge of a piped cushion.

- **Bars and boards** lose their broken edges and shade hard there; what is round has fewer sides and stays smooth, but for a wire whose six sides shade hard at level 0, which
  becomes a prism of three; rings and points go where they make no difference, to the light either.
- **Cushions** keep their plumpness, with fewer lines across them. Piping and buttons go once they stand out by less than the slack, and a tufted panel keeps only its pleats and
  the middles between them, so it is nearly flat at level 2. An edge that is cut flat under piping is cut less deep, so that the piping stays half sunk in it. A fringe's tufts are straight, then in pairs, each as wide as the two it stands for.
- **A close weave is a sheet**, a checked one in squares of its two colours, from level 1 on; an open one's strands run straight, then it is a sheet as well. A wicker box has rounded
  strands, then none. The check of light passes these objects over (`relit` in `core/furniture/solids.py`), as every strand tilts at level 0; `tests/pure_furniture_levels.py` holds which
  way they face.

| median triangles, seeds 0 to 40 | level 0 | level 1 | level 2 | heaviest, by level |
|---|---|---|---|---|
| chair | 5 492 | 2 828 | 1 078 | 41 548, 6 564, 5 568 |
| stool | 3 260 | 2 004 | 954 | 23 368, 15 104, 6 504 |
| bench | 3 188 | 800 | 324 | 6 648, 2 612, 1 156 |
| sofa | 18 580 | 6 102 | 1 678 | 45 768, 10 666, 5 886 |
| armchair | 11 684 | 6 666 | 2 696 | 25 756, 14 972, 6 018 |
| pillow | 3 068 | 2 232 | 1 596 | 8 148, 5 256, 3 236 |
| office | 16 832 | 9 910 | 4 986 | 25 840, 12 518, 6 754 |

A pillow gives least, as it is small and all folds.

## The rules

`rules.py`, held on every plan by the sweep and by the command line. The rules any piece of furniture keeps are functions of
`core/furniture/rules.py`; what is a seat's own is the person it is tried with and the measured spans:

- **Joints.** A part names what holds it (`Joint` in `core/furniture/parts.py`): an end sunk whole in another part, or resting on it. The rule
  looks for the contact, and for how far it goes in. A part that no chain of joints ties to the ground floats.
- **Crossings.** No two parts without a joint go into each other by more than 0.8 mm.
- **Folds.** No board or pad is laid over itself: its rounded edge goes in by less than its corners are round, and all of its
  top looks up.
- **Standing.** Every foot is on z = 0, and the weight falls 3 cm inside the feet: the empty chair's, and 2 cm inside with a person
  of 80 kg upright, leaning back, forward or to either side. A stool is leaned on at each edge instead, and a bench at its front, its
  rear and by one person at either end (`loads` in `kinds.py`).
- **Room.** Where several sit side by side with arms, no one's middle is nearer than 23 cm to an arm, and as many sit in each stretch.
- **Twists**, and the measured spans of `measured.py` (`spans`): the kind's, narrower for a rattan chair, and by a stool's height; a
  high stool without a footrest is refused by them.

**A sofa and an armchair** are held to the same (`upholstered/rules.py`), by these measures: a soft part may press 4.5 cm into what it lies on,
leans on or stands beside, and one part of a body 11 cm into another that it is sewn to; everyone on it may sit upright, on the edge, or
leaning back; each place is on a cushion; there is room for the shins of each, 55 cm ahead of the middle of their place; and for a pillow of 36 cm at every place that asks for one. A pillow touches the
floor, goes no more than 12 mm into the plane it leans on, and is no size that none is sold in.

**An office chair** (`office/rules.py`): each castor or glide is on the floor; the seat goes as low and as high as it is said to, turned any way, with its rod in the column
(2 cm of it at the highest) and all else that moves 2 mm clear of what stands; the column's foot is 1.5 cm off the floor; the line between any two feet is 19.5 cm from the axis at least;
and nobody tips it, at the top of its travel, upright, leaning back, or leaning out on its front or either side as a stool is tried, with every castor pointing inward. Its sizes are those of its type.

They read the parts, not the meshes (but for what an office chair's seat meets on its way): `Bar.depth` and `Slab.depth` say how far inside a part a point is.
`tests/pure_seats.py`, `tests/pure_seats_stools.py`, `tests/pure_seats_sofas.py` and `tests/pure_seats_office.py` hold the meshes to the parts,
`tests/pure_seats_options.py` every pair of options to what comes out, `tests/pure_furniture.py` the shared
rules to a plain piece, and `tests/pure_seats_levels.py` every level to the check of any family and to what may show through at any mix of levels.

**Stacking is tried, not declared** (`core/furniture/stacking.py`): a second chair is let down over the first until a part of it would cross one,
and lifted off again. Four-legged tube chairs stack where their legs stand far enough outside their seat, most without arms, and
sheet-metal stools as a rule. A build says whether it is tried (`Build.stacks`).

## Files

What knows nothing of a chair is in `core/furniture/`: the parts and their joints, their meshes, legs, rails, stretchers, boards
and slats, what is turned, stars, crossed bars and sawhorses (`supports.py`), lines, styles and colours, weight, stacking, and the rules any piece keeps. Its `__init__.py` says how they go together.
Here:

- `REFERENCES.md` the seats measured, and the sources
- `kinds.py` builds, designs and odds, as data; `spec.py` `SeatSpec`, validated on construction
- `structure.py` the choices a seed makes, and the leading sizes
- `recipes/` a module per build, and `stance.py`, how far out a small seat's feet have to stand; `base.py` the seats that are not a plain board (cut round the posts, woven, of cord); `back.py`
  the back's surface and what fills it; `arms.py`
- `makers.py` every kind's spec, plan, sidecar and rules, by its name: where a kind that is put together differently is added
- `upholstered/` sofas and armchairs: `kinds.py`, `spec.py`, `structure.py`, `recipes.py` (`padded`, `wicker`, `tub`), `frames.py` (the cushions on an
  open frame) and `garden.py` (the frames that no chair has), `plan.py`,
  `rules.py`; and all of the pillow in `pillow.py`
- `office/` office chairs: `kinds.py`, `spec.py`, `structure.py`, `bent.py` (padding that follows a line, and the `Spine` a back lies on), `base.py` (what stands), `backs.py`, `arms.py`,
  `recipes.py` (all of it put together, and the wooden one), `plan.py`, `rules.py`
- `piece.py` what every plan holds: parts, meshes, weight, colours
- `plan.py` all of it in order, the measures, the colours and the sidecar
- `measured.py`, `rules.py` what a plan is held to
- `build.py` the Blender objects and materials; the only module that needs Blender
