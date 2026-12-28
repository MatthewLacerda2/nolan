"""Where a tree's leaves meet its wood, without Blender: a crown at each level of detail on the wood at each other, as rusty switches
the two objects each by its own size (the README's *Levels of detail in a family*, step 5).

    make test-pure T=tests/pure_trees_meeting.py
"""
import math
import unittest
from collections.abc import Collection
from dataclasses import replace

from core.levels import detail_at
from core.light import _mixed, _nearest
from core.mesh import Detail, Mesh, Vec3, add, cross, lerp, scale
from core.rays import LOOKS, RayMesh
from core.vegetation.branches import TWIG
from core.vegetation.coarser import STUB, coarser, hidden
from core.vegetation.leaf import COARSER, SHAPES, Leaf, Shape
from core.vegetation.wood import APART, wood_mesh
from families.trees.kinds import KINDS
from families.trees.palms.kinds import PALMS
from tests.pure_trees_levels import ALL, _plan
from tests.sweep import sweep_problems

LOOKED_AT = 250         # leaves of each crown, spread over it
SAME = 6                # decimals of a metre to which two points are one


# ---------- palms ------------------------------------------------------------

def _feet(plan) -> dict[str, Vec3]:
    """Where each frond, dead ones too, and each bunch of fruit leaves the trunk, in the plan."""
    return {**{f"frond {frond.place}": frond.rib.points[0] for frond in plan.fronds},
            **{f"bunch {k}": bunch.stalk.points[0] for k, bunch in enumerate(plan.bunches)}}


def _bare(plan):
    """The palm without the old leaf bases on its trunk: a foot in one of those is not in the trunk."""
    return replace(plan, bark=replace(plan.bark, boots=()))


def _palm_problem(run: dict) -> str | None:
    plan = _plan(run)
    bare = _bare(plan)
    return _frond_problem(_feet(plan), [plan.foliage(level)[0] for level in ALL], [bare.wood(level)[0] for level in ALL])


def _frond_problem(feet: dict[str, Vec3], crowns: list[Mesh], trunks: list[Mesh]) -> str | None:
    """Every crown has each foot where the plan does, and every trunk has it inside: so any crown stands on any trunk."""
    for level, crown in enumerate(crowns):      # a rib starts with the two edges of its foot, on either side of its line
        drawn = {tuple(round(c, SAME) for c in lerp(a, b, 0.5)) for a, b in zip(crown.verts, crown.verts[1:])}
        for name, foot in feet.items():
            if tuple(round(c, SAME) for c in foot) not in drawn:
                return f"{name} starts at another place in a crown at level {level}"
    for level, trunk in enumerate(trunks):
        rays = RayMesh(trunk)
        for name, foot in feet.items():
            if sum(rays.depth_in(foot, look) > 0 for look in LOOKS) < 2:
                return f"the foot of {name} is out of a trunk at level {level}"
    return None


# ---------- branching trees --------------------------------------------------

def _tree_problem(run: dict) -> str | None:
    plan = _plan(run)
    kind, size = plan.spec.species.leaf, max(plan.dims.height, plan.dims.crown_width)
    return _leaf_problem(plan, size, [coarser(plan.leaves, SHAPES[kind], COARSER[kind], level) for level in ALL])


