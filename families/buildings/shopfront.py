"""Shops on the ground floor of a row building. No bpy.

A shop takes one to three bays between piers. Its front is a line in plan, from one side of the
hole to the other: straight, or running back to a recessed door between glass returns. Along it
stand a stall riser, glass between posts and a door; over it a transom, a sign board and perhaps
an awning. A closed shop is a roll-down shutter. Glass is opaque and nothing is behind it: the
recess has a floor and a ceiling, the hole's own or a panel under the transom.

Sizes: stall risers 18 to 30 in, an awning's frame at least 8 ft over the pavement and its
skirt at most 12 in (New York's landmark and building rules); a sign board about 2 ft and a
recess about 3 ft deep (estimates).

Coarser, a sign's rim lies flat in the same colour. Posts and bars keep their sides, as the glass ends beside them with the bare hole behind. A panel, a flute or a
lamp's arm goes, and a lamp is its shade.
"""
import math
from dataclasses import dataclass, replace

from core.streams import Streams

from .art import Art
from .detail import WHOLE, Fine
from .doors import door_unit
from .face import NO_BACK, OUT_ONLY, STEP_FACES, Bay, Opening, Quad
from .outline import Wall
from .styles import Style

PIER: float = 0.35               # on a bay boundary, half of it on either side
REVEAL: float = 0.06             # wall between a pier and the hole
STEP: float = 0.05               # the hole's floor over the pavement
GLASS_AT: float = 0.14           # the front's plane behind the wall
RECESS: float = 1.0              # of the door, behind that plane
HOLE: tuple[float, float] = (0.35, 1.35)       # depth of a flat front's hole, of a recessed one's
SIGN_ZONE: float = 0.78          # wall over the hole, for the sign
WIDEST: float = 7.6
DOOR: float = 0.95               # width of the hole of a shop door
MOUTH: float = 1.35              # of a straight recess
SPLAY: float = 0.42              # how much wider the mouth of a splayed one is, each side
POST: float = 0.06
PANE: float = 1.9                # widest pane
TRANSOM: float = 0.62
AWNING_LOW: float = 2.45         # an awning's frame, over the pavement
SKIRT: float = 0.24
AWNINGS: dict[str, float] = {"open": 1.2, "closed": 1.0, "shallow": 0.6}      # how far out
SLAT: float = 0.09               # of a shutter
WALL_CLEAR: float = 0.06         # an awning's and a sign's end from the bay's

# narrowest hole for each layout; a narrower one gets the first layout after it that fits, and one
# too narrow for the last, a door beside a pane, is no shop
LAYOUTS: dict[str, float] = {"splayed": 3.6, "centre": 2.9, "side": 2.2, "flush": 1.5}
NARROWEST: float = min(LAYOUTS.values())


@dataclass(frozen=True)
class Shop:
    """One shop, for the sidecar. `layout` is `shutter` when it is closed."""
    u0: float                    # the hole
    u1: float
    head: float                  # its top
    layout: str                  # splayed | centre | side | flush | shutter
    door_u0: float               # the door, 0 and 0 behind a shutter
    door_u1: float
    door_depth: float            # how far behind the wall the door stands
    riser: str                   # panelled | stone | low | none
    transom: str                 # lights | grid | none
    sign: str                    # board | box | lamps | none
    awning: str                  # open | closed | shallow | none


def _hole(u0: float, u1: float, ends: tuple[float, float]) -> tuple[float, float]:
    """The hole of a shop in the bays u0..u1, between `ends`, with as much wall on either side."""
    side = max(PIER / 2 + REVEAL, ends[0] - u0, u1 - ends[1])
    return u0 + side, u1 - side


def shop_runs(bays: list[Bay], ends: tuple[float, float]) -> tuple[list[list[Bay]], list[Bay]]:
    """The neighbouring bays on each side of the entrance that have room for a shop with a door of
    its own, and the bays that have none."""
    at = next((i for i, b in enumerate(bays) if b.entrance), len(bays))
    fits, rest = [], []
    for side in (bays[:at], bays[at + 1:]):
        if side:
            a, b = _hole(side[0].u0, side[-1].u1, ends)
            if b - a >= NARROWEST:
                fits.append(side)
            else:
                rest += side
    return fits, rest


