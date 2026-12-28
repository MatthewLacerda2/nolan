"""The windows of a full face, modelled by glazing pattern. No bpy.

Sizes follow surveyed old sash: stiles about 2 1/4 in (57 mm) wide, a bottom rail an inch
wider, a meeting rail about 1 1/4 in (32 mm), muntins 3/4 to 1 1/4 in (19-32 mm), sash
1 3/8 to 1 3/4 in thick. A pane is opaque: a blind drawn behind it is a pale stretch of
the same plane where the glass would be, never a surface inside.

Depths run inward from the casing's front, which stands 0.6 of the recess behind the
wall: casing, upper sash, lower sash, each set back from the one before.

Coarser (`plainer`), a window is made from the same lights and bars: a face of frame behind the lights, and before it the casing and
the sashes in one, flat, until the face alone will do. The hole in the wall stays at every level, and the lights keep
their depth: the wall, the frames and the glass are objects of their own, and each may be shown at another level.
"""
import math
from collections.abc import Sequence
from typing import NamedTuple

from .detail import WHOLE, Fine
from .face import NO_BACK, NORMAL_AXIS, OUT_ONLY, U_AXIS, Box, BoxRole, Opening, Vec3, face_box

CASING: float = 0.05        # the fixed frame lining the hole
STILE: float = 0.055
BOTTOM_RAIL: float = 0.08
MEETING_RAIL: float = 0.04
MUNTIN: float = 0.026
STEEL_BAR: float = 0.032    # bars of a steel loft window or casement
MULLION: float = 0.1        # post between two windows that share one opening
SET_BACK: float = 0.02      # a sash behind the casing, and the glass behind its sash
SASH_THICK: float = 0.04    # the upper sash stands this far proud of the lower
SASH_MAX: float = 1.45      # widest sash; a wider opening is split by mullions
LOFT_MAX: float = 2.6       # widest steel window
TRIPLE_MIN: float = 1.9     # a narrower opening has no room for a triple
BLIND_SLIVER: float = 0.03  # a strip of glass or blind thinner than this is not made
AC_WIDTH: float = 0.5       # a small window unit: about 20 x 14 in, 10 in past the wall
AC_HEIGHT: float = 0.35
AC_OUT: float = 0.25

BEHIND: tuple[float, float] = (0.02, 0.35)      # from the deepest light to a face of frame behind them: metres, or slacks if that is more
MOST_BEHIND: float = 0.14   # and from the casing's front, at the most
HOLE_ROOM: float = 0.01     # and from there to the back of the hole
ONE_FACE: float = 0.1        # slack from which a frame is that face alone: its casing stands less than that before it
JOINED: float = 0.5         # lights with no more than this many slacks between them are one
BAR_MIN: float = 0.3        # a glazing bar under this many slacks goes
Span = tuple[float, float]


def _units(u0: float, u1: float, widest: float) -> list[Span]:
    """Equal windows between the casings u0..u1, split by mullions, none over `widest`."""
    n = max(1, math.ceil((u1 - u0 + MULLION) / (widest + MULLION) - 1e-9))
    w = (u1 - u0 - (n - 1) * MULLION) / n
    return [(u0 + i * (w + MULLION), u0 + i * (w + MULLION) + w) for i in range(n)]


def _spans(u0: float, u1: float, pattern: str) -> list[Span]:
    """The windows sharing one opening: a triple's three, or as many equal ones as fit."""
    if pattern == "triple" and u1 - u0 >= TRIPLE_MIN:
        side = max(0.5, 0.25 * (u1 - u0 - 2 * MULLION))
        return [(u0, u0 + side), (u0 + side + MULLION, u1 - side - MULLION), (u1 - side, u1)]
    return _units(u0, u1, LOFT_MAX if pattern == "loft" else SASH_MAX)


def _loft_grid(span: Span, z0: float, z1: float) -> tuple[int, int]:
    """Columns and rows of lights in a loft window."""
    return max(2, round((span[1] - span[0]) / 0.45)), max(2, round((z1 - z0) / 0.5))


def _casement_rows(height: float) -> int:
    return max(2, round(height / 0.48))


def _is_sash(pattern: str) -> bool:
    return pattern in ("sash", "two_over_two")


def air_conditioner_fits(o: Opening, pattern: str) -> bool:
    """A unit needs a lower sash to stand in, wide enough and with glass left above it."""
    u0, u1 = _spans(o.u0 + CASING, o.u1 - CASING, pattern)[0]
    return (_is_sash(pattern) and u1 - u0 >= AC_WIDTH + 0.04
            and (o.z1 - o.z0) / 2 >= AC_HEIGHT + 0.35)


