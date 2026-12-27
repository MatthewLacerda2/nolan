"""User-facing parameters for one bed."""
from dataclasses import dataclass

from core.furniture.styles import STYLES

from .kinds import BEDDINGS, COVERS, FOOTBOARDS, FRAMES, HEADBOARDS, KINDS, LOOKS, Look

UNCOVERED = ("winged",)         # headboards that stand round the pillows, where no coverlet is drawn over them


@dataclass(frozen=True)
class BedSpec:
    """Everything needed to build one. Frozen; invalid values raise ValueError. What is None the seed picks, among the looks
    that take what is given."""

    kind: str = "double"
    seed: int = 0
    color_seed: int | None = None
    style: str | None = None
    size: str | None = None
    frame: str | None = None
    headboard: str | None = None
    footboard: str | None = None
    bedding: str = "made"
    cover: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"Unknown kind {self.kind!r}; choose from {sorted(KINDS)}")
        if self.seed < 0 or (self.color_seed or 0) < 0:
            raise ValueError("seed and color_seed must be non-negative")
        for name, known in (("style", STYLES), ("size", KINDS[self.kind].sizes), ("frame", FRAMES), ("headboard", HEADBOARDS), ("footboard", FOOTBOARDS),
                            ("bedding", BEDDINGS), ("cover", COVERS)):
            value = getattr(self, name)
            if value is not None and value not in known:
                raise ValueError(f"{name} of a {self.kind} bed must be one of {list(known)}, not {value!r}")
        if self.cover and self.bedding == "bare":
            raise ValueError("a bare bed has no cover")
        if not self.looks():
            asked = {n: getattr(self, n) for n in ("style", "frame", "headboard", "footboard", "cover")}
            raise ValueError(f"no bed is made with {({n: v for n, v in asked.items() if v is not None})}")

    def looks(self) -> tuple[Look, ...]:
        """The looks that take what is asked for."""
        return tuple(k for k in LOOKS if self.style in (None, k.style) and self.frame in (None, k.frame) and self.headboard in (None, *k.heads)
                     and self.footboard in (None, *k.foots) and self.heads_of(k))

    def heads_of(self, look: Look) -> dict[str, float]:
        """The headboards of a look that go with what is asked for."""
        return {h: w for h, w in look.heads.items() if self.headboard in (None, h) and not (self.cover == "coverlet" and h in UNCOVERED)}
