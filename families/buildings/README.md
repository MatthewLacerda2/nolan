# City Gen

Procedural NYC-style buildings for game assets, as a Blender 5.2 add-on
with a headless CLI. This is the `buildings` family of Nolan (see the
top-level `README.md`). Design rules are in `ARCHITECTURE.md`. Commands below run
from the repository root.

## Archetypes

| id             | What it is                                                    |
|----------------|---------------------------------------------------------------|
| `brownstone`   | Row house, 2-3 bays, flat front: base of one of three heights, with garden windows where it is high, a stoop to a side door on the parlor floor, an entrance under about half of the stoops, bracketed cornice |
| `tenement`     | Flat-fronted red-brick walk-up: central door with stone surround, up a few steps on some seeds, bay rhythms, ground shops, attic storey, raised parapet, fire escape on most seeds |
| `storefront`   | Mixed-use loft: shops between cast-iron piers on whole bays, a narrow upper-floor door bay, wide loft windows (or a wide triple in the centre), fire escape on some seeds |
| `deco_setback` | Free-standing tower of limestone or brick: piers from the pavement to past the parapet, dark spandrels between them, a stone base with a portal, setbacks of whole bays at up to three heights, one of four crowns or a roof with a water tank. See *Deco towers* |
| `glass_tower`  | Modern office tower, 20-60 floors and several lots wide: curtain wall on a modelled module grid (about 1.5 m, whole number per face), double-height lobby set back behind columns, louvred plant floors, one of five tops. See *Glass towers* |

Row styles (all but the towers) keep every part inside their side planes, so they can
stand wall to wall; only the massing of the tower styles varies the silhouette.
Buildings of 8 or more floors get a lobby entrance whatever the archetype.

### The street side of the row styles

| Seeded choice | Options |
|---|---|
| `shops` | per shop, left to right: `splayed` (a middle door 1 m back between slanted display windows), `centre` (the same, square), `side` (the recess at one end), `flush` (the door in the front), `shutter` (a roll-down shutter, closed) |
| `signs` | per shop, a band with no text: a framed `board`, a `box`, or a board under `lamps` |
| `awnings` | per shop: `open` cloth on a frame, `closed` with ends, a `shallow` one, `none` |
| `door`, `door_style`, `transom` | one leaf or two; `six_panel`, `four_panel`, `half_glass`, `full_glass`; over them a `light`, one with `bars`, `none` |
| `surround` | `architrave`, `pilasters` under an entablature, `hood` on brackets, `pediment` |
| `stoop`, `railing` | a flight `straight` out or along the wall from a landing (`side`); `iron` with newels, stone `balustrade`, `solid` cheek walls |
| `cornice` | `bracketed` (its scrolls in pairs where `paired`), `dentil`, `modillion`, `corbelled` brick, a coped `parapet` |
| `pier` | of a storefront: `flat`, `panelled`, `fluted` |

Each shop also draws its stall riser and transom lights (in the sidecar's `shops`). What a lot has no room
for falls back to a simpler choice (a splayed front to one without the splay, a side flight to a straight
one). A shop always has a door of its own: a tenement too narrow for shops beside a door in its middle has a
plain door at one side and one wide shop, and a bay with no room for a shop has a window. Where a fire escape
hangs over shops their cornice is shallower and lies whole under its brackets, and a platform stands clear of
a string course. No window is under 0.5 m wide (0.4 m in an attic): a pair becomes one, then the bay is
blank. No awning or lamp hangs under a fire escape, and every field of `variants` says what was built, as on
the towers. The recess at a shop door has a floor, sides and a ceiling of its own; nothing is behind the glass.
Options and odds are in `styles.py`, sizes in the module that draws the part.

### Roofs and side walls

What stands on the roof of a row building is a list, `rooftop` in the sidecar: each part's `kind`, `position` (the middle
of its foot) and `size` (its width along the street, depth and height).

