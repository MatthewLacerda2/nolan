"""What a recipe hands on: a plant's parts as data, with no mesh. Pure Python."""
from dataclasses import dataclass

from core.mesh import Vec3
from core.streams import Streams, streams
from core.vegetation.branches import Branch, Root
from core.vegetation.leaf import Leaf
from core.vegetation.seasons import Autumn

from .climbing.wall import Wall
from .outline import Outline
from .potted.broad import Broad, Stalk
from .potted.opening import Opening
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
class Frond:
    """A feather leaf: a rib from the soil, and narrow pinnae to its sides."""
    line: tuple[Vec3, ...]
    ups: tuple[Vec3, ...]
    length: float
    pinna: float                    # the longest one's length, m
    pairs: int
    bare: float                     # the share of the rib that bears none
    ripple: float                   # how unlike each other they stand, radians
    tone: float


@dataclass(frozen=True)
class Disc:
    """The middle of a daisy, a low dome."""
    middle: Vec3
    axis: Vec3
    radius: float
    rise: float


@dataclass(frozen=True)
class Potted:
    """What a plant that stands in an opening has beside its wood: large leaves, one by one, and flowers."""
    opening: Opening
    leaves: tuple[Broad, ...] = ()
    fronds: tuple[Frond, ...] = ()
    stalks: tuple[Stalk, ...] = ()          # of cut flowers, down into the vase
    petals: tuple[Broad, ...] = ()          # the carrier of each is its flower's stalk, by its place in `stalks`
    discs: tuple[Disc, ...] = ()
    poles: tuple[int, ...] = ()             # which of the branches are stakes, not stems
    inside: tuple[tuple[float, float], ...] = ()    # of a vase: (how far under its mouth, how wide its inside surely is there / 2), m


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
    potted: Potted | None = None    # of one that is sized to an opening
    climb: Climb | None = None      # of one that grows over a wall

    @property
    def empty(self) -> bool:
        """Whether nothing grew, as where no stem and no leaf found room; a pole alone is no plant."""
        potted = self.potted
        return not (len(self.branches) > len(potted.poles if potted else ()) or any(part.pieces for part in self.foliage)
                    or potted and (potted.leaves or potted.fronds or potted.stalks))


def seeded_by(spec: PlantSpec) -> Streams:
    return streams("plants", spec.kind, spec.seed)


def paint_of(spec: PlantSpec) -> Streams:
    """The streams of the colours, which `color_seed` picks alone."""
    return streams("plants", spec.kind, spec.seed if spec.color_seed is None else spec.color_seed)