class _Window:
    """Collects the boxes of one window. Offsets are depths behind the wall."""

    def __init__(self, lo: Vec3, hi: Vec3, o: Opening) -> None:
        self.wall = (lo, hi, o.face)
        self.sill = o.z0
        self.front = 0.6 * o.recess          # depth of the casing's front
        self.scale = min(1.0, (o.u1 - o.u0) / 0.8)     # a slim window has slimmer members
        self.blind_z = o.z1 - o.blind * (o.z1 - o.z0) if o.blind else math.inf
        self.boxes: list[Box] = []

    def box(self, u0: float, u1: float, z0: float, z1: float, near: float, far: float,
            keep: tuple[str, ...], role: BoxRole = "frame") -> None:
        if u1 <= u0 or z1 <= z0:    # face_box would turn it round and hide the mistake
            raise ValueError(f"{role} part of no size in a window: {(u0, u1, z0, z1)}")
        self.boxes.append(face_box(*self.wall, u0, u1, z0, z1, -near, -far, role, keep))

    def pane(self, u0: float, u1: float, z0: float, z1: float, depth: float) -> None:
        """One light, its part above the blind's hem pale."""
        hem = min(max(self.blind_z, z0), z1)
        if hem - z0 < BLIND_SLIVER:
            hem = z0
        if z1 - hem < BLIND_SLIVER:
            hem = z1
        if hem > z0:
            self.box(u0, u1, z0, hem, depth, depth + 0.01, OUT_ONLY, "glass")
        if hem < z1:
            self.box(u0, u1, hem, z1, depth, depth + 0.01, OUT_ONLY, "blind")

    def ring(self, u0: float, u1: float, z0: float, z1: float, near: float, far: float,
             side: float, bottom: float, top: float,
             proud: bool = False) -> tuple[float, float, float, float]:
        """Members inside a rectangle, faces out and towards the glass only; a width of 0
        leaves that member out. A `proud` ring stands clear of what is round it, so its
        outer edges are built too. Returns the rectangle left inside."""
        a, b, c, d = u0 + side, u1 - side, z0 + bottom, z1 - top
        self.box(u0, a, z0, z1, near, far, NO_BACK if proud else ("out", "u+"))
        self.box(b, u1, z0, z1, near, far, NO_BACK if proud else ("out", "u-"))
        level = ("z-", "z+") if proud else ()
        if bottom:
            self.box(a, b, z0, c, near, far, ("out", *(level or ("z+",))))
        if top:
            self.box(a, b, d, z1, near, far, ("out", *(level or ("z-",))))
        return a, b, c, d

    def bars(self, u0: float, u1: float, z0: float, z1: float, columns: int, rows: int,
             width: float, near: float, far: float) -> None:
        """Bars dividing a light into columns x rows. The level ones stand a hair behind
        the uprights, so they cross without sharing a plane."""
        for i in range(1, columns):
            u = u0 + (u1 - u0) * i / columns
            self.box(u - width / 2, u + width / 2, z0, z1, near, far, ("out", "u-", "u+"))
        for i in range(1, rows):
            z = z0 + (z1 - z0) * i / rows
            self.box(u0, u1, z - width / 2, z + width / 2, near + 0.004, far, ("out", "z-", "z+"))


def _sash(w: _Window, u0: float, u1: float, z0: float, z1: float, columns: int,
          ac: bool) -> None:
    """A double-hung window: the upper sash stands proud of the lower one, whose top rail
    the meeting rail hides. With an air conditioner the lower sash is raised onto it."""
    upper = w.front + SET_BACK
    lower = upper + SASH_THICK
    stile, bottom = STILE * w.scale, BOTTOM_RAIL * w.scale
    mid = (z0 + z1) / 2
    rail0, rail1 = mid - MEETING_RAIL / 2, mid + MEETING_RAIL / 2

    a, b, c, d = w.ring(u0, u1, rail1, z1, upper, upper + SET_BACK, stile, 0.0, stile)
    w.box(u0, u1, rail0, rail1, upper, lower + SET_BACK, ("out", "z-", "z+"))
    w.bars(a, b, c, d, columns, 1, MUNTIN, upper + 0.005, upper + SET_BACK)
    w.pane(a, b, c, d, upper + SET_BACK)

    sill = z0
    if ac:      # the case stands on the stone sill, in front of the casing's lower member
        sill = w.sill + 0.005 + AC_HEIGHT
        _air_conditioner(w, (u0 + u1) / 2, w.sill + 0.005, lower)
        for p, q in ((u0, (u0 + u1 - AC_WIDTH) / 2), ((u0 + u1 + AC_WIDTH) / 2, u1)):
            w.box(p, q, z0, sill, lower + 0.01, lower + SET_BACK, OUT_ONLY)
            w.box(p, q, sill, sill + bottom, lower, lower + 0.01, ("z-",))   # the rail's underside
    a, b, c, d = w.ring(u0, u1, sill, rail0, lower, lower + SET_BACK, stile, bottom, 0.0)
    w.bars(a, b, c, d, columns, 1, MUNTIN, lower + 0.005, lower + SET_BACK)
    w.pane(a, b, c, d, lower + SET_BACK)


