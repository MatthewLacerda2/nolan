"""The top of a deco tower: what rises from its highest roof. No bpy.

`ziggurat`  up to three blocks, each set in from the last, louvred between their piers
`fins`      one block whose piers shoot past its roof, a smaller one inside
`lantern`   a slender glazed shaft on a block, under a stepped cap with a mast
`pyramid`   a steep ribbed metal roof on a block
`tank`      drawn apart from the others, over 6 floors: a flat roof behind the parapet, with a water tank, the lift's machine room and cooling units
`parapet`   the same with what its floors and its room allow: low buildings, and roofs too small

A block is walled like the tower under it (`deco_wall.clad`), on a closer grid of its own.
Its glass and louvres are not openings: there is no floor behind them. Coarser, a louvre is its front, and so is
a rib on a spire, which goes after that.
"""
from dataclasses import dataclass

from core.streams import Streams

from .deco_wall import Cladding, Grid, Look, Row, Shape, Side, clad
from .detail import WHOLE, Fine
from .face import OUT_ONLY, Box, Quad, RoofPart, Solid, Tier
from .grid import Footprint
from .roof.place import WALK_UP, Roof, plan_roof
from .tower_top import MAST_FOOT, mast_boxes

WALK: float = 1.8                # from the roof's edge to the crown
ROOM_MIN: float = 4.2            # narrowest crown
BLOCK_MIN: float = 2.6           # and narrowest block on it
MAST_SHARE: float = 0.8          # widest foot of a mast, of the block it stands on
CROWN_FLOORS: int = 6            # lower buildings have a parapet
FLAT_WALK: float = 1.2           # from the roof's edge to what stands on a flat one
HEADROOM: tuple[float, float] = (0.5, 36.0)     # a crown rises by this share of the roof's height and so many metres at most
FULL = dict.fromkeys(("front", "back", "left", "right"), "full")


@dataclass(frozen=True)
class Crown:
    kind: str                   # what was built
    tiers: tuple[Tier, ...]
    rooftop: tuple[RoofPart, ...] = ()


def room(shape: Shape, g: Grid, walk: float = WALK) -> Footprint:
    """The rectangle of roof inside the `walk` and clear of cut corners, where they are cut
    deepest: across the way that leaves the wider crown."""
    pts = shape.points(g)
    x0, x1 = min(p[0] for p in pts) + walk, max(p[0] for p in pts) - walk
    y0, y1 = min(p[1] for p in pts) + walk, max(p[1] for p in pts) - walk
    if not shape.corners:
        return x0, x1, y0, y1
    dx, dy = shape.cut[0] * (g.xs[1] - g.xs[0]), shape.cut[1] * (g.ys[1] - g.ys[0])
    a, b = (x0 + dx, x1 - dx, y0, y1), (x0, x1, y0 + dy, y1 - dy)
    return max(a, b, key=_least)


def _least(fp: Footprint) -> float:
    return min(fp[1] - fp[0], fp[3] - fp[2])


def settle(kind: str, shape: Shape, g: Grid, floors: int) -> str:
    """The crown this roof has room for."""
    return kind if floors >= CROWN_FLOORS and _least(room(shape, g)) >= ROOM_MIN else "parapet"


def _middle(fp: Footprint, wide: float, deep: float) -> Footprint:
    cx, cy = (fp[0] + fp[1]) / 2, (fp[2] + fp[3]) / 2
    wide, deep = min(wide, fp[1] - fp[0]), min(deep, fp[3] - fp[2])
    return cx - wide / 2, cx + wide / 2, cy - deep / 2, cy + deep / 2


def _mast(fp: Footprint, z: float, height: float) -> list[Box]:
    """A mast in the middle of the block `fp`, slimmer where the block is narrow."""
    return mast_boxes((fp[0] + fp[1]) / 2, (fp[2] + fp[3]) / 2, z, height,
                      min(MAST_FOOT, MAST_SHARE * _least(fp)))


def _shrunk(fp: Footprint, by: float) -> Footprint:
    return fp[0] + by, fp[1] - by, fp[2] + by, fp[3] - by


