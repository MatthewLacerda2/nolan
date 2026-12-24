"""User-facing parameters for one car."""
import re
from dataclasses import dataclass

from .kinds import DEFAULT, KINDS

WHEEL_STYLES = ("steel", "hubcap", "spoke5", "spoke6", "spoke7", "spoke10", "split5", "lattice")


@dataclass(frozen=True)
class CarSpec:
    """Everything needed to build one car. Frozen, so it is hashable and safe to share.

    Invalid values raise ValueError on construction.

    `seed` picks proportions, roofline, lights, grille, bumpers, wheels and options;
    `color_seed` picks the paint only (None = same as `seed`), so a run of identical
    cars can differ in colour. `design`, `roof`, `wheels` and `paint` override the seed's
    choice: one of this kind's `designs`, a roof variant (its `rooflines` in kinds/), a wheel
    style and a "#rrggbb" body colour.
    """

    kind: str = DEFAULT
    seed: int = 0
    color_seed: int | None = None
    roof: str | None = None
    wheels: str | None = None
    paint: str | None = None
    design: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"Unknown kind {self.kind!r}; choose from {sorted(KINDS)}")
        if self.seed < 0:
            raise ValueError("seed must be non-negative")
        if self.color_seed is not None and self.color_seed < 0:
            raise ValueError("color_seed must be non-negative")
        kind = KINDS[self.kind]
        if self.design is not None and self.design not in kind.designs:
            raise ValueError(f"design {self.design!r} is none of a {self.kind}'s: {sorted(kind.designs)}")
        if self.roof is not None and not kind.rows_for(self.design, self.roof):
            roofs = sorted({roof for row in kind.rows_for(self.design).values() for roof in row.roofs})
            raise ValueError(f"roof {self.roof!r} does not fit a {self.design or ''} {self.kind}; choose from {roofs}")
        if self.wheels is not None and self.wheels not in WHEEL_STYLES:
            raise ValueError(f"wheels must be one of {WHEEL_STYLES}, not {self.wheels!r}")
        if self.paint is not None and not re.fullmatch(r"#[0-9a-fA-F]{6}", self.paint):
            raise ValueError(f"paint must look like '#rrggbb', not {self.paint!r}")
