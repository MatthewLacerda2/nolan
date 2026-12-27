"""How far out the feet of a small seat stand, so that who leans on its edge does not tip it. Pure Python."""
EDGE = 0.06             # how far in from the edge that person's weight is, m
PUSH = 20.0 / 600.0     # and what they push outward with, over it
SPARE = 0.01            # more than it takes, m


def stance(half: float, seat: float) -> float:
    """The least the outline of the feet reaches from the middle, under a seat that reaches `half` and is `seat` high."""
    return half - EDGE + PUSH * seat + SPARE
