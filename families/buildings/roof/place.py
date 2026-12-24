"""Which parts stand on a roof, and where. No bpy.

`plan_roof` works from the largest part to the smallest: the lift's machine room and the water tank, or
the head of the stairs; the chimneys, by the side walls; skylights, hatches, cooling units with their
ducts, vent pipes. A part asks for a seeded spot and gets the nearest one that is free; one that
finds none is left out. What is tall stands back from the street.
"""
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from core.mesh import Vec3, bounds, moved
from core.streams import Stream, Streams

from ..face import RoofPart, Solid
from ..grid import Footprint
from .bulkhead import landing, lift_bulkhead, stair_bulkhead
from .chimney import chimney
from .light import hatch, skylight
from .plant import pipes, unit
from .shape import Meshes, centred, quarter
from .tank import tank

WALK_UP: int = 6                # most storeys that mains pressure and stairs serve: over it a tank and a lift
TALL: float = 1.5               # a part higher than this stands back from the street
BACK: tuple[float, float] = (2.0, 0.25)     # by so many metres, and so much of the roof's depth
GAP: float = 0.3                # between two parts
SMALL = {"skylight": skylight, "hatch": hatch, "unit": unit, "pipe": pipes}     # by falling size, what makes each
AREA_EACH: float = 130.0        # m2 of roof for one more of a small part, and for a second tank six times that
MOST: int = 5
STEPS: tuple[int, int] = (15, 31)


