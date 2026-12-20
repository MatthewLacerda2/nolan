"""Vessel kinds, their forms and materials, as plain data. plan.py reads these; nothing
here touches bpy.

A **kind** is what a game asks for (`cup`); its **forms** are the archetypes a seed picks
among (a mug, a teacup, a goblet), each a row below with its own dimension ranges and
the structural options it draws from. Later kinds (vase, bottle, bowl) are rows of
KINDS beside `cup`, with forms of their own.

Dimensions are metres, measured on real vessels (the sources are in the pull request
that added each form). A (lo, hi) pair is a range the seed draws from. A tuple of names
is the options the seed picks among; repeat a name to make it more likely. `materials`
maps each material the form comes in to (odds, wall thickness range).

Every kind declares two triangle counts: `triangle_suggestion`, what a typical seed
takes (a signal, printed beside the actual count), and `triangle_ceiling`, a hard limit
the tests hold for the heaviest spec. Reaching it means optimising, never trimming.
"""
from dataclasses import dataclass, field

Range = tuple[float, float]

# The structural options, by part. A form lists the ones it draws from.
WALLS = ("straight", "tapered", "wide_base", "flared", "bellied", "tulip", "bowl",   # cups
         "u", "flute", "coupe")                                             # goblet bowls
FEET = ("flat", "ring", "pedestal", "stem")
RIMS = ("plain", "rolled", "flared")
HANDLES = ("none", "ear", "d", "loop", "angular")
STEMS = ("plain", "knop")


@dataclass(frozen=True)
class Material:
    """One material role: every vessel of it shares one Blender material."""
    label: str
    min_rim: float          # the thinnest rim the material holds, m
    rim_taper: float        # rim thickness / wall thickness (never under min_rim)
    base_round: Range       # the underside's outer edge radius
    floor_round: Range      # the inner floor's corner radius
    handle_section: float   # handle section scale (a metal handle is a thin strip)
    roughness: float
    metallic: float
    palette: tuple[tuple[str, float], ...]      # (hex, weight)


