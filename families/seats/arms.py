"""The arms of a seat. Pure Python."""
from core.mesh import Vec3
from core.streams import Streams

from .back import Field
from .lines import along, at_height, bent, curved, reach_at
from .parts import FIRST, LAST, Bar, Shape, named, sunk
from .structure import Sizes


def short_arms(f: Field, s: Sizes, seeded: Streams, left: str, right: str, parts: list[Shape], outline: tuple,
               stand: float) -> list[Shape]:
    """An arm from each side of the back forward, on a post that stands in the seat."""
    size = seeded("arm")
    front, out, wide = size.draw((-0.32, -0.16)) * s.depth, size.draw((0.008, 0.026)), size.draw((0.036, 0.05))
    thick, z = 0.020, s.seat + s.arm
    made: list[Shape] = []
    for x, name, held in ((-1, "left", left), (1, "right", right)):
        path = named(parts)[held].path
        root = at_height(path if x < 0 else path[::-1], z - thick / 2 + 0.004)
        y0 = front
        edge = reach_at(outline, y0) - 0.026
        tip: Vec3 = (x * (edge + out + 0.012), y0 - 0.045, z - thick / 2)
        mid: Vec3 = (x * (max(edge, abs(root[0])) + out + 0.008), (y0 + root[1]) / 2, z - thick / 2)
        line = curved((root, mid, tip), 7)
        made.append(Bar(f"arm {name}", "frame", line, wide, thick, (0.0, 0.0, 1.0), (sunk(held, FIRST),), False,
                        tuple(_widening(k / (len(line) - 1)) for k in range(len(line))), eased=(LAST,), edge=0.006))
        over = min(line, key=lambda p: abs(p[1] - y0 + 0.012))
        a, b = (x * edge, y0 + 0.012, stand), over
        post, sizes = along(a, b, ((0, 0.8), (0.3, 1.3), (0.55, 1.0), (1, 0.8)))
        made.append(Bar(f"arm post {name}", "frame", post, 0.020, 0.020, (0.0, 1.0, 0.0), (sunk("seat", FIRST),
                        sunk(f"arm {name}", LAST)), sizes=sizes, sides=10))
    return made


def _widening(t: float) -> float:
    """An arm is slim where it meets the back and widest a little before its end."""
    return 0.55 + 0.45 * min(1.0, 1.35 * t)


def looped(f: Field, s: Sizes, seeded: Streams, left: tuple, right: tuple, seat_z: float, x_seat: float, front: float,
           held: tuple[str, str], thick: float, radius: float) -> list[Shape]:
    """A bent arm: out of the back's side, forward, and down to the seat's own frame."""
    size = seeded("bent arm")
    out, slope = size.draw((0.012, 0.035)), size.draw((-0.012, 0.012))
    z = s.seat + s.arm - thick / 2
    made: list[Shape] = []
    for x, name, (upright, line), rail in ((-1, "left", left, held[0]), (1, "right", right, held[1])):
        root = at_height(line if x < 0 else line[::-1], z)
        wide = max(abs(root[0]), x_seat) + out
        path = bent((root, (x * wide, root[1] - 0.07, z), (x * wide, front - 0.02, z + slope), (x * x_seat, front, seat_z)), radius)
        made.append(Bar(f"arm {name}", "frame", path, thick, thick, joins=(sunk(upright, FIRST), sunk(rail, LAST))))
    return made