@dataclass
class Roof:
    """The parts of one roof. `clear` is the ground they may cover, inside the parapets, at the height `z`."""
    clear: Footprint
    street: float               # y of the front wall
    depth: float                # of the roof
    z: float
    solids: list[Solid] = field(default_factory=list)
    parts: list[RoofPart] = field(default_factory=list)
    landings: list[Footprint] = field(default_factory=list)     # before the doors, where nothing stands

    def zone(self, height: float) -> Footprint:
        x0, x1, y0, y1 = self.clear
        return x0, x1, max(y0, self.street + tall_back(self.depth)) if height > TALL else y0, y1

    def room(self) -> tuple[float, float]:
        """What the clear ground for a tall part measures."""
        x0, x1, y0, y1 = self.zone(TALL + 1.0)
        return x1 - x0, y1 - y0

    def put(self, kinds: dict[str, Meshes], at: tuple[float, float], xs: tuple[float, ...] | None = None) -> bool:
        """Stand something, the meshes of each kind of part in it, on the free spot nearest to
        `at`, shares of the ground from its low corner, or give up. `xs` holds it at one x."""
        everything = centred([m for meshes in kinds.values() for m in meshes])
        (_, _, _), (hx, hy, high) = bounds(everything)
        x0, x1, y0, y1 = self.zone(high)
        if y1 - y0 < 2 * hy or xs is None and x1 - x0 < 2 * hx:
            return False

        def spots(a: float, b: float, count: int, share: float) -> list[float]:
            return [a + (b - a) * share, *(a + (b - a) * i / count for i in range(count + 1))]
        across = xs or spots(x0 + hx, x1 - hx, STEPS[0], at[0])
        along = spots(y0 + hy, y1 - hy, STEPS[1], at[1])

        before = landing(everything)
        c0, c1, c2, c3 = self.clear

        def free(p: tuple[float, float]) -> bool:
            x, y = p
            if before:
                a, b, c, d = before[0] + x, before[1] + x, before[2] + y, before[3] + y
                if a < c0 - 1e-9 or b > c1 + 1e-9 or c < c2 - 1e-9 or d > c3 + 1e-9 or any(
                        _over((a, b, c, d), _ground(q)) for q in self.parts):
                    return False
            return all(abs(x - q.position[0]) >= hx + q.size[0] / 2 + GAP - 1e-9
                       or abs(y - q.position[1]) >= hy + q.size[1] / 2 + GAP - 1e-9 for q in self.parts) and not any(
                _over((x - hx, x + hx, y - hy, y + hy), kept) for kept in self.landings)
        wanted = across[0], along[0]
        spot = wanted
        if not free(wanted):
            near = sorted((abs(x - wanted[0]) + abs(y - wanted[1]), i, j)
                          for i, x in enumerate(across) for j, y in enumerate(along))
            spot = next(filter(free, ((across[i], along[j]) for _, i, j in near)), None)
        if spot is None:
            return False
        x, y = spot
        if before:
            self.landings.append((before[0] + x, before[1] + x, before[2] + y, before[3] + y))
        rest = iter(everything)
        for kind, meshes in kinds.items():
            stood = [moved(next(rest), (x, y, self.z)) for _ in meshes]
            self.solids += [Solid(m, kind) for m in stood]
            lo, hi = bounds(stood)
            self.parts.append(RoofPart(kind, _rounded((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, self.z),
                                       _rounded(*(b - a for a, b in zip(lo, hi)))))
        return True


def _over(a: Footprint, b: Footprint) -> bool:
    return a[0] < b[1] - 1e-9 and b[0] < a[1] - 1e-9 and a[2] < b[3] - 1e-9 and b[2] < a[3] - 1e-9


def _ground(part: RoofPart) -> Footprint:
    lo, hi = part.box
    return lo[0], hi[0], lo[1], hi[1]


def kinds_on(parts: Sequence[RoofPart]) -> tuple[str, ...]:
    """The kinds of part on a roof, each once, by name."""
    return tuple(sorted({p.kind for p in parts}))


def _spot(place: Stream) -> tuple[float, float]:
    return place.share(), place.share()


def tall_back(depth: float) -> float:
    """How far a tall part stands behind the front of a roof."""
    return max(BACK[0], BACK[1] * depth)


def _rounded(*xs: float) -> Vec3:
    return tuple(round(x, 4) for x in xs)


def _lift_and_tank(roof: Roof, built: Callable[[int | None], Meshes], sides: Sequence[int | None],
                   at: tuple[float, float],
                   tanks: Sequence[tuple[dict[str, Meshes], tuple[float, float]]]) -> None:
    """A lift, its door to the first of `sides` that leaves room for the tank too. A small roof may
    have that only one way round; a lift stands without a tank, not the other way."""
    for wanted in (tanks, ()) if tanks else ((),):
        for side in sides:
            lift = {"lift_bulkhead": built(side)}
            for order in ((((lift, at), *wanted), (*wanted, (lift, at)), ((lift, (at[0], 1.0)), *wanted)) if wanted
                          else (((lift, at),),)):
                if all([roof.put(*part) for part in order]):
                    return
                roof.solids.clear()
                roof.parts.clear()
                roof.landings.clear()


def plan_roof(roof: Roof, floors: int, small: dict[str, float], walls: dict[str, tuple[float, bool]],
              seeded: Streams, tanks: bool = True) -> None:
    """Fill `roof`, of a building of so many `floors`. `small` has the odds of each of SMALL, `walls` the
    side walls that may carry a chimney: the x of the plane its back is in, and whether this seed has one.
    Over WALK_UP floors there is a lift and, if `tanks`, a tank."""
    width, depth = roof.room()
    area = (roof.clear[1] - roof.clear[0]) * (roof.clear[3] - roof.clear[2])
    # a door the seed's way or, where that leaves no landing, to the street's side and then the longer way
    sides = (None, 0, 2, 1, 3) if depth >= width else (None, 0, 1, 3, 2)
    if floors > WALK_UP:
        if width > 2.4 and depth > 2.4:
            built, at = lift_bulkhead(seeded, (width, depth)), _spot(seeded("lift bulkhead place"))
            count = (1 + (area > 6 * AREA_EACH)) * tanks
            stands = [({"tank": tank(seeded, k)}, _spot(seeded("tank place", k))) for k in range(count)]
            _lift_and_tank(roof, built, sides, at, stands[:1])
            for more in stands[1:]:
                roof.put(*more)
    elif width > 1.7 and depth > 1.7:
        head, at = stair_bulkhead(seeded, (width, depth)), _spot(seeded("stair bulkhead place"))
        any(roof.put({"stair_bulkhead": head(side)}, at) for side in sides)
    for face, (plane, wanted) in walls.items():
        if wanted:
            stack = quarter(chimney(seeded, face), 0 if face == "left" else 2)
            half = (bounds(stack)[1][0] - bounds(stack)[0][0]) / 2
            roof.put({"chimney": stack}, _spot(seeded("chimney place", face)),
                     (plane + (half if face == "left" else -half),))
    for kind, make in SMALL.items():
        wanted = seeded(f"any {kind}").chance(small.get(kind, 0.0))
        if kind == "pipe" and len({p.kind for p in roof.parts}) < 2:
            wanted = True       # no roof is bare
        if not wanted:
            continue
        for k in range(min(MOST, 1 + int(area * seeded(f"many {kind}").draw((0.5, 1.3)) / AREA_EACH))):
            place = _spot(seeded(f"{kind} place", k))
            if kind == "unit":
                made, duct = make(seeded, k)
                if not (seeded("ducted", k).chance(0.65) and roof.put({"unit": made, "duct": duct}, place)):
                    roof.put({"unit": made}, _spot(seeded("unit place alone", k)))
            else:
                roof.put({kind: make(seeded, k)}, place)
