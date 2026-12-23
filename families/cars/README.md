# Cars

Procedural traffic cars of roughly 1995-2015, generic (no makes, badges or logos), at
PS3/Xbox 360 level: about 17,000 to 21,000 triangles a car today, a good third of them
in its four wheels (each kind's `triangle_suggestion` in `kinds.py`). This is the `cars`
family of Nolan (see the top-level `README.md`); it follows the same rules as buildings
(`families/buildings/ARCHITECTURE.md`): simple, proven techniques, look at the renders.
Commands below run from the repository root.

## Kinds

| id          | What it is                                                     | Rooflines (seed picks)                     |
|-------------|----------------------------------------------------------------|--------------------------------------------|
| `sedan`     | Three-box saloon, 4.5-4.9 m                                    | `notchback`, `fastback`                    |
| `hatchback` | Short two-box car with a rear hatch, 3.8-4.3 m                 | `hatch_upright`, `hatch_sloped`, `hatch_3door` |
| `coupe`     | Low two-door, long bonnet, short deck, 1.27-1.38 m tall        | `coupe_notch`, `coupe_fastback`            |
| `suv`       | Tall two-box, high clearance, big wheels                       | `suv_boxy`, `suv_crossover`                |
| `pickup`    | Cab and open bed, 5.2-5.9 m                                    | `single_cab`, `extended_cab`, `crew_cab`   |
| `van`       | Tall van, short bonnet, steep windscreen                       | `van_panel`, `van_windowed`                |

Each kind's dimension ranges, options and their odds are plain data in `kinds.py`, with
its two triangle counts: `triangle_suggestion`, what a typical seed takes (a signal,
printed beside the actual count), and `triangle_ceiling`, five times that, which the
tests hold for every roofline with the heaviest wheel style. Besides proportions, the
seed picks: the roofline (rear glass, deck, cab length, doors, an optional quarter
window), the shoulder crease along the side (`SHOULDERS`: `soft`, `full`, `rear`,
`front`, `wedge`; only the sedan has the creased ones), headlight shape (`rect`,
`swept`, `oval`, `slim`, `round_pair`), taillight shape (`rect`, `wrap`, `split`,
`vertical`, `round`, `bar`), grille (`slot`, `wide`, `split`, `bars`, `none`), lower
intake (`slot`, `wide`, `trio`, `none`), bumpers (`painted`, `strip`, `strip_side` with
door mouldings, `black`, `chrome`), wheels (`steel`, `hubcap`, `spoke5`, `spoke6`,
`spoke7`, `spoke10`, `split5`) and the optional parts per kind: roof rails, roof rack,
lip spoiler, wing, roof spoiler, sunroof, a bright frame round the side windows, a
crease low on the doors, a ridge along the bonnet, bull bar, rear spare wheel, running
boards, arch flares, black pillars, black mirrors, fog lights, pickup bed cover. Paint
comes from a palette weighted like the real fleet (white, black, grey and silver are
about three in four).

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- cars --kind sedan --seed 3 \
    --out out/cars/sedan_3.glb --preview out/cars/sedan_3.png
```

Options after `cars`: `--kind`, `--color-seed` (paint only; default: the seed), `--roof`
(a roofline of the kind), `--wheels` (a wheel style), `--paint` (`#rrggbb`), plus the
options common to every family, `--seed` among them. Twelve seeds of one kind, with a
manifest and a contact sheet: `-- cars --kind sedan --count 12 --seed 1 --out-dir
out/cars/sedan_batch` (root `README.md`, *Generating a batch*). In Python:
`CarSpec(kind, seed, color_seed=None, roof=None, wheels=None, paint=None)`.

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
about the YZ plane apart from the exhaust (and the fuel filler in the sidecar).
**Left and right are the driver's: facing -Y, left is +X.**

Objects, one per material role (only those the car uses): `Body`, `Glass`, `Trim`
(black plastic, cowl, grille and intake pockets, bed floor), `Chrome`, `HeadLights`,
`TailLights`, `Underside` (floor and wheel wells). Then four wheels, `Wheel_FL`,
`Wheel_FR`, `Wheel_RL`, `Wheel_RR`, each with its origin at the hub centre (spin about
local X; the front pair steers about Z) and two material slots, tyre and rim. Glass is
opaque: there is no interior.

Materials are shared per scene, `CarGen_<role>`, with the car's own colours in the
corner colour attribute `COLOR_0`. UVs are box-projected in metres. The
paint colour is already in COLOR_0, so a paint texture is neutral, and `CarGen_glass` is a
near-black surface that needs reflections: the root `README.md`, *Texturing a Nolan asset*,
has the rules.
Every object carries `car_gen`, `car_gen_kind` and `car_gen_seed` custom properties
(wheels also `car_gen_steers`).

The sidecar (`<out>.json`, `plan_to_dict` in `plan.py`) holds the spec, the variants the
seed chose, the colours, dimensions (length, width without mirrors, height with roof
rails, wheelbase, track, clearance, overhangs, wheel radius, tyre width), width with
mirrors, each wheel (object name, hub, radius, width, steers, side), door outlines (side
doors in (y, z) at their x; the rear opening in (x, z)), every light (role, main or fog,
side, centre, size, shape), named points (fuel filler, exhaust, plate centres, mirror
tips, pickup bed floor) and the glass: the screens and the sunroof by where they start
and end (y) on the car's centreline, frame included, and in `side` each side window's
ends at the beltline, with `side_lean`, how far each end leans forward at its top. A
side door's outline follows the roof's edge and holds its window. Door seams and handles
are not modelled: the texture program draws them from the outlines.

## How it works

`spec.py` -> `plan.py` (pure Python, no bpy) -> `build.py` (the only bpy module).

- `body.py`: the body is one closed shell lofted along the length. Every station has the
  same half cross-section (`ROWS` points), driven by side-view curves (top centreline,
  beltline, floor), a plan-view half-width curve and the side-glass lean. The ends are
  rounded by shrinking the sections towards a reference height and closed with a Coons
  patch. A crease (shoulder, low door, bonnet edge, ridge: `Creases`) is a pair of rows,
  close together where the line is sharp and apart where it fades. Material regions
  follow rows and stations (side glass is the band between two rows, the windscreen the
  top rows between two stations).
- `parts.py`: wheels (lathed tyre and rim, spokes), lights laid on the shell as decals
  by casting rays, the lip round each wheel arch, cutters (wheel arches, grille and
  intake pockets, the pickup bed), mirrors and the optional parts. They are placed by
  casting rays at the shell (`body.Surface`), so they follow whatever shape it takes.
- `mesh.py`: the plain-data Mesh and a few primitives.
- `build.py`: builds the shell, frames the glass and sets it in, stores the shell's
  area-weighted normals (what makes a crease read, and what keeps a cut from denting the
  paint), subtracts the cutters one by one with the EXACT boolean, adds the parts,
  splits by role, builds the four wheels, paints and unwraps.

## Tests

```sh
make test-pure T=tests/pure_cars.py   # the plans and the seed sweep, without Blender
make test T=tests/test_cars.py        # the built meshes, the GLB and previews
```

Previews of every kind go to `tests/out/car_<kind>.png`.
