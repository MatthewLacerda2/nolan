"""The colours of potted plants and cut flowers, by the vertex: a leaf's rib, its bands and its margin, a petal's foot and tip. Pure
Python.
"""
import math
from collections import Counter
from collections.abc import Mapping

from core.mesh import Mesh, Vec3, lerp, scale
from core.streams import Streams
from core.vegetation import frond
from core.vegetation.paint import linear, noise

from ..growth import Frond, Growth, Potted
from .broad import Broad, Sheets
from .kinds import Bunch, Rosettes, Swords
from .kinds import Potted as Species

# skins that are the same on every plant: a daisy's middle, a leaf that has just opened, and a green stalk's foot and tip
OWN: dict[str, tuple[str, ...]] = {"rose leaf": ("#3a5a30",), "eucalyptus": ("#7f9d8d",), "disc": ("#c99a2c",), "fresh": ("#8aa84e",),
                                   "stalk": ("#4c6b35", "#6f8f48")}

# a fern's pinnae at levels 1 and 2, and the share of them: they are short and stand close, so that one gone would leave a notch in the frond
PINNAE = (frond.KITE, 1.0), (frond.CHIP, 1.0)


def main_skin(potted: Potted) -> str:
    """The skin that most of its leaves have; of a bunch without any, its stalks'."""
    worn = Counter(leaf.skin for leaf in potted.leaves)
    return "leaf" if potted.fronds else min(worn, key=lambda skin: (-worn[skin], skin)) if worn else "stalk"


def pick_skins(species: Species, growth: Growth, green: str, paint: Streams) -> Mapping[str, tuple[str, ...]]:
    """How this plant is coloured: the colours of each skin that its large leaves, petals and green stalks have, and of no other.
    `green` is for what has no colours of its own; a plant of small leaves alone is all of that."""
    potted, form = growth.potted, growth.variants.form
    if growth.foliage:
        return {}
    worn = {leaf.skin for leaf in (*potted.leaves, *potted.petals)}
    worn |= {name for name, has in (("leaf", potted.fronds), ("disc", potted.discs), ("stalk", potted.stalks or any(leaf.stalk for leaf in potted.leaves))) if has}
    out = {}
    for name in sorted(worn):
        if name in species.skins:
            out[name] = paint("petals", name).pick(species.skins[name])
        elif name == "leaf" and not isinstance(species, Bunch):
            out[name] = paint("leaves").pick(species.skins.get(form, species.skins.get("", ())))
        else:
            out[name] = OWN.get(name, (green,))
    return out


class Tints:
    """The colour of a point of a leaf or a petal."""

    def __init__(self, species: Species, skins: Mapping[str, tuple[str, ...]], salt: int) -> None:
        self.salt = salt
        self.skins = {name: tuple(map(linear, shades)) for name, shades in skins.items()}
        self.leaf = self._bands if isinstance(species, Swords) else self._tipped if isinstance(species, Rosettes) else self._ribbed

    def __call__(self, leaf: Broad, out: float, along: float) -> Vec3:
        shade = 0.68 + 0.5 * leaf.tone
        worn = self.skins[leaf.skin]
        if len(worn) == 1:                  # one green
            return scale(worn[0], shade)
        if leaf.skin != "leaf":             # a petal
            return tuple(min(1.0, (0.78 + 0.26 * leaf.tone) * c) for c in lerp(*worn, min(1.0, 0.25 * leaf.tone + 0.75 * along ** 1.5)))
        return tuple(min(1.0, shade * c) for c in self.leaf(leaf, out, along))

    def _ribbed(self, leaf: Broad, out: float, along: float) -> Vec3:
        green, rib = self.skins["leaf"]
        pale = 0.85 * (1.0 - 0.5 * along) if out == 0.0 else 0.0
        return lerp(green, rib, pale if pale else 0.1 * leaf.tone * abs(out))

    def _bands(self, leaf: Broad, out: float, along: float) -> Vec3:
        pale, dark, margin = self.skins["leaf"]
        if abs(out) == 1.0:
            return margin
        n = noise((0.35 * out + 3.0 * leaf.phase, 0.0, along * leaf.length), 0.014, self.salt)
        return lerp(pale, dark, min(1.0, max(0.0, 2.6 * (n - 0.32))))

    def _tipped(self, leaf: Broad, out: float, along: float) -> Vec3:
        green, tip = self.skins["leaf"]
        return lerp(green, tip, max(0.0, (along - 0.72) / 0.28) ** 1.5 * (0.35 + 0.65 * abs(out)) if along < 1.0 else 1.0)


def _frond_mesh(fronds: tuple[Frond, ...], green: Vec3, rib: Vec3, foliage: frond.Foliage) -> tuple[Mesh, list[Vec3]]:
    for index, f in enumerate(fronds):
        shade = 0.6 + 0.6 * f.tone
        tint = scale(green, 0.82 * shade), scale(lerp(green, rib, 0.4), shade)
        last = len(f.line) - 1
        line = frond.Rib(f.line, f.ups, tuple(0.0016 * (1.0 - 0.7 * k / last) for k in range(last + 1)))
        foliage.rib(line, (scale(rib, 0.5), scale(rib, 0.9)), thin=True)
        blades = []
        for k in range(f.pairs):
            along = f.bare + (0.995 - f.bare) * k / (f.pairs - 1)
            # short at the foot, longest a third of the way on, down to nothing at the tip
            t = (along - f.bare) / (1.0 - f.bare)
            long = f.pinna * min(1.0, 0.45 + 2.2 * t) * (1.0 - t ** 3) ** 0.8 + 0.003
            for side in (-1.0, 1.0):
                p, way, up = line.at(along + 0.25 * side / f.pairs * (1.0 - t))
                across = scale((way[1] * up[2] - way[2] * up[1], way[2] * up[0] - way[0] * up[2], way[0] * up[1] - way[1] * up[0]), side)
                lift = f.ripple * math.sin(2.4 * k + index + side)
                on = tuple(a + 0.22 * w + lift * u for a, w, u in zip(across, way, up))
                n = math.sqrt(sum(c * c for c in on))
                on = tuple(c / n for c in on)
                dip = sum(a * b for a, b in zip(on, up))
                face = tuple(u - dip * o for u, o in zip(up, on))
                n = math.sqrt(sum(c * c for c in face))
                blades.append(frond.Blade(p, on, tuple(c / n for c in face), long, min(0.0125, 0.36 * long + 0.003), 0.35))
        foliage.blades(tuple(blades), 1, -0.25, tint, PINNAE)
    return foliage.mesh()


def leaf_sheets(potted: Potted, growth: Growth, tints: Tints, bark: Vec3, sheets: Sheets) -> Sheets:
    """Every leaf and green stalk of a plant, in `sheets`."""
    dark, pale = tints.skins.get("stalk", ((0.0,) * 3,) * 2)
    for leaf in potted.leaves:
        if leaf.stalk:
            foot = lerp(dark, bark, 0.35) if leaf.carrier >= 0 else dark
            sheets.stalk(leaf.stalk, foot, lerp(dark, pale, 0.4 + 0.5 * leaf.tone))
        sheets.leaf(leaf, tints)
    for stalk in potted.stalks:
        sheets.stalk(stalk, scale(dark, 0.8), pale, 6)
    if potted.fronds:
        green, rib = tints.skins["leaf"]
        sheets.add(*_frond_mesh(potted.fronds, green, rib, frond.Foliage(sheets.detail, sheets.level)))
    return sheets
