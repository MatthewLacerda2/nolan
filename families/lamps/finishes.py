"""What a lamp is of, beside the woods and metals all furniture shares (core/furniture/styles.py), and the colours that comes in."""
from collections.abc import Mapping

from core.furniture.styles import SURFACES as SHARED
from core.furniture.styles import Surface, colours, finish_colours
from core.streams import streams

SURFACES: dict[str, Surface] = {
    **SHARED,
    "ceramic": Surface(0.18, 0.0),      # glazed
    "blown": Surface(0.08, 0.0),        # a body of coloured glass, opaque as all glass here
    "linen": Surface(0.9, 0.0),         # a cloth shade, lit from inside
    "milk": Surface(0.25, 0.0),         # white glass that glows all over
    "tinted": Surface(0.12, 0.0),       # coloured glass, cased in white
    "clear": Surface(0.05, 0.0),        # the one glass that is seen through, as its bulb shows
    "bulb": Surface(0.3, 0.0),
    "sleeve": Surface(0.6, 0.0),        # of a candle
}
CLEAR = 0.25            # how opaque clear glass is

PALE = ("#efe6d2", "#f4efe4", "#e3d7bd", "#ece4d6")
LINEN = {
    "bistro": (*PALE, "#7b2320", "#22382e", "#1c1b1a"), "farmhouse": (*PALE, "#cdbd9c", "#a9b0a0"), "mid_century": (*PALE, "#c58a34", "#b5583a", "#d8cfbd"),
    "industrial": (*PALE, "#5a5650", "#2a2928"), "modern": (*PALE, "#f4f2ee", "#8f9092", "#242424"), "traditional": (*PALE, *PALE, "#6d2a28", "#2d4033", "#2a3444"),
}
CERAMIC = {
    "bistro": ("#efeadd", "#1f3a34", "#7a2a26"), "farmhouse": ("#ece6d8", "#8ea09a", "#c9b48f", "#56687a", "#b9a58a"),
    "mid_century": ("#c77a34", "#3f6f6c", "#d9cdb0", "#7a8a4a", "#a34a2e", "#2f3f4a"), "industrial": ("#6d6a66", "#34383a", "#b3ada2"),
    "modern": ("#efece6", "#2a2a2b", "#b9b2a6", "#7d8a86", "#c2a28c"), "traditional": ("#e9e4d6", "#2f4a6a", "#35543f", "#7b2b2b", "#c9a85a", "#1f2a3a"),
}
BLOWN = ("#4d7a6a", "#36567a", "#b8772c", "#7f9aa0", "#5a2f3a", "#a9b7a4")
TINTED = {"traditional": ("#1f6b41", "#1f6b41", "#b8742a", "#27508a"), "bistro": ("#1f6b41", "#8e2a22", "#c9862f")}
SMOKE = ("#c08a45", "#6f7472", "#7fa09a", "#a85a3c")
GILT = "#c9a45a"

Colour = tuple[str, str]        # and that of its second face


def lamp_colours(style: str, of: Mapping[str, str], color_seed: int) -> dict[str, Colour]:
    """The colours of each role by the surface it is `of`: the ones all furniture of the style has where it has that surface, but for a metal
    shade, which has one of its own half the time."""
    paint = streams("lamps", "any", color_seed)
    mine = {"linen": LINEN[style], "ceramic": CERAMIC[style], "blown": BLOWN, "milk": ("#f3efe4", "#f6f4ee"), "clear": ("#e9efec",),
            "tinted": TINTED.get(style, SMOKE), "bulb": ("#fff1d6",), "sleeve": ("#f0ead8", "#f5f2ea")}
    shared = {surface: finish_colours(style, "indoor", surface, color_seed)[0] for surface in dict.fromkeys(of.values()) if surface not in mine}
    out = {}
    for role, surface in of.items():
        if role == "cord":
            first = paint("cord").pick(("#1b1b1b", "#1b1b1b", "#e9e4d8", "#7a5a38"))
        else:
            first = shared.get(surface) or paint("glass or cloth", surface).pick(mine[surface])
        second = first
        if role == "shade" and surface not in mine:         # white inside, or gilt
            if surface == "metal" and paint("shade apart").chance(0.6):
                first = paint("shade colour").pick((*colours(style, "outdoor", "metal"), *colours(style, "indoor", "metal")))
            second = GILT if surface == "brass" or paint("gilt inside").chance(0.2) else "#efece2"
        out[role] = first, second
    return out