MATERIALS: dict[str, Material] = {
    "ceramic": Material(
        "Glazed ceramic (stoneware, porcelain)", min_rim=0.0018, rim_taper=0.8,
        base_round=(0.002, 0.004), floor_round=(0.006, 0.012), handle_section=1.0,
        roughness=0.22, metallic=0.0,
        palette=(("#f4f2ec", 12), ("#ece4d2", 5), ("#1d1d1f", 4), ("#26354f", 3),
                 ("#8fa38c", 2.5), ("#b8573a", 2), ("#d9c7a3", 2), ("#6f7e8c", 2),
                 ("#a8322d", 1.5), ("#e9d36a", 1), ("#4f6b5a", 1.5), ("#c9b8d9", 0.8))),
    "glass": Material(
        "Glass (opaque surface by convention)", min_rim=0.001, rim_taper=0.75,
        base_round=(0.001, 0.002), floor_round=(0.003, 0.008), handle_section=1.1,
        roughness=0.05, metallic=0.0,
        palette=(("#dfe9ea", 14), ("#cfdfe0", 5), ("#b8cdb6", 2), ("#a7b9cc", 2),
                 ("#c79a5a", 1.5), ("#8a9e8c", 1), ("#c9a3ad", 0.8))),
    "metal": Material(
        "Metal (stainless steel, pewter, copper)", min_rim=0.0006, rim_taper=1.0,
        base_round=(0.001, 0.002), floor_round=(0.003, 0.006), handle_section=0.55,
        roughness=0.3, metallic=1.0,
        palette=(("#c9ccce", 10), ("#a9abab", 4), ("#8c8f91", 3), ("#c27a52", 2),
                 ("#c9a45c", 1.5))),
    "plastic": Material(
        "Plastic (melamine, polypropylene)", min_rim=0.0012, rim_taper=0.9,
        base_round=(0.0015, 0.003), floor_round=(0.004, 0.008), handle_section=0.9,
        roughness=0.45, metallic=0.0,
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
    base_ratio: Range           # wall's bottom diameter / rim diameter (tapered, flared, ...)
    floor: Range                # floor thickness above the foot
    capacity: Range             # brim-full, ml: what the tests hold the inner profile to
    walls: tuple[str, ...]
    feet: tuple[str, ...]
    rims: tuple[str, ...]
    handles: tuple[str, ...]
    materials: dict[str, tuple[float, Range]]   # name: (odds, wall thickness)
    handle_scale: float = 1.0   # 1 is a mug's handle; a teacup's is smaller
    saucer: float = 0.0         # chance of a saucer
    saucer_diameter: Range = (0.0, 0.0)
    stems: tuple[str, ...] = ()     # goblets

    def __post_init__(self) -> None:
        for name, choices, allowed in (("walls", self.walls, WALLS), ("feet", self.feet, FEET),
                                       ("rims", self.rims, RIMS),
                                       ("handles", self.handles, HANDLES),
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
        if self.saucer > 0 and not 0 < self.saucer_diameter[0] <= self.saucer_diameter[1]:
            raise ValueError(f"form {self.label!r}: a saucer needs a saucer_diameter range")
        if ("stem" in self.feet) != bool(self.stems):
            raise ValueError(f"form {self.label!r}: a stemmed foot and stem styles go together")


FORMS: dict[str, Form] = {
    "mug": Form(
        "Mug: a tall cup with a handle, for coffee or tea",
        height=(0.083, 0.115), rim_diameter=(0.075, 0.092), aspect=(0.95, 1.4),
        base_ratio=(0.82, 0.95), floor=(0.005, 0.008), capacity=(250, 600),
        walls=("straight", "straight", "tapered", "tapered", "wide_base", "flared", "bellied",
               "tulip"),
        feet=("flat", "flat", "ring"), rims=("plain", "plain", "plain", "rolled", "flared"),
        handles=("ear", "ear", "d", "d", "loop", "angular"),
        materials={"ceramic": (0.8, (0.0038, 0.0055)), "metal": (0.1, (0.0008, 0.0012)),
                   "glass": (0.07, (0.0025, 0.0035)), "plastic": (0.03, (0.0022, 0.003))}),
    "teacup": Form(
        "Teacup: wide and shallow on a foot, with a small handle and usually a saucer",
        height=(0.05, 0.068), rim_diameter=(0.085, 0.105), aspect=(0.5, 0.75),
        base_ratio=(0.48, 0.6), floor=(0.004, 0.006), capacity=(150, 320),
        walls=("bowl", "bowl", "bowl", "flared", "tulip"), feet=("pedestal", "pedestal", "ring"),
        rims=("plain", "plain", "flared"), handles=("loop", "loop", "ear"),
        materials={"ceramic": (1.0, (0.0022, 0.0032))},
        handle_scale=0.68, saucer=0.85, saucer_diameter=(0.14, 0.165)),
    "espresso": Form(
        "Espresso cup: small and thick-walled, with a small handle and often a saucer",
        height=(0.05, 0.064), rim_diameter=(0.056, 0.066), aspect=(0.8, 1.05),
        base_ratio=(0.62, 0.8), floor=(0.006, 0.009), capacity=(60, 140),
        walls=("straight", "tapered", "tapered", "bellied", "tulip"),
        feet=("flat", "ring", "ring", "pedestal"), rims=("plain", "plain", "rolled"),
        handles=("loop", "loop", "ear", "angular"),
        materials={"ceramic": (1.0, (0.0045, 0.006))},
        handle_scale=0.55, saucer=0.75, saucer_diameter=(0.11, 0.13)),
    "tumbler": Form(
        "Tumbler: a handleless glass on a heavy base, from a low rocks glass to a highball",
        height=(0.083, 0.155), rim_diameter=(0.066, 0.088), aspect=(0.95, 2.1),
        base_ratio=(0.78, 0.95), floor=(0.006, 0.016), capacity=(200, 560),
        walls=("straight", "straight", "tapered", "tapered", "bellied"), feet=("flat",),
        rims=("plain",), handles=("none",),
        materials={"glass": (0.75, (0.0022, 0.0032)), "plastic": (0.25, (0.002, 0.0028))}),
    "goblet": Form(
        "Goblet: a bowl on a stem and foot, a wine glass or a metal chalice",
        height=(0.15, 0.23), rim_diameter=(0.058, 0.085), aspect=(2.0, 3.4),
        base_ratio=(0.85, 1.05), floor=(0.004, 0.008), capacity=(120, 650),
        walls=("u", "u", "tulip", "flute", "coupe"), feet=("stem",),
        rims=("plain",), handles=("none",), stems=("plain", "plain", "knop"),
        materials={"glass": (0.75, (0.0012, 0.0018)), "metal": (0.25, (0.001, 0.0015))}),
    "beaker": Form(
        "Beaker: a straight handleless cup, ceramic, metal or plastic",
        height=(0.085, 0.12), rim_diameter=(0.07, 0.086), aspect=(1.05, 1.6),
        base_ratio=(0.75, 0.92), floor=(0.004, 0.007), capacity=(220, 520),
        walls=("straight", "tapered", "tapered", "bellied", "flared"), feet=("flat", "ring"),
        rims=("plain", "plain", "rolled"), handles=("none",),
        materials={"ceramic": (0.5, (0.0038, 0.0052)), "metal": (0.25, (0.0006, 0.001)),
                   "plastic": (0.25, (0.002, 0.0028))}),
}


@dataclass(frozen=True)
class Kind:
    """What a game asks for; the seed picks one of its forms."""
    label: str
    description: str
    forms: tuple[str, ...]          # the forms the seed picks among, repeated for odds
    triangle_suggestion: int
    triangle_ceiling: int
    options: dict[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        bad = sorted(set(self.forms) - set(FORMS))
        if bad:
            raise ValueError(f"kind {self.label!r}: unknown forms {bad}")


KINDS: dict[str, Kind] = {
    "cup": Kind(
        "Cup", "A drinking vessel: mug, teacup, espresso cup, tumbler, goblet or beaker",
        forms=("mug", "mug", "mug", "teacup", "teacup", "espresso", "espresso", "tumbler",
               "tumbler", "goblet", "goblet", "beaker"),
        triangle_suggestion=5000, triangle_ceiling=25000),
}
