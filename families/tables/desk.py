"""The desks as data: for one who sits at the front, at home and in an office. Pure Python."""
from .bases import IN, OFFICE, SOFT, WOOD, Design, Kind, Size

WOODEN_TOP = {("slab", "wood"): 1}
BOTH_TOPS = {("slab", "wood"): 3, ("slab", "paint"): 1}

DESK = Kind(
    label="Desk",
    sizes={"rectangular": Size((1.05, 1.80), 0.46, 0.17, 0.05), "corner": Size((1.52, 1.85), 0.75, 0.52, 0.10)},
    shapes={"rectangular": 1, "corner": 1},
    height=(0.740, 0.765), leg=0.92, sitter=OFFICE, persons=(1, 1), lean=25.0,
    fittings={
        "drawers": {"none": 3, "one": 2, "two": 3, "three": 2, "niche": 1},
        "stack": {"aaa": 3, "aab": 4, "ab": 2, "aaaa": 1},
        "panel": {"none": 2, "half": 2, "full": 1},
        "pigeonholes": {"none": 5, "open": 1, "drawers": 1},
        "hole": {"none": 3, "one": 2, "two": 1},
    },
    designs=(
        Design("bistro", IN, 3, {"turned": 2, "tapered": 2}, {"rectangular": 1}, {("slab", "wood"): 3, ("slab", "paint"): 1}, {"wood": 3, "paint": 1}, SOFT, less=("hole",)),
        Design("bistro", IN, 2, {"loop": 1, "pegs": 1}, {"rectangular": 1}, {("slab", "wood"): 3, ("slab", "stone"): 1}, {"metal": 1}, {"band": 1, "eased": 1}, {"brass": 1},
               less=("hole",)),
        Design("farmhouse", IN, 4, {"turned": 3, "square": 2, "tapered": 2}, {"rectangular": 1}, WOOD, {"wood": 3, "paint": 2}, SOFT, stretchers={"none": 4, "ends": 1}),
        Design("farmhouse", IN, 3, {"horses": 1}, {"rectangular": 1}, WOOD, {"wood": 3, "paint": 2}),
        Design("farmhouse", IN, 3, {"cases": 1}, {"rectangular": 1}, WOODEN_TOP, {"wood": 2, "paint": 3}, SOFT),
        Design("mid_century", IN, 4, {"pegs": 3, "splayed": 1, "tapered": 2}, {"rectangular": 1}, WOODEN_TOP, {"wood": 1}, SOFT),
        Design("mid_century", IN, 4, {"cases": 2, "panels": 1}, {"rectangular": 1}, WOODEN_TOP, {"wood": 4, "metal": 1}),
        Design("industrial", IN, 4, {"horses": 2, "square": 2, "loop": 2, "pegs": 1}, {"rectangular": 1}, {("slab", "wood"): 2, ("boards", "wood"): 1}, {"metal": 3, "steel": 1},
               {"square": 2, "eased": 1}),
        Design("industrial", IN, 3, {"cases": 1}, {"rectangular": 1}, {("slab", "wood"): 2, ("slab", "steel"): 1}, {"metal": 1}, {"square": 1, "band": 1}),
        Design("industrial", IN, 2, {"posts": 1, "cases": 1}, {"corner": 1}, WOODEN_TOP, {"metal": 1}, {"square": 2, "eased": 1}),
        Design("modern", IN, 4, {"lift": 4, "loop": 2, "square": 1, "pegs": 1}, {"rectangular": 1}, {("slab", "wood"): 3, ("slab", "paint"): 2}, {"metal": 3, "steel": 1},
               {"square": 1, "eased": 1}),
        Design("modern", IN, 3, {"panels": 2, "cases": 3}, {"rectangular": 1}, BOTH_TOPS, {"wood": 2, "paint": 2, "metal": 1}, {"square": 1, "eased": 1}),
        Design("modern", IN, 3, {"panels": 1, "cases": 2, "posts": 1}, {"corner": 1}, BOTH_TOPS, {"wood": 2, "paint": 2, "metal": 2}, {"square": 1, "eased": 1}),
        Design("modern", IN, 1, {"loop": 1, "horses": 1}, {"rectangular": 1}, {("slab", "glass"): 1}, {"steel": 1, "metal": 1}, {"square": 1}),
        Design("traditional", IN, 5, {"cases": 1}, {"rectangular": 1}, WOODEN_TOP, {"wood": 5, "paint": 1}, SOFT, less=("hole",)),
        Design("traditional", IN, 4, {"turned": 2, "tapered": 2}, {"rectangular": 1}, WOODEN_TOP, {"wood": 5, "paint": 1}, SOFT, less=("hole", "panel")),
    ),
    triangle_suggestion=6_000, coarser_suggestions=(1_000, 500), triangle_ceiling=80_000,
)
