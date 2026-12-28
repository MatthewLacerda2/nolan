"""The coffee tables as data: low ones, before a sofa, that nobody sits at. Pure Python."""
from .bases import IN, LEANS, NOBODY, OUT, SLATS, SOFT, WOOD, Design, Kind, Size

WOODEN_TOP = {("slab", "wood"): 1}

COFFEE = Kind(
    label="Coffee table",
    sizes={"round": Size((0.62, 1.05)), "square": Size((0.65, 1.05)), "rectangular": Size((0.95, 1.40), 0.36, 0.20, 0.06),
           "oval": Size((1.00, 1.40), 0.36, 0.22, 0.05), "free": Size((0.95, 1.35), 0.30, 0.36, 0.05)},
    shapes={"round": 1, "square": 1, "rectangular": 1, "oval": 1, "free": 1},
    height=(0.38, 0.46), leg=0.80, sitter=NOBODY, persons=(0, 0), lean=LEANS,
    fittings={
        "drawers": {"none": 4, "one": 2, "two": 3, "three": 1, "four": 1, "niche": 2},
        "nest": {"none": 2, "low": 1},
        "shelf": {"none": 1, "board": 1},
    },
    designs=(
        Design("bistro", IN, 3, {"claws": 1, "cast": 1, "disc": 1}, {"round": 2, "square": 1}, {("slab", "stone"): 3, ("slab", "wood"): 2}, {"metal": 1},
               {"band": 3, "bullnose": 1, "eased": 1}, {"brass": 3, "steel": 1}),
        Design("bistro", IN, 2, {"turned": 1, "drum": 1}, {"round": 1, "square": 1}, {("slab", "stone"): 1, ("slab", "wood"): 2}, {"wood": 1}, SOFT),
        Design("bistro", OUT, 2, {"loop": 1, "disc": 1, "square": 1}, {"round": 1, "square": 1, "rectangular": 1}, {("slats", "metal"): 1, ("slab", "metal"): 1, ("slab", "stone"): 1},
               {"metal": 1}),
        Design("farmhouse", IN, 5, {"turned": 3, "square": 2, "tapered": 2}, {"rectangular": 3, "square": 1}, WOOD, {"wood": 3, "paint": 2}, SOFT),
        Design("farmhouse", IN, 3, {"box": 2, "drum": 1, "plinth": 1}, {"rectangular": 2, "round": 1, "square": 1}, WOODEN_TOP, {"wood": 3, "paint": 2}, SOFT),
        Design("farmhouse", OUT, 2, {"square": 1, "tapered": 1, "splayed": 1}, {"rectangular": 2, "square": 1}, SLATS, {"wood": 3, "paint": 1}),
        Design("mid_century", IN, 5, {"pegs": 4, "splayed": 2}, {"rectangular": 1, "oval": 2, "free": 3, "round": 2}, {("slab", "wood"): 4, ("slab", "stone"): 1}, {"wood": 1}, SOFT),
        Design("mid_century", IN, 3, {"fins": 2, "tulip": 2}, {"round": 2, "oval": 2, "free": 2}, {("slab", "glass"): 2, ("slab", "wood"): 2, ("slab", "stone"): 1},
               {"wood": 2, "metal": 2}, {"eased": 1, "bullnose": 1}),
        Design("mid_century", OUT, 1, {"tulip": 1, "splayed": 1}, {"round": 1}, {("slab", "metal"): 1, ("slab", "stone"): 1}, {"metal": 1}),
        Design("industrial", IN, 4, {"pegs": 2, "loop": 2, "square": 2}, {"rectangular": 3, "square": 1, "round": 1}, {("slab", "wood"): 2, ("boards", "wood"): 1, ("slab", "steel"): 1},
               {"metal": 3, "steel": 1}, {"square": 2, "eased": 1}),
        Design("industrial", IN, 2, {"drum": 2, "disc": 1}, {"round": 1}, {("slab", "wood"): 2, ("slab", "steel"): 1, ("slab", "metal"): 1}, {"metal": 2, "steel": 1},
               {"square": 1, "band": 1}),
        Design("modern", IN, 5, {"plinth": 3, "drum": 3, "fins": 2}, {"round": 2, "square": 1, "rectangular": 2, "oval": 1, "free": 2},
               {("slab", "wood"): 2, ("slab", "stone"): 3, ("slab", "paint"): 1, ("slab", "concrete"): 1}, {"wood": 3, "paint": 2, "stone": 2, "concrete": 1}, {"square": 1, "eased": 1}),
        Design("modern", IN, 4, {"loop": 2, "pegs": 1, "box": 2, "waterfall": 2}, {"rectangular": 3, "square": 1, "round": 1},
               {("slab", "wood"): 3, ("slab", "stone"): 1, ("slab", "glass"): 1, ("slab", "paint"): 1}, {"metal": 2, "steel": 1, "wood": 2, "paint": 1}, {"square": 1, "eased": 1}),
        Design("modern", OUT, 4, {"loop": 2, "square": 2, "drum": 1, "plinth": 1}, {"rectangular": 2, "square": 1, "round": 1},
               {("slats", "wood"): 1, ("slats", "metal"): 1, ("slab", "concrete"): 1, ("slab", "metal"): 1}, {"metal": 2, "concrete": 1}),
        Design("traditional", IN, 4, {"turned": 2, "tapered": 2, "claws": 1}, {"rectangular": 2, "oval": 1, "round": 1, "square": 1}, WOODEN_TOP, {"wood": 5, "paint": 1}, SOFT),
        Design("modern", OUT, 2, {"drum": 2, "fins": 1, "plinth": 1}, {"round": 2, "square": 1, "rectangular": 1, "free": 1}, {("slab", "wood"): 2, ("slab", "stone"): 1},
               {"wood": 3, "concrete": 1}),
        Design("mid_century", OUT, 2, {"pegs": 1, "drum": 1}, {"round": 2, "free": 1, "oval": 1}, {("slab", "wood"): 1, ("slab", "metal"): 1, ("slab", "stone"): 1}, {"metal": 2, "wood": 1}),
        Design("traditional", OUT, 2, {"turned": 1, "square": 1}, {"rectangular": 1, "square": 1}, SLATS, {"wood": 2, "paint": 1}),
    ),
    triangle_suggestion=5_000, coarser_suggestions=(1_000, 500), triangle_ceiling=60_000,
)
