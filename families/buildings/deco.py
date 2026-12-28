"""The deco tower: stone piers from the pavement to past the roof, setbacks, a crown. No bpy.

From the ground up: a stone base with shop windows and a portal, under a belt course; the
shaft, whose plan steps in at several heights by whole bays; one of several crowns. The
walls are drawn by deco_wall.py, so a tier here is a shape on the bay grid and its rows of
windows.

Every floor plan is symmetrical about the middle of the front, where the entrance is: the
front has an odd number of bays, and a step takes as many from its left as from its right.

What is decided here is decided once; what is drawn from it, `walls` in `plan_deco` and the crown, comes again coarser (detail.py).
"""
import math
from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING

from core.streams import Streams, streams

from .deco_crown import plan_crown, settle
from .deco_entrance import portal
from .deco_wall import Cladding, Grid, Look, Row, Shape, Side, clad, core, outline, sides
from .detail import WHOLE, Fine, Sketch
from .face import FACES, Box, Opening, OUT_ONLY, Quad, Tier, Vec3
from .glazing import glaze, plainer
from .lobby import PAIR_MIN
from .outline import ring
from .roof.place import kinds_on
from .spec import BuildingSpec
from .styles import Style
from .tower import Tower
from .variants import only
from .windows import FRAME, PANE_IN, framed, window_dressing

if TYPE_CHECKING:
    from .plan import Variants

# windows in a bay: (their name, width of a main pier, of a slim one, edge past the last line)
RHYTHMS: dict[str, tuple[int, float, float, float]] = {
    "single": (1, 0.9, 0.0, 0.3), "pair": (2, 1.0, 0.34, 0.35), "triple": (3, 1.15, 0.3, 0.4)}
PORTAL_MIN: float = 2.1          # narrowest clear way between the piers of the entrance
SLIT: float = 0.75               # narrowest window
UPPER_MIN: float = 5.5           # narrowest tier left by a setback
UPPER_SHARE: float = 0.4         # of the lot's width: a tower may cover a quarter of its lot
SLENDER: float = 8.0             # tallest a tier rises, in times its width
STEP_STOREYS: int = 2            # fewest between two setbacks
WIDE_BAY: float = 3.6
CUT_MAX: float = 5.2             # widest bay a corner is stepped by
BELT: float = 0.6                # height of the course over the base
SHOP_SILL: float = 0.55
SHOP_HEAD: float = 0.95
SPANDREL_HEAD: float = 0.65      # least wall over the base's top windows: the belt covers it
TALL_BASE: int = 14              # storeys from which the base may be three high
PLINTH: float = 0.7
PLINTH_OUT: float = 0.09
BLINDS: tuple[float, ...] = (0.25, 0.35, 0.5, 0.65, 1.0)


# ---------- the grid and the massing ----------------------------------------

def _bays(size: float, module: float, odd: bool) -> int:
    """The number of bays nearest to `module` wide in proportion."""
    counts = range(1, 100, 2 if odd else 1)
    return min(counts, key=lambda n: abs(math.log(size / n / module)))


def _grid(spec: BuildingSpec, v: "Variants") -> tuple[Grid, "Variants"]:
    """The bay grid, and the variants with the rhythm used: a front with no room for three
    bays of the one the seed asked for gets the next narrower, and a very narrow front is one
    bay, of as many windows as suit it."""
    small = min(1.0, 0.45 + spec.width / 18.0)      # a slim building has slimmer piers

    def sizes(name: str) -> tuple[int, float, float, float]:
        windows, pier, slim, edge = RHYTHMS[name]
        return windows, small * pier, slim, small * edge

    def lines(size: float, count: int) -> tuple[float, ...]:
        return tuple(size * (k / count - 0.5) for k in range(count + 1))

    names = list(RHYTHMS)
    xs: tuple[float, ...] = ()
    for name in names[names.index(v.rhythm)::-1]:
        windows, pier, slim, edge = sizes(name)
        module = pier + (windows - 1) * slim + windows * v.window_width
        w = spec.width - 2 * edge
        nx = _bays(w, module, True)
        middle = max(w / 3, pier + PORTAL_MIN)       # three bays: the entrance needs its width
        if nx == 3 and (w - middle) / 2 - pier - (windows - 1) * slim >= windows * SLIT:
            xs = -w / 2, -middle / 2, middle / 2, w / 2
        elif nx > 3:
            xs = lines(w, nx)
        if xs:
            break
    else:
        def misfit(name: str) -> float:
            windows, pier, slim, edge = sizes(name)
            clear = spec.width - 2 * edge - pier - (windows - 1) * slim
            return abs(math.log(clear / windows / v.window_width))

        name = min(names, key=misfit)
        windows, pier, slim, edge = sizes(name)
        module = pier + (windows - 1) * slim + windows * v.window_width
        xs = lines(spec.width - 2 * edge, 1)
    d = spec.depth - 2 * edge
    return (Grid(xs, lines(d, _bays(d, module, False)), windows, pier, slim, edge),
            replace(v, rhythm=name))


