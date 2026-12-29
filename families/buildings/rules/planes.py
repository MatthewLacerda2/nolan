"""The rule on two faces in one plane, for every style, and outlines seen from above."""
from core.rules import Problem

from .lot import EPS, cross


def edges(outline):
    """Its sides, as pairs of points."""
    return list(zip(outline, outline[1:] + outline[:1]))


def outline_area(outline):
    return sum(a[0] * b[1] - a[1] * b[0] for a, b in edges(outline)) / 2


# a side of a box: its normal, and its corners as (0 low or 1 high along X, Y, Z)
_SIDES = {"-z": ((0.0, 0.0, -1.0), ((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0))),
          "+z": ((0.0, 0.0, 1.0), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))),
          "-y": ((0.0, -1.0, 0.0), ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1))),
          "+x": ((1.0, 0.0, 0.0), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1))),
          "+y": ((0.0, 1.0, 0.0), ((1, 1, 0), (0, 1, 0), (0, 1, 1), (1, 1, 1))),
          "-x": ((-1.0, 0.0, 0.0), ((0, 1, 0), (0, 0, 0), (0, 0, 1), (0, 1, 1)))}


def _faces(plan, tags):
    """(role, corners) of every face of a plan's tiers, quads and solids, a tier's top as the roof; with `tags`, the tags
    of the quads and solids for their roles."""
    for t in plan.tiers:
        for a, b in edges(t.outline):
            yield t.role, ((*a, t.lo[2]), (*b, t.lo[2]), (*b, t.hi[2]), (*a, t.hi[2]))
        if not t.slope:
            yield "roof", tuple((*p, t.hi[2]) for p in t.outline)
        yield t.role, tuple((*p, t.lo[2]) for p in reversed(t.outline))
    for q in plan.quads:
        yield q.tag if tags else q.role, q.pts
    for solid in plan.solids:
        for role, face in zip(solid.mesh.roles, solid.mesh.faces):
            yield solid.tag if tags else role, tuple(solid.mesh.verts[i] for i in face)


def _area_vector(pts):
    """The normal of a flat outline, as long as its area."""
    x = y = z = 0.0
    for a, b in edges(tuple(pts)):
        x += (a[1] - b[1]) * (a[2] + b[2]) / 2
        y += (a[2] - b[2]) * (a[0] + b[0]) / 2
        z += (a[0] - b[0]) * (a[1] + b[1]) / 2
    return x, y, z


def _shared_area(subject, clip):
    """Area common to a polygon and a convex one, both flat and counter-clockwise."""
    for (ax, ay), (bx, by) in edges(clip):
        out = []
        side = [(bx - ax) * (y - ay) - (by - ay) * (x - ax) for x, y in subject]
        for i, p in enumerate(subject):
            j = i - 1
            if side[i] * side[j] < 0:
                t = side[j] / (side[j] - side[i])
                q = subject[j]
                out.append((q[0] + t * (p[0] - q[0]), q[1] + t * (p[1] - q[1])))
            if side[i] >= 0:
                out.append(p)
        subject = out
        if len(subject) < 3:
            return 0.0
    return outline_area(subject)


def plane_problem(plan, alike=False):
    """Two faces of different materials in one plane, facing the same way, that overlap: they
    would flicker. Or None. With `alike`, two of one material as well, named by the tags of their
    parts: one renderer shadows them black, another may flicker."""
    floors = {0.0, *(p.position[2] for p in plan.rooftop)}      # the ground, and the roof that parts stand on
    planes = {}         # (normal, offset) -> role -> its faces there: corners, or a side of a box
    for b in plan.parts:
        for side in b.faces or _SIDES:
            axis = "xyz".index(side[1])
            offset = b.hi[axis] if side[0] == "+" else -b.lo[axis]
            planes.setdefault((*_SIDES[side][0], round(offset, 3) + 0.0), {}).setdefault(
                (b.tag or "window") if alike else b.role, []).append(
                (side, b.lo, b.hi))
    for role, pts in _faces(plan, alike):
        if len(pts) == 4:
            a, b, c, d = pts
            n = cross(c[0] - a[0], c[1] - a[1], c[2] - a[2], d[0] - b[0], d[1] - b[1], d[2] - b[2])
        else:               # any other flat outline
            n = _area_vector(pts)
        size = (n[0] ** 2 + n[1] ** 2 + n[2] ** 2) ** 0.5
        if size < 1e-6:
            continue
        n = [x / size for x in n]
        p = pts[0]
        key = (*(round(x, 3) + 0.0 for x in n), round(p[0] * n[0] + p[1] * n[1] + p[2] * n[2], 3) + 0.0)
        planes.setdefault(key, {}).setdefault(role, []).append(pts)
    for (nx, ny, nz, offset), roles in planes.items():
        if (len(roles) < 2 and not alike) or (nz < -0.5 and any(abs(offset + z) < 1e-3 for z in floors)):      # an underside
            continue
        k = max(range(3), key=lambda i: abs((nx, ny, nz)[i]))
        i, j = ((1, 2), (2, 0), (0, 1))[k]
        flip = (nx, ny, nz)[k] < 0
        flat = []
        for role, polygons in roles.items():
            for pts in polygons:
                if isinstance(pts[0], str):
                    side, *ends = pts
                    pts = [(ends[a][0], ends[b][1], ends[c][2]) for a, b, c in _SIDES[side][1]]
                f = [(p[i], p[j]) for p in (reversed(pts) if flip else pts)]
                us, vs = [p[0] for p in f], [p[1] for p in f]
                flat.append((min(us), max(us), min(vs), max(vs), role, f))
        flat.sort(key=lambda f: f[:4])
        for m, a in enumerate(flat):
            for b in flat[m + 1:]:
                if b[0] >= a[1] - 1e-4:
                    break
                if (a[4] == b[4] and not alike) or b[2] >= a[3] - 1e-4 or a[2] >= b[3] - 1e-4:
                    continue
                subject, clip = (a[5], b[5]) if len(a[5]) > 4 else (b[5], a[5])
                area = _shared_area(subject, clip)
                if area > 1e-4:
                    return Problem(a[4], "shares a plane with another " + ("face" if alike else "material"),
                                   f"{b[4]}, {area:.4f} m2 of {(nx, ny, nz, offset)} near "
                                   f"{max(a[0], b[0]):.3f}, {max(a[2], b[2]):.3f}")
    return None
