"""The levels of detail of the trees and palms, without Blender: every level is whole, coarser, and the same tree in the picture.

    make test-pure T=tests/pure_trees_levels.py

`levels_problem` (tests/levels.py) is for closed meshes, which neither wood nor leaves are; what it holds is held here, and by the
tool itself in tests/test_trees.py. That a crown at one level stands on the wood at another is in tests/pure_trees_meeting.py.
"""
import unittest
from collections import Counter
from dataclasses import replace

from core.levels import LEVELS, detail_at, outline_problem, solid_of
from core.light import light_problem, shaded
from core.mesh import Mesh, face_normal, dot, triangles
from core.vegetation.coarser import coarser, kept
from core.vegetation.cover import cover_problem, tint
from core.vegetation.leaf import COARSER, SHAPES
from core.vegetation.wood import wood_mesh
from families.trees.kinds import KINDS
from families.trees.palms.kinds import PALMS
from families.trees.recipes import recipe_of, spec_of
from tests.sweep import sweep_problems

ALL = range(len(LEVELS))
THICK = 3.0             # wood of so many times the slack across, half of it, shows how it is lit: six points of the picture or more
SHARES = {1: 0.65, 2: 0.32}     # the most of level 0's triangles that the wood, or the leaves, of any one tree has: a third and a tenth are the
#                         aim for all of it. A date palm's trunk keeps its diamonds at level 1, which are several points of the picture wide
TINT = 0.01             # the mean colour of the leaves stays this near, of 0 to 1
NARROW = 1e-6           # a face is wider than this, m


def _plan(run: dict):
    run = dict(run)
    kind = run.pop("kind")
    return recipe_of(kind).plan(spec_of(kind, **run))


def _runs() -> list[dict]:
    """Every form of a tree at its thinnest trunk, bare and in leaf, one thick one, and a park's; every way a palm holds dead fronds,
    the shortest and the tallest, with fruit where it has one. Not every seed that level 0's sweep has: a level takes no choice of its own."""
    runs = []
    for kind, species in KINDS.items():
        thin, thick = species.dbh
        for k, form in enumerate(species.forms):
            runs += [{"kind": kind, "seed": k, "form": form, "dbh": thin, "season": season} for season in ("summer", "winter")]
        middle = thin + 0.35 * (thick - thin)
        runs += [{"kind": kind, "seed": 11, "dbh": middle, "site": "park", "season": "autumn"},
                 {"kind": kind, "seed": 12, "dbh": middle if kind == "american_elm" else thick, "season": "winter"}]
    for kind, palm in PALMS.items():
        for k, dead in enumerate(palm.dead):
            runs += [{"kind": kind, "seed": k + 7 * tall, "dead": dead, "height": palm.trunk.height[tall], "fruit": True if palm.fruit else None}
                     for tall in (0, 1)]
        runs += [{"kind": kind, "seed": seed} for seed in (20, 21)]
    return runs


def _broken(mesh: Mesh, colors: list) -> str | None:
    """What is wrong with one mesh by itself."""
    if len(mesh.verts) % len(colors) or any(not 0.0 <= c <= 1.0 for rgb in colors for c in rgb):
        return "a colour is missing, or is none"
    if any(len(uv) != len(face) for uv, face in zip(mesh.uvs, mesh.faces, strict=True)):
        return "a corner without a UV"
    for face in mesh.faces:
        longest = max(sum((p - q) ** 2 for p, q in zip(mesh.verts[a], mesh.verts[b])) for a, b in zip(face, (*face[1:], face[0]))) ** 0.5
        n = face_normal(mesh, face)
        if dot(n, n) ** 0.5 <= NARROW * longest:
            return f"a face without area at {mesh.verts[face[0]]}"
    if max(Counter(pair for f in mesh.faces for pair in zip(f, (*f[1:], f[0]))).values()) > 1:
        return "neighbours wound against each other"
    if {i for face in mesh.faces for i in face} != set(range(len(mesh.verts))):
        return "a point on no face"
    return None


def _problem(run: dict) -> str | None:
    """What is wrong with the levels of one tree."""
    plan = _plan(run)
    woods, crowns = [plan.wood(level)[:2] for level in ALL], [plan.foliage(level) for level in ALL] if plan.leaves else []
    for level in ALL:
        for name, own in (("wood", woods), ("leaves", crowns)):
            if own and (problem := _broken(*own[level])):
                return f"{name} at level {level}: {problem}"
            if own and level and triangles(own[level][0]) > SHARES[level] * triangles(own[0][0]) and not (plan.spec.kind == "date_palm" and own is woods):
                return f"{name} at level {level}: {triangles(own[level][0])} triangles of {triangles(own[0][0])}"
        if min(z for _, _, z in woods[level][0].verts) != 0.0 or crowns and min(z for _, _, z in crowns[level][0].verts) < 0.0:
            return f"level {level} does not stand on the ground"
    solids = [solid_of([(own[level][0], 0.0) for own in (woods, crowns) if own]) for level in ALL]
    if problem := outline_problem(solids, loose=True) or cover_problem(solids):
        return str(problem)
    tints = [tint(*crown)[0] for crown in crowns]
    for level, own in enumerate(tints):
        if max(abs(a - b) for a, b in zip(own, tints[0])) > TINT:
            return f"level {level}: its leaves are {own}, not {tints[0]}"
    return _light_problem(plan)


