# Cabinets

What stands against a wall and holds things, or hangs on it: a case with doors, drawers and open shelves, put together from boards as real ones are. This is
the `cabinets` family of Nolan (see the top-level `README.md`); it follows the same rules as the others
(`families/buildings/ARCHITECTURE.md`): simple, proven techniques, look at the renders. Commands below run from the
repository root.

## Kinds, forms and layouts

A **kind** is what a game asks for. Each comes in **forms**, shapes with sizes of their own:

| kind | forms |
|------|-------|
| `bedside` | `chest`, `table` (a box on tall legs with a shelf low between them), `perched` (a box on thin legs) |
| `bookcase` | `tall`, `low`, `cubes` (square cells), `hutch` (a shallower case on a deeper one), `frame` (posts and shelves, some with drawers low down), `ladder` (the same, less deep as it rises), `stairs` (columns of cubes of different heights) |
| `dresser` | `low`, `chest`, `tall`, `narrow`, `bow` (its front curved) |
| `filing` | `vertical` (2 to 5 drawers), `lateral` (wide and shallow; some with a shelf or doors over them), `mobile` (low, on castors, under any desk of `families/tables`) |
| `kitchen` | `both`, `base`, `wall`: which part of it is made (*Kitchens*) |
| `sideboard` | `low`, `buffet`, `long` (under a television), `highboard`, `hutch` (a glazed or open case on a closed one) |
| `wardrobe` | `hinged`, `sliding`, `armoire` (always with a cornice) |

A form has **layouts**, how its case is divided, written as text (`layout.py`): `0.7: drawer | drawer / drawer / drawer` is a low row of two
drawers over two rows of one. A cell is a `drawer`, a `door`, a `pair` of doors, `glazed`, sliding doors (`slide2`, `slide3`), `open`, or
`books`, as many open shelves as fit. `//` stands between the upper and the lower case of a hutch.

**Every case is one function** (`recipes/case.py`): sides, bottom, top, a back let in between them, whole boards beside open cells and a front in
every closed one. Open frames, stairs and kitchens have recipes of their own; a kitchen's
cases are this one, side by side. A new form or layout is a row of `kinds.py`.

## What the seed picks

A style, a form, a layout, and then from the style's **look** (`LOOKS`) what goes with those (`options`):

