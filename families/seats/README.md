# Seats

Chairs put together from parts, as real ones are: legs, rails, slats, spindles, bent tubes, woven sheets. This is the `seats`
family of Nolan (see the top-level `README.md`); it follows the same rules as the others
(`families/buildings/ARCHITECTURE.md`): simple, proven techniques, look at the renders. Commands below run from the
repository root.

## Kinds, builds and designs

A **kind** is what a game asks for: `chair` is the one there is. A **build** is how it holds together, with a recipe each in
`recipes/`:

| build | What holds it | Legs | Backs |
|-------|---------------|------|-------|
| `stick` | a solid seat: legs sunk in it from below, the back from above | turned, round, a pedestal, a star | bow, spindles, slats, panel, open |
| `joined` | four legs and the rails between them, the rear legs running up as the back's posts | square, tapered, round, turned | ladder, slats, spindles, cross, splat, panel, open |
| `bentwood` | a rod of steamed wood, or of cane, bent into rear legs and hoop, and a ring for the seat | bentwood | hoop, woven, slats, open |
| `tube` | bent metal tube | four_tube, sled, cantilever | woven, panel, ladder, slats, open |
| `folding` | crossed side frames; metal ones may be one tube bent over the top | folding | ladder, slats, panel, woven |

A **design** is a row of `kinds.py`: a build in one style at one place, with the legs, backs, seats, stretchers and materials
that go together there, and their odds. The seed picks a place, a style, a design, and then from its lists. A new look is a new
row.

**Styles** (`core/furniture/styles.py`) are `bistro`, `farmhouse`, `mid_century`, `industrial`, `modern` and `traditional`: what each is made of
and the colours it comes in. **Places** are `indoor` and `outdoor`: outdoors nothing is upholstered, and all is wood, paint,
metal, varnished cane (`rattan`) or woven plastic (`wicker`). Nothing in that module is about chairs, so that every piece of furniture shares it.

**Sets match by `--color-seed`**: a surface's colours depend on the style, the place, the surface and the colour seed alone, so
pieces that share those four match in every surface they both have. Which surface a frame or a top is of comes from the seed.

**The two sidewalk classics** are both `bistro`, `outdoor`: `--legs bentwood` is the cane chair with a round back and a checked
weave, `--legs folding` the slatted metal one. Outdoors no build is more than about a third of the seeds.

**The seat's width leads**: depth, leg thickness and the back's curve are ratios of it, drawn from the ranges of measured
chairs (`REFERENCES.md`). A high back leans less than a low one. A design whose real chairs differ from its build gives ranges
of its own (`Design.sizes`): a rattan chair is deeper than a bentwood, and its armchair 5 cm or more wider than its side chair.

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- seats --seed 3 \
    --out out/seats/chair_3.glb --preview out/seats/chair_3.png
blender -b --factory-startup -P tools/generate.py -- seats --style bistro --place outdoor \
    --count 12 --out-dir out/seats/sidewalk
```

Options after `seats`: `--kind`, `--style`, `--place`, `--legs`, `--back`, `--seat`, `--arms yes|no`, `--color-seed`, plus the
options common to every family. Each of the first ones limits the designs the seed picks from; a combination that no design has
is refused. In Python: `SeatSpec(kind, seed, color_seed=None, style=None, place=None, legs=None, back=None, seat=None, arms=None)`.

## Output

Metres, Z up, the seat's middle over the origin, standing on z = 0, facing -Y. A folding chair is open, a stacking one alone.

Objects, those that the chair has: `Frame`, `Seat`, `Back`, `Pad` and `Feet`, with the materials `Seat_<role>_<surface>`
(`Seat_frame_wood`, `Seat_seat_wicker`). Each is a set of closed meshes, one per part, sunk in each other at the joints. Colours
are in `COLOR_0`; a checked weave has two. UVs are in metres, V along the grain, the tube or the strand. Every object
carries `seat_gen`, `seat_gen_kind`, `seat_gen_style` and `seat_gen_seed` custom properties.

The sidecar (`plan_to_dict` in `plan.py`): the spec, `style`, `place`, the `variants` the seed chose (`weave`, `stretchers`, `top`
and `pad` are `none` on a chair without one; a folding chair's stretchers are `rear` or `pair`), `dimensions` (over all; the
seat's height, width and depth; `arm_height` over the floor, null without arms; `leg_thickness`), `back_angle_degrees`, `folds`,
`stacks` with its `stack_step` (how far one is moved from the one below it: x, y, z, to within a millimetre of where they
touch), `weight_kg` (wood solid, metal as 1.2 mm tube and 1 mm sheet) and `materials` (surface and colour per role).

## Weight

Over seeds 0 to 47: 2,700 triangles for the smallest, 5,450 for the median, 41,500 for the largest. The GLB of the median is
185 KB (96 KB to 1.5 MB). A chair without a weave takes 2,700 to 7,500, one with a weave 12,000 to 42,000, as each strand
is modelled. The heaviest of 400 chairs woven in both takes 47,000. The kind's suggestion is 9,000 and its ceiling 150,000.

**Forty chairs outside a restaurant** are one file placed forty times: about 200,000 triangles for a folding or slatted one, 1.6
million for a woven one. A woven chair wants a coarser level for all but the nearest few; its strands do not thin out with `Detail` yet.

## The rules

`rules.py`, held on every plan by the sweep and by the command line. The rules any piece of furniture keeps are functions of
`core/furniture/rules.py`; what is a seat's own is the person it is tried with and the measured spans:

- **Joints.** A part names what holds it (`Joint` in `core/furniture/parts.py`): an end sunk whole in another part, or resting on it. The rule
  looks for the contact, and for how far it goes in. A part that no chain of joints ties to the ground floats.
- **Crossings.** No two parts without a joint go into each other by more than 0.8 mm.
- **Folds.** No board or pad is laid over itself: its rounded edge goes in by less than its corners are round, and all of its
  top looks up.
- **Standing.** Every foot is on z = 0, and the weight falls 3 cm inside the feet: the empty chair's, and 2 cm inside with a person
  of 80 kg upright, leaning back, forward or to either side.
- **Twists**, and the measured spans of `measured.py` (`spans`): the kind's, narrower for a rattan chair.

They read the parts, not the meshes: `Bar.depth` and `Slab.depth` say how far inside a part a point is.
`tests/pure_seats.py` holds the meshes to the parts, `tests/pure_furniture.py` the shared rules to a plain piece.

**Stacking is tried, not declared** (`core/furniture/stacking.py`): a second chair is let down over the first until a part of it would cross one,
and lifted off again. Four-legged tube chairs stack where their legs stand far enough outside their seat, most without arms. No
other build is tried.

## Files

What knows nothing of a chair is in `core/furniture/`: the parts and their joints, their meshes, legs, rails, stretchers, boards
and slats, lines, styles and colours, weight, stacking, and the rules any piece keeps. Its `__init__.py` says how they go together.
Here:

- `REFERENCES.md` the chairs measured, and the sources
- `kinds.py` builds, designs and odds, as data; `spec.py` `SeatSpec`, validated on construction
- `structure.py` the choices a seed makes, and the leading sizes
- `recipes/` a module per build; `base.py` the seats that are not a plain board (cut round the posts, woven, of cord); `back.py`
  the back's surface and what fills it; `arms.py`
- `plan.py` all of it in order, the measures, the colours and the sidecar
- `measured.py`, `rules.py` what a plan is held to
- `build.py` the Blender objects and materials; the only module that needs Blender