def _narrower(size: float, bays: int, bay: float, taken: int, want: float, sides_in: int,
              height: float) -> int:
    """Bays to take from each stepped side of a tier: near `want` metres, more than `taken`
    already are, or `taken` where that leaves a tier too narrow, for the lot or for the
    `height` it still has to rise."""
    least = max(UPPER_MIN, UPPER_SHARE * size, height / SLENDER)
    for k in range(max(taken + 1, round(want / bay)), taken, -1):
        if bays - sides_in * k >= 1 and size - sides_in * k * bay >= least:
            return k
    return taken


def _massing(spec: BuildingSpec, st: Style, v: "Variants", g: Grid, base: int,
             free: tuple[int, ...]) -> tuple[list[tuple[int, Shape]], "Variants"]:
    """The shape of the tower from each storey it changes at, and the variants with what
    the lot had no room for put back to plain."""
    n, w, d = spec.floors, spec.width, spec.depth
    bx, by = g.xs[1] - g.xs[0], g.ys[1] - g.ys[0]
    lot = Shape(0, g.nx, 0, g.ny)
    if v.massing == "shoulders" and len(free) < 2:
        v = replace(v, massing="setbacks")
    rear = 1 if v.rear_flat and v.massing != "shoulders" else 2
    levels = st.setbacks[:v.setback_count]
    if v.massing == "shaft":     # a low block and a tall tower on it
        levels = ((0.27, 0.2 * min(w, d)), (0.8, 0.2 * min(w, d) + 2.5))[:max(1, v.setback_count - 1)]
    steps = [(0, lot)]
    kx = ky = 0
    for frac, inset in levels:
        at = max(round((frac + v.setback_shift) * n), base + STEP_STOREYS)
        if at > n - STEP_STOREYS or (len(steps) > 1 and at < steps[-1][0] + STEP_STOREYS):
            continue
        rise = (n - at) * v.storey_height
        nx, ny = (_narrower(w, g.nx, bx, kx, inset, 2, rise),
                  _narrower(d, g.ny, by, ky, inset, rear, rise))
        if v.massing == "shoulders":     # both ways or not at all
            nx, ny = (nx, ny) if nx > kx and ny > ky and max(bx, by) <= CUT_MAX else (kx, ky)
        elif v.massing == "setbacks" and max(bx, by) > WIDE_BAY and nx > kx and ny > ky:
            # wide bays leave room for few steps: the ends and the long sides take turns
            nx, ny = (nx, ky) if (w - 2 * kx * bx > d - rear * ky * by) else (kx, ny)
        if (nx, ny) == (kx, ky):
            continue
        kx, ky = nx, ny
        if v.massing == "shoulders":
            steps.append((at, Shape(0, g.nx, 0, g.ny, (kx, ky), free)))
        else:
            steps.append((at, Shape(kx, g.nx - kx, ky, g.ny - (ky if rear == 2 else 0))))
    if len(steps) == 1:
        v = replace(v, massing="slab")
    elif v.massing == "shaft" and steps[1][0] != max(round((levels[0][0] + v.setback_shift) * n), base + STEP_STOREYS):
        # no room for its low block: a tower with one setback, counted from the highest of the style's
        v = replace(v, massing="setbacks", setback_shift=round(v.setback_shift + levels[1][0] - st.setbacks[-1][0], 3))
    v = replace(v, setback_count=len(steps) - 1, rear_flat=rear == 1 and ky > 0)

    # stepped corners, from the base to the roof
    top = steps[-1][1]
    fits = (v.massing != "shoulders" and free and n > base and max(bx, by) <= CUT_MAX
            and all(count >= 3 and size >= UPPER_MIN for count, size in (
                (top.i1 - top.i0, (top.i1 - top.i0 - 2) * bx), (top.j1 - top.j0, (top.j1 - top.j0 - 2) * by))))
    if v.corner == "stepped" and fits:
        steps = [(s, replace(shape, cut=(1, 1), corners=free) if s else shape) for s, shape in steps]
        steps.insert(1, (base, replace(lot, cut=(1, 1), corners=free)))
    elif v.corner == "stepped" and v.massing != "shoulders":
        v = replace(v, corner="square")
    if v.massing == "shoulders":
        v = replace(v, corner="stepped")
    return steps, v


