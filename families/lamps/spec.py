"""User-facing parameters for one lamp."""
from dataclasses import dataclass

from core.furniture.styles import STYLES

from .kinds import BASES, DROP, KINDS, SHADES, Design, fits, made_of


@dataclass(frozen=True)
class LampSpec:
    """Everything needed to build one lamp. Frozen; invalid values raise ValueError.

    `seed` picks the design, its structure and its sizes; `color_seed` the colours only (None = same as `seed`).
    `style`, `base`, `shade` and `lights` (how many) override the seed's choice, among the designs that take them; `drop` is how
    long a pendant's cord, rod or chain is, in metres."""

    kind: str = "table"
    seed: int = 0
    color_seed: int | None = None
    style: str | None = None
    base: str | None = None
    shade: str | None = None
    lights: int | None = None
    drop: float | None = None

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"Unknown kind {self.kind!r}; choose from {sorted(KINDS)}")
        if self.seed < 0:
            raise ValueError("seed must be non-negative")
        if self.color_seed is not None and self.color_seed < 0:
            raise ValueError("color_seed must be non-negative")
        for name, known in (("style", STYLES), ("base", BASES), ("shade", SHADES)):
            value = getattr(self, name)
            if value is not None and value not in known:
                raise ValueError(f"{name} must be one of {sorted(known)}, not {value!r}")
        if self.drop is not None:
            if not any(KINDS[self.kind].drop):
                raise ValueError(f"only a pendant has a drop, not a {self.kind} lamp")
            if not DROP[0] <= self.drop <= DROP[1]:
                raise ValueError(f"drop must be {DROP[0]} to {DROP[1]} m, not {self.drop}")
        if not self.designs():
            asked = {n: getattr(self, n) for n in ("style", "base", "shade", "lights", "drop") if getattr(self, n) is not None}
            raise ValueError(f"no {self.kind} lamp is made with {asked}")

    def designs(self) -> tuple[Design, ...]:
        """The kind's designs that the overrides fit."""
        return tuple(d for d in KINDS[self.kind].designs if self.style in (None, d.style) and self.choices(d))

    def choices(self, design: Design) -> tuple[tuple[str, str], ...]:
        """The (base, shade) that a design has and the overrides fit."""
        return tuple((base, shade) for base in design.bases for shade in design.shades
                     if self.base in (None, base) and self.shade in (None, shade) and fits(self.kind, base, shade) and made_of(base, design)
                     and (self.lights is None or self.lights in BASES[base].lights) and (self.drop is None or self.drop >= BASES[base].least_drop))