def _air_conditioner(w: _Window, uc: float, z0: float, back: float) -> None:
    """The outdoor half of a window unit: a case with a louvred grille set into its end."""
    u0, u1, z1, end, rim = uc - AC_WIDTH / 2, uc + AC_WIDTH / 2, z0 + AC_HEIGHT, -AC_OUT, 0.03
    w.box(u0, u1, z0, z1, end, back + SET_BACK, ("u-", "u+", "z-", "z+"), "ac")
    a, b, c, d = u0 + rim, u1 - rim, z0 + rim, z1 - rim
    for part, keep in (((u0, a, z0, z1), ("out", "u+")), ((b, u1, z0, z1), ("out", "u-")),
                       ((a, b, z0, c), ("out", "z+")), ((a, b, d, z1), ("out", "z-"))):
        w.box(*part, end, end + 0.03, keep, "ac")
    w.box(a, b, c, d, end + 0.03, end + 0.04, OUT_ONLY, "ac")
    slats = 6
    for i in range(1, slats):
        z = c + (d - c) * i / slats
        w.box(a, b, z - 0.012, z + 0.012, end + 0.006, end + 0.03, ("out", "z-", "z+"), "ac")


def _astragal(w: _Window, mid: float, z0: float, z1: float, near: float) -> None:
    """The strip on one of two leaves that covers the gap where they meet."""
    w.box(mid - 0.012, mid + 0.012, z0, z1, near - 0.006, near + 0.004, ("out", "u-", "u+"))


def _casement(w: _Window, u0: float, u1: float, z0: float, z1: float) -> None:
    """Two side-hung leaves, each a column of lights."""
    near = w.front + SET_BACK
    mid, stile = (u0 + u1) / 2, 0.045 * w.scale
    for p, q in ((u0, mid - 0.004), (mid + 0.004, u1)):
        a, b, c, d = w.ring(p, q, z0, z1, near, near + SET_BACK, stile, 0.055 * w.scale, stile)
        w.bars(a, b, c, d, 1, _casement_rows(d - c), STEEL_BAR * 0.8, near + 0.004,
               near + SET_BACK)
        w.pane(a, b, c, d, near + SET_BACK)
    _astragal(w, mid, z0, z1, near)


def _transom(w: _Window, u0: float, u1: float, z0: float, z1: float) -> None:
    """A low light that tilts, over a pair of leaves of one light each."""
    near, half = w.front + SET_BACK, 0.03
    bar = z0 + 0.72 * (z1 - z0)
    w.box(u0, u1, bar - half, bar + half, near - 0.01, near + SET_BACK, ("out", "z-", "z+"))
    stile, mid = 0.045 * w.scale, (u0 + u1) / 2
    for p, q, r, s in ((u0, u1, bar + half, z1), (u0, mid - 0.004, z0, bar - half),
                       (mid + 0.004, u1, z0, bar - half)):
        a, b, c, d = w.ring(p, q, r, s, near, near + SET_BACK, stile, stile, stile)
        w.pane(a, b, c, d, near + SET_BACK)
    _astragal(w, mid, z0, bar - half, near)


def _loft(w: _Window, u0: float, u1: float, z0: float, z1: float) -> None:
    """A steel factory window: a grid of small lights with a pivoted vent standing proud."""
    near, glass = w.front + SET_BACK, w.front + 2 * SET_BACK + 0.01
    columns, rows = _loft_grid((u0, u1), z0, z1)
    w.bars(u0, u1, z0, z1, columns, rows, STEEL_BAR, near, glass)
    w.pane(u0, u1, z0, z1, glass)
    if columns >= 3 and rows >= 3:
        cw, rh = (u1 - u0) / columns, (z1 - z0) / rows
        half, row = STEEL_BAR * 0.75, (rows - 1) // 2
        w.ring(u0 + cw - half, u1 - cw + half, z0 + (row - 1) * rh - half,
               z0 + (row + 1) * rh + half, near - 0.018, near + 0.004, 2 * half, 2 * half, 2 * half,
               proud=True)