# ---------- windows ---------------------------------------------------------

class _Windows:
    """Draws the windows of the storeys and keeps their openings. Windows of one size, face
    and blind are the same boxes moved along, so each kind is worked out once."""

    def __init__(self, seeded: Streams, st: Style, v: "Variants", cl: Cladding) -> None:
        self.pattern, self.panes, self.cl = v.window, v.shopfront_panes, cl
        self.seeded = seeded
        self.blinds = seeded("blind share").draw(st.blind_share)
        self.openings: list[Opening] = []
        self.shop_panes: list[int] = []         # of each shop window
        self.known: dict[tuple, tuple[Vec3, list[Box]]] = {}

    def window(self, storey: int, s: Side, u0: float, u1: float, z0: float, z1: float) -> None:
        full = s.level == "full"
        place = s.face, storey, round(50 * (u0 + u1))       # its middle, cm: a count would move with a setback
        blind = (self.seeded("blind length", *place).pick(BLINDS)
                 if self.seeded("blind", *place).chance(self.blinds) and full else 0.0)
        o = Opening("window", s.face, u0, u1, z0, z1, 0.5 if full else 0.25, (u0 + u1) / 2,
                    "none" if full else "plain", blind=blind)
        self.openings.append(o)
        at = (s.plane, u0, z0) if s.face in ("left", "right") else (u0, s.plane, z0)
        key = (s.face, full, round(u1 - u0, 6), round(z1 - z0, 6), blind)
        if key not in self.known:
            if full:
                boxes = glaze(*s.corners, o, self.pattern, self.cl.fine)
            else:
                boxes = plainer(*s.corners, o, framed(*s.corners, s.face, u0, u1, z0, z1, 0.6 * o.recess), self.cl.fine, FRAME - PANE_IN)
                boxes += window_dressing(*s.corners, o, self.cl.fine)
            self.known[key] = at, [replace(b, tag="window") for b in boxes]
        origin, boxes = self.known[key]
        dx, dy, dz = (p - q for p, q in zip(at, origin))
        self.cl.boxes += [Box(b.role, (b.lo[0] + dx, b.lo[1] + dy, b.lo[2] + dz),
                              (b.hi[0] + dx, b.hi[1] + dy, b.hi[2] + dz), b.faces, "window")
                          for b in boxes]

    def shop(self, s: Side, u0: float, u1: float, z0: float, z1: float) -> None:
        o = Opening("shopfront", s.face, u0, u1, z0, z1, 0.5, (u0 + u1) / 2)
        self.openings.append(o)
        n = max(self.panes, round((u1 - u0) / 1.6))
        self.shop_panes.append(n)
        boxes = framed(*s.corners, s.face, u0, u1, z0, z1, 0.6 * o.recess, tuple(k / n for k in range(1, n)), (0.76,))
        self.cl.boxes += [replace(b, tag="window") for b in plainer(*s.corners, o, boxes, self.cl.fine, FRAME - PANE_IN)]


# ---------- what was built ---------------------------------------------------

def _corner_size(spec: BuildingSpec, g: Grid, shape: Shape) -> float:
    """What the cut corners of a shape take of the lot's narrower side."""
    if not shape.corners:
        return 0.0
    k = 0 if spec.width <= spec.depth else 1
    lines, first = (g.xs, g.ys)[k], (shape.i0, shape.j0)[k]
    return (lines[first + shape.cut[k]] - lines[first]) / min(spec.width, spec.depth)


