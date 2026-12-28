"""Vessel kinds, and the forms and materials of cups, as plain data. Nothing here touches bpy.

A **kind** is what a game asks for (`cup`); its **forms** are the archetypes a seed picks
among (a mug, a teacup, a goblet), each a row below with its own dimension ranges and
the structural options it draws from. A kind has a table of forms of its own, cups' here (`FORMS`),
pots' in `pots.py` and `vases.py`, and the recipe that makes them (`recipes.py`).

Dimensions are metres, measured on real vessels (REFERENCES.md, which says what is judged
by eye; `ratios.py` holds the proportions). A (lo, hi) pair is a range the seed draws from.
A tuple of names is the options the seed picks among; repeat a name to make it more likely.
`materials` maps each material the form comes in to (odds, wall thickness range).

Every kind declares two triangle counts: `triangle_suggestion`, what a typical seed
takes (a signal, printed beside the actual count), and `triangle_ceiling`, a hard limit
the tests hold for the heaviest spec. Reaching it means optimising, never trimming.
"""
from collections.abc import Mapping
from dataclasses import dataclass

from .pots import PLANTERS, PotForm
from .vases import VASES

Range = tuple[float, float]

# The structural options, by part. A form lists the ones it draws from.
WALLS = ("straight", "tapered", "rounded", "flared", "bellied", "tulip", "bowl")
FEATURES = ("none", "waist", "step", "bands", "grooves",    # turned with the wall
            "facets", "flutes", "ribs", "swirl")            # cut or pressed round it (relief.py)
FEET = ("flat", "ring", "set_in", "heavy", "pedestal", "stem")
RIMS = ("plain", "cut", "rolled", "flared")
HANDLES = ("none", "ear", "d", "loop", "angular")
STEMS = ("plain", "knop", "collar", "baluster")


@dataclass(frozen=True)
class Bowl:
    """The shape of a goblet's bowl, which brings its own proportions."""
    rim_diameter: Range
    aspect: Range           # the goblet's height / rim diameter
    share: Range            # the bowl's part of that height
    widest: Range           # widest / rim diameter
    foot: Range             # foot / rim diameter
    curve: tuple[tuple[float, float], ...]  # (share of the widest radius, of the bowl's height)


BOWLS: dict[str, Bowl] = {
    "u": Bowl((0.064, 0.078), (2.3, 3.2), (0.42, 0.52), (1.04, 1.12), (0.98, 1.12),
              ((0.38, 0.03), (0.62, 0.09), (0.83, 0.20), (0.95, 0.35), (1.0, 0.60))),
    "tulip": Bowl((0.060, 0.070), (2.9, 3.6), (0.42, 0.50), (1.24, 1.4), (1.08, 1.25),
                  ((0.38, 0.03), (0.64, 0.09), (0.86, 0.19), (0.96, 0.29), (1.0, 0.42))),
    "balloon": Bowl((0.066, 0.080), (2.7, 3.2), (0.44, 0.52), (1.18, 1.32), (1.0, 1.12),
                    ((0.40, 0.03), (0.66, 0.09), (0.87, 0.19), (0.96, 0.30), (1.0, 0.47))),
    "flute": Bowl((0.050, 0.057), (3.8, 4.25), (0.52, 0.62), (1.06, 1.16), (1.24, 1.38),
                  ((0.46, 0.08), (0.80, 0.30), (1.0, 0.62))),
    "coupe": Bowl((0.076, 0.083), (2.15, 2.5), (0.27, 0.34), (1.0, 1.02), (0.94, 1.04),
                  ((0.36, 0.05), (0.60, 0.14), (0.84, 0.35), (0.98, 0.72))),
}


@dataclass(frozen=True)
class Material:
    """What cups of one of SURFACES have in common."""
    label: str
    min_rim: float          # the thinnest rim the material holds, m
    rim_taper: Range        # rim thickness / wall thickness, never under min_rim
    rims: tuple[str, ...]   # the rims it can be given; another becomes a plain one
    base_round: Range       # the underside's outer edge radius
    floor_round: Range      # the inner floor's corner radius
    handle_section: float   # handle section scale (a metal handle is a thin strip)
    schemes: dict[str, float]       # how it is coloured, and the odds
    palette: tuple[tuple[str, float], ...]      # (hex, weight)
    max_rim: float = 1.0    # the thickest rim it is given, m
    no_features: tuple[str, ...] = ()       # what a wall this thin cannot carry


