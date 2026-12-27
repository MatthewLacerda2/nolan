# Vessels

Things spun around an axis, built from a profile (`profile.py`): the family is
piloted on one kind, **cups**; vases, bottles and bowls are later kinds beside it. This is
the `vessels` family of Nolan (see the top-level `README.md`); it follows the same rules
as the others (`families/buildings/ARCHITECTURE.md`): simple, proven techniques, look at
the renders. Commands below run from the repository root.

## Kinds and forms

A **kind** is what a game asks for; its **forms** are the archetypes a seed picks among,
each a row of data in `kinds.py` (`FORMS`) with its own dimension ranges, structural
options and odds. A new form is a new row; a new kind is a row of `KINDS` naming its forms.

| kind | forms (seed picks; `--form` forces one) |
|------|-----------------------------------------|
| `cup` | `mug`, `teacup`, `espresso`, `tumbler`, `goblet`, `beaker` |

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

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- vessels --kind cup --seed 3 \
    --out out/vessels/cup_3.glb --preview out/vessels/cup_3.png
blender -b --factory-startup -P tools/generate.py -- vessels --kind cup --count 100 \
    --out-dir out/vessels/cups
```

Options after `vessels`: `--kind`, `--form`, `--material`, `--handle`, `--saucer yes|no`,
`--feature`, `--color-seed`, plus the options common to every family. An override the form does not
take is refused (`--form tumbler --handle ear`); without `--form`, the seed picks among the
forms an override fits (`--handle d` gives a mug). In Python:
`VesselSpec(kind, seed, color_seed=None, form=None, material=None, handle=None, saucer=None, feature=None)`.

## Output

Metres, Z up, the cup stands on z = 0 on its axis. The revolve's seam faces +Y (the back),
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

Materials are shared per role, `Vessel_ceramic`, `Vessel_glass`, `Vessel_metal`,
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

- `REFERENCES.md` the real cups and glasses measured, with their sources
- `kinds.py` kinds, forms, bowls and materials as data
- `ratios.py` the measured spans of each form's proportions, and the rule that holds them
- `spec.py` `VesselSpec`, validated on construction
- `structure.py` the choices a seed makes, before any size
- `body.py` foot, wall, rim and inside, to a profile; a goblet's foot, stem and bowl
- `relief.py` what a wall carries: turned features, and the cuts taken out of the solid
- `handle.py` the handle's line and the rings of its surface
- `join.py` body and handle as one mesh
- `plan.py` all of it in order, the saucer, the colours and the sidecar
- `profile.py` the cross-section and the rules of its wall, and the solid it turns into
- `path.py` the curves a handle's line is made of
- `rules.py` what every plan is held to, in the sweep and on each one the command line makes
- `build.py` the Blender objects and materials; the only module that needs Blender
