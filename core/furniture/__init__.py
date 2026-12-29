"""What every piece of furniture shares, whatever family makes it. Pure Python; nothing here knows what a piece is for.

A family's recipe returns a list of parts (`parts.py`: a `Bar`, a `Slab`), each with a name of its own, a role and the
`Joint`s that hold it. `members.py` makes the usual ones, `lines.py` the lines and outlines they follow. Then, in the
family's plan and rules:

- `solids.part_mesh(part, detail)` gives a part's closed meshes, `solids.joined` several as one, `solids.role_meshes` one for each role at a level of detail:
  a piece so small that the slack leaves all of it as heavy as at level 0 takes a little more (`MORE`).
- **Levels of detail**: `coarser.py` has the rules of what stays, and each part says where it is made (`solids.py`, `soft_solids.py`) what it becomes: a family that adds
  a part of its own gives `role_meshes` a maker of meshes that takes a `Detail` too. `solids.relit` names the objects whose weave the check of light passes over.
- `boards.py` is what a case is made of: a `board`, and an `Assembly` that joins each to those it touches; `fronts.py` makes its doors and drawer fronts, and
  `handles.py` what a hand takes them by.
- `supports.py` is what carries a piece from the middle or from two ends: `spun`, `star` and `glides`, `crossed`, `sawhorse`.
- `soft.py` is what is soft: a `Soft` is a cushion, a pillow or a padded arm, from an outline of `bowed` and `Folds` drawn from a
  stream; a `Quilt` a tufted or channelled panel, a `Wrap` padding that stands on a line. They are parts like the others, with
  joints whose `limit` says how far they may press in; `beside` is the joint of two that press and do not hold each other.
- A `Basket` (`members.basket`) is a box of coarse weave, as a wicker sofa is made of, `weave` how fine it is; a `Weave` with strands one way only is cords.
- `styles.finish_colours(style, place, surface, color_seed)` colours a surface, the same as in every other family.
- `weight.weight(parts, solids, surfaces)` gives the kilograms and where they fall. Metal is tube or sheet unless a part
  says it is `solid`, as a cast foot is.
- `rules.py` holds the piece to its joints and its ground; the family says which loads it is tried with (`tip_problem`).
- `stacking.stack_step(parts)` tries it on another of itself.
"""
