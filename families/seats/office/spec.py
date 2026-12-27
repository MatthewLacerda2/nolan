"""User-facing parameters for one office chair."""
from dataclasses import dataclass

from core.furniture.styles import STYLES

from .kinds import ARMS, BACKS, BASES, LOOKS, TYPES, Look


@dataclass(frozen=True)
class OfficeSpec:
    """Everything needed to build one. Frozen; invalid values raise ValueError. The seed picks what is not given, among the looks that
    take what is. `arms` may be True, for any but none."""

    kind: str = "office"
    seed: int = 0
    color_seed: int | None = None
    type: str | None = None
    style: str | None = None
    place: str | None = None            # they are all for indoors
    back: str | None = None
    arms: str | bool | None = None
    base: str | None = None
    headrest: bool | None = None

    def __post_init__(self) -> None:
        if self.kind != "office":
            raise ValueError(f"an OfficeSpec is of an office chair, not {self.kind!r}")
        if self.seed < 0 or (self.color_seed or 0) < 0:
            raise ValueError("seed and color_seed must be non-negative")
        if self.arms is False:
            object.__setattr__(self, "arms", "none")
        for name, known in (("type", TYPES), ("style", STYLES), ("place", ("indoor",)), ("back", BACKS), ("arms", (*ARMS, True)), ("base", BASES),
                            ("headrest", (True, False))):
            value = getattr(self, name)
            if value is not None and value not in known:
                raise ValueError(f"{name} of an office chair must be one of {[k for k in known if k is not True]}, not {value!r}")
        if not self.looks():
            asked = {n: getattr(self, n) for n in ("type", "style", "back", "arms", "base", "headrest")}
            raise ValueError(f"no office chair is made with {({n: v for n, v in asked.items() if v is not None})}")

    def arms_of(self, look: Look) -> dict[str, float]:
        """The arms of a look that are asked for."""
        return {a: w for a, w in look.arms.items() if self.arms in (None, a) or self.arms is True and a != "none"}

    def looks(self) -> tuple[Look, ...]:
        """Those that the overrides fit."""
        return tuple(k for k in LOOKS if self.type in (None, k.type) and self.style in (None, k.style) and self.back in (None, *k.backs)
                     and self.arms_of(k) and (self.base is None or any(self.base == base for base, _ in k.bases)) and not (self.headrest and not k.headrest))
