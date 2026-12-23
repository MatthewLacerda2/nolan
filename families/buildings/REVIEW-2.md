# Review 2: what to change and how

Planning only. Follows `ARCHITECTURE.md` and builds on `REVIEW-1.md`: simple
parametric rules, no grammar system, no new framework. Everything below fits the
existing split (`styles.py` data, `plan.py` boxes, `build.py` Blender).

## Basis

This review is based on three single renders (one brownstone, one storefront, one
tenement) and on the owner's decisions after seeing them. The findings were then
checked against the code by reading it, not by new renders or measurements. Where a
finding says "looks like", confirm it on a lineup render before fixing it.

## Findings this plan answers

- **Tenement reads as the wrong city.** It has projecting side bays three storeys
  tall with their own caps. NYC tenements are flat-fronted (Review 1, section 3 says
  so). The massing options from Review 1 section 2 are being applied to row styles.
- **Some openings do not line up vertically.** There is already one bay layout per
  face, shared by every storey, so the problem is narrower than it looks:
  - Projecting bays lay out their own windows, so the windows above and inside a
    bay do not align (the tenement in the render). Section 1 removes these bays
    from row styles.
  - Setback tiers recompute their layout for their narrower width, so their bays do
    not sit over the bays below.
  - On the storefront the piers are on the same bay boundaries as the windows
    above. What looks off is probably the narrow door bay at one end. Confirm on a
    lineup.
- **Storefront upper floors are generic.** The windows are only slightly wider than
  on the other styles, not the loft windows Review 1 asked for.
- **Upper-floor door still sits in a blank panel** on the storefront (Review 1,
  section 4 was meant to remove this).
- **Per-seed silhouette variety is aimed at the wrong buildings.** Real row houses
  were built in runs of identical buildings. A street looks varied because
  archetypes, heights and colours are mixed, not because each row house has its own
  silhouette.
- **No modern buildings.** All four archetypes are pre-war masonry. The glass office
  buildings of Midtown and the Financial District are missing.
- **Every face is always built**, and the rear is always given openings, including
  faces a city layout will hide.

## Decisions changed since Review 1

Review 1 left these out by owner decision. They are now in:

- **Fire escapes** (section 6).
- **Per-face levels** (section 2). These replace the "corner-lot / party-wall flags"
  that were excluded, and also replace the single front/rear "dressing level" from
  Review 1 section 5.

- **Awnings**, over shops.

Still out: water towers, rooftop equipment, text on signs.

## Order of work

1. Massing allow-list per style
2. Per-face treatment levels
3. Lot guarantees
4. One bay grid per facade
5. Storefront fixes
6. Fire escapes
7. Glass tower archetype
8. Street lineup and tests

Section 1 is a few lines of data and fixes the most visible problem, so it goes
first. Sections 2 to 4 change the planner's foundations. Do them before adding the
new content in 6 and 7, so the new content is written once.

---

## 1. Massing allow-list per style

Review 1 section 2 stays, but each style lists which massing options it may use.
This is mostly an edit to the option lists in `styles.py`.

- **Brownstone:** no projecting or recessed box bays. Varies by storey count, stoop
  height, parlor-floor window height, lintel and cornice variant, colour.
- **Tenement:** flat front, always. Varies by storey count, bay rhythm, cornice,
  optional ground-floor shops, fire escape layout (section 6), roof bulkhead.
- **Storefront:** flat front. Varies by number of shops, raised or stepped parapet,
  bay rhythm, roof bulkhead.
- **Deco setback:** the full massing set. This is where silhouette variety belongs.
- **Glass tower:** its own massing set (section 7).

**Runs of identical row houses.** A city layout makes a run by reusing one seed. So
that a run can share its shape but not its paint, split the seed in the spec: `seed`
picks shape and components, and an optional `color_seed` picks the palette (default:
same as `seed`, so existing calls give the same result as now).

Change the "silhouettes differ across seeds" test from Review 1 to apply to the
tower styles only. For row styles, require that trim and storey layout differ.

## 2. Per-face treatment levels

Each of the four faces (front, rear, left, right) gets one of three levels in the
spec:

