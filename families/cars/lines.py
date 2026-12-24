"""The shut lines of a car: grooves round its doors, bonnet, rear opening, fuel filler and
over its bumpers. Pure Python.

Each is a closed or open path on the shell; its cutter is subtracted from the shell like a
pocket. A line that ends does so inside another line, a wheel arch or a black panel, never
in the middle of the paint.
"""
from collections.abc import Sequence
from dataclasses import dataclass

from .body import J_BUMPER_TOP, J_EDGE, Layout, row_line, station_line
from .laid import Face, Path, Point2, groove, rounded
from .mesh import Mesh, RayMesh, Vec3, cross, dot, lerp, norm, sub
from .parts import with_mirror

WIDTH = 0.008           # of a shut line's slot, m: a real one is 4 to 5 mm, and is lost from
                        # a few steps away
DEPTH = 0.014
ROOF_EDGE = 0.012       # a door's line runs this far below the edge of the roof, m
J_PANEL = J_EDGE + 1    # the bonnet's and the boot's sides run between this row and the next


@dataclass(frozen=True)
class Line:
    """One shut line. `path` is the left half's, or the whole of a line that crosses the car."""

    name: str
    path: Path
    cutter: Mesh


def _line(name: str, path: Path, closed: bool = False, both: bool = False) -> Line:
    cutter = groove(path, WIDTH, DEPTH, closed)
    return Line(name, path, with_mirror(cutter) if both else cutter)


def door_lines(face: Face, outlines: Sequence[tuple[str, bool, Sequence[Point2]]],
               belt: Sequence[float]) -> list[Line]:
    """Lines of the side doors, front first: (name, on both sides, outline from its lower
    front corner round). A door behind another shares its front edge, so its line starts and
    ends in that one's. `belt` is the height of the beltline at each door."""
    y0, z0 = face.centre[1], face.centre[2]
    lines = []
    for i, (name, both, outline) in enumerate(outlines):
        points = [(y - y0, (z - ROOF_EDGE if z > belt[i] + 0.12 else z) - z0) for y, z in outline]
        last = i == len(outlines) - 1
        radii = [0.0] * len(points)
        radii[1] = 0.06 if last else 0.012
        top = next(k for k in range(2, len(points)) if points[k][1] + z0 > belt[i] + 0.1)
        radii[2:top] = [0.03] * (top - 2)
        if last:
            radii[top] = 0.05
        if i == 0:
            radii[0], radii[-1], radii[-2] = 0.05, 0.08, 0.08
        line = rounded(points, radii, step=0.05, closed=i == 0)
        lines.append(_line(f"door_{name}", face.path(line), closed=i == 0, both=both))
        if not both:        # a sliding door is on the right side only
            cut = lines[-1].cutter
            right = Mesh(tuple((-x, y, z) for x, y, z in cut.verts),
                         tuple(f[::-1] for f in cut.faces), cut.roles)
            lines[-1] = Line(lines[-1].name, [((-p[0], *p[1:]), (-n[0], *n[1:]))
                                              for p, n in lines[-1].path], right)
    return lines


def _mirrored(half: Sequence[Point2]) -> list[Point2]:
    """A line across the car from its left half, which starts at the left end."""
    return [*half, *((-a, b) for a, b in half[::-1] if a > 1e-9)]


def _onto(face: Face, p: Vec3) -> Point2:
    """Where a point near the shell is on the face."""
    q = sub(p, face.centre)
    return dot(q, face.ua), dot(q, face.ub)


def panel_side(lay: Layout, stations: Sequence[float]) -> list[Vec3]:
    """The side of the bonnet or the boot at these stations, on the left half."""
    one, two = (row_line(lay, j, stations) for j in (J_PANEL, J_PANEL + 1))
    return [tuple((p + q) / 2 for p, q in zip(a, b)) for a, b in zip(one, two)]


