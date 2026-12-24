"""Seeded random streams: one per part and one per design choice of an asset. Plain Python,
and the only module that may import `random` (`make contract`).

A stream is named after what it decides, by a literal string where it is opened, and nothing
else draws from it. So a part that starts to draw one number more changes itself alone:

    seeded = streams("cars", spec.kind, spec.seed)
    grille = seeded("grille shape").pick(kind.grilles)
    belt = seeded("belt").draw(kind.belt)
    blind = seeded("blind", face, storey, bay)      # one that repeats and varies: its place

A choice (`pick`, `chance`) is the first number of its stream. A part that draws several sizes
draws them in the same order whatever the other choices are; one that is only sometimes needed
is drawn last, or from a stream of its own. A place is where the part stands, never how many
came before it. `tests/pure_streams.py` holds every family to this, and says what it cannot see.
"""
from collections.abc import Callable, Mapping, Sequence
from random import Random
from typing import TypeVar

T = TypeVar("T")


class Stream:
    """The random numbers of one part or choice. Every call takes exactly one."""

    def __init__(self, family: str, kind: str, name: str, seed: int) -> None:
        self.name = name
        self._random = Random(f"{family}:{kind}:{name}:{seed}")

    def share(self) -> float:
        """A number in [0, 1)."""
        return self._random.random()

    def draw(self, span: tuple[float, float]) -> float:
        """A number between the two ends of a range."""
        return span[0] + (span[1] - span[0]) * self.share()

    def chance(self, odds: float) -> bool:
        return self.share() < odds

    def pick(self, options: Sequence[T] | Mapping[T, float]) -> T:
        """One of a sequence, in which a repeated entry is likelier, or of a mapping from
        each option to its weight."""
        if not isinstance(options, Mapping):
            return options[int(self.share() * len(options))]
        left = self.share() * sum(options.values())
        for option, weight in options.items():
            if left < weight:
                return option
            left -= weight
        return option       # the last, where rounding left a hair over


Streams = Callable[..., Stream]


def streams(family: str, kind: str, seed: int) -> Streams:
    """What opens the streams of one asset: `seeded(name)`, or `seeded(name, *place)` for one
    of several parts of a name, so that adding a storey never redraws those below it."""
    def seeded(name: str, *place: int | str) -> Stream:
        return Stream(family, kind, ":".join((name, *map(str, place))), seed)
    return seeded