def group(bays: list[Bay], runs: list[list[Bay]], ends: tuple[float, float], seeded: Streams
          ) -> dict[int, tuple[float, float]]:
    """The bays of one shop each: one to three neighbours of a run, or what is left of it where the
    rest has no room for another. Each under its place, its first bay's number along the front, which
    another shop beside it does not change."""
    out: dict[int, tuple[float, float]] = {}
    for left in runs:
        while left:
            place = bays.index(left[0])
            whole = 1
            while whole < min(3, len(left)) and left[whole].u1 - left[0].u0 <= WIDEST:
                whole += 1
            n = seeded("shop bays", place).pick(range(1, whole + 1))
            # a narrow bay has no room for a shop of its own
            while n < whole and left[n - 1].u1 - left[0].u0 < LAYOUTS["side"] + PIER:
                n += 1
            if left[n:]:
                a, b = _hole(left[n].u0, left[-1].u1, ends)
                n = n if b - a >= NARROWEST else len(left)
            out[place] = left[0].u0, left[n - 1].u1
            left = left[n:]
    return out


def _pick(hole: tuple[float, float], h: float, st: Style, seeded: Streams, place: int, under: bool
          ) -> Shop:
    """What the seed asks for, less what this hole has no room for."""
    u0, u1 = hole
    head = h - SIGN_ZONE
    width = u1 - u0
    layout = seeded("shop layout", place).pick(st.shop_layouts)
    riser = seeded("stall riser", place).pick(("panelled", "panelled", "stone", "stone", "low"))
    transom = seeded("shop transom", place).pick(("lights", "lights", "grid", "none"))
    sign = seeded("sign", place).pick(("board", "board", "box", "lamps"))
    awning = seeded("awning", place).pick(st.awnings)
    shut = seeded("shutter", place).chance(st.shutter_chance)
    names = list(LAYOUTS)
    layout = next(n for n in names[names.index(layout):] if width >= LAYOUTS[n])
    if head - TRANSOM < 2.35:
        transom = "none"
    if sign == "lamps" and under:
        sign = "board"
    if under or head - AWNING_LOW < 0.12:      # an escape's ladder comes down where it would be
        awning = "none"
    if shut:
        layout, riser, transom = "shutter", "none", "none"
        awning = "none" if awning == "open" else awning
    return Shop(u0, u1, head, layout, 0.0, 0.0, 0.0, riser, transom, sign, awning)


def _line_of(shop: Shop, flip: bool) -> tuple[list[tuple[float, float]], int]:
    """The front in plan as (u, off) points from left to right, and which piece has the door."""
    a, b, g, back = shop.u0, shop.u1, -GLASS_AT, -GLASS_AT - RECESS
    mid = (a + b) / 2
    if shop.layout in ("centre", "splayed"):
        half = MOUTH / 2
        mouth = half + (SPLAY if shop.layout == "splayed" else 0.0)
        return [(a, g), (mid - mouth, g), (mid - half, back), (mid + half, back), (mid + mouth, g), (b, g)], 2
    if shop.layout == "side":
        if flip:
            return [(a, back), (a + MOUTH, back), (a + MOUTH, g), (b, g)], 0
        return [(a, g), (b - MOUTH, g), (b - MOUTH, back), (b, back)], 2
    if flip:
        return [(a, g), (a + DOOR, g), (b, g)], 0
    return [(a, g), (b - DOOR, g), (b, g)], 1


