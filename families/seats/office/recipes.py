"""An office chair's parts put together. Pure Python."""
from dataclasses import dataclass, replace

from core.furniture.lines import bent, oval, rounded
from core.furniture.members import board
from core.furniture.parts import FIRST, LAST, Bar, Shape, Slab, beside, rests, sunk
from core.furniture.soft import bowed, folds, squared
from core.streams import Streams

from ..recipes.stick import OUTLINES, back_of, field_of
from ..structure import Sizes, Variants
from .arms import arms
from .backs import SEWN, back, headrest, spine_of, support
from .base import STARS, WORKS, standing
from .bent import BentQuilt, BentSoft, narrowed, pad_outline
from .kinds import TURNED
from .structure import OfficeSizes, OfficeVariants

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
PLATE = 0.014               # the plate or the board under the cushion, m
WATERFALL = 0.135           # how far back from its front edge a seat starts to fall


@dataclass(frozen=True)
class Works(Slab):
    """The box of the mechanism, of steel, with springs in it."""

    filled: float = 1600.0      # kg/m3, all in


@dataclass(frozen=True)
class Made:
    parts: tuple[Shape, ...]
    back: tuple[str, ...]       # those one leans on


def office(v: OfficeVariants, s: OfficeSizes, seeded: Streams) -> Made:
    if v.back in TURNED:
        return _wooden(v, s, seeded)
    pan, cushion, under = _seat(v, s, seeded)
    spine, thick = spine_of(v, s)
    works, z = _works(v, s, seeded, under, "pan")
    made, holder, into = back(v, s, seeded, spine, thick)
    parts = [*standing(v, s, seeded, z), *works, pan, *cushion, *made, *support(v, s, seeded, spine, holder, into, z)]
    if v.arms != "none":
        parts += arms(v, s, seeded, under)
    if v.headrest:
        parts += headrest(v, s, seeded, spine)
    return Made(tuple(parts), tuple(p.name for p in made if p.role in ("cushion", "back")))


def _seat(v: OfficeVariants, s: OfficeSizes, seeded: Streams) -> tuple[Slab, list[Shape], float]:
    """The plate, the cushion on it, whose front falls away, and the height of the plate's underside."""
    size = seeded("seat shape")
    fall, square, narrower, curl = size.draw((0.026, 0.042)), size.draw((3.2, 5.5)), size.draw((0.04, 0.14)), size.draw((0.10, 0.35))
    ribbed = v.back == "ribbed"
    crown = 0.004 if ribbed else 0.30 * s.cushion
    thick = max(0.7 * s.cushion, 0.052) if ribbed else 0.70 * s.cushion
    low = s.seat - thick - (0.022 if ribbed else crown)
    flat, grid = pad_outline(s.width, s.depth, square)
    bends = {"fall": (WATERFALL - s.depth / 2, fall), "curl": curl}
    parts: list[Shape] = [BentSoft("cushion", "cushion", (0.0, 0.0, low), X, Y, narrowed(flat, narrower, s.depth), thick, (rests("pan", 0.02),), edge=0.013, crown=(0.0, crown), full=0.010,
                                   grid=grid, square=square, folds=folds(seeded("seat cloth"), 0.2 if ribbed else 0.7, s.width / 2), piped=("top",) if v.piping != "none" else (),
                                   filled=45.0, **bends)]
    if ribbed:
        wide, deep = s.width * (1 - narrower) - 0.05, s.depth - 0.04
        ribs = round(deep / 0.055) // 2 * 2 + 1
        sunk_by = fall + 0.006
        parts.append(BentQuilt("seat panel", "cushion", (0.0, 0.0, low + thick - sunk_by), Y, (-1.0, 0.0, 0.0), bowed(deep, wide, 0.02), sunk_by + 0.006, (rests("cushion", SEWN),),
                               pattern="channels", pitch=(deep / ribs, 0.2), deep=0.018, folds=folds(seeded("seat panel cloth"), 0.15), along=0, **bends))
    front, rear, half = WATERFALL - s.depth / 2 + 0.005, s.depth / 2 - 0.03, s.width / 2 * (1 - narrower) - 0.03
    middle = (front + rear) / 2
    plate = tuple((x, y - middle) for x, y in rounded(((-half, front), (half, front), (0.94 * half, rear), (-0.94 * half, rear)), (0.05,) * 4, 0.2))
    pan = Slab("pan", "shell", (0.0, middle, low + 0.002 - PLATE), X, Y, plate, PLATE, (rests("mechanism"),), 0.004, rim=2)
    return pan, parts, low + 0.002 - PLATE


