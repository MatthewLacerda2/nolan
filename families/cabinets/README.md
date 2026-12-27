# Cabinets

What stands against a wall and holds things: a case with doors, drawers and open shelves, put together from boards as real ones are. This is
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
| `sideboard` | `low`, `buffet`, `long` (under a television), `highboard`, `hutch` (a glazed or open case on a closed one) |
| `wardrobe` | `hinged`, `sliding`, `armoire` (always with a cornice) |

A form has **layouts**, how its case is divided, written as text (`layout.py`): `0.7: drawer | drawer / drawer / drawer` is a low row of two
drawers over two rows of one. A cell is a `drawer`, a `door`, a `pair` of doors, `glazed`, sliding doors (`slide2`, `slide3`), `open`, or
`books`, as many open shelves as fit. `//` stands between the upper and the lower case of a hutch.

**Every case is one function** (`recipes/case.py`): sides, bottom, top, a back let in between them, whole boards beside open cells and a front in
every closed one. Open frames and stairs have recipes of their own. A new form or layout is a row of `kinds.py`.

## What the seed picks

A style, a form, a layout, and then from the style's **look** (`LOOKS`) what goes with those (`options`):

| choice | |
|---|---|
| `front` | `flat`, `framed`, `raised` (a framed panel whose middle stands out), `boarded` (grooves), `reeded`, `slatted`, `louvred`, `cane`, `glass`; `none` on an open piece. Low drawers beside framed doors are flat, and so are drawers beside boarded, louvred, cane and glass ones |
| `fit` | `inset` (let in between the boards), `framed` (let into a face frame), `overlay` (laid over the case's edges) |
| `base` | `floor`, `plinth`, `skirting`, `bracket`, legs (`square`, `tapered`, `splayed`, `turned`, `bun`), of metal (`metal`, `hairpin`, `sled`); `posts` for an open frame |
| `top` | `flush`, `over` (it overhangs), `moulded` (with a small moulding under it), `gallery` (boards standing along its back), `cornice` |
| `handle` | `knob`, `bar`, `cup`, `bail` (a bent rod on two studs), `ring`, `cutout`, `channel` (a gap over the front), `recess` (in a sliding door), `none`. Doors beside drawers with cups or bails have knobs |
| `body` | `wood`, `paint`, `metal` |

**Sets match by `--color-seed`**, as in `families/seats` and `families/tables`: pieces of one `--style` and `--color-seed` have one colour in every
surface that both have. All of it is indoor.

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- cabinets --kind sideboard --seed 3 \
    --out out/cabinets/sideboard_3.glb --preview out/cabinets/sideboard_3.png
blender -b --factory-startup -P tools/generate.py -- cabinets --kind bookcase --form ladder --style industrial \
    --count 12 --out-dir out/cabinets/ladders
```

Options after `cabinets`: `--kind`, `--style`, `--form`, `--base`, `--top`, `--front`, `--fit`, `--handle`, `--body`, `--color-seed`, plus the options
common to every family. The seed picks among the pieces that have all that is asked for; what no piece has together is refused. In Python:
`CabinetSpec(kind, seed, color_seed=None, style=None, form=None, base=None, top=None, front=None, fit=None, handle=None, body=None)`.

## Output

Metres, Z up, the middle of the case over the origin, standing on z = 0, its front to -Y. Doors and drawers are closed.

Objects, those that the cabinet has: `Frame` (what it stands on), `Body`, `Front`, `Panel` (cane or glass), `Top`, `Handle` and `Inside`, with the
materials `Cabinet_<role>_<surface>` (`Cabinet_front_wood`). Each is a set of closed meshes, one per part. Colours are in `COLOR_0`. UVs are in metres,
V along the grain. Glass is opaque. **Cane is flat**: its weave is for a texture. Every object carries `cabinet_gen`, `cabinet_gen_kind`,
`cabinet_gen_style` and `cabinet_gen_seed` custom properties.

**`Inside` is a dark board right behind each front**, which the gap of 2 to 4 mm round it shows as a dark line. What would be behind it is not
modelled, only weighed. Keep it dark and without a texture.

The sidecar (`plan_to_dict` in `plan.py`), x to the right as seen from the front:

- the spec, `style`, the `variants` the seed chose, `weight_kg` (empty), `materials`; `dimensions` over all.
- `hangs`: false, as every piece stands. `fixed_to_wall`: true for one that would tip (*The rules*); the engine need do nothing, but should put its back to a wall.
- `fronts`, one per door and drawer: `kind` (`door`, `drawer`, `sliding door`), `front` (how it is made), its rectangle `x` and `z`, `y` of its face,
  `hinge` (`left` or `right` as seen from the front, or null), and `pulls`, where a hand takes it. **`y` is the foremost of a front at the middle of its
  width**: the frame of a framed one, whose panel lies deeper; a bowed one falls back from there, or slopes, to its sides.
  A pull lies on the handle, in the hole of a `cutout`, at the front's upper edge under the gap of a `channel`, and on the face of a front with none of them.
- `shelves`, the surfaces on which things can be put: every open cell, the counter of a hutch (`counter`), the steps of a stair (`on 1`, by its first
  column), the shelf low between the legs of a bedside table (`low shelf`). Each has `x`, `y` and `z`, `width`, `depth` and `clear_height` up to what is over
  any of it (null for the open air).
- `top`: the same for the highest surface, a cornice's lid or all the highest columns of a stair, in the open air.

A surface is in one of the two, once. Its rectangle lies wholly on it: what a bowed top has before its corners, and what a gallery stands on, is outside. Over a
post, a shelf of two bays has a strip that is in neither. `tests/cabinets_told.py` holds all of this against the meshes.

## Weight

Seeds 0 to 47, on a cloud machine:

| kind | triangles, median (largest) | GLB, median (largest) | seconds to plan and build | suggestion | ceiling |
|------|------|------|------|------|------|
| `bedside` | 1,600 (4,144) | 85 KB (199) | 0.2 (0.4) | 3,000 | 40,000 |
| `bookcase` | 1,040 (5,540) | 56 KB (243) | 0.2 (0.5) | 3,000 | 50,000 |
| `dresser` | 3,800 (13,376) | 172 KB (546) | 0.3 (0.7) | 5,000 | 60,000 |
| `sideboard` | 2,860 (7,028) | 137 KB (319) | 0.2 (0.4) | 5,000 | 60,000 |
| `wardrobe` | 2,810 (8,852) | 142 KB (475) | 0.3 (0.6) | 5,000 | 60,000 |

The heaviest are dressers with reeded fronts, 18,448 the most of 5,000 seeds of each kind.

## The rules

`rules.py`, held on every plan by the sweep and by the command line. Joints, crossings, folds, twists and the ground are those of
`core/furniture/rules.py`. A cabinet's own:

- **Fronts** lie inside the case, over no other, with 2 to 4 mm round each (20 over one that is opened by its `channel`), and are of a size that such a door
  or drawer has.
- **Shelves**: an open cell is at least 18 cm wide and 9 high, and no shelf goes further free than 42 times its thickness, or it would sag.
- **The back** of a case is there, at its rear, behind every cell.
- **Standing**: closed and empty, its weight falls 2 cm inside its feet. From 68.6 cm of height, it is also tried as the standard for clothing storage tries one
  (`standing.py`): every door open and every drawer out by two thirds and full, and a pull of 44 N at its head. One that tips is not refused: it is
  `fixed_to_wall`, as real ones are.
- **Measured spans** (`measured.py`).

## Files

- `REFERENCES.md` the cabinets measured, and the sources
- `kinds.py` forms, layouts, looks and odds, as data; `layout.py` the text of a layout and the rectangles it comes to
- `spec.py` `CabinetSpec`, validated on construction; `structure.py` the choices a seed makes, and the leading sizes
- `boards.py` boards, and the `Assembly` that joins each to those it touches
- `recipes/` cases, open frames, stairs; `fronts.py`, `handles.py`, `bases.py`, `tops.py` what they are made with
- `standing.py` what is weighed and not built, and what tips a piece
- `plan.py` all of it in order, the colours and the sidecar
- `measured.py`, `rules.py` what a plan is held to
- `build.py` the Blender objects and materials; the only module that needs Blender