class _Front:
    """Draws one shop's joinery along its line in plan."""

    def __init__(self, art: Art, shop: Shop, height: float, style: str, flip: bool) -> None:
        self.art, self.shop, self.height, self.style = art, shop, height, style
        self.points, self.door = _line_of(shop, flip)
        at = [art.wall.at(u, off) for u, off in self.points]
        self.walls = [Wall(p, q, True, 1.0) for p, q in zip(at, at[1:])]

    def ends(self, i: int, off: float) -> tuple[float, float]:
        """Where a strip `off` out from piece `i` starts and stops, to meet the next pieces' strips.
        It ends square at the door."""
        def slack(j: int, k: int) -> float:      # between pieces j and k = j + 1
            if j < 0 or k >= len(self.walls) or self.door in (j, k):
                return 0.0
            a, b = self.walls[j].along, self.walls[k].along
            return off * math.tan(math.atan2(a[0] * b[1] - a[1] * b[0], a[0] * b[0] + a[1] * b[1]) / 2)
        return -slack(i - 1, i), self.walls[i].length + slack(i, i + 1)

    def strip(self, i: int, z0: float, z1: float, out: float, role: str, keep: tuple[str, ...]) -> None:
        """Mitred: its front reaches as far as `ends` says, its back as far as the piece."""
        (a, b), length = self.ends(i, out), self.walls[i].length
        art = self.art.on(self.walls[i])
        art.quad(role, (a, out, z0), (b, out, z0), (b, out, z1), (a, out, z1))
        if "z+" in keep:
            art.quad(role, (a, out, z1), (b, out, z1), (length, 0.0, z1), (0.0, 0.0, z1))
        if "z-" in keep:
            art.quad(role, (0.0, 0.0, z0), (length, 0.0, z0), (b, out, z0), (a, out, z0))

    def build(self) -> Shop:
        shop, art = self.shop, self.art
        head = shop.head
        light = head - TRANSOM if shop.transom != "none" else head       # top of the display glass
        foot = STEP + (self.height if shop.riser in ("panelled", "stone") else 0.14)
        door = (0.0, 0.0, 0.0)
        for i, wall in enumerate(self.walls):
            if i == self.door:
                door = self._doorway(i, light)
            else:
                self._display(i, wall, foot, light)
        if shop.transom != "none":
            self._transom(light)
        return replace(shop, door_u0=door[0], door_u1=door[1], door_depth=door[2])

    def _display(self, i: int, wall: Wall, foot: float, light: float) -> None:
        """Riser, sill, posts and glass of one piece."""
        art, length = self.art.on(wall), wall.length
        stone = self.shop.riser != "panelled"
        self.strip(i, STEP, foot, 0.05, "trim" if stone else "frame", OUT_ONLY)
        panels = max(1, round(length / 0.8))
        if not stone and length > 0.35 and not self.art.fine.under("frame", 0.02, 2.0):
            w = length / panels
            for k in range(panels):
                art.block(k * w + 0.09, (k + 1) * w - 0.09, STEP + 0.1, foot - 0.07, 0.07, 0.05, "frame")
        self.strip(i, foot, foot + 0.05, 0.09, "frame", ("out", "z+", "z-"))
        self.strip(i, light - 0.07, light, 0.055, "frame", ("out", "z-"))
        count = max(1, math.ceil(length / PANE - 1e-9))
        lines = [min(max(length * k / count, POST / 2), length - POST / 2) for k in range(count + 1)]
        for u in lines:
            art.block(u - POST / 2, u + POST / 2, foot + 0.05, light - 0.07, 0.05, -0.01, "frame", ("out", "u-", "u+"), whole=True)
        for a, b in zip(lines, lines[1:]):
            art.block(a + POST / 2, b - POST / 2, foot + 0.05, light - 0.07, 0.0, -0.01, "glass", OUT_ONLY)

    def _doorway(self, i: int, light: float) -> tuple[float, float, float]:
        """The door's piece: the door in the middle of it, a light either side where it is wider."""
        wall, art = self.walls[i], self.art.on(self.walls[i])
        side = (wall.length - DOOR) / 2
        transom = "light" if light - STEP > 2.6 else "none"
        door_unit(art, side, side + DOOR, STEP, light, -0.05, "single", self.style, transom)
        if side > 0.12:
            for a, b in ((0.0, side), (side + DOOR, wall.length)):
                art.block(a, b, STEP, STEP + 0.5, 0.04, 0.0, "frame", ("out", "z+"), whole=True)
                # not as deep as the display's, which runs into it
                art.block(a, b, light - 0.06, light, 0.04, 0.0, "frame", ("out", "z-"), whole=True)
                art.block(a, b, STEP + 0.5, light - 0.06, 0.0, -0.01, "glass", OUT_ONLY)
        elif side > 1e-3:
            for a, b in ((0.0, side), (side + DOOR, wall.length)):
                art.block(a, b, STEP, light, 0.04, 0.0, "frame", OUT_ONLY)
        u, off = self.points[i]
        return u + side, u + side + DOOR, -off

    def _transom(self, light: float) -> None:
        """Lights over the front, straight across the mouth of a recess, whose ceiling is a panel
        at their foot."""
        shop, a, b, head = self.shop, self.shop.u0, self.shop.u1, self.shop.head
        art = self.art.on(facade_at(self.art.wall, GLASS_AT))
        art.block(a, b, light, light + 0.08, 0.1, 0.0, "frame", ("out", "z-", "z+"), whole=True)
        art.block(a, b, head - 0.05, head, 0.06, 0.0, "frame", ("out", "z-"), whole=True)
        z0, z1 = light + 0.08, head - 0.05
        n = max(2, round((b - a) / (0.24 if shop.transom == "grid" else 0.75)))
        width = 0.024 if shop.transom == "grid" else 0.045
        for k in range(n + 1):
            u = min(max(a + (b - a) * k / n, a + width / 2), b - width / 2)
            art.block(u - width / 2, u + width / 2, z0, z1, 0.05, -0.01, "frame", ("out", "u-", "u+"), whole=True)
        if shop.transom == "grid":
            z = (z0 + z1) / 2
            art.block(a, b, z - 0.012, z + 0.012, 0.045, -0.01, "frame", ("out", "z-", "z+"), whole=True)
        art.block(a, b, z0, z1, 0.0, -0.01, "glass", OUT_ONLY)
        inner = [p for p in self.points if p[1] < -GLASS_AT - 0.1]
        if inner:
            outer = [p for p in self.points if abs(p[1] + GLASS_AT) < 1e-6]
            left, right = inner[0][0], inner[-1][0]
            m0 = max((u for u, _ in outer if u <= left + 1e-6), default=left)
            m1 = min((u for u, _ in outer if u >= right - 1e-6), default=right)
            back = inner[0][1]
            self.art.quad("frame", (left, back, light), (right, back, light), (m1, -GLASS_AT, light),
                          (m0, -GLASS_AT, light))


