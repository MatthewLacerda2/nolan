# Review 1: what to change and how

Planning only. Follows `ARCHITECTURE.md`: simple parametric rules, no grammar system,
no new framework. Everything below fits the existing split (`styles.py` data,
`plan.py` boxes, `build.py` Blender).

## Findings this plan answers

Measured on the current code (Blender 5.2, six seeds per archetype side by side):

- Within an archetype every seed has the same silhouette; variation is only in small
  trim, so a row of six reads as one building repeated.
- Brownstone and tenement are nearly the same building.
- Seed N picks the same window/lintel/cornice/door for every archetype.
- Window frames are 50–70% of all triangles (16-floor tower: 64k tris, 33k in frames).
- Cornices overhang the side walls, so buildings placed wall to wall intersect.
- Each building creates seven new materials, so nothing is shared across a city.
- Entrances do not scale: a 16-storey tower has a 1.1 m row-house door.
- The rear facade is a copy of the front.

## Out of scope for now

Decided by the owner: no fire escapes, no corner-lot / party-wall flags. Also left
out as "not part of the building itself": awnings, water towers, rooftop equipment,
signage beyond the existing sign band.

## Order of work

1. Seed fix and lighter windows (small, unblocks everything else)
2. Massing variety per archetype
3. Archetype identity (brownstone, tenement, storefront, deco)
4. Entrances that fit the building
5. Rear facade
6. Shared materials
7. Plan sidecar for the texture program
8. Housekeeping

---

## 1. Seed fix and lighter windows

**Seed coupling.** The variant generator is seeded with the seed alone. Mix the
archetype name into it so the same seed gives unrelated choices per archetype. Use
one random stream per concern (variants, colours, massing) so adding a new choice
later does not reshuffle existing buildings more than necessary.

**Window geometry.** Glazing bars are texture detail, since textures come from
another program. Reduce a window to: the recessed hole, one frame ring, one glass
quad. Build frame and glass as open faces (only what is visible) instead of closed
boxes. Keep the glazing pattern as a *choice* in the plan and expose it as data
(see section 7) so the texture program can draw the bars. Same treatment for trim
pieces that sit against the wall: drop the hidden back face.

Target: roughly a third of today's triangle count, and a test that asserts a
per-window triangle budget so it does not creep back.

## 2. Massing variety per archetype

The biggest visual gain. All still axis-aligned boxes; what changes is that the seed
picks among a few massing options instead of only one.

- **Height and width come from the spec, so vary the profile instead.** Options the
  seed can pick, per style: a projecting central or side bay running some or all
  storeys (a shallow box added to the front, with its own windows); a recessed
  central bay; a taller ground storey or a shorter attic storey with smaller windows;
  a parapet that is raised over the centre or stepped at the ends.
- **Roof bulkhead.** A stair bulkhead box on the roof (part of the building, unlike
  rooftop equipment). Position and size seeded; present on most walk-ups.
- **Bay rhythm.** Today every bay is identical. Allow a few rhythms: uniform, wider
  centre bay, paired windows in the outer bays, a narrower door bay. Implement as a
  list of bay widths that sums to the facade width, chosen from a short per-style
  list of patterns valid for that bay count.
- **Window size by storey.** Let window height shrink slightly towards the top and
  let the parlor/second storey be tallest, as a per-style rule with a small seeded
  amount.

How: add a small `Massing` choice set next to `Variants` in `plan.py`, with the
allowed options listed per style in `styles.py`. Projecting bays are extra tiers
with their own cutters, so the existing boolean path handles them unchanged. Extend
the existing "seed changes geometry" test to also require that silhouettes (the set
of tier boxes) differ across seeds, not only trim.

## 3. Archetype identity

Each archetype needs two or three features the others never have.

- **Brownstone.** Entrance on the parlor floor, reached by a tall stoop (base height
  near a full half-storey, more steps, side walls on the stoop). Door in a side bay,
  not the centre. Garden-level windows in the base, under the stoop level. Tallest
  windows on the parlor floor. Heavy projecting cornice with brackets. Usually three
  bays whatever the width, so clamp the bay count for this style.
- **Tenement.** Wider than a brownstone, flat front, entrance at street level in the
  centre with a small surround, strong bracketed cornice, more storeys by default.
  Optionally a ground-floor shop either side of the door as a seeded option.
- **Storefront.** Ground floor reads as shop: continuous glazing between piers, a
  low stall riser under the glass, a recessed shop door per shop, and a separate
  narrow door at one end for the upper floors. Fascia band above. Upper floors with
  wider, loft-like windows.
- **Deco setback.** Vertical emphasis: continuous piers as the default, with
  recessed spandrel panels between windows instead of string courses. A base two
  storeys tall in stone. Setbacks that are not always the same on all four sides
  (front and sides step, rear stays flat, as a seeded option) and whose heights are
  jittered by the seed. A crown: a smaller top tier with taller openings or a
  stepped parapet block.

How: these are per-style booleans and numbers in `styles.py` plus a few small
planner functions (`_stoop`, `_crown`, `_spandrels`, `_brackets`). No shared
abstraction beyond what exists; if a rule is used by one style, it can be a plain
`if` on a style field.

## 4. Entrances that fit the building

Replace the single fixed door size with an entrance type chosen per style and scaled
to the building: row-house door, tenement door with surround, lobby entrance (wide,
double-height opening with glazed doors and a canopy slab) for anything above a
storey threshold, and shop door. The entrance decides how many bays it occupies, and
the bay layout from section 2 reserves that width, so the door no longer sits in a
leftover blank panel.

## 5. Rear facade

Give the rear its own simpler treatment: plain openings with a sill only, no
cornice, no string courses, no entrance surround, optionally fewer bays. One
per-face "dressing level" value (full / plain) read by the existing dressing
function is enough.

Related fix without adding a flag: styles that have no side windows are row
buildings, so their cornice and courses should stop at the front and rear planes
instead of wrapping the sides. That removes the intersection between neighbours.

## 6. Shared materials

Create each `CityGen_<role>` material once and reuse it if it already exists, so a
scene of many buildings has one material per role. Move the per-building colour out
of the material into a vertex colour attribute (exported in the GLB) that the
material multiplies in. The texture program or engine can then tint per building
while batching by material. Keep the roof as a second slot on the facade as now.

## 7. Plan sidecar for the texture program

Write a JSON file next to the GLB (same name, `.json`) with what the planner already
knows: spec, seed, palette per role, chosen variants (glazing pattern, lintel,
cornice, entrance type), storey heights, and the list of openings with face,
position and size. The texture program then knows where windows are and which
glazing bars to draw without reading the mesh. It is a dump of the frozen `Plan`
dataclasses, plus a version number.

## 8. Housekeeping

- Regenerate `out/`: the GLBs there predate the `Frame` and `Base` objects.
- Fix stale docstrings (`build.py` says four objects, `spec.py` says the seed only
  picks colours).
- The add-on's Export finds objects by name prefix; tag generated objects with a
  custom property instead and select by that.
- Add a lineup tool: N seeds of one archetype side by side at street-level camera
  height. It is the fastest way to judge variety and should be the render that gets
  inspected after each step above.
- Add a triangle-count report to `tools/generate.py` output.

## How to judge each step

After every step, render the lineup for all four archetypes and check: can the six
buildings be told apart at a glance, and can the archetype be named without the
colour? Keep the existing tests green (determinism, watertight meshes, UVs, GLB
structure) and add one test per new guarantee: silhouettes differ across seeds,
per-window triangle budget, no geometry beyond the side planes for row styles,
materials are shared across two buildings in one scene.