def _fixed(w: _Window, u0: float, u1: float, z0: float, z1: float) -> None:
    """One large light in a sash that does not open."""
    near = w.front + SET_BACK
    stile = STILE * w.scale
    a, b, c, d = w.ring(u0, u1, z0, z1, near, near + SET_BACK, stile, BOTTOM_RAIL * w.scale, stile)
    w.pane(a, b, c, d, near + SET_BACK)


def _modelled(lo: Vec3, hi: Vec3, o: Opening, pattern: str) -> list[Box]:
    """The casing, sashes, bars and panes of one window opening.

    `sash` one light over one; `two_over_two` an upright bar in each sash; `casement` a
    pair of leaves; `transom` a pair of leaves under a low light; `loft` a steel grid; `triple` a wide fixed light between two sashes
    (a plain sash where the opening is too narrow for three)."""
    w = _Window(lo, hi, o)
    casing = CASING * w.scale
    back = w.front + 2 * SET_BACK + SASH_THICK
    u0, u1, z0, z1 = w.ring(o.u0, o.u1, o.z0, o.z1, w.front, back, casing, casing, casing)

    spans = _spans(u0, u1, pattern)
    triple = pattern == "triple" and len(spans) == 3     # too narrow for one: plain sashes
    for (_, a), (b, _) in zip(spans, spans[1:]):
        w.box(a, b, z0, z1, w.front + 0.005, back, ("out", "u-", "u+"))

    for i, (a, b) in enumerate(spans):
        if pattern == "casement":
            _casement(w, a, b, z0, z1)
        elif pattern == "loft":
            _loft(w, a, b, z0, z1)
        elif pattern == "transom":
            _transom(w, a, b, z0, z1)
        elif triple and i == 1:
            _fixed(w, a, b, z0, z1)
        else:
            _sash(w, a, b, z0, z1, 2 if pattern == "two_over_two" else 1,
                  o.air_conditioner and i == 0)
    return w.boxes


def glaze(lo: Vec3, hi: Vec3, o: Opening, pattern: str, fine: Fine = WHOLE) -> list[Box]:
    """A window of a full face (`_modelled`), or what it becomes."""
    return plainer(lo, hi, o, _modelled(lo, hi, o, pattern), fine)


# ---------- coarser -----------------------------------------------------------

class _Light(NamedTuple):
    """One pane, the blind over it included: a rectangle on the face, `near` behind the wall."""
    u0: float
    u1: float
    z0: float
    z1: float
    near: float
    area: float         # of what it stands for, where it is several


def plainer(lo: Vec3, hi: Vec3, o: Opening, boxes: list[Box], fine: Fine, under: float = 0.0) -> list[Box]:
    """The window that `boxes` model in the hole `o`, as the detail of its frame and of its glass has it. Its panes run on
    `under` its frame by so much."""
    steel, glass = fine.slack("frame"), fine.slack("glass")
    if not steel and not glass:
        return boxes
    ua, na = U_AXIS[o.face], NORMAL_AXIS[o.face]
    plane = {"front": lo[1], "back": hi[1], "left": lo[0], "right": hi[0]}[o.face]

    def flat(b: Box) -> tuple[float, float, float, float, float]:
        return b.lo[ua], b.hi[ua], b.lo[2], b.hi[2], min(abs(b.lo[na] - plane), abs(b.hi[na] - plane))

    def strip(role: BoxRole, u0: float, u1: float, z0: float, z1: float, near: float) -> Box:
        return face_box(lo, hi, o.face, u0, u1, z0, z1, -near, -near - 0.01, role, OUT_ONLY)
    lights = [p._replace(u0=p.u0 + under, u1=p.u1 - under, z0=p.z0 + under, z1=p.z1 - under)
              for p in _lights([flat(b) for b in boxes if b.role in ("glass", "blind")])]
    out = [b for b in boxes if b.role not in ("glass", "blind", "frame")] if not fine.under("ac", 0.024, 3.0) else _cases(boxes, fine)

    front = 0.6 * o.recess
    if steel:       # seen past the edge of a light, as the sides of its frame were
        behind = max(p.near for p in lights) + max(BEHIND[0], BEHIND[1] * steel)
        out.append(strip("frame", o.u0, o.u1, o.z0, o.z1, min(behind, front + MOST_BEHIND, o.recess - HOLE_ROOM)))
    if 0.0 < steel < ONE_FACE:
        out += [strip("frame", *part, front) for part in _members((o.u0, o.u1, o.z0, o.z1), lights) if min(
            part[1] - part[0], part[3] - part[2]) > 1e-4]
    if steel:       # the bars in a light
        for u0, u1, z0, z1, near in (flat(b) for b in boxes if b.role == "frame"):
            within = any(p.u0 - 1e-6 <= u0 and u1 <= p.u1 + 1e-6 and p.z0 - 1e-6 <= z0 and z1 <= p.z1 + 1e-6 for p in lights)
            if within and min(u1 - u0, z1 - z0) > BAR_MIN * steel:
                out.append(strip("frame", u0, u1, z0, z1, near))
    else:
        out += [b for b in boxes if b.role == "frame"]

    hem = o.z1 - o.blind * (o.z1 - o.z0) if o.blind else math.inf
    for p in _joined(lights, JOINED * glass) if glass else lights:
        u0, u1, z0, z1, *_ = p
        sliver = max(BLIND_SLIVER, 0.5 * glass)
        at = z0 if hem - z0 < sliver else z1 if z1 - hem < sliver else hem
        if at > z0:
            out.append(strip("glass", u0, u1, z0, at, p.near))
        if at < z1:
            out.append(strip("blind", u0, u1, at, z1, p.near))
    return out


