"""The arms of an office chair, but for a wooden one's: from under the seat out and up beside it. Pure Python."""
from core.furniture.lines import bent
from core.furniture.parts import FIRST, LAST, Bar, Shape, rests, sunk
from core.furniture.soft import folds
from core.streams import Streams

from .bent import BentSoft, pad_outline
from .structure import OfficeSizes, OfficeVariants

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
ROOT = 0.112            # how far from the middle they start under the seat, clear of the mechanism, m


def arms(v: OfficeVariants, s: OfficeSizes, seeded: Streams, under: float) -> list[Shape]:
    """`under` is the height of the underside of the plate that holds the seat."""
    size = seeded("arm shape")
    long, wide, soft, y = size.draw((0.23, 0.28)), size.draw((0.066, 0.088)), size.draw((0.0, 1.0)), size.draw((-0.005, 0.02))
    top, padded = s.seat + s.arm, v.type == "executive"
    thick = 0.024 + (0.018 if padded else 0.008) * soft
    foot, out = top - thick - 0.006, s.width / 2 + 0.028 + 0.010 * soft
    made: list[Shape] = []
    for x, name in ((-1, "left"), (1, "right")):
        if v.arms == "loop":
            t = 0.021 + 0.008 * soft
            z, far, bar = under - t / 2 + 0.0008, x * (out + t / 2), foot - t / 2 + 0.005
            path = bent(((x * ROOT, y - 0.10, z), (far, y - 0.10, z), (far, y - 0.135, bar), (far, y + 0.135, bar), (far, y + 0.09, z), (x * ROOT, y + 0.09, z)), 0.055)
            made.append(Bar(f"arm loop {name}", "swivel", path, t, t, None, (rests("pan", 0.004),), eased=(FIRST, LAST), sides=12))
            held, middle = rests(f"arm loop {name}", 0.03), far
        elif v.arms == "fixed":
            t, middle = 0.017, x * (out + 0.012)
            z = under - t / 2 + 0.0008
            path = bent(((x * ROOT, y + 0.01, z), (middle, y + 0.01, z), (middle, y + 0.005, foot + 0.4 * thick)), 0.07)
            made.append(Bar(f"arm bracket {name}", "swivel", path, t, 0.050 + 0.02 * soft, Y, (rests("pan", 0.004), sunk(f"arm {name}", LAST)), False, eased=(FIRST,), edge=0.006))
            held, middle = None, middle
        else:
            t, middle = 0.012, x * (out + 0.008)
            z = under - t / 2 + 0.0008
            path = bent(((x * ROOT, y + 0.01, z), (middle, y + 0.01, z), (middle, y + 0.01, z + 0.085)), 0.03)
            split = foot - 0.075
            made += [Bar(f"arm bracket {name}", "swivel", path, t, 0.048, Y, (rests("pan", 0.004), sunk(f"arm sleeve {name}", LAST)), False, eased=(FIRST,), edge=0.004),
                     Bar(f"arm sleeve {name}", "swivel", ((middle, y + 0.01, z + 0.038), (middle, y + 0.01, split)), 0.030, 0.062, Y, (), False, eased=(FIRST, LAST), edge=0.010),
                     Bar(f"arm post {name}", "swivel", ((middle, y + 0.01, split - 0.045), (middle, y + 0.01, foot + 0.4 * thick)), 0.018, 0.042, Y,
                         (sunk(f"arm sleeve {name}", FIRST), sunk(f"arm {name}", LAST)), False, edge=0.006)]
            held = None
        shape, grid = pad_outline(wide, long, 3.0)
        made.append(BentSoft(f"arm {name}", "pad", (middle, y - 0.005, foot), X, Y, shape, thick, (held,) if held else (), edge=0.009, crown=(0.0, 0.006), full=0.003, grid=grid,
                         folds=folds(seeded("arm cloth", name), 0.15, 0.1), square=3.0, filled=300.0))
    return made
