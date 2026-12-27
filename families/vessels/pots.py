"""What a pot for plants is, as plain data: its forms, wall shapes, feet, rims and materials.
`pot_structure.py` picks among these, `section.py`, `footprint.py` and `trim.py` make them.

A **form** is an archetype of a kind, as a cup's is (`kinds.py`), but its sizes hang on one, the
**opening's width**: what a nursery sells pots by. The rest are shares of it or of the rim it gives.
Dimensions are metres. A (lo, hi) pair is a range the seed draws from, a tuple of names what it
picks among, a repeated one likelier. The proportions are those of real pots (REFERENCES.md).

A new kind of pot is a table of `PotForm` rows beside PLANTERS and a row of `kinds.KINDS`.
"""
from dataclasses import dataclass

Range = tuple[float, float]

FOOTPRINTS = ("round", "hexagon", "octagon", "square", "long")
WAVES = ("flutes", "ribs")                      # run up the wall (footprint.py)
CLADDING = ("boards", "slats", "panels")        # joinery on a plain box (trim.py)
FEATURES = ("none", "bands", "grooves", *WAVES, *CLADDING)
RIMS = ("plain", "square", "collar", "rolled", "lip")
UNDER = ("flat", "ring", "plinth", "feet", "pedestal", "legs", "stand")
FREE = ("legs", "stand")        # of UNDER: an object of its own, which the pot stands on
FINIALS = ("ball", "pyramid", "flat")
STANDS: dict[str, float] = {"wood": 3, "coated": 1}     # what a stand is made of, and the odds


@dataclass(frozen=True)
class Shape:
    """A wall, from its foot to under its rim: a curve through `through`, each point the shares of the
    base's, the belly's and the rim's radius that make its own, and its share of the height."""
    base: Range                 # what it stands on / the rim's width
    through: tuple[tuple[float, float, float, float], ...]
    belly: Range = (1.0, 1.0)   # its widest / the rim's width
    waved: float = 1.0          # the share of its height that flutes and ribs run up to


def _line(*between: tuple[float, float, float, float]) -> tuple[tuple[float, float, float, float], ...]:
    return ((1, 0, 0, 0), *between, (0, 0, 1, 1))


SHAPES: dict[str, Shape] = {
    "tapered": Shape((0.62, 0.72), _line()),
    "bell": Shape((0.60, 0.70), _line((0.88, 0, 0.12, 0.35), (0.5, 0, 0.5, 0.75))),
    "straight": Shape((0.97, 1.0), _line()),
    "leaning": Shape((0.76, 0.88), _line()),
    "barrel": Shape((0.76, 0.86), _line((0.3, 0.7, 0, 0.25), (0, 1, 0, 0.6)), (1.04, 1.10)),
    "rounded": Shape((0.62, 0.74), _line((0.4, 0, 0.6, 0.06), (0.1, 0, 0.9, 0.22), (0, 0, 1, 0.5))),
    "bowl": Shape((0.36, 0.48), _line((0.52, 0, 0.48, 0.12), (0.2, 0, 0.8, 0.40), (0.04, 0, 0.96, 0.72))),
    "dish": Shape((0.46, 0.60), _line()),
    "globe": Shape((0.47, 0.57), _line((0.42, 0.58, 0, 0.12), (0, 1, 0, 0.52), (0, 0.66, 0.34, 0.86)), (1.10, 1.24)),
    "bellied": Shape((0.58, 0.72), _line((0.45, 0.55, 0, 0.16), (0.1, 0.9, 0, 0.34), (0, 1, 0, 0.52), (0, 0.62, 0.38, 0.83)), (1.16, 1.36)),
    "shouldered": Shape((0.58, 0.74), _line((0.58, 0.42, 0, 0.26), (0.18, 0.82, 0, 0.50), (0, 1, 0, 0.68), (0, 0.80, 0.20, 0.85)), (1.16, 1.40)),
    "necked": Shape((0.62, 0.78), _line((0.4, 0.6, 0, 0.22), (0, 1, 0, 0.52), (0, 0.55, 0.45, 0.78),
                                        (0, 0.06, 0.94, 0.91)), (1.30, 1.58)),
    "campana": Shape((0.28, 0.34), _line((0.36, 0.64, 0, 0.06), (0.05, 0.95, 0, 0.19), (0, 1, 0, 0.30),
                                         (0, 0.88, 0.12, 0.56), (0, 0.55, 0.45, 0.84)), (0.70, 0.80), waved=0.38),
    "krater": Shape((0.28, 0.36), _line((0.45, 0.55, 0, 0.11), (0.08, 0.92, 0, 0.36), (0, 1, 0, 0.62)), (0.92, 1.0), waved=0.55),
}


