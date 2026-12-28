"""User-facing parameters for one cabinet."""
import math
from dataclasses import dataclass
from functools import lru_cache

from core.furniture.styles import STYLES

from .kinds import BASES, BODIES, CHOICES, FITS, FRONTS, HANDLES, KINDS, TOPS, Odds, options
from .runs import GAPS, LENGTH, TALL, WORKTOP, goes_in, least

RUN_OPTIONS = ("length", "gaps", "tall", "tone", "worktop")          # of a kitchen alone
TONES = ("one", "two")


@dataclass(frozen=True)
class CabinetSpec:
    """Everything needed to build one cabinet. Frozen; invalid values raise ValueError.

    `seed` picks the structure and the sizes; `color_seed` the colours only (None = same as `seed`). `style`, `form` (one
    of the kind's), `base`, `top`, `front`, `fit` (how the fronts sit), `handle` and `body` (what the case is of) override
    the seed's choice, which is then made among the pieces that have them all.

    Of a kitchen alone, whose `form` is the part of it that is made (both, base or wall): `length`, m along the wall; `gaps`, what
    room is left for (cooker, dishwasher, fridge; () for none); `tall`, where a tall unit is (none, left, right); `tone`, whether
    the wall units have a colour of their own (one, two); `worktop`, what that is of."""

    kind: str = "dresser"
    seed: int = 0
    color_seed: int | None = None
    style: str | None = None
    form: str | None = None
    base: str | None = None
    top: str | None = None
    front: str | None = None
    fit: str | None = None
    handle: str | None = None
    body: str | None = None
    length: float | None = None
    gaps: tuple[str, ...] | None = None
    tall: str | None = None
    tone: str | None = None
    worktop: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"Unknown kind {self.kind!r}; choose from {sorted(KINDS)}")
        if self.seed < 0:
            raise ValueError("seed must be non-negative")
        if self.color_seed is not None and self.color_seed < 0:
            raise ValueError("color_seed must be non-negative")
        known = {"style": STYLES, "form": KINDS[self.kind].forms, "base": BASES, "top": TOPS, "front": FRONTS, "fit": FITS,
                 "handle": HANDLES, "body": BODIES}
        for name, values in known.items():
            value = getattr(self, name)
            if value is not None and value not in values:
                raise ValueError(f"the {name} of a {self.kind} must be one of {sorted(values)}, not {value!r}")
        self._check_run()
        if not self.open(()):
            raise ValueError(f"no {self.kind} is made with {dict(self.asked)}" + "".join(f"; {why}" for why in self._idle.values() if _open(self.kind, self.asked, (), ())))

    def _check_run(self) -> None:
        given = [n for n in RUN_OPTIONS if getattr(self, n) is not None]
        if given and not KINDS[self.kind].run:
            raise ValueError(f"a {self.kind} has no {given[0]}")
        for name, values in (("tall", TALL), ("tone", TONES), ("worktop", WORKTOP)):
            if getattr(self, name) not in (None, *values):
                raise ValueError(f"the {name} of a {self.kind} must be one of {list(values)}, not {getattr(self, name)!r}")
        if self.gaps is not None and (len(set(self.gaps)) < len(self.gaps) or not set(self.gaps) <= set(GAPS)):
            raise ValueError(f"gaps must be some of {list(GAPS)}, each once, not {self.gaps!r}")
        if self.length is not None:
            if not LENGTH[0] <= self.length <= LENGTH[1]:
                raise ValueError(f"the length of a {self.kind} must be from {LENGTH[0]} to {LENGTH[1]} m, not {self.length}")
            gaps, tall = self.gaps or (), self.tall not in (None, "none")
            if not goes_in(self.length, gaps, tall):
                raise ValueError(f"the length of a {self.kind} with {[*gaps, *(['a tall unit'] if tall else [])]} must be at least {math.ceil(1000 * least(gaps, tall) - 1e-6) / 1000:.3f} m, not {self.length}")
        if self.form in self._idle:
            raise ValueError(self._idle[self.form])

    @property
    def asked(self) -> tuple[tuple[str, str], ...]:
        return tuple((n, getattr(self, n)) for n in CHOICES if n != "layout" and getattr(self, n) is not None)

    @property
    def _idle(self) -> dict[str, str]:
        """The parts of a kitchen that are not made with what is asked for, as some of it would show nowhere in them, and why. Where only the seed
        decides whether it shows, a part that is asked for is made, and the seed picks another."""
        if not KINDS[self.kind].run:
            return {}
        out = {}
        if self.worktop is not None:
            out["wall"] = "the wall part of a kitchen has no worktop: leave --worktop out, its units hang where they do over any"
        nowhere = self.tall == "none" and self.gaps is not None and "fridge" not in self.gaps
        if self.top is not None and (nowhere or self.form is None and self.tall in (None, "none")):
            out["base"] = "the base part of a kitchen has a --top on its tall unit, and panels beside a fridge that go up to it: ask for one of them, or leave --top out"
        if self.tone is not None:
            out["base"] = "the --tone of a kitchen is that of its wall units: leave it out for the base part, which is the same with either"
        return out

    def open(self, made: tuple[str, ...]) -> Odds:
        """What the choice after those `made` may be, so that every option asked for can still be had."""
        return _open(self.kind, self.asked, tuple(self._idle), made)


# `idle`: the forms that are not picked, whatever else is asked for

@lru_cache(maxsize=None)
def _open(kind: str, asked: tuple[tuple[str, str], ...], idle: tuple[str, ...], made: tuple[str, ...]) -> Odds:
    odds = _wanted(kind, asked, idle, made)
    return {n: w for n, w in odds.items() if _leads(kind, asked, idle, (*made, n))}


def _wanted(kind: str, asked: tuple[tuple[str, str], ...], idle: tuple[str, ...], made: tuple[str, ...]) -> Odds:
    name = CHOICES[len(made)]
    want = dict(asked).get(name)
    return {n: w for n, w in options(KINDS[kind], dict(zip(CHOICES, made))).items() if want in (None, n) and not (name == "form" and n in idle)}


@lru_cache(maxsize=None)
def _leads(kind: str, asked: tuple[tuple[str, str], ...], idle: tuple[str, ...], made: tuple[str, ...]) -> bool:
    """Whether some piece has all of these choices and all that is asked for."""
    return len(made) == len(CHOICES) or any(_leads(kind, asked, idle, (*made, n)) for n in _wanted(kind, asked, idle, made))
