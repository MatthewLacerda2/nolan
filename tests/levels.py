"""The levels of detail of an asset, held to what every family owes (core/levels.py). `levels_problem` takes
the meshes of a family that describes its geometry without Blender; `built_problem_of` has the tool build
and check any family's, inside Blender. Both give what is wrong, or None.

A family's own rules on its meshes, as that a cup stands on its saucer, are its own to hold at every level.
"""
from collections.abc import Collection, Mapping, Sequence

from core.levels import outline_problem, shown, solid_of
from core.light import light_problem, shaded
from core.mesh import Mesh, dot, face_normal, triangles
from core.rules import FLOOR, Side, box_of

GROUND = 1e-6           # how far under z = 0 a point may be, m
LEAST_WIDTH = 1e-6      # and how narrow a face, m

Placed = Mapping[str, tuple[Mesh, float]]       # an object's name -> its mesh, and how much higher it stands


def mesh_problem(mesh: Mesh) -> str | None:
    """Whether a mesh is closed, each piece of it wound right, with no face too narrow to have a direction."""
    runs = [e for f in mesh.faces for e in zip(f, (*f[1:], f[0]))]
    once = set(runs)
    if len(once) != len(runs) or any((b, a) not in once for a, b in once):
        return "not closed, or wound against itself"
    piece = list(range(len(mesh.verts)))

    def root(i: int) -> int:
        while piece[i] != i:
            piece[i] = i = piece[piece[i]]
        return i
    for a, b in runs:
        piece[root(a)] = root(b)
    volumes = {}
    for f in mesh.faces:
        n, at = face_normal(mesh, f), root(f[0])
        longest = max(sum((p - q) ** 2 for p, q in zip(mesh.verts[a], mesh.verts[b])) for a, b in zip(f, (*f[1:], f[0]))) ** 0.5
        if dot(n, n) ** 0.5 <= LEAST_WIDTH * longest:
            return f"a face without area at {mesh.verts[f[0]]}"
        away = tuple(p - q for p, q in zip(mesh.verts[f[0]], mesh.verts[at]))
        volumes[at] = volumes.get(at, 0.0) + dot(away, n)
    wrong = [i for i, volume in volumes.items() if volume <= 0.0]
    return f"inside out at {mesh.verts[wrong[0]]}" if wrong else None


def levels_problem(levels: Sequence[Placed], smooth: bool = True, relit: Collection[str] = (), by_area: bool = False,
                   sides: Collection[Side] = (FLOOR,), loose: bool = False) -> str | None:
    """What is wrong with the levels of an asset that keeps to the planes `sides`, the ground alone if not said, the finest first: a mesh of one,
    a level with more triangles than the last or as many as level 0, an object that has more, is new or whose origin moved, an outline that
    strays, a surface that catches the light another way (core/light.py), but for the objects `relit`, those of its `Validation.light`. The
    family shades `smooth`, its normals weighed by the angle or `by_area`, or it shades flat. `loose` is `outline_problem`'s, as its `Validation` has it.
    One that finds nothing more to leave out may have as many as the last: the tool then writes no copy of it."""
    has, solids, counts = {}, [], []
    for level, objects in enumerate(levels):
        for name, (mesh, up) in objects.items():
            problem = mesh_problem(mesh)
            low, high = box_of(mesh.verts)
            past = [side.rule for side in sides if side.beyond(tuple(c + up * (k == 2) for k, c in enumerate(low if side.way > 0 else high))) > GROUND]
            if not problem and past:
                problem = past[0]
            if not problem and level and name not in has:
                problem = "not in level 0"
            if not problem and level and abs(up - has[name][0][1]) > GROUND:
                problem = "another origin than at level 0"
            if problem:
                return f"{name} at level {level}: {problem}"
            has.setdefault(name, {})[level] = mesh, up
        now = [has[name][k] for name, k in shown(has, level).items()]
        count = sum(triangles(mesh) for mesh, _ in now)
        if level and (count > counts[-1] or count >= counts[0]):
            return f"level {level}: {count} triangles, and {counts} at the levels before it"
        for name, own in has.items():
            if level in own and level and triangles(own[level][0]) > min(triangles(mesh) for k, (mesh, _) in own.items() if k < level):
                return f"{name} at level {level}: {triangles(own[level][0])} triangles, more than at a level before it"
        counts.append(count)
        solids.append(solid_of(now))
    problem = outline_problem(solids, loose) or light_problem([{name: shaded(mesh, smooth, by_area) for name, (mesh, _) in own.items()} for own in levels], relit)
    return str(problem) if problem else None


def built_problem_of(*argv: str) -> str | None:
    """Why the tool refuses the asset of these arguments (a family and its options) at all of its levels:
    a rule broken, a sidecar that changes with the level, a level that is no coarser, or what `levels_problem` finds."""
    from tools import contract, generate        # which needs Blender
    found = contract.families()
    args = generate._parser(found).parse_args(list(argv))
    args.lod = list(range(len(contract.level_suggestions(found[args.family], args))))
    try:
        generate.build_asset(found[args.family], args)
    except generate.Refused as err:
        return str(err.problem)
    return None
