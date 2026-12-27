"""What a seed picks for a tree before any branch: its form and the sizes that follow from its
trunk. Pure Python, no bpy.
"""
import math
from dataclasses import dataclass

from core.streams import Streams, streams

from .crown import Crown
from .spec import TreeSpec

STEMS: dict[str, tuple[int, ...]] = {"leader": (1,), "fork": (2, 2, 2, 3), "open_head": (4, 4, 5),
                                "vase": (3, 4, 5, 5, 6)}


@dataclass(frozen=True)
class Variants:
    """What tells two trees apart before their sizes."""
    form: str           # kinds.FORMS: one stem to the top, a trunk that forks, several stems from one head,
    #                     or from one place, arching out
    stems: int
    crown: str          # the crown's shape, of the species' `crowns`
    balance: str        # even | one_sided
    trunk: str          # upright | leaning | swept: straight, leaning, or leaning and curving up again


BREAST = 1.3            # the height at which a trunk is measured, m


@dataclass(frozen=True)
class Root:
    """How the trunk's foot widens into the ground: a few buttresses, and no root under it."""
    flare: float        # how much wider it is at the ground, as a share of its radius
    rise: float         # the height by which that is down to a third, m
    top: float          # the height where it is gone, m
    ridges: int
    ridge: float        # how much further those reach, as a share of the flare
    turn: float

    def swell(self, z: float, azimuth: float) -> float:
        """The trunk's radius at a height towards an azimuth, as a share of its line's."""
        t = min(1.0, z / self.top)
        left = math.exp(-z / self.rise) * (1.0 - t * t * (3.0 - 2.0 * t))
        return 1.0 + self.flare * left * (1.0 + self.ridge * math.cos(self.ridges * azimuth + self.turn)
                                          + 0.5 * self.ridge * math.cos((self.ridges - 2) * azimuth))


@dataclass(frozen=True)
class Frame:
    """The sizes the branches grow into."""
    dbh: float
    fork: float         # the height where the trunk divides, or its lowest limb leaves
    lean: float         # degrees off upright
    toward: float       # the side it leans to, radians
    crown: Crown
    root: Root


def seeded_by(spec: TreeSpec) -> Streams:
    return streams("trees", spec.kind, spec.seed)


def paint_of(spec: TreeSpec) -> Streams:
    """The streams of the colours, which `color_seed` picks alone."""
    return streams("trees", spec.kind, spec.seed if spec.color_seed is None else spec.color_seed)


@dataclass(frozen=True)
class Autumn:
    """How far the season has come on one tree."""
    turned: float       # of its leaves, about, 0 to 1
    fallen: float       # the share of them that is down
    salt: int           # where in the crown those were


MOST_FALLEN = 0.5


def pick_autumn(spec: TreeSpec) -> Autumn:
    dice = seeded_by(spec)("autumn")
    turned = dice.draw((0.35, 1.0))
    return Autumn(turned, turned * max(0.0, dice.draw((-MOST_FALLEN, MOST_FALLEN))), int(dice.draw((0, 1e6))))


def pick_variants(spec: TreeSpec) -> Variants:
    seeded, species = seeded_by(spec), spec.species
    form = spec.form or seeded("form").pick(species.forms)
    return Variants(
        form, seeded("stems").pick(STEMS[form]),
        crown=seeded("crown shape").pick(tuple(species.crowns)),
        balance="one_sided" if seeded("one sided").chance(species.one_sided) else "even",
        trunk=seeded("trunk shape").pick(("upright", "upright", "leaning", "swept")))


def plan_frame(spec: TreeSpec, v: Variants) -> Frame:
    """The trunk's diameter leads; height and crown follow it as measured trees do."""
    seeded, species = seeded_by(spec), spec.species
    dbh = seeded("trunk diameter").draw(species.dbh) if spec.dbh is None else spec.dbh
    shape = species.crowns[v.crown]
    size = seeded("crown size")
    height = species.height.at(dbh, max(-1.2, min(1.2, 0.6 * shape.taller + size.draw((-0.7, 0.7)))))
    width = species.crown_width.at(dbh, max(-1.2, min(1.2, 0.7 * shape.wider + size.draw((-0.7, 0.7)))))
    clear = size.draw(species.clear)
    # a younger tree has had fewer of its low limbs taken off
    clear = min(clear, height - 0.9 * species.crown_length.at(dbh, -0.5), height - species.squattest * width)
    clear = max(species.clear[0], clear)
    width = min(width, (height - clear) / species.squattest)
    side = seeded("crown side")
    toward = side.draw((0.0, 6.2832))
    lop = side.draw((0.18, 0.32)) if v.balance == "one_sided" else side.draw((0.0, 0.08))
    crown = Crown(clear, height, width / 2, size.draw(shape.widest), size.draw(shape.foot),
                  size.draw(shape.fullness), lop, toward, side.draw((0.03, 0.12)), side.draw((0.0, 3.1416)))
    lean = seeded("lean")
    degrees = {"upright": 0.25, "leaning": 1.0, "swept": 1.4}[v.trunk] * lean.draw(species.lean)
    foot = seeded("trunk foot")
    flare, rise = foot.draw((0.3, 0.55)), dbh * foot.draw((0.45, 0.7))
    root = Root(flare, rise, min(BREAST, 3.0 * rise), round(foot.draw((3.5, 6.5))),
                foot.draw((0.15, 0.4)), foot.draw((0.0, 6.2832)))
    # a street tree leans to the light, the side its crown grows to
    fork = clear + seeded("fork height").draw(species.first_limb) + (0.8 if v.stems > 3 else 0.0)   # some leave lower
    return Frame(dbh, fork, degrees,
                 toward + lean.draw((-0.6, 0.6)), crown, root)
