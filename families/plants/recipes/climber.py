"""A climber over a wall and round its openings: stems from its foot (climbing/stems.py), and leaves that lie on them as shingles
(climbing/leaves.py). Pure Python, no mesh.

The seasons take from the summer's plant and add nothing: one that sheds its leaves has some down in autumn and stands bare in
winter; an evergreen's bracts are fewer in autumn and gone in winter.
"""
from dataclasses import dataclass

from core.vegetation.foliage import thinned
from core.vegetation.seasons import pick_autumn

from ..climbing.leaves import arching, bareness, shingled
from ..climbing.stems import ROOT, grow_vines
from ..climbing.wall import Wall, draw_wall
from ..growth import Climb, Foliage, Growth, seeded_by
from ..spec import PlantSpec

COVERED = {"column": (0.12, 0.4), "fan": (0.3, 0.75), "leaning": (0.25, 0.65), "curtain": (0.5, 0.92)}       # of the wall, by form
PATCH = 1.1             # the size of the parts whose leaves fall together, m
LATE = 0.45             # of the bracts are left in autumn
GAPS = (0.1, 0.22)      # the share of a growth with gaps that has none


@dataclass(frozen=True)
class Variants:
    """What tells two growths apart before their wall and their sizes."""
    form: str           # column | fan | leaning | curtain: many roots along the foot
    toward: str         # left | right: where a leaning one goes
    runners: str        # none | few | many: stems that run ahead of the rest
    foot: str           # leafy | bare: old stems without leaves
    growth: str         # whole | gaps


def pick_variants(spec: PlantSpec) -> Variants:
    seeded, species = seeded_by(spec), spec.species
    return Variants(spec.form or seeded("form").pick(species.forms), seeded("toward").pick(("left", "right")),
                    seeded("how many runners").pick(("none", "few", "many")), "bare" if seeded("foot").chance(species.bare) else "leafy",
                    seeded("gaps").pick(("whole", "whole", "gaps")))


def grow(spec: PlantSpec) -> Growth:
    seeded, species, v = seeded_by(spec), spec.species, pick_variants(spec)
    wall = Wall(*map(float, spec.wall), spec.openings or (), spec.ledges or ()) if spec.wall else draw_wall(seeded, species.climbs)
    share = spec.cover if spec.cover is not None else seeded("cover").draw(COVERED[v.form])
    dice = seeded("age")
    stout, foot, gaps = dice.draw((0.75, 1.3)), dice.draw((0.12, 0.3)) * min(wall.height, 5.0), dice.draw(GAPS)
    vines = grow_vines(wall, species, v.form, v.toward == "left", v.runners, share, stout, seeded)
    bare = bareness(vines, foot if v.foot == "bare" else 0.0, gaps if v.growth == "gaps" else 0.0, seeded)
    foliage = shingled(vines, species, wall, bare, seeded)
    branches, bracts = vines.branches, []
    if species.shoots:
        shoots, more, bracts = arching(vines, species, wall, bare, seeded)
        branches += tuple(shoots)
        foliage[species.leaves[0]] += more
    autumn = None
    if species.autumn and spec.season == "winter":
        foliage = {}
    elif species.autumn and spec.season == "autumn":
        autumn = pick_autumn(seeded)
        foliage = {name: thinned(tuple(leaves), autumn.fallen, autumn.salt, PATCH) for name, leaves in foliage.items()}
    if spec.season != "summer":
        bracts = [leaf for k, leaf in enumerate(bracts) if seeded("faded", k).chance(LATE)] if spec.season == "autumn" else []
    parts = tuple(Foliage(name, tuple(leaves), "leaf") for name, leaves in foliage.items() if leaves)
    return Growth(v, ROOT, 0.0, branches, parts, autumn=autumn,
                  climb=Climb(wall, share, vines.taken, vines.within, bare.foot, bare.gaps > 0.0, tuple(bracts)))
