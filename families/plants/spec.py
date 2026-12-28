"""User-facing parameters for one plant."""
from collections.abc import Mapping
from dataclasses import dataclass

from core.vegetation.seasons import SEASONS

from .climbing.kinds import Climbing
from .climbing.wall import COVERS, Ledge, Rect, Wall
from .kinds import ENDS, KINDS, Clipped, Species
from .potted.kinds import Bunch, Potted
from .potted.opening import SHAPES


@dataclass(frozen=True)
class PlantSpec:
    """Everything needed to build one plant. Frozen; invalid values raise ValueError.

    `seed` picks the structure and the sizes; `color_seed` the colours only (None = same as `seed`). `form` is one of
    the species'. A clipped plant is cut to `width` and `height`, in metres; a hedge, whose width is its thickness, to
    `length` too, and `ends` says which of its ends are clipped and which go on into the next piece: `clipped`,
    `joined` (both go on), or the one that goes on, `left` (-X) or `right`. `flower` is one of the colours of a
    species that has them. A climber grows over a `wall`, its width and height in metres, round its `openings`, each (x0, z0, x1, z1)
    as climbing/wall.py has them, and over its `ledges`, each (x0, z0, x1, z1, out), and takes the share `cover` of it.

    A potted plant is sized to its pot's `opening` (its width, along X), of an `opening_shape`, and `opening_depth` along Y where
    that is not round: `width`, `shape` and `depth` of the `opening` in a planter's or a vase's sidecar. With `opening_height`,
    its `height`, leaves that hang over a pot's side end over the ground; with `opening_mouth`, its `mouth`, they keep clear of a pot
    that closes in over its soil. Cut flowers also take the vase's inside: `depth` from the mouth down to its floor, and where it has
    one the `neck`'s width and `neck_height` over that floor. What is None the seed draws."""

    kind: str = "boxwood"
    seed: int = 0
    color_seed: int | None = None
    form: str | None = None
    season: str = "summer"
    width: float | None = None
    height: float | None = None
    length: float | None = None
    ends: str | None = None
    flower: str | None = None
    wall: tuple[float, float] | None = None
    openings: tuple[Rect, ...] | None = None
    ledges: tuple[Ledge, ...] | None = None
    cover: float | None = None
    opening: float | None = None
    opening_shape: str | None = None
    opening_depth: float | None = None
    opening_height: float | None = None
    opening_mouth: float | None = None
    neck: float | None = None
    neck_height: float | None = None
    depth: float | None = None

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"Unknown kind {self.kind!r}; choose from {sorted(KINDS)}")
        if self.seed < 0:
            raise ValueError("seed must be non-negative")
        if self.color_seed is not None and self.color_seed < 0:
            raise ValueError("color_seed must be non-negative")
        if self.season not in SEASONS:
            raise ValueError(f"season must be one of {SEASONS}, not {self.season!r}")
        if self.ends is not None and self.ends not in ENDS:
            raise ValueError(f"ends must be one of {ENDS}, not {self.ends!r}")
        species, given = self.species, {name: getattr(self, name) for name in ("width", "height", "length", "ends")}
        given = {name: value for name, value in given.items() if value is not None}
        if self.form is not None and self.form not in species.forms:
            raise ValueError(f"a {species.label} is one of {sorted(species.forms)}, not {self.form!r}")
        if self.flower is not None and self.flower not in (getattr(species, "flowers", None) or ()):
            raise ValueError(f"a {species.label}'s flowers are {sorted(species.flowers)}, not {self.flower!r}"
                             if getattr(species, "flowers", None) else "the colours of cut flowers are the colour seed's" if isinstance(species, Bunch)
                             else f"a {species.label} has no flowers to colour")
        self._check_wall()
        self._check_opening()
        if not given:
            return
        if not isinstance(species, Clipped):
            raise ValueError(f"a {species.label} is not clipped: its seed gives its size, not {sorted(given)}")
        if self.form is None:
            raise ValueError(f"say which form has this {sorted(given)[0]}: one of {sorted(species.forms)}")
        if self.form != "hedge" and {"length", "ends"} & set(given):
            raise ValueError("only a hedge has a length and ends")
        size = species.sizes[self.form]
        for name in ("width", "height", "length"):
            lo, hi = getattr(size, name)
            if name in given and not lo <= given[name] <= hi:
                raise ValueError(f"a {species.label} {self.form}'s {name} is {lo} to {hi} m, not {given[name]}")
        if self.width and self.height and not size.slender[0] <= self.height / self.width <= size.slender[1]:
            raise ValueError(f"a {species.label} {self.form} is {size.slender[0]} to {size.slender[1]} times as high as wide, "
                             f"not {self.height / self.width:.2f}")

    def _check_wall(self) -> None:
        given = [name for name in ("wall", "openings", "ledges", "cover") if getattr(self, name) is not None]
        if given and not isinstance(self.species, Climbing):
            raise ValueError(f"a {self.species.label} does not climb: it takes no {given[0]}")
        if self.wall is None and set(given) & {"openings", "ledges"}:
            raise ValueError(f"say which wall has these {given[0]}: its width and height")
        problem = self.wall and Wall(*self.wall, self.openings or (), self.ledges or ()).problem()
        if problem:
            raise ValueError(problem)
        if self.cover is not None and not COVERS[0] <= self.cover <= COVERS[1]:
            raise ValueError(f"cover is the share of the wall that is grown over, {COVERS[0]} to {COVERS[1]}, not {self.cover}")

    def _check_opening(self) -> None:
        species = self.species
        given = [name for name in ("opening", "opening_shape", "opening_depth", "opening_height", "opening_mouth", "neck", "neck_height", "depth") if getattr(self, name) is not None]
        if not given:
            return
        if not isinstance(species, Potted):
            raise ValueError(f"a {species.label} grows in the ground: it takes no {given[0]}")
        if not isinstance(species, Bunch) and {"neck", "neck_height", "depth"} & set(given):
            raise ValueError(f"only cut flowers stand in a vase with a depth and a neck, not a {species.label}")
        if self.opening_shape not in (None, *SHAPES):
            raise ValueError(f"opening_shape must be one of {SHAPES}, not {self.opening_shape!r}")
        if self.opening_height is not None and (isinstance(species, Bunch) or self.opening_height <= 0.0):
            raise ValueError("opening_height is how high a planter's soil is over the ground, over 0")
        if isinstance(species, Bunch) and (self.opening_mouth is not None or self.opening_shape == "long"):
            raise ValueError("a vase's opening is round or square, and its mouth is the opening: cut flowers take no long one and no opening_mouth")
        if self.opening is None:
            raise ValueError(f"say how wide the opening is that has this {given[0]}")
        shape, across = self.opening_shape or "round", self.opening_depth or self.opening
        if shape == "long" and self.opening_depth is None:
            raise ValueError("a long opening needs its opening_depth")
        if shape != "long" and abs(across - self.opening) > 1e-3:
            raise ValueError(f"a {shape} opening is as deep as wide, not {self.opening} by {across} m")
        if across > self.opening + 1e-9:
            raise ValueError(f"a long opening is wider than deep, not {self.opening} by {across} m")
        lo, hi = species.takes
        if not lo <= across <= hi or self.opening > 1.3:
            raise ValueError(f"{species.label}: it takes an opening of {lo} to {hi} m (a long one's depth, up to 1.3 m wide), not {self.opening} by {across}")
        if self.opening_mouth is not None and not species.narrowest(across) - 1e-9 <= self.opening_mouth <= across + 1e-9:
            raise ValueError(f"{species.label}: in an opening {across} m deep it takes an opening_mouth, the narrowest place over the soil, of "
                             f"{species.narrowest(across):.3f} to {across} m, not {self.opening_mouth}")
        if (self.neck is None) != (self.neck_height is None):
            raise ValueError("a neck has a width and a height: give both")
        if self.depth is not None and not 0.04 <= self.depth <= 0.5:
            raise ValueError(f"a vase is 0.04 to 0.5 m deep, not {self.depth}")
        if self.neck is not None and (self.depth is None or not 0.0 < self.neck_height < self.depth or not 0.004 <= self.neck <= self.opening):
            raise ValueError("a neck is no wider than the opening, and between the mouth and the floor: give the depth too")

    @property
    def species(self) -> Species:
        return KINDS[self.kind]


def spec_for(kind: str, seed: int, opening: Mapping, **options) -> PlantSpec:
    """The spec of a plant for a pot, or of cut flowers for a vase, from the `opening` of its sidecar. A vase's heights are over
    the ground there, and over its floor here. ValueError where the species does not grow in one of that size."""
    size = {"opening": opening["width"], "opening_shape": opening["shape"], "opening_depth": opening["depth"]}
    if isinstance(KINDS[kind], Bunch):
        size["depth"] = opening["height"] - opening["floor"]
        if opening.get("neck") is not None:
            size |= {"neck": opening["neck"], "neck_height": opening["neck_height"] - opening["floor"]}
    else:
        size |= {"opening_height": opening["height"], "opening_mouth": opening.get("mouth")}
    return PlantSpec(kind, seed, **size, **options)
