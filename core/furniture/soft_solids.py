"""The meshes of the soft parts (`soft.py`): a closed one for the cloth, first, then its piping and its buttons. Pure
Python. UVs are in metres, V along the cloth. Triangles go to the rim of a face, where the outline is soft; a blind face is
one polygon.

At a coarser level a cushion keeps its shape with fewer lines across it and fewer rings, its folds among what makes a difference; its piping,
its buttons and the pleats of a tufted panel go where they stand out by no more than the slack."""
import math
from collections.abc import Sequence
from dataclasses import replace

from core.mesh import Detail, Mesh, MeshBuilder, Vec2, Vec3, add, ellipse, outward, scale, sweep

from .coarser import SEAMS, cornered, eased, fewer_rings, kept_along, kept_grid, kept_round, sides_of
from .soft import ARC, SETTLE, Quilt, Soft, Wrap

FACE = (0.985, 0.95, 0.89, 0.80, 0.68, 0.53, 0.36, 0.18)       # the rings over a soft face, as shares of its rim
PLAIN = (0.96, 0.84, 0.62, 0.32)                                # and over one that hardly stands out
ROUNDS = 3              # steps round the edge of a cushion
STRAND = 0.009          # between two tufts of a fringe, m
BUTTON = (0.012, 0.0065)        # how large a button is, and how far it stands out, m
PROUD = 1.35            # how far piping stands out of its cushion / its radius
SNUG = 0.5              # how far what it lies on may leave it, about / its radius
PAIRED = 5.0            # and two are one where so many times the slack is more than that
TUFT = 6                # steps between two buttons, and over a channel


def soft_mesh(part: Soft, detail: Detail) -> list[Mesh]:
    body = _quilt(part, detail) if isinstance(part, Quilt) else _cushion(part, detail)
    out, slack = [body], detail.slack
    for seam in part.piped if PROUD * part.cord > slack else ():
        out.append(_cord(part, seam, detail))
    for u, v in (part.studs if isinstance(part, Quilt) else part.buttons) if BUTTON[1] > slack else ():
        out.append(_button(part, u, v, BUTTON[0], detail))
    if part.flange:
        out.append(_flange(part, detail))
    if part.fringe:
        out += _strands(part, detail)
    return _settled(out, part.floor) if part.floor is not None else out


def _settled(meshes: list[Mesh], floor: float) -> list[Mesh]:
    """What is under or just over the floor drawn up to lie on it: the lower, the flatter, and never quite level, so that no
    face loses its area. The lowest point is at the floor."""
    top = floor + SETTLE
    least = SETTLE * math.exp(min(0.0, (min(v[2] for m in meshes for v in m.verts) - top) / SETTLE))
    if least >= SETTLE:
        return meshes

    def settled(z: float) -> float:
        return z if z >= top else floor + (SETTLE * math.exp((z - top) / SETTLE) - least) * SETTLE / (SETTLE - least)
    return [replace(m, verts=tuple((x, y, settled(z)) for x, y, z in m.verts)) for m in meshes]


def _ways(outline: tuple[Vec2, ...]) -> list[Vec2]:
    """Outward, at each point of an outline."""
    out, n = [], len(outline)
    for k in range(n):
        (a, b), p, (c, d) = outline[k - 1], outline[k], outline[(k + 1) % n]
        one, two = math.dist((a, b), p), math.dist(p, (c, d))
        x, y = (p[1] - b) / one + (d - p[1]) / two, (a - p[0]) / one + (p[0] - c) / two
        size = max(1e-9, math.hypot(x, y))
        out.append((x / size, y / size))
    return out


def _inset(outline: tuple[Vec2, ...], by: float) -> list[Vec2]:
    """An outline drawn in by a distance, square to its sides."""
    out, n = [], len(outline)
    for (u, v), (a, b), k in zip(outline, _ways(outline), range(n)):
        c, d = outline[(k + 1) % n]
        size = math.dist((u, v), (c, d))
        reach = by / max(0.5, (a * (d - v) - b * (c - u)) / size)
        out.append((u - reach * a, v - reach * b))
    return out