| Level | What is built | When to use |
|---|---|---|
| `full` | Openings, frames, trim, cornice, entrance | Street-facing faces |
| `plain` | Openings with a sill only, no trim or cornice | Rear yards, alleys |
| `blank` | A flat wall, no openings | Party walls, and any wall nobody looks at |

There is no level that leaves a face open. A flat wall is two triangles, so leaving
it out saves almost nothing, and it would make the solid open: the boolean window
cutting relies on closed solids, and it would need its own tests and a rule about
neighbour heights. The real saving is `blank` over `plain` or `full`, because the
openings and frames are most of the triangle count.

Rules:

- Defaults per style when the spec gives nothing: row styles are front `full`, rear
  `plain`, sides `blank` (what the code does today). Free-standing styles are `full`
  on all faces.
- A corner building is simply two adjacent faces set to `full`. No corner flag. The
  side face then needs a bay layout, windows and trim like the front; the entrance
  stays on the front.
- Cornices, string courses and parapet copings run along `full` faces only and stop
  flush at the edge of any face that is not `full`. Where two `full` faces meet, the
  cornice wraps the corner.
- `blank` faces skip the boolean cutters entirely.
- Roofs are always built. A swinging or flying camera sees them.

Write the level of each face into the sidecar JSON.

## 3. Lot guarantees

A city layout hands out lots. The spec keeps `width`, `depth` and `floors` exactly
as now: `width` is the lot width, `depth` is the building's depth, and the layout
chooses a depth shorter than the lot when it wants a rear yard. What this section
adds is two guarantees, enforced by tests:

- **Party planes are hard limits.** No geometry crosses the plane of a face that is
  not `full`, on any style.
- **`full` faces may project by a fixed allowance per style**, for stoops, cornices,
  canopies and fire escapes. Nothing else crosses the plane. This applies to every
  `full` face, so a corner building's street-side cornice is allowed.

The allowance is per style because the brownstone stoop runs 3.0 to 3.2 m out, while
the other styles need about 1.5 m. Real brownstones sit back from the lot line by
that much; the layout reads the allowance from the style data (and from the sidecar)
and places the building accordingly.

For reference, a typical Manhattan lot is about 7.6 m wide by 30.5 m deep (25 by
100 ft). Row houses are often narrower (5.5 to 7.6 m). Towers take several lots
merged.

## 4. One bay grid per facade

Each face already has one list of bays shared by every storey. Finish the job:

- Every opening is centred in a bay or in a run of whole bays. Paired windows are
  two windows inside one bay, not a different bay count.
- Ground-floor piers sit on bay boundaries. A shopfront spans whole bays.
- **Setbacks snap to the grid.** A setback tier keeps the grid of the tier below: it
  loses whole bays at each end, and its side inset is rounded to the nearest bay
  boundary. If rounding would leave less than one bay, the setback is skipped. The
  front and rear inset (depth) is not affected by the front face's grid, and snaps
  to the side faces' grid in the same way.
- Any projecting or recessed bay (tower styles only, after section 1) covers whole
  bays, uses the same grid for its own windows, and has its edges on bay
  boundaries, so no window can land on its corner.
- The entrance reserves whole bays (Review 1, section 4). If that still leaves a
  blank panel, the entrance type is too narrow for the bay: widen the surround to
  the bay or pick the next entrance type.

Test: on every face, every opening lies inside one bay or a run of whole bays, and
bay boundaries of every tier are a subset of the boundaries of the tier below.

## 5. Storefront fixes

- Upper windows are loft windows: wide, filling most of the bay, with a low sill.
  One per bay, or a wide triple in the centre as a seeded option.
- Ground floor follows section 4: piers on bay boundaries, shopfronts spanning whole
  bays.
- The upper-floor door takes one narrow end bay and its surround fills that bay.
- Give the fascia band real height (about 0.6 m) and a small projection so it reads
  as the divide between shop and upper floors.

## 6. Fire escapes

A kit of thin parts, repeated per storey. No curves, no real bars.

- **Platform:** a thin slab about 0.9 m deep, spanning one or two whole bays, at
  floor level of each storey from the second up.
- **Railing:** one open quad per side of the platform, about 0.9 m tall. The bars
  are texture detail, the same way glazing bars are.
- **Stair:** one inclined thin slab from each platform to the one above, alternating
  direction per storey.
