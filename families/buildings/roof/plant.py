"""Vent pipes, and the cooling plant of lofts and towers. No bpy. Pipe and duct sizes are judged by eye.
Coarser, thin pipes are square and lose their collars, and a cooling unit and its duct lose their lids and joints."""
from core.mesh import moved
from core.streams import Streams

from ..detail import WHOLE, Fine
from .shape import Meshes, block, pipe, quarter, round_one

CAPS: tuple[str, ...] = ("open", "open", "cap", "cap", "mushroom")
UNIT: tuple[float, float, float] = (1.89, 1.18, 0.85)       # a packaged 5 ton one
UNIT_SCALE: tuple[float, float] = (1.0, 1.35)
SLEEPER: float = 0.22


def pipes(seeded: Streams, k: int, fine: Fine = WHOLE) -> Meshes:
    """A cluster of vent pipes, or one wide `mushroom` ventilator."""
    kind, count = seeded("pipe cap", k).pick(CAPS), seeded("pipe count", k).pick((1, 2, 2, 3))
    size, turn = seeded("pipe size", k), seeded("pipe side", k).pick((0, 1))
    r, h = size.draw((0.06, 0.1)), size.draw((0.7, 1.25))
    if kind == "mushroom":
        w = 5.0 * r
        return [block(1.7 * w, 1.7 * w, 0.0, 0.25, "metal"), pipe(0.62 * w, 0.2, 0.55, "ac", 12, fine),
                round_one(((0.0, 0.5), (w, 0.5), (w, 0.62), (0.6 * w, 0.62 + 0.4 * w), (0.0, 0.62 + 0.5 * w)), 12, "ac", fine)]
    out: Meshes = []
    for i in range(count):
        top, x = h * (1.0 - 0.22 * (i % 2)), (i - (count - 1) / 2) * 0.45
        made = [pipe(r, 0.0, top, "metal", fine=fine)]
        if not fine.under("trim", 0.14, 3.0):
            made.append(round_one(((0.0, 0.0), (2.2 * r, 0.0), (1.2 * r, 0.14), (0.0, 0.14)), 8, "trim", fine))
        if kind == "cap":
            made.append(round_one(((0.0, top + 0.06), (2.1 * r, top + 0.06), (0.0, top + 0.06 + 1.5 * r)), 8, "metal", fine))
        if kind == "cap" and not fine.slack("metal"):
            made.append(block(0.02, 0.02, top - 0.05, top + 0.08, "metal"))
        out += [moved(m, (x, 0.0, 0.0)) for m in made]
    return quarter(out, turn)


def unit(seeded: Streams, k: int, fine: Fine = WHOLE) -> tuple[Meshes, Meshes]:
    """A packaged air conditioner on sleepers, a grille on its flanks and a fan on its top; and the duct
    that leaves its end and goes down through the roof."""
    size, turn = seeded("unit size", k), seeded("unit side", k).pick((0, 1, 2, 3))
    long, deep, tall = (n * f for n, f in zip(UNIT, (size.draw(UNIT_SCALE),) * 3))
    z0, z1 = SLEEPER, SLEEPER + tall
    made = [block(long, deep, z0, z1, "ac")]
    if not fine.under("ac", 0.025, 3.0):
        made.append(block(long + 0.05, deep + 0.05, z1 - 0.06, z1 + 0.02, "ac"))
    made += [block(0.14, deep + 0.2, 0.0, z0 + 0.01, "metal", s * 0.36 * long) for s in (-1, 1)]
    made += [block(0.5 * long, 0.03, z0 + 0.12, z1 - 0.16, "metal", -0.18 * long, s * deep / 2) for s in (-1, 1)]
    fan = round_one(((0.0, z1), (0.36 * deep, z1), (0.36 * deep, z1 + 0.14), (0.3 * deep, z1 + 0.14), (0.3 * deep, z1 + 0.06),
                     (0.0, z1 + 0.06)), 14, ("ac",) * 4 + ("metal",), fine)
    made.append(moved(fan, (-0.2 * long, 0.0, 0.0)))
    duct = seeded("duct", k)
    run, wide, high = duct.draw((1.4, 4.2)), duct.draw((0.5, 0.75)) * deep, duct.draw((0.35, 0.5))
    x0, x1, mid = long / 2, long / 2 + run, z0 + 0.15 + high / 2
    pipework = [block(run, wide, mid - high / 2, mid + high / 2, "ac", (x0 + x1) / 2),
                block(high, wide, 0.0, mid - high / 2 + 0.01, "ac", x1 - high / 2),
                block(high + 0.16, wide + 0.16, 0.0, 0.1, "metal", x1 - high / 2)]
    if fine.under("ac", 0.05, 6.0):
        return quarter(made, turn), quarter(pipework, turn)
    joints = max(1, round(run / 1.2))
    pipework += [block(0.05, wide + 0.07, mid - high / 2 - 0.035, mid + high / 2 + 0.035, "ac",
                       x0 + 0.04 + (run - high - 0.1) * i / joints) for i in range(joints + 1)]
    return quarter(made, turn), quarter(pipework, turn)
