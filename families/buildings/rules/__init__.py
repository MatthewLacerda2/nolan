"""The rules a building's plan keeps: `building_problem` gives the first one it breaks. Pure Python;
the ones on the finished mesh are in core/built.py.

Every style keeps those of lot.py and planes.py; the row styles also street.py's, the towers
glass.py's or deco.py's. Each rule takes the plan, or parts of it already sorted by tag, and gives
a `Problem` or None.
"""
from core.rules import Problem, Range

from ..styles import STYLES
from .deco import deco_problem
from .glass import glass_problem
from .street import street_problem

RULES = {"row": street_problem, "glass": glass_problem, "deco": deco_problem}     # by a style's layout
OVER_ROOF = 1.35            # the highest point of a crown and its mast over the roof, as a share of it
OVER_ROW = 12.0             # and what a low building may have over its roof besides, m

# objects whose mesh is open on purpose
_SEEN = "only the faces that can be seen are built"
OPEN = dict.fromkeys(("Trim", "Frame", "Glass", "Door", "Ironwork", "Awning", "Shutter", "Blind",
                      "AirConditioner"), _SEEN)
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
    return ((spec.width, spec.width + 2 * plan.allowance), (spec.depth, spec.depth + 2 * plan.allowance),
            (roof, OVER_ROOF * roof + OVER_ROW))
