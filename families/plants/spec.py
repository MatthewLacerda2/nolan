"""User-facing parameters for one plant."""
from dataclasses import dataclass

from core.vegetation.seasons import SEASONS

from .kinds import ENDS, KINDS, Clipped, Loose, Species


@dataclass(frozen=True)
class PlantSpec:
    """Everything needed to build one plant. Frozen; invalid values raise ValueError.

    `seed` picks the structure and the sizes; `color_seed` the colours only (None = same as `seed`). `form` is one of
    the species'. A clipped plant is cut to `width` and `height`, in metres; a hedge, whose width is its thickness, to
    `length` too, and `ends` says which of its ends are clipped and which go on into the next piece: `clipped`,
    `joined` (both go on), or the one that goes on, `left` (-X) or `right`. `flower` is one of the colours of a
    species that has them. What is None the seed draws."""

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
        if self.flower is not None and self.flower not in getattr(species, "flowers", ()):
            raise ValueError(f"a {species.label}'s flowers are {sorted(species.flowers)}, not {self.flower!r}"
                             if isinstance(species, Loose) else f"a {species.label} has no flowers to colour")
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

    @property
    def species(self) -> Species:
        return KINDS[self.kind]
