"""The styles furniture is bought in, as data: what each is made of and the colours it comes in, indoors and
outdoors. Nothing here is of a chair. Pure Python.

**What matches.** `finish_colours` draws from the style, the place, the surface and the `color_seed` alone, so two
pieces of furniture that share those four are of the same colours, whatever their family, kind and seed: the wood
of a stool is the wood of a chair. **What does not**: which surface a frame, a top or a pad is of, as the seed picks that.
A chair of wood and one of metal match only in what both have. A piece whose `color_seed` is not given uses its seed, so
a set is asked for with one `color_seed`.
"""
from dataclasses import dataclass

from core.streams import streams

PLACES: tuple[str, ...] = ("indoor", "outdoor")


@dataclass(frozen=True)
class Surface:
    """How a material takes the light."""

    roughness: float
    metallic: float


SURFACES: dict[str, Surface] = {
    "wood": Surface(0.45, 0.0),         # stained or oiled, its grain a texture
    "paint": Surface(0.5, 0.0),         # painted wood
    "metal": Surface(0.4, 0.0),         # powder-coated or enamelled
    "steel": Surface(0.25, 1.0),        # bare: chromed, brushed or galvanised
    "rattan": Surface(0.4, 0.0),        # poles of cane, bent and varnished
    "cane": Surface(0.6, 0.0),          # split and woven
    "cord": Surface(0.8, 0.0),          # rush and paper cord
    "wicker": Surface(0.45, 0.0),       # woven plastic, for outdoors
    "fabric": Surface(0.9, 0.0),
    "leather": Surface(0.5, 0.0),
    "canvas": Surface(0.85, 0.0),       # cloth for outdoors
    "rubber": Surface(0.8, 0.0),
    "concrete": Surface(0.85, 0.0),
    "stone": Surface(0.25, 0.0),        # polished: marble, granite, slate
    "glass": Surface(0.05, 0.0),
    "brass": Surface(0.3, 1.0),
    "plastic": Surface(0.45, 0.0),      # moulded, fine-grained
    "mesh": Surface(0.75, 0.0),         # a net stretched over a frame, its holes a texture
}
WEATHERPROOF: frozenset[str] = frozenset({"wood", "paint", "metal", "steel", "rattan", "wicker", "rubber", "concrete", "canvas",
                                     "stone", "glass", "brass"})

Colours = dict[str, tuple[str, ...]]        # surface -> what it comes in; of wicker, the pale one first
CORD: tuple[str, ...] = ("#b89a62", "#c9ae7a", "#a88850")
CANE: tuple[str, ...] = ("#d2b47e", "#c8a566")
RATTAN: tuple[str, ...] = ("#c08a4c", "#a9713a", "#8a5630")
RUBBER: tuple[str, ...] = ("#1d1d1d",)
CANVAS: tuple[str, ...] = ("#d9d2c0", "#8b9296", "#3c4a5a", "#6f7f6a", "#b5653f", "#efece3")
CONCRETE: tuple[str, ...] = ("#a8a49a", "#969389", "#b8b2a4")
STONE: tuple[str, ...] = ("#e8e5de", "#d3cbbb", "#37383a", "#8d8a84", "#4c5a50", "#7a4a40")
GLASS: tuple[str, ...] = ("#1c2422",)
BRASS: tuple[str, ...] = ("#b08d4a",)
PLASTIC: tuple[str, ...] = ("#1d1e20", "#1d1e20", "#26282b", "#5f6367", "#dfdfdb")
MESH: tuple[str, ...] = ("#202225", "#202225", "#5b6167", "#8d9296", "#3d5a73", "#7b3b34")


@dataclass(frozen=True)
class Style:
    label: str
    places: dict[str, float]            # place -> how common the style is there
    colours: Colours
    outdoor: Colours                    # what differs out of doors


