"""The seasons, and how far autumn has come on a plant. Pure Python. The leaves it takes down are `foliage.thinned`'s, the
colours they turn to `paint.turned_colors`'.
"""
from dataclasses import dataclass

from core.streams import Streams

SEASONS: tuple[str, ...] = ("summer", "autumn", "winter")


@dataclass(frozen=True)
class Autumn:
    """How far the season has come on one plant."""
    turned: float       # of its leaves, about, 0 to 1
    fallen: float       # the share of them that is down
    salt: int           # where on the plant those were


MOST_FALLEN = 0.5


def pick_autumn(seeded: Streams) -> Autumn:
    dice = seeded("autumn")
    turned = dice.draw((0.35, 1.0))
    return Autumn(turned, turned * max(0.0, dice.draw((-MOST_FALLEN, MOST_FALLEN))), int(dice.draw((0, 1e6))))
