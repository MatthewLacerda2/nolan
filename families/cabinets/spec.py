"""User-facing parameters for one cabinet."""
from dataclasses import dataclass
from functools import lru_cache

from core.furniture.styles import STYLES

from .kinds import BASES, BODIES, CHOICES, FITS, FRONTS, HANDLES, KINDS, TOPS, Odds, options


@dataclass(frozen=True)
class CabinetSpec:
    """Everything needed to build one cabinet. Frozen; invalid values raise ValueError.

    `seed` picks the structure and the sizes; `color_seed` the colours only (None = same as `seed`). `style`, `form` (one
    of the kind's), `base`, `top`, `front`, `fit` (how the fronts sit), `handle` and `body` (what the case is of) override
    the seed's choice, which is then made among the pieces that have them all."""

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
        if not self.open(()):
            raise ValueError(f"no {self.kind} is made with {dict(self.asked)}")

    @property
    def asked(self) -> tuple[tuple[str, str], ...]:
        return tuple((n, getattr(self, n)) for n in CHOICES if n != "layout" and getattr(self, n) is not None)

    def open(self, made: tuple[str, ...]) -> Odds:
        """What the choice after those `made` may be, so that every option asked for can still be had."""
        return _open(self.kind, self.asked, made)


@lru_cache(maxsize=None)
def _open(kind: str, asked: tuple[tuple[str, str], ...], made: tuple[str, ...]) -> Odds:
    odds = _wanted(kind, asked, made)
    return {n: w for n, w in odds.items() if _leads(kind, asked, (*made, n))}


def _wanted(kind: str, asked: tuple[tuple[str, str], ...], made: tuple[str, ...]) -> Odds:
    want = dict(asked).get(CHOICES[len(made)])
    return {n: w for n, w in options(KINDS[kind], dict(zip(CHOICES, made))).items() if want in (None, n)}


@lru_cache(maxsize=None)
def _leads(kind: str, asked: tuple[tuple[str, str], ...], made: tuple[str, ...]) -> bool:
    """Whether some piece has all of these choices and all that is asked for."""
    return len(made) == len(CHOICES) or any(_leads(kind, asked, (*made, n)) for n in _wanted(kind, asked, made))