def _works(v: OfficeVariants, s: OfficeSizes, seeded: Streams, under: float, holder: str) -> tuple[list[Shape], float]:
    """The mechanism the seat turns and tilts on, the knob of its spring, and its levers; and the height of its middle."""
    size = seeded("mechanism")
    half, long, knob = size.draw((0.075, 0.092)), size.draw((0.105, 0.125)), size.draw((0.016, 0.024))
    top = under + 0.0005
    shape = rounded(((-0.7 * half, -long), (0.7 * half, -long), (half, 0.0), (half, long), (-half, long), (-half, 0.0)), (0.02, 0.02, 0.03, 0.012, 0.012, 0.03), 0.2)
    parts: list[Shape] = [Works("mechanism", "works", (0.0, 0.0, top - WORKS), X, Y, shape, WORKS, (), 0.009, rim=2)]
    low = top - WORKS
    line = ((low - 0.030, 0.8), (low - 0.027, 1.0), (low - 0.010, 0.94), (low - 0.008, 0.45), (low + 0.010, 0.45))
    y = -max(0.068, STARS[v.base].hub + knob + 0.006)       # beside the hub, however low the seat goes
    parts.append(Bar("tension knob", "works", tuple((0.0, y, z) for z, _ in line), 2 * knob, 2 * knob, Y, (sunk("mechanism", LAST),), sizes=tuple(r for _, r in line), sides=16))
    ends = seeded("lever reach").draw((0.90, 1.02)) * s.width / 2
    for k, x in enumerate((1, -1)[:v.levers]):
        z, y = low + 0.013, -0.035
        path = bent(((x * 0.05, y, z), (x * (ends - 0.07), y - 0.006, z), (x * ends, y - 0.012, z - 0.004)), 0.05)
        n = len(path)
        parts.append(Bar(f"lever {k}", "works", (*path, (x * (ends + 0.012), y - 0.013, z - 0.005), (x * (ends + 0.05), y - 0.016, z - 0.008)), 0.008, 0.006, Z, (sunk("mechanism", FIRST),),
                         sizes=(*(1.0,) * n, 2.6, 2.2), eased=(LAST,), sides=8))
    return parts, top - 0.5 * WORKS


def _wooden(v: OfficeVariants, s: OfficeSizes, seeded: Streams) -> Made:
    """A solid seat, the back and the arms standing in it as a chair's do (`../recipes/stick.py`), on an iron mechanism."""
    size = seeded("wooden seat")
    thick, dish, leg = size.draw((0.030, 0.040)), size.draw((0.007, 0.010)), size.draw((0.040, 0.047))
    padded, outline_ = v.cover != "none", seeded("wooden seat outline").pick(("shield", "round", "square"))
    chair = Variants(v.style, v.place, "stick", "star", v.back, "pad" if padded else "solid", v.arms != "none", "none", "none", outline_, "wood", "wood", "none", "none", 1, True)
    sizes = Sizes(s.width, s.width, s.depth, s.seat, s.seat + s.back, s.lean, 0.10 * s.width, leg, 0.0, s.arm, thick, None, 0.0, None)
    squareness, narrower = OUTLINES[outline_]
    outline = oval(s.width, s.depth, squareness, narrower)
    top = s.seat - (0.028 if padded else 0.0)
    dish = 0.0 if padded else dish
    works, z = _works(v, s, seeded, top - thick, "seat")
    seat = replace(board(outline, top, thick, (rests("mechanism"),), min(0.45 * thick, 0.012), dish))
    f, post = field_of(chair, sizes, seeded, outline, top)
    parts: list[Shape] = [*standing(v, s, seeded, z), *works, seat]
    if padded:
        inner = bowed((0.72 if v.arms != "none" else 0.80) * s.width, 0.70 * s.depth, 0.08, (-0.008, -0.008))
        parts.append(BentSoft("pad", "cushion", (0.0, -0.03, top - 0.001), X, Y, inner, 0.016, (rests("seat", 0.01),), edge=0.006, crown=(0.0, 0.012), grid=squared(inner),
                              folds=folds(seeded("seat cloth"), 0.4, 0.18), piped=("top",)))
    held = back_of(chair, sizes, seeded, f, post, outline, dish, thick)
    parts += [replace(p, role="swivel") if p.role in ("frame", "back") else p for p in held]
    return Made(tuple(parts), tuple(p.name for p in held))
