"""The check that an asset keeps the proportions of real ones: `span_problem(spans, found)`.

A family keeps its measured spans as data, in its module `measured.py`, with a function that takes
the same ratios of a plan; its `REFERENCES.md` says what each span rests on. The family's seed
sweep (tests/pure_<family>.py) holds one against the other:

    span_problem(measured.SPANS[kind], measured.ratios(plan))
"""
from collections.abc import Mapping

Range = tuple[float, float]


def span_problem(spans: Mapping[str, Range], found: Mapping[str, float], slack: float = 1e-3) -> str | None:
    """The first ratio of `found` outside its measured span, or None. A span that nothing in
    `found` answers is a problem too: it would hold nothing."""
    for name, (lo, hi) in spans.items():
        if name not in found:
            return f"{name}: has a measured span, and the family's ratios do not give it"
        if not lo - slack <= found[name] <= hi + slack:
            return (f"{name}: {found[name]:.3f} is outside the measured {lo} to {hi}: narrow the range it is "
                    f"drawn from, or add the real example that has it to the family's REFERENCES.md")
    return None