def _cases(boxes: list[Box], fine: Fine) -> list[Box]:
    """An air conditioner without its grille: the whole of its case, closed in front."""
    case = [b for b in boxes if b.role == "ac"]
    if not case:
        return []
    lo, hi = (tuple(pick(c) for c in zip(*ends)) for pick, ends in ((min, [b.lo for b in case]), (max, [b.hi for b in case])))
    shut = {f for b in case for f in b.faces}
    return [Box("ac", lo, hi, tuple(sorted(shut)))]


def _lights(panes: Sequence[tuple[float, float, float, float, float]]) -> list[_Light]:
    """The panes, a blind and the glass under it as one."""
    out: list[_Light] = []
    for u0, u1, z0, z1, near in sorted(panes, key=lambda p: (p[0], p[1], p[2])):
        last = out[-1] if out else None
        if last and last[:2] == (u0, u1) and abs(last.z1 - z0) < 1e-9 and last.near == near:
            out[-1] = last._replace(z1=z1, area=last.area + (u1 - u0) * (z1 - z0))
        else:
            out.append(_Light(u0, u1, z0, z1, near, (u1 - u0) * (z1 - z0)))
    return out


def _round(lights: Sequence[_Light]) -> tuple[float, float, float, float]:
    return min(p.u0 for p in lights), max(p.u1 for p in lights), min(p.z0 for p in lights), max(p.z1 for p in lights)


def _parted(lights: Sequence[_Light]) -> tuple[int, float, float, list[_Light], list[_Light]] | None:
    """The first line, upright (0) or level (2), that parts the lights and cuts none: where it starts and ends, and both parts."""
    for axis in (0, 2):
        ranked = sorted(lights, key=lambda p: p[axis])
        reach = -math.inf
        for k, p in enumerate(ranked):
            if k and p[axis] > reach + 1e-9:
                return axis, reach, p[axis], ranked[:k], ranked[k:]
            reach = max(reach, p[axis + 1])
    return None


def _members(cell: tuple[float, float, float, float], lights: Sequence[_Light]) -> list[tuple[float, float, float, float]]:
    """What is not light in a `cell`, as few rectangles: round all its lights, then between them."""
    u0, u1, z0, z1 = cell
    a, b, c, d = _round(lights)
    out = [(u0, a, z0, z1), (b, u1, z0, z1), (a, b, z0, c), (a, b, d, z1)]
    if cut := _parted(lights):
        axis, low, high, one, two = cut
        if axis:
            out += [(a, b, low, high), *_members((a, b, c, low), one), *_members((a, b, high, d), two)]
        else:
            out += [(low, high, c, d), *_members((a, low, c, d), one), *_members((high, b, c, d), two)]
    return out


def _joined(lights: Sequence[_Light], gap: float) -> list[_Light]:
    """The lights with those no more than `gap` apart made one, in their middle and as large as they are together, at the depth
    of the deepest."""
    cut = _parted(lights)
    if not cut:
        return list(lights)
    _, low, high, one, two = cut
    parts = [*_joined(one, gap), *_joined(two, gap)]
    if high - low > gap or len(parts) != 2:
        return parts
    u0, u1, z0, z1 = _round(parts)
    area = sum(p.area for p in parts)
    share = (1 - (area / ((u1 - u0) * (z1 - z0))) ** 0.5) / 2
    return [_Light(u0 + share * (u1 - u0), u1 - share * (u1 - u0), z0 + share * (z1 - z0), z1 - share * (z1 - z0),
                   max(p.near for p in parts), area)]