def facade_at(wall: Wall, depth: float) -> Wall:
    """The same wall, `depth` further in."""
    return Wall(wall.at(0.0, -depth), wall.at(1.0, -depth), True, 1.0)


def _shutter(art: Art, shop: Shop) -> None:
    """A curtain of steel slats between two guides, under the box it rolls into."""
    a, b, top = shop.u0, shop.u1, shop.head - 0.34
    art.block(a, b, top, shop.head, 0.05, -0.2, "shutter", ("out", "z-", "z+"))
    for p, q in ((a, a + 0.07), (b - 0.07, b)):
        art.block(p, q, STEP, top, -0.05, -0.2, "shutter", ("out", "u-", "u+"))
    count = round((top - STEP - 0.12) / SLAT)
    pitch = (top - STEP - 0.12) / count
    line: list[tuple[float, float]] = []
    for k in range(count):
        z = STEP + 0.12 + k * pitch
        line += [(-0.13, z), (-0.105, z + 0.3 * pitch), (-0.105, z + 0.7 * pitch)]
    line.append((-0.13, top))
    art.mould(a + 0.07, b - 0.07, tuple(line), "shutter", -0.13, caps=False)
    art.block(a + 0.07, b - 0.07, STEP, STEP + 0.12, -0.09, -0.15, "shutter", ("out", "z+"))


