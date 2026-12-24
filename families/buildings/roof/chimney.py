"""Chimney stacks. No bpy.

`pots`      clay pots in a row on a corbelled head
`hood`      a slab on short piers over the flues
`plain`     a head of two courses, the flues open
"""
from core.mesh import moved, revolve
from core.streams import Streams

from .shape import Meshes, block

TOPS: tuple[str, ...] = ("pots", "pots", "hood", "plain")
OUT: tuple[float, float] = (0.5, 0.75)          # across the wall
FLUE: float = 0.42
FLUES: tuple[int, ...] = (1, 2, 2, 3, 4)
HEIGHT: tuple[float, float] = (1.0, 2.5)        # of the brick, over the roof


def chimney(seeded: Streams, face: str) -> Meshes:
    """The stack at the `face` wall. Its back, at x = 0, is flat; it stands towards +x and runs along y."""
    top, flues = seeded("chimney top", face).pick(TOPS), seeded("chimney flues", face).pick(FLUES)
    size = seeded("chimney size", face)
    w, h, pot = size.draw(OUT), size.draw(HEIGHT), size.draw((0.3, 0.6))
    length = 0.3 + FLUE * flues

    def course(z0: float, z1: float, out: float, role: str = "brick") -> Meshes:
        """A band round the stack that leaves its back flat."""
        return [block(w + out, length + 2 * out, z0, z1, role, (w + out) / 2)]
    out = [*course(0.0, h - 0.24, 0.0), *course(h - 0.24, h - 0.12, 0.05), *course(h - 0.12, h, 0.09, "trim")]
    spots = [(i - (flues - 1) / 2) * FLUE for i in range(flues)]
    if top == "pots":
        for y in spots:
            clay = revolve(((0.0, h - 0.02), (0.15, h - 0.02), (0.12, h + pot), (0.08, h + pot), (0.08, h + pot - 0.06),
                            (0.0, h + pot - 0.06)), 8, ("brick",) * 4 + ("metal",))
            out.append(moved(clay, (w / 2, y, 0.0)))
    elif top == "hood":
        ends = (-length / 2 + 0.1, *(y + FLUE / 2 for y in spots[:-1]), length / 2 - 0.1)
        out += [block(w - 0.06, 0.12, h - 0.01, h + 0.26, "brick", w / 2, y) for y in ends]
        out += course(h + 0.26, h + 0.35, 0.05, "trim")
    else:
        out += [block(0.24, 0.24, h - 0.05, h + 0.012, "metal", w / 2, y) for y in spots]
    return out