| choice | |
|---|---|
| `front` | `flat`, `framed`, `raised` (a framed panel whose middle stands out), `boarded` (grooves), `reeded`, `slatted`, `louvred`, `cane`, `glass`; `none` on an open piece. Low drawers beside framed doors are flat, and so are drawers beside boarded, louvred, cane and glass ones |
| `fit` | `inset` (let in between the boards), `framed` (let into a face frame), `overlay` (laid over the case's edges) |
| `base` | `floor`, `plinth`, `skirting`, `bracket`, legs (`square`, `tapered`, `splayed`, `turned`, `bun`), of metal (`metal`, `hairpin`, `sled`), `castors`; `posts` for an open frame; of a kitchen `kick`, or `wall` where it hangs |
| `top` | `flush`, `over` (it overhangs), `moulded` (with a small moulding under it), `gallery` (boards standing along its back), `cornice` |
| `handle` | `knob`, `bar`, `cup`, `bail` (a bent rod on two studs), `ring`, `cutout`, `channel` (a gap over the front), `recess` (in a sliding door), `none`. Doors beside drawers with cups or bails have knobs |
| `body` | `wood`, `paint`, `metal`, `enamel` (an office's steel: grey, putty, black, white, charcoal or olive) |

**Sets match by `--color-seed`**, as in `families/seats` and `families/tables`: pieces of one `--style` and `--color-seed` have one colour in every
surface that both have. All of it is indoor.

**A filing cabinet** has a holder with a card on its drawers for files, where there is room for one, and one lock. Its looks are `FILING_LOOKS`: steel in the
three newer styles, some with fronts and a top of wood, and wood in the older ones.

## Kitchens

A **run** along one wall, one asset (`runs.py`, in the sizes of the United States): base units on a kick under a worktop, wall units over it, a sink, and room
left for what is not built here, a cooker, a dishwasher, a fridge and a hood. There is no corner run.

- **Its origin is on the floor against the wall**: y = 0 is the wall, x = 0 the middle of the run. **`--part base` and `--part wall` of one seed and the same
  options are the two halves of `--part both`**, part for part: put them at one place. `--part` is another name of `--form`.
- **An option that would show nowhere in a half is refused there**, and the halves match without it: `--worktop` is for `both` and `base`, `--tone` for `both` and
  `wall`. `--top` is for all three: the base part has it on a tall unit, and its panels beside a fridge go up to it. It is refused there only with `--tall none` and
  `--gaps` without a fridge; as it also narrows the styles that a seed picks from, name the `--style` for that half to match. Without a `--part`, a seed picks
  among those in which what is asked for shows, but for `--top`: where the wall units it picks are open shelves, theirs may not.
- `--length` from 0.6 to 4.8 m, the units as wide as it needs; by itself a seed takes 1.5 to 4.5. A worktop that ends free goes up to 2 cm past it, a cornice 4.
- `--gaps cooker dishwasher fridge`, any of them or none (`--gaps` alone). `--tall none|left|right`. What does not go into the length is refused.
  A sink unit is 92 cm wide at most, and what is left beside it is a unit.
- `--worktop wood|stone|laminate|steel`, one piece over the units and the dishwasher. **The cooker is a range**, as in most American kitchens: it stands between two
  pieces of worktop. Of one in four the worktop goes on over the gap (`variants.cooker` is `under`), for an oven below and a hob on it.
- **One look for the whole run** (`KITCHEN_LOOKS`). `--tone two` gives the wall units a colour of their own, another of the paint or wood that the fronts below have, or wood over
  paint and the other way round (`upper_of`); by itself one in three has it.
- The seed picks besides: the units (doors, drawers, open shelves), the sink (`undermount`, `drop_in`, `apron`) with one or two bowls, the tap (`arc`, `square`, `bridge`), what
  ends the run (`ends`: `plain`, `panel`, `waterfall`), the `upstand` (`none`, `low`, `full`), and over it `uppers` (`cupboards`, `mixed` with glass and open ones, `shelves`), a
  window's place over the sink, a unit over the hood or none.
- `variants.top` is what the wall units and a tall one end in, `top_of` what the worktop is of, `layout` the row on the floor `//` the one on the wall.

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- cabinets --kind sideboard --seed 3 \
    --out out/cabinets/sideboard_3.glb --preview out/cabinets/sideboard_3.png
blender -b --factory-startup -P tools/generate.py -- cabinets --kind bookcase --form ladder --style industrial \
    --count 12 --out-dir out/cabinets/ladders
blender -b --factory-startup -P tools/generate.py -- cabinets --kind kitchen --length 3.6 --gaps cooker dishwasher fridge --style farmhouse \
    --out out/cabinets/kitchen.glb
```

Options after `cabinets`: `--kind`, `--style`, `--form`, `--base`, `--top`, `--front`, `--fit`, `--handle`, `--body`, `--color-seed`, of a
kitchen alone `--length`, `--gaps`, `--tall`, `--tone` and `--worktop`, plus the options common to every family. The seed picks among the pieces that have all that is asked for; what no piece has together is refused. In Python:
`CabinetSpec(kind, seed, color_seed=None, style=None, form=None, base=None, top=None, front=None, fit=None, handle=None, body=None, length=None,
gaps=None, tall=None, tone=None, worktop=None)`; `gaps=()` leaves none.

## Output

Metres, Z up, the middle of the case over the origin, standing on z = 0, its front to -Y; of a kitchen, the wall is at y = 0 (*Kitchens*). Doors and drawers are closed.

Objects, those that the cabinet has: `Frame` (what it stands on), `Body`, `Front`, `Panel` (cane or glass), `Top`, `Handle` and `Inside`, `Upper` (the wall units
of two tones), `Sink`, `Tap`, `Label` and `Feet` (the wheels of castors), with the
materials `Cabinet_<role>_<surface>` (`Cabinet_front_wood`). Each is a set of closed meshes, one per part. Colours are in `COLOR_0`. UVs are in metres,
V along the grain. Glass is opaque. **Cane is flat**: its weave is for a texture. Every object carries `cabinet_gen`, `cabinet_gen_kind`,
`cabinet_gen_style` and `cabinet_gen_seed` custom properties.

**`Inside` is a dark board right behind each front**, which the gap of 2 to 4 mm round it shows as a dark line. What would be behind it is not
modelled, only weighed. Keep it dark and without a texture.

The sidecar (`plan_to_dict` in `plan.py`), x to the right as seen from the front:

- the spec, `style`, the `variants` the seed chose, `weight_kg` (empty), `materials`; `dimensions` over all.
- `hangs`: true for the wall units of a kitchen made alone, false for all else. `fixed_to_wall`: true for a kitchen, and for one that would tip (*The rules*); the engine need do nothing, but should put its back to a wall.
- `fronts`, one per door and drawer: `kind` (`door`, `drawer`, `sliding door`), `front` (how it is made), its rectangle `x` and `z`, `y` of its face,
  `hinge` (`left` or `right` as seen from the front, or null), and `pulls`, where a hand takes it. **`y` is the foremost of a front at the middle of its
  width**: the frame of a framed one, whose panel lies deeper; a bowed one falls back from there, or slopes, to its sides.
  A pull lies on the handle, in the hole of a `cutout`, at the front's upper edge under the gap of a `channel`, and on the face of a front with none of them. The front before a
  sink, which does not open, is not told.
- `shelves`, the surfaces on which things can be put: every open cell, the counter of a hutch (`counter`), the steps of a stair (`on 1`, by its first
  column), the shelf low between the legs of a bedside table (`low shelf`). Each has `x`, `y` and `z`, `width`, `depth` and `clear_height` up to what is over
  any of it, a low shelf's up to the front rail before it (null for the open air). Of a kitchen also the worktop beside and before the sink (`worktop ...`), and the tops of its wall units.
- `top`: the same for the highest surface, a cornice's lid or all the highest columns of a stair, in the open air.

- of a kitchen:
  - `length`, along the wall, as asked for.
  - `gaps`: `what` (`cooker`, `dishwasher`, `fridge`, `hood`), and the clear room there, `x`, `y` and `z` from and to, `width`, `depth`, `height`; null where nothing is over it.
    Over a cooker the hood and the unit behind it are less deep than the gap. A fridge's stands between two panels.
  - `sink`, or null: `bowls`, the floor of each as a rectangle and its `z`, `rim`, `tap`, where that stands, and `outlet`, where water would come out.

A surface is in one of the two, once. Its rectangle lies wholly on it: what a bowed top has before its corners, and what a gallery stands on, is outside. Over a
post, a shelf of two bays has a strip that is in neither. `tests/cabinets_told.py` holds all of this against the meshes.

## Weight

Seeds 0 to 47, on a cloud machine:

| kind | triangles, median (largest) | GLB, median (largest) | seconds to plan and build | suggestion | ceiling |
|------|------|------|------|------|------|
| `bedside` | 1,600 (4,144) | 85 KB (199) | 0.2 (0.4) | 3,000 | 40,000 |
| `bookcase` | 1,040 (5,540) | 56 KB (243) | 0.2 (0.5) | 3,000 | 50,000 |
| `dresser` | 3,800 (13,376) | 172 KB (546) | 0.3 (0.7) | 5,000 | 60,000 |
| `filing` | 2,810 (6,584) | 130 KB (293) | 0.1 (0.2) | 3,000 | 50,000 |
| `kitchen` | 5,990 (36,088) | 268 KB (1,445) | 0.2 (1.3) | 8,000 | 250,000 |
| `sideboard` | 2,860 (7,028) | 137 KB (319) | 0.2 (0.4) | 5,000 | 60,000 |
| `wardrobe` | 2,810 (8,852) | 142 KB (475) | 0.3 (0.6) | 5,000 | 60,000 |

The heaviest are kitchens with reeded fronts, 41,676 the most of 3,500 seeds, and dressers with them, 18,448 of 5,000.

## Levels of detail

`--lod 0 1 2` makes three, by the shared parts of `core/furniture` alone (`families/seats/README.md`, *Levels of detail*). Most of a cabinet is boards: a board is a box from level 1 on, 12
triangles, and takes no fewer after that, so a cabinet of many comes to about a third at level 2 and not to a tenth. Handles and turned legs have fewer sides and rings, reeds lose their round and
then go, and louvres, slats and the bars of a pane stay. `tests/pure_cabinets_levels.py` sweeps them; each small sort of part, as the knobs, is held to its light by itself.

| median triangles, seeds 0 to 40 | level 0 | level 1 | level 2 | heaviest, by level |
|---|---|---|---|---|
| bedside | 1 568 | 1 128 | 572 | 4 144, 2 660, 1 608 |
| bookcase | 1 220 | 488 | 368 | 5 568, 2 776, 1 632 |
| dresser | 3 772 | 1 548 | 1 164 | 13 376, 4 148, 3 340 |
| filing | 2 808 | 1 432 | 988 | 6 584, 2 680, 2 244 |
| kitchen | 6 116 | 2 548 | 2 148 | 25 920, 6 232, 5 176 |
| sideboard | 2 944 | 1 036 | 832 | 7 028, 3 172, 2 348 |
| wardrobe | 2 856 | 1 296 | 1 028 | 8 852, 3 340, 3 340 |

## The rules

`rules.py`, held on every plan by the sweep and by the command line. Joints, crossings, folds, twists and the ground are those of
`core/furniture/rules.py`. A cabinet's own:

- **Fronts** lie inside the case, over no other, with 2 to 4 mm round each (20 over one that is opened by its `channel`), and are of a size that such a door
  or drawer has.
- **A kitchen** has nothing behind y = 0; the wall holds its wall units and nothing else, the floor the rest, and each case stands on
  its own kick. It is not tried for tipping, as it is screwed on. No sink unit is wider than a real one.
- **Shelves**: an open cell is at least 18 cm wide and 9 high, and no shelf goes further free than 42 times its thickness, or it would sag.
- **The back** of a case is there, at its rear, behind every cell.
- **Standing**: closed and empty, its weight falls 2 cm inside its feet. From 68.6 cm of height, it is also tried as the standard for clothing storage tries one
  (`standing.py`): every door open and every drawer out by two thirds and full, and a pull of 44 N at its head. One that tips is not refused: it is
  `fixed_to_wall`, as real ones are. The drawers of a filing cabinet lock each other, so of those one at a time is out, full of paper.
- **Measured spans** (`measured.py`).

## Files

- `REFERENCES.md` the cabinets measured, and the sources
- `kinds.py` forms, layouts, looks and odds, as data; `layout.py` the text of a layout and the rectangles it comes to
- `spec.py` `CabinetSpec`, validated on construction; `structure.py` the choices a seed makes, and the leading sizes
- `runs.py` how a kitchen is divided, the gaps and their sizes; `fittings.py` labels and locks; `finishes.py` surfaces and colours that only cabinets have
- `recipes/` cases, open frames, stairs, kitchens; `bases.py`, `tops.py` what they are made with, beside `boards.py`, `fronts.py` and `handles.py` of `core/furniture/`
- `standing.py` what is weighed and not built, and what tips a piece
- `plan.py` all of it in order, the colours and the sidecar
- `measured.py`, `rules.py` what a plan is held to
- `build.py` the Blender objects and materials; the only module that needs Blender
