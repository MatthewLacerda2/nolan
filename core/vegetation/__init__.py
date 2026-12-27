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
5. The rules of the family's plan: `rules.wood_problem`, `through_problem`, `leaf_problem`, then its own on outline and sizes.
"""