class _Builder:
    def __init__(self, look: Look, fine: Fine) -> None:
        self.look, self.fine = look, fine
        self.tiers: list[Tier] = []
        self.boxes: list[Box] = []
        self.quads: list[Quad] = []

    def block(self, fp: Footprint, z: float, height: float, filling: str, finial: float,
              pitch: float = 2.2) -> float:
        """A block with piers all round and tall slots between them; returns its roof."""
        edge = 0.25

        def lines(a: float, b: float) -> tuple[float, ...]:
            n = max(1, round((b - a - 2 * edge) / pitch))
            return tuple(a + edge + (b - a - 2 * edge) * k / n for k in range(n + 1))

        g = Grid(lines(*fp[:2]), lines(*fp[2:]), 1, 0.6, 0.0, edge)
        cl = Cladding(g, FULL, self.look, self.fine)

        def slot(s: Side, u0: float, u1: float, z0: float, z1: float) -> None:
            cl.boxes.append(s.box(u0, u1, z0, z1, -0.36, -0.4, "glass", OUT_ONLY, "slot"))
            if filling == "louvre":
                count = max(2, round((z1 - z0) / 0.4))
                keep = OUT_ONLY if self.fine.under("trim", 0.16, 1.5) else ("out", "z-", "z+")
                for k in range(count):
                    c = z0 + (k + 0.5) * (z1 - z0) / count
                    cl.boxes.append(s.box(u0, u1, c - 0.07, c + 0.07, -0.2, -0.36, "trim",
                                          keep, "slot"))
                return
            mid = (u0 + u1) / 2
            cl.boxes.append(s.box(mid - 0.05, mid + 0.05, z0, z1, -0.28, -0.36, "frame",
                                  ("out", "u-", "u+"), "slot"))
            for k in range(1, max(1, round((z1 - z0) / 1.3))):
                c = z0 + k * (z1 - z0) / max(1, round((z1 - z0) / 1.3))
                cl.boxes.append(s.box(u0, u1, c - 0.04, c + 0.04, -0.285, -0.36, "frame",
                                      ("out", "z-", "z+"), "slot"))

        self.tiers.append(clad(cl, Shape(0, g.nx, 0, g.ny), z, z + height,
                               lambda s: [Row(z + 0.8, z + height - 0.3, slot)], "facade", None,
                               finial, self.look.pier))
        self.boxes += cl.boxes
        self.quads += cl.quads
        return z + height

    def cap(self, fp: Footprint, z: float, stages: int, height: float, mast: float) -> None:
        """Plain blocks, each smaller than the last, and a mast on the top one."""
        side, stage = 0.16 * _least(fp), fp
        for k in range(stages):
            x0, x1, y0, y1 = stage = _shrunk(fp, (k + 0.6) * side)
            self.boxes.append(Box("base", (x0, y0, z), (x1, y1, z + height), ("+x", "+y", "+z", "-x", "-y"),
                                  "cap"))
            z += height
        self.boxes += _mast(stage, z, mast)

    def spire(self, fp: Footprint, z: float, rise: float) -> None:
        """Four steep sheets of metal to a small flat top, with standing ribs, and a finial."""
        x0, x1, y0, y1 = fp
        tx, ty = 0.44 * (x1 - x0), 0.44 * (y1 - y0)
        low = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
        high = ((x0 + tx, y0 + ty), (x1 - tx, y0 + ty), (x1 - tx, y1 - ty), (x0 + tx, y1 - ty))
        top = z + rise
        for i in range(4):
            a, b, c, d = low[i], low[(i + 1) % 4], high[(i + 1) % 4], high[i]
            self.quads.append(Quad("trim", ((*a, z), (*b, z), (*c, top), (*d, top)), "spire"))
            length = abs(b[0] - a[0]) + abs(b[1] - a[1])
            along = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
            out = (along[1], -along[0])
            count = max(3, round(length / 1.6))
            for k in range(1, count) if not self.fine.under("trim", 0.1, 0.5) else ():
                t = k / count
                foot = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, z)
                peak = (d[0] + (c[0] - d[0]) * t, d[1] + (c[1] - d[1]) * t, top)
                half, tip = 0.05, 0.02
                p0, p1 = (tuple(foot[m] + e * half * along[m] for m in (0, 1)) for e in (-1, 1))
                q0, q1 = (tuple(peak[m] + e * tip * along[m] for m in (0, 1)) for e in (-1, 1))
                o = tuple(0.14 * v for v in out)

                def lifted(p: tuple[float, ...], h: float, up: bool) -> tuple[float, float, float]:
                    return p[0] + (o[0] if up else 0.0), p[1] + (o[1] if up else 0.0), h

                shown = ((p0, p1, True, True), (p0, p0, False, True), (p1, p1, True, False))
                for (l, m, lu, mu) in shown[:1 if self.fine.under("trim", 0.14, 1.5) else 3]:
                    n, r = (q0 if l is p0 else q1), (q0 if m is p0 else q1)
                    self.quads.append(Quad("trim", (lifted(l, z, lu), lifted(m, z, mu),
                                                    lifted(r, top, mu), lifted(n, top, lu)), "spire"))
        peak = (high[0][0] - 0.2, high[1][0] + 0.2, high[0][1] - 0.2, high[2][1] + 0.2)
        self.boxes.append(Box("base", (peak[0], peak[2], top - 0.35), (peak[1], peak[3], top + 0.5), None, "peak"))
        self.boxes += _mast(peak, top + 0.5, 0.3 * rise)


