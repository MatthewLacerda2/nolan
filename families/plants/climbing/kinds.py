"""The climbers as data: a row each, grown by recipes/climber.py. Pure Python. Where each number comes from is in REFERENCES.md."""
from collections.abc import Mapping
from dataclasses import dataclass

from ..species import Range, Species


@dataclass(frozen=True, kw_only=True)
class Climbing(Species):
    """Stems that climb a wall from its foot, and leaves that lie on it as shingles."""
    climbs: float                       # the height it reaches, m
    apart: float                        # from one place that a stem reaches to the next, m
    tip: float                          # a stem's radius at its end, m
    stem: float                         # and the most it has at the ground, m
    leaves: tuple[str, ...]             # of shapes.SHAPES
    leaf_width: Range                   # m
    area: float                         # of leaf to an area of wall, where the growth is old
    petiole: Range                      # from a stem to a leaf, or to a spray, m
    layer: float                        # how far off the wall the outermost leaves start, where the growth is old, m
    depth: float                        # nothing of it is further from the wall, m
    bare: float                         # the odds of a foot without leaves
    autumn: tuple[tuple[str, str], ...] = ()                    # of one that sheds its leaves
    shoots: float = 0.0                 # arching off the wall, to a square metre
    shoot: Range = (0.0, 0.0)           # their length, m
    flowers: Mapping[str, tuple[str, str]] | None = None        # a colour by name -> its two shades
    bract: Range = (0.0, 0.0)           # the length of one, m


FORMS = {"column": 2, "fan": 3, "leaning": 3, "curtain": 3}

CLIMBERS: dict[str, Species] = {
    "ivy": Climbing(
        label="Common ivy", forms=FORMS, climbs=30.0, apart=0.095, tip=0.0018, stem=0.032,
        leaves=("ivy", "ivy young"), leaf_width=(0.052, 0.082), area=3.4, petiole=(0.015, 0.1), layer=0.1, depth=0.24, bare=0.3,
        greens=("#3a5a2a", "#33522b", "#426232", "#2f4c2c"), winter="#4a4a2c",
        bark={"foot": "#4d4335", "old": "#6b5e4b", "pale": "#94866d", "twig": "#66603c"},
        triangle_suggestion=55_000, coarser_suggestions=(18_000, 6_500), triangle_ceiling=3_000_000),
    "boston_ivy": Climbing(
        label="Boston ivy", forms=FORMS, climbs=18.0, apart=0.11, tip=0.0017, stem=0.03,
        leaves=("creeper",), leaf_width=(0.095, 0.17), area=2.9, petiole=(0.03, 0.15), layer=0.09, depth=0.26, bare=0.2,
        greens=("#4d7030", "#446a30", "#587a38", "#3f6230"), autumn=(("#c0392b", "#7c1f26"), ("#cf5a28", "#9a2b23"), ("#b02a30", "#5e1a28")),
        bark={"foot": "#4c4038", "old": "#6d5d50", "pale": "#95857a", "twig": "#7a5844"},
        triangle_suggestion=20_000, coarser_suggestions=(8_000, 3_000), triangle_ceiling=1_000_000),
    "bougainvillea": Climbing(
        label="Bougainvillea", forms=FORMS, climbs=8.0, apart=0.16, tip=0.0022, stem=0.04,
        leaves=("oval spray",), leaf_width=(0.06, 0.095), area=3.0, petiole=(0.02, 0.24), layer=0.2, depth=0.95, bare=0.55,
        shoots=22.0, shoot=(0.35, 0.85), bract=(0.028, 0.044),
        flowers={"magenta": ("#c2267e", "#d94a9c"), "purple": ("#98359c", "#b25fba"), "red": ("#c22a45", "#d84f5e"),
                 "orange": ("#dd7038", "#e59a5e"), "white": ("#efeee2", "#e0e6cc")},
        greens=("#4c7330", "#557b38", "#44692e", "#5d8040"), winter="#6c6c38",
        bark={"foot": "#6a5a46", "old": "#8a775c", "pale": "#b09c7e", "twig": "#6f7040"},
        triangle_suggestion=70_000, coarser_suggestions=(30_000, 16_000), triangle_ceiling=2_500_000),
}
