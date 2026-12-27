"""User-facing parameters for one palm."""
from dataclasses import dataclass

from .kinds import PALMS, Palm

DEAD: tuple[str, ...] = ("none", "few", "skirt")


@dataclass(frozen=True)
class PalmSpec:
    """Everything needed to build one palm. Frozen; invalid values raise ValueError.

    `seed` picks the structure and the sizes; `color_seed` the colours only (None = same as `seed`). The rest overrides the
    seed's choice: `height` is the trunk's, in metres, to where the fronds leave; `dead` whether dead fronds hang under the
    crown; `fruit` whether it bears any."""

    kind: str = "coconut_palm"
    seed: int = 0
    color_seed: int | None = None
    height: float | None = None
    dead: str | None = None
    fruit: bool | None = None

    def __post_init__(self) -> None:
        if self.kind not in PALMS:
            raise ValueError(f"Unknown palm {self.kind!r}; choose from {sorted(PALMS)}")
        if self.seed < 0:
            raise ValueError("seed must be non-negative")
        if self.color_seed is not None and self.color_seed < 0:
            raise ValueError("color_seed must be non-negative")
        species = self.species
        lo, hi = species.trunk.height
        if self.height is not None and not lo <= self.height <= hi:
            raise ValueError(f"a {species.label}'s trunk is {lo} to {hi} m high, not {self.height}")
        if self.dead is not None and self.dead not in species.dead:
            raise ValueError(f"dead fronds on a {species.label} are one of {tuple(species.dead)}, not {self.dead!r}")
        if self.fruit and species.fruit is None:
            raise ValueError(f"a {species.label} is grown without fruit here")

    @property
    def species(self) -> Palm:
        return PALMS[self.kind]