def _leaf_problem(plan, size: float, crowns: list[tuple[tuple[Leaf, ...], Shape]]) -> str | None:
    """Every leaf looked at starts no farther from its own twig than at level 0, and the slacks of the crown and of the wood, whichever
    levels those are at, and half the twig's thickness, as the flats of fewer sides lie nearer its line. Of a spur too short to show at the wood's level (`hidden`) it is the branch that carries it, and STUB times
    the wood's slack."""
    whole = {(leaf.foot, leaf.along): leaf for leaf in crowns[0][0]}
    slacks = [detail_at(level, size).slack for level in ALL]
    full, _ = _bark(plan, size, 0)
    for wood in ALL:
        bark, gone = _bark(plan, size, wood)
        for crown, (leaves, shape) in enumerate(crowns):
            for leaf in leaves[::max(1, len(leaves) // LOOKED_AT)]:
                short = leaf.branch in gone
                away = _away(_start(leaf, shape), bark[plan.branches[leaf.branch].parent if short else leaf.branch])
                least = _away(_start(whole[leaf.foot, leaf.along], crowns[0][1]), full[leaf.branch])
                most = least + plan.branches[leaf.branch].radii[0] + slacks[crown] + slacks[wood] * (STUB if short else 1.0)
                if away > most + 10 ** -SAME:
                    return f"a leaf at level {crown} is {away:.3f} m from its twig at level {wood}, more than {most:.3f} m"
    return None


def _bark(plan, size: float, level: int) -> tuple[dict[int, list], Collection[int]]:
    """The triangles of each branch at a level, by its index, and which are left out."""
    detail, out = detail_at(level, size), {}
    gone = hidden(plan.branches, TWIG, detail.slack, True)
    mesh, _, grain, _ = wood_mesh(plan.branches, plan.frame.root, detail, gone)
    for f in mesh.faces:
        own = out.setdefault(int(min(grain[i][2] for i in f) // APART), [])
        own += [(mesh.verts[f[0]], mesh.verts[a], mesh.verts[b]) for a, b in zip(f[1:], f[2:])]
    return out, gone


def _away(p: Vec3, triangles: list) -> float:
    return min(math.dist(p, _mixed(_nearest(p, *corners), corners)) for corners in triangles)


def _start(leaf: Leaf, shape: Shape) -> Vec3:
    """Where the blade starts: its lowest point, or the middle of its lower edge."""
    low = min(y for _, y, _ in shape.points)
    ends = [p for p in shape.points if p[1] == low]
    x, y, z = (leaf.width * sum(c) / len(ends) for c in zip(*ends))
    return add(leaf.base, add(scale(cross(leaf.along, leaf.face), x), add(scale(leaf.along, y), scale(leaf.face, z))))


# ---------- the tests --------------------------------------------------------

class MeetingTests(unittest.TestCase):
    def test_every_level_of_a_palms_crown_stands_on_every_level_of_its_trunk(self):
        """The shortest and the tallest trunks, with every way to hold dead fronds, and seeds enough for each shape of the crown and each stance."""
        runs = [{"kind": kind, "seed": 40 + 2 * k + tall, "dead": dead, "height": palm.trunk.height[tall], "fruit": True if palm.fruit else None}
                for kind, palm in PALMS.items() for k, dead in enumerate(list(palm.dead) * 3) for tall in (0, 1)]
        self._sweep(_palm_problem, runs)

    def test_every_level_of_a_trees_crown_sits_on_every_level_of_its_wood(self):
        """Every form of every kind at its thinnest trunk, whose slack is the least beside its leaves, and a larger one in a park."""
        runs = [{"kind": kind, "seed": k, "form": form, "dbh": species.dbh[0]} for kind, species in KINDS.items() for k, form in enumerate(species.forms)]
        runs += [{"kind": kind, "seed": 11, "dbh": 1.4 * species.dbh[0], "site": "park"} for kind, species in KINDS.items()]
        self._sweep(_tree_problem, runs)

    def _sweep(self, check, runs: list[dict]) -> None:
        found = sweep_problems(check, runs, chunk=1)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: " + "\n".join(map(str, found[:8])))

    def test_a_trunk_cut_too_coarsely_for_its_crown_is_flagged(self):
        """A bowed one drawn nearly straight: its fronds stand beside it."""
        plan = _plan({"kind": "coconut_palm", "seed": 1})
        self.assertEqual(plan.variants.trunk, "bowed")
        bare = _bare(plan)
        crowns, trunks = ([own(level)[0] for level in ALL] for own in (plan.foliage, bare.wood))
        self.assertIsNone(_frond_problem(_feet(plan), crowns, trunks))
        trunks[2] = bare._trunk(2, Detail(0.4, 2.0))[0]
        self.assertRegex(_frond_problem(_feet(plan), crowns, trunks), "out of a trunk at level 2")

    def test_a_crown_that_moved_is_flagged(self):
        plan = _plan({"kind": "fan_palm", "seed": 3, "height": 24.0})
        crowns, trunks = ([own(level)[0] for level in ALL] for own in (plan.foliage, _bare(plan).wood))
        self.assertIsNone(_frond_problem(_feet(plan), crowns, trunks))
        crowns[1] = replace(crowns[1], verts=tuple((x + 0.01, y, z) for x, y, z in crowns[1].verts))
        self.assertRegex(_frond_problem(_feet(plan), crowns, trunks), "another place in a crown at level 1")

    def test_leaves_that_left_their_twigs_are_flagged(self):
        """By two slacks of their level, out along each."""
        plan = _plan({"kind": "london_plane", "seed": 1, "dbh": 0.35})
        size = max(plan.dims.height, plan.dims.crown_width)
        crowns = [coarser(plan.leaves, SHAPES["palmate"], COARSER["palmate"], level) for level in ALL]
        self.assertIsNone(_leaf_problem(plan, size, crowns))
        far = 2 * detail_at(2, size).slack + 0.1
        leaves, shape = crowns[2]
        crowns[2] = tuple(leaf._replace(base=add(leaf.base, scale(leaf.along, far))) for leaf in leaves), shape
        self.assertRegex(_leaf_problem(plan, size, crowns), "a leaf at level 2 is .* from its twig at level 0")


if __name__ == "__main__":
    unittest.main()
