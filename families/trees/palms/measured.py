"""A palm's sizes beside those of real ones: what its species' `spans` are held against (REFERENCES.md here). Pure Python."""
from .kinds import Feather
from .plan import Plan


def ratios(plan: Plan) -> dict[str, float]:
    d, living = plan.dims, [f for f in plan.fronds if not f.dead]
    grown = [f for f in living if f.age > 0.15]
    if isinstance(plan.spec.species.leaf, Feather):
        # the wind takes leaflets from the old ones: the fullest frond tells
        side = max(len(f.blades) for f in living) / 2
        leaflet = max(blade.length for f in grown for blade in f.blades)
    else:
        side = max(len(f.fan.rays) for f in living) / 2
        leaflet = max(ray.length for f in grown for ray in f.fan.rays)
    return {"trunk height": d.trunk_height, "height": d.height, "trunk diameter": d.trunk_diameter,
            "foot / trunk": 2 * plan.stem.radii[0] / d.trunk_diameter,
            "frond": max(_length(f, leaflet) for f in grown), "fronds": len(living), "leaflets a side": side, "leaflet": leaflet,
            "crown width": d.crown_width, "clear height": d.crown_base}


def _length(frond, finger: float) -> float:
    """A frond's from its foot to its tip, a fan's fingers included."""
    whole = sum(sum((b - a) ** 2 for a, b in zip(p, q)) ** 0.5 for p, q in zip(frond.rib.points, frond.rib.points[1:]))
    return whole * frond.stalk + finger if frond.fan else whole
