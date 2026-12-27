"""The arms of a seat. Pure Python."""
from core.furniture.lines import along, at_height, bent, curved, reach_at
from core.furniture.parts import FIRST, LAST, Bar, Shape, named, sunk
from core.mesh import Vec3
from core.streams import Streams

from .back import Field
from .structure import Sizes


def short_arms(f: Field, s: Sizes, seeded: Streams, left: str, right: str, parts: list[Shape], outline: tuple,
               stand: float) -> list[Shape]:
    """An arm from each side of the back forward, on a post that stands in the seat."""
    size = seeded("arm")
    front, out, wide = size.draw((-0.20, -0.08)) * s.depth, size.draw((0.008, 0.026)), size.draw((0.036, 0.05))
    thick, z = 0.020, s.seat + s.arm
    slim = min(0.55, 0.62 * named(parts)[left].width / wide)
    made: list[Shape] = []
    for x, name, held in ((-1, "left", left), (1, "right", right)):
        path = named(parts)[held].path
        root = at_height(path if x < 0 else path[::-1], z - thick / 2 + 0.004)
        root = (root[0], root[1] - 0.2 * named(parts)[held].width, root[2])
        y0 = front
        edge = reach_at(outline, y0) - 0.026
        tip: Vec3 = (x * (edge + out + 0.012), y0 - 0.045, z - thick / 2)
        mid: Vec3 = (x * (max(edge, abs(root[0])) + out + 0.008), (y0 + root[1]) / 2, z - thick / 2)
        line = curved((root, mid, tip), 7)
        made.append(Bar(f"arm {name}", "frame", line, wide, thick, (0.0, 0.0, 1.0), (sunk(held, FIRST),), False,
                        tuple(_widening(k / (len(line) - 1), slim) for k in range(len(line))), eased=(LAST,), edge=0.006))
        over = min(line, key=lambda p: abs(p[1] - y0 + 0.012))
        a, b = (x * edge, y0 + 0.012, stand), over
        post, sizes = along(a, b, ((0, 0.8), (0.3, 1.3), (0.55, 1.0), (1, 0.8)))
        made.append(Bar(f"arm post {name}", "frame", post, 0.020, 0.020, (0.0, 1.0, 0.0), (sunk("seat", FIRST),
                        sunk(f"arm {name}", LAST)), sizes=sizes, sides=10))
    return made


def _widening(t: float, least: float) -> float:
    """An arm is slim where it meets the back and widest a little before its end."""
    return least + (1.0 - least) * min(1.0, 1.35 * t)


def looped(s: Sizes, seeded: Streams, upright: tuple[str, tuple], seat_z: float, front: float,
           legs: tuple[tuple, tuple], thick: float, radius: float) -> list[Shape]:
    """A bent arm: out of the back's side, forward, and down into the front leg, under its bend."""
    size = seeded("bent arm")
    out, slope = size.draw((0.012, 0.035)), size.draw((-0.012, 0.012))
    z = s.seat + s.arm - thick / 2
    made: list[Shape] = []
    for x, name, leg in ((-1, "left", legs[0]), (1, "right", legs[1])):
        root = at_height(upright[1] if x < 0 else upright[1][::-1], z)
        root = (root[0] + 0.06 * x * thick, root[1] - 0.16 * thick, z)      # clear of what the frame holds inside it
        foot = at_height(leg[1], seat_z)
        wide = max(abs(root[0]), abs(foot[0])) + out
        path = bent((root, (x * wide, root[1] - 0.07, z), (x * wide, front, z + slope), foot), radius)
        made.append(Bar(f"arm {name}", "frame", path, thick, thick, joins=(sunk(upright[0], FIRST), sunk(leg[0], LAST, 0.11))))
    return made
