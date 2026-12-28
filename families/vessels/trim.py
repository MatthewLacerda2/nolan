"""What is put on a pot or under it: the boards, posts and rails of a tub, a plinth, feet, and a stand.
Each piece is a closed solid, and they run a little into each other. Pure Python, no bpy.
"""
import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

from core.mesh import FULL, Detail, Mesh, Vec3, box, face_normal, loft, revolve

from .footprint import Footprint
from .pot_structure import PotVariants
from .section import Section, board_of

SUNK: float = 0.002         # how far a piece runs into what carries it, m
GAP: float = 0.003          # between two boards, m
LEG_SIDES: int = 16
SOFT: float = 35.0         # a leg shades smooth where its faces turn by less, degrees
CAP: float = 0.12           # a pyramid stands out over its post by this share of the post
LEAN: float = math.tan(math.radians(26))    # a splayed leg leans at most this much
CLEAR: float = 0.0015       # between a pot and the posts of its stand, m
PLINTH_OUT: tuple[float, float] = (0.003, 0.04)     # a plinth past the foot on it: m, and up to this share of the foot
FOOT: float = 0.05          # a pedestal's foot, with its edge, is lower than this / the opening


# ---------- pieces ---------------------------------------------------------

def joined(meshes: Sequence[Mesh], role: str | None = None) -> Mesh:
    """Several solids as one mesh, UVs and sharp edges with them, all in `role` where one is given."""
    verts, faces, roles, uvs, sharp = [], [], [], [], []
    for mesh in meshes:
        base = len(verts)
        verts += mesh.verts
        faces += [tuple(i + base for i in f) for f in mesh.faces]
        roles += [role] * len(mesh.faces) if role else mesh.roles
        uvs += mesh.uvs or _boxed(mesh)
        sharp += [(a + base, b + base) for a, b in mesh.sharp]
    return Mesh(tuple(verts), tuple(faces), tuple(roles), tuple(uvs), tuple(sharp))


def _boxed(mesh: Mesh) -> list[tuple[tuple[float, float], ...]]:
    """UVs in metres, each face seen along the axis it faces most."""
    out = []
    for f in mesh.faces:
        n = face_normal(mesh, f)
        k = max(range(3), key=lambda i: abs(n[i]))
        i, j = ((1, 2), (0, 2), (0, 1))[k]
        out.append(tuple((mesh.verts[v][i], mesh.verts[v][j]) for v in f))
    return out


def _hard(mesh: Mesh, only: float | None = None) -> Mesh:
    """`mesh` with its edges shaded hard: all of them, or those between faces that turn by more than
    `only` degrees."""
    faces = {}
    for f in mesh.faces:
        n = face_normal(mesh, f)
        size = math.sqrt(sum(c * c for c in n))
        for a, b in zip(f, (*f[1:], f[0])):
            faces.setdefault((min(a, b), max(a, b)), []).append([c / size for c in n])
    least = 2.0 if only is None else math.cos(math.radians(only))
    return replace(mesh, sharp=tuple(e for e, (n, m) in faces.items() if sum(p * q for p, q in zip(n, m)) < least))


@dataclass(frozen=True)
class Block:
    """A box with its edges broken by `edge`, which shades flat."""
    lo: Vec3
    hi: Vec3
    edge: float
    role: str = "outer"

    def mesh(self, detail: Detail = FULL) -> Mesh:
        return block(self.lo, self.hi, self.edge, self.role, detail)


