# Cars

Procedural traffic cars of roughly 1985-2015, generic (no makes or logos: a plain
oval stands where a badge would be), at
PS3/Xbox 360 level: about 35,000 to 57,000 triangles a car today, a fifth of them
in its four wheels (each kind's `triangle_suggestion`). This is the `cars`
family of Nolan (see the top-level `README.md`); it follows the same rules as buildings
(`families/buildings/ARCHITECTURE.md`): simple, proven techniques, look at the renders.
Commands below run from the repository root.

## Kinds

| id          | What it is                                                     | Rooflines (seed picks)                     |
|-------------|----------------------------------------------------------------|--------------------------------------------|
| `sedan`     | Three-box saloon of six designs, 4.2-5.4 m                     | `notchback`, `sixlight`, `fastback`        |
| `hatchback` | Short two-box car with a tailgate, of four designs, 3.7-4.1 m   | `hatch_upright`, `hatch_sloped`, `hatch_3door` |
| `coupe`     | Low two-door with long doors, of four designs, 1.3-1.4 m tall  | `coupe_notch`, `coupe_fastback`            |
| `suv`       | Tall two-box, high clearance, big wheels, of four designs      | `suv_boxy`, `suv_wagon`, `suv_crossover`, `suv_3door` |
| `pickup`    | Cab and open bed, of four designs, 4.7-6.0 m                   | `single_cab`, `extended_cab`, `crew_cab`   |
| `van`       | Tall box behind a short bonnet, of four designs, 4.1-6.9 m     | `van_panel`, `van_blind`, `van_crew`, `van_windowed`, `van_lounge` |

**A kind may hold several `designs`**, each a whole row of its own: proportions, form language, lamps, trim. The
seed picks one, `--design` asks for one, and the sidecar names it under `variants`. Each is held to the span of its class of real cars where that has at least four (`REFERENCES.md`), else to its kind's:

| design       | What sets it apart                                                                     | Rooflines               |
|--------------|----------------------------------------------------------------------------------------|-------------------------|
| **sedan**    |                                                                                        |                         |
| `eighties`   | flat panels, tight corners, upright screens, square arches, black bumpers standing out | `notchback`, `sixlight` |
| `nineties`   | soft edges and no crease, a nose and a tail round in plan, oval lamps and grille       | `notchback`, `sixlight` |
| `sporty`     | a rising window line, a low nose under a short high tail, long swept lamps             | `notchback`, `fastback` |
| `executive`  | long bonnet and boot, a formal rear pillar, a tall grille, chrome                      | `notchback`, `sixlight` |
| `compact`    | short and tall, a small boot, small wheels, tail lamps up the corners                  | `notchback`, `fastback` |
| `streamline` | one arc from the windscreen to a stub of a boot, a third side window, large wheels     | `fastback`              |
| **hatchback** |                                                                                       |                         |
| `squareback` | flat panels, an upright tailgate, square arches, black bumpers standing out            | `hatch_upright`, `hatch_3door` |
| `bubble`     | small and rounded all over, oval or round lamps, no crease                             | `hatch_sloped`, `hatch_3door` |
| `monobox`    | tall under a high roof, a short nose, tail lamps up the corners                        | `hatch_upright`, `hatch_sloped` |
| `hothatch`   | low and wide, a rising window line, a roof spoiler, large wheels                       | `hatch_3door`, `hatch_sloped` |
| **coupe**    |                                                                                        |                         |
| `longnose`   | a long bonnet, the cabin set well back over a short boot, a wide grille                | `coupe_notch`, `coupe_fastback` |
| `angular`    | a flat, sharp wedge: a low nose that comes to an edge, slim lamps, black lower bumpers | `coupe_fastback`, `coupe_notch` |
| `curvy`      | no edge anywhere, one arc from the bonnet to the tail, oval lamps                      | `coupe_fastback`, `coupe_notch` |
| `muscular`   | a high waist, a narrow band of glass under an arched roof, slim lamps                  | `coupe_fastback`, `coupe_notch` |
| **SUV**      |                                                                                        |                         |
| `offroader`  | a box: an upright screen, flat glass, flares of their own, often a spare wheel         | `suv_boxy`, `suv_3door` |
| `wagon`      | long and upright, three side windows, a tall grille, rails along the roof              | `suv_wagon`, `suv_boxy` |
| `softroader` | small and soft: a short round nose, a rounded roof and tail                            | `suv_crossover`, `suv_3door` |
| `crossover`  | a rising window line to a fast tail, slim lamps, black cladding along its foot         | `suv_crossover`, `suv_wagon` |
| **pickup**   |                                                                                        |                         |
| `fullsize`   | long and square: an upright grille between stacked lamps, a chrome bumper, a deep bed  | `crew_cab`, `extended_cab` |
| `midsize`    | lower and rounder, a sloping nose, swept lamps, bumpers mostly painted                 | `crew_cab`, `extended_cab`, `single_cab` |
| `worktruck`  | an older square one: flat panels, square or round lamps, steel wheels, a long bed      | `single_cab`, `extended_cab` |
| `offroad`    | high over large tyres in black flares, a black bumper, often a skid plate and a roll bar | `crew_cab`, `extended_cab` |
| **van**      |                                                                                        |                         |
| `cargo`      | a long square nose with an upright grille, flat sides, chrome                          | `van_panel`, `van_blind` |
| `highroof`   | short to very long under a roof to stand under, which climbs in a step, a slope or as a moulded cap; no glass in its rear doors | `van_blind`, `van_crew`, `van_windowed` |
| `city`       | a car's round nose before a tall box, small wheels                                     | `van_panel`, `van_crew` |
| `passenger`  | longer and lower, a fast screen, windows all round, mostly alloy wheels                | `van_windowed`, `van_lounge` |

A van's roofline says where its glass is behind the front doors: `van_panel` in the rear doors only, `van_blind`
nowhere, `van_crew` in the sliding door too (a `highroof` has it only there), `van_windowed` and `van_lounge` to
the tail, in three panes a side (four on a long `highroof`) or two.

A roofline that is asked for keeps the seed's design where it has it, and picks among those that have it where it does not.

Each kind's dimension ranges, options and their odds are plain data in its own module of
`kinds/`, with its triangle counts: `triangle_suggestion`, what a typical seed takes (a signal,
printed beside the actual count), `coarser_suggestions`, the same at levels 1 and 2, and `triangle_ceiling`, five times that, which the
tests hold for every roofline with the heaviest wheel style. Besides proportions, the
seed picks: the roofline (rear glass, deck, cab length, doors, a quarter window, which a car
also gets where a pillar would leave a blank panel), the shoulder crease along the side (`kind.SHOULDERS`: `soft`, `full`, `rear`,
`front`, `wedge`), headlight shape (`rect`,
`swept`, `wing`, `drop`, `oval`, `slim`, `round`, `round_pair`, `stack`: two square ones over each other, `tower`: one
upright lamp of two units over an amber foot, `climb`: the same, slanted, up the corner past the bonnet's edge), what is inside it
(`headlight_units`: `lamps.UNITS`, a bright or black housing, and `headlight_corner`,
the outer end: `lamps.CORNERS`), taillight shape (`rect`, `wrap`, `fin`, `block`, `split`,
`vertical`, `lobe`, `blade`, `round`, `bar`), its cells (`tails.CELLS`) and its dark or bright surround,
grille outline (`slot`, `wide`, `split`, `arch`, `oval`, `tall`, `none`), its fill
(`fittings.FILLS`) and frame (`fittings.FRAMES`), lower intake (`slot`, `wide`, `trio`),
bumpers (`painted`, `strip`, `strip_side` with door mouldings, `black`,
`chrome`), the rear plate (on the boot lid or the bumper), door handles (`pull`, `flap`)
and their finish, the panels pressed into a bed's gate or a van's blind sides (`pressing`: `none`, `panel`, `pair`, `ribs`), how a high roof climbs behind the windscreen (`roof_climb`: `none`, `step`, `slope`, `cap`), a black or painted sill, a repeater on the wing, exhaust tip, wheels
(`steel`, `hubcap`, always silver, `spoke5`, `spoke6`, `spoke7`, `spoke10`, `split5`, `lattice`) and the optional parts per kind: roof rails, roof rack,
lip spoiler, wing, roof spoiler, sunroof, a bright frame round the side windows, a
crease low on the doors, a ridge along the bonnet, bull bar, rear spare wheel, running
boards, arch flares, black cladding along the sills and the bumpers' feet (flares come with it), a wiper on a tailgate's glass, black pillars, black mirrors, fog lights, a skid plate, and on a pickup's bed a cover, a cap, a tool box, a roll bar, a ladder rack
or caps along its walls. Paint
comes from a palette weighted like the real fleet (white, black, grey and silver are
about three in four).

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- cars --kind sedan --seed 3 \
    --out out/cars/sedan_3.glb --preview out/cars/sedan_3.png
```

Options after `cars`: `--kind`, `--design` (one of the kind's designs), `--color-seed` (paint only; default: the seed), `--roof`
(a roofline of the kind), `--wheels` (a wheel style), `--paint` (`#rrggbb`), plus the
options common to every family, `--seed` among them. Twelve seeds of one kind, with a
manifest and a contact sheet: `-- cars --kind sedan --count 12 --seed 1 --out-dir
out/cars/sedan_batch` (root `README.md`, *Generating a batch*). In Python:
`CarSpec(kind, seed, color_seed=None, roof=None, wheels=None, paint=None, design=None)`.

Contact sheet of several kinds, or from another view (kinds x seeds, one image, at most
1280 x 720):

```sh
blender -b --factory-startup -P families/cars/tools/sheet.py -- \
    --kinds sedan --seeds 12 --columns 4 --view front --out out/cars/sedan.png
```

Views: `front` (three-quarter), `side`, `rear` (three-quarter), `above`.

## Output

Coordinates: metres, Z up, the car stands on z = 0 (tyres touch the ground). The front
faces -Y; the origin is on the ground midway between the axles. The car is symmetric
about the YZ plane apart from the exhaust, the wipers, the fuel filler's flap, a van's
sliding door with its rail, the handle of its rear doors and the grip of a tailgate that carries a spare wheel.
**Left and right are the driver's: facing -Y, left is +X.**

Objects, one per material role (only those the car uses): `Body`, `Glass`, `Trim` (black
plastic, cowl, grille and intake pockets, bed floor), `Chrome`, `HeadLights`,
`TailLights`, `Indicators` (amber), `ReverseLights`, `Plates` (blank), `Underside`
(floor and wheel wells). Then four wheels, `Wheel_FL`, `Wheel_FR`, `Wheel_RL`,
`Wheel_RR`, each with its origin at the hub centre (spin about local X; the front pair
steers about Z) and two material slots, tyre and rim. Glass is opaque: there is no
interior.

Materials are shared per scene, `CarGen_<role>`, with the car's own colours in the
corner colour attribute `COLOR_0`. UVs are box-projected in metres. The
paint colour is already in COLOR_0, so a paint texture is neutral, and `CarGen_glass` is a
near-black surface that needs reflections: the root `README.md`, *Texturing a Nolan asset*,
has the rules.
Every object carries `car_gen`, `car_gen_kind` and `car_gen_seed` custom properties
(wheels also `car_gen_steers`); a seed of 2^31 or more is kept there as text.

The sidecar (`<out>.json`, `plan_to_dict` in `plan.py`) holds the spec, the variants the
seed chose, the colours, dimensions (length, width without mirrors and door handles,
height with roof rails, wheelbase, track, clearance, overhangs, wheel radius, tyre
width), width with mirrors, each wheel (object name, hub, radius, width, steers, side),
door outlines (side doors in (y, z) at their x; the rear opening in (x, z)), every light
(role; main, fog or repeater; side, centre, size, shape), named points (fuel filler,
exhaust, plate centres, mirror tips, and of a pickup's bed the middle of its floor and, at its
walls' height, its front and gate ends) and the glass: the screens and
the sunroof by where they start and end (y) on the car's centreline, frame included, and
null for a rear without glass; in `side` each side window's ends at the beltline, front first, with `side_lean`, how far each end
leans forward at its top, and `side_door`, the door the window is in (`front`, `rear` or `sliding`,
as in `doors`; a sliding door is on the right only, so on the left its window is fixed too) or null for a fixed pane: a van's ahead of its front doors, a quarter window. A side door's outline follows the roof's edge and holds its
window. The shut lines run along these outlines, and a van's two rear doors part down the
middle of theirs, so a texture has no seam to draw. `variants` names what was built: a part
the car has no room for reads `none`.

## Levels of detail

`--lod 0 1 2` (root `README.md`, *Levels of detail*) puts coarser cars in the same file, about 40% and 19% of the triangles of level 0. **Each
object goes coarse by its own size on the screen**: the body, `Trim`, `Chrome`, `Plates` and `Underside` by the car's length, the glass and the
lamps sooner, the wheels, which are the smallest, first. So a wheel or a lamp may be at a coarser level than the body it stands in, never at a finer
one, and the parts are made to fit at every such mix (`tests/test_cars_levels.py`, `tests/pure_cars_levels.py`): **every part stands on level 0's
shell at every level**, and the coarser shells stay within millimetres of that (`geometry.END_SLACK`, `SHELL_SLACK`). Only what is of one
piece with the paint, a pressed panel or an arch's lip, goes by the shell of its level (`Face.own`, `Surface.own`).
An object that fails at a level all the same, for its light, the outline or a part without hold, is made with less left out, or stays as it was
(`LEVEL_EASES`, root `README.md`), and the tool says so.

| part | level 1 | level 2 |
|---|---|---|
| the body | fewer stations and rows, both rows of the shoulder's crease, lit as level 0 is | the same, fewer still |
| shut lines | a plain slot without its bevels | gone |
| side glass, screens | set in under their frame, without the step down to them | the same |
| wheel arches | fewer sides, the lip or the flare round them on the same ones | without the lip |
| lamps | the same cells, bowls and eyes, without what their pocket hides; ribs go, but on a clear pane, where fewer, wider ones stand for them | the same, fewer points |
| grille, intakes | the frame as it is; bars wide enough to be seen; bright ones too thin for that become fewer that cover as much, others go and leave a shallow black face | the same |
| wipers, bright edges of handles, a hinge's barrel | thinner, or gone | gone |
| plates | on their holder, both square where the car is over some 5.3 m | both square |
| badges, mouldings, handles, mirrors, exhaust, what the options add | fewer points | fewer still |
| wheels | fewer sides, spokes without a back | 20 sides to a tyre, flat spokes, the same vents |

A wheel takes more of its triangles along than the rest does (about 60% and 30%): it is seen as large as a car is when it changes.

## How it works

`spec.py` -> `plan.py` (the car as data) -> `geometry.py` (its meshes, at a `core.mesh.Detail`)
-> `build.py`. Only the last imports `bpy`.

**A kind is one module in `kinds/`**: its numbers (a `Kind`, `kind.py`) and its `recipe`, the
function that puts a car together. The recipe picks tools from `shape.py` for the body and from
`dress.py` for what the body wears, and does itself what only its kind has (a van's windows, a
pickup's cab). To give one kind another nose, tail or part, change the call in its recipe, or
write the new piece there; it moves to `shape.py` or `dress.py` once a second kind wants it.

**A kind's proportions are its `Design`** (`kind.py`): four numbers lead (the wheelbase, the height over the
width, how far the windscreen's foot is behind the front axle, the beltline over the height) and the rest are
shares of them, so no seed puts a low roof over a high beltline. The front door starts past the wheel arch;
where the pillar's foot is ahead of that, a fixed pane fills the corner. A two-door's one door takes a share of the
side glass (`Kind.long_door`) and ends just ahead of the rear wheel, so it starts further back on a long car. A recipe takes any design:
`replace(kind, design=...)`.

**A kind of several designs** (`Kind.designs`) is a table of such rows, one recipe for all: `plan.pick_design`
picks a row from the stream `design`, and from there on the plan's kind (`Plan.kind`) is that row. What a design
needs and no field gives it becomes a field of `Kind` whose default leaves every other car as it is, never a test
on its name. `tests/pure_cars.py` measures how far apart the side outlines of the designs of every kind are.

**A fitted part is placed by the body under it, never by a number that suited one body**: a spare wheel leans with
its tailgate, a boot's spoiler takes the lid's width, a roof rail follows the roof and ends where it falls, a
repeater, a handle and a filler clear the flare, the panels pressed into a gate end where its lamps do, a head lamp ends ahead of the arch and its flare. `rules.py` measures each of them on the finished car, so a new
design that breaks one is refused.

**No module outside `kinds/` asks which kind, design or roofline a car is**: `tests/pure_cars.py` holds
that (`kind_tests`).

- `shape.py`: the tools for a body: its key stations and heights (`stance`, `bonnet`, `boot` or
  `hatch`), the line over the car, the nose and the tail, the side windows, and `body`, which draws
  the `Layout` round them.
  A roof that climbs on behind the windscreen (`climb_line`, `glass_under`) leaves the side glass and the doors at the screen's height.
- `measured.py`: the numbers a car is compared with real ones by, read off its plan. `REFERENCES.md` has
  the real cars and their sources, and what is judged by eye; `MEASURED` in a kind's module is the span
  of each number, and the seed sweep holds every car inside them, whatever the design's ranges say.
- `body.py`: the body is one closed shell lofted along the length. Every station has the
  same half cross-section (`ROWS` points), driven by side-view curves (top centreline,
  beltline, floor), a plan-view half-width curve and the side-glass lean. The ends are
  rounded by shrinking the sections towards a reference height and closed with a Coons
  patch. A crease (shoulder, low door, bonnet edge, ridge: `Creases`) is a pair of rows,
  close together where the line is sharp and apart where it fades. Material regions
  follow rows and stations (side glass is the band between two rows, the windscreen the
  top rows between two stations).
- `structure.py`: the car as data. A `Part` is the function that makes it, where it goes (a
  `Place`) and its measures; a recipe fills a `Draft` with them, the lights, the lines, the wheels
  and a `Footprint` per part, which the rules hold apart from each other and from windows, lines
  and wheel arches.
- `geometry.py`: makes every part of a plan, and at a coarser level (`at_level`) the shell too: `body.build_shell` then keeps
  only those of its points that make a difference, more of them at the two ends, where the lamps lie. Each part gets the `Detail` of the smallest object that
  something of it goes in. The plan is measured at level 0, and the sidecar is the same at any.
- `parts.py`: wheels (turned tyre and rim, spokes), the lip round each wheel arch, the
  arches, the pickup bed and the optional parts. Cab and bed are one shell, parted by a slot (`cab_gap`). The rear
  wheels of a pickup have a well each (`arch`, `inner`), so that the bed (`bed`) lies low between two wheel houses.
- `laid.py`: drawing on the shell. A `Face` is the shell (`Skin`) seen along one direction: a flat
  outline (a lamp, a grille) is drawn on it and every point lands on the real surface.
  From outlines it makes pockets (cutters), lenses, cups, beads and bars; from paths,
  grooves and mouldings; `pressing` presses a panel into the paint. These are what leaves points out at a coarser level, so a lamp is drawn the same way
  at each, on the shell of level 0.
- `lamps.py`, `tails.py`, `fittings.py`, `lines.py`: what is laid. Head lamps (a deep
  housing round the front corner, its bowls, and a fluted pane where the body turns to the
  side), tail lamps (cells of ribbed or smooth lens that bulge out of a dark or bright
  surround, or round units in a row or over one another, whichever fills the lamp better), the other parts (grille, intake, plate, badge, handle, sill,
  mirror, wiper, exhaust), and the shut lines. Each is a function of where it goes and its own
  measures, and returns its cutter and its meshes. A lamp that spans the boot's line is parted there.
- `dress.py`: where they go, a function per region (front, rear, sides, axles, bed, options) that
  a recipe calls. It sizes each part from the room the body leaves, measured on the shell at full
  detail (`Draft.on`).
- `build.py`: builds the shell, frames the glass and sets it in, stores the shell's
  area-weighted normals (what makes a crease read, and what keeps a cut from denting the
  paint), subtracts the cutters one by one with the MANIFOLD boolean (EXACT left one cut in
  ten open), checks each and names a skipped one in `skipped_cuts`, for which the car is refused, adds the parts,
  splits by role, builds the four wheels, paints and unwraps. A coarser body takes its normals from level 0's shell (`_lit_as`), and its panes reach under
  their frames (`_set_in`), so that no gap shows beside glass of another level.
- `rules.py`: what every car is held to, in the sweep and on each one the command line makes: parts
  that touch the body or what they stand on, kept off each other, the lines and the windows, faces
  that point outward, `variants` that say what was built. A part every car wears is named in `ALWAYS`,
  an option's in `OPTION_PARTS`, and a crossing on purpose in `LAID_OVER` or `LINE_UNDER`.

## Tests

```sh
make test-pure T=tests/pure_cars.py   # the plans and the seed sweep, without Blender
make test-pure T=tests/pure_cars_levels.py   # how the parts of the coarser levels meet, without Blender
make test T=tests/test_cars.py        # the built meshes, the GLB and previews
make test T=tests/test_cars_levels.py        # the coarser levels built, and mixed
```

Previews of every kind go to `tests/out/car_<kind>.png`.
