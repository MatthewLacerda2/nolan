"""What every species of the family says of itself, whichever recipe grows it. Pure Python."""
from collections.abc import Mapping
from dataclasses import dataclass

Range = tuple[float, float]


@dataclass(frozen=True, kw_only=True)
class Species:
    label: str
    forms: Mapping[str, float]          # what it is grown or clipped to, and the odds
    greens: tuple[str, ...]
    bark: Mapping[str, str]             # the colours of `core.vegetation.paint.furrowed`
    triangle_suggestion: int
    triangle_ceiling: int
    coarser_suggestions: tuple[int, int]        # triangles at levels 1 and 2
    winter: str = ""                    # what an evergreen's green goes towards in winter; "" where it stays