def _wall(part: Soft, e: float) -> tuple[list[list[Vec3]], list[Vec2]]:
    """(the rings round it, from the underside up, the rim of its faces) of a cushion whose edges are rounded over `e`, in ROUNDS steps each."""
    outline, ways = part.outline, _ways(part.outline)
    inset = _inset(outline, 1.0)            # square to the sides, so further at a corner
    ins = [(u - x, v - y) for (u, v), (x, y) in zip(outline, inset)]
    rim = [(u - e * a, v - e * b) for (u, v), (a, b) in zip(outline, ins)]
    ends = [part.faces_at(u, v) for u, v in rim]

    def ring(drawn: float, up: float, off: float) -> list[Vec3]:
        """Round the wall, at a share of its height between its two rounded edges and `off` from that."""
        out = []
        for (u, v), way, corner, (low, high) in zip(outline, ways, ins, ends):
            w = low + e + up * (high - low - 2 * e) + off
            swell = part.bulge(way, up if 0 < up < 1 else 0.0)
            out.append(part.place(u + swell * way[0] - drawn * corner[0], v + swell * way[1] - drawn * corner[1], w))
        return out
    turns = [math.pi / 2 * i / ROUNDS for i in range(ROUNDS + 1)]
    walls = [ring(e * (1 - math.sin(a)), 0.0, -e * math.cos(a)) for a in turns]
    if part.full:
        walls += [ring(0.0, k / 4, 0.0) for k in (1, 2, 3)]
    walls += [ring(e * (1 - math.cos(a)), 1.0, e * math.sin(a)) for a in turns]
    return walls, rim


def _cushion(part: Soft, detail: Detail) -> Mesh:
    e = min(part.edge, 0.45 * part.thick)
    walls, rim = _wall(part, e)
    mb, uvs, outline = MeshBuilder(), [], part.outline
    grid, first, shares = part.grid, ARC // 2, {top: FACE if part.crown[top] > 0.012 or part.dents else PLAIN for top in (False, True)}
    if detail.slack:
        walls, outline, rim, grid, first, shares = _fewer(part, walls, e, rim, shares, detail)
    count = len(outline)
    walls = [mb.ring(some) for some in walls]
    around, up = [0.0], 0.0
    for p, q in zip(outline, (*outline[1:], outline[0])):
        around.append(around[-1] + math.dist(p, q))
    for one, two in zip(walls, walls[1:]):
        more = up + math.dist(mb.verts[one[0]], mb.verts[two[0]])
        for k in range(count):
            j = (k + 1) % count
            mb.face((one[k], one[j], two[j], two[k]), part.role)
            uvs.append(((around[k], up), (around[k + 1], up), (around[k + 1], more), (around[k], more)))
        up = more
    for border, top in ((walls[0], False), (walls[-1], True)):
        turn = 1 if top else -1
        if _side(top) in part.blind:
            mb.face(border[::turn], part.role)
            uvs.append(tuple(rim[::turn]))
            continue
        if grid:
            for ids, at in _patch(part, mb, border, rim, grid, first, top):
                mb.face(ids[::turn], part.role)
                uvs.append(at[::turn])
            continue
        loop, places = border, rim
        for s in (*shares[top], None):
            if s is None:
                middle = mb.vert(part.place(0.0, 0.0, part.faces_at(0.0, 0.0)[top]))
                for k in range(count):
                    j = (k + 1) % count
                    mb.face((loop[k], loop[j], middle)[::turn], part.role)
                    uvs.append((places[k], places[j], (0.0, 0.0))[::turn])
                break
            inner = [(u * s, v * s) for u, v in rim]
            ids = mb.ring([part.place(u, v, part.faces_at(u, v)[top]) for u, v in inner])
            for k in range(count):
                j = (k + 1) % count
                mb.face((loop[k], loop[j], ids[j], ids[k])[::turn], part.role)
                uvs.append((places[k], places[j], inner[j], inner[k])[::turn])
            loop, places = ids, inner
    # where its wall turns a corner the rounding on one side of that would bend the light of the other
    sharp = [(one[k], two[k]) for k in cornered([(*p, 0.0) for p in outline]) for one, two in zip(walls, walls[1:])] if detail.slack else ()
    return outward(replace(mb.mesh(), uvs=tuple(uvs), sharp=tuple(sharp)))