# what a vessel is made of: (roughness, metallic) of the Blender material that all of them share
SURFACES: dict[str, tuple[float, float]] = {
    "ceramic": (0.22, 0.0), "glass": (0.02, 0.0), "metal": (0.3, 1.0), "plastic": (0.45, 0.0),
    "terracotta": (0.88, 0.0), "concrete": (0.82, 0.0), "coated": (0.42, 0.0), "wood": (0.6, 0.0),
    "stoneware": (0.62, 0.0), "porcelain": (0.12, 0.0),
}


MATERIALS: dict[str, Material] = {
    "ceramic": Material(
        "Glazed ceramic (stoneware, porcelain)", min_rim=0.0018, rim_taper=(0.72, 0.85), rims=RIMS,
        base_round=(0.002, 0.004), floor_round=(0.006, 0.012), handle_section=1.0,
        schemes={"solid": 4, "two_tone": 3, "rim_band": 1.5, "bare_foot": 2},
        palette=(("#f4f2ec", 12), ("#ece4d2", 5), ("#1d1d1f", 4), ("#26354f", 3),
                 ("#8fa38c", 2.5), ("#b8573a", 2), ("#d9c7a3", 2), ("#6f7e8c", 2),
                 ("#a8322d", 1.5), ("#e9d36a", 1), ("#4f6b5a", 1.5), ("#c9b8d9", 0.8))),
    "glass": Material(
        "Glass (opaque surface by convention)", min_rim=0.001, rim_taper=(0.4, 0.6), max_rim=0.0015, rims=("plain", "cut", "flared"),
        base_round=(0.001, 0.002), floor_round=(0.003, 0.008), handle_section=1.1,
        schemes={"solid": 10, "rim_band": 1},
        # darker than clear glass is said to be: opaque, it reads as glass by what it reflects,
        # and on a pale body the reflections drown
        palette=(("#8fa3a6", 12), ("#7b9094", 6), ("#a4b5b4", 4), ("#5f8069", 2), ("#42618f", 1.6),
                 ("#9c6a35", 1.5), ("#565d61", 1.5), ("#96606c", 0.8))),
    "metal": Material(
        "Metal (stainless steel, pewter, copper)", min_rim=0.0006, rim_taper=(1.0, 1.0), rims=("plain", "rolled", "flared"),
        no_features=("grooves", "facets", "flutes", "ribs", "swirl"),
        base_round=(0.001, 0.002), floor_round=(0.003, 0.006), handle_section=0.55,
        schemes={"solid": 1},
        palette=(("#c9ccce", 10), ("#a9abab", 4), ("#8c8f91", 3), ("#c27a52", 2),
                 ("#c9a45c", 1.5))),
    "plastic": Material(
        "Plastic (melamine, polypropylene)", min_rim=0.0012, rim_taper=(0.8, 0.95), rims=RIMS,
        base_round=(0.0015, 0.003), floor_round=(0.004, 0.008), handle_section=0.9,
        schemes={"solid": 7, "two_tone": 3},
        palette=(("#e63b2e", 2), ("#2f7fd8", 2), ("#3aa55c", 2), ("#f2c230", 2),
                 ("#f28c28", 1.5), ("#8e5bc6", 1), ("#f2f2ee", 3), ("#2a2a2c", 1.5),
                 ("#ef8fb0", 1))),
}


