# Vessels

**Cups**, spun around an axis from a profile (`profile.py`), **planters**, the pots that plants grow
in, spun or carried round a square, and **vases** for cut flowers; bottles and bowls are later kinds beside them. This is
the `vessels` family of Nolan (see the top-level `README.md`); it follows the same rules
as the others (`families/buildings/ARCHITECTURE.md`): simple, proven techniques, look at
the renders. Commands below run from the repository root.

## Kinds and forms

A **kind** is what a game asks for; its **forms** are the archetypes a seed picks among,
each a row of data with its own dimension ranges, structural options and odds: a cup's in `kinds.py`
(`FORMS`), a planter's in `pots.py` (`PLANTERS`), a vase's in `vases.py` (`VASES`). A new form is a new row; a new kind is a row of
`KINDS` with its table of forms and the recipe that makes them (`recipes.py`).

| kind | forms (seed picks; `--form` forces one) |
|------|-----------------------------------------|
| `cup` | `mug`, `teacup`, `espresso`, `tumbler`, `goblet`, `beaker` |
| `planter` | `classic`, `cylinder`, `bowl`, `jar`, `urn`, `tub`, `trough` |
| `vase` | `bottle`, `cylinder`, `trumpet`, `bellied`, `jug`, `bud`, `footed` |

## Cups

| form | What it is | Height (drawn) | Rim (drawn) | Brim-full | Materials |
|------|------------|--------|-----|-----------|-----------|
| `mug` | tall cup with a handle | 8.3-11.5 cm | 7.5-9.5 cm | 250-600 ml | ceramic, metal, glass, plastic |
| `teacup` | wide and shallow on a foot, small handle, usually a saucer | 5.6-7.6 cm | 8.2-10.5 cm | 150-340 ml | ceramic |
| `espresso` | small, thick-walled, small handle, often a saucer | 4.6-8 cm | 5.3-7 cm | 60-140 ml | ceramic |
| `tumbler` | handleless glass on a thick base, rocks glass to highball | 7.5-16 cm | 7-9 cm | 160-560 ml | glass, plastic |
| `goblet` | bowl on a stem and foot: a wine glass, a flute, a coupe or a metal chalice | 15.5-23.2 cm | 5-8.3 cm, by its bowl | 120-600 ml | glass, metal |
| `beaker` | handleless cup | 8.5-12 cm | 7-8.8 cm | 220-520 ml | ceramic, metal, plastic |

Within a form the seed picks the structure first, then the sizes:

- **wall**: `straight`, `tapered`, `rounded` (upright, turning in to the foot), `flared`,
  `bellied`, `tulip`, `bowl`; a goblet's bowl is `u`, `tulip`, `balloon`, `flute` or `coupe`,
  each with its own proportions (`BOWLS`);
- **feature**, what the wall carries: `waist`, `step`, `bands` and `grooves`, turned with it, or
  `facets`, `flutes`, `ribs` and `swirl`, cut into its outside from the
  ground up, so the cup stands on a polygon or a scalloped edge. Every tumbler and beaker has one;
  a cup with a handle may have a turned one, or `none`;
- **foot**: `flat`, `ring` (a recessed foot ring), `set_in` (a narrower ring under a wall that
  turns in to it), `heavy` (a tumbler's thick base, wider than its wall;
  never with a cut), `pedestal` (a
  teacup's foot), `stem` (a goblet's stem and foot: `plain`, with a `knop`, a `collar`
  under the bowl, or a `baluster` swelling as it rises);
- **rim**: `plain` (half-round), `cut` (flat, its edges just broken), `rolled` (a bead),
  `flared` (a lip turned out);
- **handle**: `ear`, `d`, `loop`, `angular`, or none;
- **saucer** or not, for the forms that have one;
- **material**: ceramic, glass, metal or plastic, each with its own wall thickness per
  form, rim (glass 1.0 to 1.5 mm; a form row thinner than its material holds raises on
  import), edge rounding and palette;
- **colours** (`--color-seed` picks them alone): solid, two-tone (a white or cream
  inside), a rim band (3 to 6.5 mm tall, or the whole bead of a rolled rim), or a bare clay foot.