def _side(top: bool) -> str:
    return "top" if top else "under"


def _fewer(part: Soft, walls: list[list[Vec3]], e: float, rim: list[Vec2], shares: dict[bool, tuple[float, ...]], detail: Detail) -> tuple:
    """(the rings of its wall, its outline, its rim, the grid of its faces, where that starts, the rings over each face) of a cushion without
    the lines that make no difference. Its wall stands between two edges that go round over `e`: it stays upright. Piping lies half-way round
    an edge, so one that is cut flatter under it is cut less deep: else the piping would stand clear of it, over a dark groove."""
    seen = [top for top in (False, True) if _side(top) not in part.blind]

    def over(places: list[Vec2], top: bool) -> list[Vec3]:
        return [part.place(u, v, part.faces_at(u, v)[top]) for u, v in places]
    lines = [eased(line, SEAMS if part.grid else 1.0) for line in zip(*walls)]            # up the wall at each place of the outline, and on over its faces
    piped = PROUD * part.cord > detail.slack and part.piped
    if piped and SNUG * part.cord < detail.slack:           # as round at its corners as its piping, nearly
        for line, (u, v) in zip(lines, part.outline):
            line += eased([part.place(u, v, 0.0)], SNUG * part.cord / detail.slack)
    grid, first = part.grid, ARC // 2
    if grid:
        rows = _lattice(rim, grid, first)
        inner = [[(top, over([p for _, p in row], top)) for top in seen] for row in rows]
        (nu, nv), n = grid, len(rim)
        ring = [(first + k - nu) % n for k in range(n)]      # from the front left corner on
        lines = [lines[k] for k in ring]
        for k in range(nu + 1):
            lines[k] += eased([some[k] for row in inner for _, some in row])
        for r, row in enumerate(inner):
            lines[(nu + r) % n] += eased([p for _, some in row for p in some])
        keep, across = kept_grid(lines, nu, detail)
        columns, grid, first = [ring[k] for k in keep], (across, len(keep) // 2 - across), across
    else:
        for top in seen:
            for s in shares[top]:
                for line, p in zip(lines, eased(over([(u * s, v * s) for u, v in rim], top))):
                    line.append(p)
        columns = kept_round(lines, detail)
        middle = {top: [part.place(0.0, 0.0, part.faces_at(0.0, 0.0)[top])] * len(rim) for top in seen}
        shares = {top: tuple(shares[top][k - 1] for k in
                             kept_along([eased(over([(u * s, v * s) for u, v in rim], top)) for s in (1.0, *shares[top])] + [eased(middle[top])], detail)[1:-1]) for top in seen}
    upper = len(walls) - 1 - ROUNDS
    left = kept_along(walls, detail, (ROUNDS, upper))
    if piped:
        within = _half_way([math.pi / 2 * (k - upper) / ROUNDS for k in left if k >= upper])       # its two edges are cut alike, or near enough
        walls, rim = _wall(part, e * _half_way([math.pi / 2 * k / ROUNDS for k in range(ROUNDS + 1)]) / within)
    walls = [walls[k] for k in left]
    return [[some[c] for c in columns] for some in walls], [part.outline[c] for c in columns], [rim[c] for c in columns], grid, first, shares


def _half_way(turns: Sequence[float]) -> float:
    """How far in from a sharp corner, from both its sides, an edge runs half-way round that is rounded in these turns, 0 to a quarter, as a share
    of its radius."""
    ends = [(1 - math.cos(a), 1 - math.sin(a)) for a in turns]
    (x, y), (p, q) = next((one, two) for one, two in zip(ends, ends[1:]) if one[0] <= one[1] and two[0] >= two[1])
    return x + (p - x) * (y - x) / (y - x + p - q)


def _lattice(rim: list[Vec2], grid: tuple[int, int], first: int) -> list[list[tuple[int | None, Vec2]]]:
    """(which of the rim's points it is, its place) of each point of a grid within a rim, row by row from the front left: each inner
    point is as far along as its row and its column are at the sides. `first` is the front right corner's."""
    nu, nv = grid
    n = len(rim)

    def edge(k: int) -> tuple[int, Vec2]:
        return (first + k) % n, rim[(first + k) % n]
    right = [edge(k) for k in range(nv + 1)]
    back = [edge(nv + nu - k) for k in range(nu + 1)]           # from the left
    left = [edge(2 * nv + nu - k) for k in range(nv + 1)]
    front = [edge(2 * nv + nu + k) for k in range(nu + 1)]
    corners = (front[0][1], front[-1][1], back[-1][1], back[0][1])
    rows = []
    for j in range(nv + 1):
        row = [left[j]]
        for i in range(1, nu):
            if j in (0, nv):
                row.append(front[i] if j == 0 else back[i])
                continue
            (s0, s1), (t0, t1) = ([(p[1][0] - q[0][1][0]) / (q[-1][1][0] - q[0][1][0]) for p, q in ((front[i], front), (back[i], back))],
                                  [(p[1][1] - q[0][1][1]) / (q[-1][1][1] - q[0][1][1]) for p, q in ((left[j], left), (right[j], right))])
            s, t = (s0 + s1) / 2, (t0 + t1) / 2
            u, v = ((1 - t) * front[i][1][c] + t * back[i][1][c] + (1 - s) * left[j][1][c] + s * right[j][1][c]
                    - ((1 - s) * (1 - t) * corners[0][c] + s * (1 - t) * corners[1][c] + s * t * corners[2][c] + (1 - s) * t * corners[3][c])
                    for c in (0, 1))
            row.append((None, (u, v)))
        rows.append([*row, right[j]])
    return rows


def _patch(part: Soft, mb: MeshBuilder, border: list[int], rim: list[Vec2], grid: tuple[int, int], first: int, top: bool):
    """(corners, places) of the faces of a grid within a border."""
    rows = [[(mb.vert(part.place(*p, part.faces_at(*p)[top])) if k is None else border[k], p) for k, p in row] for row in _lattice(rim, grid, first)]
    for low, high in zip(rows, rows[1:]):
        for i in range(grid[0]):
            yield tuple(zip(low[i], low[i + 1], high[i + 1], high[i]))


def _cord(part: Soft, seam: str, detail: Detail) -> Mesh:
    """Piping: a cord round a seam, half out of it."""
    ways, e = _ways(part.outline), min(part.edge, 0.45 * part.thick)
    path, ups = [], []
    for (u, v), (a, b) in zip(part.outline, ways):
        low, high = part.faces_at(u - e * a, v - e * b)
        w = (low + high) / 2 if seam == "middle" else high - 0.3 * e if seam == "top" else low + 0.3 * e
        out = (0.35 * part.cord if seam == "middle" else -0.3 * e)
        path.append(part.place(u + out * a, v + out * b, w))
        ups.append(part.normal)
    sides = 5
    section = ellipse(part.cord, part.cord, sides)
    cord = sweep(path, section, ups, f"{part.role} 2", closed=True)
    if not detail.slack:
        return cord
    rings = [cord.verts[i:i + sides] for i in range(0, len(cord.verts), sides)]
    beside = {(k + d) % len(path) for k in cornered(path) for d in (-1, 0, 1)}      # it is pinched where it turns a corner, and no further
    keep = kept_round(rings, detail.at_most(0.25 * part.cord), beside)
    return fewer_rings(cord, section, path, keep, True)


def _seam(part: Soft) -> list[tuple[Vec2, Vec2, float]]:
    """(place, way out, height) at each point of its middle seam."""
    return [((u, v), way, sum(part.faces_at(u, v)) / 2) for (u, v), way in zip(part.outline, _ways(part.outline))]


def _flange(part: Soft, detail: Detail) -> Mesh:
    """A flat hem round the seam, wavy at its edge: a ring of cloth with two faces."""
    mb, uvs, t, rings = MeshBuilder(), [], 0.0022, []
    seam = _seam(part)
    n = len(seam)
    for share, up in ((-0.15, -t), (0.5, -t), (1.0, -t), (1.0, t), (0.5, t), (-0.15, t)):
        ring = []
        for k, ((u, v), (a, b), w) in enumerate(seam):
            wave = 0.10 * part.flange * max(0.0, share) * (math.sin(2 * math.pi * 7 * k / n) + math.sin(2 * math.pi * 4 * k / n + 1.0))
            ring.append(part.place(u + share * part.flange * a, v + share * part.flange * b, w + up + wave))
        rings.append(ring)
    keep = kept_round(list(zip(*rings)), detail)
    rings, n = [mb.ring([ring[k] for k in keep]) for ring in rings], len(keep)
    for one, two in zip(rings, [*rings[1:], rings[0]]):
        for k in range(n):
            face = (one[k], one[(k + 1) % n], two[(k + 1) % n], two[k])
            mb.face(face, part.role)
            uvs.append(tuple(_flat(part, mb.verts[i]) for i in face))
    return outward(replace(mb.mesh(), uvs=tuple(uvs)))


def _strands(part: Soft, detail: Detail) -> list[Mesh]:
    """A fringe: tufts of yarn side by side out of the seam, no two quite as long, their ends hanging a little. At a coarser level they are
    straight, and in time two and two are one as wide as both, but at the corners, where they stand apart."""
    out, seam, walk = [], _seam(part), 0.0
    k = 0
    for ((u, v), (a, b), w), ((u1, v1), (a1, b1), w1) in zip(seam, [*seam[1:], seam[0]]):
        length = math.dist((u, v), (u1, v1))
        straight = PAIRED * detail.slack > STRAND and a * a1 + b * b1 > 0.98
        while k * STRAND < walk + length:
            paired = straight and (k + 1) * STRAND < walk + length
            t = ((k + 0.5 * paired) * STRAND - walk) / length        # a pair is midway between its two
            p, way = (u + (u1 - u) * t, v + (v1 - v) * t), (a + (a1 - a) * t, b + (b1 - b) * t)
            size = math.hypot(*way)
            way, mid = (way[0] / size, way[1] / size), w + (w1 - w) * t
            long = part.fringe * max(0.88 + 0.12 * math.sin(2.4 * i) for i in range(k, k + 1 + paired))
            skew, hang = 0.10 * math.sin(1.7 * k), 0.12 * math.sin(3.1 * k)
            path = [part.place(p[0] + way[0] * long * s - way[1] * long * s * skew, p[1] + way[1] * long * s + way[0] * long * s * skew,
                               mid + long * hang * s * s) for s in ((-0.1, 1.0) if detail.slack else (-0.1, 0.5, 1.0))]
            one = 0.44 * STRAND
            half = one + STRAND / 2 if paired else one
            grow = tuple((half - one * (1.0 - g)) / half for g in (0.8, 0.75)) if detail.slack else (0.8, 1.0, 0.75)       # a pair is drawn in by as much as one
            section = [(-half, -0.0016), (half, -0.0016), (half, 0.0016), (-half, 0.0016)]
            out.append(sweep(path, section, [part.normal] * len(path), f"{part.role} 2", grow=grow))
            k += 2 if paired else 1
        walk += length
    return out


def _button(part: Soft, u: float, v: float, radius: float, detail: Detail) -> Mesh:
    """A flat dome on the top."""
    n, w = max(6, sides_of(radius, 8, detail)), part.faces_at(u, v)[1]
    mb = MeshBuilder()
    rings = [mb.ring([part.place(u + r * math.cos(2 * math.pi * k / n), v + r * math.sin(2 * math.pi * k / n), w + h) for k in range(n)])
             for r, h in ((0.7 * radius, -0.004), (radius, 0.002), (0.72 * radius, BUTTON[1]))]
    mb.face(rings[0][::-1], f"{part.role} 2")
    for one, two in zip(rings, rings[1:]):
        mb.band(one, two, f"{part.role} 2")
    mb.face(rings[-1], f"{part.role} 2")
    mesh = mb.mesh()
    return outward(replace(mesh, uvs=tuple(tuple(_flat(part, mesh.verts[i]) for i in f) for f in mesh.faces)))


def _flat(part: Soft, p: Vec3) -> Vec2:
    d = tuple(a - b for a, b in zip(p, part.origin))
    return sum(a * b for a, b in zip(d, part.x)), sum(a * b for a, b in zip(d, part.y))


def _quilt(part: Quilt, detail: Detail) -> Mesh:
    """A grid that has a line along every pleat, so that each is a sharp valley."""
    (hu, hv), n = part.half, detail.steps(TUFT)
    tufts = part.pattern == "tufts"

    def cuts(half: float, step: float, off: float = 0.0) -> list[tuple[float, int | None]]:
        """Places across it and which line of the pattern each is, the first of which is `off` below the middle; the ones by the rim
        are of none."""
        most = int((half + off) / step) + 1
        inner = [(k * step - off, k) for k in range(-most, most + 1) if abs(k * step - off) <= half - 0.02 + 1e-9]
        low, high = ([half, half - 0.004, *([half - 0.016] if half - 0.016 > reach + 0.006 else [])] for reach in (-inner[0][0], inner[-1][0]))
        return [(-c, None) for c in low] + inner + [(c, None) for c in high[::-1]]
    us = cuts(hu, part.pitch[0] / n)
    vs = cuts(hv, part.pitch[1] / n, part.shift * part.pitch[1]) if tufts else cuts(hv, 0.08)
    mb, uvs = MeshBuilder(), []
    high = [[part.place(u, v, part.faces_at(u, v)[1]) for u, _ in us] for v, _ in vs]
    if detail.slack:            # every line of a pattern of tufts stays
        rows, columns = (kept_along(lines, detail, [i for i, (_, k) in enumerate(cut) if tufts and k is not None])
                         for lines, cut in ((high, vs), (list(zip(*high)), us)))
        us, vs, high = [us[i] for i in columns], [vs[j] for j in rows], [[high[j][i] for i in columns] for j in rows]
    top = [mb.ring(row) for row in high]
    # At a coarser level the padding rises from its pleats too flat to shade hard by the angle, so they are told: those between the buttons, and those
    # that run straight on from an outer one to the edge, where the grid has a line along them.
    pleats = []
    for j in range(len(vs) - 1):
        for i in range(len(us) - 1):
            a, b, c, d = top[j][i], top[j][i + 1], top[j + 1][i + 1], top[j + 1][i]
            pa, pb, pc, pd = ((us[x][0], vs[y][0]) for x, y in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)))
            ku, kv = us[i][1], vs[j][1]
            if tufts and ku is not None and part.pleated(pa, pd):
                pleats.append((a, d))
            if not tufts or ku is None or kv is None:
                mb.face((a, b, c, d), part.role)
                uvs.append((pa, pb, pc, pd))
            elif (ku - kv) % n == 0 or (ku + kv + 1) % n and (ku + kv) % 2:
                pleats += [(a, c)] if part.pleated(pa, pc) else []
                for face, at in (((a, b, c), (pa, pb, pc)), ((a, c, d), (pa, pc, pd))):
                    mb.face(face, part.role)
                    uvs.append(at)
            else:
                pleats += [(b, d)] if part.pleated(pb, pd) else []
                for face, at in (((a, b, d), (pa, pb, pd)), ((b, c, d), (pb, pc, pd))):
                    mb.face(face, part.role)
                    uvs.append(at)
    rows, cols = len(vs) - 1, len(us) - 1
    border = [(j, i) for i, j in [(i, 0) for i in range(cols)]] + [(j, cols) for j in range(rows)]
    border += [(rows, i) for i in range(cols, 0, -1)] + [(j, 0) for j in range(rows, 0, -1)]
    upper = [top[j][i] for j, i in border]
    places = [(us[i][0], vs[j][0]) for j, i in border]
    lower = mb.ring([part.place(u, v, 0.0) for u, v in places])
    for k in range(len(border)):
        m = (k + 1) % len(border)
        mb.face((lower[k], lower[m], upper[m], upper[k]), part.role)
        uvs.append((places[k], places[m], *(add((*p, 0.0), (0.0, part.thick, 0.0))[:2] for p in (places[m], places[k]))))
    mb.face(lower[::-1], part.role)
    uvs.append(tuple(places[::-1]))
    if not tufts:
        pleats = [(one[i], two[i]) for i, (_, k) in enumerate(us) if k is not None and k % n == n // 2 for one, two in zip(top, top[1:])]
    return outward(replace(mb.mesh(), uvs=tuple(uvs), sharp=tuple(pleats) if detail.slack else ()))


def wrap_mesh(part: Wrap, detail: Detail) -> list[Mesh]:
    """Sections across the line, from the foot of its left side over the top to the foot of the right one."""
    r, n = part.thick / 2, 4
    stations = [(p, way, top, 1.0, flute) for p, way, top, flute in
                zip(part.line, part.ways, part.tops, part.flutes or (0.0,) * len(part.line))]
    if part.round and not part.closed:      # its ends rounded over: each a few narrower sections past the last point
        turns = [math.pi / 2 * i / n for i in range(n, 0, -1)]
        for at, sign in ((0, -1), (-1, 1)):
            (x, y), (a, b), top, _, flute = stations[at]
            more = [((x - sign * b * r * 0.8 * math.sin(t), y + sign * a * r * 0.8 * math.sin(t)), (a, b),
                     top - 0.35 * r * (1 - math.cos(t)), 0.12 + 0.88 * math.cos(t), flute * math.cos(t)) for t in turns]
            stations = [*more, *stations] if at == 0 else [*stations, *more[::-1]]
    heights = (0.0, 0.3, 0.65, 1.0) if part.round else (0.0, 0.5, 1.0)
    arc = [math.pi * k / (2 * n) for k in range(1, 2 * n)] if part.round else []
    mb, uvs, rings, walk = MeshBuilder(), [], [], [0.0]
    for (x, y), (a, b), top, size, flute in stations:
        half, shoulder = r * size, top - (0.75 * r * size if part.round else 0.0)

        def at(off: float, z: float) -> Vec3:
            off += part.rake * (z - part.low)
            return (x + a * off, y + b * off, z)
        swell = [part.full * 4 * t * (1 - t) * size for t in heights]
        ring = [at(-half - s - flute * min(1.0, 3 * t + 0.2) * (1 - 0.4 * t), part.low + (shoulder - part.low) * t) for t, s in zip(heights, swell)]
        lift = flute * 0.6
        ring += [at(-half * math.cos(t) - lift * max(0.0, math.cos(t)), shoulder + (top - shoulder) * math.sin(t)) for t in arc]
        ring += [at(half + s, part.low + (shoulder - part.low) * t) for t, s in zip(heights[::-1], swell[::-1])]
        rings.append(ring)
    if detail.slack:
        around = kept_along(list(zip(*rings)), detail)
        rings = [[ring[k] for k in around] for ring in rings]
        rings = [rings[k] for k in (kept_round if part.closed else kept_along)(rings, detail)]
    rings = [mb.ring(ring) for ring in rings]
    count = len(rings[0])
    pairs = list(zip(rings, [*rings[1:], rings[0]] if part.closed else rings[1:]))
    for one, two in pairs:
        walk.append(walk[-1] + math.dist(mb.verts[one[0]], mb.verts[two[0]]))
    round_ = [0.0]
    middle = rings[len(rings) // 2]
    for i, j in zip(middle, (*middle[1:], middle[0])):
        round_.append(round_[-1] + math.dist(mb.verts[i], mb.verts[j]))
    for s, (one, two) in enumerate(pairs):
        for k in range(count):
            j = (k + 1) % count
            mb.face((one[k], two[k], two[j], one[j]), part.role)
            uvs.append(((walk[s], round_[k]), (walk[s + 1], round_[k]), (walk[s + 1], round_[k + 1]), (walk[s], round_[k + 1])))
    if not part.closed:
        for cap in (rings[0], rings[-1][::-1]):
            mb.face(cap, part.role)
            uvs.append(tuple((scale(mb.verts[i], 1.0)[0], mb.verts[i][2]) for i in cap))
    return [outward(replace(mb.mesh(), uvs=tuple(uvs)))]
