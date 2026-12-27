"""How far out the feet of a small seat stand, so that who leans on its edge does not tip it. Pure Python."""
from ..kinds import GRAVITY, LEANS

SPARE = 0.01            # more than it takes, m


def stance(half: float, seat: float) -> float:
    """The least the outline of the feet reaches from the middle, under a seat that reaches `half` and is `seat` high."""
    lean = LEANS[0]
    return half - lean.inset + lean.push / (lean.kg * GRAVITY) * seat + SPARE
