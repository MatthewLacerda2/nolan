"""What plants share, whatever family grows them: wood, leaves, their colours and the seasons. Without Blender, but for
`objects.py`. Nothing here knows a species, a crown or a street; it takes plain numbers.

To grow a plant, standing on z = 0 (tests/pure_vegetation.py does it for a small one):

1. The family makes the skeleton, a tuple of `branches.Branch`, each after the one that carries it; one that nothing carries
   (`parent` -1) stands on the ground, and there may be several. `families/trees/growth.py` shows one way, and its radii.
2. It says which branches bear leaves, and how many: `foliage.along_shoots` sets them along each `shoot`, `on_spurs` round the
   ends of short ones. `Habit` is what they have in common.
3. Season: `seasons.pick_autumn`, then `foliage.thinned` and `paint.turned_colors`, each with the size of the patches that turn
   and fall together: a part of the plant's width, or it does so all at once.
4. Meshes: `wood.wood_mesh` with a `Root` for the feet, `leaf.leaf_mesh` with one of `leaf.SHAPES` or a `Shape` of the family's
   own. Colours: `paint.furrowed` for bark, `paint.leaf_colors` or `turned_colors`. `objects.painted` makes the Blender object.
   Large leaves, each with a shape of its own (a frond, a fan), are `frond.py`'s instead of steps 2 and `leaf_mesh`: `bent` gives a
   rib's line, `Blade`s stand along it or a `Fan` at its end, and one `Foliage` collects them all, with a colour per vertex for
   `objects.painted`. `families/trees/palms/crown.py` shows it.
5. Levels of detail (the README's *Levels of detail in a family*): `coarser.coarser` gives fewer, larger and plainer leaves over the
   same area, for a shape and what it is at each level (`leaf.COARSER` has a tree's); `wood.wood_mesh` cuts the wood by its `Detail`,
   without the twigs `coarser.hidden` names and with the points that `stay`; `Foliage(detail, level)` draws large leaves with fewer blades. `cover.cover_problem` says
   in a test whether the crown is as full, and `cover.tint` of what colour it is. Except the leaves from the check of light (`Validation.light`). A larger leaf reaches further: hold it clear of what the plan's
   own keeps clear of (`Plan._pieces` in `families/plants/plan.py`).
6. The rules of the family's plan: `rules.wood_problem` (with the `Root`'s `top`), `through_problem` (with the height under which stems
   are one clump), `leaf_problem` (with the shape's `points` where leaves grow near the ground), then its own on outline and sizes.

Many small leaves are drawn as fewer pieces, each a `Shape` of several leaves with UVs of its own: `families/plants/shapes.py`.
"""