| `kind` | What it is, and where |
|---|---|
| `stair_bulkhead` | a brick or plastered stair head with a door, `flat`, wedge or stepped: on every building of up to 6 floors |
| `lift_bulkhead`, `tank` | over 6 floors: the lift's machine room, sometimes with the stair head against it, and a wooden water tank on a steel frame, a low trestle or brick walls |
| `chimney` | a brick stack at a side wall, with pots, a hood or a plain cap |
| `skylight`, `hatch`, `pipe` | ridged, lean-to or flat glass on a kerb; a scuttle; vent pipes in a row |
| `unit`, `duct` | an air-conditioning unit and the duct it feeds: storefronts and deco towers |

A row building has at least two kinds. Which it has, their form, size and place each come from the seed; all stand clear
of the parapets and of each other, what is over 1.5 m high stands back from the street, and a bulkhead's door has 0.9 m
of clear roof before it. A deco tower has such a roof
under its `parapet` and `tank` crowns. A glass tower's plant belongs to its crown, and its `rooftop` is empty.

A `blank` side of a row building is where a lower neighbour stands, or stood. It has a coped parapet, stepped on some
seeds, and shallow relief in the wall: a chimney's breast runs down it, and about one wall in ten keeps the outline of a
house that is gone, one to four storeys high and a shade off the wall's own colour. All of it is inside the lot.

**On a corner, set the side that faces the street to `full`** (`--left full` or `--right full`): a `blank` side has no
windows.

### Deco towers