@dataclass(frozen=True)
class Form:
    """One archetype of a kind. Immutable; a bad row raises on import."""
    label: str
    height: Range               # overall, the saucer not included
    rim_diameter: Range         # outer, at the rim
    aspect: Range               # height / rim diameter, bounding the two draws above
    base_ratio: Range           # bottom diameter / rim diameter, of every wall but a straight one
    floor: Range                # floor thickness above the foot
    capacity: Range             # brim-full, ml: what the tests hold the inner profile to
    walls: tuple[str, ...]      # of WALLS, or of BOWLS on a stem
    feet: tuple[str, ...]
    rims: tuple[str, ...]
    handles: tuple[str, ...]
    features: dict[str, float]  # what the wall carries, and the odds
    materials: dict[str, tuple[float, Range]]   # name: (odds, wall thickness)
    handle_past: Range = (0.0, 0.0)     # how far the handle stands out past the rim, m
    handle_half: Range = (0.0, 0.0)     # half its thickness, before the material's share, m
    opening: float = 0.0        # the least room for fingers inside the handle, m2
    saucer: float = 0.0         # chance of a saucer
    saucer_diameter: Range = (0.0, 0.0)
    stems: tuple[str, ...] = ()     # goblets

    def features_in(self, material: str) -> dict[str, float]:
        """The features it takes in a material, with their odds."""
        return {f: odds for f, odds in self.features.items()
                if f not in MATERIALS[material].no_features}

    def saucer_in(self, material: str) -> bool:
        """Whether it may have a saucer in a material."""
        return self.saucer > 0

    def __post_init__(self) -> None:
        for name, choices, allowed in (("walls", self.walls, tuple(BOWLS) if self.stems else WALLS), ("feet", self.feet, FEET),
                                       ("rims", self.rims, RIMS),
                                       ("handles", self.handles, HANDLES),
                                       ("features", self.features, FEATURES),
                                       ("stems", self.stems, STEMS)):
            bad = sorted(set(choices) - set(allowed))
            if bad:
                raise ValueError(f"form {self.label!r}: unknown {name} {bad}; choose from {allowed}")
        for name, (odds, wall) in self.materials.items():
            if name not in MATERIALS:
                raise ValueError(f"form {self.label!r}: unknown material {name!r}")
            if odds <= 0 or not 0 < wall[0] <= wall[1]:
                raise ValueError(f"form {self.label!r}: material {name!r} needs positive "
                                 f"odds and a wall range lo <= hi, got {odds}, {wall}")
            if wall[0] < MATERIALS[name].min_rim:
                raise ValueError(f"form {self.label!r}: a {name} wall of {wall[0] * 1000:.1f} mm "
                                 f"is thinner than the {MATERIALS[name].min_rim * 1000:.1f} mm "
                                 f"rim {name} holds; raise the range")
            if not self.features_in(name):
                raise ValueError(f"form {self.label!r}: none of its features can be made in {name}")
        if self.saucer > 0 and not 0 < self.saucer_diameter[0] <= self.saucer_diameter[1]:
            raise ValueError(f"form {self.label!r}: a saucer needs a saucer_diameter range")
        if set(self.handles) != {"none"} and not 0 < self.handle_half[0] <= self.handle_past[0]:
            raise ValueError(f"form {self.label!r}: a handle needs handle_past and handle_half")
        if ("stem" in self.feet) != bool(self.stems):
            raise ValueError(f"form {self.label!r}: a stemmed foot and stem styles go together")


FORMS: dict[str, Form] = {
    "mug": Form(
        "Mug: a tall cup with a handle, for coffee or tea",
        height=(0.083, 0.115), rim_diameter=(0.075, 0.095), aspect=(0.95, 1.45),
        base_ratio=(0.6, 0.82), floor=(0.005, 0.008), capacity=(250, 600),
        walls=("straight", "straight", "tapered", "rounded", "rounded", "flared", "bellied",
               "tulip"),
        feet=("flat", "ring", "set_in", "set_in"),
        rims=("plain", "plain", "plain", "rolled", "flared"),
        handles=("ear", "ear", "d", "d", "loop", "angular"),
        features={"none": 3, "waist": 1, "step": 1, "bands": 1, "grooves": 1.5},
        materials={"ceramic": (0.8, (0.0038, 0.0055)), "metal": (0.1, (0.0009, 0.0013)),
                   "glass": (0.07, (0.003, 0.004)), "plastic": (0.03, (0.0022, 0.003))},
        handle_past=(0.029, 0.037), handle_half=(0.004, 0.0052), opening=650e-6),
    "teacup": Form(
        "Teacup: wide and shallow on a foot, with a small handle and usually a saucer",
        height=(0.056, 0.076), rim_diameter=(0.082, 0.105), aspect=(0.59, 0.9),
        base_ratio=(0.51, 0.62), floor=(0.004, 0.006), capacity=(150, 340),
        walls=("bowl", "bowl", "rounded", "flared", "tulip"),
        feet=("pedestal", "pedestal", "ring"),
        rims=("plain", "plain", "flared"), handles=("loop", "ear", "ear"),
        features={"none": 6, "bands": 1, "grooves": 1},
        materials={"ceramic": (1.0, (0.0022, 0.0032))},
        handle_past=(0.0235, 0.031), handle_half=(0.0025, 0.0032),
        saucer=0.85, saucer_diameter=(0.14, 0.165)),
    "espresso": Form(
        "Espresso cup: small and thick-walled, with a small handle and often a saucer",
        height=(0.046, 0.08), rim_diameter=(0.053, 0.07), aspect=(0.68, 1.35),
        base_ratio=(0.56, 0.72), floor=(0.006, 0.009), capacity=(60, 140),
        walls=("tapered", "rounded", "rounded", "bellied", "tulip"),
        feet=("flat", "ring", "set_in", "pedestal"), rims=("plain", "plain", "rolled"),
        handles=("loop", "ear", "ear", "angular"),
        features={"none": 3, "waist": 1, "step": 1, "bands": 1, "grooves": 1},
        materials={"ceramic": (1.0, (0.0038, 0.005))},
        handle_past=(0.018, 0.026), handle_half=(0.0025, 0.0031),
        saucer=0.75, saucer_diameter=(0.115, 0.135)),
    "tumbler": Form(
        "Tumbler: a handleless glass on a heavy base, from a low rocks glass to a highball",
        height=(0.075, 0.16), rim_diameter=(0.07, 0.09), aspect=(0.97, 2.08),
        base_ratio=(0.67, 0.92), floor=(0.008, 0.016), capacity=(160, 560),
        walls=("straight", "tapered", "tapered", "bellied"), feet=("flat", "flat", "heavy"),
        rims=("plain", "plain", "cut"), handles=("none",),
        features={"facets": 3, "flutes": 2, "ribs": 2, "swirl": 1.5, "waist": 1.5, "step": 1.5,
                  "bands": 1.5, "grooves": 1.5},
        materials={"glass": (0.75, (0.0026, 0.0036)), "plastic": (0.25, (0.0022, 0.003))}),
    "goblet": Form(
        "Goblet: a bowl on a stem and foot, a wine glass or a metal chalice",
        height=(0.155, 0.232), rim_diameter=(0.05, 0.083), aspect=(2.15, 4.25),
        base_ratio=(0.94, 1.38), floor=(0.004, 0.008), capacity=(120, 600),
        walls=("u", "u", "tulip", "balloon", "flute", "coupe"), feet=("stem",),
        rims=("plain",), handles=("none",), stems=("plain", "plain", "knop", "collar", "baluster"),
        features={"none": 1},
        materials={"glass": (0.75, (0.0013, 0.0018)), "metal": (0.25, (0.001, 0.0015))}),
    "beaker": Form(
        "Beaker: a handleless cup, ceramic, metal or plastic",
        height=(0.085, 0.12), rim_diameter=(0.07, 0.088), aspect=(1.05, 1.6),
        base_ratio=(0.66, 0.88), floor=(0.004, 0.007), capacity=(220, 520),
        walls=("straight", "tapered", "rounded", "bellied", "flared"),
        feet=("flat", "ring", "set_in"),
        rims=("plain", "plain", "rolled"), handles=("none",),
        features={"waist": 1.5, "step": 1.5, "bands": 1.5, "grooves": 2, "facets": 1.5,
                  "flutes": 1, "ribs": 1, "swirl": 1.5},
        materials={"ceramic": (0.5, (0.0038, 0.0052)), "metal": (0.25, (0.0008, 0.0012)),
                   "plastic": (0.25, (0.0022, 0.003))}),
}