# ---------- the tower -------------------------------------------------------

def plan_deco(spec: BuildingSpec, st: Style, v: "Variants", levels: dict[str, str]) -> Tower:
    n = spec.floors
    seeded = streams("buildings", spec.archetype, spec.seed)
    heights = [v.ground_height] + [v.storey_height] * (n - 1)
    floors = [0.0]
    for h in heights:
        floors.append(floors[-1] + h)

    g, v = _grid(spec, v)
    order = ("front", "right", "back", "left")
    full = [levels[f] == "full" for f in order]
    free = tuple(i for i in range(4) if full[i] and full[i - 1])
    tall = seeded("tall base").chance(0.5)
    base = min(st.base_storeys + (tall and n >= TALL_BASE), max(1, n - 1))
    steps, v = _massing(spec, st, v, g, base, free)
    top_shape = steps[-1][1]
    v = replace(v, crown=settle(v.crown, top_shape, g, n))
    look = Look(v.pier, v.spandrel)
    lot = steps[0][1]
    finial = seeded("finial").draw((0.7, 1.5))
    raised = 1.25 * finial * seeded("raised middle").pick((0.0, 0.75, 1.15))     # of the middle bay's parapet, at the roof

    # the entrance takes the middle bay, or three where one is too narrow for a portal
    skip = None
    if levels["front"] == "full":
        mid, wide = g.nx // 2, 1 if g.nx >= 5 and g.xs[1] - g.xs[0] < 3.8 else 0
        skip = g.xs[mid - wide], g.xs[mid + 1 + wide]

    def shape_at(storey: int) -> Shape:
        return [shape for s, shape in steps if s <= storey][-1]
    starts = sorted({0, *([base] if base < n else []), *(s for s, _ in steps)})

    def walls(fine: Fine = WHOLE) -> tuple[list[Box], list[Quad], list[Tier], _Windows, Opening | None, str]:
        """Everything under the roof: what is drawn, its tiers, its windows, its door and the kind of its portal."""
        cl = Cladding(g, levels, look, fine)
        windows = _Windows(seeded, st, v, cl)

        def rows(first: int, end: int, s: Side) -> list[Row]:
            out = []
            for k in range(first, end):
                z, h = floors[k], heights[k]
                if k == 0 and s.level == "full":
                    out.append(Row(SHOP_SILL, h - SHOP_HEAD, windows.shop, whole=True))
                    continue
                head = max(v.head, SPANDREL_HEAD) if k == base - 1 else v.head
                out.append(Row(z + v.sill, z + h - head, partial(windows.window, k)))
            return out

        tiers, door, built = [], None, v.portal
        for s, e in zip(starts, [*starts[1:], n]):
            above = shape_at(e) if e < n else None
            tiers.append(clad(cl, shape_at(s), floors[s], floors[e], lambda side: rows(s, e, side),
                              "base" if s == 0 else "facade", above, finial * (1.25 if e == n else 1.0),
                              v.pier if s else "flat", skip if s == 0 else None, raised if e == n else 0.0))
        _plinth(cl, lot, g, levels, skip)
        if skip:
            front = sides(lot, g, levels, fine)[0]
            boxes, quads, door, built = portal(front, core(lot, g, levels), skip[0] + g.pier / 2, skip[1] - g.pier / 2,
                                               floors[base] - (BELT if base < n else 0.0), v.portal, seeded("canopy"))
            if base < n:        # behind the belt
                cl.boxes.append(front.box(skip[0] + g.pier / 2, skip[1] - g.pier / 2, floors[base] - BELT,
                                          floors[base], 0.05, front.relief.core, "base", OUT_ONLY, "portal"))
            cl.boxes += boxes
            cl.quads += quads
        if base < n:
            zb = floors[base]
            inner = min(s.relief.core for s in sides(lot, g, levels))
            for out, z0, z1 in ((0.32, zb - BELT, zb - 0.24), (0.42, zb - 0.24, zb)):
                cl.quads += ring(outline(lot, g, levels), lambda w: ((inner, z0), (out, z0), (out, z1), (inner, z1))
                                 if w.full else None, "base", "belt")
        return cl.boxes, cl.quads, tiers, windows, door, built

    sketch = Sketch()
    _, _, tiers, windows, door, built = sketch.draw(walls)
    v = replace(v, portal=built)
    bay_rows = []
    for k, s in enumerate(starts):
        shape = shape_at(s)
        for face in FACES:
            lines = g.xs[shape.i0:shape.i1 + 1] if face in ("front", "back") else g.ys[shape.j0:shape.j1 + 1]
            bay_rows.append((k, face, tuple((round(a, 4), round(b, 4)) for a, b in zip(lines, lines[1:]))))

    *_, crown = sketch.draw(plan_crown, v.crown, top_shape, g, floors[n], v.storey_height, n, look, dict(st.rooftop),
                            st.tank_chance, seeded)
    roofs = {t.hi[2] for t in (*tiers, *crown.tiers)}
    boxes, quads = sketch.boxes, sketch.quads
    mast = [b for b in boxes if b.tag == "mast"]
    some = any(full)
    relief = any(p.tag == "relief" for p in (*boxes, *quads))
    panes = [o for o in windows.openings if o.kind == "window"]
    middle = any(s.level == "full" and len(s.lines) > 2 and len(s.lines) % 2 == 0
                 for s in sides(top_shape, g, levels))        # a bay between others, to raise
    # a crown has the piers of a full face whatever stands under it; a corner has no prow
    dressed = some and n > base or crown.tiers
    if v.pier == "prow":
        dressed = any(q.tag == "pier" for q in quads)
    front = v.pier if dressed else "flat" if some or crown.tiers else "none"
    v = only(
        v, massing=v.massing, setback_count=v.setback_count, rear_flat=v.rear_flat,
        setback_shift=v.setback_shift if v.setback_count else 0.0,
        corner=v.corner, corner_size=round(_corner_size(spec, g, top_shape), 3),
        crown=crown.kind, mast=round((mast[-1].hi[2] - mast[0].lo[2]) / floors[n], 3) if mast else 0.0,
        rooftop=kinds_on(crown.rooftop),
        raised_parapet=raised > 0.0 and middle,
        storey_height=v.storey_height if n > 1 else 0.0, ground_height=v.ground_height,
        bay_width=round(min(b - a for line in (g.xs, g.ys) for a, b in zip(line, line[1:])), 3),
        rhythm=v.rhythm if panes else "none",
        window=v.window if any(levels[o.face] == "full" for o in panes) else "none",
        window_width=round(min((o.u1 - o.u0 for o in panes), default=0.0), 3),
        sill=v.sill if panes else 0.0,
        head=(v.head if n > base else max(v.head, SPANDREL_HEAD)) if panes else 0.0,
        ground_shops=bool(windows.shop_panes), shopfront_panes=min(windows.shop_panes, default=0),
        pier=front,
        spandrel=v.spandrel if relief else "plain" if some else "none",
        portal=v.portal if door else "none", lobby_doors="swing" if door else "none",
        door="none" if not door else "double" if door.u1 - door.u0 >= PAIR_MIN else "single")
    return Tower((*tiers, *crown.tiers), tuple(boxes), tuple(quads),
                 (*([door] if door else []), *windows.openings), v, tuple(zip(floors, heights)),
                 tuple(roofs), tuple(bay_rows), {}, (), tuple(sketch.solids), crown.rooftop,
                 tuple(sketch.drawings))


def _plinth(cl: Cladding, lot: Shape, g: Grid, levels: dict[str, str],
            skip: tuple[float, float] | None) -> None:
    """A block of stone at the foot of every main pier of the full faces."""
    walls, pts = sides(lot, g, levels), lot.points(g)
    for i, s in enumerate(walls):
        if "full" in (s.level, walls[i - 1].level):
            cl.corner(walls[i - 1], s, pts[i], 0.0, PLINTH, "base", None, "flat", PLINTH_OUT, "plinth")
        if s.level != "full":
            continue
        for u in s.lines[1:-1]:
            if not (skip and s.face == "front" and skip[0] + 1e-6 < u < skip[1] - 1e-6):
                half = g.pier / 2 + PLINTH_OUT
                cl.boxes.append(s.box(u - half, u + half, 0.0, PLINTH, s.relief.pier + PLINTH_OUT, s.relief.core,
                                      "base", ("out", "u-", "u+", "z+"), "plinth"))
