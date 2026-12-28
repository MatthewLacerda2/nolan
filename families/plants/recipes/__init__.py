"""One module per way of growing: `grow(spec) -> Growth`. Which one a species has is its class in kinds.py."""
from ..climbing.kinds import Climbing
from ..growth import Growth
from ..kinds import Clipped, Loose, Spreading
from ..spec import PlantSpec
from . import climber, clipped, loose, spreading

RECIPES = {Clipped: clipped, Loose: loose, Spreading: spreading, Climbing: climber}


def grow(spec: PlantSpec) -> Growth:
    return RECIPES[type(spec.species)].grow(spec)