@dataclass(frozen=True)
class PotMaterial:
    """What pots of one of `kinds.SURFACES` have in common."""
    label: str
    wall: Range                 # the wall's thickness: so much, and so much of the opening's width
    rims: tuple[str, ...]
    features: tuple[str, ...]
    soft: float                 # how round its edges are / the wall's thickness
    schemes: dict[str, float]   # how it is coloured, and the odds
    palette: dict[str, float]
    inside: tuple[str, ...]     # the inside's colours; () for the outside's
    dips: tuple[str, ...] = ()  # what the foot of a dipped one is coloured
    saucer: bool = True         # saucers are made of it


POT_MATERIALS: dict[str, PotMaterial] = {
    "terracotta": PotMaterial(
        "Terracotta, unglazed", (0.004, 0.042), RIMS, ("none", "bands", "grooves", *WAVES), 0.35,
        schemes={"solid": 7, "rim": 1, "dipped": 1.2},
        palette={"#b8623f": 8, "#c2714c": 6, "#a65338": 4, "#c98a66": 3, "#9a5a44": 2, "#d3a283": 1.5},
        inside=("#8f4c34", "#9c5a42"), dips=("#e9e2d4", "#ddd3c2", "#5f6b66")),
    "ceramic": PotMaterial(
        "Glazed ceramic", (0.004, 0.030), RIMS, ("none", "bands", "grooves", *WAVES), 0.42,
        schemes={"solid": 6, "dipped": 3, "rim": 1},
        palette={"#f1eee6": 6, "#26415f": 5, "#2f5d57": 4, "#1f2123": 4, "#7d9a86": 3, "#a9b7bd": 2.5,
                 "#6d2f2a": 2, "#c79a3f": 1.5, "#3d6f8e": 3, "#8a6f56": 2},
        inside=("#8a5f49", "#cdbfa8"), dips=("#c4a386", "#b7825f", "#d9cbb4")),
    "concrete": PotMaterial(
        "Concrete, cast stone and fibre cement", (0.007, 0.045), ("plain", "square", "square", "collar", "lip"),
        ("none", "bands", "grooves", *WAVES), 0.20,
        schemes={"solid": 1},
        palette={"#a7a49d": 7, "#c4bfb4": 5, "#7f7e7b": 4, "#3b3c3d": 5, "#d9d5cb": 3, "#a3937c": 2},
        inside=()),
    "metal": PotMaterial(
        "Bare metal: galvanised steel, copper, brass", (0.0016, 0.0022), ("rolled", "lip"),
        ("none", "bands", "grooves"), 0.42,
        schemes={"solid": 1},
        palette={"#a9adb0": 7, "#8b9093": 4, "#b5754f": 2, "#b0935a": 1.5},
        inside=()),
    "coated": PotMaterial(
        "Painted or powder-coated metal, cast iron", (0.0020, 0.0040), ("rolled", "lip"),
        ("none", "bands", "grooves"), 0.42,
        schemes={"solid": 1},
        palette={"#232527": 7, "#3a3f3e": 4, "#4a3b30": 3, "#e4e1da": 3, "#2f4438": 3, "#6b7275": 2},
        inside=()),
    "wood": PotMaterial(
        "Wood, painted or oiled", (0.012, 0.020), ("lip",), CLADDING, 0.12,
        schemes={"solid": 1},
        palette={"#e6e3da": 5, "#22352b": 5, "#2a2c2e": 4, "#8a6444": 4, "#a98259": 3, "#6f8088": 2.5, "#5d4331": 2},
        inside=("#2c2724",), saucer=False),
}