STYLES: dict[str, Style] = {
    "bistro": Style(
        "Bistro", {"indoor": 1.0, "outdoor": 2.0},
        {"wood": ("#5a3420", "#2b1a12", "#7a4a2a", "#a87a4a"), "paint": ("#171717", "#6b1f1c"),
         "metal": ("#1b1b1b", "#7a2020", "#24402f"), "steel": ("#b9bcbe",), "cane": CANE, "cord": CORD,
         "wicker": ("#e4dcc8", "#1f1f1f", "#7d2a22", "#23483a"), "leather": ("#3a1c16", "#1b1a19"),
         "fabric": ("#6e2b2a", "#2f3d35", "#2f4356", "#b08a3e")},
        {"metal": ("#1b1b1b", "#a32a22", "#1f5a41", "#e8e3d6", "#d9a521", "#3f6f8f", "#8fa88a", "#c4562a"),
         "wood": ("#a9713f", "#8a5a34")}),
    "farmhouse": Style(
        "Farmhouse", {"indoor": 1.0, "outdoor": 0.8},
        {"wood": ("#a87845", "#7d522c", "#c39a62", "#54351f"),
         "paint": ("#e9e4d6", "#6f8478", "#2e3438", "#8fa3ad", "#7c3b30", "#c9b98f"),
         "metal": ("#2a2a2a",), "steel": ("#9a9c9c",), "cane": CANE, "cord": CORD, "wicker": ("#c6b28a",),
         "leather": ("#6a4326",), "fabric": ("#b9ad97", "#7e8a8c", "#d8d0be", "#8c9a86")},
        {"wood": ("#9b7650", "#8d8272", "#a9713f")}),
    "mid_century": Style(
        "Mid-century", {"indoor": 1.0, "outdoor": 0.6},
        {"wood": ("#8a5230", "#a96c3c", "#c79a62", "#6a3c22"), "paint": ("#1e1e1e", "#e7e2d5"),
         "metal": ("#202020", "#e6e2d8"), "steel": ("#c0c2c4",), "cane": CANE,
         "cord": ("#cdb88c", "#25221f", "#bda574"), "wicker": ("#d8c69c",),
         "leather": ("#8c5128", "#1f1c1a"), "fabric": ("#c08a2c", "#4d6a63", "#a5502e", "#7f8386", "#d8cfbd")},
        {"metal": ("#202020", "#e6e2d8", "#4d7a78", "#c98f2b"), "wicker": ("#d8c69c", "#2a2826", "#9aa39a")}),
    "industrial": Style(
        "Industrial", {"indoor": 1.0, "outdoor": 1.0},
        {"wood": ("#7a5231", "#96693d", "#5a3d26"), "paint": ("#2b2b2b",),
         "metal": ("#2b2d2f", "#8d1f1a", "#365064", "#d8d5cb", "#b8862b", "#49594a"),
         "steel": ("#a7aaab", "#8f9395"), "cane": CANE, "cord": CORD, "wicker": ("#3a3835",),
         "leather": ("#5a3620", "#24201d"), "fabric": ("#4a4c4e", "#7d7468", "#8a4f30")}, {}),
    "modern": Style(
        "Modern", {"indoor": 1.0, "outdoor": 0.9},
        {"wood": ("#cfae7c", "#dcc6a0", "#5e4634", "#2e2723"), "paint": ("#ecebe6", "#1c1c1c", "#8b9a8f"),
         "metal": ("#1a1a1a", "#e9e8e4", "#6f7472", "#b7a48a"), "steel": ("#c6c8ca",), "cane": CANE, "cord": CORD,
         "wicker": ("#d6d0c4", "#3d3c3a"), "leather": ("#1d1c1b", "#d9d2c6", "#93603a"),
         "fabric": ("#8d9094", "#d5cfc3", "#3b4248", "#5d7264", "#b0673f")},
        {"wood": ("#b98a55", "#a0774c")}),
    "traditional": Style(
        "Traditional", {"indoor": 1.0, "outdoor": 0.5},
        {"wood": ("#4a2416", "#5f3019", "#3a2015", "#7a4526"), "paint": ("#ece6d6", "#23282a"),
         "metal": ("#1d1f1e",), "steel": ("#a5a59f",), "cane": CANE, "cord": CORD, "wicker": ("#8a6a44",),
         "leather": ("#5b231b", "#2c3a2c", "#4b2d1b"),
         "fabric": ("#7d2c30", "#8c7a4e", "#34465c", "#c9b999", "#50603f")},
        {"wood": ("#a9713f", "#9a7f5c", "#8d8272"), "paint": ("#ece6d6", "#2d4336", "#23282a")}),
}


def colours(style: str, place: str, surface: str) -> tuple[str, ...]:
    """What a surface comes in, in a style, at a place."""
    anywhere = {"rubber": RUBBER, "rattan": RATTAN, "concrete": CONCRETE, "canvas": CANVAS, "stone": STONE, "glass": GLASS,
                "brass": BRASS, "plastic": PLASTIC, "mesh": MESH}
    if surface in anywhere:
        return anywhere[surface]
    row = STYLES[style]
    return (row.outdoor if place == "outdoor" else {}).get(surface) or row.colours[surface]


def finish_colours(style: str, place: str, surface: str, color_seed: int) -> tuple[str, str]:
    """The colour of a surface, and the second one of a two-coloured weave, one of the two always the palest."""
    paint, shades = streams("furniture", "any", color_seed), colours(style, place, surface)
    first = paint("colour", style, place, surface).pick(shades)
    if first != shades[0]:
        return first, shades[0]
    return first, paint("second colour", style, place, surface).pick(shades[1:] or shades)
