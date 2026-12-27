"""A folding table, open: a pair of crossed legs at each side, pinned where they cross, their heads on two rails."""
import math

from core.furniture.lines import at_height
from core.furniture.parts import FIRST, LAST, Bar, Shape, rests, sunk
from core.streams import Streams

from ..kinds import METALS, Sitter
from ..structure import Sizes, Variants
from ..tops import under


def folding(v: Variants, s: Sizes, seeded: Streams, sitter: Sitter) -> tuple[list[Shape], list[Shape]]:
    size, metal, top = seeded("folding"), v.frame in METALS, under(v, s)
    deep, thin = (size.draw((0.020, 0.026)), 0.009) if metal else (size.draw((0.040, 0.050)), 0.020)
    r = s.width / 2
    # who sits at it sits beyond the two crosses, their feet before them
    a = min(0.70 * r, r - sitter.under - sitter.sides - 0.014) - thin / 2
    foot, head = size.draw((0.74, 0.86)) * r, size.draw((0.50, 0.60)) * r
    rail = 0.022 if metal else 0.036
    reach = math.sqrt((r - 0.014) ** 2 - (head + rail / 2) ** 2) - 0.008 if v.shape == "round" else r - 0.010
    parts: list[Shape] = [Bar(f"head rail {name}", "frame", ((-reach, k * head, top - rail / 2), (reach, k * head, top - rail / 2)),
                              rail, rail, (0.0, 0.0, 1.0), (), False, eased=(FIRST, LAST), edge=0.0025, solid=True)
                          for k, name in ((-1, "front"), (1, "rear"))]
    on = list(parts)
    z = top - rail / 2
    lines = {}
    for k, side in ((-1, "left"), (1, "right")):
        for n, (lean, x) in enumerate(((1, a), (-1, a - thin))):        # the outer one from the front up to the rear
            line = lines[k, n] = ((k * x, -lean * foot, 0.0), (k * x, lean * head, z))
            joins = (rests(f"head rail {'rear' if lean > 0 else 'front'}", 0.03), *((rests(f"leg {side} 0"),) if n else ()))
            parts.append(Bar(f"leg {side} {n}", "frame", line, deep, thin, (1.0, 0.0, 0.0), joins, False, level=(FIRST,), edge=0.002, solid=True))
        middle = z * foot / (foot + head)
        parts.append(Bar(f"pin {side}", "frame", ((k * (a - 1.5 * thin - 0.003), 0.0, middle), (k * (a + 0.5 * thin + 0.003), 0.0, middle)),
                         0.45 * deep, 0.45 * deep, (0.0, 0.0, 1.0), (rests(f"leg {side} 0", 0.03), rests(f"leg {side} 1", 0.03)),
                         eased=(FIRST, LAST), sides=10, solid=True))
    # low enough to put a foot over, or on the floor, where the two legs and the bar are one loop
    low = size.draw((0.07, 0.112))
    low = 0.25 * deep if v.form == "looped" else low
    for n, name in enumerate(("front", "rear")):
        parts.append(Bar(f"stretcher {name}", "frame", (at_height(lines[-1, n], low), at_height(lines[1, n], low)), 0.5 * deep, 0.5 * deep,
                         (0.0, 0.0, 1.0), (sunk(f"leg left {n}", FIRST), sunk(f"leg right {n}", LAST)), sides=10, solid=True))
    return parts, on