@dataclass(frozen=True)
class PotForm:
    """One archetype of a kind of pot. A bad row raises on import."""
    label: str
    opening: Range              # the opening's width, the leading size
    aspect: Range               # the pot's height / its rim's width (a long one's: its depth)
    shapes: tuple[str, ...]
    under: tuple[str, ...]      # what it stands on
    rims: tuple[str, ...]
    features: dict[str, float]  # what the wall carries, and the odds
    materials: dict[str, float]     # and the odds
    spans: dict[str, Range]     # what real ones measure: `ratios` in pot_rules.py
    footprints: tuple[str, ...] = ("round",)
    slender: Range = (1.0, 1.0)     # a long one's length / its depth, both of the opening
    least_depth: float = 0.0        # and the least depth of one, whatever its length, m
    saucer: float = 0.0         # chance of a saucer
    plinth: bool = False        # a square block of its own under its foot
    handles: tuple[str, ...] = ("none",)

    def features_in(self, material: str) -> dict[str, float]:
        """The features it takes in a material, with their odds."""
        return {f: odds for f, odds in self.features.items() if f in POT_MATERIALS[material].features}

    def saucer_in(self, material: str) -> bool:
        """Whether it may have a saucer in a material."""
        return self.saucer > 0 and POT_MATERIALS[material].saucer

    def __post_init__(self) -> None:
        for name, choices, allowed in (("shapes", self.shapes, SHAPES), ("under", self.under, UNDER),
                                       ("rims", self.rims, RIMS), ("features", self.features, FEATURES),
                                       ("materials", self.materials, POT_MATERIALS),
                                       ("footprints", self.footprints, FOOTPRINTS)):
            bad = sorted(set(choices) - set(allowed))
            if bad or not choices:
                raise ValueError(f"form {self.label!r}: unknown {name} {bad}; choose from {sorted(allowed)}")
        for material in self.materials:
            if not self.features_in(material):
                raise ValueError(f"form {self.label!r}: none of its features can be made in {material}")
            if not set(self.rims) & set(POT_MATERIALS[material].rims):
                raise ValueError(f"form {self.label!r}: none of its rims can be made in {material}")


