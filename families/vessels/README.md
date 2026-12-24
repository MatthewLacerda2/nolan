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
| `mug` | tall cup with a handle | 8.3-11.5 cm | 7.5-9.2 cm | 250-600 ml | ceramic, metal, glass, plastic |
| `teacup` | wide and shallow on a foot, small handle, usually a saucer | 5-6.8 cm | 8.5-10.5 cm | 150-320 ml | ceramic |
| `espresso` | small, thick-walled, small handle, often a saucer | 5-6.4 cm | 5.6-6.6 cm | 60-140 ml | ceramic |
| `tumbler` | handleless glass on a heavy base, rocks glass to highball | 8.3-15.5 cm | 6.6-8.8 cm | 200-560 ml | glass, plastic |
| `goblet` | bowl on a stem and foot: a wine glass or a metal chalice | 15-23 cm | 5.8-8.5 cm | 120-650 ml | glass, metal |
| `beaker` | straight handleless cup | 8.5-12 cm | 7-8.6 cm | 220-520 ml | ceramic, metal, plastic |

Within a form the seed picks the structure first, then the sizes:

- **wall**: `straight`, `tapered`, `wide_base`, `flared`, `bellied`, `tulip`, `bowl` (cups);
  `u`, `tulip`, `flute`, `coupe` (goblet bowls);
- **foot**: `flat`, `ring` (a recessed foot ring), `pedestal` (a teacup's foot), `stem`
  (a goblet's stem and foot, `plain` or with a `knop`);
- **rim**: `plain` (half-round), `rolled` (a bead), `flared` (a lip turned out);
- **handle**: `ear`, `d`, `loop`, `angular`, or none;
- **saucer** or not, for the forms that have one;
- **material**: ceramic, glass, metal or plastic, each with its own wall thickness per
  form, thinnest rim (a form row thinner than its material holds raises on import), edge
  rounding and palette;
- **colours** (`--color-seed` picks them alone): solid, two-tone (a white or cream
  inside), a rim band, or a bare clay foot.

The sizes are drawn from the form's ranges and then scaled, if needed, so the cup holds
what a real one of its form holds (the capacity column above, brim-full, computed from the
inner profile). The kind's two triangle counts are in `kinds.py`: `triangle_suggestion`,
the median over 24 seeds, and `triangle_ceiling`, five times that, which the tests hold
for every form with every handle and a saucer.

## Headless generation

```sh
blender -b --factory-startup -P tools/generate.py -- vessels --kind cup --seed 3 \
    --out out/vessels/cup_3.glb --preview out/vessels/cup_3.png
blender -b --factory-startup -P tools/generate.py -- vessels --kind cup --count 100 \
    --out-dir out/vessels/cups
```

Options after `vessels`: `--kind`, `--form`, `--material`, `--handle`, `--saucer yes|no`,
`--color-seed`, plus the options common to every family. An override the form does not
take is refused (`--form tumbler --handle ear`); without `--form`, the seed picks among the
forms an override fits (`--handle d` gives a mug). In Python:
`VesselSpec(kind, seed, color_seed=None, form=None, material=None, handle=None, saucer=None)`.

## Output

Metres, Z up, the cup stands on z = 0 on its axis. The revolve's seam faces +Y (the back),
so **the handle is on +X**; the front (-Y) is where a print would go.

Objects: `Cup`, one closed mesh: the handle is joined to the body by Blender's boolean
union (the MANIFOLD solver) and the seam is bevelled into a small fillet, and the handle
widens into the wall like a trumpet's bell, so the join reads as moulded. With a saucer,
`Saucer` is its own object, origin at its centre on z = 0, and the cup stands on it: its
origin (on the axis at its underside) is at `rest_height`. The inside of the cup is
modelled (it is seen); glass is an opaque surface, as everywhere in Nolan.

Materials are shared per role, `Vessel_ceramic`, `Vessel_glass`, `Vessel_metal`,
`Vessel_plastic`, with the cup's colours in the corner colour attribute `COLOR_0`.
UVs: one `UVMap` in metres, around and along the profile and along the handle. Every object
carries `vessel_gen`, `vessel_gen_kind`, `vessel_gen_form` and `vessel_gen_seed` custom
properties.

The sidecar (`plan_to_dict` in `plan.py`) holds the spec, the `form`, the `variants` the
seed chose, the `material`, the `parts` present (`body`, `handle`, `saucer`),
`dimensions` (height, rim and widest diameter, resting radius, width with the handle,
wall and rim thickness, the inner floor's height), `capacity_ml` (brim-full),
`resting_radius` (the ring or disc it stands on), `rest_height`, `handle` (side `+x`,
style, where it meets the wall, its reach and section) or null, `saucer` (diameter,
height, the flat the cup stands on, `rest_height`) or null, and the colours.

## Files

- `kinds.py` kinds, forms and materials as data
- `spec.py` `VesselSpec`, validated on construction
- `plan.py` spec to profile, handle, saucer and sidecar; pure Python
- `profile.py` the cross-section and the rules of its wall, and the solid it turns into; pure
  Python
- `path.py` the line a handle follows; pure Python
- `rules.py` what every plan is held to, in the sweep and on each one the command line makes
- `build.py` the Blender objects: boolean union, seam bevel, materials
