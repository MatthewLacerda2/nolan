"""User-facing parameters for one tree."""
from dataclasses import dataclass

from .kinds import FOLIAGE, KINDS


@dataclass(frozen=True)
class TreeSpec:
    """Everything needed to build one tree. Frozen; invalid values raise ValueError.

    `seed` picks the structure and the sizes; `color_seed` the colours only (None = same as
    `seed`). `form` and `dbh` (the trunk's diameter at breast height, in metres, which every other
    size follows) override the seed's choice; `foliage` is leafy or bare."""

    kind: str = "london_plane"
    seed: int = 0
    color_seed: int | None = None
    form: str | None = None
    dbh: float | None = None
    foliage: str = "leafy"

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"Unknown kind {self.kind!r}; choose from {sorted(KINDS)}")
        if self.seed < 0:
            raise ValueError("seed must be non-negative")
        if self.color_seed is not None and self.color_seed < 0:
            raise ValueError("color_seed must be non-negative")
        species = KINDS[self.kind]
        if self.form is not None and self.form not in species.forms:
            raise ValueError(f"form must be one of {sorted(species.forms)}, not {self.form!r}")
        lo, hi = species.dbh
        if self.dbh is not None and not lo <= self.dbh <= hi:
            raise ValueError(f"a {species.label}'s trunk is {lo} to {hi} m thick, not {self.dbh}")
        if self.foliage not in FOLIAGE:
            raise ValueError(f"foliage must be one of {FOLIAGE}, not {self.foliage!r}")
