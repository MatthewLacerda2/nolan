"""The opening a potted plant is sized to, the wall round it that nothing may go through, and the soil in it. Pure Python.

The origin is in the middle of the soil's surface. A sidecar of `families/vessels` says how wide an opening is, and how far the wall
stands in over its soil; outside, the wall is a band round it, as wide as the widest rim and belly that its planters have at that size.
"""
import math
from collections.abc import Iterable
from dataclasses import dataclass

from core.mesh import FULL, Detail, Mesh, MeshBuilder, Vec3
from core.vegetation.paint import linear, noise

SHAPES: tuple[str, ...] = ("round", "square", "long")
BRIM = 0.06             # a planter's wall stands at most this far over its soil, m
# but for the posts at the corners of a square or a long one: how high they stand over it with what they end in, and how far into the opening
# from its corner, and out of it; each so much, and so much of the opening's depth more, but at most the last, m
POST_HIGH, POST_IN, POST_OUT = (0.05, 0.32, 0.2), (0.003, 0.062, 0.032), (0.036, 0.065, 0.09)
OVER = 0.02             # and a vase's over the height its mouth is measured at
KEEP = 0.004            # what is in the opening keeps this far off the wall, m
WALL = (0.02, 0.45, 0.185)      # past the opening the wall takes so much, by the same reckoning
BEAD = 0.07             # a wall nobody gave the mouth of stands in over the soil by so much at most, of half the opening's depth: a rim's bead
STEEP = 3.5             # and by so much of the height over the soil: it closes in no faster
APART = 1.15            # from plant to plant in a long opening, of its depth
UNEVEN = 0.007          # how high the soil rises in places, m
SKIRT = 0.012           # and how far it goes down along the wall
LEAST = 16              # points to a ring of its crumbs at the least: seen from the side they are all there is of a small one
TUCK = (0.0065, 0.11)   # at a coarser level the side of a round one leans in by so much at most, m, or so much of the width's square: the thin wall of a bowl
#                         or an urn, which are 0.24 m wide at least, does
SOIL = ("#2e241c", "#4d3e32")


@dataclass(frozen=True)
class Opening:
    shape: str          # of SHAPES
    width: float        # along X, m
    depth: float        # along Y
    vase: bool = False  # it has no soil
    mouth: float | None = None      # its narrowest place over the soil, across its depth

    @property
    def brim(self) -> float:
        """How high the wall may stand over the origin."""
        return OVER if self.vase else BRIM

    @property
    def top(self) -> float:
        """The height over which there is nothing of the pot."""
        return self.brim if self.shape == "round" or self.vase else self._sized(POST_HIGH)

    @property
    def wall(self) -> float:
        """How far the wall may reach past the opening."""
        return self._sized(WALL)

    def _sized(self, by: tuple[float, float, float]) -> float:
        return min(by[2], by[0] + by[1] * self.depth)

    @property
    def inward(self) -> float:
        """How far the wall stands in over the soil where it does most."""
        if self.vase:
            return 0.0
        return (BEAD * self.depth if self.mouth is None else self.depth - self.mouth) / 2

    def inset(self, z: float) -> float:
        """How far it may stand in at a height over the soil."""
        return min(self.inward, max(0.0, STEEP * z))

    def cells(self) -> tuple[tuple[float, float], ...]:
        """(middle along X, half the width) of the round that each plant has: one, or several side by side in a long opening."""
        if self.shape != "long":
            return ((0.0, min(self.width, self.depth) / 2),)
        count = max(1, round(self.width / (APART * self.depth)))
        return tuple((self.width * ((k + 0.5) / count - 0.5), self.depth / 2) for k in range(count))

    def out(self, p: Vec3) -> float:
        """How far a point is out of the opening, seen from above, m; negative in it. A square's corners may hold posts, so they
        are cut off."""
        x, y = abs(p[0]), abs(p[1])
        if self.shape == "round":
            return math.hypot(x, y) - self.width / 2
        a, b = self.width / 2, self.depth / 2
        cut = 0.3 * min(a, b)
        return max(x - a, y - b, (x + y - a - b + cut) / math.sqrt(2.0))

    def hits(self, p: Vec3) -> bool:
        """Whether a point is where the wall may be."""
        return p[2] < self.brim and -KEEP - self.inset(p[2]) < self.out(p) < self.wall or self.in_post(p)

    def in_post(self, p: Vec3, half: float = 0.0) -> bool:
        """Whether a point, or a thing `half` as thick about it, is where a corner's post may be."""
        if self.top == self.brim or p[2] - half >= self.top:
            return False
        inner, outer = self._sized(POST_IN) + half, self._sized(POST_OUT) + half
        return all(-inner < abs(p[k]) - side / 2 < outer for k, side in ((0, self.width), (1, self.depth)))

    def struck(self, points: Iterable[Vec3]) -> Vec3 | None:
        """The first of some points that is where the wall may be."""
        return next((p for p in points if self.hits(p)), None)


