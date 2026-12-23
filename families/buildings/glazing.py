"""The windows of a full face, modelled by glazing pattern. No bpy.

Sizes follow surveyed old sash: stiles about 2 1/4 in (57 mm) wide, a bottom rail an inch
wider, a meeting rail about 1 1/4 in (32 mm), muntins 3/4 to 1 1/4 in (19-32 mm), sash
1 3/8 to 1 3/4 in thick. A pane is opaque: a blind drawn behind it is a pale stretch of
the same plane where the glass would be, never a surface inside.

Depths run inward from the casing's front, which stands 0.6 of the recess behind the
wall: casing, upper sash, lower sash, each set back from the one before.

A window that starts more than FLAT_ABOVE up is never seen from closer than that from the
street, where the thickness of a member is under a pixel: it keeps its
members (all but a loft's vent) and panes, but only their fronts, in one plane, joined
where they touch. Row buildings of a real
height have none.
"""
import math

from .face import NO_BACK, OUT_ONLY, Box, BoxRole, Opening, Vec3, face_box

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
FLAT_ABOVE: float = 20.0    # sill height past which a window is flat, m
FLAT_GLASS: float = 0.012   # the glass behind the members of a flat window
BLIND_SLIVER: float = 0.03  # a strip of glass or blind thinner than this is not made
AC_WIDTH: float = 0.5       # a small window unit: about 20 x 14 in, 10 in past the wall
AC_HEIGHT: float = 0.35
AC_OUT: float = 0.25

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
             side: float, bottom: float, top: float) -> tuple[float, float, float, float]:
        """Members inside a rectangle, faces out and towards the glass only; a width of 0
        leaves that member out. Returns the rectangle left inside."""
        a, b, c, d = u0 + side, u1 - side, z0 + bottom, z1 - top
        self.box(u0, a, z0, z1, near, far, ("out", "u+"))
        self.box(b, u1, z0, z1, near, far, ("out", "u-"))
        if bottom:
            self.box(a, b, z0, c, near, far, ("out", "z+"))
        if top:
            self.box(a, b, d, z1, near, far, ("out", "z-"))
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


def _casement(w: _Window, u0: float, u1: float, z0: float, z1: float) -> None:
    """Two side-hung leaves, each a column of lights."""
    near = w.front + SET_BACK
    mid, stile = (u0 + u1) / 2, 0.045 * w.scale
    for p, q in ((u0, mid - 0.004), (mid + 0.004, u1)):
        a, b, c, d = w.ring(p, q, z0, z1, near, near + SET_BACK, stile, 0.055 * w.scale, stile)
        w.bars(a, b, c, d, 1, _casement_rows(d - c), STEEL_BAR * 0.8, near + 0.004,
               near + SET_BACK)
        w.pane(a, b, c, d, near + SET_BACK)
    w.box(mid - 0.004, mid + 0.004, z0, z1, near + 0.012, near + SET_BACK, OUT_ONLY)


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
               z0 + (row + 1) * rh + half, near - 0.018, near + 0.01, 2 * half, 2 * half, 2 * half)


def _fixed(w: _Window, u0: float, u1: float, z0: float, z1: float) -> None:
    """One large light in a sash that does not open."""
    near = w.front + SET_BACK
    stile = STILE * w.scale
    a, b, c, d = w.ring(u0, u1, z0, z1, near, near + SET_BACK, stile, BOTTOM_RAIL * w.scale, stile)
    w.pane(a, b, c, d, near + SET_BACK)


def _flat(w: _Window, o: Opening, pattern: str) -> None:
    """The window as seen from far below: the fronts of its members and one pane behind.
    Members that touch (casing and stile, stile and mullion) are one strip."""
    casing, near = CASING * w.scale, w.front
    stile = 0.0 if pattern == "loft" else STILE * w.scale
    foot = 0.0 if pattern == "loft" else BOTTOM_RAIL * w.scale
    spans = _spans(o.u0 + casing, o.u1 - casing, pattern)
    z0, z1 = o.z0 + casing + foot, o.z1 - casing - stile

    def upright(u0: float, u1: float) -> None:
        w.box(u0, u1, z0, z1, near + 0.002, near + 0.01, OUT_ONLY)

    def level(u0: float, u1: float, z: float, width: float) -> None:
        w.box(u0, u1, z - width / 2, z + width / 2, near + 0.004, near + 0.01, OUT_ONLY)

    a, b, side = o.u0, o.u1, casing + stile
    for part in ((a, a + side, o.z0, o.z1), (b - side, b, o.z0, o.z1),
                 (a + side, b - side, o.z0, z0), (a + side, b - side, z1, o.z1)):
        w.box(*part, near, near + 0.01, OUT_ONLY)
    for (_, p), (q, _) in zip(spans, spans[1:]):
        upright(p - stile, q + stile)
    a, b, mid = a + side, b - side, (o.z0 + o.z1) / 2
    if pattern == "loft":
        columns, rows = _loft_grid(spans[0], z0, z1)
        for p, q in spans:
            for i in range(1, columns):
                u = p + (q - p) * i / columns
                upright(u - STEEL_BAR / 2, u + STEEL_BAR / 2)
        for i in range(1, rows):
            level(a, b, z0 + (z1 - z0) * i / rows, STEEL_BAR)
    elif pattern == "casement":
        for p, q in spans:
            upright((p + q) / 2 - 0.045 * w.scale, (p + q) / 2 + 0.045 * w.scale)
        rows = _casement_rows(z1 - z0)
        for i in range(1, rows):
            level(a, b, z0 + (z1 - z0) * i / rows, STEEL_BAR * 0.8)
    elif pattern == "triple" and len(spans) == 3:
        level(a, spans[0][1], mid, MEETING_RAIL)        # none across the wide fixed light
        level(spans[2][0], b, mid, MEETING_RAIL)
    else:
        level(a, b, mid, MEETING_RAIL)
        if pattern == "two_over_two":
            for p, q in spans:
                upright((p + q) / 2 - MUNTIN / 2, (p + q) / 2 + MUNTIN / 2)
    w.pane(a - 0.01, b + 0.01, z0 - 0.01, z1 + 0.01, near + FLAT_GLASS)


def glaze(lo: Vec3, hi: Vec3, o: Opening, pattern: str) -> list[Box]:
    """The casing, sashes, bars and panes of one window opening.

    `sash` one light over one; `two_over_two` an upright bar in each sash; `casement` a
    pair of leaves; `loft` a steel grid; `triple` a wide fixed light between two sashes
    (a plain sash where the opening is too narrow for three)."""
    w = _Window(lo, hi, o)
    if o.z0 > FLAT_ABOVE and not o.air_conditioner:
        _flat(w, o, pattern)
        return w.boxes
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
        elif triple and i == 1:
            _fixed(w, a, b, z0, z1)
        else:
            _sash(w, a, b, z0, z1, 2 if pattern == "two_over_two" else 1,
                  o.air_conditioner and i == 0)
    return w.boxes