- **Drop ladder:** a thin vertical box hanging from the lowest platform, stopping
  about 2.5 m above the pavement.
- **Brackets:** optional small boxes under each platform.

What this needs that the planner does not have yet:

- **A sloped part.** Everything today is an axis-aligned box. The stair is the first
  sloped shape: add one new part type, a quad given by its four corners, built
  directly by `build.py`. Keep it to that one type.
- **Two-sided faces.** Railings and stairs are single quads seen from both sides, so
  the `metal` material is exported as double-sided.
- **Previews.** Without the bar texture a railing renders as a solid panel. For
  previews only, give the `metal` material a partly transparent look so the escape
  reads as a frame, not a box.

Placement and rules:

- Tenement: on most seeds, on the front. Storefront: on some seeds. Brownstone,
  deco and glass tower: never.
- Seeded: which bays it covers, one-bay or two-bay platforms, stair direction.
- Platforms sit in front of windows, so the bays they cover come from the grid in
  section 4. Never over the entrance bay.
- Also allowed on a `plain` rear face. Never on a `blank` face.
- It uses the projection allowance from section 3.
- It is its own object (`Ironwork`) with its own shared material role (`metal`),
  and it is listed in the sidecar with platform positions and sizes.

Budget: about 60 triangles per storey, with a test.

## 7. Glass tower archetype

The missing modern building, and the cheapest one to generate. A curtain wall is a
regular grid on a box, so the wall needs no window cutting.

**Facade.** Each face is divided by the bay grid (section 4) horizontally and by
storey height vertically. The panel module is about 1.5 m wide, adjusted so a whole
number of modules fits each face. The wall itself is flat quads in a new material
role, `curtain` (the existing `glass` role is the dark window pane and stays as it
is). Mullions and spandrels are texture detail. UVs stay in metres like every other
mesh; the module width and storey height go into the sidecar so the texture program
can tile one panel per module.

**Facade variants** (seeded, per building):

- All glass: flat faces, nothing else.
- Spandrel bands: a thin horizontal band in a second material at each floor line.
- Ribbon windows: alternating solid and glass bands per storey, for the post-war
  office slab look.
- Vertical fins: shallow boxes on the bay boundaries running the full height.

**Massing options** (seeded, from this style's allow-list):

- Plain slab.
- Podium of two to five storeys with a narrower tower above.
- One or two setbacks near the top.
- A notched corner or a recessed vertical slot down one face.

The first three are stacked boxes, which the tier system already does. The notch and
the slot are not a rectangle: build them by subtracting one box from the tier with
the existing boolean, sized in whole modules. That is the only cutting this style
does.

**Other parts:**

- Ground floor: double-height glazed lobby with the lobby entrance from Review 1
  section 4 and a canopy slab.
- Crown: a mechanical storey taller than the others, with a solid or louvred band
  and a parapet.
- Floors: 20 to 60. Footprint: several merged lots. The spec limits (30 floors,
  40 m wide today) are raised, per style, to allow this.
- All four faces default to `full`.

Budget: the whole tower should come in under a few thousand triangles. Add a test.

## 8. Street lineup and tests

Variety is a property of the street, so judge it there.

- Add a street lineup tool next to the per-archetype lineup from Review 1: a run of
  mixed row styles placed wall to wall on lots, including a run of one seed with
  different colour seeds and a corner building at one end, rendered from pavement
  height and from rooftop height.
- Add a skyline lineup: several deco and glass towers side by side from a distance.

New tests, one per new guarantee:

- No geometry beyond the plane of any face that is not `full`, on every style.
- Projection from a `full` face stays inside the style's allowance.
- Trim never extends onto a face that is not `full`.
- `blank` faces contain no openings.
- Openings sit on the bay grid, and each tier's grid is a subset of the one below
  (section 4).
- Row styles never produce projecting or recessed bays.
- Same `seed` with different `color_seed` gives identical geometry and different
  colours.
- Triangle budgets for the fire escape and the glass tower.
- Two buildings placed wall to wall on adjacent lots do not intersect.

## How to judge each step

After every step, render the street lineup and check three things: does the street
read as New York without colour, can each archetype be named at a glance, and does
any building intersect its neighbour. Keep the existing tests green.
