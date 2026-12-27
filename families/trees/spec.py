"""User-facing parameters for one tree."""
from dataclasses import dataclass

from core.vegetation.seasons import SEASONS

from .kinds import KINDS, PARK, SITES, Species


@dataclass(frozen=True)
class TreeSpec:
    """Everything needed to build one tree. Frozen; invalid values raise ValueError.

    `seed` picks the structure and the sizes; `color_seed` the colours only (None = same as
    `seed`). `form` and `dbh` (the trunk's diameter at breast height, in metres, which every other
    size follows) override the seed's choice. `site` is where it grows: pruned in a street, or open-grown in a
    park. `season` is summer, autumn (the leaves turned, some of them down) or winter (none)."""

    kind: str = "london_plane"
    seed: int = 0
    color_seed: int | None = None
    form: str | None = None
    dbh: float | None = None
    site: str = "street"
    season: str = "summer"

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"Unknown kind {self.kind!r}; choose from {sorted(KINDS)}")
        if self.seed < 0:
            raise ValueError("seed must be non-negative")
        if self.color_seed is not None and self.color_seed < 0:
            raise ValueError("color_seed must be non-negative")
        for name, known in (("site", SITES), ("season", SEASONS)):
            if getattr(self, name) not in known:
                raise ValueError(f"{name} must be one of {known}, not {getattr(self, name)!r}")
        species = self.species
        if self.form is not None and self.form not in species.forms:
            raise ValueError(f"form must be one of {sorted(species.forms)}, not {self.form!r}")
        lo, hi = species.dbh
        if self.dbh is not None and not lo <= self.dbh <= hi:
            raise ValueError(f"a {species.label}'s trunk is {lo} to {hi} m thick, not {self.dbh}")

    @property
    def species(self) -> Species:
        """The kind's numbers where it grows."""
        return (PARK if self.site == "park" else KINDS)[self.kind]
