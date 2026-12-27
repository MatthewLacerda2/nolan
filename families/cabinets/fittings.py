"""What a filing cabinet has on its drawers besides handles: a holder with a card in it, and one lock. Pure Python."""
from collections.abc import Sequence

from core.furniture.boards import Assembly, board
from core.furniture.fronts import Front
from core.furniture.handles import surface_at
from core.furniture.parts import FIRST, Bar, rests, sunk
from core.streams import Streams

HOLDER = (0.074, 0.040)     # m
OFF = 0.008                 # from a handle to its holder
FILES = 0.20                # a lower drawer holds pens, and has no label


def label_and_lock(asm: Assembly, fronts: Sequence[Front], seeded: Streams) -> None:
    """A holder by the handle of each drawer for files, and a lock in the corner of the first."""
    aside = seeded("label at the left").chance(0.25)
    for f in fronts:
        if f.drawer and f.rect[3] - f.rect[2] > FILES:
            for n, (x, z) in enumerate(_places(asm, f, aside)):
                _label(asm, f, f"label {f.name.removeprefix('front ')}.{n}", x, z)
    first = next(f for f in fronts if f.drawer)
    x, z = first.rect[1] - min(0.024, _frame(first) / 2 or 1.0), first.rect[3] - 0.024
    name, y, thick = surface_at(first, x, z)
    asm.add(Bar("lock", "handle", ((x, y + 0.5 * thick, z), (x, y + 0.0005, z), (x, y - 0.0003, z), (x, y - 0.003, z), (x, y - 0.0045, z)), 0.018, 0.018, (0.0, 0.0, 1.0),
                (sunk(name, FIRST),), True, (0.4, 0.4, 1.0, 1.0, 0.85),
                sides=16, solid=True))
    asm.add(board("lock slot", "label", (x - 0.0012, y - 0.0050, z - 0.0045), (x + 0.0012, y - 0.0044, z + 0.0045), "y", 0.0002, joins=(rests("lock"),)))


def _frame(f: Front) -> float:
    """How wide the frame of a front is, 0 for a flat one."""
    return 2 * f.parts[0].half[0] if len(f.parts) > 1 else 0.0


def _places(asm: Assembly, f: Front, aside: bool) -> list[tuple[float, float]]:
    """The middles of its holders: over each handle, under it where the frame leaves no room, or in the corner of a flat front.
    None where there is no room for one."""
    x0, x1, z0, z1 = f.rect
    wide, tall = HOLDER
    if aside and not _frame(f):
        return [(x0 + 0.024 + wide / 2, z1 - 0.026 - tall / 2)]
    tag = f"handle {f.name.removeprefix('front ')}."
    boxes = [p.box for p in asm.parts if p.name.startswith(tag)]
    if not boxes:
        return [((x0 + x1) / 2, z1 - 0.080)]
    high, low = max(b[1][2] for b in boxes) + OFF + tall / 2, min(b[0][2] for b in boxes) - OFF - tall / 2
    if high + tall / 2 > z1 - _frame(f) - 0.006:
        high = low
    return [(p[0], high) for p in f.pulls if high - tall / 2 > z0 + 1.2 * _frame(f) + 0.006]


def _label(asm: Assembly, f: Front, name: str, x: float, z: float) -> None:
    wide, tall = HOLDER
    on, y, _ = surface_at(f, x, z)
    asm.add(board(f"holder {name}", "handle", (x - wide / 2, y - 0.0022, z - tall / 2), (x + wide / 2, y, z + tall / 2), "y", 0.001, joins=(rests(on),)))
    asm.add(board(name, "label", (x - wide / 2 + 0.005, y - 0.0028, z - tall / 2 + 0.005), (x + wide / 2 - 0.005, y - 0.0022, z + tall / 2 - 0.005), "y", 0.0002,
                  joins=(rests(f"holder {name}"),)))