The sizes are drawn from the form's ranges and then scaled, if needed, so the cup holds
what a real one of its form holds (the capacity column above, brim-full, computed from the
inner profile). **Its proportions are those of real ones**: `REFERENCES.md` lists the
products measured and what is judged by eye, `ratios.py` holds the spans, and a cup outside
them is refused like one with a floating part. The kind's two triangle counts are in
`kinds.py`: `triangle_suggestion`, about the median seed, and `triangle_ceiling`, five
times that, which the tests hold for every form with every handle, every feature and a saucer.

**Glass is opaque, so it reads as glass by form and reflection**: a thin rim, a thick base, a
stem that swells into bowl and foot, a near-mirror surface and a palette darker than clear
glass, as reflections drown on a pale body.

## Planters

One size leads, the **opening's width**, as nurseries sell pots by; the rest are shares of it or of the
rim (`pots.py`), held to real proportions (each form's `spans`, `REFERENCES.md`).

| form | What it is | Opening | Materials |
|------|------------|---------|-----------|
| `classic` | tapered flowerpot under a thick rim, often in a drain saucer | 10-60 cm | terracotta, ceramic, concrete |
| `cylinder` | straight-sided, round or with six or eight flat faces, also on legs or in a stand | 11-52 cm | ceramic, concrete, coated, metal, terracotta |
| `bowl` | low and wide, on a foot, a pedestal, legs or a stand | 24-60 cm | concrete, ceramic, terracotta, coated |
| `jar` | bellied, drawn in to its mouth | 12-42 cm | ceramic, terracotta |
| `urn` | classical, on a turned pedestal and a square plinth | 24-55 cm | concrete, coated, terracotta |
| `tub` | square: boarded, with or without corner posts, or cast or folded | 28-60 cm | wood, concrete, coated, metal |
| `trough` | a long window box, 2.4 to 5.2 times as long as deep | 40-120 cm long | wood, terracotta, concrete, coated, metal |

The seed picks the wall (`SHAPES`), what it **stands on** (`flat`, `ring`, `plinth`, `feet`, `pedestal`,
`legs`, `stand`), its **rim** (`plain`, `square`, `collar`, `rolled`, `lip`) and its **feature**: turned
`bands` or `grooves`, `flutes` or `ribs` that run up the wall, and in wood `boards`, `slats` or
`panels`, with corner posts under a `ball`, a `pyramid` or nothing. `coated` is painted metal or cast iron,
`concrete` also cast stone and fibre cement.

**One cross-section, two ways to make it solid.** `section.py` draws foot, wall, rim and inside; `footprint.py`
turns it, or carries it round a square, a long box or a polygon, so all share rims, feet and materials.
`trim.py` puts on what is neither: woodwork, plinth, feet, stand.

**No soil and no plant are made.** The inside is modelled to 3.3 cm under the soil's height and closed there,
so an empty planter looks filled up inside. A game sizes its plant and its soil to the sidecar's `opening`.

## Vases

Made as planters are (`section.py`, `footprint.py`), but led by their **height**: the widest is a share of it, and
mouth, foot and wall are shares of the widest (`vases.py`).

| form | What it is | Height | Wall shapes |
|------|------------|--------|-------------|
| `bottle` | a body under a long narrow neck | 16-40 cm | `flask`, `mallet`, `pear`, `gourd` |
| `cylinder` | straight-sided, round, square or with six or eight flat faces | 12-36 cm | `straight`, `leaning`, `keg` |
| `trumpet` | narrow low down, opening to a wide mouth | 16-40 cm | `flare`, `lily`, `gu` |
| `bellied` | a full body under a short neck, also square or eight-sided | 12-36 cm | `meiping`, `ovoid`, `orb`, `baluster` |
| `jug` | a wide neck, and a handle from it to the belly (`ear`, `d`, `loop`) | 16-32 cm | `pitcher`, `churn`, `ewer` |
| `bud` | small, its mouth for a stem or two | 10-20 cm | `cone`, `drop`, `pebble`, `column` |
| `footed` | a cup or a bell on a turned pedestal | 15-36 cm | `chalice`, `campana`, `krater`, `thistle` |

Materials are `ceramic`, `stoneware`, `porcelain`, `glass` (clear and tinted) and `metal`, with odds for each form.
**The inside goes down to the base**, 1.1 to 2.4 cm thick in glass and thinner in the others. That is over the foot: a
`ring` or a `plinth` is solid and adds up to 1.4 cm under it, and a pedestal is solid all the way up. The jug's handle is
planned and joined by the cups' own `handle.py` and `join.py`. **A vase does not tip**: an empty one that leans less than
8 degrees before it falls is refused (`pot_rules.tips_at`).

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- vessels --kind cup --seed 3 \
    --out out/vessels/cup_3.glb --preview out/vessels/cup_3.png
blender -b --factory-startup -P tools/generate.py -- vessels --kind cup --count 100 \
    --out-dir out/vessels/cups
blender -b --factory-startup -P tools/generate.py -- vessels --kind planter --form tub --material wood \
    --count 12 --out-dir out/vessels/tubs
blender -b --factory-startup -P tools/generate.py -- vessels --kind vase --count 100 --out-dir out/vessels/vases
```

Options after `vessels`: `--kind`, `--form`, `--material`, `--handle`, `--saucer yes|no`,
`--feature`, `--color-seed`, plus the options common to every family. An override the form does not
take is refused (`--form tumbler --handle ear`); without `--form`, the seed picks among the
forms an override fits (`--handle d` gives a mug). In Python:
`VesselSpec(kind, seed, color_seed=None, form=None, material=None, handle=None, saucer=None, feature=None)`.

## Levels of detail

`--lod 0 1 2` makes three (the repository's README, *Levels of detail*). `coarser.py` makes a body whole at fewer columns, then leaves out the
rows, and on flat sides the columns, that make no difference at the object's size, so what stays stands where it did: the rim's top, the foot on
the ground, the inner floor's edge, the rows a handle joins between and those where a colour ends always do. The two faces of a wall keep
0.3 of its thickness between them. What a level makes of the rest: handles, legs and finials have fewer sides and rings, flutes and ribs
fewer points across (a deep one keeps enough to stay round), boards, posts, plinths and feet lose their broken edges, and bands and grooves go, all of a wall's
together, once they are lower than the slack. Where a flat run ends, and where a cut or a rib does, stays. A corner whose round is gone shades
hard. Each kind's suggestions are in `kinds.py`: `coarser_suggestions`, about a third of level 0 and an eighth.

## Output

**A planter** stands on z = 0 on its axis, its front to -Y, a trough along X. Objects: `Planter`, with its
feet, plinth or woodwork as closed pieces of the one mesh, its origin at its underside; `Saucer` or `Stand`
under it, on z = 0. Materials are `Vessel_<material>`: a stand's is wood or coated.
Its sidecar has the cup's `spec`, `form`, `variants`, `material`, `parts`, `rest_height` and `colors`, and:

- `opening`: `shape` (`round`, `square` or `long`), `width` (along X) and `depth` (along Y) of the inside at the
  soil's height, `height` of the soil and `floor`, where the inside is closed, both over the ground, and `mouth`, the narrowest place from the
  soil to the top, across the depth: a jar or a globe closes in over its soil, and a rolled rim's bead stands in a little. A pot with
  six or eight flat faces is `round`: its `width` is the round that fits in it, from flat to flat. In a tub or a
  trough with corner posts (`variants.posts`) the opening is the whole box, and the posts stand up to 2.8 cm into
  its corners;
- `dimensions`: `height`, `width` and `depth` of it all, saucer and stand included; `pot_height`, `rim_width`,
  `base_width` and `max_width` of the pot alone, across its depth; `wall`;
- `saucer` (`width`, `depth`, `height`, `rest_height`) or null, `stand` (`material`, `legs`, `height`) or null.

**A vase** is one object, `Vase`, its origin at its underside, its handle on +X. Its sidecar is a planter's, `saucer`
and `stand` null, with `variants.handle` and:

- `opening`: `width` and `depth` of the mouth, `height` where they are measured, just under the brim, `floor`, where the
  inside ends, and `neck`, the narrowest width on the way down that widens again under it, with its `neck_height`. Both
  are null where the mouth is as narrow (within 1 mm) and where the inside only tapers to its base. A stem reaches from
  `floor` through the mouth;
- `handle` as a cup's, or null.

**A cup**: metres, Z up, the cup stands on z = 0 on its axis. The revolve's seam faces +Y (the back),
so **the handle is on +X**; the front (-Y) is where a print would go.

Objects: `Cup`, one closed mesh. The handle keeps its section through every bend, spreads
near the wall (more at the top) and ends in a fillet on it; `join.py` leaves a patch out of the
body's grid there and stitches the handle's end into the gap, so the join is moulded and has no
slivers. Grooves fade out beside the handle's ends; bands keep clear of them where there is room.
A handle that leaves the fingers no room, or hangs in its saucer, is made wider, thinner or smaller
until it fits: a handle its form takes is never refused.
With a saucer, `Saucer` is its own object, origin at its centre on z = 0, and the cup stands on it: its
origin (on the axis at its underside) is at `rest_height`. The inside of the cup is
modelled (it is seen); glass is an opaque surface, as everywhere in Nolan.

Materials are shared per role (`SURFACES` in `kinds.py`), `Vessel_ceramic`, `Vessel_glass`, `Vessel_metal`,
`Vessel_plastic`, with the cup's colours in the corner colour attribute `COLOR_0`.
UVs: one `UVMap` in metres, around and along the profile and along the handle. Every object
carries `vessel_gen`, `vessel_gen_kind`, `vessel_gen_form` and `vessel_gen_seed` custom
properties (text for a seed of 2^31 or more).

The sidecar (`plan_to_dict` in `plan.py`) holds the spec, the `form`, the `variants` the
seed chose, the `material`, the `parts` present (`body`, `handle`, `saucer`),
`dimensions` (height, rim and widest diameter, resting radius, width with the handle,
wall and rim thickness, the inner floor's height), `capacity_ml` (brim-full),
`resting_radius` (the widest circle that touches the ground), `rest_height`, `handle` (side `+x`,
style, where it meets the wall, its reach and section) or null, `saucer` (diameter,
height, the flat the cup stands on, `rest_height`) or null, and the colours.

## Files

- `REFERENCES.md` the real cups, glasses and pots measured, with their sources
- `kinds.py` the kinds, the surfaces, and the forms, bowls and materials of cups, as data
- `recipes.py` what makes, checks and describes the vessels of each kind
- `ratios.py` the measured spans of each cup form's proportions, and the rule that holds them
- `spec.py` `VesselSpec`, validated on construction
- `structure.py` the choices a seed makes for a cup, before any size
- `body.py` foot, wall, rim and inside, to a profile; a goblet's foot, stem and bowl
- `relief.py` what a wall carries: turned features, and the cuts taken out of the solid
- `handle.py` a handle's line and the rings of its surface, on any round wall (`Held` is what it is planned for)
- `join.py` a round body and its handle as one mesh
- `plan.py` all of it in order, the saucer, the colours and the sidecar
- `profile.py` the cross-section and the rules of its wall, the solid it turns into, and `Line`, which reads a
  made wall at any height: what stands against one is measured with it, not with the profile's points
- `coarser.py` a body's solid at a coarser level of detail
- `path.py` the curves a handle's line is made of
- `rules.py` what every cup's plan is held to, in the sweep and on each one the command line makes
- `pots.py` the wall shapes, feet and rims of pots, and the forms and materials of planters, as data
- `vases.py` the forms and materials of vases, as data
- `pot_structure.py` the choices a seed makes for a pot
- `section.py` a pot's cross-section; `footprint.py` what it is carried round, its flutes and ribs
- `trim.py` woodwork, plinths, feet and stands
- `pot.py` a pot's plan: all of these in order, the handle, the saucer, the opening, the colours and the sidecar
- `pot_rules.py` what every pot's plan is held to
- `build.py` the Blender objects and materials; the only module that needs Blender
