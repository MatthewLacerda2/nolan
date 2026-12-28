"""What a recipe hands on: a plant's parts as data, with no mesh. Pure Python."""
from dataclasses import dataclass

from core.mesh import Vec3
from core.streams import Streams, streams
from core.vegetation.branches import Branch, Root
from core.vegetation.leaf import Leaf
from core.vegetation.seasons import Autumn

from .climbing.wall import Wall
from .outline import Outline
from .spec import PlantSpec


@dataclass(frozen=True)
class Foliage:
    """Pieces of one shape and one green."""
    shape: str                      # of shapes.SHAPES
    pieces: tuple[Leaf, ...]
    green: str                      # which of a plant's colours: "leaf", or "fresh"


@dataclass(frozen=True)
class Head:
    """A flower head: a dome of florets on the end of a shoot."""
    branch: int
    middle: Vec3                    # of the dome's foot, on that end
    axis: Vec3
    radius: float
    rise: float                     # the dome's height
    florets: tuple[Leaf, ...]


@dataclass(frozen=True)
class Climb:
    """What a climber has beside its wood and leaves: its wall, how much of it is taken, and bracts."""
    wall: Wall
    cover: float                                # the share of the wall that it was to cover
    taken: tuple[tuple[float, float], ...]      # the places its stems reached, x and z
    within: int                                 # and how many they could have
    bare: float                                 # the height of its foot without leaves, about, m
    gaps: bool                                  # whether parts of it have no leaves
    bracts: tuple[Leaf, ...]


@dataclass(frozen=True)
class Growth:
    variants: object                # the recipe's dataclass of the choices its seed made
    root: Root
    clump: float                    # stems may touch under this height, m
    branches: tuple[Branch, ...]
    foliage: tuple[Foliage, ...]
    heads: tuple[Head, ...] = ()
    outline: Outline | None = None  # of a clipped one
    autumn: Autumn | None = None    # in that season, of one that sheds its leaves
    climb: Climb | None = None      # of one that grows over a wall


def seeded_by(spec: PlantSpec) -> Streams:
    return streams("plants", spec.kind, spec.seed)


def paint_of(spec: PlantSpec) -> Streams:
    """The streams of the colours, which `color_seed` picks alone."""
    return streams("plants", spec.kind, spec.seed if spec.color_seed is None else spec.color_seed)