def bonnet_line(rays: RayMesh, lay: Layout, s_cowl: float, z_nose: float) -> Line:
    """Down one side of the bonnet from the cowl, across the nose at height `z_nose`, and
    back."""
    front = lay.front.y + 0.5 * lay.front.radius
    n = max(3, round((s_cowl - front) / 0.12))
    side = panel_side(lay, [s_cowl + (front - s_cowl) * k / n for k in range(n + 1)])
    ahead = Face(rays, (0.0, 0.0, z_nose), (0.0, 1.0, 0.0))
    nose = [ahead.at(side[-1][0] * (1 - k / 6), 0.0) for k in range(7)]
    side.append(nose.pop(0))
    face = Face(rays, (0.0, 0.5 * (s_cowl + front), side[0][2]), (0.0, 0.5, -1.0))
    half = [_onto(face, p) for p in (*side, *nose)]
    radii = [0.0] * len(half)
    radii[len(side) - 1] = 0.08
    line = rounded(half, radii, step=0.05, closed=False)
    return _line("bonnet", face.path(_mirrored(line)))


def rear_line(rays: RayMesh, lay: Layout, s_top: float, z_low: float, x_low: float,
              crosses: bool) -> Line:
    """Round the boot lid or the tailgate: across in front of it at station `s_top` (where it
    `crosses` the car: a pickup's tailgate starts at the bed), back along its sides and down
    the tail to `z_low`, the bumper's line, where it is `x_low` from the middle."""
    tail = lay.rear.y - 0.45 * lay.rear.radius
    n = max(3, round((tail - s_top) / 0.12))
    side = panel_side(lay, [s_top + (tail - s_top) * k / n for k in range(n + 1)])
    if not crosses:
        side = [(x_low, y, z) for _, y, z in side]
    face = Face(rays, (0.0, tail, side[-1][2]), (0.0, -1.0, -0.8))
    foot = _on_tail(rays, x_low, z_low)
    half = [_onto(face, p) for p in (*side, foot)]
    radii = [0.0] * len(half)
    radii[-2] = 0.04
    line = rounded(half, radii, step=0.04, closed=False)
    if not crosses:
        path = face.path(line)
        return _line("tailgate", path, both=True)
    lead = [_onto(face, p) for p in station_line(lay, s_top) if p[0] < side[0][0] - 0.02][::-1]
    whole = [*lead, *line]      # from the middle, along the front edge, to the foot
    corner = rounded(whole, [0.07 if k == len(lead) else 0.0 for k in range(len(whole))],
                     step=0.05, closed=False)
    return _line("rear", face.path(_mirrored(corner[::-1])))


def _on_tail(rays: RayMesh, x: float, z: float) -> Vec3:
    face = Face(rays, (0.0, 0.0, z), (0.0, -1.0, 0.0))
    return face.at(x, 0.0)


def level_path(points: Sequence[Vec3], y_arch: float) -> Path:
    """Points round one end of the car, each with its level normal out of the body."""
    path = []
    for i, p in enumerate(points):
        t = norm(sub(points[min(i + 1, len(points) - 1)], points[max(i - 1, 0)]))
        n = norm(cross(t, (0.0, 0.0, 1.0)))
        if dot(n, sub(p, (0.0, y_arch, p[2]))) < 0:
            n = tuple(-c for c in n)
        path.append((p, n))
    return path


def cross_x(path: Path, x: float) -> tuple[Vec3, Vec3]:
    """The place on a path where it crosses `x`."""
    for (p, n), (q, m) in zip(path, path[1:]):
        if min(p[0], q[0]) <= x <= max(p[0], q[0]) and p[0] != q[0]:
            t = (x - p[0]) / (q[0] - p[0])
            return lerp(p, q, t), norm(lerp(n, m, t))
    raise ValueError(f"the line does not cross x = {x}")


def bumper_line(rows: dict[int, list[Vec3]], front: bool, y_arch: float, reach: float) -> Line:
    """Over a bumper, from wheel arch to wheel arch, along the top of its ledge."""
    points = [p for p in rows[J_BUMPER_TOP + 1]
              if (p[1] < y_arch + reach if front else p[1] > y_arch - reach)]
    return _line("bumper_front" if front else "bumper_rear", level_path(points, y_arch))


def level_line(name: str, path: Path) -> Line:
    """A single line along a ready path."""
    return _line(name, path)


def filler_line(face: Face, y: float, z: float, half: float) -> Line:
    a, b = y - face.centre[1], z - face.centre[2]
    corners = [(a - half, b - half), (a + half, b - half), (a + half, b + half),
               (a - half, b + half)]
    return _line("fuel_filler", face.path(rounded(corners, 0.45 * half, step=0.03)), closed=True)