@dataclass(frozen=True)
class Leg:
    """A turned leg between two points, its ends level, thinner at the bottom."""
    top: Vec3
    bottom: Vec3
    thick: float
    thin: float
    role: str

    def mesh(self, detail: Detail = FULL) -> Mesh:
        broken = ((0.0, 0.8 * self.thin), (0.012, self.thin))       # its foot's edge: a steep one shades smooth, so it
        rings, sides = [], detail.turn(LEG_SIDES, 2)                # .. lights the whole leg, and stays at every level
        # a side of fewer stands nearer the middle, and turns less into that edge
        hard = math.degrees(math.atan(math.tan(math.radians(SOFT)) * math.cos(math.pi / sides) / math.cos(math.pi / LEG_SIDES)))
        slope = math.degrees(math.atan2(0.2 * self.thin * math.cos(math.pi / sides), 0.012 * (self.top[2] - self.bottom[2])))
        for f, r in (*(broken if 0.2 * self.thin > detail.slack or slope < hard else ((0.0, self.thin),)), (1.0, self.thick)):
            x, y, z = (b + (t - b) * f for b, t in zip(self.bottom, self.top))
            rings.append([(x + r * math.cos(a), y + r * math.sin(a), z)
                          for a in (2 * math.pi * k / sides for k in range(sides))])
        made = _hard(loft(rings, self.role), only=hard)
        return replace(made, sharp=tuple(e for e in made.sharp if e[0] // sides == e[1] // sides))      # round however few its sides


def block(lo: Sequence[float], hi: Sequence[float], edge: float, role: str = "outer", detail: Detail = FULL) -> Mesh:
    """`Block`'s mesh. Its edges are left sharp where the broken ones would make no difference."""
    def ring(z: float, by: float) -> list[tuple[float, float, float]]:
        (x0, y0), (x1, y1) = (lo[0] + by, lo[1] + by), (hi[0] - by, hi[1] - by)
        c = edge
        return [(x0 + c, y0, z), (x1 - c, y0, z), (x1, y0 + c, z), (x1, y1 - c, z),
                (x1 - c, y1, z), (x0 + c, y1, z), (x0, y1 - c, z), (x0, y0 + c, z)]
    edge = min(edge, 0.2 * min(b - a for a, b in zip(lo, hi)))
    if edge <= detail.slack:
        return _hard(box(tuple(lo), tuple(hi), role))
    return _hard(loft([ring(lo[2], edge), ring(lo[2] + edge, 0.0), ring(hi[2] - edge, 0.0), ring(hi[2], edge)], role))


# ---------- joinery --------------------------------------------------------

@dataclass(frozen=True)
class Joinery:
    """The woodwork over a tub's plain box."""
    thick: float            # of a board
    width: float            # what a board is near to
    post: float             # a post's side, 0 without posts
    proud: float            # how far a post stands out over the boards
    rise: float             # and over the brim
    rail: float             # a rail's height, 0 without rails
    lift: float             # the box hangs this far over the ground, between its posts


def plan_joinery(v: PotVariants, s: Section, wood) -> Joinery:
    one, two, three, four, five = (wood.share() for _ in range(5))
    thick, post = board_of(s.across), 0.0
    width = min(max((0.16 + 0.10 * one) * s.across, 0.045), 0.12)
    if not v.posts:
        return Joinery(thick, width, 0.0, 0.0, 0.0, (0.12 + 0.05 * three) * s.across if v.feature == "panels" else 0.0, 0.0)
    post = min(max((0.12 + 0.05 * two) * s.across, 0.03), 0.075)
    return Joinery(thick, width, post, 0.22 * thick + 0.003, (0.03 + 0.05 * three) * s.across + 0.006,
                   (0.11 + 0.05 * four) * s.across, (0.08 + 0.10 * five) * s.across)


def cladding(v: PotVariants, s: Section, j: Joinery, detail: Detail = FULL) -> list[Mesh]:
    """The boards, slats or panels of all four sides, and the rails and posts that frame them. Heights
    are over the underside of the box."""
    r, a = s.wall_radius, s.wall_radius + s.longer
    low, high = s.wall[0][1] + (0.0 if j.post else 0.004), s.rim_z + SUNK
    out = []
    for (half, away), corner, axis in (((a, r), j.thick, "x"), ((r, a), 0.0, "y")):
        for mesh in _side(v, half + (0.0 if j.post else corner), away, low, high, j, detail):
            for turns in ((0, 2) if axis == "x" else (1, 3)):
                out.append(_quarter(mesh, turns))
    if j.post:
        x, y = (c + j.thick + j.proud - j.post / 2 for c in (a, r))
        head = s.height + j.rise
        for sx in (-1, 1):
            for sy in (-1, 1):
                at = (sx * x, sy * y)
                out.append(block((at[0] - j.post / 2, at[1] - j.post / 2, -j.lift), (at[0] + j.post / 2, at[1] + j.post / 2, head),
                                 0.06 * j.post, detail=detail))
                out += _finial(v.posts, at, head, j.post, detail)
    return out


def _side(v: PotVariants, half: float, away: float, low: float, high: float, j: Joinery,
          detail: Detail) -> list[Mesh]:
    """One side's joinery, as it stands at the front, `away` from the middle."""
    def piece(x0: float, x1: float, z0: float, z1: float, thick: float, edge: float) -> Mesh:
        return block((x0, -away - thick, z0), (x1, -away + SUNK, z1), edge, detail=detail)
    out, edge = [], 0.11 * j.thick
    if j.rail:          # over the boards' ends
        over = j.thick + 0.5 * j.proud if j.post else j.thick
        out += [piece(-half, half, low, low + j.rail, over, edge), piece(-half, half, high - 0.8 * j.rail, high, over, edge)]
        if v.feature != "slats":
            low, high = low + j.rail - 0.004, high - 0.8 * j.rail + 0.004
        else:
            low, high = low + j.rail + GAP, high - 0.8 * j.rail - GAP
    if v.feature == "boards":
        count = max(2, round(2 * half / j.width))
        step = 2 * half / count
        out += [piece(-half + step * k + GAP / 2, -half + step * (k + 1) - GAP / 2, low, high, 0.8 * j.thick if j.rail else j.thick, edge)
                for k in range(count)]
    elif v.feature == "slats":
        count = max(2, round((high - low) / j.width))
        step = (high - low + GAP) / count
        out += [piece(-half, half, low + step * k, low + step * (k + 1) - GAP, 0.8 * j.thick if j.rail else j.thick, edge)
                for k in range(count)]
    else:
        stile, tall = 0.7 * j.rail, high - low
        fields = max(1, round((2 * half - stile) / (1.35 * tall + stile)))
        ends = [-half + (2 * half - stile) * k / fields for k in range(fields + 1)]
        out += [piece(x, x + stile, low, high, 0.94 * j.thick, edge) for x in ends]
        margin = 0.14 * min(tall, ends[1] - ends[0] - stile)
        out += [piece(x0 + stile + margin, x1 - margin, low + margin + 0.004, high - margin - 0.004, 0.62 * j.thick, 0.4 * j.thick)
                for x0, x1 in zip(ends, ends[1:])]
    return out


def _quarter(mesh: Mesh, turns: int) -> Mesh:
    """`mesh` turned about Z by quarters."""
    c, s = ((1, 0), (0, 1), (-1, 0), (0, -1))[turns]
    return replace(mesh, verts=tuple((c * x - s * y, s * x + c * y, z) for x, y, z in mesh.verts))


def _finial(shape: str, at: tuple[float, float], z: float, post: float, detail: Detail) -> list[Mesh]:
    """What a post ends in."""
    if shape == "flat":
        return []
    if shape == "pyramid":
        def square(half: float, height: float) -> list[tuple[float, float, float]]:
            return [(at[0] + half * x, at[1] + half * y, z + height) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        return [_hard(loft([square((0.5 + CAP) * post, -SUNK), square((0.5 + CAP) * post, 0.14 * post), square(0.05 * post, 0.55 * post)], "outer"))]
    ball, neck = 0.52 * post, 0.24 * post       # a ball on a neck
    low, steps = math.asin(neck / ball), detail.steps(9)
    arc = [(ball * math.sin(b), -ball * math.cos(b)) for b in (low + (math.pi - low) * k / steps for k in range(steps))]
    centre = 0.22 * post + ball * math.cos(low)
    outline = [(0.0, -SUNK), (0.42 * post, -SUNK), (0.42 * post, 0.07 * post), (neck, 0.12 * post),
               *((r, centre + h) for r, h in arc), (0.0, centre + ball)]
    mesh = revolve(outline, 16, "outer", detail, sharp=(1, 2, 3, 4))
    return [replace(mesh, verts=tuple((x + at[0], y + at[1], h + z) for x, y, h in mesh.verts))]


# ---------- under the pot --------------------------------------------------

def feet(s: Section, footprint: Footprint, foot) -> tuple[list[Block | Leg], float]:
    """Three round feet or four square ones, and how far they lift the pot. Heights are over the ground."""
    tall, wide = (0.035 + 0.03 * foot.share()) * s.gauge, (0.06 + 0.02 * foot.share()) * s.gauge
    if footprint.shape == "round":
        at, out = 0.98 * s.base_radius - 1.3 * wide, []
        for k in range(3):
            a = -math.pi / 2 + 2 * math.pi * k / 3
            x, y = at * math.cos(a), at * math.sin(a)
            out.append(Leg((x, y, tall + SUNK), (x, y, 0.0), 1.05 * wide, 0.85 * wide, "foot"))
        return out, tall
    x, y = (c - 0.012 * s.gauge - wide for c in (s.base_radius + s.longer, s.base_radius))
    return [Block((sx * x - wide, sy * y - wide, 0.0), (sx * x + wide, sy * y + wide, tall + SUNK), 0.06 * wide, "foot")
            for sx in (-1, 1) for sy in (-1, 1)], tall


def foot_radius(s: Section) -> float:
    """A pedestal's foot at its widest, over the round of its edge."""
    return s.profile.outside.widest(0.0, FOOT * s.across)


def plinth(s: Section, base) -> tuple[list[Block], float]:
    """The square block under an urn's foot, and its height."""
    tall, foot = (0.07 + 0.05 * base.share()) * s.across, foot_radius(s)
    half = foot + PLINTH_OUT[0] + PLINTH_OUT[1] * base.share() * foot
    return [Block((-half, -half, 0.0), (half, half, tall + SUNK), 0.05 * tall, "foot")], tall


@dataclass(frozen=True)
class Stand:
    """What a pot stands on: legs under its base, or a cross between posts that hold it."""
    legs: tuple[tuple[tuple[float, float, float], tuple[float, float, float]], ...]     # top and bottom
    thick: float            # a leg's radius at its top
    thin: float             # and at its bottom
    height: float           # where the pot's underside is
    bar: float              # the height of the cross's bars, 0 without
    reach: float            # the farthest a leg stands from the middle

    def mesh(self, detail: Detail = FULL) -> Mesh:
        out = [Leg(top, bottom, self.thick, self.thin, "stand").mesh(detail) for top, bottom in self.legs]
        if self.bar:        # halved where they cross, the lower one out of sight under the other
            far = math.hypot(*self.legs[0][0][:2])
            for angle, low in ((math.pi / 4, 0.0), (-math.pi / 4, 0.001)):
                c, s = math.cos(angle), math.sin(angle)
                bar = block((-far, -0.36 * self.bar, self.height - self.bar), (far, 0.36 * self.bar, self.height - low), 0.0015, detail=detail)
                out.append(replace(bar, verts=tuple((c * x - s * y, s * x + c * y, z) for x, y, z in bar.verts)))
        return joined(out, "stand")


def plan_stand(v: PotVariants, s: Section, footprint: Footprint, legs) -> Stand:
    one, two, three, four = (legs.share() for _ in range(4))
    slim = 0.62 if v.stand == "coated" else 1.0
    if v.foot == "legs":        # splayed, from under the base
        thick = slim * min((0.045 + 0.012 * one) * s.across, 0.3 * s.base_radius)
        height, at = (0.28 + 0.30 * two) * s.across, 0.94 * s.base_radius - thick
        foot = min(at + LEAN * height, max(at, (0.62 + 0.25 * three) * s.rim_radius))
        count = 3 if four < 0.35 else 4
        turns = [-math.pi / 2 + math.pi / count + 2 * math.pi * k / count for k in range(count)]
        ends = tuple(((at * math.cos(a), at * math.sin(a), height + SUNK), (foot * math.cos(a), foot * math.sin(a), 0.0)) for a in turns)
        return Stand(ends, thick, 0.62 * thick, height, 0.0, foot + thick)
    thick = slim * (0.036 + 0.010 * one) * s.across
    height, over = (0.26 + 0.34 * two) * s.across, (0.10 + 0.22 * three) * s.height
    turns, widest = [math.pi / 4 + math.pi / 2 * k for k in range(4)], s.profile.outside.widest(0.0, over)
    at = max(footprint.beside(widest, a, thick + CLEAR) for a in turns)
    ends = tuple(((at * math.cos(a), at * math.sin(a), height + over), (at * math.cos(a), at * math.sin(a), 0.0)) for a in turns)
    return Stand(ends, thick, 0.8 * thick, height, 1.5 * thick / slim, at + thick)
