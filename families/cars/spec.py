"""User-facing parameters for one car."""
import re
from dataclasses import dataclass

from .kinds import DEFAULT, KINDS

WHEEL_STYLES = ("steel", "hubcap", "spoke5", "spoke6", "spoke7", "spoke10", "split5")


@dataclass(frozen=True)
class CarSpec:
    """Everything needed to build one car. Frozen, so it is hashable and safe to share.

    Invalid values raise ValueError on construction.

    `seed` picks proportions, roofline, lights, grille, bumpers, wheels and options;
    `color_seed` picks the paint only (None = same as `seed`), so a run of identical
    cars can differ in colour. `roof`, `wheels` and `paint` override the seed's
    choice: a roof variant of this kind (its `rooflines` in kinds/), a wheel style and a
    "#rrggbb" body colour.
    """

    kind: str = DEFAULT
    seed: int = 0
    color_seed: int | None = None
    roof: str | None = None
    wheels: str | None = None
    paint: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"Unknown kind {self.kind!r}; choose from {sorted(KINDS)}")
        if self.seed < 0:
            raise ValueError("seed must be non-negative")
        if self.color_seed is not None and self.color_seed < 0:
            raise ValueError("color_seed must be non-negative")
        roofs = sorted(set(KINDS[self.kind].roofs))
        if self.roof is not None and self.roof not in roofs:
            raise ValueError(f"roof {self.roof!r} does not fit a {self.kind}; choose from {roofs}")
        if self.wheels is not None and self.wheels not in WHEEL_STYLES:
            raise ValueError(f"wheels must be one of {WHEEL_STYLES}, not {self.wheels!r}")
        if self.paint is not None and not re.fullmatch(r"#[0-9a-fA-F]{6}", self.paint):
            raise ValueError(f"paint must look like '#rrggbb', not {self.paint!r}")
