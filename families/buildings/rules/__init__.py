"""The rules a building's plan keeps: `building_problem` gives the first one it breaks. Pure Python;
the ones on the finished mesh are in core/built.py.

Every style keeps those of lot.py and planes.py; the row styles also street.py's, the towers
glass.py's or deco.py's; roof.py has those of the roof and the side walls. Each rule takes the plan, or parts of it already sorted by tag, and gives
a `Problem` or None.
"""
from core.rules import Problem, Range

from ..deco_crown import HEADROOM as CROWN_HEADROOM
from ..styles import STYLES
from .deco import deco_problem
from .glass import glass_problem
from .street import street_problem

RULES = {"row": street_problem, "glass": glass_problem, "deco": deco_problem}     # by a style's layout
# how far a parapet, what stands on the roof, a crown and its mast rise over the roof at most, by layout: a share of the roof's
# height, and metres besides
HEADROOM = {"row": (0.0, 4.0), "glass": (0.3, 14.0), "deco": CROWN_HEADROOM}
WITH_LIFT = 14.0            # the metres of a row building with a lift and a tank

# objects whose mesh is open on purpose
_SEEN = "only the faces that can be seen are built"
OPEN = dict.fromkeys(("Trim", "Frame", "Glass", "Door", "Ironwork", "Awning", "Shutter", "Blind",
                      "AirConditioner", "Brick", "Wood", "OldWall"), _SEEN)
_LAID = ("on a tower the piers, bands and parapets laid on its closed core are boxes without the sides "
         "that nobody sees")
OPEN_TOWER = {**OPEN, **dict.fromkeys(("Facade", "Base", "Curtain"), _LAID)}


def building_problem(plan) -> Problem | None:
    """The first rule a plan breaks, or None."""
    return RULES[STYLES[plan.spec.archetype].layout](plan)


def open_objects(plan) -> dict[str, str]:
    """The objects of a building that are not closed solids, and why."""
    return OPEN if STYLES[plan.spec.archetype].layout == "row" else OPEN_TOWER


def size_ranges(plan) -> tuple[Range, Range, Range]:
    """The least and the most a building of this spec measures: it fills its lot, may stand out of
    it by its style's allowance, and reaches its roof."""
    spec, roof = plan.spec, sum(plan.storeys[-1])
    share, more = HEADROOM[STYLES[spec.archetype].layout]
    if any(part.kind in ("tank", "lift_bulkhead") for part in plan.rooftop):
        more = max(more, WITH_LIFT)
    return ((spec.width, spec.width + 2 * plan.allowance), (spec.depth, spec.depth + 2 * plan.allowance),
            (roof, roof + share * roof + more))