PLANTERS: dict[str, PotForm] = {
    "classic": PotForm(
        "Classic flowerpot: tapered, under a thick rim",
        opening=(0.10, 0.60), aspect=(0.84, 1.32), shapes=("tapered", "tapered", "tapered", "bell", "rounded"),
        under=("flat", "flat", "ring", "feet"), rims=("collar", "collar", "collar", "rolled", "lip"),
        features={"none": 5, "bands": 1.5, "grooves": 1.5, "flutes": 1},
        materials={"terracotta": 0.72, "ceramic": 0.18, "concrete": 0.10}, saucer=0.5,
        spans={"height / rim": (0.80, 1.38), "foot / rim": (0.52, 0.78), "saucer / rim": (0.66, 1.20)}),
    "cylinder": PotForm(
        "Cylinder: straight-sided, round or with flat faces",
        opening=(0.11, 0.52), aspect=(0.78, 1.75), shapes=("straight", "straight", "leaning", "barrel"),
        under=("flat", "flat", "plinth", "legs", "stand", "stand"), rims=("plain", "square", "square", "rolled", "lip"),
        footprints=("round", "round", "round", "hexagon", "octagon"),
        features={"none": 3, "ribs": 2.5, "flutes": 2, "grooves": 1.5, "bands": 1},
        materials={"ceramic": 0.36, "concrete": 0.34, "coated": 0.14, "metal": 0.12, "terracotta": 0.04}, saucer=0.2,
        spans={"height / rim": (0.75, 2.0), "foot / rim": (0.60, 1.02), "saucer / rim": (0.80, 1.50)}),
    "bowl": PotForm(
        "Bowl: low and wide, on a foot, a pedestal or a stand",
        opening=(0.24, 0.60), aspect=(0.40, 0.64), shapes=("bowl", "bowl", "dish", "globe"),
        under=("ring", "pedestal", "legs", "stand", "stand", "feet"), rims=("plain", "rolled", "lip", "collar", "square"),
        features={"none": 4, "bands": 1.5, "grooves": 1, "ribs": 1.5, "flutes": 1.5},
        materials={"concrete": 0.36, "ceramic": 0.34, "terracotta": 0.16, "coated": 0.14}, saucer=0.0,
        spans={"height / rim": (0.36, 0.90), "foot / rim": (0.28, 0.66)}),
    "jar": PotForm(
        "Jar: bellied, and drawn in to its mouth",
        opening=(0.12, 0.42), aspect=(1.05, 1.80), shapes=("bellied", "shouldered", "necked", "globe"),
        under=("flat", "ring", "flat"), rims=("rolled", "rolled", "collar", "lip", "plain"),
        features={"none": 5, "bands": 1.5, "grooves": 1.5, "ribs": 1},
        materials={"ceramic": 0.70, "terracotta": 0.30}, saucer=0.25,
        spans={"height / rim": (0.90, 2.1), "foot / rim": (0.38, 0.84), "widest / rim": (1.03, 1.60),
               "saucer / rim": (0.58, 1.45)}),
    "urn": PotForm(
        "Urn: a classical bowl on a turned pedestal and a square plinth",
        opening=(0.24, 0.55), aspect=(0.86, 1.15), shapes=("campana", "krater", "campana"),
        under=("pedestal",), rims=("lip", "lip", "rolled", "collar"),
        features={"none": 3, "bands": 1.5, "flutes": 1.5, "ribs": 1.5},
        materials={"concrete": 0.62, "coated": 0.26, "terracotta": 0.12}, plinth=True,
        spans={"height / rim": (0.67, 1.20), "foot / rim": (0.42, 0.60)}),
    "tub": PotForm(
        "Tub: square, boarded or cast",
        opening=(0.28, 0.60), aspect=(0.74, 1.55), shapes=("straight", "straight", "leaning"), footprints=("square",),
        under=("flat", "plinth", "feet"), rims=("lip", "square", "square", "plain", "rolled"),
        features={"none": 1.6, "boards": 2, "slats": 2, "panels": 2, "ribs": 1.5, "flutes": 1, "grooves": 1.5, "bands": 1},
        materials={"wood": 0.50, "concrete": 0.28, "coated": 0.14, "metal": 0.08},
        spans={"height / rim": (0.70, 2.45), "foot / rim": (0.60, 1.02)}),
    "trough": PotForm(
        "Trough: a long window box",
        opening=(0.40, 1.20), aspect=(0.72, 1.20), slender=(2.4, 5.2), least_depth=0.11, shapes=("straight", "leaning"), footprints=("long",),
        under=("flat", "flat", "plinth", "feet"), rims=("lip", "collar", "square", "plain", "rolled"),
        features={"none": 1.6, "boards": 2, "slats": 2, "panels": 2, "ribs": 1.5, "flutes": 1, "grooves": 1.5, "bands": 1},
        materials={"wood": 0.36, "terracotta": 0.20, "concrete": 0.20, "coated": 0.14, "metal": 0.10}, saucer=0.3,
        spans={"height / rim": (0.60, 1.55), "foot / rim": (0.60, 1.02), "length / rim": (1.8, 5.4),
               "saucer / rim": (0.70, 1.50)}),
}