def _light_problem(plan) -> str | None:
    """How the wood is lit that is thick enough to show it: a palm's trunk, or a tree's trunk and its heavy limbs. The tool leaves out
    a tree's (`LIGHT`, families/trees/__init__.py), as it cannot tell it from the twigs'."""
    if plan.spec.kind in PALMS:
        return str(light_problem([{"Bark": shaded(plan.wood(level)[0])} for level in ALL]) or "") or None
    size = max(plan.dims.height, plan.dims.crown_width)
    for level in ALL[1:]:
        detail = detail_at(level, size)
        thin = {k for k, branch in enumerate(plan.branches) if branch.radii[0] < THICK * detail.slack}
        if len(thin) == len(plan.branches):
            continue
        fine, coarse = ({"Bark": shaded(wood_mesh(plan.branches, plan.frame.root, own, thin)[0])} for own in (detail_at(0, size), detail))
        if problem := light_problem([fine, *[{}] * (level - 1), coarse]):
            return str(problem)
    return None


class LevelTests(unittest.TestCase):
    def test_every_level_of_a_tree_in_leaf_is_whole_and_as_full(self):
        self._sweep([run for run in self._trees() if run["season"] != "winter"])

    def test_every_level_of_a_bare_tree_is_whole_and_as_full(self):
        self._sweep([run for run in self._trees() if run["season"] == "winter"])

    @staticmethod
    def _trees() -> list[dict]:
        """But for the elms, which take as long as all the others."""
        return [run for run in _runs() if run["kind"] in KINDS and run["kind"] != "american_elm"]

    def test_every_level_of_an_elm_is_whole_and_as_full(self):
        self._sweep([run for run in _runs() if run["kind"] == "american_elm"])

    def test_every_level_of_a_palm_is_whole_and_as_full(self):
        self._sweep([run for run in _runs() if run["kind"] in PALMS])

    def _sweep(self, runs: list[dict]) -> None:
        found = sweep_problems(_problem, runs, chunk=1)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: " + "\n".join(map(str, found[:8])))


class CoarserTests(unittest.TestCase):
    def test_a_coarser_level_keeps_some_of_what_the_finer_one_does(self):
        for shape, levels in COARSER.items():
            for count in (1, 2, 7, 1000):
                one, two = (kept(count, share) for _, share in levels)
                self.assertLessEqual(set(two), set(one), shape)
                self.assertTrue(two)
        gaps = [b - a for a, b in zip(kept(1000, 0.2), kept(1000, 0.2)[1:])]
        self.assertLessEqual(max(gaps), 8)          # evenly, never a run of a twig's leaves
        self.assertAlmostEqual(len(kept(1000, 0.2)), 200, delta=3)

    def test_the_leaves_left_have_the_area_of_all_and_stay_where_they_were(self):
        plan = _plan({"kind": "ginkgo", "seed": 2, "dbh": 0.25})
        full = sum(leaf.width ** 2 for leaf in plan.leaves) * SHAPES["fan"].area
        for level in (1, 2):
            some, shape = coarser(plan.leaves, SHAPES["fan"], COARSER["fan"], level)
            self.assertAlmostEqual(sum(leaf.width ** 2 for leaf in some) * shape.area / full, 1.0, places=9)
            old = {(leaf.branch, leaf.tone, leaf.foot): leaf for leaf in plan.leaves}
            for leaf in some[:200]:
                self.assertLess(max(abs(a - b) for a, b in zip(_middle(leaf, shape), _middle(old[leaf.branch, leaf.tone, leaf.foot], SHAPES["fan"]))), 1e-9)


class CoverTests(unittest.TestCase):
    """The measure flags what a crown must not become."""

    def _rule(self, change) -> str | None:
        plan = _plan({"kind": "london_plane", "seed": 1, "dbh": 0.35})
        one = [solid_of([(plan.wood()[0], 0.0), (own.foliage()[0], 0.0)]) for own in (plan, replace(plan, leaves=tuple(change(plan.leaves))))]
        problem = cover_problem(one)
        return problem and problem.rule

    def test_the_same_crown_passes(self):
        self.assertIsNone(self._rule(lambda leaves: leaves))

    def test_leaves_merely_thinned_out_are_flagged(self):
        self.assertEqual(self._rule(lambda leaves: leaves[::3]), "covers another part of the picture")

    def test_larger_leaves_on_one_side_alone_are_flagged(self):
        """As full in all, and bare on the other."""
        self.assertIsNotNone(self._rule(lambda leaves: [leaf._replace(width=(1.4 if leaf.base[0] + leaf.base[1] > 0 else 0.4) * leaf.width) for leaf in leaves]))


def _middle(leaf, shape) -> tuple:
    x, y, z = (c * leaf.width for c in shape.middle)
    (a, b, c), (d, e, f) = leaf.along, leaf.face
    across = b * f - c * e, c * d - a * f, a * e - b * d
    return tuple(p + x * u + y * v + z * w for p, u, v, w in zip(leaf.base, across, leaf.along, leaf.face))


if __name__ == "__main__":
    unittest.main()
