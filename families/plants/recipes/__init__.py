"""One module per way of growing: `grow(spec) -> Growth`. Which one a species has is its class in kinds.py."""
from ..growth import Growth
from ..kinds import Clipped
from ..spec import PlantSpec
from . import clipped

RECIPES = {Clipped: clipped}


def grow(spec: PlantSpec) -> Growth:
    return RECIPES[type(spec.species)].grow(spec)
