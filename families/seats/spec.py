"""User-facing parameters for one seat."""
from dataclasses import dataclass

from core.furniture.styles import PLACES, STYLES

from .kinds import BACKS, KINDS, LEGS, SEATS, Design


@dataclass(frozen=True)
class SeatSpec:
    """Everything needed to build one seat. Frozen; invalid values raise ValueError.

    `seed` picks the design, its structure and its sizes; `color_seed` the colours only (None = same as
    `seed`). `style`, `place`, `legs`, `back`, `seat`, `arms` and `height` override the seed's choice, among the
    designs that take them."""

    kind: str = "chair"
    seed: int = 0
    color_seed: int | None = None
    style: str | None = None
    place: str | None = None
    legs: str | None = None
    back: str | None = None
    seat: str | None = None
    arms: bool | None = None
    height: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"Unknown kind {self.kind!r}; choose from {sorted(KINDS)}")
        if self.seed < 0:
            raise ValueError("seed must be non-negative")
        if self.color_seed is not None and self.color_seed < 0:
            raise ValueError("color_seed must be non-negative")
        for name, known in (("style", STYLES), ("place", PLACES), ("legs", LEGS), ("back", BACKS), ("seat", SEATS)):
            value = getattr(self, name)
            if value is not None and value not in known:
                raise ValueError(f"{name} must be one of {sorted(known)}, not {value!r}")
        if self.arms not in (None, True, False):
            raise ValueError(f"a {self.kind} has arms or none, not {self.arms!r} ones")
        if self.height is not None and self.height not in KINDS[self.kind].heights:
            raise ValueError(f"a {self.kind} comes in {sorted(KINDS[self.kind].heights) or 'one height'}, not {self.height!r}")
        if not self.designs():
            asked = {n: getattr(self, n) for n in ("style", "place", "legs", "back", "seat", "arms", "height")}
            raise ValueError(f"no {self.kind} is made with {({n: v for n, v in asked.items() if v is not None})}")

    def designs(self) -> tuple[Design, ...]:
        """The kind's designs that the overrides fit."""
        return tuple(d for d in KINDS[self.kind].designs
                     if self.style in (None, d.style) and (self.place is None or self.place in d.places)
                     and (self.legs is None or self.legs in d.legs) and (self.back is None or self.back in d.backs)
                     and (self.seat is None or self.seat in d.seats) and not (self.arms and not d.arms)
                     and (not KINDS[self.kind].heights or {self.height or h for h in KINDS[self.kind].heights}
                          & set(KINDS[self.kind].made_at(d, self.back))))
