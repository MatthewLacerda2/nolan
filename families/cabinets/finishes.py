"""What a cabinet is of, beside the woods and metals all furniture shares (core/furniture/styles.py), and the colours that comes in."""
from collections.abc import Iterable

from core.furniture.styles import SURFACES as SHARED
from core.furniture.styles import Surface, finish_colours
from core.streams import streams

SURFACES: dict[str, Surface] = {
    **SHARED,
    "enamel": Surface(0.45, 0.0),       # the painted steel of offices
    "laminate": Surface(0.4, 0.0),      # a printed sheet on chipboard: the pattern is a texture
    "ceramic": Surface(0.12, 0.0),      # glazed
    "card": Surface(0.8, 0.0),
}
MINE: dict[str, tuple[str, ...]] = {
    "enamel": ("#8b8f90", "#b9ae98", "#26282a", "#dcdad2", "#565c60", "#7c7768"),      # grey, putty, black, white, charcoal, olive
    "laminate": ("#e6e2d8", "#c9bfae", "#8f8a82", "#4a4744", "#b08a5e", "#dfe3df"),
    "ceramic": ("#efece4",), "card": ("#ece7d8",),
}


def colours_of(style: str, surfaces: Iterable[str], color_seed: int) -> dict[str, tuple[str, str]]:
    """The colour of each surface, that of all furniture of the style where it has that surface; and a second one."""
    paint = streams("cabinets", "any", color_seed)
    return {surface: (paint("own colour", surface).pick(MINE[surface]),) * 2 if surface in MINE else finish_colours(style, "indoor", surface, color_seed) for surface in surfaces}