@dataclass(frozen=True)
class Kind:
    """What a game asks for; the seed picks one of its forms."""
    label: str
    description: str
    recipe: str                     # of recipes.RECIPES
    rows: Mapping[str, Form | PotForm]
    forms: tuple[str, ...]          # the forms the seed picks among, repeated for odds
    triangle_suggestion: int
    coarser_suggestions: tuple[int, ...]    # the same at levels 1 and 2
    triangle_ceiling: int

    def __post_init__(self) -> None:
        bad = sorted(set(self.forms) - set(self.rows))
        if bad:
            raise ValueError(f"kind {self.label!r}: unknown forms {bad}")
        made_of = {m for form in self.rows.values() for m in form.materials}
        if made_of - set(SURFACES):
            raise ValueError(f"kind {self.label!r}: no surface for {sorted(made_of - set(SURFACES))}")


KINDS: dict[str, Kind] = {
    "cup": Kind(
        "Cup", "A drinking vessel: mug, teacup, espresso cup, tumbler, goblet or beaker",
        recipe="cup", rows=FORMS,
        forms=("mug", "mug", "mug", "teacup", "teacup", "espresso", "espresso", "tumbler",
               "tumbler", "goblet", "goblet", "beaker"),
        triangle_suggestion=9000, coarser_suggestions=(2500, 1200), triangle_ceiling=45000),
    "planter": Kind(
        "Planter", "What a plant grows in: flowerpot, cylinder, bowl, jar, urn, tub or trough",
        recipe="pot", rows=PLANTERS,
        forms=("classic", "classic", "cylinder", "cylinder", "bowl", "jar", "urn", "tub", "tub", "trough"),
        triangle_suggestion=10000, coarser_suggestions=(2400, 1200), triangle_ceiling=60000),
    "vase": Kind(
        "Vase", "For cut flowers: bottle, cylinder, trumpet, bellied, jug, bud vase or footed",
        recipe="pot", rows=VASES,
        forms=("bottle", "bottle", "cylinder", "cylinder", "trumpet", "trumpet", "bellied", "bellied", "bellied", "jug", "jug",
               "bud", "bud", "footed"),
        triangle_suggestion=9000, coarser_suggestions=(2400, 1200), triangle_ceiling=60000),
}
