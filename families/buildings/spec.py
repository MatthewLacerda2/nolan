"""User-facing parameters for one building."""
from dataclasses import dataclass

from .styles import STYLES

WIDTH_MIN = 4.0
DEPTH_RANGE = (6.0, 80.0)
FLOORS_MIN = 1
LEVELS = ("full", "plain", "blank")
FACE_NAMES = ("front", "back", "left", "right")


@dataclass(frozen=True)
class BuildingSpec:
    """Everything needed to build one building. Frozen, so it is hashable and safe to share.

    Invalid values raise ValueError on construction. The largest width and floor
    count are set per archetype (see `max_width` and `max_floors` in styles.py).

    A `width`, `depth` or `floors` of None becomes the archetype's own (`typical_lot`
    in styles.py) on construction, each by itself: a spec always holds the numbers.

    `front`, `back`, `left` and `right` are face levels: "full" (openings, frames,
    trim, cornice, entrance), "plain" (openings with a sill only) or "blank" (a flat
    wall). None takes the archetype's default (row styles: front full, rear plain,
    sides blank; free-standing styles: all full). A corner building is two adjacent
    faces set to "full".

    `seed` picks shape and components; `color_seed` picks the palette only
    (None = same as `seed`), so a run of identical buildings can differ in paint.
    """

    archetype: str = "brownstone"
    width: float | None = None     # frontage along X, metres
    depth: float | None = None     # side-to-side along Y, metres
    floors: int | None = None      # storeys above the street (ground storey included)
    seed: int = 0           # picks massing, components and dimensions
    front: str | None = None
    back: str | None = None
    left: str | None = None
    right: str | None = None
    color_seed: int | None = None

    def __post_init__(self) -> None:
        if self.archetype not in STYLES:
            raise ValueError(
                f"Unknown archetype {self.archetype!r}; choose from {sorted(STYLES)}"
            )
        st = STYLES[self.archetype]
        for name, typical in zip(("width", "depth", "floors"), st.typical_lot):
            if getattr(self, name) is None:
                object.__setattr__(self, name, typical)
        if not WIDTH_MIN <= self.width <= st.max_width:
            raise ValueError(f"width must be between {WIDTH_MIN:g} and {st.max_width:g} m "
                             f"for {self.archetype}")
        if not DEPTH_RANGE[0] <= self.depth <= DEPTH_RANGE[1]:
            raise ValueError(f"depth must be between {DEPTH_RANGE[0]:g} and {DEPTH_RANGE[1]:g} m")
        if not FLOORS_MIN <= self.floors <= st.max_floors:
            raise ValueError(f"floors must be between {FLOORS_MIN} and {st.max_floors} "
                             f"for {self.archetype}")
        if self.seed < 0:
            raise ValueError("seed must be non-negative")
        if self.color_seed is not None and self.color_seed < 0:
            raise ValueError("color_seed must be non-negative")
        for name in FACE_NAMES:
            level = getattr(self, name)
            if level is not None and level not in LEVELS:
                raise ValueError(f"{name} must be one of {LEVELS} or None, not {level!r}")

    def face_levels(self) -> dict[str, str]:
        """Level of every face, with the archetype's defaults filled in."""
        defaults = STYLES[self.archetype].face_levels
        return {name: getattr(self, name) or default
                for name, default in zip(FACE_NAMES, defaults)}