def _sign(art: Art, shop: Shop, u0: float, u1: float, top: float) -> None:
    """The board over the shop, bare of any lettering."""
    z0, z1 = shop.head + 0.05, top
    if shop.sign == "box":
        art.block(u0 + 0.05, u1 - 0.05, z0 + 0.02, z1, 0.24, 0.0, "frame", whole=True)
        art.block(u0 + 0.1, u1 - 0.1, z0 + 0.07, z1 - 0.05, 0.255, 0.24, "trim")
        return
    art.block(u0, u1, z0, z1, 0.06, 0.0, "frame", whole=True)
    rim = 0.06
    for a, b, c, d, keep in ((u0, u1, z1 - rim, z1, NO_BACK), (u0, u1, z0, z0 + rim, NO_BACK),
                             (u0, u0 + rim, z0 + rim, z1 - rim, ("out", "u-", "u+")),
                             (u1 - rim, u1, z0 + rim, z1 - rim, ("out", "u-", "u+"))):
        art.block(a, b, c, d, 0.1, 0.06, "trim", keep)
    if shop.sign == "lamps":
        lamps, plain = art.on(art.wall, "lamp"), art.fine.under("metal", 0.06, 1.5)
        count = max(2, round((u1 - u0) / 1.3))
        for k in range(count):
            u, z = u0 + (k + 0.5) * (u1 - u0) / count, z1 - 0.03
            lamps.ramp(u - 0.012, u + 0.012, ((0.1, z), (0.3, z + 0.1), (0.46, z + 0.08), (0.52, z)),
                       ((0.1, z - 0.025), (0.3, z + 0.075), (0.46, z + 0.055), (0.52, z - 0.025)), "metal",
                       NO_BACK if not art.fine.slack("metal") else ("u-",))
            for r0, r1, a, b in ((0.04, 0.05, z - 0.06, z), (0.11, 0.04, z - 0.16, z - 0.06))[1 if plain else 0:]:
                rings = [[(u + r * math.cos(math.pi * j / 4), 0.52 + r * math.sin(math.pi * j / 4), h)
                          for j in range(8)] for r, h in ((r0, a), (r1, b))]
                for j in range(8):
                    n = (j + 1) % 8
                    lamps.quad("metal", rings[0][n], rings[0][j], rings[1][j], rings[1][n])


def _awning(art: Art, shop: Shop, u0: float, u1: float, scallops: bool) -> None:
    """Fabric on a light frame: a slope from the hole's head down to a bar, and a skirt."""
    out, top = AWNINGS[shop.awning], shop.head + 0.03
    low = max(AWNING_LOW, top - 1.1 * out)
    art.quad("awning", (u0, out, low), (u1, out, low), (u1, 0.02, top), (u0, 0.02, top))
    if scallops:
        count = round((u1 - u0) / 0.22)
        w = (u1 - u0) / count
        for k in range(count):
            a, b = u0 + k * w, u0 + (k + 1) * w
            art.quad("awning", (a, out, low - 0.13), (b, out, low - 0.13), (b, out, low), (a, out, low))
            art.quad("awning", (a + 0.25 * w, out, low - SKIRT), (b - 0.25 * w, out, low - SKIRT),
                     (b, out, low - 0.13), (a, out, low - 0.13))
    else:
        art.quad("awning", (u0, out, low - SKIRT), (u1, out, low - SKIRT), (u1, out, low), (u0, out, low))
    frame = art.on(art.wall, "awning_frame")
    frame.block(u0 + 0.01, u1 - 0.01, low - 0.035, low - 0.005, out - 0.01, out - 0.04, "metal", (*NO_BACK, "in"))
    for u in (u0, u1):
        if shop.awning != "open":
            art.quad("awning", (u, 0.02, low - SKIRT), (u, out, low - SKIRT), (u, out, low), (u, 0.02, top))
        a = u + 0.03 if u == u0 else u - 0.055
        frame.block(a, a + 0.025, low - 0.035, low - 0.01, out - 0.04, 0.0, "metal", ("u-", "u+", "z-", "z+"))