def plan_crown(kind: str, shape: Shape, g: Grid, z: float, storey: float, floors: int, look: Look,
               small: dict[str, float], tank_chance: float, seeded: Streams, fine: Fine = WHOLE
               ) -> tuple[list[Box], list[Quad], list[Solid], Crown]:
    """The crown `settle` allowed, on the roof of `shape` at height z, or a tank where the seed draws
    one and it fits. `small` has the odds of the small parts on a flat roof."""
    tank = floors > WALK_UP and seeded("tank crown").chance(tank_chance)
    if tank or kind == "parapet":
        clear, ys = room(shape, g, FLAT_WALK), [p[1] for p in shape.points(g)]
        roof = Roof(clear, min(ys) + 0.45, max(ys) - min(ys), z)      # the core's front, inside the piers
        if _least(clear) > 1.0:
            plan_roof(roof, floors, small, {}, seeded, tank)
        tank = any(p.kind == "tank" for p in roof.parts)
        if tank or kind == "parapet":
            solids = [solid for make in roof.drawings for solid in make(fine=fine)]
            return [], [], solids, Crown("tank" if tank else "parapet", (), tuple(roof.parts))
    b = _Builder(look, fine)
    fp = room(shape, g)
    small = _least(fp)
    top = z + HEADROOM[0] * z + HEADROOM[1]
    # a taller building wears a taller crown
    scale = min(1.7, max(0.85, (z / 70.0) ** 0.5)) * seeded("crown height").draw((0.9, 1.15))
    if kind == "ziggurat":
        inset = max(1.5, 0.15 * small)
        for k in range(3):
            if _least(fp) < BLOCK_MIN:
                break
            z = b.block(fp, z, scale * storey * (1.7, 1.35, 1.1)[k], "louvre", 0.7)
            fp = _shrunk(fp, inset)
    elif kind == "fins":
        z = b.block(fp, z, scale * 2.2 * storey, "glass", 3.4 * scale, max(1.9, small / 6))
        if _least(_shrunk(fp, 1.6)) >= BLOCK_MIN:
            b.block(_shrunk(fp, 1.6), z, 1.1 * scale * storey, "louvre", 1.6 * scale)
    elif kind == "lantern":
        if small >= 7.5:
            fp = _middle(fp, 1.6 * small, 1.6 * small)
            z = b.block(fp, z, 1.1 * storey, "louvre", 0.8)
        wide = min(max(3.4, 0.5 * small), 11.0)
        fp = _middle(fp, wide, wide)
        z = b.block(fp, z, min(1.9 * wide, 3.6 * storey) * scale, "glass", 1.3, 1.9)
        b.cap(_shrunk(fp, 0.5), z, 3, 0.2 * wide + 0.3, 1.1 * wide)
    elif kind == "pyramid":
        fp = _middle(fp, 1.35 * small, 1.35 * small)
        z = b.block(fp, z, 1.2 * storey, "glass", 1.0)
        fp = _shrunk(fp, 0.7)
        # its mast is 0.3 of it: over a broad low tower it is less steep, not taller than the tower can carry
        rise = _least(fp) * seeded("spire").draw((1.15, 1.6))
        b.spire(fp, z, min(rise, (top - z - 0.6) / 1.3))
    return b.boxes, b.quads, [], Crown(kind, tuple(b.tiers))
