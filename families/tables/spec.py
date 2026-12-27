"""User-facing parameters for one table."""
from dataclasses import dataclass

from core.furniture.styles import PLACES, STYLES

from .bases import BASES, FITTINGS, MAKES, SHAPES, TOPS, Design, fits, offered
from .kinds import KINDS


@dataclass(frozen=True)
class TableSpec:
    """Everything needed to build one table. Frozen; invalid values raise ValueError.

    `seed` picks the design, its structure and its sizes; `color_seed` the colours only (None = same as `seed`).
    `style`, `place`, `base`, `shape`, `top` (how it is made) and `surface` (what it is of) override the seed's choice,
    among the designs that take them; `fitting` names something of `FITTINGS` that a desk or a coffee table has to have."""

    kind: str = "cafe"
    seed: int = 0
    color_seed: int | None = None
    style: str | None = None
    place: str | None = None
    base: str | None = None
    shape: str | None = None
    top: str | None = None
    surface: str | None = None
    fitting: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"Unknown kind {self.kind!r}; choose from {sorted(KINDS)}")
        if self.seed < 0:
            raise ValueError("seed must be non-negative")
        if self.color_seed is not None and self.color_seed < 0:
            raise ValueError("color_seed must be non-negative")
        asked = {}
        for name, known in (("style", STYLES), ("place", PLACES), ("base", BASES), ("shape", SHAPES), ("top", MAKES),
                            ("surface", TOPS), ("fitting", FITTINGS)):
            value = getattr(self, name)
            if value is not None:
                asked[name] = value
                if value not in known:
                    raise ValueError(f"{name} must be one of {sorted(known)}, not {value!r}")
        if not self.designs():
            raise ValueError(f"no {self.kind} table is made with {asked}")

    def designs(self) -> tuple[Design, ...]:
        """The kind's designs that the overrides fit."""
        return tuple(d for d in KINDS[self.kind].designs if self.style in (None, d.style)
                     and (self.place is None or self.place in d.places) and self.choices(d))

    def choices(self, design: Design) -> tuple[tuple[str, str, tuple[str, str]], ...]:
        """The (base, shape, (make, surface)) that a design has and the overrides fit."""
        kind = KINDS[self.kind]
        return tuple((base, shape, top) for base in design.bases for shape in design.shapes for top in design.tops
                     if self.base in (None, base) and self.shape in (None, shape) and self.top in (None, top[0])
                     and self.surface in (None, top[1]) and fits(base, shape, top, kind, design.frames)
                     and (self.fitting is None or set(offered(self.fitting, base, shape, top, kind, design)) - {"none"}))