def _pier(art: Art, a: float, b: float, top: float, kind: str) -> None:
    """A cast-iron pilaster on a bay boundary: a base, a shaft and a capital. At the lot's end it is
    half of one, plain: the neighbour's is the other half."""
    art.block(a, b, 0.0, 0.35, 0.15, 0.0, "trim", STEP_FACES)
    art.block(a + 0.02, b - 0.02, 0.35, top - 0.2, 0.09, 0.0, "trim", ("out", "u-", "u+"))
    art.mould(a, b, ((0.1, top - 0.2), (0.12, top - 0.16), (0.12, top - 0.1), (0.16, top - 0.05), (0.16, top)), "trim")
    if b - a < 0.8 * PIER or art.fine.under("trim", 0.025, 1.5):
        return
    if kind == "panelled":
        for z0, z1 in ((0.45, 1.05), (1.15, top - 0.3)):
            art.block(a + 0.075, b - 0.075, z0, z1, 0.11, 0.09, "trim")
    elif kind == "fluted":
        for k in range(4):
            c = a + 0.07 + k * (b - a - 0.14) / 3
            art.block(c - 0.018, c + 0.018, 0.45, top - 0.3, 0.115, 0.09, "trim")


def plan_shops(front: Wall, bays: list[Bay], runs: list[list[Bay]], h: float, st: Style, pier: str, style: str,
               seeded: Streams, escape: tuple[float, float] | None, lot: tuple[float, float],
               ends: tuple[float, float], fine: Fine = WHOLE) -> tuple[list[Quad], list[Opening], list[Shop]]:
    """The shops along a front with `h` for them and their cornice, in the `runs` of its bays that have
    room (`shop_runs`).
    `pier` is the kind on the bays' boundaries, `none` where the wall itself stands between the
    shops; `escape` the stretch a fire escape hangs over; `ends` what a hole stays between."""
    art = Art(front, "shop", fine=fine)
    openings, shops = [], []
    lines = set()
    for place, bay in group(bays, runs, ends, seeded).items():
        under = escape is not None and bay[0] < escape[1] - 1e-6 and escape[0] < bay[1] - 1e-6
        shop = _pick(_hole(*bay, ends), h, st, seeded, place, under)
        lines |= {round(u, 6) for u in bay}
        if shop.layout == "shutter":
            _shutter(art, shop)
            depth = HOLE[0]
        else:
            shop = _Front(art, shop, seeded("riser height", place).draw((0.46, 0.72)), style,
                          seeded("shop side", place).chance(0.5)).build()
            depth = HOLE[1] if shop.door_depth > GLASS_AT + 0.1 else HOLE[0]
        openings.append(Opening("shopfront", "front", shop.u0, shop.u1, STEP, shop.head, depth,
                                (shop.u0 + shop.u1) / 2, shop.layout))
        u0, u1 = bay[0] + PIER / 2 + 0.005, bay[1] - PIER / 2 - 0.005
        _sign(art.on(front, "sign"), shop, u0, u1, h - 0.16)
        if shop.awning != "none":
            _awning(art.on(front, "awning"), shop, u0 + 0.02, u1 - 0.02, seeded("scallops", place).chance(0.5))
        shops.append(replace(shop, **{f: round(getattr(shop, f), 4)
                                      for f in ("u0", "u1", "head", "door_u0", "door_u1", "door_depth")}))
    if pier != "none":
        alone = [b for b in bays if not any(b in run for run in runs)]
        lines |= {round(u, 6) for b in alone for u in (b.u0, b.u1)}
        for u in sorted(lines):
            _pier(art.on(front, "pier"), max(u - PIER / 2, lot[0]), min(u + PIER / 2, lot[1]), h - 0.1, pier)
    return art.quads, openings, shops
