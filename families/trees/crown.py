"""The envelope a crown is held to: a surface round the trunk's axis, wider to one side. Pure Python."""
import math
from dataclasses import dataclass

from core.mesh import Vec3


@dataclass(frozen=True)
class Crown:
    base: float         # the height of its foot, m
    top: float
    radius: float       # its mean, where it is widest
    widest: float       # how high that is, as a share of its length
    foot: float         # its radius at its foot, as a share of the widest
    fullness: float     # the exponent of its outline
    lop: float          # how much further it reaches on one side
    toward: float       # that side, radians
    oval: float         # how much longer than wide it is from above
    along: float

    def height(self, share: float) -> float:
        return self.base + share * (self.top - self.base)

    def reach(self, z: float, azimuth: float) -> float:
        """Metres from the axis to the envelope at a height, towards an azimuth; 0 above and below."""
        t = (z - self.base) / (self.top - self.base)
        if not 0.0 <= t <= 1.0:
            return 0.0
        if t >= self.widest:
            u = (t - self.widest) / (1.0 - self.widest)
            share = max(0.0, 1.0 - u ** self.fullness) ** (1.0 / self.fullness)
        else:
            u = (self.widest - t) / self.widest
            share = self.foot + (1.0 - self.foot) * max(0.0, 1.0 - u ** 2) ** 0.5
        side = (1.0 + self.lop * math.cos(azimuth - self.toward)
                + self.oval * math.cos(2.0 * (azimuth - self.along)))
        return self.radius * share * side

    def surface(self, share: float, azimuth: float, inside: float = 1.0) -> Vec3:
        """The point of the envelope at a share of its length and an azimuth, `inside` of the way out."""
        z = self.height(share)
        r = self.reach(z, azimuth) * inside
        return (r * math.cos(azimuth), r * math.sin(azimuth), z)

    def roof(self, p: Vec3) -> float:
        """The height of the envelope's upper side over a point; past its edge, that of its widest part."""
        azimuth = math.atan2(p[1], p[0])
        out = min(1.0, math.hypot(p[0], p[1]) / self.reach(self.height(self.widest), azimuth))
        return self.height(self.widest + (1.0 - self.widest) * (1.0 - out ** self.fullness) ** (1.0 / self.fullness))

    def holds(self, p: Vec3, by: float = 1.0) -> bool:
        """Whether a point is inside, the envelope scaled `by` out from its axis."""
        return math.hypot(p[0], p[1]) <= by * self.reach(p[2], math.atan2(p[1], p[0]))

    def room(self, p: Vec3, d: Vec3, most: float) -> float:
        """Metres from a point along a direction to the envelope, `most` at most."""
        step, gone = 0.25, 0.0
        while gone < most:
            gone += step
            if not self.holds((p[0] + d[0] * gone, p[1] + d[1] * gone, p[2] + d[2] * gone)):
                return gone - step
        return most