| Seeded choice | Options |
|---|---|
| `massing` | `setbacks`: every side steps in, by turns where bays are wide. `shaft`: a tall tower on a low block. `shoulders`: the corners step in deeper as it rises. `slab`: none of them, where the lot has no room |
| `corner` | `square`, `stepped` (one bay cut out from the base to the roof, or the shoulders) |
| `crown` | `ziggurat` of louvred blocks, `fins` (piers shooting past the roof), `lantern` (a glazed shaft with a stepped cap and a mast that fits it), `pyramid` of ribbed metal, `tank` (a flat roof with a water tank and the lift's machine room: about one tower in six over 6 floors, by a draw of its own); `parapet` under 6 floors and on a roof too small |
| `rhythm` | windows between two main piers: `single`, `pair`, `triple`, slim piers between them |
| `pier` | its front: `flat`, `ribbed`, `fluted`, `prow` |
| `spandrel` | what is cast in the panel under a window: `plain`, `ribbed`, `panel`, `chevron` |
| `portal` | `stepped`, `fluted` or `corbelled` stone frames round the doors and a tall grille |

The front has an odd number of bays and the doors are in the middle one, or in the middle three where
bays are narrow. The storey at the pavement has shop windows on every `full` face. A tier is a closed
core with everything seen laid over it, so no window is cut by a Boolean; what a lot has no room for
falls back and every field of `variants` says what was built: `none`, false or 0 for a part this tower
does not have, a choice of another kind's included. Corners are cut only
between two `full` faces.

### Glass towers

| Seeded choice | Options |
|---|---|
| `curtain` | `glass`: thin mullions, a floor line, dark glass over each ceiling. `spandrel`: a panel band at every floor behind deep mullions. `ribbon`: heavy bands standing out over strips of glass. `fins`: deep uprights on every one or two modules |
| `massing` | `slab`, `podium`, `setbacks`, `notch` (one corner), `slot` (up one face) |
| `corner` | `square`, `stepped`, `chamfer`, from the shaft's foot to the roof |
| `crown` | `louvred` plant room, `stepped` blocks, `screen` (the curtain wall runs up past the roof), `frame` (an open cage), `wedge` (one sloping roof); `parapet`, a plain edge, only where the roof is too small for a plant room |
| `ground` | `arcade` (free columns, `round` or `square`, the lobby about 3 m behind) or `piers` (stone, the lobby just behind them) |

The front of the lobby is glass with revolving or swing doors under a canopy; its other `full`
faces mix glass, stone panels and a service door, and a face that is not `full` is flat stone.
Glass is opaque: nothing is built behind it. A tower of 20 floors or more has a louvred
plant floor to every 20. A choice that does not fit the lot falls back (a notch to a slab, a cut corner
to a square one, a wedge over a notch or slot to a screen, a stepped top to one block or to its
parapet, revolving doors to swing doors) and the sidecar's `variants` say what was built,
`none` for a part no face has. The doors are in the middle of the front. Corners are cut only between two `full` faces. The grid is on `full` faces;
above the lobby any other face is flat glass.

## Face levels and lots

Each face (front, back, left, right) has a level, set in the spec:

| Level   | What is built                                         |
|---------|-------------------------------------------------------|
| `full`  | Openings, frames, trim, cornice, entrance             |
| `plain` | Openings with a flush sill only, no trim or cornice   |
| `blank` | A flat wall with no openings; on a row style, relief and a parapet inside the lot (*Roofs and side walls*) |

Defaults: row styles front `full`, rear `plain`, sides `blank`; towers all `full`. A
corner building is two adjacent `full` faces (the entrance stays on the front): whoever places
buildings sets it, a building does not know it is on a corner. Cornices,
string courses and copings run along `full` faces and stop flush at any other face;
roofs are always built. No face is left open, because the walls are closed solids.

Lot guarantees: nothing crosses the plane of a face that is not `full` (a fire escape may
hang off a `plain` rear), and a `full` face may project by at most its style's
`allowance` (brownstone 3.6 m for the stoop, the rest 1.5 m). `width` is the lot width and
`depth` the building's depth. The allowance and levels are in the sidecar.

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- buildings \
    --archetype brownstone --floors 4 --width 6.5 --depth 14 --seed 3 \
    --out out/buildings/brownstone.glb --preview out/buildings/brownstone.png
```

A `--width`, `--depth` or `--floors` not given is the archetype's own (`typical_lot` in `styles.py`; the
towers' come from real ones, `REFERENCES.md`), each by itself, in Python too:

| Archetype | Width x depth, m | Floors |
|---|---|---|
| `brownstone`, `tenement`, `storefront` | 6.5 x 14 | 4 |
| `deco_setback` | 24 x 30 | 23 |
| `glass_tower` | 40 x 36 | 38 |

Options after `buildings`: `--archetype`, `--width`, `--depth`, `--floors`, `--color-seed`
(palette only; default: the seed), `--front`/`--back`/`--left`/`--right` (`full`,
`plain` or `blank`), plus the options common to every family (root `README.md`):
`--seed`, `--out` (GLB, plus a `.json` plan sidecar next to it), `--preview`, `--blend`,
and `--count N --out-dir <dir>` for N consecutive seeds with a manifest and a contact
sheet. It prints the triangle count per object and the
total beside the archetype's `triangle_suggestion` (a typical seed on the typical lot;
a signal) and `triangle_ceiling` (a hard limit the tests hold for the largest spec the
archetype accepts, every face full), both in `styles.py`. In Python: `BuildingSpec(archetype, width=None, depth=None, floors=None, seed=0, front=None,
back=None, left=None, right=None, color_seed=None)`; the largest width and floor count
are per archetype (40 m / 30 floors, glass tower 90 m / 60 floors).

Output is one object per material: `Facade`, `Base` (stone base or clad ground floor,
if the style has one), `Curtain` (glass towers), `Trim`, `Frame`, `Glass`, `Door`,
`Ironwork` (fire escapes, stoop railings, door handles, sign lamps, awning frames), `Awning` and
`Shutter` (shops, some seeds), `Blind` (all but the glass tower), `AirConditioner` (in a tenement's
windows, on a storefront's or a deco tower's roof), `Brick` (chimneys, bulkheads),
`Wood` (water tanks) and `OldWall` (a gone neighbour's outline), where the seed put any. `Facade` and `Curtain` have a
second material slot for the roof. On a glass tower `AirConditioner` is the cooling plant on
the roof. Every object carries the custom property
`city_gen = True`, with `city_gen_archetype` and `city_gen_seed` (text for a seed of 2^31 or more). Detail meshes (every other object) only build faces
that can be seen; Facade, Base and Curtain are closed solids, and on a tower also
hold open strips on them (piers, bands, parapets, stone panels). Dimensions are metres, Z up, the street faces -Y, and the building
stands on z = 0. Same spec and seed give identical geometry.

## Levels of detail

`--lod 0 1 2` makes three (the repository's README, *Levels of detail*). The plan draws every part once, at full detail, for its rules and
its sidecar, and keeps how it drew them; `detail.py` has the same functions draw them again with less, from the same numbers. So no choice, size or
place sees the level, and `fittings` and the rest of the sidecar are always level 0's. Each role is an object with a size of its own, and gets its own `Detail` by it.

What stands out from a wall by no more than the slack (0.15% of its object's size at level 1, 0.4% at level 2) lies flat, as far out as it was, and a moulding
loses the points that change neither its shape nor its light. What stands before no wall, or far out from one, keeps the sides that close it (treads,
newels, finials, a canopy, a sign, a parapet's cap), as one would look in where a side is gone; `tests/seen.py` checks that by rays. The rest is said in each part's module:

| Part | Level 1, then 2 |
|---|---|
| window | a face of frame behind its lights, with the casing and the sashes before it as flat faces, glazing bars as strips; on a tower the face alone, then one light as large as those it had. A blind stays |
| wall | **the same at every level, its holes too**: what fills one may be shown at another level than the wall |
| fire escape | platforms, rails, stairs and ladder as flat strips, with half the slats, as much wider; then half the bars too |
| stoop | steps without a nosing, each with its tread, balusters with fewer rings, then none; its rails stay |
| cornice | a plainer profile and scrolls; then no dentils, and a corbel is one block |
| door, shop | loses its raised fields, panels and handles; a sign's rim lies flat; what stands beside glass (posts, bars, stiles) and a sign keep their sides; a lamp is its shade |
| roof | pots, pipes and columns get half their sides once that shows no more than the slack, a tank loses its grooves and some hoops, a bulkhead's door is two sheets, a skylight's bars are strips and its ends stay closed |
| curtain wall | a cap has no underside over the roof; mullions and floor lines are their fronts, as much broader as their sides hid of the glass; a louvre is its slope |
| deco tower | what is cast in a spandrel and the ribs up a pier go; masonry keeps its depth |

Each archetype's suggestions are in `styles.py` (`coarser_suggestions`). Medians of seeds 0 to 23 on the typical lot (0 to 5 of the deco tower):

| Archetype | Level 0 | Level 1 | Level 2 |
|---|---|---|---|
| `brownstone` | 3991 | 2864 (0.72) | 2232 (0.56) |
| `tenement` | 5198 | 3575 (0.69) | 2606 (0.50) |
| `storefront` | 3768 | 2724 (0.72) | 2169 (0.58) |
| `deco_setback` | 150583 | 17259 (0.11) | 12855 (0.09) |
| `glass_tower` | 11200 | 6540 (0.58) | 5174 (0.46) |

Level 1 is no third and level 2 no tenth but on the deco tower, whose windows are most of it. On a row building the walls with their holes, the
parapets and what stands on the roof take some 1100 triangles that nothing can be left out of, and a sill or a head keeps the depth that throws its shadow. A glass
tower is lines already: without the sides of its mullions it turned visibly darker.

## Texturing

Which texture goes on which material, and how to make it, is in the root `README.md`,
*Texturing a Nolan asset*. This section is what is particular to buildings.

Every mesh has one box-projected UV map in metres (1 UV unit = 1 m), so tiling
textures keep the same scale across buildings. It is not a unique atlas: faces share
UV space, so it cannot be used for baking or lightmaps.

Materials are shared: one `CityGen_<role>` material per scene, used by every
building, so a city batches by material. Each building's colours are in a corner
colour attribute `COLOR_0`, which the engine multiplies into the base
colour: a texture is neutral, never in the building's colour.

On a `full` face of a row style or a deco tower (`Style.glazing`) a window is modelled by its pattern:

| `variants.window` | What is built |
|---|---|
| `sash` | two sashes, the upper one standing proud of the lower, a meeting rail between them |
| `two_over_two` | the same with an upright bar in each sash |
| `casement` | a pair of leaves, each a column of lights |
| `transom` | a pair of leaves of one light each, under a low light (deco tower) |
| `loft` | a steel grid of small lights with a pivoted vent |
| `triple` | a wide fixed light between two sashes (plain sashes where three do not fit) |

An opening too wide for one window is split by mullions. A seeded share of these windows
has a blind drawn part-way (a pale stretch of the pane, not a surface behind it), and the
odd tenement sash window an air conditioner. A window is built the same on every floor.
`plain` faces have a frame ring and one pane; glazing bars of those are
for a texture to draw. A glass tower's mullions, floor lines and louvres are modelled; on
the cut faces of a `chamfer` corner the box projection stretches a texture by 1.4 sideways.

A fire escape is open ironwork: slatted platforms with a hatch where a flight comes up,
railings of posts, rails and upright bars, stairs with strings, treads and handrails,
brackets that stay clear of the hatches and a drop ladder with rungs. Its thin bars are single flat strips, so
`CityGen_metal` must stay double-sided, as must `CityGen_awning`, whose cloth is one sheet
(every material is exported so; only these two need it).

The plan sidecar (`<name>.json`, `version` 2) has `family` (`buildings`), `kind` (the
archetype), the spec, the glazing pattern the seed chose
(`variants.window`), every opening's face, position, size and kind (`window`,
`shopfront`, `door`), how much of it a `blind` covers from the top (0 to 1) and
whether it holds an `air_conditioner`, the storey heights, the palette, the `levels` of the
four faces and the style's `allowance`, the bay grid of every tier and face (`bays`),
the fire escapes (face, extent, platform heights, ladder), the `shops` (each one's hole, layout, door, stall riser,
transom, sign and awning), the parts on the roof (`rooftop`: kind, position, size), the `stoop` (its kind, railing, step count, floor height, extent, landing and tread; null without one), what stands out of the walls
(`fittings`, below) and, for glass towers, a
`curtain` block with the module width per face, the storey heights and which storeys are
plant floors (`mechanical_storeys`), so the texture program can tile one panel per module.
`fittings` is everything that stands out of a row building's four walls under its roof, for whoever puts something on them (null for a tower): boxes with their `face`,
their extent along it and up it as an opening's (`u0`, `u1`, `z0`, `z1`), how far `out` they stand, and their `kind`, the tag of the parts they are round (`surround`, `dressing`,
`stoop`, `escape`, `sign`, `awning`, `course`, `water_table`, `pier` and so on). They are read off the plan's parts (`fittings.py`).
A glass tower's only opening is its entrance. The tiers of both towers carry their `outline` (corner points,
counter-clockwise from above; `lo` and `hi` bound it) and, for a wedge top, `slope` [a, b, c]:
the roof is z = a x + b y + c. A deco tower's outline is that of the closed core: behind a `full` face
it is 0.45 m in from the wall, behind a `plain` one 0.3 m. Where its corners are stepped, an opening is in
the outermost wall of its face at that height and place. The glass in its crown is not an opening. See `plan_to_dict` in `plan.py`.

## Seed variation

The seed picks the roof (which parts, their form, size and place) and the side walls (stepped parapet, breasts, outline), massing (raised parapet, attic storey, ground shops,
setback heights, flush rear, bay rhythm, tower podium/notch/slot/shaft/shoulders, tower corners and top), components
(lintel, cornice, door, surround, stoop, shops, signs and awnings, string courses, piers, spandrels and portal, glazing
pattern, blinds, air conditioners, fire escape, tower facade, lobby columns and doors), colours, and small changes to bay width, window size and storey heights.
`color_seed` picks the palette alone, so a run of identical row houses (one `seed`)
can differ in paint. The options and their odds per archetype are data in `styles.py`; `pick_variants` in
`plan.py` draws each from a random stream of its own (`core/streams.py`), so the same seed gives
unrelated buildings in different archetypes, a style that gets one option more changes that choice
alone, and an extra storey leaves the blinds of the windows below it as they were.

`blender -b --factory-startup -P families/buildings/tools/examples.py` renders the
example set (three per archetype) into `out/buildings/examples/`. Variety is a property of the street, so
judge it there. Seeds of one archetype side by side:

```sh
blender -b --factory-startup -P families/buildings/tools/lineup.py -- \
    --archetype tenement --count 6 --width 9 --depth 16 --floors 5 --out lineup.png
```

A mixed street on lots (a corner building at each end, a run of one seed with
different colour seeds), from pavement and from rooftop height, and a skyline of
deco and glass towers:

```sh
blender -b --factory-startup -P families/buildings/tools/street.py -- --out street.png   # street_pavement.png, street_roof.png
blender -b --factory-startup -P families/buildings/tools/street.py -- --mode skyline --out skyline.png
blender -b --factory-startup -P families/buildings/tools/street.py -- --mode roofs --out roofs.png       # a dozen neighbours: roofs_level.png, roofs_air.png
```

## Previews

640x480, 24 samples. What draws them, and what `--engine` and `--preview-device` choose, is in
the root README (*EEVEE draws the pictures*).

## Add-on

Symlink `families/buildings/addon.py` into Blender's add-ons directory and enable
"City Gen" (a symlink, not a copy: the add-on follows it back to the repository to find
`core/` and the family):

```sh
ln -s "$PWD/families/buildings/addon.py" ~/.config/blender/5.2/scripts/addons/city_gen.py
```

The panel is in the 3D Viewport sidebar under **City Gen**. Picking an archetype fills in its typical size. Generate
builds into a new collection; Export GLB writes every City Gen object in the scene.

## Tests

```sh
make test-pure T=tests/pure_buildings.py   # the plans and the seed sweep, without Blender
make test-pure T=tests/pure_glass_towers.py   # the same for the glass tower
make test-pure T=tests/pure_deco.py           # and for the deco tower
make test-pure T=tests/pure_street.py         # shops, awnings, doors, stoops and cornices of the row styles
make test-pure T=tests/pure_roofs.py          # rooftops and side walls: every form of every part on every size of roof
python3 -m tests.pure_deco 3000            # by hand: that many drawn specs, on every core (or pure_glass_towers, pure_street)
make test-pure T=tests/pure_buildings_levels.py   # every level of detail, over seeds, options and small lots
make test T=tests/test_buildings.py        # the built meshes, the GLB, previews, the add-on
make test T=tests/test_buildings_levels.py # whole buildings at every level, the largest lots too
```

Covers plan determinism, spec validation, door placement, silhouette variety of the
towers and trim variety of the row styles, the same seed differing between archetypes, the brownstone
stoop, lobby entrances, box normals, footprint, closed solids (Facade, Base, Curtain),
shared materials, build determinism, a time budget, GLB
structure (UVs, vertex colours, double-sided metal), the plan sidecar, and previews on
both devices. The rules (`rules/`) also run on every building the command line makes, which refuses one that
breaks any. The lot rules each have a test: no geometry past the plane of a face that
is not `full`, projection inside the allowance, no trim on such faces, no openings on
`blank` faces, openings on the bay grid with each tier's grid nested in the one below,
no projecting or recessed bays on row styles, `color_seed` changing paint only, fire
escape placement and open railings, modelled windows inside their openings, glass tower module fit, variety and shared modules (more
storeys add fewer triangles than module cells, or than one quad a cell where corners are cut),
glass tower parts that stand on something and keep to their wall, usable doors, two materials
never in one plane where they overlap and `variants` that match the parts (`glass_problem`), a floor
line at every storey, deco piers past the parapet, windows with nothing in front of them and an opening each (`deco_problem`), the street side of the row
styles (`street_problem`: held up, no two kinds of part through each other, no two faces of a front's parts over each other in one plane, of one material or two (but a fire escape's bars, and the windows over the second storey that no moulding passes), a door in every shop, no slit windows, the stoop's
footprint as the sidecar gives it, doors usable, steps climbable, awnings over head height, no open
end, `variants` that match), the roof (`roof_problem`, `side_wall_problem`: parts that stand on it, clear of the parapets and of each
other, tall ones back from the street, listed as built, side parapets without a gap), openings that do not meet behind a corner, swept rings that close and face out, each archetype's largest spec under its
triangle ceiling, and neighbouring lots not intersecting. The add-on registers, generates a
building and unregisters. Preview images go to `tests/out/`.

## Layout

Paths are relative to `families/buildings/`; shared code is in the repository's `core/`.

- `styles.py` archetype rules as data (an archetype with a structure that exists is an entry; a new
  structure gets modules of its own, as the towers have)
- `spec.py` user parameters (including face levels and colour seed) and validation
- `plan.py` pure-Python geometry plan: seeded choices, bay grids, tiers, openings, JSON summary
- `variants.py` the seeded choices, as they are in the sidecar
- `shopfront.py`, `doors.py`, `stoop.py`, `cornice.py` the street side of a row building: shops with signs and awnings, street doors and surrounds, steps, cornices and courses
- `roof/` a module per kind of part on a roof (`tank.py`, `bulkhead.py`, `chimney.py`, `light.py`, `plant.py`), and `place.py`,
  which chooses them and finds each a free spot
- `side_wall.py` the parapet and relief of a blank side
- `art.py` blocks and mouldings placed on a wall
- `face.py` what the plan is made of (openings, bays, boxes, quads, solids, rooftop parts) and how a part is placed on a face
- `deco.py` the deco tower: bay grid, massing, tiers, windows
- `deco_wall.py` its walls: shapes on the bay grid, piers, spandrels, parapets, finials (`clad`)
- `deco_entrance.py`, `deco_crown.py` its portal and its top
- `detail.py` how a plan keeps what drew its parts, and has them drawn coarser: a `Detail` for each role, and what goes flat, plainer or together
- `grid.py` bay grids, and the setback footprints of the glass tower on them
- `tower.py` the glass tower: massing, tiers, plant floors
- `curtain.py` what its walls carry: mullions, fins, louvres (`CURTAINS`)
- `lobby.py`, `tower_top.py` its ground floor and its top
- `outline.py` a tower's plan as a ring of walls, and profiles swept along them with mitred corners
- `windows.py` a frame with one pane, and the stone dressing around a window
- `glazing.py` the modelled windows: one function per glazing pattern, blinds, air conditioners
- `fire_escape.py` platforms, railings, stairs and the drop ladder
- `fittings.py` what stands out of a row building's walls, read off its parts for the sidecar
- `measured.py` what real buildings have of a number (`SPANS`) and the same read off a plan; the seed sweeps
  hold one to the other. `REFERENCES.md` has the buildings, the laws and their sources, and the known differences
- `rules/` what every plan is held to, a module per layout (`street.py`, `glass.py`, `deco.py`) on
  top of the ones for all (`lot.py`, `planes.py`) and of the roof's (`roof.py`). A new kind of part on a row building names in
  `street.JOINED` what it may be joined with, as any two others may not run through each other, and in
  `street.HELD` what it hangs on or stands on, as no part may float
- `build.py` the only module that builds geometry with bpy (boxes and UVs come from `core/`)
- `__init__.py` the family's CLI options, `generate` and `validate` for `tools/generate.py`
- `addon.py` add-on registration, panel and operators
- `tools/` `lineup.py` (seeds side by side), `street.py` (street, skyline and roofs), `examples.py`
- GLB and sidecar export, triangle counts and preview renders are in `core/export.py` and
  `core/preview.py`; one building from the command line is the repository's `tools/generate.py`
