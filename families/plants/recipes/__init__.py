"""One module per way of growing: `grow(spec) -> Growth`. Which one a species has is its class in kinds.py."""
from ..climbing.kinds import Climbing
from ..growth import Growth
from ..kinds import Clipped, Loose, Spreading
from ..potted.kinds import Bunch, Caned, Fronded, Rosettes, Standard, Stalked, Swords
from ..spec import PlantSpec
from . import bunch, caned, climber, clipped, fronded, loose, rosettes, spreading, stalked, standard, swords

RECIPES = {Clipped: clipped, Loose: loose, Spreading: spreading, Climbing: climber, Swords: swords, Stalked: stalked, Caned: caned, Fronded: fronded,
           Rosettes: rosettes, Standard: standard, Bunch: bunch}


def grow(spec: PlantSpec) -> Growth:
    return RECIPES[type(spec.species)].grow(spec)
