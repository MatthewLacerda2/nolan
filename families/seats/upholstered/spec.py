"""User-facing parameters for one sofa or armchair."""
from dataclasses import dataclass

from core.furniture.styles import PLACES, STYLES

from .kinds import ARMS, BACKS, BASES, CORNERS, SEATS, SOFT_KINDS, Look


@dataclass(frozen=True)
class SofaSpec:
    """Everything needed to build one. Frozen; invalid values raise ValueError. As with `SeatSpec`, the seed picks what is
    not given, among the looks that take what is. `arms` may be True, for any but none."""

    kind: str = "sofa"
    seed: int = 0
    color_seed: int | None = None
    style: str | None = None
    place: str | None = None
    arms: str | bool | None = None
    back: str | None = None
    seat: str | None = None
    base: str | None = None
    persons: int | None = None
    corner: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in SOFT_KINDS:
            raise ValueError(f"Unknown kind {self.kind!r}; choose from {sorted(SOFT_KINDS)}")
        if self.seed < 0:
            raise ValueError("seed must be non-negative")
        if self.color_seed is not None and self.color_seed < 0:
            raise ValueError("color_seed must be non-negative")
        if self.arms is False:
            object.__setattr__(self, "arms", "none")
        row = SOFT_KINDS[self.kind]
        for name, known in (("style", STYLES), ("place", PLACES), ("arms", (*ARMS, True)), ("back", BACKS), ("seat", SEATS), ("base", BASES),
                            ("persons", {**row.persons, **row.corner_persons}), ("corner", CORNERS)):
            value = getattr(self, name)
            if value is not None and value not in known:
                raise ValueError(f"{name} of a {self.kind} must be one of {[k for k in known if k is not True]}, not {value!r}")
        if not self.looks():
            asked = {n: getattr(self, n) for n in ("style", "place", "arms", "back", "seat", "base", "persons", "corner")}
            raise ValueError(f"no {self.kind} is made with {({n: v for n, v in asked.items() if v is not None})}")

    @property
    def cornered(self) -> bool | None:
        """Whether it is to be a corner sofa, by what is asked for: its corner, or as many people as only one kind seats."""
        row = SOFT_KINDS[self.kind]
        if self.corner is not None:
            return self.corner != "none"
        if self.seat == "two_over_three":       # is of a straight sofa for three
            return False
        if self.persons is None or self.persons in row.persons and self.persons in row.corner_persons:
            return None
        return self.persons in row.corner_persons

    def looks(self) -> tuple[Look, ...]:
        """The kind's looks that the overrides fit."""
        row, corner = SOFT_KINDS[self.kind], self.cornered
        if corner and (not row.corner_persons or self.seat == "two_over_three") or self.seat == "two_over_three" and self.persons not in (None, 3):
            return ()
        if self.persons is not None and corner is not None and self.persons not in (row.corner_persons if corner else row.persons):
            return ()
        arms = {a for a in ARMS if a != "none"} if self.arms is True else {self.arms} if self.arms else set(ARMS)
        if self.back == "wing":                 # its wings stand on the arms
            arms -= {"none"}
        return tuple(k for k in row.looks
                     if self.style in (None, k.style) and (self.place is None or self.place in k.places) and arms & set(k.arms)
                     and self.back in (None, *k.backs) and self.seat in (None, *k.seats) and self.base in (None, *k.bases)
                     and not (corner and not k.corner) and not (corner and self.back is not None and self.back not in CORNER_BACKS))


WHOLE = ("padded", "wicker")            # the builds with a body of base, arms and back
CORNER_BACKS = ("loose", "tight")       # what a corner's back may be: the others end in the middle of it