def edges_near(verts, faces, opening: Opening) -> Iterable[Vec3]:
    """Points a centimetre apart or less along the edges of a mesh, where they come down to the pot's height."""
    for face in faces:
        if min(verts[i][2] for i in face) >= opening.top:
            continue
        for i, j in zip(face, (*face[1:], face[0])):
            a, b = verts[i], verts[j]
            steps = math.ceil(math.dist(a, b) / 0.01)
            for k in range(steps):
                t = k / steps
                yield (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def soil_mesh(opening: Opening, salt: int, detail: Detail = FULL) -> tuple[Mesh, list[Vec3]]:
    """The soil: a slightly uneven surface from wall to wall, level with the origin at its edge and turned down along it, and its
    colours. Its edge is the same at every level: with fewer sides it would come out through a thin wall at its corners, or leave the
    wall between them. A coarser level has fewer crumbs within it."""
    a, b = opening.width / 2, opening.depth / 2
    rings, around = max(4, min(14, round(b / 0.014))), max(24, min(72, round((a + b) / 0.012)))
    sides = 8 * round(around / 8)
    every = 1 if detail == FULL else next(k for k in (4, 2, 1) if k * detail.share <= 1.6 and sides // k >= LEAST)
    rings, tuck = max(4, detail.steps(rings)), min(TUCK[0], TUCK[1] * opening.width ** 2) if detail != FULL and opening.shape == "round" else 0.0
    build, colors, uvs = MeshBuilder(), [], []
    dark, pale = map(linear, SOIL)

    def edge(turn: float, a: float = a, b: float = b) -> tuple[float, float]:
        x, y = math.cos(turn), math.sin(turn)
        if opening.shape == "round":
            return a * x, a * y
        far = 1.0 / max(abs(x) / 1.0, abs(y) / 1.0)     # round a square, then drawn out to the box
        return a * x * far, b * y * far

    def lay(x: float, y: float, share: float, down: float = 0.0) -> int:
        rough = noise((x, y, 0.0), 0.035, salt), noise((x, y, 1.0), 0.011, salt + 1)
        rise = UNEVEN * (0.65 * rough[0] + 0.35 * rough[1]) * min(1.0, 4.0 * (1.0 - share))
        shade = 0.55 * rough[0] + 0.45 * rough[1]
        colors.append(tuple(p + (q - p) * shade for p, q in zip(dark, pale)))
        return build.vert((x, y, rise - down))
    # an eighth of a step on, so that a square's corners are points of it
    turns = [2.0 * math.pi * s / sides for s in range(sides)]
    middle = lay(0.0, 0.0, 0.0)
    rows = [[lay(share * x, share * y, share) for x, y in map(edge, turns[::every])] for share in (k / rings for k in range(1, rings))]
    rows.append([lay(x, y, 1.0) for x, y in map(edge, turns)])
    rows.append([lay(x, y, 1.0, SKIRT) for x, y in (edge(turn, a - tuck, b - tuck) for turn in turns)])
    for s, v in enumerate(rows[0]):
        build.face((middle, v, rows[0][(s + 1) % len(rows[0])]), "soil")
    for one, two in zip(rows, rows[1:]):
        if len(one) == len(two):
            build.band(two, one, "soil")
        else:
            _widened(build, two, one, every)
    mesh = build.mesh()
    for face in mesh.faces:
        uvs.append(tuple((mesh.verts[i][0], mesh.verts[i][1] - (mesh.verts[i][2] if mesh.verts[i][2] <= -SKIRT + 1e-9 else 0.0)) for i in face))
    return Mesh(mesh.verts, mesh.faces, mesh.roles, tuple(uvs)), colors


def _widened(build: MeshBuilder, outer: list[int], inner: list[int], every: int) -> None:
    """Triangles between a ring and one inside it with a point to `every` of its own."""
    for s, v in enumerate(inner):
        after, own = inner[(s + 1) % len(inner)], [outer[(s * every + k) % len(outer)] for k in range(every + 1)]
        for k, (p, q) in enumerate(zip(own, own[1:])):
            build.face((p, q, v if k < every // 2 else after), "soil")
        build.face((own[every // 2], after, v), "soil")
